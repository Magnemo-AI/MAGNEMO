"""P-108 §1 · THE FENCE: strict (the vault's own fence) and the record that is not a scratchpad."""
import json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from magnemo.vault import Vault
from magnemo.config import load_config, set_strict, is_strict, STRICT_LINE, STRICT_UNSCOPED
from magnemo import cabinet, doctor, bootpack


def _env(**kw):
    e = {k: v for k, v in os.environ.items() if not k.startswith(("MAGNEMO_", "MEMOS_"))}
    e.update(PYTHONPATH=ROOT, **kw)
    return e


class Strict(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.vp = os.path.join(self.d, "vault")
        self.vf = os.path.join(self.d, "vaults.json")

    def tearDown(self):
        for k in ("MAGNEMO_VAULT", "MAGNEMO_AGENT", "MAGNEMO_SCOPE"):
            os.environ.pop(k, None)

    def server(self, scope=None):
        os.environ["MAGNEMO_VAULT"], os.environ["MAGNEMO_AGENT"] = self.vp, "kit"
        if scope is None:
            os.environ.pop("MAGNEMO_SCOPE", None)
        else:
            os.environ["MAGNEMO_SCOPE"] = scope
        from magnemo.mcp import MemoryServer
        return MemoryServer()

    def strict_vault(self):
        r = subprocess.run([sys.executable, "-m", "magnemo.cli", "init", "--strict", self.vp], capture_output=True,
                           text=True, cwd=self.d, env=_env(MAGNEMO_VAULTS_FILE=self.vf), timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Strict: a keep takes a verified yes", r.stdout)
        return Vault(self.vp)

    def test_init_strict_writes_one_line_and_the_default_stays_the_chat_yes(self):
        plain = os.path.join(self.d, "plain")
        Vault(plain).init()
        self.assertFalse(is_strict(plain))
        cf = os.path.join(plain, "_config", "magnemo.json")
        before = open(cf).read()
        set_strict(plain)                                    # a new vault's file says "strict": false: it flips
        with open(cf) as f:
            self.assertEqual(f.read(), before.replace('"strict": false', '"strict": true', 1))
        cfg = json.loads(before); cfg.pop("strict")          # a file written before 0.6.13: one new first line
        old = json.dumps(cfg, indent=2) + "\n"
        open(cf, "w").write(old)
        set_strict(plain)
        after = open(cf).read()
        self.assertEqual(after, "{\n  \"strict\": true,\n" + old[2:])
        self.assertTrue(is_strict(plain))
        set_strict(plain)                                    # twice is once
        with open(cf) as f:
            self.assertEqual(f.read(), after)
        self.strict_vault()
        self.assertTrue(load_config(self.vp)["strict"])

    def test_a_chat_keep_and_keep_all_are_refused_on_a_strict_vault(self):
        v = self.strict_vault()
        s = self.server(scope="dev")
        n = s.gov.agent_write(title="step 1", body="Python 3.12.", partition="dev", store="knowledge", author="kit", source="s")
        out = s.t_keep({"note": n.id})
        self.assertEqual(out, "Not kept. " + STRICT_LINE.format(id=n.id[-8:]) + ".")
        self.assertEqual(s.t_keep({"note": "all"}), "Not kept. " + STRICT_LINE.format(id="<id>") + ".")
        self.assertEqual(s.batch_ask()["kept"], 0)
        self.assertFalse(v.canonical())
        refused = [e for e in s.gov.ledger.entries() if e.get("action_class") == "judgment.refused"]
        self.assertEqual(len(refused), 2)
        p = json.loads(s.t_pending({}))
        self.assertIn("magnemo yes <id>", p["strict"])
        self.assertIn("This vault takes a verified yes: `magnemo yes <id>` at the keyholder's terminal",
                      bootpack.generate(v))

    def test_an_unscoped_agent_is_served_the_charter_and_nothing_else(self):
        v = self.strict_vault()
        s = self.server()
        self.assertTrue(s.unscoped)
        s.gov.agent_write(title="the deploy key lives in ops", body="secret-ish.", partition="ops", store="knowledge",
                          author="kit", source="s")
        r = json.loads(s.t_retrieve({"query": "deploy key"}))
        self.assertEqual((r["served"], r["results"], r["note"]), (0, [], STRICT_UNSCOPED))
        bp = s.t_bootpack({})
        self.assertIn("## THE CHARTER", bp)
        self.assertIn(STRICT_UNSCOPED, bp)
        for absent in ("## GATES", "## CANON DIGEST", "## OPEN THREADS", "deploy key"):
            self.assertNotIn(absent, bp)
        p = json.loads(s.t_pending({}))
        self.assertEqual(p["notes"], [])                     # counted, not shown
        self.assertIn("outside this agent's scope", p["scope_wall"])
        with self.assertRaises(PermissionError):
            s.read_staged(cabinet.charters_waiting(v)[0].id)  # pending <id> serves a body only inside the scope

    def test_a_scoped_agent_on_a_strict_vault_reads_its_scope_only(self):
        self.strict_vault()
        s = self.server(scope="dev")
        a = s.gov.agent_write(title="dev note", body="in scope.", partition="dev", store="knowledge", author="kit", source="s")
        b = s.gov.agent_write(title="ops note", body="out of scope.", partition="ops", store="knowledge", author="kit", source="s")
        p = json.loads(s.t_pending({}))
        self.assertEqual([r["id"] for r in p["notes"]], [a.id])
        self.assertEqual(json.loads(s.read_staged(a.id))["body"], "in scope.")
        with self.assertRaises(PermissionError):
            s.read_staged(b.id)

    def test_a_plain_vault_still_takes_the_chat_yes(self):
        Vault(self.vp).init()
        s = self.server()
        self.assertFalse(s.strict or s.unscoped)
        n = s.gov.agent_write(title="step 1", body="Python 3.12.", partition="dev", store="knowledge", author="kit", source="s")
        self.assertTrue(s.t_keep({"note": n.id}).startswith("Kept."))


class TheRecordIsNotAScratchpad(unittest.TestCase):
    def setUp(self):
        self.top = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q", self.top], check=True)
        self.vp = os.path.join(self.top, "proj", "vault")
        Vault(self.vp).init()                                # untracked, with its project's own mount: the person's
        with open(os.path.join(self.top, "proj", ".mcp.json"), "w") as f:
            json.dump({"mcpServers": {"magnemo": {"command": "magnemo-mcp"}}}, f)

    def record(self):
        res = []
        doctor.check_record(res, Vault(self.vp))
        return {r["label"]: r for r in res}

    def test_a_venv_a_wheel_and_a_drill_inside_the_repo_fail(self):
        self.assertEqual(self.record()["record"]["level"], doctor.OK)
        os.makedirs(os.path.join(self.top, "receipts", "e7-r3", "py"))
        with open(os.path.join(self.top, "receipts", "e7-r3", "py", "pyvenv.cfg"), "w") as f:
            f.write("home = /usr/bin\n")
        open(os.path.join(self.top, "magnemo-0.6.12-py3-none-any.whl"), "w").close()
        drill = os.path.join(self.top, "drills", "d1", "project")
        os.makedirs(drill)
        with open(os.path.join(drill, ".mcp.json"), "w") as f:
            json.dump({"mcpServers": {"magnemo": {"command": "magnemo-mcp"}}}, f)
        r = self.record()["record"]
        self.assertEqual(r["level"], doctor.FAIL)
        for want in ("receipts (a venv)", "magnemo-0.6.12-py3-none-any.whl (a wheel)", "drills (a drill folder"):
            self.assertIn(want, r["detail"])
        with open(os.path.join(self.top, ".gitignore"), "w") as f:
            f.write("receipts/\n*.whl\ndrills/\n")
        self.assertEqual(self.record()["record"]["level"], doctor.OK)   # ignored is refused from the record too

    def test_another_claude_md_above_the_project_warns(self):
        self.assertNotIn("instructions above", self.record())
        with open(os.path.join(self.top, "CLAUDE.md"), "w") as f:
            f.write("# the record's own\n")
        w = self.record()["instructions above"]
        self.assertEqual(w["level"], doctor.WARN)
        self.assertIn("an agent working here reads it too", w["detail"])


class TheKeyholderWord(unittest.TestCase):
    def setUp(self):
        self.vp = os.path.join(tempfile.mkdtemp(), "vault")
        self.v = Vault(self.vp); self.v.init()
        from magnemo.governance import Governance
        self.g = Governance(self.v)

    def canon(self):
        from magnemo import gates
        return next(g for g in gates.gate_map(self.v) if g["name"] == "canon")["keyholder"]

    def keep_charter(self, body):
        n = self.g.agent_write(title="Charter", body=body, partition="ops", store="style", author="kit", source="s",
                               tags="charter")
        self.g.promote(n.id, "founder", "test")

    def old_config(self):
        cf = os.path.join(self.vp, "_config", "magnemo.json")
        with open(cf) as f:
            cfg = json.load(f)
        for g in cfg["trust"]["gates"]:
            if g["keyholder"] == "you":
                g["keyholder"] = "The Founder"
        with open(cf, "w") as f:
            json.dump(cfg, f, indent=2)

    def test_a_new_vault_says_keyholder_you_and_the_kept_charter_names_the_person(self):
        self.assertEqual(self.canon(), "you")
        from magnemo import gates
        self.assertIn("LOCKED · keyholder: you · keyholder-only forever", "\n".join(gates.bootpack_lines(gates.gate_map(self.v))))
        self.keep_charter("I'm Dana, and I call you Scout.\n\nThis project scales recipes.")
        self.assertEqual(self.canon(), "you (the Charter: \u201cI'm Dana, and I call you Scout.\u201d)")

    def test_an_old_vault_reads_you_unless_its_charter_speaks_of_a_founder(self):
        self.old_config()
        self.assertEqual(self.canon(), "you")                 # the old default, no Charter
        self.keep_charter("THE CHARTER — the studio. The founder decides what is canon.")
        self.assertEqual(self.canon(), "The Founder")         # its own Charter speaks of a founder: its own word

    def test_a_vault_s_own_word_stands(self):
        cf = os.path.join(self.vp, "_config", "magnemo.json")
        with open(cf) as f:
            cfg = json.load(f)
        for g in cfg["trust"]["gates"]:
            if g["name"] == "canon":
                g["keyholder"] = "Priya"
        with open(cf, "w") as f:
            json.dump(cfg, f, indent=2)
        self.assertEqual(self.canon(), "Priya")


def _tree(top):
    import hashlib
    out = {}
    for here, dirs, files in os.walk(top):
        for f in files:
            with open(os.path.join(here, f), "rb") as fh:
                out[os.path.relpath(os.path.join(here, f), top)] = hashlib.sha256(fh.read()).hexdigest()
        for d in dirs:
            out[os.path.relpath(os.path.join(here, d), top) + "/"] = "dir"
    return out


class TheMountIsAdditive(unittest.TestCase):
    """P-108 §1.5: on the person's own folder, init and mount write only MAGNEMO's places; unmount leaves no trace."""
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.bin = os.path.join(self.d, "bin")
        os.makedirs(self.bin)
        with open(os.path.join(self.bin, "magnemo-mcp"), "w") as f:
            f.write("#!/bin/sh\n")
        os.chmod(os.path.join(self.bin, "magnemo-mcp"), 0o755)
        self.p = os.path.join(self.d, "notes")
        os.makedirs(os.path.join(self.p, ".obsidian"))
        for i in range(5):
            with open(os.path.join(self.p, "Note %d.md" % i), "w") as f:
                f.write("# Note %d\n\n[[Note %d]]\n" % (i, i + 1))
        with open(os.path.join(self.p, "README.md"), "w") as f:
            f.write("my own readme\n")

    def cli(self, *args):
        r = subprocess.run([sys.executable, "-m", "magnemo.cli", *args], capture_output=True, text=True, cwd=self.p,
                           env=_env(PATH=self.bin + os.pathsep + "/usr/bin:/bin",
                                    MAGNEMO_VAULTS_FILE=os.path.join(self.d, "vaults.json")), timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def outside(self, before, after):
        places = ("_staging/", "_ledger/", "_index/", "_config/")
        return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k)
                      and not k.startswith(places) and k.rstrip("/") not in ("_staging", "_ledger", "_index", "_config")
                      and k not in ("CLAUDE.md", ".mcp.json"))

    def test_init_and_mount_write_only_magnemo_s_places_and_unmount_leaves_no_trace(self):
        before = _tree(self.p)
        self.cli("init", ".")
        self.cli("mount", ".")
        after = _tree(self.p)
        self.assertEqual(self.outside(before, after), [])
        self.assertTrue(os.path.isfile(os.path.join(self.p, "_index", "README.md")))
        self.assertTrue(load_config(self.p)["stores_on_first_keep"])
        res = []
        doctor.check_vault(res, self.p)
        self.assertFalse([r for r in res if r["level"] == doctor.FAIL], res)
        self.cli("unmount")
        final = _tree(self.p)
        self.assertEqual([k for k in set(before) | set(final) if before.get(k) != final.get(k)
                          and not k.startswith(("_staging", "_ledger", "_index", "_config"))], [])

    def test_a_person_s_mcp_json_keeps_its_bytes_through_mount_and_unmount(self):
        mine = '{\n    "mcpServers": {\n        "github": {"command": "gh-mcp", "args": ["--ro"]}\n    },\n    "x": 1\n}'
        with open(os.path.join(self.p, ".mcp.json"), "w") as f:
            f.write(mine)
        self.cli("init", ".")
        self.cli("mount", ".")
        with open(os.path.join(self.p, ".mcp.json")) as f:
            mounted = f.read()
        self.assertIn('        "github": {"command": "gh-mcp", "args": ["--ro"]}\n    },\n    "x": 1\n}', mounted)
        self.assertIn('"magnemo"', mounted)
        self.cli("unmount")
        with open(os.path.join(self.p, ".mcp.json")) as f:
            self.assertEqual(f.read(), mine)

    def test_a_kept_note_makes_its_store_folder(self):
        self.cli("init", ".")
        from magnemo.governance import Governance
        g = Governance(Vault(self.p))
        n = g.agent_write(title="a decision", body="blue.", partition="dev", store="decisions", author="kit", source="s")
        self.assertFalse(os.path.isdir(os.path.join(self.p, "dev")))
        g.promote(n.id, "founder", "test")
        self.assertTrue(os.path.isfile(os.path.join(self.p, "dev", "decisions", n.id + ".md")))
        self.assertEqual([x.title for x in Vault(self.p).canonical()], ["a decision"])

    def test_a_new_empty_folder_gets_the_whole_shape_as_before(self):
        fresh = os.path.join(self.d, "fresh")
        Vault(fresh).init()
        self.assertTrue(os.path.isdir(os.path.join(fresh, "dev", "knowledge")))
        self.assertTrue(os.path.isfile(os.path.join(fresh, "README.md")))
        self.assertNotIn("stores_on_first_keep", load_config(fresh))


class TheWordsTheAgentSees(unittest.TestCase):
    """P-108 §2: MAGNEMO governs what becomes Memory and nothing else the agent does."""
    def setUp(self):
        self.vp = os.path.join(tempfile.mkdtemp(), "vault")
        self.v = Vault(self.vp); self.v.init()
        from magnemo.governance import Governance
        self.g = Governance(self.v)

    def old_file(self):
        """A config file as 0.6.12's init wrote it: the six gates, "The Founder" on them."""
        from magnemo.config import BOARDROOM_GATES, DEFAULTS
        cf = os.path.join(self.vp, "_config", "magnemo.json")
        with open(cf) as f:
            cfg = json.load(f)
        canon = dict(DEFAULTS["trust"]["gates"][0], keyholder="The Founder", note="promotion is never a tool")
        old = [dict(g, keyholder="The Founder") if g["keyholder"] == "you" else dict(g) for g in BOARDROOM_GATES]
        cfg["trust"]["gates"] = old[:4] + [canon] + old[4:]
        with open(cf, "w") as f:
            json.dump(cfg, f, indent=2)

    def test_a_stranger_s_vault_opens_on_what_magnemo_governs_and_shows_no_map(self):
        bp = bootpack.generate(self.v, actor="kit")
        self.assertTrue(bp.split("\n")[2].startswith("MAGNEMO governs one thing: what becomes Memory."))
        self.assertIn(bootpack.STAGED_KEPT, bp)
        for absent in ("## GATES", "## YOUR AUTONOMY", "merge-code", "publish", "autonomy"):
            self.assertNotIn(absent, bp)

    def test_an_old_file_reads_as_one_gate_unless_its_charter_speaks_of_a_founder(self):
        self.old_file()
        bp = bootpack.generate(self.v, actor="kit")
        self.assertNotIn("## GATES", bp)
        self.assertIn("MAGNEMO governs one thing", bp)
        n = self.g.agent_write(title="Charter", body="The founder runs this company's record.", partition="ops",
                               store="style", author="kit", source="s", tags="charter")
        self.g.promote(n.id, "founder", "test")
        bp = bootpack.generate(self.v, actor="kit")
        self.assertIn("## GATES", bp)
        self.assertIn("## YOUR AUTONOMY — kit", bp)
        self.assertNotIn("MAGNEMO governs one thing", bp)

    def test_a_vault_that_adds_the_gates_sees_them(self):
        from magnemo.config import add_company_gates
        add_company_gates(self.vp)
        bp = bootpack.generate(self.v, actor="kit")
        self.assertIn("## GATES", bp)
        self.assertIn("- **main** (merge-code)", bp)

    def test_no_tool_an_agent_reads_speaks_of_gates_autonomy_or_trust_levels(self):
        from magnemo.mcp import tools_spec
        for t in tools_spec(self.v):
            words = json.dumps({k: t[k] for k in ("description", "inputSchema", "title")}).lower()
            for w in ("autonomy", "trust level", "gate", "keyholder"):
                self.assertNotIn(w, words, (t["name"], w))


if __name__ == "__main__":
    unittest.main()


class TheDoorOnAStrictVault(unittest.TestCase):
    """0.7.0: a door key declares no scope; on a strict vault it is served the Charter only and keeps nothing."""
    def test_the_door_keeps_nothing_and_reads_only_the_charter(self):
        vp = os.path.join(tempfile.mkdtemp(), "vault")
        v = Vault(vp); v.init(); set_strict(vp)
        cabinet.stage_starter_charter(v)
        from magnemo import door
        s = door.make_session(vp, "laptop")
        self.assertTrue(s.strict and s.unscoped)
        n = s.gov.agent_write(title="step 1", body="Python 3.12.", partition="dev", store="knowledge", author="laptop",
                              source="door: laptop")
        self.assertEqual(s.t_keep({"note": n.id}), "Not kept. " + STRICT_LINE.format(id=n.id[-8:]) + ".")
        self.assertIn(STRICT_UNSCOPED, s.t_bootpack({}))
        self.assertEqual(json.loads(s.t_retrieve({"query": "python"}))["results"], [])
        self.assertFalse(v.canonical())
