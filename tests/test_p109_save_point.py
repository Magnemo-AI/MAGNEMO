"""P-109 · THE SAVE POINT: save anytime, recall any day, rewind to a save with nothing lost."""
import json, os, subprocess, sys, tempfile, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from magnemo.vault import Vault
from magnemo.governance import Governance, TrustLedger
from magnemo import cabinet, bootpack


def _env(**kw):
    e = {k: v for k, v in os.environ.items() if not k.startswith(("MAGNEMO_", "MEMOS_"))}
    e.update(PYTHONPATH=ROOT, **kw)
    return e


def _bytes(v, nid):
    with open(v.find(nid), "rb") as f:
        return f.read()


class Base(unittest.TestCase):
    def setUp(self):
        self.vp = os.path.join(tempfile.mkdtemp(), "vault")
        self.v = Vault(self.vp); self.v.init()
        os.environ["MAGNEMO_VAULT"], os.environ["MAGNEMO_AGENT"] = self.vp, "kit"
        os.environ.pop("MAGNEMO_SCOPE", None)
        from magnemo.mcp import MemoryServer
        self.s = MemoryServer()

    def tearDown(self):
        for k in ("MAGNEMO_VAULT", "MAGNEMO_AGENT"):
            os.environ.pop(k, None)

    def kept(self, title, **kw):
        n = self.s.gov.agent_write(title=title, body=title + ".", partition="dev", store="decisions", author="kit",
                                   source="s", **kw)
        self.assertTrue(self.s.t_keep({"note": n.id}).startswith("Kept."))
        return self.v.read(n.id)

    def canon(self):
        return sorted(n.title for n in self.v.canonical())


class Save(Base):
    def test_a_save_from_the_chat_is_a_place_ledgered_unverified_and_changes_nothing_else(self):
        self.kept("colour: teal")
        before = (self.canon(), [n.id for n in self.v.staged()])
        out = self.s.t_save({"name": "before the migration"})
        self.assertTrue(out.startswith("Saved: “before the migration”"))
        self.assertEqual((self.canon(), [n.id for n in self.v.staged()]), before)
        m = cabinet.find_save(self.v, "Before the  Migration")
        self.assertEqual((m["action_class"], m["door"], m["verification"]), ("cabinet.mark", "chat-text", "unverified"))
        self.s.t_save({"name": "first cut"})
        line = cabinet.saves_line(self.v)
        self.assertTrue(line.startswith("Saves: first cut ("), line)
        self.assertIn(" · before the migration (", line)
        self.assertIn(line, bootpack.generate(self.v))
        self.assertEqual(json.loads(self.s.t_pending({}))["saves"], line)
        self.assertIn(cabinet.TEACH_LINE, bootpack.generate(self.v))


class Rewind(Base):
    def setUp(self):
        super().setUp()
        self.a = self.kept("format: JSON")
        self.s.t_save({"name": "before the migration"})
        self.b = self.kept("migration: sqlite")
        self.c = self.kept("format: sqlite rows", supersedes=self.a.id)       # supersedes a note kept before the save
        self.d = self.s.gov.agent_write(title="step 9 idea", body="later.", partition="dev", store="knowledge",
                                        author="kit", source="s")            # staged after the save: never Memory
        self.bytes_before = {n: _bytes(self.v, n) for n in (self.a.id, self.b.id, self.c.id)}

    def test_it_asks_once_then_archives_every_byte_and_reads_as_at_the_save(self):
        q = self.s.t_rewind({"save": "before the migration"})
        self.assertIn("Rewind to ‘before the migration’? Everything kept after it moves to the archive, nothing "
                      "is deleted, and `magnemo rewind --undo` brings it back.", q)
        self.assertEqual(self.canon(), ["format: sqlite rows", "migration: sqlite"])    # asking changed nothing
        out = self.s.t_rewind({"save": "before the migration", "confirm": True})
        self.assertTrue(out.startswith("Rewound to “before the migration”: 2 kept after it moved to the archive, 1 back"))
        self.assertEqual(self.canon(), ["format: JSON"])
        self.assertEqual(self.v.read(self.d.id).status, "staged")
        r = cabinet.last_rewind(self.v)
        self.assertEqual((sorted(r["rewound"]), r["restored"], r["verification"]),
                         (sorted([self.b.id, self.c.id]), [self.a.id], "unverified"))
        for nid, rel in r["bytes"].items():                                       # every byte kept in the archive
            with open(os.path.join(self.vp, rel), "rb") as f:
                self.assertEqual(f.read(), self.bytes_before[nid])
        at_save = [n.title for n, _, _ in cabinet.record_at(self.v, asof="before the migration")]
        self.assertEqual(at_save, ["format: JSON"])
        res = json.loads(self.s.t_retrieve({"query": "sqlite"}))
        self.assertFalse([x for x in res["results"] if x["id"] in (self.b.id, self.c.id)], res)
        self.assertEqual(self.v.read(self.a.id).body, "format: JSON.")              # as it stood at the save

    def test_undo_brings_back_every_byte(self):
        self.s.t_rewind({"save": "before the migration", "confirm": True})
        self.assertIn("Undo the rewind to “before the migration”?", self.s.t_rewind({"undo": True}))
        out = self.s.t_rewind({"undo": True, "confirm": True})
        self.assertTrue(out.startswith("Undone: the rewind to “before the migration”. 2 back in Memory, 1 in the archive"))
        self.assertEqual(self.canon(), ["format: sqlite rows", "migration: sqlite"])
        for nid, data in self.bytes_before.items():
            self.assertEqual(_bytes(self.v, nid), data, nid)
        self.assertIsNone(cabinet.last_rewind(self.v))
        self.assertEqual(self.s.t_rewind({"undo": True}), "No rewind to undo.")
        now = [n.title for n, _, _ in cabinet.record_at(self.v)]
        self.assertEqual(sorted(now), ["format: sqlite rows", "migration: sqlite"])   # the replay agrees

    def test_a_held_note_stays_held(self):
        h = self.s.gov.agent_write(title="the deploy key", body="key = abc", partition="ops", store="knowledge",
                                   author="kit", source="s", taint="secret:api-key")
        self.s.t_rewind({"save": "before the migration", "confirm": True})
        self.assertEqual((self.v.read(h.id).status, self.v.read(h.id).taint), ("staged", "secret:api-key"))
        self.s.t_rewind({"undo": True, "confirm": True})
        self.assertEqual(self.v.read(h.id).taint, "secret:api-key")

    def test_the_fold_and_the_map_name_the_rewind(self):
        self.s.t_rewind({"save": "before the migration", "confirm": True})
        g = cabinet.gather(self.v, "daily")
        self.assertIn("- Rewinds: 1 — back to “before the migration”, 2 kept after it to the archive", cabinet.render(g))
        self.assertIn("saves: “before the migration”", cabinet.render_index(self.v))
        self.assertIn("rewinds: back to “before the migration”", cabinet.render_index(self.v))

    def test_an_unknown_save_names_the_saves(self):
        self.assertEqual(self.s.t_rewind({"save": "nope"}), "No save named “nope”. Saves: “before the migration”")


class TheDoors(Base):
    def test_a_strict_vault_refuses_a_rewind_from_the_chat(self):
        from magnemo.config import set_strict
        self.kept("x")
        self.s.t_save({"name": "s1"})
        set_strict(self.vp)
        from magnemo.mcp import MemoryServer
        os.environ["MAGNEMO_SCOPE"] = "dev,ops,shared"
        s = MemoryServer()
        os.environ.pop("MAGNEMO_SCOPE")
        self.assertTrue(s.t_save({"name": "s2"}).startswith("Saved:"))         # a save changes nothing: it stands
        self.assertEqual(s.t_rewind({"save": "s1", "confirm": True}),
                         "Not rewound. This vault takes a verified yes: `magnemo rewind \"s1\"` at the keyholder's terminal.")
        self.assertEqual(self.canon(), ["x"])

    def test_a_seat_s_shell_is_refused_a_rewind(self):
        self.kept("x")
        self.s.t_save({"name": "s1"})
        r = subprocess.run([sys.executable, "-m", "magnemo.cli", "rewind", "s1", self.vp], capture_output=True, text=True,
                           input="y\n", env=_env(MAGNEMO_AGENT="cc"), timeout=60)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual(self.canon(), ["x"])
        self.assertIsNone(cabinet.last_rewind(self.v))


class RecallByDate(Base):
    def test_since_and_asof_by_date_and_by_save(self):
        self.kept("colour: teal")
        self.s.t_save({"name": "first cut"})
        self.kept("file: habits.py")
        today = time.strftime("%Y-%m-%d")
        yday = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
        r = json.loads(self.s.t_retrieve({"since": today, "asof": today}))
        self.assertEqual(sorted(x["title"] for x in r["results"]), ["colour: teal", "file: habits.py"])
        self.assertEqual(json.loads(self.s.t_retrieve({"asof": yday}))["results"], [])
        r = json.loads(self.s.t_retrieve({"asof": "first cut"}))
        self.assertEqual([x["title"] for x in r["results"]], ["colour: teal"])
        r = json.loads(self.s.t_retrieve({"since": "first cut"}))
        self.assertEqual([x["title"] for x in r["results"]], ["file: habits.py"])


if __name__ == "__main__":
    unittest.main()
