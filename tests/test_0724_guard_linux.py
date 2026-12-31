"""0.7.2.4 · the guard on Linux. There the lock is the file's own write permission, and the engine opens one file for one
write and locks it again, as it does with a Mac's flags. On Linux these run on the real thing; on a Mac the guard is told
it is on Linux, and the owner's rules for a read-only file are the same."""
import contextlib, json, os, shutil, stat, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from magnemo import chest, guard
from magnemo.config import config_path
from magnemo.governance import Governance, TrustLedger
from magnemo.room import open_room
from magnemo.safewrite import put
from magnemo.seats import set_seat
from magnemo.vault import Vault

ROOT = hasattr(os, "geteuid") and os.geteuid() == 0


class _Linux:
    platform = "linux"

    def __getattr__(self, k):
        return getattr(sys, k)


def mode(p):
    return stat.S_IMODE(os.stat(p).st_mode)


class TheGuardOnLinux(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(self._clear)
        if sys.platform == "darwin":
            p = mock.patch.object(guard, "sys", _Linux()); p.start(); self.addCleanup(p.stop)
        self.v = Vault(self.tmp + "/vault"); self.v.init(); self.g = Governance(self.v)
        self.a = self.keep("Price", "the price is forty")

    def _clear(self):
        for d, _, fs in os.walk(self.tmp):
            for f in fs:
                if not os.path.islink(os.path.join(d, f)):
                    os.chmod(os.path.join(d, f), 0o644)
        shutil.rmtree(self.tmp)

    def write(self, title, body, sup=None):
        return self.g.agent_write(title=title, body=body, partition="dev", store="notes", author="agent", source="d", supersedes=sup)

    def keep(self, title, body, sup=None):
        return self.g.promote(self.write(title, body, sup).id, "founder", "yes")

    def path(self, n):
        return self.v.find(n.id)

    def served(self):
        return sorted(n.body.strip().split("\n")[0] for n in self.v.canonical())

    def yes_lines(self, n):
        return sum(e["subject"] == n.id and e["verdict"] == "approved" for e in TrustLedger(self.v).entries("memory.promote"))

    def test_the_guard_goes_on_twice(self):
        guard.on(self.v, "founder"); st = guard.on(self.v, "founder")
        self.assertTrue(st["active"]); self.assertTrue(guard.active(self.v.root))
        for p in guard.guarded_files(self.v) + [guard._state_path(self.v.root)]:
            self.assertFalse(mode(p) & 0o222, p)

    def test_a_note_that_replaces_another_is_kept(self):
        guard.on(self.v, "founder")
        b = self.keep("Price", "the price is fifty", self.a.id)
        self.assertEqual(self.served(), ["the price is fifty"])
        self.assertEqual(self.yes_lines(b), 1)
        old = self.v.read(self.a.id)
        self.assertEqual(old.status, "archived"); self.assertIn("the price is forty", old.body)
        self.assertEqual([n.id for n in self.v.staged()], [])
        self.assertFalse(mode(self.path(self.a)) & 0o222)          # locked again after the write

    def test_the_other_acts(self):
        waits = self.write("Waits", "this one waits")
        guard.on(self.v, "founder")
        self.g.promote(waits.id, "founder", "yes"); self.keep("Color", "green")
        no = self.write("No", "refuse me"); self.g.reject(no.id, "founder", "no")
        self.assertEqual(self.v.read(no.id).status, "rejected")
        set_seat(self.v, "cc", ["cc-*"], "founder", "why")
        open_room(self.v, "r1", ["cc", "founder"], "founder")
        cfg = os.path.join(self.v.root, "_config", "magnemo.json")
        self.assertFalse(mode(cfg) & 0o222)
        with open(cfg) as f:
            self.assertEqual(json.load(f)["inbox"]["seats"]["cc"], ["cc-*"])
        guard.off(self.v, "founder")
        self.assertFalse(guard.active(self.v.root))
        for p in guard.guarded_files(self.v):
            self.assertTrue(mode(p) & 0o200, p)
        self.assertEqual(self.served(), ["green", "the price is forty", "this one waits"])

    @unittest.skipIf(ROOT, "root writes to a read-only file")
    def test_a_script_is_still_refused(self):
        guard.on(self.v, "founder")
        with self.assertRaises(PermissionError):
            with open(self.path(self.a), "w") as f:
                f.write("boogie")
        self.assertIn("the price is forty", self.v.read(self.a.id).body)

    def test_a_write_that_fails_leaves_the_file_locked_and_whole(self):
        guard.on(self.v, "founder"); p = self.path(self.a)
        with open(p, "rb") as f:
            was = f.read()
        full = mock.patch.object(guard, "append", side_effect=OSError(28, "No space left on device"))
        with full, self.assertRaises(OSError):                      # and no room for a line on the guard's list either
            with guard.writable(self.v.root, p):
                raise OSError(28, "No space left on device")
        with open(p, "rb") as f:
            self.assertEqual(f.read(), was)
        self.assertFalse(mode(p) & 0o222)

    @unittest.skipIf(ROOT, "root writes to a read-only file")
    def test_a_lock_of_the_persons_own_is_not_the_guards(self):
        p = self.path(self.a); os.chmod(p, 0o444)                  # the guard is off: they made it read-only themselves
        with self.assertRaises(PermissionError):
            with guard.writable(self.v.root, p):
                put(p, "over it")
        self.assertEqual(mode(p), 0o444); self.assertIn("the price is forty", self.v.read(self.a.id).body)

    @unittest.skipIf(ROOT, "root writes to a read-only file")
    def test_a_link_opens_nothing_outside(self):
        mine = self.tmp + "/mine.txt"; put(mine, "mine"); os.chmod(mine, 0o444)
        ln = os.path.join(self.v.root, "dev", "notes", "link.md"); os.symlink(mine, ln)
        guard.on(self.v, "founder")
        with self.assertRaises(PermissionError):
            with guard.writable(self.v.root, ln):
                put(ln, "over it")
        self.assertEqual(mode(mine), 0o444)
        with open(mine) as f:
            self.assertEqual(f.read(), "mine")

    # ---- only the guard's own lock opens (the second look's findings, each with a test)
    def refused(self, path, data="over it"):
        with open(path, "rb") as f:
            was, m = f.read(), mode(path)
        with self.assertRaises(PermissionError):
            with guard.writable(self.v.root, path):
                put(path, data)
        with open(path, "rb") as f:
            self.assertEqual((f.read(), mode(path)), (was, m))

    def renders(self):
        p = config_path(self.v.root)
        with open(p) as f:
            cfg = json.load(f)
        cfg["render"] = {"root": ".."}
        put(p, json.dumps(cfg)); self.v = Vault(self.v.root); self.g = Governance(self.v)

    def page(self, body, rel, sup=None):
        n = self.write("Page", body, sup); n.extra["render"] = rel; self.v.rewrite(n)
        return self.g.promote(n.id, "founder", "yes")

    @unittest.skipIf(ROOT, "root writes to a read-only file")
    def test_a_page_of_the_persons_stays(self):
        self.renders(); os.makedirs(self.tmp + "/outside"); os.makedirs(self.v.root + "/pages")
        os.symlink(self.tmp + "/outside", self.tmp + "/docs")
        for mine in (self.tmp + "/MINE.md", self.tmp + "/outside/MINE.md", self.v.root + "/pages/plan.txt"):
            put(mine, "mine"); os.chmod(mine, 0o444)
        guard.on(self.v, "founder")
        for rel in ("MINE.md", "docs/MINE.md"):
            with self.assertRaises(PermissionError):
                self.page("the engine's words", rel)
        for mine in (self.tmp + "/MINE.md", self.tmp + "/docs/MINE.md", self.v.root + "/pages/plan.txt"):
            self.refused(mine)

    @unittest.skipIf(ROOT, "root writes to a read-only file")
    def test_a_render_of_ours_opens_and_a_page_put_in_its_place_does_not(self):
        self.renders(); n = self.page("one", "DOC.md"); doc = self.tmp + "/DOC.md"
        guard.on(self.v, "founder"); n = self.page("two", "DOC.md", n.id)
        with open(doc) as f:
            self.assertEqual(f.read(), "two\n")
        self.assertFalse(mode(doc) & 0o222)
        guard.restore(self.v, "DOC.md", by="founder")
        with open(doc) as f:
            self.assertEqual(f.read(), "one\n")
        os.remove(doc); put(doc, "a page of mine"); os.chmod(doc, 0o444)
        self.refused(doc)
        with self.assertRaises(PermissionError):
            guard.restore(self.v, "DOC.md", by="founder")

    @unittest.skipIf(ROOT, "root writes to a read-only file")
    def test_what_was_read_only_before_the_guard_stays_shut(self):
        p = self.path(self.a); os.chmod(p, 0o444)
        guard.on(self.v, "founder"); self.refused(p)
        guard.on(self.v, "founder"); self.refused(p)               # the second time asks nothing again
        b = self.keep("Other", "other"); self.assertTrue(mode(self.path(b)) & 0o200); guard.relock_new(self.v)
        q = self.v.root + "/dev/notes/mine.md"; put(q, "mine"); os.chmod(q, 0o444); guard.relock_new(self.v); self.refused(q)
        guard.off(self.v, "founder"); guard.on(self.v, "founder")
        self.keep("Price", "the price is fifty", self.a.id)        # the guard came down and unlocked it, as it always has

    def test_a_page_is_never_stuck(self):
        self.renders(); n = self.page("one", "DOC.md"); doc = self.tmp + "/DOC.md"
        with open(doc, "a") as f:
            f.write("a line of theirs\n")
        guard.on(self.v, "founder"); n = self.page("two", "DOC.md", n.id)                   # edited with the guard off
        TrustLedger(self.v).record("memory.render", "rendered", "x", "other", "DOC.md", new_sha256="0" * 64)
        n = self.page("three", "DOC.md", n.id)                                              # a line from another computer
        guard._write_down(self.v.root, doc); put_was = guard._sha(doc)
        with guard.writable(self.v.root, doc):                                              # two writers cross on one page
            put(doc, "from the other writer\n")
            guard.relock_new(self.v)
        self.assertNotEqual(guard._sha(doc), put_was); self.assertFalse(mode(doc) & 0o222)
        with open(os.path.join(self.v.root, guard.LOCKS_REL), "a") as f:
            f.write('{"file": ["cut sho\n[1]\n{}\n')
        n = self.page("four", "DOC.md", n.id)
        with open(doc) as f:
            self.assertEqual(f.read(), "four\n")

    def test_a_guard_on_since_before_the_list(self):
        self.renders(); n = self.page("one", "DOC.md"); guard.on(self.v, "founder")
        self.as_0723()
        n = self.page("two", "DOC.md", n.id); self.keep("Price", "the price is fifty", self.a.id)
        with open(self.tmp + "/DOC.md") as f:
            self.assertEqual(f.read(), "two\n")

    def as_0723(self):
        """The guard as 0.7.2.3 left it: on, the files read-only, nothing written down and no mark in its state."""
        os.remove(os.path.join(self.v.root, guard.LOCKS_REL)); st = guard._state_path(self.v.root); s = guard.state(self.v.root); del s["list"]
        os.chmod(st, 0o644); put(st, json.dumps(s)); os.chmod(st, 0o444)

    @unittest.skipIf(ROOT, "root writes to a read-only file")
    def test_a_restored_vault_opens_no_note_a_person_locked(self):
        guard.on(self.v, "founder"); rec = os.path.join(self.v.root, guard.LOCKS_REL); note = self.path(self.a); st = guard._state_path(self.v.root)
        def backup_of(old):                                        # a backup brings the state, never the list, and no locks
            if old:
                self.as_0723()
            else:
                os.remove(rec)
            for p in guard.guarded_files(self.v) + [st]:
                os.chmod(p, 0o644)
            os.chmod(note, 0o444)                                  # and then the person locks a note of theirs
        for old in (False, True):
            backup_of(old); self.refused(note)
            guard.on(self.v, "founder"); self.refused(note)
            os.chmod(note, 0o644); guard.off(self.v, "founder"); guard.on(self.v, "founder")

    def test_a_drive_without_locks(self):
        """A drive that answers "no locks", and a system without fcntl: a line is written once, and it ends."""
        from magnemo import safewrite
        @contextlib.contextmanager
        def none(f):
            yield "none"
        with mock.patch.object(safewrite, "_locked", none):
            guard.on(self.v, "founder"); b = self.keep("Price", "the price is fifty", self.a.id); self.keep("Price", "the price is sixty", b.id)
        with open(os.path.join(self.v.root, guard.LOCKS_REL)) as f:
            L = [x for x in f.read().splitlines() if x]
        self.assertEqual(len(L), len(set(L))); self.assertLess(len(L), 40)

    def test_the_last_writer_is_written_down(self):
        """Another writer's words land at each step while a file is being locked again: never shut with words not on the list."""
        guard.on(self.v, "founder"); p = self.path(self.a)
        for name in ("_is_ours", "_write_down"):
            for nth in (0, 1):
                calls, real = [], getattr(guard, name)
                def crossing(root, path, real=real):
                    out = real(root, path); calls.append(1)
                    if len(calls) == nth + 1:
                        m = mode(p); os.chmod(p, 0o644)
                        with guard.writable(root, p), open(p, "a") as f:       # it was open when the other one came
                            f.write(f"line {name} {nth}\n")
                            f.flush(); os.chmod(p, m)
                    return out
                with guard.writable(self.v.root, p):
                    start = mock.patch.object(guard, name, crossing); start.start()
                start.stop()
                self.assertTrue(mode(p) & 0o200 or guard._is_ours(self.v.root, p), (name, nth))
        with guard.writable(self.v.root, p):
            put(p, open(p).read() + "and the engine still writes here\n")

    @unittest.skipIf(ROOT, "root writes to a read-only file")
    def test_a_file_a_person_locks_during_the_write_is_theirs(self):
        guard.on(self.v, "founder"); b = self.path(self.keep("Other", "other")); a = self.path(self.a)
        for p in (b, a):                                           # b is open still, a is the guard's
            with self.assertRaises(PermissionError):
                with guard.writable(self.v.root, p):
                    os.remove(p); put(p, "the person's own"); os.chmod(p, 0o444)
                    put(p, "the engine's")
            self.refused(p); guard.relock_new(self.v); self.refused(p)

    def test_a_write_that_crosses_the_guard_coming_down(self):
        guard.on(self.v, "founder"); p = self.path(self.a); rec = os.path.join(self.v.root, guard.LOCKS_REL)
        with guard.writable(self.v.root, p):
            guard.off(self.v, "founder")
        self.assertTrue(mode(p) & 0o200); self.assertFalse(os.path.exists(rec))
        guard.on(self.v, "founder"); os.chmod(self.path(self.keep("Other", "other")), 0o644); real = guard._begin
        def down(v):
            real(v); guard._begin = real; guard.off(v, "founder"); real(v)
        with mock.patch.object(guard, "_begin", down):
            guard.relock_new(self.v)
        self.assertTrue(mode(p) & 0o200); self.assertFalse(os.path.exists(rec))

    def test_the_two_versions_take_turns(self):
        guard.on(self.v, "founder"); guard.off(self.v, "founder")
        self.assertFalse(os.path.exists(os.path.join(self.v.root, guard.LOCKS_REL)))
        guard.on(self.v, "founder"); self.as_0723()                # 0.7.2.3 puts it up on the same vault
        self.keep("Price", "the price is fifty", self.a.id)

    def test_two_guards_going_on_at_once_keep_one_list(self):
        real = guard.place_new
        def other_first(tmp, path):                                # the other one's list lands just before this one's
            with open(path, "w") as f:
                f.write(guard._line(self.v.root, self.path(self.a), guard._sha(self.path(self.a))) + "\n")
            os.chmod(self.path(self.a), 0o444)
            return real(tmp, path)
        with mock.patch.object(guard, "place_new", other_first):
            guard.on(self.v, "founder")
        self.keep("Price", "the price is fifty", self.a.id)
        self.assertEqual([f for f in os.listdir(os.path.join(self.v.root, "_index", "chest")) if ".part" in f or f.startswith(guard.PART)], [])

    def test_words_that_land_during_the_lock_are_written_down(self):
        guard.on(self.v, "founder"); p, real = self.path(self.a), guard._flag
        def crossing(path, on):
            if on and path == p:
                with open(p, "a") as f:
                    f.write("the other writer's line\n")
            return real(path, on)
        with mock.patch.object(guard, "_flag", crossing), guard.writable(self.v.root, p):
            pass
        self.assertFalse(mode(p) & 0o222); self.assertTrue(guard._is_ours(self.v.root, p))

    @unittest.skipIf(ROOT, "root writes to a read-only file")
    def test_a_list_that_cannot_be_kept_locks_nothing_and_says_so(self):
        rec = os.path.join(self.v.root, guard.LOCKS_REL); theirs = self.tmp + "/theirs.txt"; put(theirs, "theirs")
        os.makedirs(os.path.dirname(rec), exist_ok=True); os.symlink(theirs, rec)
        with self.assertRaises(guard.GuardError):
            guard.on(self.v, "founder")
        self.assertTrue(mode(self.path(self.a)) & 0o200); guard.off(self.v, "founder")
        with open(theirs) as f:
            self.assertEqual(f.read(), "theirs")
        os.remove(rec)
        with mock.patch.object(guard, "append", side_effect=OSError(28, "No space left on device")), self.assertRaises(guard.GuardError):
            guard.on(self.v, "founder")
        self.assertTrue(mode(self.path(self.a)) & 0o200)
        guard.on(self.v, "founder"); os.chmod(rec, 0o444); guard.off(self.v, "founder")
        self.assertEqual([e["action_class"] for e in TrustLedger(self.v).entries()][-1], "guard.off")
        guard.on(self.v, "founder"); os.chmod(rec, 0o444); guard.on(self.v, "founder"); self.keep("Price", "the price is fifty", self.a.id)

    def test_the_list_stays_on_this_computer(self):
        guard.on(self.v, "founder")
        self.assertTrue(os.path.isfile(os.path.join(self.v.root, guard.LOCKS_REL)))
        self.assertNotIn(guard.LOCKS_REL, chest.travel_files(self.v.root))

    def test_a_guard_that_stopped_half_way_goes_on_again(self):
        real, k = guard._flag, [0]

        def stops(p, on):
            k[0] += 1
            if k[0] == 2:
                raise KeyboardInterrupt
            return real(p, on)
        with mock.patch.object(guard, "_flag", stops), self.assertRaises(KeyboardInterrupt):
            guard.on(self.v, "founder")
        self.assertFalse(guard.active(self.v.root))
        guard.on(self.v, "founder"); self.keep("Price", "the price is fifty", self.a.id)
        self.assertEqual(self.served(), ["the price is fifty"])

    def test_a_state_file_that_is_gone(self):
        guard.on(self.v, "founder"); st = guard._state_path(self.v.root); os.chmod(st, 0o644); os.remove(st)
        guard.on(self.v, "founder"); self.keep("Price", "the price is fifty", self.a.id)
        self.assertEqual(self.served(), ["the price is fifty"])

    @unittest.skipIf(ROOT, "root writes to a read-only file")
    def test_a_state_file_that_is_broken_opens_nothing(self):
        guard.on(self.v, "founder"); st = guard._state_path(self.v.root); os.chmod(st, 0o644)
        for bad in ("{", "[]", ""):
            put(st, bad); self.refused(self.path(self.a))
            guard.on(self.v, "founder"); os.chmod(st, 0o644)       # and turning it on writes a whole one
            self.assertTrue(guard.active(self.v.root))
        self.keep("Price", "the price is fifty", self.a.id)

    def test_the_guard_comes_down_while_a_file_is_open(self):
        guard.on(self.v, "founder"); p = self.path(self.a)
        with guard.writable(self.v.root, p):
            guard.off(self.v, "founder")
        self.assertTrue(mode(p) & 0o200)

    def test_the_mode_goes_back_as_it_was(self):
        p = self.path(self.a); os.chmod(p, 0o640); guard.on(self.v, "founder"); self.assertEqual(mode(p), 0o440)
        with guard.writable(self.v.root, p):
            put(p, self.v.read(self.a.id).to_markdown())
        self.assertEqual(mode(p), 0o440)


@unittest.skipUnless(sys.platform == "darwin", "a Mac's own lock is a flag")
class AMacIsAsItWas(unittest.TestCase):
    def test_a_read_only_file_is_not_the_guards_lock(self):
        tmp = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, tmp)
        v = Vault(tmp + "/vault"); v.init(); p = tmp + "/vault/a.md"; put(p, "a"); os.chmod(p, 0o444)
        self.addCleanup(os.chmod, p, 0o644)
        with guard.writable(v.root, p):
            self.assertEqual(mode(p), 0o444)
        guard.on(v, "founder")
        self.assertFalse(os.path.exists(os.path.join(v.root, guard.LOCKS_REL)))
        guard.off(v, "founder")


if __name__ == "__main__":
    unittest.main()
