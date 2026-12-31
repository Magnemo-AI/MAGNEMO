"""0.7.2.5 · A rewind or its undo that stopped half way, words written by hand, and the same act asked for again."""
import hashlib, os, shutil, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from magnemo import cabinet, guard, reconcile, record, rules
from magnemo.config import load_config
from magnemo.governance import Governance
from magnemo.vault import Vault


class ARewindCutOff(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.dir, True)
        self.v = Vault(os.path.join(self.dir, "v")); self.v.init(); rules.start(self.v)
        store = next(s for s in self.v.stores["dev"] if record.drawer_of_store(load_config(self.v.root), "dev", s) == "notes")
        cabinet.mark(self.v, "s", "founder")
        self.id = Governance(self.v).agent_write(title="one", body="one", partition="dev", store=store, author="a", source="t").id
        reconcile.run(self.v, "session end", "a")
        self.assertEqual(self.v.read(self.id).status, "archived")
        self.draft = os.path.join(self.v.root, "_staging", self.id + ".md")

    def cut_off(self):
        with mock.patch.object(cabinet, "_unlink", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            cabinet.rewind(self.v, "s", "founder")
        self.assertTrue(os.path.isfile(self.draft))

    def kept(self):
        return [open(x["path"], encoding="utf-8").read() for x in guard.versions(self.v.root, "_staging/%s.md" % self.id)]

    def test_what_a_person_wrote_since_is_kept(self):
        self.cut_off()
        with open(self.draft, "a", encoding="utf-8") as f:
            f.write("\nMY OWN WORDS\n")
        with open(self.draft, encoding="utf-8") as f:
            was = f.read()
        r = cabinet.rewind(self.v, "s", "founder")
        self.assertEqual((r["unfolded"], self.v.read(self.id).status, self.kept()), ([self.id], "staged", [was]))
        cabinet.undo_rewind(self.v, "founder")
        self.assertEqual(self.kept(), [was])

    def test_a_copy_that_was_cut_off_is_no_copy(self):
        self.cut_off()
        with open(self.draft, "a", encoding="utf-8") as f:
            f.write("\nMY OWN WORDS\n")
        with open(self.draft, "rb") as f:
            was = f.read()
        d = os.path.join(self.v.root, guard.ARCHIVE_REL, "_staging", self.id + ".md"); os.makedirs(d)
        for name in (".magnemo-part-0011223344556677", "2026-12-31T000000Z-" + hashlib.sha256(was).hexdigest()[:12]):
            with open(os.path.join(d, name), "wb") as f:
                f.write(was)
        os.chmod(os.path.join(d, name), 0)                # a finished one that can't be read
        cabinet.rewind(self.v, "s", "founder")
        os.chmod(os.path.join(d, name), 0o644)
        self.assertEqual(sum(open(os.path.join(d, x), "rb").read() == was for x in os.listdir(d) if not x.startswith(".")), 2)

    def test_with_nothing_written_there_is_nothing_to_keep(self):
        self.cut_off()
        r = cabinet.rewind(self.v, "s", "founder")
        self.assertEqual((r["unfolded"], self.v.read(self.id).status, self.kept()), ([self.id], "staged", []))

    def test_a_rewind_that_runs_through_keeps_no_copy_more(self):
        cabinet.rewind(self.v, "s", "founder")
        self.assertEqual((self.v.read(self.id).status, self.kept()), ("staged", []))

    def test_a_rewind_refused_again_and_again_keeps_one_copy(self):
        self.cut_off()
        with open(self.draft, "a", encoding="utf-8") as f:
            f.write("\nMY OWN WORDS\n")
        for _ in range(3):
            with mock.patch.object(cabinet, "_unlink", side_effect=KeyboardInterrupt), mock.patch.object(Vault, "stage", side_effect=PermissionError):
                self.assertRaises(PermissionError, cabinet.rewind, self.v, "s", "founder")
        self.assertEqual(len(self.kept()), 1)


class AnUndoAskedForAgain(unittest.TestCase):
    """The undo stops at one note, with another done already: that one had words of the person's own in it."""
    def setUp(self):
        self.dir = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.dir, True)
        self.v = Vault(os.path.join(self.dir, "v")); self.v.init(); self.g = Governance(self.v)
        self.a = self.keep("a"); cabinet.mark(self.v, "s", "founder"); self.b = self.keep("b", self.a); self.c = self.keep("c")

    def tearDown(self):
        if guard.active(self.v.root):
            guard.off(self.v, "founder")

    def keep(self, body, over=""):
        i = self.g.agent_write(title=body, body=body, partition="dev", store="decisions", author="a", source="t", supersedes=over).id
        self.g.promote(i, "founder", "t")
        return i

    def write(self, i, words):
        with open(self.v.find(i), "a", encoding="utf-8") as f:
            f.write("\n%s\n" % words)

    def everywhere(self):
        out = ""
        for d, _, fs in os.walk(self.v.root):
            for x in fs:
                if not x.startswith("index.sqlite"):
                    with open(os.path.join(d, x), encoding="utf-8", errors="replace") as f:
                        out += f.read()
        return out

    def stopped(self):
        real, n = cabinet._put_back, []

        def one(vault, rid, rel):
            real(vault, rid, rel)
            n.append(rel)
            if len(n) == 3:
                raise PermissionError("a file that can't be written")
        with mock.patch.object(cabinet, "_put_back", one), self.assertRaises(PermissionError):
            cabinet.undo_rewind(self.v, "founder")

    def test_the_words_stay(self):
        cabinet.rewind(self.v, "s", "founder")
        self.write(self.a, "FIRST WORDS")
        self.stopped()
        self.write(self.a, "SECOND WORDS")
        self.write(self.c, "THIRD WORDS")
        cabinet.undo_rewind(self.v, "founder")
        t = self.everywhere()
        self.assertEqual([w for w in ("FIRST WORDS", "SECOND WORDS", "THIRD WORDS") if w not in t], [])
        self.assertEqual([self.v.read(i).status for i in (self.a, self.b, self.c)], ["archived", "canonical", "canonical"])

    def test_with_the_guard_on(self):
        guard.on(self.v, "founder")
        cabinet.rewind(self.v, "s", "founder")
        self.stopped()
        guard.relock_new(self.v)
        cabinet.undo_rewind(self.v, "founder")
        self.assertEqual([self.v.read(i).status for i in (self.a, self.b, self.c)], ["archived", "canonical", "canonical"])


class ADraftLeftBehind(unittest.TestCase):
    def test_its_tags_and_its_source_are_the_persons_too(self):
        for field in ("tags", "source", "author"):
            self.one(field)

    def one(self, field):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True)
        v = Vault(os.path.join(d, "v")); v.init(); g = Governance(v)
        cabinet.mark(v, "s", "founder")
        n = g.agent_write(title="p", body="p", partition="dev", store="decisions", author="a", source="t")
        p = os.path.join(v.root, "_staging", n.id + ".md")
        with open(p, encoding="utf-8") as f:
            was = f.read()
        g.promote(n.id, "founder", "t")
        setattr(n, field, "my-own")
        with open(p, "w", encoding="utf-8") as f:
            f.write(n.to_markdown())
        self.assertNotEqual(was, n.to_markdown())
        cabinet.rewind(v, "s", "founder")
        self.assertEqual([open(x["path"], encoding="utf-8").read() for x in guard.versions(v.root, "_staging/%s.md" % n.id)], [n.to_markdown()])


if __name__ == "__main__":
    unittest.main()
