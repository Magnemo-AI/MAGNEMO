"""magnemo.safewrite — the one way a file is written over (0.7.2.3).

The new text is made into bytes first, written whole to a file of its own beside the old one, and only then put in its
place. A letter that can't be written, a full disk or a stop half way leaves the old file as it was. A link is written
through, never replaced; a file that may not be written is refused.

`place_new` puts a file under a name only when nothing has that name. `append` adds one line to a ledger, and
`rewrite_ledger` is the merge's: both hold the same lock, so no line falls between them. A program that keeps a file open
across a rewrite writes to the old one, as with any editor that saves whole.
"""
from __future__ import annotations
import contextlib, locale, os, secrets, stat, sys, time

PART = ".magnemo-part-"                                   # a file on its way in: this name, then a random one
LOCK_S = 10.0


def _bytes(data, encoding, newline) -> bytes:
    if isinstance(data, (bytes, bytearray)):
        return bytes(data)
    if newline is None and os.linesep != "\n":
        data = data.replace("\n", os.linesep)
    enc = encoding or locale.getpreferredencoding(False)
    # half a letter (a terminal's bad byte) has no bytes in any encoding: it is written as "?", and the rest is whole
    return "".join("?" if "\ud800" <= c <= "\udfff" else c for c in data).encode(enc) if any("\ud800" <= c <= "\udfff" for c in data) else data.encode(enc)


def _in_place(path: str, data: bytes) -> None:
    """For a file with a second name (a hard link), or in a folder that takes no new file: written where it is, and put
    back as it was if that fails."""
    with open(path, "r+b") as f:
        was = f.read()
        try:
            f.seek(0)
            f.write(data)
            f.truncate()
            f.flush()
            os.fsync(f.fileno())
        except OSError:
            f.seek(0)
            f.write(was)
            f.truncate()
            raise


def _carry_over(old: str, new: str, st) -> None:
    """What a file has besides its bytes, onto the one that takes its place: Finder tags and other attributes, the access
    list, the day it was made. A drive that keeps none of these changes nothing."""
    try:
        if sys.platform == "darwin":
            import ctypes
            ctypes.CDLL(None).copyfile(os.fsencode(old), os.fsencode(new), None, 1 | 4)     # COPYFILE_ACL | COPYFILE_XATTR
            now = os.stat(new)
            os.utime(new, (st.st_birthtime, st.st_birthtime))                               # an earlier time moves the birthday back
            os.utime(new, ns=(now.st_atime_ns, now.st_mtime_ns))
            if st.st_flags & stat.UF_HIDDEN:
                os.chflags(new, stat.UF_HIDDEN)
        elif hasattr(os, "listxattr"):
            for k in os.listxattr(old):
                os.setxattr(new, k, os.getxattr(old, k))
    except (OSError, AttributeError):
        pass


def put(path: str, data, encoding: str | None = None, newline: str | None = None, mode: int = 0o666) -> bytes:
    """Write `data` (text or bytes) as the whole of `path`. Returns the bytes written."""
    raw = _bytes(data, encoding, newline)
    real = os.path.realpath(path)
    try:
        st = os.stat(real)
    except FileNotFoundError:
        st = None
    if st is not None and (not stat.S_ISREG(st.st_mode) or not os.access(real, os.W_OK)):
        raise PermissionError(f"{path} can't be written over; it was left as it is")
    if st is not None and st.st_nlink > 1:
        _in_place(real, raw)
        return raw
    tmp = os.path.join(os.path.dirname(real), PART + secrets.token_hex(8))
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), mode)
    except PermissionError:
        if st is None:
            raise
        _in_place(real, raw)
        return raw
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        if st is not None:
            os.chmod(tmp, stat.S_IMODE(st.st_mode))
            _carry_over(real, tmp, st)
        try:
            os.replace(tmp, real)
        except PermissionError:                           # an access list that lets nothing be renamed or removed there
            if st is None:
                with open(real, "xb") as f:
                    f.write(raw)
            else:
                _in_place(real, raw)
    finally:
        if os.path.lexists(tmp):                          # it was not put in place: this call made it a moment ago
            try:
                os.remove(tmp)
            except PermissionError:
                import subprocess
                subprocess.run(["chmod", "-N", tmp], capture_output=True)      # the list came with the folder; this file is ours
                with contextlib.suppress(OSError):
                    os.remove(tmp)
    return raw


def place_new(src: str, dst: str) -> bool:
    """Give the file `src` the name `dst`, only if nothing has it. False, and nothing changed, when something does."""
    if os.path.lexists(dst):
        return False
    if os.path.islink(src) or not os.path.isfile(src):    # a folder or a link: a rename never goes over a folder with files in it
        os.rename(src, dst)
        return True
    try:
        os.link(src, dst)                                 # fails when the name was taken a moment ago
    except FileExistsError:
        return False
    except OSError:                                       # a drive with no links (a USB stick's ExFAT): asked once more, then moved
        if os.path.lexists(dst):
            return False
        os.rename(src, dst)
        return True
    os.unlink(src)                                        # the same file has its new name already
    return True


# ---------------------------------------------------------------- the ledgers
@contextlib.contextmanager
def _locked(f):
    """The lock on an open ledger, held until the block ends. Gives "held", "busy" (someone has had it for LOCK_S seconds) or
    "none" (a drive that keeps no locks: written as before)."""
    held, how = False, "none"
    try:
        import fcntl
    except ImportError:
        yield how
        return
    t0 = time.monotonic()
    while not held:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            held, how = True, "held"
        except BlockingIOError:
            if time.monotonic() - t0 > LOCK_S:
                how = "busy"
                break
            time.sleep(0.005)
        except OSError:
            break
    try:
        yield how
    finally:
        if held:
            fcntl.flock(f, fcntl.LOCK_UN)


def _still_there(f, path: str) -> bool:
    """The open file is the one that has this name now (a merge puts a new file in the ledger's place)."""
    try:
        a, b = os.fstat(f.fileno()), os.stat(path)
    except FileNotFoundError:
        return False
    return (a.st_ino, a.st_dev) == (b.st_ino, b.st_dev)


def append(path: str, line: str, encoding: str = "utf-8") -> None:
    """One line at the end of a ledger, whole, whoever else is writing."""
    raw, late = (line.rstrip("\n") + "\n").encode(encoding), False
    while True:
        with open(path, "ab") as f:
            with _locked(f) as how:
                if not _still_there(f, path):             # a merge finished while this one waited: the new file, then
                    continue
                if late:                                  # written once already, without the lock: is it in the new file?
                    with open(path, "rb") as g:
                        if raw in g.read().splitlines(True):
                            return
                f.write(raw)
                f.flush()
        if how == "held":
            return
        late = True                                       # no lock: a merge may have been half way, so it is looked at again
        time.sleep(0.05 if how == "busy" else 0)
        with open(path, "rb") as g:
            if raw in g.read().splitlines(True) and how == "none":
                return


def rewrite_ledger(path: str, make) -> None:
    """The merge: `make(lines) -> lines` gets every line there is now and returns them with the other copy's. The new ledger
    is put in place whole while the lock is held, so it is the old one or the new one at every moment, and whoever is
    waiting to append gets their line into the new one."""
    while True:
        with open(path, "a+b") as f:
            with _locked(f) as how:
                if how == "busy":
                    raise OSError(f"{os.path.basename(path)} is being written by something else. Nothing was changed; the next push tries again.")
                if not _still_there(f, path):
                    continue
                f.seek(0)
                was = f.read()
                lines = [ln for ln in was.decode("utf-8").split("\n") if ln.strip()]
                out = make(list(lines))
                if set(lines) - set(out):
                    raise ValueError("a merge may not lose a ledger line")
                data = ("\n".join(out) + ("\n" if out else "")).encode("utf-8")
                if data == was:
                    return
                if os.name == "nt":                       # an open file can't be replaced there
                    f.close()
                put(path, data)
                return
