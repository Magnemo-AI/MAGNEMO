"""magnemo.guard — THE GUARD (P-34, #147): the engine between the hand and EVERY file.

"The agent can't delete what it was never allowed to write."

`magnemo guard <vault>` makes the memory physically owner-immutable at the OS
level: every canonical note file and every rendered file gets the immutable flag
(macOS `chflags uchg`; on Linux `chmod a-w`, which is advisory for the owner —
said plainly). Directories stay unflagged so the engine can still ADD canon and
renders; a flagged file refuses overwrite and `rm -rf` even from its owner. The
engine unlocks a file only around its own supersession writes and relocks it.

Beside the vault, agents get a writable `work/` directory. For the body (Claude
Code) the guard writes deny rules into the repo's `.claude/settings.json`:
destructive shell patterns, and any Edit/Write under the vault and the render
root except `inbox/` and `work/`. `guard --off` reverses everything, ledgered,
and is a keyholder verb.

Supersession everywhere: every engine write to an existing render path archives
the prior bytes under `_index/archive/<relpath>/<ts>-<sha12>` (the ledger keeps
the prior hash); a deleted render is re-rendered from canon by `doctor`;
`magnemo restore <path|id> [--to <version>]` brings a version back in one command.
"""
from __future__ import annotations
import os, sys, json, hashlib, secrets, subprocess, stat, contextlib
from .safewrite import PART, append, place_new, put
from .vault import Vault, now_iso

STATE_REL = "_index/guard.json"
ARCHIVE_REL = "_index/archive"
LOCKS_REL = "_index/chest/guard-locks.jsonl"              # Linux: what the guard locked on this computer; the folder never leaves it
DENY_SHELL = ["Bash(rm -rf:*)", "Bash(rm -r:*)", "Bash(rm -fr:*)", "Bash(git push --force:*)", "Bash(git push -f:*)",
              "Bash(git clean:*)", "Bash(chmod:*)", "Bash(chown:*)", "Bash(chflags:*)", "Bash(git reset --hard:*)"]


class GuardError(Exception):
    pass


def _state_path(root): return os.path.join(root, STATE_REL)


def state(root: str) -> dict:
    p = _state_path(root)
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {"active": False}


def active(root: str) -> bool:
    return bool(state(root).get("active"))


def _render_root(v: Vault):
    from .config import load_config
    rr = (load_config(v.root).get("render") or {}).get("root", "")
    return os.path.normpath(os.path.join(v.root, rr)) if rr else None


def _vault_files(v: Vault) -> list:
    """The files inside the vault the guard flags: canonical notes, the rules the person kept, the vault's declarations."""
    out = []
    for p in v.partitions:
        for _, d in v.store_dirs(p):
            if os.path.isdir(d):
                out += [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".md")]
    from .rules import path_of as _rules_path
    rf = _rules_path(v)
    if os.path.isfile(rf):
        out.append(rf)                                    # P-113: the rules the person kept
    cfgdir = os.path.join(v.root, "_config")
    if os.path.isdir(cfgdir):
        out += [os.path.join(cfgdir, f) for f in os.listdir(cfgdir) if f.endswith(".json")]   # the vault's own declarations
    return out


def guarded_files(v: Vault) -> list:
    """Files the guard flags: canonical note files, and rendered files that exist
    for canonical notes (plus everything under a rendered receipts/ tree)."""
    out = _vault_files(v)
    rr = _render_root(v)
    if rr:
        from .governance import Governance
        g = Governance(v)
        for n in v.canonical():
            path = g.render_path(n)
            if path and os.path.isfile(path):
                out.append(path)
    return sorted(p for p in set(out) if not os.path.islink(p))     # a link's file is somewhere else, and not the vault's


def ledger_files(v: Vault) -> list:
    """Append-only files: every .jsonl under _ledger (incl. rooms/)."""
    out = []
    ld = os.path.join(v.root, "_ledger")
    for dp, dn, fn in os.walk(ld):
        out += [os.path.join(dp, f) for f in fn if f.endswith(".jsonl")]
    return sorted(out)


def _flag_append(path: str, on: bool) -> bool:
    if sys.platform != "darwin":
        return False
    return _set_flags(path, "uappnd" if on else "nouappnd")


def _flag(path: str, on: bool) -> bool:
    try:
        if sys.platform == "darwin":
            subprocess.run(["chflags", "uchg" if on else "nouchg", path], check=True, capture_output=True)
        else:
            mode = os.stat(path).st_mode
            os.chmod(path, (mode & ~0o222) if on else (mode | 0o200))
        return True
    except (subprocess.CalledProcessError, OSError):
        return False


def _is_flagged(path: str) -> bool:
    try:
        st = os.stat(path)
    except OSError:
        return False
    if sys.platform == "darwin":
        return bool(getattr(st, "st_flags", 0) & stat.UF_IMMUTABLE)
    return not (st.st_mode & 0o200)


def _flags(path: str) -> int:
    try:
        return getattr(os.stat(path), "st_flags", 0)
    except OSError:
        return 0


def _set_flags(path: str, flags: str) -> bool:
    try:
        if sys.platform == "darwin":
            subprocess.run(["chflags", flags, path], check=True, capture_output=True)
            return True
    except (subprocess.CalledProcessError, OSError):
        return False
    return False


# ---------------------------------------------------------------- Linux: whose lock it is
# Where there are no flags the lock is the file's own write permission, and a person can take that away too. So the guard
# writes down each file it locks, with the bytes it had, and the engine opens only those: never a file that was read-only
# already, and never another file that a person put under the same name.
def _names(root: str, path: str) -> tuple:
    """A file's two names, from the vault: as it was asked for, and with every folder link on the way followed."""
    here, top = os.path.abspath(path), os.path.abspath(root)
    real = os.path.join(os.path.realpath(os.path.dirname(here)), os.path.basename(here))
    return os.path.relpath(here, top), os.path.relpath(real, os.path.realpath(top))


def _sha(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _list(root: str) -> str:
    """The list's path. One that is a link is not the guard's: nothing is read or written through it."""
    p = os.path.join(root, LOCKS_REL)
    if os.path.islink(p):
        raise GuardError(f"{p} is a link, and the guard's list is a file of its own. Take the link away first.")
    return p


def _line(root: str, path: str, sha: str) -> str:
    return json.dumps({"file": _names(root, path), "sha256": sha})


def _write_down(root: str, path: str) -> str:
    sha, rec = _sha(path), _list(root)
    with open(rec, "rb") as f:                            # no list: the guard came down meanwhile, and only _begin starts one
        if f.seek(0, os.SEEK_END) and (f.seek(-1, os.SEEK_END), f.read(1))[1] != b"\n":
            append(rec, "")                               # the last line was cut short: this one starts on its own
    append(rec, _line(root, path, sha))
    return sha


def _written_down(root: str) -> set:
    out = set()
    with open(_list(root), "rb") as f:
        for line in f.read().splitlines():
            try:
                e = json.loads(line)
                out |= {(name, e["sha256"]) for name in e["file"]}
            except (ValueError, KeyError, TypeError):     # a line cut short
                continue
    return out


def _is_ours(root: str, path: str) -> bool:
    known, sha = _written_down(root), _sha(path)
    return any((name, sha) in known for name in _names(root, path))


def _lock(root: str, path: str) -> bool:
    """Lock one file, and write it down first. A file that is read-only already is not the guard's, and is left as it is."""
    if sys.platform == "darwin":
        return _flag(path, True)
    if _is_flagged(path):
        return True
    try:
        sha = _write_down(root, path)
        if not _flag(path, True):
            return False
        if _sha(path) != sha:                             # another writer put new words there in between: those are locked now
            _write_down(root, path)
        return True
    except (OSError, GuardError):
        return False


def _begin(v: Vault) -> None:
    """The list, when there is none: empty, or, for a guard that went on here before 0.7.2.4 and wrote nothing down, with
    its locks: the vault's own files, and a page that still has the bytes the ledger says MAGNEMO put there. A state file
    that came with a backup or a copy is not locked, and that guard locked nothing here. Put in place whole, and never
    over one that is there."""
    path = _list(v.root)
    if os.path.isfile(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines, sp = [], _state_path(v.root)
    with contextlib.suppress(OSError, ValueError, AttributeError):
        if active(v.root) and not state(v.root).get("list") and _is_flagged(sp) and not os.path.islink(sp):
            lines = [_line(v.root, p, _sha(p)) for p in _vault_files(v) + _pages(v) if _is_flagged(p) and not os.path.islink(p)]
    tmp = os.path.join(os.path.dirname(path), PART + secrets.token_hex(8))
    put(tmp, "\n".join(lines) + "\n")
    if not place_new(tmp, path):                          # another `guard` was a moment earlier: its list is the list
        os.remove(tmp)


def _pages(v: Vault) -> list:
    from .governance import TrustLedger
    rr, last = _render_root(v), {}
    with contextlib.suppress(Exception):                  # a ledger that can't be read: no page is taken for ours
        for e in TrustLedger(v).entries():
            rel = {"memory.render": e.get("detail"), "memory.restore": e.get("subject")}.get(e.get("action_class"))
            if rr and isinstance(rel, str) and rel:
                last[os.path.normpath(os.path.join(rr, rel))] = e.get("new_sha256")
    return [p for p, sha in last.items() if os.path.isfile(p) and _sha(p) == sha]


def _going_up(v: Vault) -> None:
    """Before the first lock: the list, and that a line can be written to it. One that is there goes on (the guard is on
    already, or stopped half way)."""
    try:
        _begin(v)
        _flag(_list(v.root), False)
        append(_list(v.root), "")
        _written_down(v.root)
    except OSError as e:
        raise GuardError(f"the guard could not write its list ({os.path.join(v.root, LOCKS_REL)}: {e.strerror or e}), so nothing was locked.") from None
    if not os.path.islink(_state_path(v.root)):
        _flag(_state_path(v.root), False)                 # the guard's own file, about to be written new


def _opens(root: str, path: str):
    """The file's mode when it is read-only by the guard's hand; None when it is open, or stays shut. Whatever can't be
    read on the way there (the state, the list) leaves it shut, before anything changes."""
    if sys.platform == "darwin" or os.path.islink(path) or not os.path.isfile(path) or not _is_flagged(path):
        return None
    try:
        if not active(root):
            return None
        if not os.path.isfile(_list(root)):
            _begin(Vault(root))
        return stat.S_IMODE(os.stat(path).st_mode) if _is_ours(root, path) else None
    except Exception:  # noqa: BLE001
        return None


def _came_down(root: str) -> bool:
    try:
        return not active(root)
    except (OSError, ValueError, AttributeError):
        return False


def _shut_again(root: str, path: str, mode: int, wrote: bool) -> None:
    """The lock goes back as it was, over the words that are there now, unless the guard came down meanwhile. The list
    has them before the lock, and again after it, for another writer's words that came in between: last of all a look,
    so no file is left shut with words that nobody wrote down."""
    try:
        if not _is_ours(root, path):                      # it is there already when nothing was written (a full disk)
            if not wrote and _is_flagged(path):           # the write was refused: a person's own file, locked there meanwhile
                return
            _write_down(root, path)
        os.chmod(path, mode)
        try:
            if not _is_ours(root, path):
                _write_down(root, path)
        except (OSError, GuardError):                     # it can't be written down: it stays open till the next relock
            _flag(path, False)
        if _came_down(root):
            _flag(path, False)
    except (OSError, GuardError):
        pass


@contextlib.contextmanager
def writable(root: str, path: str):
    """The engine's own door through the wall: unlock ONE file for one write, and put
    back exactly the lock it had (immutable, append-only, read-only on Linux, or none)."""
    had = _flags(path) if os.path.exists(path) else 0
    immutable = bool(had & stat.UF_IMMUTABLE); appendonly = bool(had & getattr(stat, "UF_APPEND", 0))
    mode = _opens(root, path)
    was_open = sys.platform != "darwin" and os.path.isfile(path) and not _is_flagged(path)
    if immutable or appendonly:
        _set_flags(path, "nouchg,nouappnd")
    elif mode is not None:
        _flag(path, False)
    wrote = False
    try:
        yield
        wrote = True
    finally:
        if os.path.exists(path):
            if immutable:
                _set_flags(path, "uchg")
            elif appendonly:
                _set_flags(path, "uappnd")
            elif mode is not None:
                _shut_again(root, path, mode, wrote)
            elif was_open and wrote and _is_flagged(path):          # another writer put its lock back over the words written here
                with contextlib.suppress(OSError, ValueError, AttributeError, GuardError):
                    if active(root) and not os.path.islink(path) and not _is_ours(root, path):
                        _write_down(root, path)


def archive_prior(root: str, relpath: str, data: bytes) -> str:
    """Keep the prior bytes of a render before it is superseded. Returns the archive path."""
    sha = hashlib.sha256(data).hexdigest()
    d = os.path.join(root, ARCHIVE_REL, relpath)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"{now_iso().replace(':', '')}-{sha[:12]}")
    if not os.path.exists(p):
        put(p, data)
    return p


def versions(root: str, relpath: str) -> list:
    d = os.path.join(root, ARCHIVE_REL, relpath)
    if not os.path.isdir(d):
        return []
    out = []
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        with open(p, "rb") as fh:
            data = fh.read()
        out.append({"file": f, "path": p, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "ts": f.split("-")[0]})
    return out


def _repo_root(start: str):
    p = os.path.abspath(start)
    while True:
        if os.path.isdir(os.path.join(p, ".git")):
            return p
        q = os.path.dirname(p)
        if q == p:
            return None
        p = q


def deny_rules(repo_root: str, v: Vault) -> list:
    rules = list(DENY_SHELL)
    vault_rel = os.path.relpath(v.root, repo_root).replace(os.sep, "/")
    rules += [f"Edit({vault_rel}/**)", f"Write({vault_rel}/**)", f"Bash(rm:*{vault_rel}*)"]
    rr = _render_root(v)
    if rr:
        rel = os.path.relpath(rr, repo_root).replace(os.sep, "/")
        for sub in sorted(d for d in os.listdir(rr) if os.path.isdir(os.path.join(rr, d)) and d not in ("inbox", "work", "vault", ".git")):
            rules += [f"Edit({rel}/{sub}/**)", f"Write({rel}/{sub}/**)"]
        rules += [f"Edit({rel}/*.md)", f"Write({rel}/*.md)", f"Bash(rm:*{rel}*)"]
    return rules


def _once(pairs: list) -> dict:
    out = {}
    for k, x in pairs:
        if k in out:
            raise ValueError(f"it has the key \"{k}\" twice")
        out[k] = x
    return out


def read_json(text: str):
    """JSON of the person's that is about to be written back: a key that is there twice is an error, not one of them lost."""
    return json.loads(text, object_pairs_hook=_once)


def _settings(p: str) -> dict:
    try:
        with open(p, encoding="utf-8") as f:
            data = read_json(f.read())
        perms = data.get("permissions", {})
        if not isinstance(perms, dict) or not isinstance(perms.get("deny", []), list):
            raise ValueError("its permissions are not a list of rules")
    except (ValueError, AttributeError) as e:
        why = "" if isinstance(e, (json.JSONDecodeError, UnicodeDecodeError, AttributeError)) else f" ({e})"
        raise GuardError(f"{p} is not valid JSON{why} — fix it first; the guard wrote nothing to it.")
    return data


def _settings_read(root: str) -> None:
    """The settings file reads, or nothing starts: no file is locked or unlocked for a guard that stops half way."""
    repo = _repo_root(root)
    p = os.path.join(repo, ".claude", "settings.json") if repo else ""
    if p and os.path.isfile(p):
        _settings(p)


def _ours(data: dict):
    """The rules the guard itself added. A record from before 0.7.2.3 holds every rule it wanted, the person's own among
    them: from that one only the rules that name the vault are surely its own, and the general ones stay."""
    g = data.get("_magnemo_guard")
    if not isinstance(g, dict):
        return []
    return list(g["added"]) if isinstance(g.get("added"), list) else [r for r in g.get("rules") or [] if r not in DENY_SHELL]


def write_deny_rules(repo_root: str, v: Vault) -> tuple:
    p = os.path.join(repo_root, ".claude", "settings.json")
    data = _settings(p) if os.path.isfile(p) else {}
    deny = data.setdefault("permissions", {}).setdefault("deny", [])
    rules = deny_rules(repo_root, v)
    added = [r for r in _ours(data) if r in deny] + [r for r in rules if r not in deny]
    deny += [r for r in rules if r not in deny]
    data["_magnemo_guard"] = {"vault": os.path.relpath(v.root, repo_root), "written": now_iso(), "rules": rules, "added": added}
    os.makedirs(os.path.dirname(p), exist_ok=True)
    put(p, json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8")
    return p, rules


def remove_deny_rules(repo_root: str, v: Vault) -> int:
    p = os.path.join(repo_root, ".claude", "settings.json")
    if not os.path.isfile(p):
        return 0
    data = _settings(p)
    if "_magnemo_guard" not in data:
        return 0
    rules = set(_ours(data))
    deny = data.get("permissions", {}).get("deny", [])
    kept = [r for r in deny if r not in rules]
    removed = len(deny) - len(kept)
    if removed:
        data["permissions"]["deny"] = kept
    data.pop("_magnemo_guard", None)
    put(p, json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8")
    return removed


def deny_rules_present(v: Vault) -> tuple:
    repo = _repo_root(v.root)
    if not repo:
        return 0, None
    p = os.path.join(repo, ".claude", "settings.json")
    if not os.path.isfile(p):
        return 0, p
    try:
        with open(p, encoding="utf-8") as f:
            deny = json.load(f).get("permissions", {}).get("deny", [])
    except json.JSONDecodeError:
        return 0, p
    want = deny_rules(repo, v)
    return sum(1 for r in want if r in deny), p


def on(v: Vault, by: str) -> dict:
    from .governance import TrustLedger
    root = v.root
    _settings_read(root)
    files = guarded_files(v)
    if sys.platform != "darwin":
        _going_up(v)
    flagged = sum(1 for p in files if _lock(root, p))
    # the archive is immutable by nature; the ledgers are append-only by law
    for dp, dn, fn in os.walk(os.path.join(root, ARCHIVE_REL)):
        for f in fn:
            _flag(os.path.join(dp, f), True)
    appended = sum(1 for p in ledger_files(v) if _flag_append(p, True))
    rr = _render_root(v)
    work = os.path.join(rr or os.path.dirname(root), "work")
    os.makedirs(work, exist_ok=True)
    repo = _repo_root(root)
    settings, rules = (None, [])
    if repo:
        settings, rules = write_deny_rules(repo, v)
    st = {"active": True, "since": now_iso(), "by": by, "mode": "chflags uchg (+uappnd on ledgers)" if sys.platform == "darwin" else "chmod a-w (advisory for the owner on Linux)",
          "files": flagged, "ledgers_append_only": appended, "work_dir": work, "settings": settings, "deny_rules": len(rules)}
    if sys.platform != "darwin":
        st["list"] = True                                 # what is locked is written down: with no list, nothing is taken for ours
    os.makedirs(os.path.dirname(_state_path(root)), exist_ok=True)
    with writable(root, _state_path(root)):
        put(_state_path(root), json.dumps(st, indent=2), "utf-8")
    _flag(_state_path(root), True)   # the guard's own state is immutable too
    TrustLedger(v).record("guard.on", "armed", by, os.path.basename(root),
                          f"{flagged} files immutable ({st['mode']}) · work/ at {work} · {len(rules)} deny rules in {settings or 'no repo'}")
    return st


def off(v: Vault, by: str, reason: str = "") -> dict:
    from .governance import TrustLedger
    from .room import is_human
    if not is_human(v, by):
        raise GuardError(f"'guard --off' is a keyholder verb — '{by}' is not a keyholder (config trust.humans). "
                         "The wall comes down by a keyholder's hand only.")
    root = v.root
    _settings_read(root)
    st = state(root)
    files = guarded_files(v)
    for p in files:
        _flag(p, False)
    for dp, dn, fn in os.walk(os.path.join(root, ARCHIVE_REL)):
        for f in fn:
            _flag(os.path.join(dp, f), False)
    for p in ledger_files(v):
        _flag_append(p, False)
    repo = _repo_root(root)
    removed = remove_deny_rules(repo, v) if repo else 0
    new = {"active": False, "since": now_iso(), "by": by, "prior": st}
    _flag(_state_path(root), False)
    put(_state_path(root), json.dumps(new, indent=2), "utf-8")
    if sys.platform != "darwin":
        for p in guarded_files(v):                        # a write that was open meanwhile may have locked its file again
            if _is_flagged(p):
                _flag(p, False)
        with contextlib.suppress(OSError, GuardError):    # nothing is locked: the list goes, and the next `guard` starts one
            os.remove(_list(root))
    TrustLedger(v).record("guard.off", "lowered", by, os.path.basename(root),
                          (reason or "guard lowered") + f" · {len(files)} files writable again · {removed} deny rules removed")
    return new


def relock_new(v: Vault) -> int:
    """After engine writes created new canon/renders/archives/ledgers, flag them (when active)."""
    if not active(v.root):
        return 0
    if sys.platform != "darwin":
        _begin(v)                                         # what is locked already, before anything new is
    n = sum(1 for p in guarded_files(v) if not _is_flagged(p) and _lock(v.root, p))
    for dp, dn, fn in os.walk(os.path.join(v.root, ARCHIVE_REL)):
        for f in fn:
            p = os.path.join(dp, f)
            if not _is_flagged(p):
                n += _flag(p, True)
    for p in ledger_files(v):
        if not (_flags(p) & getattr(stat, "UF_APPEND", 0)):
            _flag_append(p, True)
    if n and sys.platform != "darwin" and _came_down(v.root):          # the guard came down meanwhile: nothing stays locked
        for p in guarded_files(v):
            _flag(p, False)
        with contextlib.suppress(OSError, GuardError):
            os.remove(_list(v.root))
    return n


def status_line(v: Vault) -> str:
    st = state(v.root)
    n_rules, settings = deny_rules_present(v)
    if not st.get("active"):
        return f"guard: OFF · deny rules present: {n_rules}" + (f" in {os.path.relpath(settings, v.root)}" if settings else "")
    files = guarded_files(v)
    flagged = sum(1 for p in files if _is_flagged(p))
    return f"guard: ON since {st.get('since')} by {st.get('by')} · {flagged}/{len(files)} files immutable ({st.get('mode')}) · work/ writable · deny rules present: {n_rules}"


def restore(v: Vault, target: str, to: str = "latest", by: str = "founder") -> dict:
    """Bring a version back in one command. `target` = a render path (relative to the
    render root) or a note id. `to` = 'latest' or a sha12/ts prefix from the archive.
    Writes the file through the guard, ledgers memory.restore, and stages the body as a
    founder note superseding the current canonical — canon stays the keyholder's."""
    from .governance import Governance, TrustLedger
    from .vault import Note
    g = Governance(v)
    rr = _render_root(v)
    note = None
    try:
        note = v.read(target)
    except FileNotFoundError:
        pass
    if note is not None:
        relpath = (note.extra or {}).get("render", "")
        if not relpath:
            raise GuardError(f"note {target} has no render path; nothing on disk to restore.")
        body = note.body.rstrip("\n") + "\n"
        raw = body.encode("utf-8")
        version = f"note:{note.id}"
    else:
        relpath = target.replace(os.sep, "/")
        vers = versions(v.root, relpath)
        if not vers:
            raise GuardError(f"No archived versions for '{relpath}'. Versions appear once a render has been superseded at least once; "
                             "if the disk is gone, use `magnemo mount --from <chest>` instead.")
        pick = vers[-1] if to == "latest" else next((x for x in vers if x["file"].startswith(to) or x["sha256"].startswith(to)), None)
        if pick is None:
            raise GuardError(f"No version '{to}' for {relpath}. Available: " + ", ".join(f"{x['file']} ({x['sha256'][:12]})" for x in vers))
        with open(pick["path"], "rb") as f:
            raw = f.read()
        body = raw.decode("utf-8", "replace")             # what a note can say of it; the file gets the bytes
        version = pick["file"]
    if not rr:
        raise GuardError("This vault has no render root (config render.root); there is no file on disk to restore.")
    path = os.path.normpath(os.path.join(rr, relpath))
    prior = None
    if os.path.exists(path):
        with open(path, "rb") as f:
            prior_bytes = f.read()
        prior = hashlib.sha256(prior_bytes).hexdigest()
        archive_prior(v.root, relpath, prior_bytes)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with writable(v.root, path):
        put(path, raw)
    relock_new(v)
    current = [n for n in v.canonical() if (n.extra or {}).get("render") == relpath]
    staged_id = None
    if current and current[-1].body.rstrip("\n") != body.rstrip("\n"):
        nid = v.new_id(f"restore {relpath}")
        v.stage(Note(id=nid, title=current[-1].title, author=by, written=now_iso(),
                     source=f"restore:{relpath} version:{version} by:{by}", status="staged",
                     partition=current[-1].partition, store=current[-1].store, body=body.rstrip("\n"),
                     supersedes=current[-1].id, tags="restore", extra={"render": relpath}))
        staged_id = nid
    TrustLedger(v).record("memory.restore", "restored", by, relpath, f"version {version}",
                          prior_sha256=prior, new_sha256=hashlib.sha256(raw).hexdigest(), staged=staged_id)
    return {"path": path, "version": version, "prior_sha256": prior, "staged": staged_id}
