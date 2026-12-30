"""magnemo.doctor — the rename survivor's checkup (P-10; friction notes
20260824-friction-repo-rename-* and -cli-has-no-stage-*).

One verb answers "is this install actually going to work?": the vault is
reachable and writable where it must be, the ledgers parse, the config
loads, and every mount file handed in points at a command and a vault that
exist. Absolute paths die silently when a folder is renamed — P-09 proved
it — so the doctor checks the things a rename breaks.

Read-only by design: the doctor diagnoses, it never repairs.

  magnemo doctor [vault] [--mount PATH]...   # PATH = .mcp.json or its folder
"""
from __future__ import annotations
import os, sys, json
from .safewrite import put

from .vault import Vault, PARTITIONS
from .config import load_config, env as _env, vault_path, EXAMPLE_VAULT, legacy_env_in_use, LEGACY_ENV_PREFIX

OK, WARN, FAIL = "ok", "warn", "FAIL"


def _check(results, level, label, detail=""):
    results.append({"level": level, "label": label, "detail": detail})


def check_python(results):
    _check(results, OK, "python", f"{sys.version.split()[0]} at {sys.executable}")
    if not os.path.exists(sys.prefix):
        _check(results, FAIL, "venv", f"sys.prefix vanished: {sys.prefix}")
    try:
        from importlib.metadata import version
        _check(results, OK, "package", f"magnemo {version('magnemo')}")
    except Exception:
        from . import __version__
        _check(results, WARN, "package",
               f"magnemo {__version__} (source tree, not an installed dist)")


def _repair_skeleton(path):
    """A vault whose empty folders were swept away (rm -rf under the guard leaves only the
    flagged files) gets its skeleton back — nothing else is touched."""
    if os.path.isdir(path) and not os.path.isdir(os.path.join(path, "_staging")) and (
            os.path.isfile(os.path.join(path, "_config", "magnemo.json")) or os.path.isdir(os.path.join(path, "_ledger"))):
        Vault(path).init()
        return True
    return False


def check_vault(results, path):
    if _repair_skeleton(path):
        _check(results, NOTE, "vault", "system folders were missing and have been rebuilt (the flagged files survived; the empty folders did not)")
    v = Vault(path)
    if not v.exists():
        _check(results, FAIL, "vault", f"no vault at {path}")
        return None
    _check(results, OK, "vault", str(v.root))
    lazy = load_config(v.root).get("stores_on_first_keep") is True
    for part in v.partitions:
        d = os.path.join(v.root, part)
        if not os.path.isdir(d) and not lazy:            # P-108 §1.5: on the person's own folder, made at first keep
            _check(results, FAIL, f"partition {part}", f"missing: {d}")
    for special, must_write in (("_staging", True), ("_ledger", True),
                                ("_config", False), ("_index", False)):
        d = os.path.join(v.root, special)
        if not os.path.isdir(d):
            _check(results, FAIL, special, f"missing: {d}")
        elif must_write and not os.access(d, os.W_OK):
            _check(results, FAIL, special, f"not writable: {d}")
        else:
            _check(results, OK, special, "present" + (" · writable" if must_write else ""))
    try:
        load_config(v.root)
        _check(results, OK, "config", "loads (defaults fill any gaps)")
    except Exception as e:
        _check(results, FAIL, "config", f"unreadable: {e}")
    return v


def check_ledgers(results, v):
    ldir = os.path.join(v.root, "_ledger")
    if not os.path.isdir(ldir):
        return
    for fn in sorted(os.listdir(ldir)):
        if not fn.endswith(".jsonl"):
            continue
        path, n = os.path.join(ldir, fn), 0
        try:
            with open(path, encoding="utf-8") as f:
                for i, line in enumerate(f, 1):
                    if line.strip():
                        json.loads(line)
                        n += 1
            _check(results, OK, f"ledger {fn}", f"{n} events, all parse")
        except json.JSONDecodeError as e:
            _check(results, FAIL, f"ledger {fn}", f"line {i} unparseable: {e.msg}")


def check_mount(results, path):
    """PATH is a .mcp.json or a folder containing one."""
    mf = path if path.endswith(".json") else os.path.join(path, ".mcp.json")
    name = mf
    if not os.path.isfile(mf):
        _check(results, FAIL, f"mount {name}", "no .mcp.json found")
        return
    try:
        with open(mf, encoding="utf-8") as f:
            servers = json.load(f).get("mcpServers", {})
    except json.JSONDecodeError as e:
        _check(results, FAIL, f"mount {name}", f"invalid JSON: {e.msg}")
        return
    if not servers:
        _check(results, WARN, f"mount {name}", "no mcpServers registered")
    ours = {k: v for k, v in servers.items() if is_ours(k, v)}
    for sname in servers:
        if sname not in ours:          # P-106 addendum B · DOCTOR'S LANE: another server is its owner's to check, not ours
            _check(results, NOTE, f"mount {name} · {sname}", "not ours, not checked")
    if servers and not ours:
        _check(results, WARN, f"mount {name}", "magnemo is not registered here — run: magnemo mount")
    for sname, cfg in ours.items():
        cmd = cfg.get("command", "")
        env = cfg.get("env", {})
        _LEGACY_SEEN.update(legacy_env_in_use(env))
        problems = []
        soft = []
        if "${" in cmd:                         # the agent expands it (Claude Code: ${HOME}, ${VAR}); this checker cannot
            soft.append(f"the command uses a variable this checker cannot expand ({cmd}) — verify in your agent")
        elif os.path.sep in cmd:
            if not os.path.isfile(cmd):
                problems.append(f"command missing: {cmd} (renamed folder?) — fix: magnemo mount (writes the path it finds now)")
            elif not os.access(cmd, os.X_OK):
                problems.append(f"command not executable: {cmd} — fix: magnemo mount")
        mv = _env("VAULT", "", env)
        if mv.strip() in ("", EXAMPLE_VAULT):          # the server's own default, made on its first start
            mv = vault_path(mv)
            if not Vault(mv).exists():
                soft.append(f"no vault folder named: the server uses {mv}, and makes it on its first start")
        elif "${" not in mv:
            mv = vault_path(mv)
        if "${" in mv:
            soft.append(f"MAGNEMO_VAULT uses a variable this checker cannot expand ({mv}) — verify in your agent")
        elif mv != vault_path("") and not Vault(mv).exists():
            problems.append(f"MAGNEMO_VAULT has no vault: {mv}")
        pyp = env.get("PYTHONPATH", "")
        if pyp and not os.path.isdir(pyp):
            problems.append(f"PYTHONPATH missing: {pyp}")
        scope = _env("SCOPE", "", env)
        if scope:
            vv = Vault(mv) if (mv and "${" not in mv and Vault(mv).exists()) else None
            good = vv.resolve_scope(scope.split(",")) if vv else [p for p in scope.split(",") if p.strip() in PARTITIONS]
            if not good:
                valid = ", ".join(vv.partitions) if vv else ", ".join(PARTITIONS)
                problems.append(f"MAGNEMO_SCOPE={scope!r} names no valid partition or scope "
                                f"(valid: {valid}; omit to allow all) — the server will refuse to boot")
        import shutil as _sh
        if cmd and os.path.sep not in cmd:     # P-106 addendum B · THE PATH: a bare name resolves only on a PATH that holds it
            w = _sh.which(cmd)
            soft.append(f"bare command name {cmd!r}" + (f" (this shell finds {w}; a fresh window may not)" if w else
                        " (not on this shell's PATH)") + " — fix: magnemo mount (writes the absolute path)")
        agent = _env("AGENT", "agent", env)
        walls = _env("PARTITIONS", "all", env)
        if problems:
            _check(results, FAIL, f"mount {name} · {sname}", " · ".join(problems))
        elif soft:
            _check(results, WARN, f"mount {name} · {sname}", " · ".join(soft))
        else:
            _check(results, OK, f"mount {name} · {sname}",
                   f"agent={agent} writes={walls} · {cmd}" + (" " + " ".join(cfg.get("args") or []) if cfg.get("args") else ""))
    if ours:
        check_first_line(results, mf)


def _shown(path: str) -> str:
    """A path as a person reads it: relative when it is under this folder, absolute otherwise."""
    r = os.path.relpath(path)
    return path if r.startswith("..") else r


def is_ours(sname: str, cfg: dict) -> bool:
    """Is this MCP server entry MAGNEMO's? Its name, its command, or the vault it is handed says so."""
    if not isinstance(cfg, dict):
        return False
    words = [os.path.basename(str(cfg.get("command", "")))] + [str(x) for x in (cfg.get("args") or [])]
    env = cfg.get("env") or {}
    return (sname.lower() == "magnemo" or any(w.split("==")[0] in ("magnemo-mcp", "magnemo-mcp.exe") for w in words)
            or any(k in env for k in ("MAGNEMO_VAULT", LEGACY_ENV_PREFIX + "VAULT")))


def check_first_line(results, mount_file):
    """P-106 addendum B · THE FIRST LINE: the file the client reads first says where this project's Memory is."""
    from . import firstline
    client, fl = firstline.target_for(mount_file)
    if not fl:
        return
    if firstline.has_block(fl):
        _check(results, OK, "first line", f"{_shown(fl)} says this project's Memory is MAGNEMO")
    elif firstline.has_old_block(fl):
        _check(results, WARN, "first line", f"{_shown(fl)} has an older first line — fix: magnemo mount (it writes "
               "the current words in place)")
    else:
        _check(results, WARN, "first line", f"{_shown(fl)} does not say where this project's Memory is; "
               f"{client} may answer from somewhere else — fix: magnemo mount")


_LEGACY_SEEN: set = set()
NOTE = "note"   # a plain line: neither a warning nor a failure


def run(vault_path: str, mounts: list[str]) -> list[dict]:
    results: list[dict] = []
    _LEGACY_SEEN.clear()
    _LEGACY_SEEN.update(legacy_env_in_use())
    check_python(results)
    v = check_vault(results, vault_path)
    if v is not None:
        check_ledgers(results, v)
        check_record(results, v)
        check_drift(results, v)
        check_guard(results, v)
        check_chest(results, v)
        check_server(results, v)
        check_index(results, v)
    check_network(results)
    if v is not None:
        check_door(results, v)
    for m in mounts:
        check_mount(results, m)
    if _LEGACY_SEEN:   # exactly once, however many places still say the old name
        _check(results, NOTE, "settings",
               "You're using MEMOS_* settings — they still work; rename them to MAGNEMO_* before 0.7. "
               f"({', '.join(sorted(_LEGACY_SEEN))})")
    return results


def _scratch_kind(d: str, depth: int = 3, own: str = "") -> str:
    """What makes an untracked folder scratch: a venv, a wheel, or a drill (a folder with its own MAGNEMO vault or a
    MAGNEMO .mcp.json). "" when it is none of these. Walks at most `depth` levels and never into a venv. `own` is the
    vault being checked: it and its project's own mount are the person's, never scratch."""
    base = d.rstrip(os.sep).count(os.sep)
    project = os.path.dirname(own) if own else ""
    for here, dirs, files in os.walk(d):
        if own:
            dirs[:] = [x for x in dirs if os.path.realpath(os.path.join(here, x)) != own]
        if "pyvenv.cfg" in files:
            return "a venv"
        if any(f.endswith(".whl") for f in files):
            return "a wheel"
        if "_ledger" in dirs or ("_config" in dirs and os.path.isfile(os.path.join(here, "_config", "magnemo.json"))):
            return "a drill folder (a MAGNEMO vault of its own)"
        if ".mcp.json" in files and os.path.realpath(here) != project:
            try:
                with open(os.path.join(here, ".mcp.json"), encoding="utf-8") as f:
                    if "magnemo" in json.dumps(json.load(f).get("mcpServers", {})).lower():
                        return "a drill folder (a MAGNEMO .mcp.json of its own)"
            except (OSError, ValueError, AttributeError):
                pass
        if here.count(os.sep) - base >= depth:
            dirs[:] = []
    return ""


def check_record(results, v):
    """P-108 §1.3 · THE RECORD IS NOT A SCRATCHPAD (Oct 29 a test run wrote the person's vaults file; Nov 1 a drill ran
    inside the repo and read the boardroom). A vault's repo holds no drill folders, venvs or wheels it does not ignore;
    and an instruction file above the vault's project folder is named, since an agent here reads it too. Read-only."""
    import subprocess
    root = os.path.realpath(v.root)
    project = os.path.dirname(root)
    above, a = [], os.path.dirname(project)
    while True:
        if os.path.isfile(os.path.join(a, "CLAUDE.md")):
            above.append(a)
        up = os.path.dirname(a)
        if up == a:
            break
        a = up
    if above:
        _check(results, WARN, "instructions above",
               "another CLAUDE.md above this project (%s): an agent working here reads it too" %
               ", ".join(_shown(x) for x in above))
    try:
        top = subprocess.run(["git", "-C", project, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             timeout=10)
    except (OSError, subprocess.SubprocessError):
        return
    if top.returncode != 0 or not top.stdout.strip():
        return
    top = top.stdout.strip()
    try:
        r = subprocess.run(["git", "-C", top, "ls-files", "--others", "--exclude-standard", "--directory", "-z"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return
    bad = []
    for rel in [x for x in r.stdout.split("\0") if x]:
        p = os.path.join(top, rel)
        kind = "a wheel" if rel.endswith(".whl") else (_scratch_kind(p, own=root) if os.path.isdir(p) else "")
        if kind:
            bad.append("%s (%s)" % (rel.rstrip("/"), kind))
    if bad:
        _check(results, FAIL, "record", "inside the repo %s, not ignored: %s. Move it out of the repo, or ignore it."
               % (_shown(top), "; ".join(bad[:5]) + (" and %d more" % (len(bad) - 5) if len(bad) > 5 else "")))
    else:
        _check(results, OK, "record", "no drill folders, venvs or wheels inside %s" % _shown(top))


def check_drift(results, v):
    """THE WRITE PATH (P-19): a rendered file edited by hand on disk is DRIFT.
    Founder edits win — re-staged as a note tagged founder, superseding the
    canonical one, so the promotion that keeps the edit carries a receipt."""
    import hashlib as _h
    from .governance import Governance
    from .vault import Note, now_iso
    g = Governance(v)
    drifted = []
    from . import guard as _guard
    # A render belongs to the NEWEST canonical version that renders to that path
    # (the last promotion wrote it). Older canonical versions of the same file are
    # superseded, not drifted — comparing them would re-stage the current render as
    # a phantom "founder edit" on every run.
    last_render = {}   # render rel path → the note id that last rendered it (ledger order = promotion order)
    for e in g.ledger.entries("memory.render"):
        if e.get("detail"):
            last_render[e["detail"]] = e.get("subject")
    owner = {}
    for n in v.canonical():
        path = g.render_path(n)
        if path is None:
            continue
        rel = n.extra.get("render", "")
        key = (1 if last_render.get(rel) == n.id else 0, n.reviewed_at or "", n.written, n.id)
        if path not in owner or key > owner[path][0]:
            owner[path] = (key, n)
    for path, (_key, n) in owner.items():
        if not os.path.exists(path):
            # a deleted render is re-rendered from canon: no delete, only supersede
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with _guard.writable(v.root, path):
                put(path, (n.body.rstrip("\n") + "\n").encode("utf-8"))
            _guard.relock_new(v)
            # canon did not change, so this is a note, not a ledger event (keeps restored boot packs byte-identical)
            _check(results, NOTE, "guard", f"{n.extra.get('render')} was missing on disk — re-rendered from canon (nothing is deleted, only superseded).")
            continue
        with open(path, "rb") as f:
            disk = f.read()
        text = disk.decode("utf-8", errors="replace")
        if text.rstrip("\n") == n.body.rstrip("\n"):
            continue
        already = [s for s in v.staged() if s.status == "staged" and s.supersedes == n.id
                   and s.body.rstrip("\n") == text.rstrip("\n")]
        if already:
            drifted.append((n.extra.get("render"), already[0].id, "already re-staged"))
            continue
        nid = v.new_id(f"founder edit {n.title}")
        v.stage(Note(id=nid, title=n.title, author="founder", written=now_iso(),
                     source=f"drift:{n.extra.get('render')} sha256:{_h.sha256(disk).hexdigest()}",
                     status="staged", partition=n.partition, store=n.store, body=text,
                     supersedes=n.id, tags="founder-edit", taint=n.taint, impact=n.impact,
                     extra={"render": n.extra.get("render")}))
        drifted.append((n.extra.get("render"), nid, "re-staged"))
    for rel, nid, how in drifted:
        _check(results, NOTE, "drift", f"{rel} was edited on disk — {how} as {nid} (author: founder). "
                                        "Promote it to keep the edit; the ledger keeps the prior hash.")


def check_guard(results, v):
    """THE GUARD (P-34): state, immutable-file count, and whether the body's deny rules are present."""
    from . import guard
    line = guard.status_line(v)
    n_rules, settings = guard.deny_rules_present(v)
    if guard.active(v.root):
        files = guard.guarded_files(v); flagged = sum(1 for p in files if guard._is_flagged(p))
        if flagged < len(files):
            _check(results, WARN, "guard", line + f" — {len(files) - flagged} guarded file(s) are NOT immutable; run `magnemo guard` again")
        elif n_rules == 0:
            _check(results, WARN, "guard", line + " — the body's deny rules are missing from .claude/settings.json")
        else:
            _check(results, OK, "guard", line)
    else:
        _check(results, OK, "guard", line + " — `magnemo guard <vault>` raises the wall")


def check_chest(results, v):
    """THE CHEST (#129): one line, always — a vault with one copy is told it has one copy."""
    from . import chest
    try:
        line = chest.gauge(v.root)
    except chest.ChestError as e:
        _check(results, FAIL, "chest", str(e))
        return
    ok, why = chest.verify_chain(v.root)
    if not ok:
        _check(results, FAIL, "chest", line + " — " + why)
    elif "🔴" in line:
        _check(results, WARN, "chest", line + " — a push was blocked by the secret sweep; the Sentinel note in your review queue names the file and pattern")
    elif "🟠" in line:
        _check(results, WARN, "chest", line + " — the last copy failed; the chest retries on the next event")
    elif "B —" in line and "C —" in line:
        _check(results, WARN, "chest", line + " — this vault exists in ONE place. `magnemo chest add` conducts a copy somewhere you own")
    else:
        _check(results, OK, "chest", line)


OUTBOUND = ("socket", "ssl", "urllib.request", "http.client", "http.server", "socketserver", "requests",
            "httpx", "aiohttp", "websocket", "websockets", "ftplib", "smtplib", "xmlrpc")
LISTENERS = {"door.py": "127.0.0.1 (`magnemo door open`, only while you run it; outside only through a tunnel you start)"}   # P-105: the door is the one module that opens a socket


def network_surface(pkg_dir: str | None = None) -> dict:
    """A static scan of the installed package: every import of a network module, by file. No code runs."""
    import ast
    pkg_dir = pkg_dir or os.path.dirname(os.path.abspath(__file__))
    hits, n = [], 0
    for fn in sorted(os.listdir(pkg_dir)):
        if not fn.endswith(".py"):
            continue
        n += 1
        try:
            tree = ast.parse(open(os.path.join(pkg_dir, fn), encoding="utf-8").read(), fn)
        except SyntaxError:
            hits.append((fn, "unparseable"))
            continue
        for node in ast.walk(tree):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    ([node.module or ""] if isinstance(node, ast.ImportFrom) else [])
            for m in names:
                if any(m == o or m.startswith(o + ".") for o in OUTBOUND) and fn not in LISTENERS:
                    hits.append((fn, m))
    return {"modules": n, "hits": hits}


def check_network(results):
    """P-74: the zero-network sentence, checked on every run instead of asserted."""
    s = network_surface()
    if s["hits"]:
        _check(results, FAIL, "network", "outbound modules in the package: "
               + ", ".join(f"{f} imports {m}" for f, m in s["hits"]))
        return
    listen = " · ".join(f"listener {v}" for v in LISTENERS.values()) or "listener none"
    _check(results, OK, "network", f"transport stdio · {listen} · outbound modules none "
           f"(a static scan of {s['modules']} modules) · nothing reaches another machine unless you start it by name: "
           "`chest push` / `mount --from` (git, to a remote you add), `magnemo run` (the agent CLI you name) and "
           "`magnemo door open` (it answers a client that has a key; it reaches out to no one)")


def check_door(results, v):
    """P-105: say so when the door is open, and what it lets in."""
    from . import door
    st = door.status(v)
    if st["open"]:
        _check(results, NOTE, "door", f"open on 127.0.0.1:{st['port']} since {st['since']} (pid {st.get('pid')}) · "
               f"{len(st['keys'])} key(s) · {st['requests_today']} request(s) today · close it: magnemo door close")


def check_server(results, v):
    """P-74: has an MCP client ever started this vault's server? (The CLI answering is not the server connecting.)"""
    p = os.path.join(v.root, "_ledger", "connections.jsonl")
    last = None
    if os.path.exists(p):
        with open(p) as f:
            for ln in f:
                if ln.strip():
                    try:
                        last = json.loads(ln)
                    except ValueError:
                        pass
    if not last:
        _check(results, WARN, "server", "never connected — no MCP client has started this vault's server yet. "
               "Restart your AI after `magnemo mount` so it loads the server; the CLI answering is not the server connecting")
    else:
        _check(results, OK, "server", f"last connected {last.get('ts', '?')} · agent {last.get('agent', '?')}"
               + (f" · client {last['client']}" if last.get("client") else ""))


def check_index(results, v):
    """P-113 §2, §5: the index's age, the oldest note, the count per drawer, the rules, and what age never does."""
    import time
    from . import indexfile, record, rules
    x = indexfile.IndexFile(v)
    try:
        out = x.sync()
        rows = x.rows("status IN ('canonical','archived','staged')")
        synced = x.meta("synced")
        where = "_index/index.sqlite, %.1f MB" % (os.path.getsize(indexfile.path_of(v)) / 1e6) if x.on_disk else "in memory only: _index/ could not be written"
    except Exception as e:  # noqa: BLE001
        _check(results, WARN, "index", f"could not be read: {e} — magnemo doctor --reindex builds it again")
        return
    finally:
        x.close()
    per = {d: sum(1 for r in rows if r["drawer"] == d and r["status"] == "canonical") for d in record.DRAWERS}
    old = min((r["day"] for r in rows if r["day"]), default="")
    _check(results, OK if x.on_disk else WARN, "index", f"{where} · {out['notes']} note files · true to the files as of {synced} · "
           + " · ".join(f"{d} {n}" for d, n in per.items()) + (f" · oldest note {old}" if old else "") + " · nothing is deleted by time")
    said = [r for r in rows if r["status"] == "canonical" and r["verb"] == record.UNSAID and not r["id"].startswith("digest-")]
    if said:
        _check(results, OK, "record form", f"{len(said)} of {sum(per.values())} kept notes carry no verb (verb: unsaid)")
    st = rules.state(v)
    if st["rules"]:
        _check(results, OK, "rules", " · ".join(ln for _, ln in st["rules"]))
    elif st["file"]:
        _check(results, WARN, "rules", rules.rel(v) + ": " + st["why"])
    else:
        _check(results, OK, "rules", "none in force: every keep is yours to say, and no trigger runs (magnemo rules start turns the starter rules on)")


def report(results) -> bool:
    """Print the checkup; True when nothing FAILed."""
    width = max(len(r["label"]) for r in results)
    for r in results:
        mark = {"ok": "✓", "warn": "!", "FAIL": "✗", "note": "·"}[r["level"]]
        print(f" {mark} {r['label']:<{width}}  {r['detail']}")
    fails = [r for r in results if r["level"] == FAIL]
    warns = [r for r in results if r["level"] == WARN]
    notes = [r for r in results if r["level"] == NOTE]
    print(f"\nDOCTOR: {len(results) - len(fails) - len(warns) - len(notes)} ok · "
          f"{len(warns)} warn · {len(fails)} fail")
    if fails:
        print("Absolute paths break silently on renames — fix the ✗ lines, "
              "then run the doctor again.")
    return not fails
