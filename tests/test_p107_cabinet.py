"""P-107 · THE CABINET: the starter Charter, the fold (items 1 and 2)."""
import datetime as dt, json, os, subprocess, sys, tempfile, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from magnemo.vault import Vault
from magnemo.governance import Governance, TrustLedger
from magnemo import cabinet, bootpack, desk, handoff


def _env(**kw):
    e = {k: v for k, v in os.environ.items() if not k.startswith(("MAGNEMO_", "MEMOS_"))}
    e.update(PYTHONPATH=ROOT, **kw)
    return e


class StarterCharter(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.vp = os.path.join(self.d, "vault")
        self.vf = os.path.join(self.d, "vaults.json")

    def init(self):
        return subprocess.run([sys.executable, "-m", "magnemo.cli", "init", self.vp], capture_output=True, text=True,
                              cwd=self.d, env=_env(MAGNEMO_VAULTS_FILE=self.vf))

    def test_init_stages_one_charter_and_says_so_first(self):
        r = self.init()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[0], cabinet.INIT_LINE)
        v = Vault(self.vp)
        staged = v.staged()
        self.assertEqual([n.title for n in staged], ["Charter"])
        n = staged[0]
        self.assertEqual(n.status, "staged")
        self.assertIn("Who your agent is. The first memory it ever reads, in your voice.", n.body)
        self.assertEqual(n.body.count("\n- "), 3)                       # three lines to fill
        self.assertIn("becomes yours when you say “keep the charter”", n.body)
        self.assertEqual(v.canonical(), [])                             # never canon
        r2 = self.init()                                                # once: a second init stages nothing
        self.assertNotIn(cabinet.INIT_LINE, r2.stdout)
        self.assertEqual(len(Vault(self.vp).staged()), 1)

    def test_the_charter_is_not_the_pile_and_has_its_own_line(self):
        self.init()
        v = Vault(self.vp)
        self.assertEqual(desk.waiting(v), [])
        pack = bootpack.generate(v)
        self.assertIn("Charter: staged, not yet yours — say “keep the charter”, or write your own.", pack)
        self.assertNotIn("CHARTER NOT YET PROMOTED", pack)
        self.assertNotIn("Who I am, and what I call you", pack.split("## GATES")[0])
        self.assertIn("Review queue: 0 waiting · 0 held", pack)

    def test_keep_makes_it_theirs_and_the_boot_pack_opens_on_their_words(self):
        self.init()
        v = Vault(self.vp)
        g = Governance(v)
        starter = cabinet.charters_waiting(v)[0]
        mine = g.agent_write(title="Charter", body="I am Priya; you are Kit. This repo ships the billing API. Small diffs, tests first.",
                             partition=starter.partition, store=starter.store, author="kit", source="the chat",
                             tags="charter", supersedes=starter.id)
        self.assertEqual(len(cabinet.charters_waiting(v)), 2)
        g.promote(mine.id, "founder", "approved in the chat", answered_by="chat-text:claude-code · unverified")
        pack = bootpack.generate(v)
        charter = pack.split("## THE CHARTER")[1].split("## GATES")[0]
        self.assertIn("I am Priya; you are Kit.", charter)
        self.assertNotIn("not yet yours", charter)
        self.assertEqual(v.read(starter.id).status, "archived")          # the starter steps aside, kept on the record
        self.assertEqual(cabinet.charters_waiting(v), [])
        # a note about the Charter is an ordinary note: it stays in the pile (D1's finding)
        about = g.agent_write(title="Decision: Charter kept in Dana's words", body="d", partition="dev", store="decisions",
                              author="kit", source="s", tags="decision,charter")
        self.assertEqual([n.id for n in desk.waiting(v)], [about.id])
        # a new Charter staged after one is kept: named under the kept one, never served, never in the pile
        newer = g.agent_write(title="Charter", body="I am Priya; you are Kit; now also the docs site.", partition=starter.partition,
                              store=starter.store, author="kit", source="s", tags="charter", supersedes=mine.id)
        pack = bootpack.generate(v).split("## GATES")[0]
        self.assertIn(cabinet.NEW_CHARTER_LINE, pack)
        self.assertNotIn("now also the docs site", pack)
        self.assertEqual([n.id for n in desk.waiting(v)], [about.id])


class Pending(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.vp = os.path.join(self.d, "vault")
        Vault(self.vp).init()
        cabinet.stage_starter_charter(Vault(self.vp))
        os.environ["MAGNEMO_VAULT"], os.environ["MAGNEMO_AGENT"] = self.vp, "kit"
        from magnemo.mcp import MemoryServer
        self.s = MemoryServer()

    def tearDown(self):
        os.environ.pop("MAGNEMO_VAULT", None); os.environ.pop("MAGNEMO_AGENT", None)

    def test_pending_names_the_charter_and_keep_all_leaves_it(self):
        p = json.loads(self.s.t_pending({}))
        self.assertEqual(p["header"], "0 waiting · 0 held")
        self.assertEqual(p["charter"]["line"], cabinet.CHARTER_LINE)
        self.assertTrue(p["say"].startswith("Your Charter is a blank page"))
        self.s.gov.agent_write(title="step 1", body="Python 3.12.", partition="dev", store="knowledge", author="kit", source="s")
        p = json.loads(self.s.t_pending({}))
        self.assertEqual(p["say"], "1 note staged since you left. keep all / pick / later. " + cabinet.CHARTER_WITH)
        self.assertNotIn("keep all never", json.dumps(p))
        out = self.s.keep_all()
        self.assertIn("kept 1 of the 1 waiting", out)
        self.assertEqual(len(cabinet.charters_waiting(self.s.vault)), 1)  # keep all never keeps a Charter
        cid = cabinet.charters_waiting(self.s.vault)[0].id
        self.assertTrue(self.s.t_keep({"note": cid[-8:], "words": "keep the charter"}).startswith("Not kept."))   # P-113: a blank page
        mine = self.s.gov.agent_write(title="Charter", body="I am Priya; you are Kit.", partition="ops", store="style", author="kit",
                                      source="s", tags="charter", supersedes=cid)
        self.assertTrue(self.s.t_keep({"note": mine.id}).startswith("Not kept."))                                # a bare keep
        self.assertFalse(cabinet.charter_kept(self.s.vault))
        self.assertTrue(self.s.t_keep({"note": mine.id, "words": "yes, keep the charter"}).startswith("Kept."))
        self.assertEqual(self.s.vault.read(cid).status, "archived")
        self.assertTrue(cabinet.charter_kept(self.s.vault))
        self.assertNotIn("charter", json.loads(self.s.t_pending({})))


class Fold(unittest.TestCase):
    def setUp(self):
        self.vp = os.path.join(tempfile.mkdtemp(), "vault")
        self.v = Vault(self.vp); self.v.init()
        self.g = Governance(self.v)
        self.L = TrustLedger(self.v)

    def _utc(self, d: dt.date, hour=12):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.mktime((d.year, d.month, d.day, hour, 0, 0, 0, 0, -1))))

    def _note(self, title, d, part="dev"):
        n = self.g.agent_write(title=title, body=title + ".", partition=part, store="knowledge", author="kit", source="s")
        n.written = self._utc(d, 9); self.v.rewrite(n)
        return n

    def test_periods(self):
        day = dt.date(2026, 10, 29)
        self.assertEqual(cabinet.period_of("daily", day)["id"], "daily-2026-10-29")
        w = cabinet.period_of("weekly", day)
        self.assertEqual((w["id"], w["first"], w["last"]), ("weekly-2026-W44", dt.date(2026, 10, 26), dt.date(2026, 11, 1)))
        self.assertEqual(cabinet.period_of("monthly", day)["id"], "monthly-2026-10")
        q = cabinet.period_of("quarterly", day)
        self.assertEqual((q["id"], q["label"]), ("quarterly-2026-Q4", "Q4 2026 (Oct–Dec)"))
        self.assertEqual(cabinet.period_of("quarterly", dt.date(2026, 2, 3))["label"], "Q1 2026 (Jan–Mar)")

    def test_a_week_folded_equals_the_ledger(self):
        mon = dt.date(2026, 10, 19)
        a, b, c, d = (self._note(t, mon + dt.timedelta(days=i)) for i, t in enumerate(("A", "B", "C", "D")))
        e = self._note("E outside", mon + dt.timedelta(days=8))
        for n, i, verdict in ((a, 1, "approved"), (b, 2, "approved"), (c, 3, "rejected"), (e, 9, "approved")):
            self.L.record("memory.promote", verdict, "founder", n.id, "", ts=self._utc(mon + dt.timedelta(days=i), 15),
                          door="chat-text", verification="unverified" if n is b else "verified")
        self.L.record("cabinet.mark", "marked", "founder", "v0.6.12 built", ts=self._utc(mon + dt.timedelta(days=4), 18))
        self.L.record("trust.event", "success", "founder", "kit", ts=self._utc(mon + dt.timedelta(days=1), 15), kind="success")
        with open(os.path.join(self.vp, "_ledger", "handoffs.jsonl"), "a") as f:
            f.write(json.dumps({"ts": self._utc(mon + dt.timedelta(days=2), 20), "usage_pct": 88, "trigger": "planned"}) + "\n")
        out = cabinet.fold(self.v, "weekly", mon + dt.timedelta(days=3), by="terminal", now=time.time())
        g = out["gather"]
        self.assertEqual(g["id"], "weekly-2026-W43")
        self.assertEqual([x[1] for x in g["kept"]], ["A", "B"])
        self.assertEqual([x[1] for x in g["dropped"]], ["C"])
        self.assertEqual((g["waiting"], g["held"]), (1, 0))             # D, at the end of the week (E came after)
        self.assertEqual(len(g["handoffs"]), 1)
        self.assertEqual([m[0] for m in g["marks"]], ["v0.6.12 built"])
        self.assertEqual(g["trust"], {"success": 1})
        self.assertEqual(g["partitions"]["dev"], {"staged": 4, "kept": 2, "dropped": 1})
        self.assertTrue(out["path"].endswith(os.path.join("receipts", "folds", "weekly-2026-W43.md")))
        text = open(out["path"]).read()
        self.assertIn("status: receipt", text)
        self.assertIn("- Kept: 2 (1 by a yes in the chat) — “A”, “B”", text)
        self.assertIn("- Still waiting at the end of the period: 1 waiting · 0 held", text)
        line = [e for e in self.L.entries() if e["action_class"] == "cabinet.fold"][-1]
        self.assertEqual((line["verdict"], line["subject"], line["complete"]), ("weekly", "weekly-2026-W43", True))
        self.assertNotIn("fold", {n.title.split(":")[0].lower() for n in self.v.staged()})   # a fold is not staged

    def test_the_daily_fold_fires_once_across_a_day_boundary(self):
        today = dt.date.today()
        y = today - dt.timedelta(days=1)
        n = self._note("yesterday's note", y)
        self.L.record("memory.promote", "approved", "founder", n.id, "", ts=self._utc(y, 14))
        noon = time.mktime((today.year, today.month, today.day, 12, 0, 0, 0, 0, -1))
        self.assertEqual(cabinet.auto_daily(self.v, now=noon), [f"daily-{y.isoformat()}"])
        self.assertEqual(cabinet.auto_daily(self.v, now=noon), [])        # not twice
        self.assertEqual(cabinet.auto_daily(self.v, now=noon + 3600), [])
        tomorrow = time.mktime(((today + dt.timedelta(days=1)).year, (today + dt.timedelta(days=1)).month,
                                (today + dt.timedelta(days=1)).day, 9, 0, 0, 0, 0, -1))
        handoff.record(self.v, 50, "planned", actor="kit")                  # today now has activity
        self.assertEqual(cabinet.auto_daily(self.v, now=tomorrow), [f"daily-{today.isoformat()}"])
        self.assertEqual(cabinet.auto_daily(self.v, now=tomorrow), [])

    def test_a_handoff_folds_with_no_hand(self):
        y = dt.date.today() - dt.timedelta(days=1)
        n = self._note("y", y)
        self.L.record("memory.promote", "approved", "founder", n.id, "", ts=self._utc(y, 14))
        handoff.record(self.v, 70, "planned", actor="kit")
        self.assertTrue(os.path.exists(os.path.join(self.vp, "receipts", "folds", f"daily-{y.isoformat()}.md")))
        handoff.record(self.v, 80, "planned", actor="kit")
        self.assertEqual(sum(1 for e in cabinet.folds(self.v) if e["subject"] == f"daily-{y.isoformat()}"), 1)

    def test_cli_fold(self):
        r = subprocess.run([sys.executable, "-m", "magnemo.cli", "fold", "monthly", "--for", "2026-10-03", self.vp],
                           capture_output=True, text=True, env=_env(), cwd=ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Folded October 2026", r.stdout)
        self.assertTrue(os.path.exists(os.path.join(self.vp, "receipts", "folds", "monthly-2026-10.md")))
        r = subprocess.run([sys.executable, "-m", "magnemo.cli", "fold", "daily", "--for", "Oct 3", self.vp],
                           capture_output=True, text=True, env=_env(), cwd=ROOT)
        self.assertEqual(r.returncode, 2)


class Mark(unittest.TestCase):
    def setUp(self):
        self.vp = os.path.join(tempfile.mkdtemp(), "vault")
        self.v = Vault(self.vp); self.v.init()

    def cli(self, *args, tty=False, **env):
        cmd = [sys.executable, "-m", "magnemo.cli", *args]
        if not tty:
            return subprocess.run(cmd, capture_output=True, text=True, input="", env=_env(**env), cwd=ROOT, timeout=60)
        import pty
        lead, follow = pty.openpty()
        try:
            return subprocess.run(cmd, stdin=follow, capture_output=True, text=True, env=_env(**env), cwd=ROOT, timeout=60)
        finally:
            os.close(lead); os.close(follow)

    def test_a_seat_is_refused_and_a_person_marks(self):
        r = self.cli("mark", "v0.6.12 built", self.vp, MAGNEMO_AGENT="kit")
        self.assertEqual(r.returncode, 3)
        self.assertIn("This mark is the keyholder's. At their own terminal: magnemo mark", r.stdout)
        self.assertEqual(cabinet.marks(self.v), [])
        refused = [e for e in TrustLedger(self.v).entries() if e["action_class"] == "judgment.refused"]
        self.assertEqual(refused[-1]["verb"], "mark")
        r = self.cli("mark", "v0.6.12 built", self.vp)                     # an agent's shell: no terminal
        self.assertEqual(r.returncode, 3)
        r = self.cli("mark", "v0.6.12 built", self.vp, tty=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Marked “v0.6.12 built”", r.stdout)
        m = cabinet.last_mark(self.v)
        self.assertEqual((m["subject"], m["actor"], m["ran_by"]), ("v0.6.12 built", "founder", "terminal"))

    def test_since_the_last_mark(self):
        g = Governance(self.v)
        a = g.agent_write(title="before", body="b", partition="dev", store="knowledge", author="kit", source="s")
        g.promote(a.id, "founder")
        cabinet.mark(self.v, "the cut", "founder")
        time.sleep(1.1)
        b = g.agent_write(title="after", body="b", partition="dev", store="knowledge", author="kit", source="s")
        g.promote(b.id, "founder")
        g.agent_write(title="waits", body="w", partition="dev", store="knowledge", author="kit", source="s")
        line = cabinet.since_line(self.v)
        self.assertRegex(line, r"^Since “the cut” \(.+\): 1 kept · 1 waiting$")
        self.assertIn(line, bootpack.generate(self.v))
        os.environ["MAGNEMO_VAULT"] = self.vp
        try:
            from magnemo.mcp import MemoryServer
            self.assertEqual(json.loads(MemoryServer().t_pending({}))["since"], line)
        finally:
            os.environ.pop("MAGNEMO_VAULT", None)
        with self.assertRaises(ValueError):
            cabinet.mark(self.v, "   ", "founder")


class Index(unittest.TestCase):
    def test_the_map(self):
        vp = os.path.join(tempfile.mkdtemp(), "vault")
        v = Vault(vp); v.init(); cabinet.stage_starter_charter(v)
        g = Governance(v)
        a = g.agent_write(title="Billing API uses idempotency keys", body="x", partition="dev", store="decisions",
                          author="kit", source="s", tags="open")
        g.promote(a.id, "founder")
        cabinet.mark(v, "first release", "founder")
        handoff.record(v, 60, "planned", actor="kit")
        self.assertIsNone(cabinet.index_as_of(v))
        self.assertNotIn("The map:", bootpack.generate(v))
        cabinet.fold(v, "monthly")
        text = open(os.path.join(vp, "_index", "INDEX.md")).read()      # the fold wrote the map
        for want in ("# INDEX — the map of the record, by time", "| dev | 1 | 0 | 0 | 0 | 0 | 0 |",
                     "Charter: staged, not yet yours", "1. ", "“first release”", "## Folds (1)", "### monthly",
                     "receipts/folds/monthly-", "## Last handoff", "## Open threads (1)", "## Month by month",
                     "- Kept: “Billing API uses idempotency keys”"):
            self.assertIn(want, text)
        asof = cabinet.index_as_of(v)
        self.assertRegex(asof, r"^[A-Z][a-z]{2} \d{1,2}, \d{4}$")
        pack = bootpack.generate(v)
        after = pack.split("## THE CHARTER")[1]
        self.assertIn(f"The map: _index/INDEX.md, as of {asof}.", after.split("## GATES")[0])
        self.assertEqual(cabinet.render_index(v), cabinet.render_index(v))   # no clock inside
        self.assertIn("scope: dev", cabinet.render_index(v, "dev"))
        with self.assertRaises(ValueError):
            cabinet.render_index(v, "nope")


class NamedVaults(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.reg = os.path.join(self.d, "vaults.json")

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "magnemo.cli", *args], capture_output=True, text=True, input="",
                              env=_env(MAGNEMO_VAULTS_FILE=self.reg), cwd=self.d, timeout=60)

    def test_two_vaults_two_names(self):
        a, b = os.path.join(self.d, "billing", "vault"), os.path.join(self.d, "site", "vault")
        self.assertIn("Named 'billing'", self.cli("init", a).stdout)
        self.assertIn("Named 'marketing'", self.cli("init", "--name", "marketing", b).stdout)
        out = self.cli("vaults").stdout
        self.assertIn("billing", out); self.assertIn("marketing", out); self.assertIn("last fold: none", out)
        r = self.cli("fold", "daily", "--vault", "marketing")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.listdir(os.path.join(b, "receipts", "folds")))
        self.assertFalse(os.path.exists(os.path.join(a, "receipts")))
        self.assertIn("last fold: daily-", self.cli("vaults").stdout)
        r = self.cli("index", "--vault", "nobody")
        self.assertEqual(r.returncode, 1); self.assertIn("No vault named 'nobody' (known: billing, marketing)", r.stdout)
        self.assertEqual(self.cli("init", a).stdout.count("Named 'billing'"), 1)   # the same path keeps its name
        self.assertEqual(sorted(json.load(open(self.reg))["vaults"]), ["billing", "marketing"])

    def test_a_temp_vault_is_never_named_without_a_registry_file(self):
        home = tempfile.mkdtemp()
        e = _env(HOME=home)
        r = subprocess.run([sys.executable, "-m", "magnemo.cli", "init", os.path.join(self.d, "x", "vault")],
                           capture_output=True, text=True, input="", env=e, cwd=self.d, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Named", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(home, ".magnemo")))

    def test_a_bare_init_in_a_temp_folder_never_writes_the_real_vaults_file(self):
        # The rider: the person's own ~/.magnemo/vaults.json, the real HOME, no registry file named, `magnemo init`
        # with no path from inside a temporary folder. The file is exactly as it was before (absent stays absent).
        real = os.path.join(os.path.expanduser("~"), ".magnemo", "vaults.json")
        def state():
            return open(real, "rb").read() if os.path.exists(real) else None
        before = state()
        r = subprocess.run([sys.executable, "-m", "magnemo.cli", "init"], capture_output=True, text=True, input="",
                           env=_env(), cwd=self.d, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isdir(os.path.join(self.d, "vault")))
        self.assertNotIn("Named", r.stdout)
        self.assertEqual(state(), before)


class AsOf(unittest.TestCase):
    def test_replay(self):
        vp = os.path.join(tempfile.mkdtemp(), "vault")
        v = Vault(vp); v.init()
        g, L = Governance(v), TrustLedger(v)
        def kept(title, ts, supersedes=""):
            n = g.agent_write(title=title, body=title + " body.", partition="dev", store="knowledge", author="kit",
                              source="s", supersedes=supersedes)
            g.promote(n.id, "founder")
            entries = [json.loads(l) for l in open(L.path)]
            for e in entries:
                if e.get("subject") == n.id and e["action_class"] in ("memory.promote", "trust.event"):
                    e["ts"] = ts
            with open(L.path, "w") as f:
                f.write("".join(json.dumps(e) + "\n" for e in entries))
            return n
        a = kept("Old rule", "2026-10-10T17:00:00Z")
        b = kept("Kept Oct 24", "2026-10-24T17:00:00Z")
        c = kept("New rule", "2026-10-22T17:00:00Z", supersedes=a.id)
        seeded = g.agent_write(title="Seeded before the ledger", body="s", partition="dev", store="knowledge", author="kit", source="s")
        seeded.status, seeded.reviewed_at, seeded.reviewed_by = "canonical", "2026-09-01T00:00:00Z", "founder"
        v._place_canonical(seeded)
        titles = lambda when, q="": [n.title for n, _, _ in cabinet.asof(v, when, q)["rows"]]
        self.assertEqual(titles("2026-10-20"), ["Seeded before the ledger", "Old rule"])
        self.assertNotIn("Kept Oct 24", titles("2026-10-20"))
        self.assertEqual(titles("2026-10-23"), ["Seeded before the ledger", "New rule"])
        self.assertEqual(titles("2026-10-25"), ["Seeded before the ledger", "New rule", "Kept Oct 24"])
        self.assertEqual(titles("2026-10-25", "rule"), ["New rule"])
        old = v.read(a.id)
        self.assertIn("superseded by", old.body)
        self.assertNotIn("superseded by", cabinet.body_as_of(old.body, cabinet.parse_moment("2026-10-20")))
        r = subprocess.run([sys.executable, "-m", "magnemo.cli", "asof", "2026-10-20", "--full", "--vault", vp],
                           capture_output=True, text=True, env=_env(), cwd=ROOT, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Canon as of", r.stdout); self.assertIn("2 notes", r.stdout); self.assertIn("Old rule body.", r.stdout)
        self.assertNotIn("superseded by", r.stdout)
        self.assertEqual(subprocess.run([sys.executable, "-m", "magnemo.cli", "asof", "last week", "--vault", vp],
                                        capture_output=True, text=True, env=_env(), cwd=ROOT).returncode, 2)


if __name__ == "__main__":
    unittest.main()
