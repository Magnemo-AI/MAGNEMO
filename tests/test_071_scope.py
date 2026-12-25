"""0.7.1 · the read-scope audit (the class of flaw where a client allowed to read can write) and a scope
per door key. A read key is offered the three tools that read and is refused every tool that writes, by any of its
names, before the tool is looked up; partitions wall a key's reads, stages, keeps and drops; keep and drop hold the
scope wall on every transport; a strict vault's Charter-only key drops nothing. Also: the Origin list, the nine tools'
annotations."""
import json, os, shutil, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from magnemo.vault import Vault
from magnemo import door as D, mcp
from magnemo.config import set_strict
from test_mcp import make_server
from test_door import Base

WRITES = ("stage", "keep", "drop", "handoff", "save", "rewind", "approve", "reject")


def staged(v, part="dev", store="knowledge", title="a note", agent="drill"):
    s = make_server(v.root, MAGNEMO_AGENT=agent)
    r = s.handle({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "stage", "arguments": {
        "note": {"title": title, "body": "a plain body for " + title, "partition": part, "store": store},
        "provenance": {"source": "drill"}}}})
    assert not r["result"]["isError"], r
    return [n for n in v.staged() if n.title == title][-1]


def call(s, name, args, rid=2):
    r = s.handle({"jsonrpc": "2.0", "id": rid, "method": "tools/call", "params": {"name": name, "arguments": args}})
    return r["result"]["isError"], r["result"]["content"][0]["text"]


class TheKeyScope(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(); os.environ["MAGNEMO_HOME"] = self.home
        self.d = tempfile.mkdtemp(); self.v = Vault(self.d); self.v.init()

    def tearDown(self):
        os.environ.pop("MAGNEMO_HOME", None)
        shutil.rmtree(self.d, ignore_errors=True); shutil.rmtree(self.home, ignore_errors=True)

    def session(self, name):
        s = D.make_session(self.d, name)
        s.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25",
                  "capabilities": {}, "clientInfo": {"name": "drill-client", "version": "1"}}})
        return s

    def test_a_read_key_s_call_never_sets_the_rules_going(self):
        from magnemo import rules
        rules.start(self.v)
        n = staged(self.v, store="notes"); n.written = "2026-01-01T00:00:00Z"; self.v.rewrite(n)
        D.key_new(self.v, "reader", scope="read")
        self.assertFalse(call(self.session("reader"), "retrieve", {"query": "plain"})[0])
        self.assertEqual(self.v.read(n.id).status, "staged")
        D.key_new(self.v, "writer")
        call(self.session("writer"), "retrieve", {"query": "plain"})
        self.assertEqual(self.v.read(n.id).status, "archived")

    def test_a_read_key_is_offered_the_three_tools_that_read(self):
        D.key_new(self.v, "reader", scope="read")
        s = self.session("reader")
        names = [t["name"] for t in s.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]]
        self.assertEqual(sorted(names), sorted(D.READ_TOOLS))

    def test_a_read_key_is_refused_every_tool_that_writes_by_any_name_and_nothing_changes(self):
        n = staged(self.v)
        D.key_new(self.v, "reader", scope="read")
        s = self.session("reader")
        before = sorted(os.listdir(os.path.join(self.d, "_staging")))
        args = {"stage": {"note": {"title": "x", "body": "y", "partition": "dev", "store": "knowledge"}, "provenance": {"source": "s"}},
                "keep": {"note": n.id}, "approve": {"note": n.id}, "drop": {"note": n.id}, "reject": {"note": n.id},
                "handoff": {"usage": 50, "trigger": "manual"}, "save": {"name": "a point"}, "rewind": {"save": "a point", "confirm": True}}
        for name in WRITES:
            err, text = call(s, name, args[name])
            self.assertTrue(err, name)
            self.assertIn("reads only", text, name)
        self.assertEqual(sorted(os.listdir(os.path.join(self.d, "_staging"))), before)
        self.assertEqual([x.status for x in self.v.staged() if x.id == n.id], ["staged"])
        with open(os.path.join(self.d, "_ledger", "trust_ledger.jsonl"), encoding="utf-8") as f:
            led = f.read()
        self.assertEqual(led.count('"door.scope"'), len(WRITES))
        self.assertIn('"subject": "keep"', led)                    # approve is ledgered as the tool it names

    def test_a_read_key_still_reads(self):
        D.key_new(self.v, "reader", scope="read")
        s = self.session("reader")
        self.assertFalse(call(s, "pending", {})[0])
        self.assertFalse(call(s, "bootpack", {})[0])
        self.assertFalse(call(s, "retrieve", {"query": "anything"})[0])

    def test_partitions_wall_reads_stages_keeps_and_drops(self):
        ops = staged(self.v, "ops", "knowledge", "an ops note")
        dev = staged(self.v, "dev", "knowledge", "a dev note")
        D.key_new(self.v, "dev-agent", partitions="dev")
        s = self.session("dev-agent")
        err, text = call(s, "stage", {"note": {"title": "x", "body": "y", "partition": "ops", "store": "knowledge"},
                                      "provenance": {"source": "s"}})
        self.assertTrue(err); self.assertIn("may not stage into partition 'ops'", text)
        for verb in ("keep", "drop"):
            err, text = call(s, verb, {"note": ops.id})
            self.assertTrue(err, verb); self.assertIn("SCOPE WALL", text)
        self.assertEqual([x.status for x in self.v.staged() if x.id == ops.id], ["staged"])
        rows = json.loads(call(s, "pending", {})[1])
        self.assertEqual([r["id"] for r in rows["notes"]], [dev.id])
        self.assertIn("scope_wall", rows)
        err, text = call(s, "retrieve", {"query": "ops", "scope": "ops"})
        self.assertTrue(err); self.assertIn("SCOPE WALL", text)
        err, text = call(s, "keep", {"note": "all"})
        self.assertFalse(err); self.assertIn("1 outside this agent's scope, not touched", text)
        self.assertEqual([x.status for x in self.v.staged() if x.id == ops.id], ["staged"])

    def test_on_a_strict_vault_the_charter_only_key_drops_nothing(self):
        n = staged(self.v)
        set_strict(self.d)
        D.key_new(self.v, "claude-code")
        s = self.session("claude-code")
        err, text = call(s, "drop", {"note": n.id})
        self.assertTrue(err); self.assertIn("SCOPE WALL", text)
        self.assertEqual([x.status for x in self.v.staged() if x.id == n.id], ["staged"])

    def test_on_a_strict_vault_declared_partitions_are_served(self):
        set_strict(self.d)
        D.key_new(self.v, "dev-reader", scope="read", partitions="dev")
        s = self.session("dev-reader")
        self.assertEqual(tuple(s.read_scope), ("dev",))
        self.assertEqual(s.write_partitions, ())

    def test_a_key_made_before_0_7_1_reads_and_stages_everywhere_as_it_did(self):
        D.key_new(self.v, "old")
        keys = D.load_keys(self.d)
        for f in ("scope", "partitions"):
            keys["old"].pop(f)
        D._save_keys(self.d, keys)
        s = self.session("old")
        self.assertEqual(s.scope, "write")
        self.assertEqual(set(s.write_partitions), set(self.v.partitions))
        self.assertIn("reads and stages · every partition", D.key_scopes(self.v)["old"])

    def test_a_bad_scope_or_partition_is_refused_in_plain_words(self):
        with self.assertRaises(D.DoorError):
            D.key_new(self.v, "x", scope="admin")
        with self.assertRaises(D.DoorError) as e:
            D.key_new(self.v, "y", partitions="nowhere")
        self.assertIn("names no partition", str(e.exception))
        self.assertNotIn("x", D.load_keys(self.d)); self.assertNotIn("y", D.load_keys(self.d))

    def test_the_scope_is_ledgered_when_the_key_is_made_and_the_key_is_not(self):
        key = D.key_new(self.v, "reader", scope="read", partitions="dev")
        with open(os.path.join(self.d, "_ledger", "trust_ledger.jsonl"), encoding="utf-8") as f:
            led = f.read()
        self.assertIn("reads only · dev", " ".join(json.loads(ln)["detail"] for ln in led.splitlines()))
        self.assertNotIn(key, led)


class TheStdioWall(unittest.TestCase):
    """The same wall on the local server: an agent with a narrow MAGNEMO_SCOPE keeps and drops nothing outside it."""
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.v = Vault(self.d); self.v.init()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_keep_and_drop_outside_the_scope_are_refused_and_pending_shows_no_first_line(self):
        ops = staged(self.v, "ops", "knowledge", "an ops note")
        s = make_server(self.d, MAGNEMO_AGENT="dev-seat", MAGNEMO_SCOPE="dev", MAGNEMO_PARTITIONS="dev")
        for verb in ("keep", "drop", "approve", "reject"):
            err, text = call(s, verb, {"note": ops.id})
            self.assertTrue(err, verb); self.assertIn("SCOPE WALL", text)
        rows = json.loads(call(s, "pending", {})[1])
        self.assertEqual(rows["notes"], [])
        self.assertNotIn("an ops note", json.dumps(rows))
        self.assertEqual([x.status for x in self.v.staged() if x.id == ops.id], ["staged"])


class TheOrigin(Base):
    def test_chatgpt_is_off_the_list_claude_ai_is_on_it(self):
        body = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
        for o in ("https://chatgpt.com", "https://chat.openai.com"):
            self.assertEqual(self.call(body, headers={"Origin": o})[0], 403, o)
        self.assertEqual(self.call(body, headers={"Origin": "https://claude.ai"})[0], 200)
        self.assertEqual(D.KNOWN_ORIGINS, ("https://claude.ai",))


class TheAnnotations(unittest.TestCase):
    def test_all_nine_carry_a_title_and_the_two_hints_read_only_is_the_three_nothing_destructive(self):
        spec = mcp.tools_spec()
        self.assertEqual(len(spec), 9)
        ro = set()
        for t in spec:
            a = t["annotations"]
            self.assertTrue(a.get("title"), t["name"])
            self.assertIn("readOnlyHint", a, t["name"]); self.assertIn("destructiveHint", a, t["name"])
            self.assertIs(a["destructiveHint"], False, t["name"])
            if a["readOnlyHint"]:
                ro.add(t["name"])
        self.assertEqual(ro, set(D.READ_TOOLS))
        titles = {t["name"]: t["annotations"]["title"] for t in spec}
        self.assertIn("deletes nothing", titles["rewind"])
        self.assertIn("not deleted", titles["drop"])


if __name__ == "__main__":
    unittest.main()
