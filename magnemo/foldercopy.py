"""magnemo.foldercopy — a copy of the vault in a folder the person owns (the chest's "path" kind).

THE RULE: a file MAGNEMO did not put there is never removed, never replaced and never moved. A file it did put there is
never removed either: when it leaves the vault it is set aside, whole, in MAGNEMO_SET_ASIDE/<day>/ inside the copy.

How it knows what it put there: CHEST_MANIFEST.json, one line a file with its sha256, the id of the vault it belongs to,
and the id of the computer that wrote it. The list is written before the first file is (with what is about to be
written), so a push killed half way is finished by the next one.

A folder is refused when it is, holds or sits in the vault; when it is or holds the home folder; when it is a drive's
root; when it has files in it and no list of ours; when the list is another vault's. Paths are compared as files on
disk (same device, same inode), so a link or another letter case is seen for what it is.

Two computers may keep one copy. Each puts its own files there and never sets aside the other's; a ledger there holds the
lines of both; a file only the other one has changed since they last met stays as the other left it.

Until 0.7.2.3 the copy was a mirror: every push removed what was in the folder and not in the vault (since 0.6.1).
"""
from __future__ import annotations
import hashlib, json, os, re, secrets, stat, sys, time

from .chest import ChestError, LEDGER_REL, MANIFEST_NAME, STATE_REL, _union_ledger
from .safewrite import PART, place_new

ASIDE = "MAGNEMO_SET_ASIDE"
VAULT_KIND = "CHEST_VAULT"                                # the ledger line that holds the vault's own id
OS_LITTER = {".DS_Store", ".localized", "Thumbs.db", "desktop.ini", "Icon\r"}      # what a file browser leaves in an empty folder
HOLD_S = 5.0                                              # how long a push waits for another one of the same vault


# ---------------------------------------------------------------- where a copy may live
def _same(a: str, b: str) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def within(inner: str, outer: str) -> bool:
    """Is `inner` the folder `outer`, or anywhere inside it? Links are followed, and each folder on the way up is
    compared as a file on disk, so another letter case or another spelling of an accent is the same folder."""
    p = os.path.realpath(inner)
    while True:
        if _same(p, outer):
            return True
        up = os.path.dirname(p)
        if up == p:
            break
        p = up
    a, b = os.path.realpath(inner), os.path.realpath(outer)
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


def _homes() -> list:
    out = [os.path.expanduser("~")]
    try:
        import pwd
        out.append(pwd.getpwuid(os.getuid()).pw_dir)
    except (ImportError, KeyError, AttributeError):
        pass
    return [h for h in out if h and os.path.isdir(h)]


def _entries(target: str) -> list:
    return [n for n in os.listdir(target) if n not in OS_LITTER and not n.startswith(("._", PART))]


# ---------------------------------------------------------------- the list, and whose it is
def read_list(target: str):
    """The folder's CHEST_MANIFEST.json if it has the shape of ours, else None (none there, or a file of the person's)."""
    p = os.path.join(target, MANIFEST_NAME)
    if os.path.islink(p) or not os.path.isfile(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            m = json.load(f)
        if not (isinstance(m["vault_hash"], str) and re.fullmatch(r"[0-9a-f]{64}", m["vault_hash"]) and isinstance(m["written"], str)):
            return None
        for e in m["files"]:
            if not (isinstance(e["path"], str) and re.fullmatch(r"[0-9a-f]{64}", e["sha256"])):
                return None
        if not isinstance(m.get("next", {}), dict):
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return m


def _ledger_lines(root: str) -> list:
    try:
        with open(os.path.join(root, LEDGER_REL), encoding="utf-8") as f:
            return [ln.rstrip("\n") for ln in f if ln.strip()]
    except (OSError, UnicodeDecodeError):
        return []


def _ids(lines: list) -> list:
    out = []
    for ln in lines:
        if VAULT_KIND in ln:
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            if e.get("kind") == VAULT_KIND and e.get("vault"):
                out.append(e["vault"])
    return out


def is_ours(root: str, target: str, m: dict) -> bool:
    """The list belongs to this vault: it carries an id this vault's chest ledger holds, or (a list from before ids, or
    from this vault restored on another computer) the ledger in the copy and the one here share a line. Every line is
    chained to the one before it, so two vaults never share one."""
    here = _ledger_lines(root)
    if m.get("vault") and m["vault"] in _ids(here):
        return True
    return bool(set(here) & set(_ledger_lines(target)))


def vault_id(root: str, prefer: str = "") -> str:
    from . import chest
    have = _ids(_ledger_lines(root))
    if prefer and prefer in have:
        return prefer
    if have and not prefer:
        return have[0]
    new = prefer or secrets.token_hex(16)
    chest._append(root, {"kind": VAULT_KIND, "vault": new})
    return new


def check_place(root: str, target: str):
    """May this folder hold the copy? Returns its list when it already is this vault's copy, None when it is empty or
    not made yet; raises ChestError, in plain words, for everything else. Writes nothing."""
    pick = "Nothing was written there. Pick a new, empty folder for the copy."
    if within(target, root):
        raise ChestError("A copy inside the vault itself is not a copy. Choose a folder outside the vault "
                         "(an external drive, a synced folder, a second machine).")
    if within(root, target):
        raise ChestError(f"'{target}' holds the vault itself, so it can't be the vault's copy. {pick}")
    if any(within(h, target) for h in _homes()):
        raise ChestError(f"'{target}' is your home folder, or holds it. {pick}")
    if not os.path.lexists(target):
        return None
    if not os.path.isdir(target):
        raise ChestError(f"'{target}' is not a folder. {pick}")
    m = read_list(target)
    if m is not None:
        if is_ours(root, target, m):
            return m
        raise ChestError(f"'{target}' is another vault's copy. {pick}")
    if os.path.ismount(target) or os.path.dirname(os.path.realpath(target)) == os.path.realpath(target):
        raise ChestError(f"'{target}' is a whole drive. Nothing was written there. Make a new folder on it and use that.")
    if _entries(target):
        raise ChestError(f"'{target}' already has files in it, and MAGNEMO did not put them there. {pick}")
    return None


# ---------------------------------------------------------------- one push at a time
class _Hold:
    """One push of a vault at a time on this computer. The file stays; the lock on it ends with the process."""
    def __init__(self, root: str):
        d = os.path.join(root, STATE_REL)
        os.makedirs(d, exist_ok=True)
        self.f = open(os.path.join(d, "push.lock"), "a")

    def _try(self) -> bool:
        try:
            if sys.platform == "win32":
                import msvcrt
                self.f.seek(0)
                msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    def __enter__(self):
        t0 = time.monotonic()
        while not self._try():
            if time.monotonic() - t0 > HOLD_S:
                self.f.close()
                raise ChestError("another copy of this vault is being made right now.")
            time.sleep(0.05)
        return self

    def __exit__(self, *_):
        self.f.close()


def _machine(root: str) -> str:
    """This computer's own id for this vault. It lives in _index/chest/, which never leaves, with the number the disk gave
    that very file: in a vault copied by hand the file has another number, and the copy gets an id of its own."""
    d = os.path.join(root, STATE_REL)
    for name in sorted(n for n in os.listdir(d) if n.startswith("machine-")):
        p = os.path.join(d, name)
        try:
            with open(p, encoding="utf-8") as f:
                new, _, node = f.read().strip().partition(" ")
                if new and node == str(os.fstat(f.fileno()).st_ino):
                    return new
        except OSError:
            continue
    new = secrets.token_hex(8)
    with open(os.path.join(d, "machine-" + new), "x", encoding="utf-8") as f:
        f.write(f"{new} {os.fstat(f.fileno()).st_ino}\n")
    return new


# ---------------------------------------------------------------- one file at a time
def _sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _through(target: str, rel: str) -> str:
    """'' when every folder on the way to `rel` is a real folder of the copy (or not there yet); else what is in the way."""
    p = target
    for part in rel.split("/")[:-1]:
        p = os.path.join(p, part)
        if os.path.islink(p):
            return "it is behind a link"
        if os.path.lexists(p) and not os.path.isdir(p):
            return "a file has its folder's name"
    return ""


def _folders(target: str, rel: str) -> None:
    """Make the folders on the way to `rel`, one at a time from the copy down. The copy's own folder is never made here:
    when the drive goes away half way, this fails instead of starting a new copy where the drive used to be."""
    p = target
    for part in rel.split("/")[:-1]:
        p = os.path.join(p, part)
        try:
            os.mkdir(p)
        except FileExistsError:
            pass


def _unlock(path: str) -> None:
    """A copy made before 0.7.2.3 took the guard's lock with it. Called only for a file whose bytes are the list's."""
    if hasattr(os, "chflags"):
        try:
            os.chflags(path, 0, follow_symlinks=False)
        except (OSError, NotImplementedError):
            pass


def _swap(tmp: str, dst: str) -> None:
    try:
        os.replace(tmp, dst)
    except PermissionError:
        if not os.path.lexists(dst):
            raise
        _unlock(dst)
        os.replace(tmp, dst)


class _Part:
    """A new file of ours beside where it is going, under a name nobody else has; put in place whole, or not at all."""
    def __init__(self, dst: str):
        self.dst, self.tmp = dst, os.path.join(os.path.dirname(dst), PART + secrets.token_hex(8))
        self.fd = os.open(self.tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)

    def __enter__(self):
        self.f = os.fdopen(self.fd, "wb")
        return self

    def __exit__(self, kind, *_):
        self.f.close()
        if os.path.lexists(self.tmp):                     # it was not put in place: this process made it a moment ago
            try:
                os.remove(self.tmp)
            except OSError:
                pass

    def place(self, was=None, new: bool = False) -> bool:
        """In its place, whole. `was`: the file there as it was looked at (os.lstat), `new`: nothing was there. When that is
        not so any more (someone saved a file there while this one was being written), nothing is touched: False."""
        self.f.flush()
        os.fsync(self.f.fileno())
        self.f.close()
        if new:
            return place_new(self.tmp, self.dst)
        if was is not None:
            try:
                now = os.lstat(self.dst)
            except FileNotFoundError:
                return place_new(self.tmp, self.dst)
            if (now.st_ino, now.st_size, now.st_mtime_ns) != (was.st_ino, was.st_size, was.st_mtime_ns):
                return False
        _swap(self.tmp, self.dst)
        return True


def _write_list(target: str, m: dict) -> None:
    with _Part(os.path.join(target, MANIFEST_NAME)) as p:
        p.f.write(json.dumps(m, indent=1, sort_keys=True).encode("utf-8"))
        p.place()


def _grew(rel: str, src: str, dst: str) -> bool:
    """A ledger here that begins with every byte of the one there: it only grew, so nothing is lost by putting it in
    its place."""
    if not (rel.startswith("_ledger/") and rel.endswith(".jsonl")):
        return False
    n = os.path.getsize(dst)
    if n > os.path.getsize(src):
        return False
    with open(src, "rb") as a, open(dst, "rb") as b:
        while n > 0:
            x, y = a.read(min(n, 1 << 20)), b.read(min(n, 1 << 20))
            if not y or x != y:
                return False
            n -= len(y)
    return True


def _lines(path: str) -> list:
    with open(path, encoding="utf-8") as f:
        return [ln.rstrip("\n") for ln in f if ln.strip()]


def _one_ledger(rel: str, src: str, dst: str) -> bool:
    """The file there is this vault's ledger, whoever wrote it last: the two share a line."""
    if not (rel.startswith("_ledger/") and rel.endswith(".jsonl")):
        return False
    try:
        return bool(set(_lines(src)) & set(_lines(dst)))
    except UnicodeDecodeError:
        return False


def _both(src: str, dst: str):
    """A ledger two computers write: the lines of both, in the order they were written; None when it does not read as one."""
    try:
        here, there = _lines(src), _lines(dst)
    except UnicodeDecodeError:
        return None
    out = _union_ledger(here, there)
    return ("\n".join(out) + "\n").encode("utf-8") if out else None


def _set_aside(target: str, rel: str, day: str) -> None:
    """Move one file of ours, whole, to MAGNEMO_SET_ASIDE/<day>/<its path>; when that name is taken, to <day>-2/, and on."""
    to, i = f"{ASIDE}/{day}/{rel}", 2
    while os.path.lexists(os.path.join(target, to)):
        to, i = f"{ASIDE}/{day}-{i}/{rel}", i + 1
    why = _through(target, to)
    if why:
        raise ChestError(f"{ASIDE} in the copy can't be used: {why}.")
    _folders(target, to)
    src, dst = os.path.join(target, rel), os.path.join(target, to)
    try:
        os.rename(src, dst)
    except PermissionError:
        _unlock(src)
        os.rename(src, dst)


# ---------------------------------------------------------------- THE PUSH
def push(root: str, dest: dict, files: list, vault_hash: str, met: dict | None = None) -> dict:
    """Bring the copy up to date with `files` (paths inside the vault). `met`: the sha256 each file had here when this vault
    and the copy last matched. Returns {"left": [(path, why)], "aside": n}: what was in the way and stayed as it was, and how
    many files were set aside."""
    met = met or {}
    from . import chest
    target = os.path.abspath(dest["target"])
    with _Hold(root):
        m = check_place(root, target)
        if m is None:
            if not os.path.isdir(target) and chest._load_manifest(root, dest["label"]):
                raise ChestError(f"the folder '{target}' is not there. If it is on a drive, plug it in. If you removed the "
                                 "copy, make an empty folder there and it starts again.")
            os.makedirs(target, exist_ok=True)
        # from here every path is the real one: a link that is pointed somewhere else half way changes nothing
        target = os.path.realpath(target)
        me = _machine(root)
        vid = vault_id(root, (m or {}).get("vault", ""))
        files = list(files) + ([LEDGER_REL] if LEDGER_REL not in files else [])
        known = {}
        if m:
            mine = "" if m.get("vault") else next((e.get("hash") for e in reversed(chest.entries(root))
                                                   if e.get("kind") == "CHEST_PUSH" and e.get("hash") == m["vault_hash"]), None)
            for e in m["files"]:                          # a list from before ids: ours if this ledger has its push
                known[e["path"]] = dict(e, by=e.get("by") or (me if mine else "another"))
        coming = dict((m or {}).get("next") or {})
        left, aside, day = [], 0, chest._now().strftime("%Y-%m-%d")
        want, stats = {}, {}
        for rel in files:
            src = os.path.join(root, *rel.split("/"))
            try:
                stats[rel] = os.stat(src)
                e = known.get(rel)
                want[rel] = _sha(src) if stat.S_ISREG(stats[rel].st_mode) else None
            except FileNotFoundError:                     # it left the vault since the list was made: the next push sees it
                continue
        want = {r: h for r, h in want.items() if h}

        touched = set()                                   # what this push wrote, or took off the list

        def save(state: str) -> None:
            # another computer may have written its list since this one was read: its lines stay
            for e in (read_list(target) or {}).get("files", []):
                if e.get("by") not in (None, me) and e["path"] not in touched and known.get(e["path"], {}).get("sha256") != e["sha256"]:
                    known[e["path"]] = e
            _write_list(target, {"made_by": "magnemo", "vault": vid, "vault_hash": vault_hash, "written": chest._now_iso(),
                                 "state": state, "files": [known[r] for r in sorted(known)],
                                 **({"next": coming} if state != "whole" else {})})

        def ours(rel: str, there: str) -> bool:
            return there in {(known.get(rel) or {}).get("sha256")} | set(coming.get(rel) or [])

        # 1 · what will be written goes on the list first
        before = dict((m or {}).get("next") or {})         # what a push that was cut had said it would write
        for rel, h in want.items():
            if rel not in known and rel not in before and os.path.lexists(os.path.join(target, *rel.split("/"))):
                continue                                  # not ours, and not going to be
            if rel not in known or known[rel]["sha256"] != h:
                coming.setdefault(rel, [])
                if h not in coming[rel]:
                    coming[rel].append(h)
        save("copying")

        # 2 · every file that changed, or is not there, or does not look as it was left
        for rel in sorted(want):
            src, dst = os.path.join(root, *rel.split("/")), os.path.join(target, *rel.split("/"))
            if rel == MANIFEST_NAME or rel.split("/")[0] == ASIDE:
                left.append((rel, "the copy uses that name itself"))
                continue
            why = _through(target, rel)
            if why:
                left.append((rel, why))
                continue
            e, data, st = known.get(rel), None, None
            if os.path.lexists(dst):
                st = os.lstat(dst)
                if not stat.S_ISREG(st.st_mode):
                    left.append((rel, "something else there has its name"))
                    continue
                if e is None and (rel not in before or _sha(dst) not in before[rel]) and not _one_ledger(rel, src, dst):
                    if _sha(dst) == want[rel]:            # byte for byte the vault's own: another computer's, that its list lost
                        known[rel] = {"path": rel, "size": st.st_size, "sha256": want[rel], "mtime": st.st_mtime_ns, "by": "another"}
                        touched.add(rel)
                    else:
                        left.append((rel, "a file MAGNEMO did not write has its name"))
                    continue
                if e and e["sha256"] == want[rel] and e.get("size") == st.st_size and e.get("mtime") == st.st_mtime_ns:
                    continue                              # as it was left, and the vault's has not changed
                there = _sha(dst)
                if there == want[rel]:
                    known[rel] = {"path": rel, "size": st.st_size, "sha256": there, "mtime": st.st_mtime_ns,
                                  "by": e["by"] if e and e["by"] != "another" else me}
                    touched.add(rel)
                    continue
                if not _grew(rel, src, dst):
                    if not ours(rel, there) and not _one_ledger(rel, src, dst):
                        left.append((rel, "someone changed it in the copy"))
                        continue
                    if rel.startswith("_ledger/") and rel.endswith(".jsonl"):
                        data = _both(src, dst)
                        if data is not None and hashlib.sha256(data).hexdigest() == there:
                            continue                      # it has every line of this one already
                    if data is None and there != met.get(rel):
                        if e and e["by"] != me and there == e["sha256"] and met.get(rel) == want[rel]:
                            continue                      # only the other computer changed it since they last met: its own stays
                        _set_aside(target, rel, day)      # this vault's own record does not have it: kept, then ours goes in
                        aside, st = aside + 1, None
            _folders(target, rel)
            with _Part(dst) as p:
                h = hashlib.sha256()
                if data is not None:
                    p.f.write(data)
                    h.update(data)
                else:
                    try:
                        with open(src, "rb") as f:
                            for chunk in iter(lambda: f.read(1 << 20), b""):
                                p.f.write(chunk)
                                h.update(chunk)
                    except FileNotFoundError:
                        continue
                got = h.hexdigest()
                if got != want[rel]:                      # it grew between the list and the copy: the list first, again
                    coming.setdefault(rel, []).append(got)
                    save("copying")
                p.f.flush()
                try:
                    os.utime(p.tmp, ns=(stats[rel].st_atime_ns, stats[rel].st_mtime_ns))
                    os.chmod(p.tmp, stat.S_IMODE(stats[rel].st_mode) | 0o600)
                except OSError:
                    pass                                  # a drive that keeps no times or modes
                if not p.place(st, new=st is None):
                    left.append((rel, "a file was saved there under its name while it was being copied"))
                    continue
            st = os.lstat(dst)
            touched.add(rel)
            known[rel] = {"path": rel, "size": st.st_size, "sha256": got, "mtime": st.st_mtime_ns, "by": me}

        # 3 · what this computer put there and the vault no longer has: set aside. Another computer's files stay
        for rel in sorted(set(known) - set(files)):
            e, dst = known[rel], os.path.join(target, *rel.split("/"))
            if e["by"] != me:
                continue
            touched.add(rel)
            if rel not in met and not chest._is_noise(rel):    # a list says it is ours, and this vault never had it: it stays
                known.pop(rel)
                continue
            if ".." in rel.split("/") or os.path.isabs(rel) or _through(target, rel) or os.path.islink(dst) or not os.path.isfile(dst):
                known.pop(rel)
                continue
            if ours(rel, _sha(dst)):
                _set_aside(target, rel, day)
                aside += 1
            known.pop(rel)                                # changed since by someone: it is theirs now, and it stays
        save("whole")
        return {"left": left, "aside": aside}


# ---------------------------------------------------------------- reading a copy back
def listed(src: str):
    """The paths a restore takes from a folder copy: what its list names. None when the list does not read (then a restore
    takes every file, as it did before)."""
    m = read_list(src)
    if m is None:
        return None
    return {e["path"] for e in m["files"]} | set(m.get("next") or {})
