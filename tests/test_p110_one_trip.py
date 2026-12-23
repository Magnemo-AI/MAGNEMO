"""0.7.1 · THE ONE TRIP, by its schema (P-110 rider B): stage takes a list; the words the agent reads stay 0.6.13's."""
import json, os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from magnemo.vault import Vault
from magnemo import bootpack, firstline, mcp as _mcp


def _note(i, **kw):
    n = {"title": "step %d" % i, "body": "did step %d" % i, "partition": "dev", "store": "decisions"}
    n.update(kw)
    return n


class OneTrip(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.vp = os.path.join(self.d, "vault")
        Vault(self.vp).init()
        os.environ["MAGNEMO_VAULT"], os.environ["MAGNEMO_AGENT"] = self.vp, "kit"
        os.environ.pop("MAGNEMO_SCOPE", None)
        self.s = _mcp.MemoryServer()

    def tearDown(self):
        for k in ("MAGNEMO_VAULT", "MAGNEMO_AGENT", "MAGNEMO_SCOPE"):
            os.environ.pop(k, None)

    def ledger(self):
        """A stage's line in `_ledger`: the Foresight cost event, one per note, carrying its id."""
        from magnemo import foresight
        return [e for e in foresight.entries(Vault(self.vp)) if e.get("kind") == "stage"]

    def test_one_call_many_notes_each_its_own_id_provenance_and_ledger_line_in_order(self):
        before = len(self.ledger())
        out = json.loads(self.s.t_stage({"notes": [{"note": _note(i), "provenance": {"source": "step-%d" % i}}
                                                   for i in range(1, 6)]}))
        self.assertEqual(out["count"], 5)
        self.assertEqual(len(set(out["staged"])), 5)
        self.assertEqual(out["say"], _mcp.STAGED_LINE)
        v = Vault(self.vp)
        for i, nid in enumerate(out["staged"], 1):
            n = v.read(nid)
            self.assertEqual(n.title, "step %d" % i)
            self.assertEqual(n.source, "step-%d" % i)
            self.assertEqual(n.author, "kit")
        staged = self.ledger()[before:]
        self.assertEqual([e["meta"]["id"] for e in staged], out["staged"])

    def test_a_top_level_provenance_stands_in_and_the_single_form_is_unchanged(self):
        out = json.loads(self.s.t_stage({"notes": [{"note": _note(1)}, {"note": _note(2), "provenance": {"source": "own"}}],
                                         "provenance": {"source": "the reply"}}))
        v = Vault(self.vp)
        self.assertEqual([v.read(i).source for i in out["staged"]], ["the reply", "own"])
        one = json.loads(self.s.t_stage({"note": _note(3), "provenance": {"source": "s"}}))
        self.assertIsInstance(one["staged"], str)
        self.assertEqual(one["say"], _mcp.STAGED_LINE)

    def test_one_refused_note_stages_none_of_the_call(self):
        n0 = len(os.listdir(os.path.join(self.vp, "_staging")))
        for bad in ({"note": _note(2, store="nope"), "provenance": {"source": "s"}},
                    {"note": _note(2)},                                       # paperless
                    {"note": _note(2, body=""), "provenance": {"source": "s"}}):
            with self.assertRaises(ValueError) as e:
                self.s.t_stage({"notes": [{"note": _note(1), "provenance": {"source": "s"}}, bad]})
            self.assertIn("notes[2]", str(e.exception))
            self.assertIn("nothing in this call was staged", str(e.exception))
        with self.assertRaises(ValueError):
            self.s.t_stage({"notes": []})
        self.assertEqual(len(os.listdir(os.path.join(self.vp, "_staging"))), n0)

    def test_sentinel_sweeps_each_note_of_the_list(self):
        secret = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
        out = json.loads(self.s.t_stage({"notes": [{"note": _note(1)}, {"note": _note(2, body="token " + secret)}],
                                         "provenance": {"source": "s"}}))
        self.assertIsNone(out["notes"][0]["sentinel"])
        self.assertEqual(out["notes"][1]["sentinel"]["verdict"], "HELD")
        self.assertNotIn(secret, open(os.path.join(self.vp, out["notes"][1]["path"])).read())

    def test_the_tools_stay_nine_and_stage_takes_the_list(self):
        specs = _mcp.tools_spec()
        self.assertEqual(len(specs), 9)
        st = [t for t in specs if t["name"] == "stage"][0]
        self.assertIn("notes", st["inputSchema"]["properties"])
        self.assertEqual(st["inputSchema"]["properties"]["notes"]["type"], "array")

    def test_the_words_the_agent_reads_are_0613s(self):
        """Rider B: no re-cut of the sentence. The first line, the boot pack's line and stage's and pending's
        descriptions are 0.6.13's; the 0.6.14 sentence is on none of them."""
        st = {t["name"]: t["description"] for t in _mcp.tools_spec()}
        self.assertIn("Each time you finish a step or make a decision, `stage` it right then", firstline.FIRST_LINE)
        self.assertIn("`stage` it right then", firstline.BOOT_LINE)
        self.assertIn("in the same reply as the step's last edit", st["stage"])
        self.assertIn("at the end of your own turn", st["pending"])
        bp = bootpack.generate(Vault(self.vp))
        for w in [firstline.FIRST_LINE, firstline.BOOT_LINE, bp] + list(st.values()):
            self.assertNotIn("one trip per reply", w)
            self.assertNotIn("At the end of each reply", w)
        self.assertFalse(hasattr(firstline, "ONE_TRIP"))


if __name__ == "__main__":
    unittest.main()
