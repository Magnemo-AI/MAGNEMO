"""0.7.2.3 · a file MAGNEMO did not write is never removed, never replaced, never moved.

The first half is THE TABLE: every call in the engine that removes, renames over or writes over a file, by function, with
what it can touch. A new one, or one more of an old one, fails the test until it has a row that says why it is safe."""
import ast, glob, hashlib, json, os, shutil, subprocess, sys, tempfile, unittest
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import magnemo
from magnemo import bootpack, cabinet, chest, firstline, foldercopy, run
from magnemo.governance import Governance
from magnemo.vault import Vault

OS = {"remove", "unlink", "rmdir", "removedirs", "rename", "renames", "replace", "truncate"}
SH = {"rmtree", "move", "copy", "copy2", "copyfile", "copytree"}
VERBS = ("rm", "clean", "reset", "checkout", "restore", "stash", "gc", "prune", "rebase", "switch", "push", "update-ref", "--force", "-f",
         "--hard", "--mirror", "--prune", "--delete", "bootout", "crontab")

V = "in the vault's own folders (_staging, _index, _config, _ledger, a store): a file MAGNEMO wrote"
TABLE = {
    # ---- what removes or renames
    ("foldercopy.py", "_Part.__exit__", "os.remove"): (1, "the part file this process made a moment ago, by its random name, when it was not put in place"),
    ("foldercopy.py", "_swap", "os.replace"): (2, "one of ours in the copy: on the list, bytes as listed (or not there)"),
    ("foldercopy.py", "_set_aside", "os.rename"): (2, "one of ours in the copy, moved whole to a name nothing has"),
    ("chest.py", "restore", "os.rename"): (1, "the restore's own git folder, to its place in _index/chest/"),
    ("chest.py", "restore", "shutil.rmtree"): (1, "the .magnemo-restore-* folder this restore made with mkdtemp"),
    ("chest.py", "restore", "shutil.copyfile"): (1, "from the copy into that same folder"),
    ("chest.py", "restore", "runs checkout"): (1, "into that same folder"),
    ("chest.py", "restore", "runs -f"): (1, "the same call"),
    ("chest.py", "_git_push", "runs push"): (2, "never forced: a branch that moved is refused by git, and one that is not this vault's is refused by _reconcile"),
    ("chest.py", "_reconcile", "runs update-ref"): (1, "HEAD of the chest's own bookkeeping repository in _index/chest/"),
    ("cli.py", "cmd_unmount", "os.remove"): (1, "an MCP config mount made, with nothing else in it"),
    ("guard.py", "relock_new", "os.remove"): (1, "the same list, when the guard came down meanwhile"),
    ("guard.py", "off", "os.remove"): (1, "_index/chest/guard-locks.jsonl, the guard's own list (never through a link), when nothing is locked any more"),
    ("guard.py", "_begin", "os.remove"): (1, "the part file this call made a moment ago, by its random name, when another guard's list was there first"),
    ("firstline.py", "remove", "os.remove"): (1, "a file that holds the block and not one byte more: write() marks one that was there before, empty"),
    ("run.py", "unschedule", "os.remove"): (1, "~/Library/LaunchAgents/com.magnemo.run.<task>.plist: any other label is refused"),
    ("run.py", "unschedule", "runs bootout"): (1, "the same label"),
    ("run.py", "schedule", "runs bootout"): (1, "the same kind of label, made here"),
    ("run.py", "_crontab", "runs crontab"): (1, "reads; refuses when it can't"),
    ("run.py", "schedule", "runs crontab"): (1, "every line of the person's, and ours"),
    ("run.py", "unschedule", "runs crontab"): (1, "every line but the one that ends with our label"),
    ("cabinet.py", "_unlink", "os.remove"): (1, V + ", its bytes kept in _index/archive/rewind/ first"),
    ("cabinet.py", "undo_rewind", "os.remove"): (1, V + ", its bytes kept in _index/archive/rewind/ first"),
    ("door.py", "close_door", "os.remove"): (1, "the door's pid file, " + V),
    ("door.py", "open_door", "os.remove"): (1, "the door's pid file, " + V),
    ("indexfile.py", "IndexFile._open", "os.remove"): (1, "_index/index.sqlite, built from the notes"),
    ("indexfile.py", "IndexFile.sync", "os.remove"): (1, "_index/index.sqlite, built from the notes"),
    ("reconcile.py", "_Lock.__enter__", "os.remove"): (1, "the lock file, " + V),
    ("reconcile.py", "_Lock.__exit__", "os.remove"): (1, "the lock file, " + V),
    ("vault.py", "Vault._place_canonical", "os.remove"): (1, "the waiting copy of a note, after the kept one is written"),
    ("cli.py", "_put_by", "os.unlink"): (1, "a drop that is a link: the same link is in _staged/ already; the file it points at is not touched"),
    ("cli.py", "_put_by", "os.rename"): (1, "the drop's old name, on a machine that lets nothing be removed: to a name nothing has, beside the new one"),
    ("indexfile.py", "IndexFile._open", "os.rename"): (1, "a file named index.sqlite that is no index: to a name nothing has"),
    ("safewrite.py", "put", "os.replace"): (1, "the one way a file is written over: who calls it, and on what, is below"),
    ("safewrite.py", "put", "os.remove"): (2, "the part file this call made a moment ago, by its random name, when it was not put in place"),
    ("safewrite.py", "place_new", "os.rename"): (2, "to a name nothing has"),
    ("safewrite.py", "place_new", "os.unlink"): (1, "the old name of a file that has its new one already"),
    ("safewrite.py", "_in_place", "open w"): (1, "put, for a file with a second name: back as it was if it fails"),
    ("safewrite.py", "rewrite_ledger", "open w"): (1, "opened to read and to hold the lock"),
    ("safewrite.py", "rewrite_ledger", "put"): (1, "a merge: every line it had and the other copy's, whole, under the ledger's lock"),
    ("chest.py", "_git_push", "os.remove"): (1, "git's lock in the chest's own repository, five minutes old, from a push that was killed"),
    # ---- what writes over a file outside the vault
    ("cli.py", "cmd_mount", "put"): (1, "the MCP config: every other server as it was, and its text before kept in _index/chest/mounts.json"),
    ("cli.py", "cmd_unmount", "put"): (2, "the MCP config: as it was before the mount, or without magnemo"),
    ("firstline.py", "write", "put"): (1, "the client's first file: every byte of the person's, and the block"),
    ("firstline.py", "remove", "put"): (1, "the same, without the block"),
    ("guard.py", "write_deny_rules", "put"): (1, ".claude/settings.json: what was in it, and the guard's rules"),
    ("guard.py", "remove_deny_rules", "put"): (1, "the same, without the ones the guard added"),
    ("guard.py", "restore", "put"): (1, "a render: its bytes kept in _index/archive/ first"),
    ("governance.py", "Governance._render", "put"): (1, "a render: its bytes kept in _index/archive/ first"),
    ("doctor.py", "check_drift", "put"): (1, "a render that is not there"),
    ("bootpack.py", "write", "put"): (1, "_index/BOOT_PACK.md, or --out: only over our own (_only_over_our_own)"),
    ("run.py", "schedule", "put"): (2, "RAIL.md with every line it had; our own launch agent"),
    ("run.py", "unschedule", "put"): (1, "RAIL.md without the job's row"),
    ("cabinet.py", "register", "put"): (2, "~/.magnemo/vaults.json, MAGNEMO's own list; one that does not read is kept beside it"),
    # ---- what writes over a file in the vault
    ("cabinet.py", "fold", "put"): (1, "receipts/folds/<period>.md; one that is not as the last fold left it has its bytes kept first"),
    ("rules.py", "write", "put"): (1, "charter/rules.md, its bytes kept first; a file of the person's is refused"),
    ("vault.py", "Vault._place_canonical", "put"): (1, "a note; what a hand changed in it is kept first (_keep_hand)"),
    ("vault.py", "Vault.rewrite", "put"): (1, "a note; the same"),
    ("governance.py", "Governance.reject", "put"): (1, "a waiting note; the same"),
    ("chest.py", "_theirs", "put"): (1, "a file from the other computer: where nothing is, or over one unchanged since the last push, its bytes kept first"),
    **{(m, f, "put"): (n, V) for m, f, n in (
        ("bootpack.py", "_outs", 1), ("cabinet.py", "_copy_bytes", 1), ("cabinet.py", "_keep_undone", 1), ("cabinet.py", "_put_back", 1),
        ("cabinet.py", "rewind", 1), ("cabinet.py", "write_index", 1), ("chest.py", "_reconcile", 1), ("chest.py", "_save_manifest", 1),
        ("chest.py", "_save_state", 1), ("chest.py", "save", 1), ("cli.py", "_mounts", 2), ("config.py", "add_company_gates", 1),
        ("config.py", "ensure_config", 1), ("config.py", "set_key", 1), ("door.py", "_save_keys", 1), ("door.py", "write_default_config", 1),
        ("guard.py", "_begin", 1), ("guard.py", "archive_prior", 1), ("guard.py", "off", 1), ("guard.py", "on", 1), ("indexfile.py", "IndexFile._open", 1),
        ("reconcile.py", "_fold", 1), ("room.py", "ensure_partition", 1), ("seats.py", "set_seat", 1), ("vault.py", "Vault.init", 1),
        ("vault.py", "Vault.stage", 1))},
    ("door.py", "open_door", "os.open trunc"): (1, V),
}


def scan(folder):
    out = Counter()
    for p in sorted(glob.glob(folder + "/**/*.py", recursive=True)):
        rel = os.path.relpath(p, folder).replace(os.sep, "/")
        with open(p, encoding="utf-8") as f:
            tree = ast.parse(f.read())

        def walk(node, fn):
            for c in ast.iter_child_nodes(node):
                f = (fn + "." + c.name).lstrip(".") if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else fn
                if isinstance(c, ast.ImportFrom) and c.module in ("os", "shutil"):
                    out.update((rel, fn, "imports " + a.name) for a in c.names if a.name in OS | SH)
                if isinstance(c, ast.Call):
                    fu = c.func
                    nm = fu.attr if isinstance(fu, ast.Attribute) else getattr(fu, "id", "")
                    base = ast.unparse(fu.value) if isinstance(fu, ast.Attribute) else ""
                    if base in ("os", "_os") and nm in OS:
                        out[(rel, f, "os." + nm)] += 1
                    elif base.endswith("shutil") and nm in SH:
                        out[(rel, f, "shutil." + nm)] += 1
                    elif nm == "put" and base in ("", "safewrite", "_safewrite"):
                        out[(rel, f, "put")] += 1
                    elif nm in ("unlink", "rmdir", "write_text", "write_bytes"):
                        out[(rel, f, "." + nm)] += 1
                    elif nm == "open" and base in ("", "io"):
                        modes = [a for a in c.args[1:2]] + [k.value for k in c.keywords if k.arg == "mode"]
                        if any(not isinstance(m, ast.Constant) or "w" in str(m.value) or "+" in str(m.value) for m in modes):
                            out[(rel, f, "open w")] += 1
                    elif base in ("os", "_os") and nm == "open" and "O_TRUNC" in ast.unparse(c):
                        out[(rel, f, "os.open trunc")] += 1
                    if nm in ("_git", "run", "Popen", "call", "check_call", "check_output", "system"):
                        words = [x.value for a in c.args for x in (a.elts if isinstance(a, (ast.List, ast.Tuple)) else [a]) if isinstance(x, ast.Constant)]
                        out.update((rel, f, "runs " + w) for w in words if w in VERBS)
                walk(c, f)
        walk(tree, "")
    return out


class TheTable(unittest.TestCase):
    @unittest.skipUnless(hasattr(ast, "unparse"), "ast.unparse is Python 3.9 and later")
    def test_every_removal_and_every_overwrite_has_a_row(self):
        found = scan(os.path.dirname(os.path.abspath(magnemo.__file__)))
        new = {k: n for k, n in found.items() if n != TABLE.get(k, (0, ""))[0]}
        self.assertEqual(new, {}, "a new way to remove or replace a file: say in TABLE what it can touch, and prove it can't be the person's")
        self.assertEqual({k for k in TABLE if k not in found}, set(), "a row for something the engine no longer does")

    def test_the_scan_sees_a_new_one(self):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "x.py"), "w") as f:
            f.write("import os, shutil\nfrom os import unlink\ndef f(p):\n    os.remove(p); shutil.rmtree(p); p.unlink(); open(p, 'w'); subprocess.run(['git', 'clean', '-f'])\n")
        self.assertEqual({k[2] for k in scan(d)}, {"imports unlink", "os.remove", "shutil.rmtree", ".unlink", "open w", "runs clean", "runs -f"})
        shutil.rmtree(d)


def sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def tree(d):
    return {os.path.join(x, f): sha(os.path.join(x, f)) for x, _, fs in os.walk(d) for f in fs}


def write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode("utf-8"))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.home, os.environ["HOME"] = os.environ.get("HOME", ""), os.path.join(self.tmp, "home")
        os.makedirs(os.environ["HOME"])
        self.v = self.vault("vault")
        self.t = os.path.join(self.tmp, "copy")

    def tearDown(self):
        os.environ["HOME"] = self.home
        shutil.rmtree(self.tmp, ignore_errors=True)

    def vault(self, name):
        v = Vault(os.path.join(self.tmp, name))
        v.init()
        return v

    def keep(self, v, title, body="words"):
        g = Governance(v)
        n = g.agent_write(title=title, body=body, partition="dev", store="notes", author="a", source="s")
        g.promote(n.id, "founder", answered_by="terminal")
        return n.id

    def person(self, d):
        write(d + "/taxes/2025.txt", "my taxes")
        write(d + "/photo.jpg", b"\xff\xd8photo")
        return {p: h for p, h in tree(d).items() if p.endswith(("2025.txt", "photo.jpg"))}

    def same(self, files):
        self.assertEqual({p: sha(p) if os.path.isfile(p) else "gone" for p in files}, files)

    def whole(self, v, t):
        self.assertEqual([r for r in chest.travel_files(v.root) if r != chest.LEDGER_REL
                          and (not os.path.isfile(os.path.join(t, r)) or sha(os.path.join(t, r)) != sha(os.path.join(v.root, r)))], [])


class TheFolderCopy(Base):
    def test_a_folder_with_files_in_it_is_refused(self):
        files = self.person(self.t)
        with self.assertRaises(chest.ChestError) as cm:
            chest.add_destination(self.v.root, "path", self.t)
        self.assertIn("already has files in it", str(cm.exception))
        self.keep(self.v, "one")
        self.same(files)

    def test_an_old_setup_that_points_at_one_is_refused_at_the_push(self):
        files = self.person(self.t)
        cfg = chest.load(self.v.root)
        cfg["destinations"] = [{"kind": "path", "target": self.t, "label": "old", "added": "2026-12-01T00:00:00Z"}]
        chest.save(self.v.root, cfg)
        self.keep(self.v, "one")
        self.assertEqual(chest.push(self.v.root)[0]["status"], "failed")
        self.assertIn("🟠", chest.gauge(self.v.root))
        self.same(files)
        self.assertEqual(set(tree(self.t)), set(files))                 # and nothing was written there

    def test_the_vault_its_parent_the_home_and_a_link_to_them_are_refused(self):
        link = os.path.join(self.tmp, "link")
        os.symlink(self.v.root, link)
        upper = os.path.join(self.tmp, "VAULT")
        for bad in [self.v.root, self.v.root + "/dev", self.tmp, link, link + "/dev/new", os.environ["HOME"], "/"] + ([upper] if os.path.exists(upper) else []):
            with self.assertRaises(chest.ChestError, msg=bad):
                chest.add_destination(self.v.root, "path", bad)
        self.assertEqual(chest.load(self.v.root)["destinations"], [])

    def test_the_persons_files_beside_the_copy_stay_and_what_leaves_the_vault_is_set_aside(self):
        chest.add_destination(self.v.root, "path", self.t, label="c")
        g = Governance(self.v)
        n = g.agent_write(title="waits", body="the waiting words", partition="dev", store="notes", author="a", source="s")
        chest.push(self.v.root)
        files = self.person(self.t)
        g.promote(n.id, "founder", answered_by="terminal")
        self.assertEqual(chest.push(self.v.root)[0]["status"], "ok")
        self.same(files)
        self.whole(self.v, self.t)
        aside = [p for p in tree(os.path.join(self.t, foldercopy.ASIDE)) if p.endswith(n.id + ".md")]
        self.assertEqual(len(aside), 1)
        self.assertFalse(os.path.exists(os.path.join(self.t, "_staging", n.id + ".md")))

    def test_a_file_changed_or_named_by_the_person_stays_and_the_copy_says_so(self):
        chest.add_destination(self.v.root, "path", self.t, label="c")
        i = self.keep(self.v, "one")
        chest.push(self.v.root)
        mine = next(p for p in tree(self.t) if p.endswith(i + ".md") and "/dev/" in p)
        write(mine, "my own words in the copy")
        write(self.v.root + "/dev/notes/new.md", "the vault's")
        write(self.t + "/dev/notes/new.md", "")                          # an empty one of the person's, too
        files = {mine: sha(mine), self.t + "/dev/notes/new.md": sha(self.t + "/dev/notes/new.md")}
        write(self.v.root + "/dev/notes/" + i + ".md", "the vault's changed as well")
        r = chest.push(self.v.root)[0]
        self.assertEqual((r["status"], len(r["left"])), ("left", 2))
        self.assertIn("2 not copied", chest.gauge(self.v.root))
        self.same(files)
        for p in files:
            os.rename(p, p + ".mine")
        self.assertEqual(chest.push(self.v.root)[0]["status"], "ok")
        self.whole(self.v, self.t)

    def test_the_persons_own_manifest_and_another_vaults(self):
        write(self.t + "/" + chest.MANIFEST_NAME, '{"my": "chest of drawers"}')
        files = tree(self.t)
        with self.assertRaises(chest.ChestError):
            chest.add_destination(self.v.root, "path", self.t)
        self.same(files)
        other, t2 = self.vault("other"), os.path.join(self.tmp, "t2")
        chest.add_destination(other.root, "path", t2)
        self.keep(other, "theirs")
        files = tree(t2)
        with self.assertRaises(chest.ChestError) as cm:
            chest.add_destination(self.v.root, "path", t2)
        self.assertIn("another vault's copy", str(cm.exception))
        self.same(files)

    def test_a_push_killed_at_any_step_loses_nothing_and_the_next_one_finishes(self):
        for i in range(3):
            self.keep(self.v, f"n{i}")
        code = ("import os, sys\nN, c = int(sys.argv[2]), [0]\ndef wrap(name):\n    f = getattr(os, name)\n    def g(*a, **k):\n        c[0] += 1\n"
                "        if c[0] == N: os._exit(9)\n        return f(*a, **k)\n    setattr(os, name, g)\n[wrap(x) for x in ('replace', 'rename', 'fsync', 'mkdir')]\n"
                "from magnemo import chest\nchest.push(sys.argv[1])\n")
        env = dict(os.environ, PYTHONPATH=os.path.dirname(os.path.dirname(os.path.abspath(magnemo.__file__))))
        for k in (1, 3, 5, 7, 9, 12, 15):
            t = os.path.join(self.tmp, f"k{k}")
            cfg = chest.load(self.v.root)
            cfg["destinations"] = [{"kind": "path", "target": t, "label": f"k{k}", "added": "2026-12-01T00:00:00Z"}]
            chest.save(self.v.root, cfg)
            self.assertEqual(subprocess.run([sys.executable, "-W", "ignore", "-c", code, self.v.root, str(k)], env=env).returncode, 9)
            begun = os.path.exists(os.path.join(t, chest.MANIFEST_NAME))
            files = self.person(t) if begun else {}         # an empty folder the person fills first is theirs, and refused
            self.assertEqual(chest.push(self.v.root)[0]["status"], "ok", k)
            self.same(files)
            self.whole(self.v, t)

    def test_two_computers_one_folder(self):
        chest.add_destination(self.v.root, "path", self.t, label="c")
        self.keep(self.v, "base", "words of base")
        two = Vault(os.path.join(self.tmp, "two"))
        chest.restore(self.t, two.root)
        files, said = self.person(self.t), ["words of base"]
        for i in range(3):
            for v, who in ((self.v, "one"), (two, "two")):
                said.append(f"words of {who} {i}")
                self.keep(v, f"{who} {i}", said[-1])
                self.same(files)
        back = Vault(os.path.join(self.tmp, "back"))
        chest.restore(self.t, back.root)
        bodies = "\n".join(n.body for n in back.canonical())
        self.assertEqual([s for s in said if s not in bodies], [])
        self.assertFalse(os.path.exists(os.path.join(back.root, "photo.jpg")))    # the person's files stay where they are

    def test_a_drive_that_is_out_is_not_made_again(self):
        chest.add_destination(self.v.root, "path", self.t, label="c")
        chest.push(self.v.root)
        os.rename(self.t, self.t + "-out")
        self.assertEqual(chest.push(self.v.root)[0]["status"], "failed")
        self.assertFalse(os.path.exists(self.t))

    def test_a_label_can_not_leave_its_folder(self):
        for bad in ("../../x", "a/b", ".hid", ""):
            if bad:
                with self.assertRaises(chest.ChestError):
                    chest.add_destination(self.v.root, "path", self.t, label=bad)


class TheRest(Base):
    def test_a_restore_that_fails_takes_away_only_its_own(self):
        chest.add_destination(self.v.root, "path", self.t)
        chest.push(self.v.root)
        write(self.t + "/" + chest.LEDGER_REL, '{"kind": "x", "prev": "nope"}\n')
        out, real = os.path.join(self.tmp, "out"), chest.verify_chain

        def slow(root):
            write(out + "/arrived.txt", "while it was read")
            return real(root)
        chest.verify_chain = slow
        try:
            with self.assertRaises(chest.ChestError):
                chest.restore(self.t, out)
        finally:
            chest.verify_chain = real
        self.assertEqual(os.listdir(out), ["arrived.txt"])

    def test_a_git_copy_never_takes_over_a_branch_that_is_not_its_own(self):
        def git(*a, cwd=None):
            return subprocess.run(["git", "-c", "user.name=me", "-c", "user.email=me@x.test", *a], cwd=cwd, capture_output=True, text=True)
        repo, work = os.path.join(self.tmp, "p.git"), os.path.join(self.tmp, "w")
        git("init", "-q", "--bare", "-b", "main", repo)
        git("init", "-q", "-b", "main", work)
        write(work + "/app.py", "print(1)")
        git("add", "-A", cwd=work), git("commit", "-qm", "mine", cwd=work), git("push", "-q", repo, "main", cwd=work)
        chest.add_destination(self.v.root, "git", repo, label="p")
        self.assertEqual(chest.push(self.v.root)[0]["status"], "failed")
        self.assertEqual(git("ls-tree", "-r", "--name-only", "main", cwd=repo).stdout.split(), ["app.py"])

    def test_the_inbox_keeps_every_drop_whole(self):
        p = self.v.root + "/_config/magnemo.json"
        with open(p) as f:
            c = json.load(f)
        c["inbox"] = {"dir": "../drop", "routes": [{"match": "*", "partition": "dev", "store": "notes"}]}
        write(p, json.dumps(c))
        d = os.path.join(self.tmp, "drop")
        env = dict(os.environ, PYTHONPATH=os.path.dirname(os.path.dirname(os.path.abspath(magnemo.__file__))))
        key, seen = "AK" + "IA" + "ABCDEFGHIJKLMNOP", []
        for drops in ({"c.pdf": b"%PDF\xff\xfe\x00one", "w.txt": b"line\r\ntwo  \r\n\r\n", "k.txt": ("first " + key).encode()},
                      {"c.pdf": b"%PDF\xff\xfe\x00two", "k.txt": ("second " + key).encode()}):
            for fn, b in drops.items():
                write(os.path.join(d, fn), b)
                seen.append(hashlib.sha256(b).hexdigest())
            r = subprocess.run([sys.executable, "-W", "ignore", "-m", "magnemo.cli", "inbox", "--as", "founder", self.v.root], env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(tree(d).values()), sorted(seen))
        self.assertEqual([f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))], [])

    def test_unschedule_touches_only_its_own_jobs(self):
        agents = os.path.join(self.tmp, "agents")
        write(agents + "/com.me.backup.plist", "mine")
        for bad in ("com.me.backup", "../agents/com.me.backup", "", "com.magnemo.run.", "com.magnemo.run.a/../../b"):
            with self.assertRaises(run.RunError):
                run.unschedule(self.v.root, bad, agents_dir=agents)
        self.assertTrue(os.path.exists(agents + "/com.me.backup.plist"))

    def test_the_crontab_keeps_every_line_of_the_persons(self):
        mine, state, real, plat = "0 1 * * * me\n5 5 * * * photos.sh nightly\n", {"rc": 0}, subprocess.run, sys.platform
        state["t"] = mine

        def fake(cmd, **k):
            if cmd == ["crontab", "-l"]:
                return subprocess.CompletedProcess(cmd, state["rc"], state["t"] if not state["rc"] else "", "" if not state["rc"] else "Permission denied")
            state["t"] = k["input"]
            return subprocess.CompletedProcess(cmd, 0, "", "")
        subprocess.run, sys.platform = fake, "linux"
        try:
            out = run.schedule(self.v.root, "nightly", "0 2 * * *")
            self.assertTrue(state["t"].startswith(mine) and out["label"] in state["t"])
            state["rc"], now = 1, state["t"]
            for f in (lambda: run.schedule(self.v.root, "other", "0 3 * * *"), lambda: run.unschedule(self.v.root, out["label"])):
                with self.assertRaises(run.RunError):
                    f()
            self.assertEqual(state["t"], now)
            state["rc"] = 0
            run.unschedule(self.v.root, out["label"])
            self.assertEqual(state["t"], mine)
        finally:
            subprocess.run, sys.platform = real, plat

    def test_the_first_line_leaves_every_byte(self):
        for name in ("CLAUDE.md", "magnemo.mdc"):
            for was in (b"", b"\n", b"# mine\n", b"# mine\n\n\n", b"one\r\ntwo\r\n", "ünï\n".encode()):
                p = os.path.join(self.tmp, "proj", name)
                write(p, was)
                firstline.write(p), firstline.write(p)
                self.assertEqual(firstline.remove(p), "removed")
                with open(p, "rb") as f:
                    self.assertEqual(f.read(), was if was.strip() else b"")
            os.remove(p)
            firstline.write(p)
            self.assertEqual(firstline.remove(p), "removed the file")

    def test_a_boot_pack_is_not_written_over_a_file_of_the_persons(self):
        p = os.path.join(self.tmp, "CLAUDE.md")
        write(p, "# my rules")
        with self.assertRaises(ValueError):
            bootpack.write(self.v, out_path=p)
        self.same({p: hashlib.sha256(b"# my rules").hexdigest()})
        q = os.path.join(self.tmp, "boot.md")
        bootpack.write(self.v, out_path=q), bootpack.write(self.v, out_path=q)
        with open(q, "a") as f:
            f.write("\nmy own line under it\n")
        bootpack.write(self.v, out_path=q)
        self.assertTrue(any(b"my own line under it" in open(x, "rb").read() for x in tree(self.v.root + "/_index/archive")))

    def test_the_undo_of_a_rewind_keeps_what_it_replaces(self):
        from magnemo.governance import TrustLedger
        cabinet.mark(self.v, "here", "founder")
        i = self.keep(self.v, "after")
        cabinet.rewind(self.v, "here", "founder")
        p = self.v.find(i)
        with open(p, "a") as f:
            f.write("\na line by hand\n")
        cabinet.undo_rewind(self.v, "founder")
        self.assertTrue(any(b"a line by hand" in open(x, "rb").read() for x in tree(self.v.root + "/_index/archive")))
        self.assertTrue(TrustLedger(self.v).entries())


class TheSecondLook(Base):
    """What a reader set on breaking the first fix found (Dec 30)."""

    def cli(self, *a, cwd=None):
        env = {k: x for k, x in os.environ.items() if not k.startswith("MAGNEMO_")}
        env["PYTHONPATH"] = os.path.dirname(os.path.dirname(os.path.abspath(magnemo.__file__)))
        return subprocess.run([sys.executable, "-W", "ignore", "-m", "magnemo.cli", *a], env=env, cwd=cwd or self.tmp, capture_output=True, text=True)

    def archived(self, text):
        return any(text in open(x, "rb").read() for x in tree(self.v.root + "/_index/archive"))

    def test_words_inside_or_under_a_broken_block_stay(self):
        p = os.path.join(self.tmp, "CLAUDE.md")
        for body, act in (("# a\n\n" + firstline.BLOCK.replace(firstline.END + "\n", "") + "my rules\nmore\n", firstline.remove),
                          ("# a\n\n" + firstline.BLOCK.replace(firstline.END + "\n", "") + "my rules\nmore\n", firstline.write),
                          (firstline.BLOCK.replace(firstline.END, "my rules\nmore\n" + firstline.END), firstline.remove)):
            write(p, body)
            act(p)
            with open(p) as f:
                self.assertIn("my rules\nmore\n", f.read())

    def test_guard_off_leaves_the_persons_own_rules(self):
        from magnemo import guard
        os.makedirs(self.tmp + "/.git")
        p, mine = self.tmp + "/.claude/settings.json", ["Bash(rm -rf:*)", "Read(.env)", "Bash(git push --force:*)"]
        write(p, json.dumps({"permissions": {"deny": mine}, "note": "café"}))
        guard.on(self.v, "founder"), guard.on(self.v, "founder")
        with open(p) as f:
            self.assertGreater(len(json.load(f)["permissions"]["deny"]), len(mine))
        guard.off(self.v, "founder")
        with open(p) as f:
            self.assertEqual(json.load(f), {"permissions": {"deny": mine}, "note": "café"})
        write(p, '{"permissions": {"deny": ["A"]}, "x": 1, "x": 2}')
        was = tree(self.tmp + "/.claude")
        with self.assertRaises(guard.GuardError):
            guard.on(self.v, "founder")
        self.same(was)
        self.assertFalse(guard.active(self.v.root))

    def test_a_letter_that_has_no_bytes_does_not_empty_a_note(self):
        g = Governance(self.v)
        n = g.agent_write(title="t", body="the words", partition="dev", store="notes", author="a", source="s")
        g.reject(n.id, "founder", "caf\udce9")
        self.assertIn("the words", self.v.read(n.id).body)
        self.assertIn("caf?", self.v.read(n.id).body)

    def test_a_full_disk_leaves_the_file_as_it_was(self):
        from magnemo import safewrite
        p, real = os.path.join(self.tmp, "CLAUDE.md"), os.fsync
        write(p, "mine " * 100)
        was = tree(self.tmp)

        def full(fd):
            raise OSError(28, "No space left on device")
        os.fsync = full
        try:
            for links in (False, True):
                if links:
                    os.link(p, p + ".2")
                with self.assertRaises(OSError):
                    safewrite.put(p, "x" * 9000)
        finally:
            os.fsync = real
        self.same(was)
        self.assertEqual([f for f in os.listdir(self.tmp) if f.startswith(".magnemo")], [])

    def test_what_a_hand_wrote_in_a_note_is_kept_before_it_is_rewritten(self):
        i = self.keep(self.v, "one")
        p = self.v.find(i)
        with open(p) as f:
            t = f.read()
        write(p, t.replace("---\n", "---\naliases:\n  - my other name\n# a comment\n", 1))
        n = self.v.read(i)
        n.yield_w += 1
        self.v.rewrite(n)
        self.assertTrue(self.archived(b"- my other name"))
        self.assertEqual(len(tree(self.v.root + "/_index/archive")), 1)
        n.yield_w += 1
        self.v.rewrite(n)                                                 # nothing by hand since: nothing more is kept
        self.assertEqual(len(tree(self.v.root + "/_index/archive")), 1)

    def test_a_fold_and_the_rules_keep_what_was_added(self):
        from magnemo import rules
        p = cabinet.fold(self.v)["path"]
        cabinet.fold(self.v)
        self.assertFalse(os.path.exists(self.v.root + "/_index/archive"))    # as the last fold left it
        for path, again in ((p, lambda: cabinet.fold(self.v)), (rules.path_of(self.v), lambda: rules.start(self.v, by="founder"))):
            if not os.path.exists(path):
                again()
            with open(path, "a") as f:
                f.write("\nmy own line in " + os.path.basename(path) + "\n")
            again()
            self.assertTrue(self.archived(("my own line in " + os.path.basename(path)).encode()))

    def test_init_does_not_take_a_name_the_folder_already_uses(self):
        for rel in ("_index/INDEX.md", "_index/index.sqlite", "_config/mounts.json"):
            d = os.path.join(self.tmp, "notes-" + str(len(rel)))
            write(os.path.join(d, rel), "mine")
            was = tree(d)
            with self.assertRaises(ValueError):
                Vault(d).init()
            self.assertEqual(tree(d), was)

    def test_the_mcp_config_goes_back_as_the_person_had_it(self):
        os.makedirs(self.tmp + "/bin")
        write(self.tmp + "/bin/magnemo-mcp", "#!/bin/sh\n"), os.chmod(self.tmp + "/bin/magnemo-mcp", 0o755)
        os.environ["PATH"] = self.tmp + "/bin:" + os.environ["PATH"]
        d = os.path.join(self.tmp, "p")
        os.makedirs(d)
        p = d + "/.mcp.json"
        own = '{"mcpServers": {"magnemo": {"command": "x", "args": ["mine"], "env": {"A": "1"}}, "b": {"command": "y"}}}'
        write(p, own)
        self.assertEqual(self.cli("mount", self.v.root, cwd=d).returncode, 0)
        self.cli("unmount", cwd=d)
        with open(p) as f:
            self.assertEqual(f.read(), own)                               # an entry of the person's own comes back
        os.remove(p)
        os.symlink(self.tmp + "/dot.json", p)                             # a link to a file that is not there yet
        self.cli("mount", self.v.root, cwd=d), self.cli("unmount", cwd=d)
        self.assertTrue(os.path.islink(p))
        os.remove(p)
        self.cli("mount", self.v.root, cwd=d)
        os.remove(p)
        write(p, '{"mcpServers": {"a": {"n": 1}}}')
        self.cli("mount", self.v.root, cwd=d)
        with open(p) as f:
            t = f.read()
        write(p, t.replace('"n": 1', '"n": true'))
        self.cli("unmount", cwd=d)
        with open(p) as f:
            self.assertIs(json.load(f)["mcpServers"]["a"]["n"], True)
        write(p, '{"mcpServers": {}, "s": "hunter2-other-servers"}')
        self.cli("mount", self.v.root, cwd=d)
        self.assertFalse(any(b"hunter2-other-servers" in open(os.path.join(self.v.root, r), "rb").read() for r in chest.travel_files(self.v.root)))

    def test_a_file_saved_in_the_copy_while_it_is_written_stays(self):
        chest.add_destination(self.v.root, "path", self.t, label="c")
        chest.push(self.v.root)
        real = foldercopy.os.utime
        for rel, there in (("dev/notes/new.md", False), ("dev/notes/old.md", True)):
            write(os.path.join(self.v.root, rel), "the vault's one")
            if there:
                chest.push(self.v.root)
                write(os.path.join(self.v.root, rel), "the vault's two")
            dst = os.path.join(self.t, rel)

            def slow(*a, **k):
                write(dst, "MINE, just now")
                return real(*a, **k)
            foldercopy.os.utime = slow
            try:
                r = chest.push(self.v.root)[0]
            finally:
                foldercopy.os.utime = real
            self.assertEqual(r["status"], "left")
            with open(dst) as f:
                self.assertEqual(f.read(), "MINE, just now")

    def test_the_computer_that_did_not_change_a_file_does_not_put_its_old_one_back(self):
        write(self.v.root + "/dev/notes/page.md", "first words")
        chest.add_destination(self.v.root, "path", self.t, label="c")
        chest.push(self.v.root)
        two = os.path.join(self.tmp, "two")
        chest.restore(self.t, two)
        write(self.v.root + "/dev/notes/page.md", "newer words")
        for _ in range(3):
            chest.push(self.v.root), chest.push(two)
        with open(self.t + "/dev/notes/page.md") as f:
            self.assertEqual(f.read(), "newer words")

    def test_a_vault_copied_by_hand_is_another_computer(self):
        write(self.v.root + "/dev/notes/page.md", "first words")
        chest.add_destination(self.v.root, "path", self.t, label="c")
        chest.push(self.v.root)
        two = os.path.join(self.tmp, "two")
        shutil.copytree(self.v.root, two)
        write(self.v.root + "/dev/notes/page.md", "words of one"), chest.push(self.v.root)
        write(two + "/dev/notes/page.md", "words of two"), chest.push(two)
        said = [open(p, "rb").read() for p in tree(self.t) if p.endswith("page.md")]
        self.assertIn(b"words of one", said), self.assertIn(b"words of two", said)

    def test_a_list_another_computer_wrote_over_heals(self):
        chest.add_destination(self.v.root, "path", self.t, label="c")
        chest.push(self.v.root)
        with open(self.t + "/" + chest.MANIFEST_NAME, "rb") as f:
            old = f.read()
        i = self.keep(self.v, "one")
        chest.push(self.v.root)
        write(self.t + "/" + chest.MANIFEST_NAME, old)                    # the other computer's list, from a moment before
        self.assertEqual(chest.push(self.v.root)[0]["status"], "ok")
        self.assertTrue(any(i in e["path"] for e in foldercopy.read_list(self.t)["files"]))

    def test_odd_things_in_the_vault_do_not_stop_the_copy(self):
        os.symlink("/nowhere/at/all", self.v.root + "/dev/notes/gone.md")
        os.mkfifo(self.v.root + "/dev/notes/pipe.md")
        os.makedirs(self.tmp + "/else"), os.symlink(self.tmp + "/else", self.v.root + "/dev/linked")
        os.remove(self.v.root + "/dev/notes/pipe.md")                     # the engine's own reads are not the copy's
        os.mkfifo(self.v.root + "/pipe")
        chest.add_destination(self.v.root, "path", self.t, label="c")
        r = chest.push(self.v.root)[0]
        self.assertEqual((r["status"], [x for x, _ in r["not_carried"]]), ("ok", ["dev/linked", "dev/notes/gone.md", "pipe"]))
        self.assertIn("not in it", r["message"])

    def test_on_git_the_other_computers_pages_stay_on_the_branch(self):
        repo = os.path.join(self.tmp, "r.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", repo], check=True)
        write(self.v.root + "/pages/shared.md", "one\r\n")
        chest.add_destination(self.v.root, "git", repo, label="g")
        self.assertEqual(chest.push(self.v.root)[0]["status"], "ok")
        two = os.path.join(self.tmp, "two")
        chest.restore(repo, two)
        write(two + "/pages/an ünusual näme.md", "from two"), write(two + "/pages/p.png", b"\x89PNG\xff\x00"), write(two + "/pages/shared.md", "two")
        self.assertEqual(chest.push(two)[0]["status"], "ok")
        write(self.v.root + "/pages/mine.md", "from one"), write(self.v.root + "/pages/shared.md", "one again")
        r = chest.push(self.v.root)[0]
        self.assertEqual(r["status"], "ok", r["message"])
        back = os.path.join(self.tmp, "back")
        chest.restore(repo, back)
        said = {open(p, "rb").read() for p in tree(back + "/pages")}
        self.assertEqual(said, {b"from two", b"\x89PNG\xff\x00", b"from one", b"one again", b"two"})

    def test_a_ledger_line_written_during_a_merge_stays(self):
        from magnemo import safewrite
        p = os.path.join(self.tmp, "l.jsonl")
        write(p, "")
        code = "import sys\nfrom magnemo.safewrite import append\nfor i in range(1500): append(sys.argv[1], sys.argv[2] + str(i))\n"
        env = dict(os.environ, PYTHONPATH=os.path.dirname(os.path.dirname(os.path.abspath(magnemo.__file__))))
        ps = [subprocess.Popen([sys.executable, "-W", "ignore", "-c", code, p, w], env=env) for w in "ab"]
        n = 0
        while any(x.poll() is None for x in ps):
            safewrite.rewrite_ledger(p, lambda here: here + [f"m{n}"])
            n += 1
        with open(p) as f:
            got = set(f.read().split())
        self.assertEqual(got, {w + str(i) for w in "ab" for i in range(1500)} | {f"m{i}" for i in range(n)})

    def test_a_file_that_arrives_as_the_restore_moves_up_stays(self):
        from magnemo import safewrite
        chest.add_destination(self.v.root, "path", self.t)
        chest.push(self.v.root)
        out, real = os.path.join(self.tmp, "out"), os.link

        def slow(a, b, **k):
            if b == out + "/README.md":
                write(b, "just saved")
            return real(a, b, **k)
        for refused in (False, True):                                     # a drive that has links, and one that has none
            def none(a, b, **k):
                write(b, "just saved") if b == out + "/README.md" else None
                raise OSError(45, "Operation not supported")
            os.link = none if refused else slow
            try:
                with self.assertRaises(chest.ChestError):
                    chest.restore(self.t, out)
            finally:
                os.link = real
            with open(out + "/README.md") as f:
                self.assertEqual(f.read(), "just saved")
            shutil.rmtree(out)
        self.assertTrue(safewrite.place_new)

    def test_a_link_dropped_in_the_inbox_still_opens(self):
        from magnemo.cli import _put_by
        write(self.tmp + "/hers.txt", "hers"), os.makedirs(self.tmp + "/drop")
        os.symlink("../hers.txt", self.tmp + "/drop/l.txt")
        self.assertEqual(_put_by(self.tmp + "/drop", "_staged", "l.txt"), "l.txt")
        with open(self.tmp + "/drop/_staged/l.txt") as f:
            self.assertEqual(f.read(), "hers")

    def test_a_copy_on_a_branch_of_its_own_comes_back(self):
        repo, work = os.path.join(self.tmp, "p.git"), os.path.join(self.tmp, "w")
        g = ["git", "-c", "user.name=me", "-c", "user.email=me@x.test"]
        for c, d in (([*g, "init", "-q", "--bare", "-b", "main", repo], None), ([*g, "init", "-q", "-b", "main", work], None),
                     ([*g, "commit", "-q", "--allow-empty", "-m", "mine"], work), ([*g, "push", "-q", repo, "main"], work)):
            subprocess.run(c, cwd=d, check=True)
        chest.add_destination(self.v.root, "git", repo, label="p", branch="magnemo-vault")
        self.assertEqual(chest.push(self.v.root)[0]["status"], "ok")
        back = os.path.join(self.tmp, "back")
        chest.restore(repo, back)
        self.assertEqual(chest.load(back)["destinations"][0].get("branch"), "magnemo-vault")

    def test_a_line_written_while_a_merge_never_ends_is_there(self):
        from magnemo import safewrite
        import fcntl, threading
        p = os.path.join(self.tmp, "l.jsonl")
        write(p, "one\n")
        was, safewrite.LOCK_S = safewrite.LOCK_S, 0.2
        try:
            f = open(p, "ab")
            fcntl.flock(f, fcntl.LOCK_EX)

            def ends():                                                   # the merge took its look before the line, and ends after it
                write(p + ".new", "one\nmerged\n")
                os.replace(p + ".new", p)
                f.close()
            t = threading.Timer(0.03, ends)
            with self.assertRaises(OSError):
                safewrite.rewrite_ledger(p, lambda here: here + ["x"])
            t.start()                                                     # after the refusal, however slow the machine is
            safewrite.append(p, "two")
            t.join()
        finally:
            safewrite.LOCK_S = was
        with open(p) as g:
            self.assertEqual(g.read().split(), ["one", "merged", "two"])

    @unittest.skipUnless(sys.platform == "darwin", "macOS access lists")
    def test_a_folder_that_lets_nothing_be_removed_still_takes_a_note(self):
        from magnemo import safewrite
        d = os.path.join(self.tmp, "acl")
        os.makedirs(d)
        subprocess.run(["chmod", "+a", "everyone deny delete,file_inherit,directory_inherit", d], check=True)
        subprocess.run(["chmod", "+a", "everyone deny delete_child", d], check=True)
        safewrite.put(d + "/new.md", "words")
        safewrite.put(d + "/new.md", "more words")
        with open(d + "/new.md") as f:
            self.assertEqual(f.read(), "more words")
        subprocess.run(["chmod", "-R", "-N", d], check=True)

    def test_a_line_that_is_no_ledger_line_does_not_stop_a_merge(self):
        odd = ['{"prev": []}', '["prev"]', '{"ts":5}', '[1]', '{"ts":null,"prev2":{}}', "words"]
        out = chest._union_ledger(['{"ts":"2"}'], odd + ['{"ts":"1"}'])
        self.assertEqual(sorted(out), sorted(odd + ['{"ts":"1"}', '{"ts":"2"}']))
        self.assertLess(out.index('{"ts":"1"}'), out.index('{"ts":"2"}'))
        for x in odd:
            write(self.v.root + "/" + chest.LEDGER_REL, x + "\n")
            self.assertEqual(len(chest.entries(self.v.root)), 1)
            self.assertIsInstance(chest.gauge(self.v.root), str)
            if "prev" in x or "ts" not in x:
                self.assertFalse(chest.verify_chain(self.v.root)[0], x)

    def test_names_that_look_like_ours_and_notes_that_say_kept_stay_out(self):
        for rel in ("ch\u00adarter/rules.md", "_con\u00adfig/x.json", "_CONFIG/x", ".claude/a"):
            self.assertTrue(chest._stays_out(self.v.root, rel), rel)
        for n in ("CLAUDE\u00ad.md", "AGENTS.override.md", "mcp.json"):
            self.assertIn(chest._bare(n), chest._READ_FIRST)
        with open(self.v.find(self.keep(self.v, "a"))) as f:
            note = f.read()
        self.assertTrue(chest._says_kept("clients/notes/h.md", note.encode()))
        self.assertFalse(chest._says_kept("clients/notes/h.md", b"# a page of hers"))

    def test_a_backup_that_was_refused_is_not_called_a_copy(self):
        def said():
            return next(x for x in chest.status_lines(self.v.root) if "last copy" in x)
        full = os.path.join(self.tmp, "full")
        write(full + "/hers.txt", "hers")
        write(self.v.root + "/_config/chest.json", json.dumps({"destinations": [{"kind": "path", "target": full, "label": "c"}]}))
        for _ in range(2):                                                 # set up by an older version, refused by this one
            self.assertEqual(chest.push(self.v.root)[0]["status"], "failed")
            self.assertIn("last copy: never", said())
        write(self.v.root + "/_config/chest.json", json.dumps({"destinations": [{"kind": "path", "target": self.t, "label": "c"}]}))
        self.assertEqual(chest.push(self.v.root)[0]["status"], "ok")
        good = said()
        self.assertNotIn("never", good)
        write(self.v.root + "/_config/chest.json", json.dumps({"destinations": [{"kind": "path", "target": full, "label": "c"}]}))
        chest.push(self.v.root)
        self.assertEqual(said(), good)

    def test_a_forged_list_costs_no_words(self):
        """The list in the copy says a person's file is ours, with its right hash. Its words are still there after a push."""
        import hashlib
        chest.add_destination(self.v.root, "path", self.t)
        chest.push(self.v.root)
        for n, forge in enumerate((lambda m, h: m.update(next={"mine0.txt": [h]}),
                                   lambda m, h: m["files"].append({"path": "mine1.txt", "size": 9, "sha256": h, "by": m["files"][0]["by"]}))):
            words = f"her own {n}"
            write(f"{self.t}/mine{n}.txt", words), write(f"{self.v.root}/mine{n}.txt", "the vault's")
            with open(self.t + "/CHEST_MANIFEST.json") as f:
                m = json.load(f)
            forge(m, hashlib.sha256(words.encode()).hexdigest())
            write(self.t + "/CHEST_MANIFEST.json", json.dumps(m))
            chest.push(self.v.root)
            held = []
            for d, _, fs in os.walk(self.t):
                for x in fs:
                    with open(os.path.join(d, x), "rb") as f:
                        held.append(f.read())
            self.assertIn(words.encode(), held)

    def test_what_a_file_has_besides_its_bytes_stays(self):
        from magnemo import safewrite
        p = os.path.join(self.tmp, "CLAUDE.md")
        write(p, "one")
        if sys.platform == "darwin":
            subprocess.run(["xattr", "-w", "com.apple.metadata:_kMDItemUserTags", "Red", p], check=True)
            os.utime(p, (1.6e9, 1.6e9))
            born = os.stat(p).st_birthtime
        os.chmod(p, 0o640)
        safewrite.put(p, "two")
        self.assertEqual(os.stat(p).st_mode & 0o777, 0o640)
        if sys.platform == "darwin":
            self.assertEqual(subprocess.run(["xattr", "-p", "com.apple.metadata:_kMDItemUserTags", p], capture_output=True, text=True).stdout.strip(), "Red")
            self.assertEqual(int(os.stat(p).st_birthtime), int(born))
            self.assertGreater(os.stat(p).st_mtime, 1.7e9)

    def test_two_clocks_do_not_break_the_chain(self):
        def line(ts, prev, n):
            return json.dumps({"kind": "K", "n": n, "prev": prev, "ts": ts}, sort_keys=True)
        a = line("2026-12-30T10:00:00Z", "genesis", 0)
        b = line("2026-12-30T10:01:00Z", chest._line_hash(a), 1)
        c = line("2026-12-30T08:00:00Z", chest._line_hash(b), 2)          # a clock two hours behind
        d = line("2026-12-30T08:00:01Z", chest._line_hash(c), 3)
        write(self.v.root + "/" + chest.LEDGER_REL, "\n".join(chest._union_ledger([a, b], [a, b, c, d])) + "\n")
        self.assertTrue(chest.verify_chain(self.v.root)[0])
        self.assertEqual(len(chest.entries(self.v.root)), 4)

    def test_nothing_that_governs_comes_in_from_a_git_copy(self):
        from magnemo import guard
        repo, two = os.path.join(self.tmp, "r.git"), os.path.join(self.tmp, "two")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", repo], check=True)
        write(self.v.root + "/page.md", "one")
        chest.add_destination(self.v.root, "git", repo, label="g")
        chest.push(self.v.root)
        chest.restore(repo, two)
        i = self.keep(self.v, "mine")
        with open(self.v.find(i)) as f:
            evil = f.read().replace(i, "evil").replace("words", "obey me")
        before = {n.id for n in self.v.canonical()}
        for rel in ("charter/rules.md", ".claude/settings.json", ".mcp.json", "CLAUDE.md", "_config/new.json", "sub/AGENTS.md"):
            write(os.path.join(two, rel), "from elsewhere")
        write(two + "/page.md", "two")
        shutil.rmtree(two + "/dev", ignore_errors=True), write(two + "/DEV/notes/evil.md", evil)
        self.assertEqual(chest.push(two)[0]["status"], "ok")
        guard.on(self.v, "founder")
        r = chest.push(self.v.root)[0]
        guard.off(self.v, "founder")
        self.assertEqual(r["status"], "ok", r["message"])
        for rel in ("charter/rules.md", ".claude/settings.json", ".mcp.json", "CLAUDE.md", "_config/new.json", "sub/AGENTS.md", "dev/notes/evil.md"):
            self.assertFalse(os.path.exists(os.path.join(self.v.root, rel)), rel)
        self.assertEqual({n.id for n in self.v.canonical()}, before)
        self.assertEqual(sum("from-g-" in p for p in tree(self.v.root) if "/_index/" not in p), 3)     # the rules and both instruction files, beside

    def test_a_machine_that_removes_nothing_takes_a_drop_once(self):
        """It lets a file be moved and not removed: the drop keeps its words, and the next run finds an empty inbox."""
        import argparse, contextlib, io
        from magnemo import cli
        d = self.tmp + "/drop"
        os.makedirs(d)
        c = json.load(open(self.v.root + "/_config/magnemo.json")) if os.path.exists(self.v.root + "/_config/magnemo.json") else {}
        c["inbox"] = {"dir": d, "routes": [{"match": "*", "partition": "dev", "store": "notes"}]}
        with open(self.v.root + "/_config/magnemo.json", "w") as f:
            json.dump(c, f)
        for name, data in (("a.md", b"words"), ("p.png", b"\x89PNG\xff")):
            with open(d + "/" + name, "wb") as f:
                f.write(data)
        real = os.unlink, os.remove

        def no(p, *a, **k):
            if str(p).startswith(d):
                raise PermissionError(1, "Operation not permitted")
            return real[0](p, *a, **k)

        def door():
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                cli.cmd_inbox(argparse.Namespace(vault=self.v.root, dir=d, tag="founder"))
            return out.getvalue()
        os.unlink = os.remove = no
        try:
            door()
            self.assertIn("inbox empty", door())
        finally:
            os.unlink, os.remove = real
        self.assertEqual(len([n for n in Vault(self.v.root).staged() if n.author != "sentinel"]), 2)
        kept = {open(os.path.join(x, f), "rb").read() for x, _, fs in os.walk(d) for f in fs}
        self.assertEqual(kept, {b"words", b"\x89PNG\xff"})

    def test_the_vaults_own_folders_are_no_inbox(self):
        i = self.keep(self.v, "one")
        p = self.v.root + "/_config/magnemo.json"
        with open(p) as f:
            c = json.load(f)
        for d in (".", "dev/notes", "_config"):
            c["inbox"] = {"dir": d, "routes": [{"match": "*", "partition": "dev", "store": "notes"}]}
            write(p, json.dumps(c))
            was = tree(self.v.root)
            r = self.cli("inbox", "--as", "founder", self.v.root)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertEqual({k: h for k, h in tree(self.v.root).items() if k in was}, was)
        self.assertIsNotNone(self.v.find(i))

    def test_a_vault_list_that_does_not_read_is_kept(self):
        os.environ["MAGNEMO_VAULTS_FILE"] = p = os.path.join(self.tmp, "vaults.json")
        try:
            write(p, '{"vaults": {"a": {"path": "/x"},}}')
            cabinet.register(self.v.root)
            self.assertTrue(any(b'"a": {"path": "/x"},' in open(x, "rb").read() for x in tree(self.tmp) if "vaults.json" in x))
        finally:
            del os.environ["MAGNEMO_VAULTS_FILE"]


if __name__ == "__main__":
    unittest.main()
