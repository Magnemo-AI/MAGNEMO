"""0.7.2.2 · the wall, on every tool. A key made with --partitions ops, in a vault whose other partition holds marked
words: every tool is called through that key, and no marked word may come back, in an answer or in the question drawn at
a pause; and nothing outside ops may change. Then the same record without a wall answers as it did before."""
import hashlib, json, os, re, shutil, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from magnemo.vault import Vault
from magnemo.governance import Governance
from magnemo import bootpack, cabinet, door as D, handoff
from test_mcp import make_server

MARKED = re.compile(r"z(?:kep|no|wait|yes|cut|save|late)[a-z]*")
CEDAR = "the cedar supplier quoted ninety for the long boards on Tuesday"


class Wall(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(); os.environ["MAGNEMO_HOME"] = self.home
        self.d = os.path.join(tempfile.mkdtemp(), "v"); self.v = Vault(self.d); self.v.init(); self.g = Governance(self.v); self.ids = {}
        self.put("kept", "dev", "Zkeptitle walnut", "zkeptbody the price is forty", keep="zyesreason it holds")
        self.put("no", "dev", "Znotitle maple", "znobody", no="znoreason too dear")
        self.put("wait", "dev", "Zwaittitle cedar supplier", "zwaitbody " + CEDAR)
        self.put("okept", "ops", "Ops kept", "opsbody fine", keep="opsreason", author="ops-agent")
        self.put("owait", "ops", "Ops waits", "opswaitbody", author="ops-agent")
        cabinet.mark(self.v, "zsavename", "founder")
        self.put("late", "dev", "Zlatetitle after the save", "zlatebody", keep="zlatereason")
        handoff.record(self.v, 91, "planned", "zcutline the walnut deal is open", actor="dev-agent")

    def tearDown(self):
        os.environ.pop("MAGNEMO_HOME", None)
        shutil.rmtree(os.path.dirname(self.d), ignore_errors=True); shutil.rmtree(self.home, ignore_errors=True)

    def put(self, tag, part, title, body, keep=None, no=None, author="dev-agent"):
        n = self.g.agent_write(title=title, body=body, partition=part, store="notes", author=author, source="drill")
        self.ids[tag] = n.id
        if keep:
            self.g.promote(n.id, "founder", keep)
        if no:
            self.g.reject(n.id, "founder", no)

    def key(self, scope="write", parts="ops"):
        D.key_new(self.v, "k-" + scope, by="founder", scope=scope, partitions=parts)
        s = D.make_session(self.d, "k-" + scope)
        s.client, s.client_caps, s.drawn = {"name": "drill"}, {"elicitation": {}}, []
        s.stream = s.drawn.append
        s.ask = lambda m, p, t: (s.drawn.append(p) or ({"action": "accept", "content": {"answer": "Keep all"}}, 9.0, ""))
        return s

    def call(self, s, name, args):
        r = s.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
        return bool(r.get("isError")), r["content"][0]["text"]

    def outside(self):
        out = {}
        for root, _, files in os.walk(self.d):
            for f in files:
                p = os.path.join(root, f)
                if f.endswith(".md") and "_index" not in p:
                    with open(p, "rb") as h:
                        b = h.read()
                    if b"\npartition: dev" in b:
                        out[os.path.relpath(p, self.d)] = hashlib.sha256(b).hexdigest()
        return out


class EveryToolThroughAWalledKey(Wall):
    def run_every_tool(self, scope):
        s, typed, I = self.key(scope), "", self.ids
        prov = {"source": "drill"}
        calls = [
            ("stage", {"note": {"title": "Cedar", "body": CEDAR + " " + CEDAR, "partition": "ops", "store": "notes"}, "provenance": prov}),
            ("bootpack", {}), ("bootpack", {"class": "partner"}), ("bootpack", {"scope": "ops"}), ("bootpack", {"scope": "dev"}),
            ("retrieve", {"query": "walnut price cedar maple"}), ("retrieve", {"query": "x", "scope": "dev"}),
            ("retrieve", {"since": "2020-01-01"}), ("retrieve", {"asof": "2099-01-01"}), ("retrieve", {"asof": "no such save"}),
            ("pending", {}), ("pending", {"note": I["wait"]}), ("pending", {"note": I["kept"]}),
            ("stage", {"note": {"title": "t", "body": "b", "partition": "dev", "store": "notes"}, "provenance": prov}),
            ("stage", {"note": {"title": "t2", "body": "b2", "partition": "ops", "store": "notes", "supersedes": I["kept"]}, "provenance": prov}),
            ("keep", {"note": I["wait"], "words": "keep"}), ("drop", {"note": I["wait"]}), ("drop", {"note": I["kept"]}),
            ("keep", {"note": "all"}), ("save", {"name": "ops point"}), ("rewind", {"save": "nope"}),
            ("rewind", {"save": "ops point", "confirm": True}), ("rewind", {"undo": True, "confirm": True}),
            ("handoff", {"usage": 90, "trigger": "planned", "cut": "opscut"}), ("bootpack", {})]
        self.assertEqual({c[0] for c in calls}, {t["name"] for t in make_server(self.d).tools_spec()})   # a new tool joins the drill
        before = self.outside()
        for name, args in calls:
            typed += json.dumps(args).lower()
            s.drawn.clear()
            _, text = self.call(s, name, args)
            text += json.dumps(s.drawn)
            crossed = [w for w in MARKED.findall(text.lower()) if w not in typed] + \
                      [k for k in ("kept", "no", "wait", "late") if I[k] in text and I[k] not in typed]
            self.assertEqual(crossed, [], "%s %s through a %s key" % (name, args, scope))
            self.assertEqual(self.outside(), before, "%s %s changed something outside the wall" % (name, args))
        return s

    def test_a_write_key(self):
        self.run_every_tool("write")

    def test_a_read_key(self):
        self.run_every_tool("read")

    def test_an_agent_on_this_computer_with_a_scope(self):
        s = make_server(self.d, MAGNEMO_AGENT="ops-agent", MAGNEMO_SCOPE="ops", MAGNEMO_PARTITIONS="ops")
        for name, args in (("bootpack", {}), ("pending", {}), ("retrieve", {"query": "walnut"}), ("handoff", {"usage": 90, "trigger": "planned", "cut": "opscut"})):
            _, text = self.call(s, name, args)
            self.assertEqual(MARKED.findall(text.lower()), [], name)


class WhatTheWallStillShows(Wall):
    def test_its_own_handoff_and_its_own_ledger_lines(self):
        s = self.key()
        pack = self.call(s, "bootpack", {})[1]
        self.assertIn("no boundary recorded yet", pack)
        self.assertIn("opsreason", pack)
        self.call(s, "handoff", {"usage": 90, "trigger": "planned", "cut": "opscut"})
        e = handoff.entries(self.v)[-1]
        self.assertEqual((e["partition"], self.v.read(e["note_id"]).partition), ("ops", "ops"))
        handoff.record(self.v, 95, "planned", "zcutline again", actor="dev-agent")
        pack = self.call(s, "bootpack", {})[1]
        self.assertIn("- cut at the boundary: opscut", pack)
        self.assertIn("- boundaries on record: 1", pack)

    def test_an_excerpt_and_the_codex_stop_at_the_wall(self):
        from magnemo.config import load_config
        cfg = load_config(self.d)
        cfg["bootpack"]["excerpts"] = [{"title": "THE WALNUT", "note": "Zkeptitle walnut"}, {"title": "THE OPS", "note": "Ops kept"}]
        pack = bootpack.generate(self.v, "partner", "ops", cfg, lambda: "zcodex words", wall=("ops",))
        self.assertNotIn("WALNUT", pack); self.assertNotIn("zcodex", pack); self.assertIn("## THE OPS", pack)
        whole = bootpack.generate(self.v, "partner", None, cfg, lambda: "zcodex words")
        self.assertIn("## THE WALNUT", whole); self.assertIn("zcodex words", whole)

    def test_a_handoff_from_before_whose_note_is_gone_is_not_shown(self):
        path = os.path.join(self.d, "_ledger", "handoffs.jsonl")
        with open(path, "a") as f:
            f.write(json.dumps({"ts": "2026-12-01T00:00:00Z", "usage_pct": 90, "trigger": "planned", "cut": "zcutold", "actor": "x", "note_id": "gone"}) + "\n")
        self.assertNotIn("zcut", self.call(self.key(), "bootpack", {})[1])


class WithNoWall(Wall):
    def test_the_whole_pack_and_the_whole_rewind(self):
        s = make_server(self.d, MAGNEMO_AGENT="dev-agent")
        pack = self.call(s, "bootpack", {})[1]
        for w in ("zcutline", "zlatereason", "Saves: zsavename", "Since \u201czsavename\u201d"):
            self.assertIn(w, pack)
        self.assertIn("Rewound to", self.call(s, "rewind", {"save": "zsavename", "confirm": True})[1])
        self.call(s, "handoff", {"usage": 90, "trigger": "planned", "cut": "c"})
        self.assertEqual(handoff.entries(self.v)[-1]["partition"], "dev")


if __name__ == "__main__":
    unittest.main()
