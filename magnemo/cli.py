"""magnemo.cli — your door into Magnemo.

Agents get MCP tools; the founder gets this. Promotion lives HERE and only
here — the asymmetry is the protocol.

  python -m magnemo.cli init   <vault-path>
  python -m magnemo.cli review [--batch N] [<vault-path>]   # queue, salience-sorted
  python -m magnemo.cli flag    <note-id> --by NAME     # operator signal (KAIROS)
  python -m magnemo.cli rescore [<vault-path>]          # recompute staged salience
  python -m magnemo.cli bootpack [--scope P] [--class worker|partner] [--actor A]  # BOOT_PACK.md
  python -m magnemo.cli handoff --usage PCT --trigger T [--cut "..."]  # boundary telemetry
  python -m magnemo.cli handoff --report                # every boundary, as a table
  python -m magnemo.cli costs   [<vault-path>]          # foresight counters + baseline
  python -m magnemo.cli stage   TITLE --partition P --store S --source SRC [--body|--file|stdin]  # founder's write path → _staging/
  python -m magnemo.cli unmount [--file .mcp.json]       # take magnemo and its first line out of a project
  python -m magnemo.cli doctor  [--mount PATH]* [<vault-path>]  # install/mount/vault checkup (P-10)
  python -m magnemo.cli show    <note-id>  [vault]
  python -m magnemo.cli yes [id-fragment | --all] [--by NAME] [--reason TXT] [vault]   # the gate lift is a word (P-54)
  python -m magnemo.cli no  <id-fragment> --reason TXT [--by NAME] [vault]
  python -m magnemo.cli promote <note-id> --by NAME [--reason TXT] [vault]
  python -m magnemo.cli reject  <note-id> --by NAME --reason TXT   [vault]
  python -m magnemo.cli ledger  [vault]
  python -m magnemo.cli autonomy <actor> [--as-of ISO] [--json] [vault]   # trust scorecard (P-02)
  python -m magnemo.cli trust record <actor> <class> <kind> --by NAME [--reason TXT] [--ref X] [--when ISO]
  python -m magnemo.cli grant <grantee> --classes C[,C] --level N --by KEYHOLDER [--scope] [--condition]* [--kind] [--ref] [--expires]
  python -m magnemo.cli revoke <grant-id> --by KEYHOLDER --reason TXT
  python -m magnemo.cli grants [--actor A] [--as-of ISO]          # every grant and its state
  python -m magnemo.cli gates  [--as-of ISO] [--json]             # the Gate Map (#103)
"""
from __future__ import annotations
import os, sys, argparse, hashlib, json, time
from .vault import Vault
from .governance import Governance
from .config import load_config, env
from . import kairos, record

DEF = env("VAULT", "./vault")


def _gov(path):
    v = Vault(path)
    if not v.exists():
        print(f"No vault at {path}. Run: python -m magnemo.cli init {path}")
        sys.exit(1)
    return Governance(v)


def cmd_init(a):
    v = Vault(a.vault)
    new = not v.exists()
    v.init()
    from . import cabinet, indexfile, rules
    if getattr(a, "strict", False):                      # P-108 §1.2 · THE VAULT'S OWN FENCE
        from .config import set_strict
        set_strict(v.root)
    said = rules.begin(v, new)                           # P-113 §3 · the starter rules: the install is the yes, and init prints them
    if cabinet.stage_starter_charter(v) is not None:     # P-107 · THE STARTER CHARTER: staged, never canon
        print(cabinet.INIT_LINE)
        print(f"It is at {v.root}.")
    else:
        print(f"Vault initialized at {v.root}")
    _name_vault(v.root, getattr(a, "name", ""))          # P-107 · NAMED VAULTS
    if getattr(a, "strict", False):
        print("Strict: a keep takes a verified yes at your terminal (magnemo yes <id>); an agent sees only what its "
              "MAGNEMO_SCOPE names.")
    if said:
        print(said)
    indexfile.refresh(v)                                 # P-113 §2 · THE INDEX
    print("Plain markdown — view it in any editor. Agents connect via the Magnemo MCP server.")
    print()
    print("Next:  magnemo mount    # register the MCP server in this project's .mcp.json")
    print("       magnemo doctor   # verify everything, mount included")


def _name_vault(root, name=""):
    """P-107 · NAMED VAULTS: init and mount record the vault under a name (never an agent's tool). A registry that
    cannot be written costs nothing but the name."""
    from . import cabinet
    try:
        n = cabinet.register(root, name or "")
    except ValueError as e:
        print(f"Not named: {e}")
        return None
    except OSError as e:
        print(f"Not named: {cabinet.registry_path()} could not be written ({e.strerror or e})")
        return None
    if n:
        print(f"Named {n!r}: magnemo vaults lists every vault this computer knows; --vault {n} works on any verb.")
    return n


def cmd_mark(a):
    """P-107 · THE MARK: `magnemo mark "<name>"` — a milestone line in the ledger. A person's act (the yes check)."""
    from . import cabinet
    g = _gov(a.vault)
    by, ran_by = _yes_check(g, getattr(a, "by", ""), "mark", a.name)[:2]
    try:
        m = cabinet.mark(g.vault, a.name, by, ran_by=ran_by)
    except ValueError as e:
        print(str(e))
        sys.exit(2)
    print(f"Marked \u201c{m['subject']}\u201d · {_local(m['ts'])} · by {by}")
    print("The boot pack and pending now count from here: " + cabinet.since_line(g.vault))


def cmd_rewind(a):
    """P-109 · THE SAVE POINT: `magnemo rewind "<save>"` — every note kept after the save moves to the archive, nothing
    deleted; `magnemo rewind --undo` reverses the last rewind exactly. A person's act: the yes check, then one question."""
    from . import cabinet
    g = _gov(a.vault)
    if a.undo:
        r = cabinet.last_rewind(g.vault)
        if r is None:
            print("No rewind to undo.")
            sys.exit(2)
        by, ran_by = _yes_check(g, getattr(a, "by", ""), "rewind", "--undo")[:2]
        q = (f"Undo the rewind to \u201c{r.get('subject')}\u201d? Everything it moved to the archive comes back, and what "
             "it brought back goes to the archive again; nothing is deleted. [y/N] ")
    else:
        save = cabinet.find_save(g.vault, a.save or "")
        if save is None:
            known = [m.get("subject") for m in cabinet.saves(g.vault)]
            print(f"No save named \u201c{a.save}\u201d." + (" Saves: " + ", ".join(f"\u201c{k}\u201d" for k in known) if known else ""))
            sys.exit(2)
        by, ran_by = _yes_check(g, getattr(a, "by", ""), "rewind", save.get("subject"))[:2]
        q = (f"Rewind to \u2018{save.get('subject')}\u2019? Everything kept after it moves to the archive, nothing is "
             "deleted, and `magnemo rewind --undo` brings it back. [y/N] ")
    try:
        ans = input(q).strip().lower()
    except EOFError:
        ans = ""
    if ans not in ("y", "yes"):
        print("Not rewound. Nothing changed.")
        return
    if a.undo:
        out = cabinet.undo_rewind(g.vault, by, ran_by=ran_by)
        print(f"Undone: the rewind to \u201c{out['save']}\u201d. {len(out['back'])} back in Memory, "
              f"{len(out['archived'])} in the archive again.")
    else:
        out = cabinet.rewind(g.vault, save.get("subject"), by, ran_by=ran_by)
        print(f"Rewound to \u201c{out['save']}\u201d: {len(out['rewound'])} kept after it moved to the archive "
              f"({cabinet.REWIND_ARCHIVE}/{out['rid']}/), {len(out['restored'])} back in Memory. Notes staged since stay staged. "
              "magnemo rewind --undo brings it back.")


def _local(ts):
    from . import desk
    return desk.local(ts)


def cmd_index(a):
    """P-107 · THE INDEX (#185): `magnemo index [--scope P]` renders _index/INDEX.md, the map of the record by time."""
    from . import cabinet
    g = _gov(a.vault)
    try:
        path = cabinet.write_index(g.vault, a.scope or None)
    except ValueError as e:
        print(str(e))
        sys.exit(2)
    print(f"The map: {os.path.relpath(path, os.getcwd())}")


def cmd_vaults(a):
    """P-107 · NAMED VAULTS: every vault this computer knows, with its last fold and last mark."""
    from . import cabinet
    rows = cabinet.listing()
    if not rows:
        print(f"No named vault yet ({cabinet.registry_path()}). magnemo init and magnemo mount name the vault they make.")
        return
    w = max(len(r["name"]) for r in rows)
    for r in rows:
        f, m = r["last_fold"], r["last_mark"]
        print(f"{r['name']:<{w}}  {r['path']}" + ("" if r["here"] else "  (not there now)"))
        print(f"{'':<{w}}  last fold: " + (f"{f['subject']} ({_local(f['ts'])})" if f else "none")
              + " · last mark: " + (f"\u201c{m['subject']}\u201d ({_local(m['ts'])})" if m else "none"))


def cmd_asof(a):
    """P-107 · AS-OF: `magnemo asof <date> [query] [--full]` — what was canon at the end of that local day. Read-only."""
    from . import cabinet
    g = _gov(a.vault)
    try:
        out = cabinet.asof(g.vault, a.when, " ".join(a.query))
    except ValueError as e:
        print(str(e))
        sys.exit(2)
    rows = out["rows"]
    at = cabinet._stamp(out["at"])
    print(f"Canon as of {at}: {len(rows)} note{'s' if len(rows) != 1 else ''}" + (f" matching {' '.join(a.query)!r}" if a.query else "")
          + ". Read from the ledger; nothing was changed.")
    for n, ts, by in rows:
        print(f"- {n.title}  ({n.partition}/{n.store} · `{n.id}` · kept {_local(ts)} by {by})")
        if a.full:
            print("  " + cabinet.body_as_of(n.body, out["at"]).replace("\n", "\n  "))
            print()


def cmd_day(a):
    """P-113 · THE DATE LINE: `magnemo day <date> [--to <date>]` — every note of those days, in order, with its receipt."""
    from . import dateline
    g = _gov(a.vault)
    day = time.strftime("%Y-%m-%d") if a.day in ("", "today") else a.day
    try:
        d = dateline.read(g.vault, day, a.to or day, partitions=(a.scope,) if a.scope else None, drawer=a.drawer or None, everything=True)
    except ValueError as e:
        print(str(e))
        sys.exit(2)
    print(dateline.count_words(d))
    for r in d["rows"]:
        rc = dateline.receipt_words(r)
        print(f"- {dateline.clock(r)} · {r['verb']} · {r['title']}  ({r['partition']}/{r['store']} · {dateline.status_words(r)}"
              + (f" · {rc}" if rc else "") + f" · `{r['id']}`)" + ("" if r["inside"] else "  [kept then, written earlier]"))
        for q in dateline.quote_words(r):
            print(f"    “{q}”" if " — " not in q else f"    {q}")
        if a.full:
            print("    " + r["body"].replace("\n", "\n    ") + "\n")


def cmd_rules(a):
    """P-113 §3 · THE RULES: `magnemo rules` shows them; `rules keep` puts the file you edited in force, `rules start` writes
    the starter rules in an older vault, `rules off` takes every rule out of force. The three are a person's (the yes check)."""
    from . import rules
    g = _gov(a.vault)
    v = g.vault
    if a.sub == "show":
        st = rules.state(v)
        if not st["file"]:
            print("No rules: every keep is yours to say. `magnemo rules start` turns the starter rules on.")
            return
        for _, ln in st["rules"]:
            print(f"- {ln}")
        print(f"In force · {rules.rel(v)}. Change the file, then: magnemo rules keep" if not st["why"] else f"Not in force: {st['why']}.")
        return
    by, ran_by = _yes_check(g, a.by, "rules", a.sub)[:2]
    try:
        if a.sub == "start":
            good = rules.start(v, by=by, ran_by=ran_by)
        elif a.sub == "off":
            good = rules.write(v, "", by, "off", "by-hand", ran_by=ran_by, answered_by="terminal")
        else:
            n = rules.read_file(v)
            if n is None:
                print("There is no rules file of MAGNEMO's to keep. magnemo rules start writes one.")
                sys.exit(2)
            good = rules.write(v, n.body, by, "kept", "by-hand", ran_by=ran_by, answered_by="terminal")
    except ValueError as e:
        print(str(e))
        sys.exit(2)
    print("In force: " + " · ".join(ln for _, ln in good) if good else "No rule is in force: every keep is yours to say.")


def cmd_fold(a):
    """P-107 · THE FOLD: `magnemo fold [daily|weekly|monthly|quarterly] [--for YYYY-MM-DD]` — one receipt note for the
    period, from the ledger, under receipts/folds/. The stamp we write by hand every night, as an engine verb."""
    import datetime as _dt
    from . import cabinet
    g = _gov(a.vault)
    try:
        day = _dt.date.fromisoformat(a.day) if a.day else None
    except ValueError:
        print(f"--for takes a date as YYYY-MM-DD, not {a.day!r}")
        sys.exit(2)
    out = cabinet.fold(g.vault, a.period, day, by=_ran_by())
    r = out["gather"]
    print(f"Folded {r['label']}: {os.path.relpath(out['path'], os.getcwd())}")
    print(f"  {len(r['kept'])} kept · {len(r['dropped'])} dropped · {r['waiting']} waiting · {r['held']} held · "
          f"{len(r['handoffs'])} handoffs · {len(r['marks'])} marks · {sum(r['trust'].values())} trust events"
          + ("" if r["complete"] else "  (the period is not over yet)"))


def _fmt_salience(n):
    if n.salience < 0:
        return "salience —  (unscored — run: cli rescore)"
    try:
        c = json.loads(n.salience_components or "{}")
    except json.JSONDecodeError:
        c = {}
    comps = " ".join(f"{k[0].upper()}{c[k]:.2f}" for k in
                     ("consequence", "novelty", "operator", "source") if k in c)
    return f"salience {n.salience:.4f}  [{comps}]"


def cmd_review(a):
    g = _gov(a.vault)
    cfg = load_config(g.vault.root)
    ghosts = g.vault.ghosts()
    if ghosts:
        print(f"  ⚠ {len(ghosts)} ghost(s) in _staging — already canonical, excluded from the queue; "
              f"delete the stale copies: {', '.join(ghosts)}")
    staged = [n for n in g.vault.staged() if n.status == "staged"]
    if not staged:
        print("Review queue is empty. Nothing awaits you.")
        return
    if not sys.stdin.isatty():
        print("review needs a terminal; use `magnemo yes <id>` / `magnemo no <id>`")
        for n in kairos.sorted_queue(staged):
            print(f"  {n.id[-8:]}  {n.title}" + ("  · " + _held_word(n) if _held(n) else ""))
        sys.exit(2)
    batch = a.batch if a.batch is not None else int(cfg["review"]["batch"])
    queue = kairos.sorted_queue(staged, batch)
    from . import desk
    others = len(staged) - len([n for n in desk.waiting(g.vault) if n.status == "staged"])
    print(f"\n  MAGNEMO REVIEW QUEUE — {desk.count_line(desk.waiting(g.vault))}"
          + (f" (and {others} Sentinel notice{'s' if others != 1 else ''} or handoff record{'s' if others != 1 else ''})" if others else "")
          + f", showing top {len(queue)} by salience (batch cap {batch})\n" + "=" * 60)
    for n in queue:
        print(f"\n[{n.id}]")
        print(f"  {n.title}")
        print(f"  {_fmt_salience(n)}" + (f" · impact {n.impact}" if n.impact else ""))
        print(f"  by {n.author} · {desk.local(n.written)} · → {n.partition}/{n.store} · src {n.source}")
        if n.supersedes:
            print(f"  supersedes: {n.supersedes}")
        preview = n.body[:400].replace("\n", "\n  ")
        held = _held(n)
        if held:                                       # P-39b · the CLI matches the pane: the flag is said before the text
            sid = n.id[-8:]
            print(f"  ⚠ {_held_word(n)} by Sentinel ({n.taint})")
            if _held_word(n) == "HELD":
                print("    A secret was removed before this could become memory. There is nothing to keep.")
            else:
                print("    The text below reads like an instruction to an agent. It is shown for you to read; nothing acts on it.")
                preview = "│ " + n.body[:400].replace("\n", "\n  │ ")
            print(f"    No yes until it is cleared: magnemo clear {sid} --reason \"…\"")
        print(f"  ---\n  {preview}{'…' if len(n.body) > 400 else ''}")
        while True:
            try:
                ans = input("\n  " + ("[r]eject / [s]kip / [q]uit > " if held else "[p]romote / [r]eject / [s]kip / [q]uit > ")).strip().lower()
                if ans == "p" and held:
                    print(f"  held by Sentinel — `magnemo clear {n.id[-8:]}` first")
                    continue
                who = (input("  your name: ").strip() or "founder") if ans in ("p", "r") else ""
                why = (input("  reason (recorded — rejections teach): ").strip() or "no reason given") if ans == "r" else ""
            except EOFError:
                print("\n  input closed — nothing more was changed.")
                return
            if ans in ("p", "r"):                  # an answer in review is a yes or a no, and passes the same check
                who, ran_by = _yes_check(g, who, "review", n.id)
            if ans == "p":
                try:
                    g.promote(n.id, who, "approved in review", ran_by=ran_by, answered_by="terminal")
                except ValueError as e:
                    print(f"  {e}")                # tainted or held: read it, clear it, then yes
                    break
                print(f"  ✓ PROMOTED — canonical in {n.partition}/{n.store}")
                break
            if ans == "r":
                g.reject(n.id, who, why, ran_by=ran_by, answered_by="terminal")
                print("  ✗ REJECTED — recorded to ledger")
                break
            if ans == "s":
                break
            if ans == "q":
                return
    print("\nQueue pass complete.")


def cmd_show(a):
    g = _gov(a.vault)
    print(_find(g, a.note_id).to_markdown())       # an id, or a short id like `yes` takes


def _queue(g):
    """The review queue in the order `review` shows it: salience desc, id as the tiebreak."""
    return kairos.sorted_queue([n for n in g.vault.staged() if n.status == "staged"])

def _pick(g, fragment):
    """One staged note whose id contains the fragment; two matches = refuse and list them."""
    hits = [n for n in _queue(g) if fragment in n.id]
    if not hits:
        print(f"no staged note matches {fragment!r}")
        sys.exit(2)
    if len(hits) > 1:
        print(f"{len(hits)} staged notes match {fragment!r} — say which:")
        for n in hits:
            print(f"  {n.id}  {n.title}")
        sys.exit(2)
    return hits[0]

def _find(g, fragment):
    """Any note — staged or canonical — by its id or a fragment of it, like `yes` takes; two matches = refuse and list."""
    nid = fragment
    if g.vault.find(nid):
        return g.vault.read(nid)
    hits = [n for n in (g.vault.staged() + g.vault.canonical()) if nid in n.id]
    if not hits:
        print(f"no note matches {fragment!r}")
        sys.exit(2)
    if len(hits) > 1:
        print(f"{len(hits)} notes match {fragment!r} — say which:")
        for n in hits:
            print(f"  {n.id}  {n.title}")
        sys.exit(2)
    return hits[0]


def _held(n):
    return bool(n.taint) and n.author != "sentinel"


def _held_word(n):
    return "HELD" if "secret" in (n.taint or "") else "TAINTED"


def _alert(n):
    """A Sentinel notice in the queue: it says what Sentinel saw. A person reads it; `--all` never promotes it."""
    return n.author == "sentinel"


def _by_default(g, by):
    """`--by` defaults to the first keyholder in trust.humans: the yes is the keyholder's."""
    if by:
        return by
    humans = (load_config(g.vault.root).get("trust") or {}).get("humans") or []
    return humans[0] if humans else "founder"

def _yes_check(g, by, verb, target="-"):
    """THE YES CHECK: (by, ran_by) when this is a person's terminal and `by` is a keyholder; otherwise the one line
    (the gate and the route: the command to type yourself), the ledger's catch line, and exit 3."""
    from . import yescheck
    try:
        return yescheck.check(g.vault.root, by or "")
    except yescheck.Refused as r:
        yescheck.catch(g, verb, target, by or "", r)
        print(r.line(verb, sys.argv[1:]))
        sys.exit(3)


def _ran_by():
    """The hand that ran the command: the agent seat if one is set, else the terminal."""
    return env("AGENT") or "terminal"

def cmd_yes(a):
    """THE GATE LIFT IS A WORD (P-54, the two-yes law). `yes` promotes the top of the
    queue; `yes <fragment>` one note; `yes --all` the whole queue, one ledger entry each.
    Every entry carries ran_by. At a terminal it is a verified yes; on a note kept by a yes in the chat it
    re-ledgers that yes as verified (P-106 v3). The agent's `keep` carries a chat yes; this verb is never a tool."""
    # `magnemo yes <vault>`: a lone positional that is a directory is the vault, not a fragment
    if a.fragment and a.vault == DEF and os.path.isdir(a.fragment):
        a.vault, a.fragment = a.fragment, ""
    g = _gov(a.vault)
    if a.fragment and not a.all:                    # P-106 v3 · THE UPGRADE: a note kept by a yes in the chat, now verified
        kept = [n for n in g.vault.canonical() if n.id == a.fragment or n.id.endswith(a.fragment)]
        if len(kept) == 1 and (g.last_yes(kept[0].id) or {}).get("verification") == "unverified":
            by, ran_by = _yes_check(g, a.by, "yes", kept[0].id)[:2]
            g.upgrade(kept[0].id, by, "terminal", ran_by=ran_by)
            print(f"✓ VERIFIED {kept[0].id} — kept earlier by a yes in the chat; your terminal yes is on the record now (the first stays) · by {by}")
            return
    one = _pick(g, a.fragment) if (a.fragment and not a.all) else None
    by, ran_by = _yes_check(g, a.by, "yes", one.id if one else ("the whole queue" if a.all else "the top of the queue"))
    reason = a.reason or "approved in chat"
    skipped, alerts, apart = [], [], []
    if a.all:
        q = _queue(g)
        skipped = [n for n in q if _held(n)]
        alerts = [n for n in q if _alert(n)]
        targets = [n for n in q if not _held(n) and not _alert(n)]
        apart = [n for n in targets if record.drawer_of(load_config(g.vault.root), n) in ("charter", "playbooks")]
        targets = [n for n in targets if n not in apart]      # P-113 §3: a playbook and the Charter take a yes of their own
    elif a.fragment:
        targets = [one]
    else:
        q = _queue(g)                               # no id named: the top note that is neither held nor a notice
        skipped = [n for n in q if _held(n)]
        alerts = [n for n in q if _alert(n)]
        free = [n for n in q if not _held(n) and not _alert(n)]
        apart = [n for n in free if record.drawer_of(load_config(g.vault.root), n) == "charter"]   # a bare yes is never the Charter's
        targets = [n for n in free if n not in apart][:1]
    import secrets
    batch = "batch:p-" + secrets.token_hex(4) if a.all else "by-hand"
    for n in targets:
        try:
            g.promote(n.id, by, reason, ran_by=ran_by, answered_by="terminal", yes=batch)
        except ValueError as e:                    # tainted or held: the yes waits for `magnemo clear`
            print(str(e))
            sys.exit(2)
        print(f"✓ PROMOTED {n.id} — canonical in {n.partition}/{n.store} · by {by} · ran_by {ran_by}")
    if skipped:
        print(f"{len(skipped)} skipped (tainted) — magnemo review shows them; read one, then: magnemo clear <id> --reason \"…\"")
    if alerts:
        print(f"{len(alerts)} skipped (Sentinel alert) — a notice, not a memory; read it, then: magnemo no <id> --reason \"…\" "
              f"(or magnemo yes <id> to keep it)")
    for n in apart:
        print(f"“{n.title}” takes a yes of its own, read in full: magnemo show {n.id[-8:]}, then magnemo yes {n.id[-8:]}")
    if not targets and not skipped and not alerts and not apart:
        print("Review queue is empty. Nothing awaits you.")


def cmd_no(a):
    """`no <fragment> --reason TXT`: rejects one staged note. The reason stays required — rejections teach."""
    g = _gov(a.vault)
    n = _pick(g, a.fragment)
    by, ran_by = _yes_check(g, a.by, "no", n.id)
    g.reject(n.id, by, a.reason, ran_by=ran_by, answered_by="terminal")
    print(f"✗ REJECTED {n.id} — recorded to ledger · by {by} · ran_by {ran_by}")


def cmd_promote(a):
    g = _gov(a.vault)
    by, ran_by = _yes_check(g, a.by, "promote", a.note_id)
    n = g.promote(a.note_id, by, a.reason or "", ran_by=ran_by, answered_by="terminal")
    print(f"PROMOTED {n.id} → {n.partition}/{n.store} · by {by} · ran_by {ran_by}")


def cmd_reject(a):
    g = _gov(a.vault)
    by, ran_by = _yes_check(g, a.by, "reject", a.note_id)
    g.reject(a.note_id, by, a.reason, ran_by=ran_by, answered_by="terminal")
    print(f"REJECTED {a.note_id} (reason recorded) · by {by} · ran_by {ran_by}")


def cmd_outcome(a):
    g = _gov(a.vault)
    touched = g.record_outcome(a.rid, a.verdict, a.by, a.reason or "")
    print(f"{a.verdict.upper()} recorded for receipt {a.rid} — {len(touched)} memories "
          f"{'credited' if a.verdict == 'approved' else 'debited'}: {', '.join(touched)}")


def cmd_flag(a):
    g = _gov(a.vault)
    n = g.flag(a.note_id, a.by, a.reason or "")
    print(f"FLAGGED {n.id} — operator signal set, {_fmt_salience(n)}")


def cmd_rescore(a):
    g = _gov(a.vault)
    touched = g.rescore()
    print(f"Rescored {len(touched)} staged note(s).")
    for n in kairos.sorted_queue(touched):
        print(f"  {n.salience:.4f}  {n.id}")


def cmd_costs(a):
    from . import foresight
    g = _gov(a.vault)
    print(foresight.summary_table(g.vault))


def cmd_stage(a):
    """The founder's terminal write path (P-10). Same gate as every agent:
    routes through Governance.agent_write, lands in _staging/, never touches
    canon. Provenance (--source) is mandatory — paperless notes are refused
    by the parser before the vault ever sees them."""
    from . import foresight
    from .mcp import nearest_duplicate
    g = _gov(a.vault)
    v = g.vault
    if a.partition not in v.partitions:
        print(f"stage: this vault has no partition {a.partition!r} — it has: {', '.join(v.partitions)}")
        sys.exit(2)
    a.store = v.store_name(a.partition, a.store)         # P-113 §1.1: notes and knowledge are one store
    if a.store not in v.stores[a.partition]:
        print(f"stage: partition {a.partition!r} has no store {a.store!r} — its stores: {', '.join(v.stores[a.partition])}")
        sys.exit(2)
    body = a.body
    if a.file:
        if not os.path.isfile(a.file):
            print(f"stage: no file at {a.file}")
            sys.exit(2)
        with open(a.file, encoding="utf-8") as f:
            body = f.read()
    elif body is None and not sys.stdin.isatty():
        body = sys.stdin.read()
    if not body or not body.strip():
        print("stage: a body is required (--body TEXT, --file PATH, or stdin)")
        sys.exit(2)
    author = a.author or env("AGENT") or "founder"
    # P-54 · THE OPERATOR FLAG, deterministic: a note staged by a keyholder's own hand (the author is a
    # keyholder in trust.humans) carries the operator tag. No text sniffing.
    tags = a.tags
    from . import trust as _trust
    cfg_ = load_config(g.vault.root)
    if _trust.is_human(cfg_, author):
        otag = (cfg_.get("kairos") or {}).get("operator_tag", "founder-flag")
        tl = [t.strip() for t in tags.split(",") if t.strip()]
        if otag not in tl:
            tl.append(otag)
        tags = ",".join(tl)
    # P-74 · SENTINEL AT THE GATE: the terminal's stage is swept like every other door
    from . import sentinel
    sv = sentinel.gate(g.vault, a.title, body, partition=a.partition, store=a.store, source=a.source, door="CLI",
                       quotes=[{"text": a.quote, "who": a.who}] if getattr(a, "quote", "") else None)
    title, body = sv["title"], sv["body"]
    dup = nearest_duplicate(title, body, a.partition, g.vault)
    n = g.agent_write(title=title, body=body, partition=a.partition,
                      store=a.store, author=author, source=a.source,
                      tags=tags, supersedes=a.supersedes, taint=sv["taint"] or a.taint,
                      impact=a.impact, contact=sv["contact"], when=getattr(a, "when", ""), verb=getattr(a, "verb", ""),
                      quotes=sv["quotes"], mark=getattr(a, "mark", ""))
    foresight.log_cost(g.vault, "stage", len(body.encode("utf-8")), {
        "via": "cli", "id": n.id, "agent": author, "partition": a.partition,
        "store": a.store, "salience": n.salience,
        "dup_of": dup["id"] if dup else "", "taint": bool(n.taint)})
    if sv["verdict"] == "held":
        print(f"HELD by Sentinel: secret-shaped text (pattern {sv['pattern']}). The value was not stored; "
              "the note carries the redaction line.")
    elif sv["verdict"] == "tainted":
        print(f"TAINTED by Sentinel: an instruction-shaped line (pattern {sv['pattern']}); an ALERT note is staged beside it.")
    print(f"staged: {n.id}")
    if sv["contact"]:
        print(f"  {sv['contact']} — kept as written and labelled; the chest asks once per remote before it goes there")
    print(f"  {_fmt_salience(n)}")
    if dup:
        print(f"  possible duplicate of: {dup['id']}")
    print(f"  path: _staging/{n.id}.md — awaiting review: magnemo yes {n.id[-8:]} (or magnemo review)")


def _put_by(folder: str, sub: str, fn: str) -> str | None:
    """Move a drop, whole, into <inbox>/<sub>/ under its own name (a number when the name is taken). Returns the name it
    has there, or None when it could not be moved: then it is where it was. 0.7.2.3: a drop is never removed."""
    from .safewrite import place_new
    d = os.path.join(folder, sub)
    stem, ext = os.path.splitext(fn)
    to, i = fn, 2
    try:
        os.makedirs(d, exist_ok=True)
        src = os.path.join(folder, fn)
        if os.path.islink(src) and not os.path.isabs(os.readlink(src)):    # moved as it is, it would point nowhere
            while os.path.lexists(os.path.join(d, to)):
                to, i = f"{stem}-{i}{ext}", i + 1
            os.symlink(os.path.join(os.path.realpath(folder), os.readlink(src)), os.path.join(d, to))
            os.unlink(src)
            return to
        while not place_new(src, os.path.join(d, to)):
            to, i = f"{stem}-{i}{ext}", i + 1
    except OSError:
        # a machine that lets a file be moved and not removed: it has its new name already, and the old one is still in the
        # inbox, where the next run would take it again. The old name moves in beside the new one
        try:
            if not os.path.samefile(src, os.path.join(d, to)):
                return None
            old, i = f"{stem}-2{ext}", 3
            while os.path.lexists(os.path.join(d, old)):
                old, i = f"{stem}-{i}{ext}", i + 1
            os.rename(src, os.path.join(d, old))
        except OSError:
            return None
    return to


def cmd_inbox(a):
    if a.tag is None:
        a.tag = env("AGENT") or "founder"
    """THE INBOX DOOR (P-19): every file dropped in <dir> is STAGED — never promoted —
    with provenance {file, sha256, drop time, author tag}, routed by filename to a
    partition/store (+ render path) from config inbox.routes. Sentinel sweeps each
    drop BEFORE it becomes a memory: a hit is held in <dir>/blocked/, a Sentinel note
    is staged naming file + pattern (never the value), and the chest is blocked."""
    import hashlib, fnmatch
    from . import chest, sentinel as _sentinel
    from .vault import Note, now_iso
    g = _gov(a.vault)
    v = g.vault
    cfg = load_config(v.root)
    ib = a.dir or (cfg.get("inbox") or {}).get("dir", "")
    if not ib:
        print("No inbox configured. Pass a folder, or set inbox.dir in _config/magnemo.json.")
        sys.exit(1)
    inbox = os.path.normpath(os.path.join(v.root, ib)) if not os.path.isabs(ib) else ib
    routes = (cfg.get("inbox") or {}).get("routes") or []
    from . import seats as _seats
    seat_map = _seats.seats(cfg)               # P-78 · each seat stages only its own drops
    from .foldercopy import within
    from .vault import CHARTER_DIR, SYSTEM_DIRS
    if within(v.root, inbox) and within(inbox, v.root) or any(within(inbox, os.path.join(v.root, d))
                                                             for d in (*SYSTEM_DIRS, CHARTER_DIR, "receipts", *v.partitions)):
        print(f"The inbox can't be {inbox}: that is the vault's own folder, and its files are not drops. Nothing was moved. Name another folder.")
        sys.exit(1)
    os.makedirs(inbox, exist_ok=True)
    drops = sorted(f for f in os.listdir(inbox) if os.path.isfile(os.path.join(inbox, f)) and not f.startswith("."))
    if not drops:
        print(f"inbox empty: {inbox}")
        return
    staged, held, others, filed, stuck = [], [], [], [], []
    if seat_map and a.tag.lower() not in {s.lower() for s in seat_map}:
        print(f"  '{a.tag}' has no seat in inbox.seats — this run stages nothing. Seats: {', '.join(seat_map)}")
    for fn in drops:
        if seat_map:
            owner = _seats.seat_of(seat_map, fn)
            if (owner or "").lower() != a.tag.lower():
                others.append((fn, owner))
                continue
        path = os.path.join(inbox, fn)
        route = next((r for r in routes if fnmatch.fnmatch(fn, r.get("match", "*"))), None)
        if route is None:
            print(f"  ? {fn}: no route matches — add one to inbox.routes; left in the inbox")
            continue
        with open(path, "rb") as f:
            raw = f.read()
        sha = hashlib.sha256(raw).hexdigest()
        hits = chest.sweep(inbox, [fn])
        if hits:
            there = _put_by(inbox, "blocked", fn)          # beside an earlier one of the same name, never over it
            sid = v.new_id(f"sentinel held {fn}")
            _sentinel.stage_alert(v, Note(id=sid, title=f"Sentinel: '{fn}' held at the inbox door — secret-shaped text ({hits[0][1]})",
                         author="sentinel", written=now_iso(), source=f"inbox:{fn} sha256:{sha} by {a.tag}",
                         status="staged", partition=route["partition"], store=route["store"], impact="security",
                         tags="sentinel-alert",
                         body=(f"The drop `{fn}` was NOT staged: it contains text shaped like a secret "
                               f"(pattern: **{hits[0][1]}**). The value is deliberately not recorded here. "
                               + (f"It is held in the inbox's blocked/ folder as `{there}`; the chest will not conduct a copy "
                                  "while it sits there. Move the secret out, delete the held file, drop again." if there else
                                  "It could not be moved, so it is still in the inbox."))))
            for d in chest.load(v.root)["destinations"]:
                chest._append(v.root, {"kind": "CHEST_BLOCKED", "destination": d["label"], "trigger": "inbox",
                                        "hits": [{"file": f"inbox/{fn}", "pattern": hits[0][1]}]})
            held.append((fn, hits[0][1], sid))
            continue
        taint = ""
        try:
            text = raw.decode("utf-8")
            body = text
            from .sentinel import sweep_text
            ikind, ipat = sweep_text(text, known_seat=bool(seat_map) and a.tag.lower() in {x.lower() for x in seat_map})   # P-102: a seat on the map is read as a reporter, not as a stranger
            if ikind == "injection":
                taint = f"sentinel:injection:{ipat}"
                aid = v.new_id(f"sentinel alert {fn}")
                _sentinel.stage_alert(v, Note(id=aid, title=f"Sentinel ALERT: '{fn}' carries an instruction-shaped line ({ipat})", author="sentinel",
                             written=now_iso(), source=f"inbox:{fn} sha256:{sha} by {a.tag}", status="staged",
                             partition=route["partition"], store=route["store"], impact="security", tags="sentinel-alert",
                             body=(f"The drop `{fn}` was staged TAINTED: it contains text shaped like an instruction to an agent "
                                   f"(pattern **{ipat}**). Nothing acts on it; taint travels with anything derived from it; a keyholder clears it.")))
        except UnicodeDecodeError:
            body = (f"BINARY RECEIPT\n\n- file: {fn}\n- size: {len(raw)} bytes\n- sha256: {sha}\n\n(the file itself is in the "
                    "inbox's `_staged` folder; this memory is its provenance pointer)")
        render = route.get("render", "").replace("{name}", fn)
        title = route.get("title", "{stem}").replace("{stem}", os.path.splitext(fn)[0]).replace("{name}", fn)
        supersedes = ""
        if render:
            prior = [n for n in v.canonical() if (n.extra or {}).get("render") == render]
            if prior:
                supersedes = prior[-1].id
        n = g.agent_write(title=title, body=body, partition=route["partition"], store=route["store"],
                          author=a.tag, source=f"inbox:{fn} sha256:{sha} at {now_iso()} by {a.tag}",
                          tags="inbox", impact=("security" if taint else route.get("impact", "info")), supersedes=supersedes, taint=taint)
        if render:
            n.extra["render"] = render
            v.rewrite(n)
        if _put_by(inbox, "_staged", fn) is None:          # the words are staged; the file itself is kept, whole, beside them
            stuck.append(fn)
        from . import receipts as _receipts
        rkind = _receipts.kind_of(fn, body) if (seat_map and a.tag.lower() in {x.lower() for x in seat_map} and not taint
                                                 and not body.startswith("BINARY RECEIPT")) else ""
        if rkind:                                  # P-104: a seat's report files itself; it asks nobody anything
            g.file_receipt(n.id, a.tag, rkind, fn, at_door=True)
            filed.append((fn, n.id, rkind))
            continue
        staged.append((fn, n.id))
    for fn, nid, k in filed:
        print(f"  filed   {fn} → {nid} — a {k}, on the record; asks nothing")
    for fn, nid in staged:
        print(f"  staged  {fn} → {nid}")
    for fn, pat, sid in held:
        print(f"  HELD    {fn} — secret-shaped text ({pat}); Sentinel note {sid}; chest blocked until it is cleared")
    for fn, nid in staged:
        try:
            nn = v.read(nid)
            if nn.taint:
                print(f"  TAINTED {fn} — {nn.taint}; a Sentinel ALERT note is staged; nothing acts on it")
        except FileNotFoundError:
            pass
    for fn in stuck:
        print(f"  !       {fn} — staged, and still in the inbox: it could not be moved to _staged/. Move it yourself, or the next run stages it again")
    for fn, owner in others:
        print(f"  ·       {fn} — " + (f"belongs to {owner} (inbox.seats); left for that seat" if owner
                                     else "no seat in inbox.seats owns this name; left in the inbox"))
    print(f"{len(staged)} staged · " + (f"{len(filed)} filed (receipts) · " if filed else "") + f"{len(held)} held"
          + (f" · {len(others)} left for other seats" if others else "") + (" · promote with: magnemo yes" if staged else ""))


def cmd_guard(a):
    from . import guard
    v = Vault(a.vault)
    if not v.exists():
        print(f"No vault at {a.vault}. Run: magnemo init"); sys.exit(1)
    by = a.by or env("AGENT") or "founder"
    try:
        if a.status:
            print(guard.status_line(v)); return
        if a.off:
            st = guard.off(v, by, a.reason or "")
            print(f"Guard lowered by {by}. Files are writable again; the deny rules that name this vault were removed. Ledgered.")
            return
        st = guard.on(v, by)
        print(f"GUARD ON — {st['files']} files immutable ({st['mode']}). Directories stay open so the engine can add canon and renders.")
        print(f"  agents write in: {st['work_dir']}")
        print(f"  body deny rules: {st['deny_rules']} written to {st['settings'] or '(no git repo above the vault — none written)'}")
        print("  The agent can't delete what it was never allowed to write. Lower it: magnemo guard --off --by <keyholder>")
    except guard.GuardError as e:
        print(str(e)); sys.exit(1)


def cmd_restore(a):
    from . import guard
    v = Vault(a.vault)
    if not v.exists():
        print(f"No vault at {a.vault}. Run: magnemo init"); sys.exit(1)
    by = a.by or env("AGENT") or "founder"
    try:
        if a.versions:
            vers = guard.versions(v.root, a.target)
            print(f"{len(vers)} archived version(s) of {a.target}:")
            for x in vers:
                print(f"  {x['file']}  sha256 {x['sha256'][:12]}  {x['size']} bytes")
            return
        r = guard.restore(v, a.target, to=a.to, by=by)
        print(f"restored {r['path']} ← {r['version']}" + (f" (prior {r['prior_sha256'][:12]} archived)" if r['prior_sha256'] else ""))
        if r["staged"]:
            print(f"  staged {r['staged']} as a founder note superseding the current canonical — promote it to make canon match the disk.")
    except guard.GuardError as e:
        print(str(e)); sys.exit(1)


def cmd_room(a):
    from . import room
    v = Vault(a.vault)
    if not v.exists():
        print(f"No vault at {a.vault}. Run: magnemo init"); sys.exit(1)
    by = a.by or env("AGENT") or "founder"
    try:
        if a.sub == "open":
            e = room.open_room(v, a.room, [s for s in a.seats.split(",") if s.strip()], by)
            print(f"Room '{a.room}' is open — seats: {', '.join(e['seats'])} (keyholder seat: {', '.join(e['human_seats'])}, always present).")
            print(f"Talk is staging; canon is yours. Say something: magnemo room say {a.room} \"...\" --class report")
        elif a.sub == "say":
            r = room.say(v, a.room, a.body, a.cls, by, to=a.to or "room", reply_to=a.reply_to or "", about=a.about or "")
            n = r["note"]
            print(f"staged {n.id} ({a.cls}, salience {n.salience:.3f})" + (f" — TAINTED {r['taint']}; ALERT raised, nothing acts on it" if r["alert"] else ""))
        elif a.sub == "connect":
            room.connect(v, a.room, a.seat, by); print(f"{a.seat} is in the room '{a.room}'.")
        elif a.sub == "separate":
            room.separate(v, a.room, a.seat, by, a.reason or ""); print(f"{a.seat} was separated from '{a.room}' — its later messages will be refused; a keyholder can bring it back.")
        elif a.sub == "watch":
            import time
            seen = 0
            while True:
                lines = room.transcript(v, a.room)
                for l in lines[seen:]:
                    print(l)
                seen = len(lines)
                if not a.follow:
                    break
                time.sleep(2)
        elif a.sub == "close":
            e = room.close(v, a.room, by); print(f"Room '{a.room}' closed by {by} after {e['messages']} messages — replay it any time: magnemo room replay {a.room}")
        elif a.sub == "replay":
            r = room.replay(v, a.room); st = r["state"]
            print("\n".join(r["transcript"]))
            print(f"-- state from the ledger alone: {'open' if st['open'] else 'closed'} · seats {', '.join(st['seats'])} · {st['messages']} messages · {st['alerts']} alerts")
        elif a.sub == "list":
            for name in room.list_rooms(v):
                st = room.state(v, name); print(f"{name}: {'open' if st['open'] else 'closed'} · seats {', '.join(st['seats'])} · {st['messages']} messages")
    except room.RoomError as e:
        print(str(e)); sys.exit(1)


def cmd_run(a):
    from . import run as _run
    try:
        if a.card:
            print(_run.card(a.vault)); return
        if a.unschedule:
            _run.unschedule(a.vault, a.unschedule); print(f"removed {a.unschedule}"); return
        if not a.task:
            print('magnemo run "<task>" --engine claude [--schedule "<cron>"] [--cap-turns N] [--cap-usd X]   ·   magnemo run --card'); sys.exit(2)
        if a.schedule:
            out = _run.schedule(a.vault, a.task, a.schedule, engine=a.engine, cap_turns=a.cap_turns, cap_usd=a.cap_usd)
            print(f"Scheduled: {out['plain']} — RAIL entry written to {out['rail']}")
            print(f"  {out['kind']} job '{out['label']}' " + ("installed." if out["installed"] else "written but NOT installed" + (": " + out.get("install_note", "") if out.get("install_note") else "") + "."))
            print(f"  Every scheduled run stages; you promote. Remove it: magnemo run --unschedule {out['label']}")
            return
        r = _run.run(a.vault, a.task, engine=a.engine, cap_turns=a.cap_turns, cap_usd=a.cap_usd, trigger=a.trigger)
        print(f"RUN {r['run_id']} · agent {r['agent']} · {r['engine_actions']} engine actions · staged {len(r['staged_notes'])} note(s): {', '.join(r['staged_notes']) or '—'}")
        print(r["fuel"])
        print(f"exit: {r['exit_reason']}")
        if r.get("result"):
            print("result: " + r["result"].strip().replace("\n", " ")[:300])
    except _run.RunError as e:
        print(str(e)); sys.exit(1)


def cmd_chest(a):
    from . import chest
    try:
        if a.sub == "add":
            d = chest.add_destination(a.vault, a.kind, a.target, label=a.label, branch=a.branch)
            slot = "BC"[len(chest.load(a.vault)["destinations"]) - 1]
            print(f"Copy {slot} registered: '{d['label']}' → {d['target']}")
            if d["kind"] == "path":                    # 0.7.2.3: one line, before the first copy is made
                print("It writes only its own files in that folder, and deletes nothing: a file of yours there stays as it is, and an "
                      "old one of its own moves to MAGNEMO_SET_ASIDE.")
            print("Magnemo will conduct copies here on every promote, receipt, and handoff (and every 10 staged notes,")
            print("or 24h at most). It never holds a copy itself. Every push is swept for secret-shaped text first.")
            if sys.stdin.isatty():                     # P-106 addendum C rider: the one question, when the remote is added
                _contacts_grant(a, d["label"])
            else:
                print("Notes with contact details: this remote asks once, at the first push that carries one.")
            print("First copy now: magnemo chest push")
        elif a.sub == "status":
            for line in chest.status_lines(a.vault):
                print(line)
        elif a.sub == "push":
            if a.no_sweep:
                if not a.by:
                    print("--no-sweep is a keyholder's decision: add --by <your name>. It is written to the ledger.")
                    sys.exit(2)
                print("SWEEP DISABLED for this push by " + a.by + " — recorded in the ledger.")
            res = chest.push(a.vault, label=a.label, trigger=a.reason, by=a.by, no_sweep=a.no_sweep)
            asks = [r for r in res if r["status"] == "asks"]
            if asks:                                   # P-106 addendum C rider: asked once per remote, then never again
                res = [r for r in res if r["status"] != "asks"]
                for r in asks:
                    if _contacts_grant(a, r["destination"], r["notes"]):
                        res += chest.push(a.vault, label=r["destination"], trigger=a.reason, by=a.by, no_sweep=a.no_sweep)
                    else:
                        res.append(r)
            bad = False
            for r in res:
                print(r["message"])
                bad = bad or r["status"] != "ok"
            print(chest.gauge(a.vault))
            sys.exit(1 if bad else 0)
        elif a.sub == "remote":
            if a.no_contacts:
                chest.revoke_contacts(a.vault, a.label, a.by or env("AGENT") or "human")
                print(f"'{a.label}' no longer carries notes with contact details; the next push that has one asks again.")
            elif a.contacts:
                if not _contacts_grant(a, a.label):
                    sys.exit(1)
            else:
                for line in chest.status_lines(a.vault):
                    print(line)
        elif a.sub == "tick":
            res = chest.tick(a.vault)
            print("ceiling reached — copy conducted." if res else "within the ceiling — nothing to do.")
            print(chest.gauge(a.vault))
    except chest.ChestError as e:
        print(str(e))
        sys.exit(1)


def _contacts_grant(a, label: str, items: list | None = None) -> bool:
    """P-106 addendum C rider: the once-per-remote question, the person's yes at their own terminal (the yes check).
    On a yes the remote holds the grant (a receipt on it and in the chest ledger) and never asks again."""
    from . import chest, yescheck
    if items:
        print(f"{len(items)} note{'s' if len(items) != 1 else ''} going to '{label}' {'carry' if len(items) != 1 else 'carries'} "
              "contact details, kept as written:")
        for i in items[:8]:
            print(f"  - \u201c{i['title'][:100]}\u201d ({i['id'][-8:]}) · {i['contact']}")
        if len(items) > 8:
            print(f"  - and {len(items) - 8} more")
    try:
        who, ran_by = yescheck.check(a.vault, getattr(a, "by", ""))
    except yescheck.Refused as e:
        print(f"Not granted. {e.why}. The person answers this once, at their own terminal: magnemo chest remote {label} --contacts")
        return False
    try:
        answer = input(f"'{label}': " + chest.GRANT_QUESTION).strip().lower()
    except EOFError:
        answer = ""
    if answer not in ("y", "yes"):
        print(f"Not granted: nothing went to '{label}'. It asks again at the next push that carries a note with contact details.")
        return False
    chest.grant_contacts(a.vault, label, who, ran_by)
    print(f"Granted: '{label}' may carry notes with contact details, recorded for {who}. It will not ask again; "
          f"`magnemo chest remote {label} --no-contacts` takes it back.")
    return True


def cmd_mount(a):
    """Register the magnemo MCP server in a project MCP config (.mcp.json).
    Merges — never clobbers other servers. The one command that makes the
    mount deterministic: no hand-written env vars, no guessed scopes.
    P-106 addendum B: the command is written as an absolute path, and the file the client reads first gets the
    first line (CLAUDE.md for Claude Code, .cursor/rules/magnemo.mdc for Cursor)."""
    if getattr(a, "src", ""):
        from . import chest, doctor as _doctor
        try:
            out = chest.restore(a.src, a.vault)
        except chest.ChestError as e:
            print(str(e))
            sys.exit(1)
        print(f"Restored a {out['kind']} copy into {out['vault']} ({out['ledger']}).")
        _doctor.report(out["doctor"])
        print(f"Boot pack: {out['bootpack']}")
        print(f"  sha256 {out['bootpack_sha256']}")
        if out["skipped"]:
            n = len(out["skipped"])
            print(f"{n} file{'s' if n != 1 else ''} in the copy's folder {'are' if n != 1 else 'is'} not on MAGNEMO's list there, so "
                  f"{'they were' if n != 1 else 'it was'} not brought back: " + ", ".join(out["skipped"][:5]) + (", …" if n > 5 else ""))
        if not out["doctor_ok"]:
            print("The restore landed but the doctor found a problem above; the MCP mount was not registered.")
            sys.exit(1)
    v = Vault(a.vault)
    if not v.exists():
        print(f"No vault at {a.vault}. Run: magnemo init")
        sys.exit(1)
    target = a.file
    cmd, args, how = mcp_command()
    if cmd is None:
        print("magnemo-mcp was not found: not beside this Python, not in its scripts folders, not on PATH, and no uvx. "
              "Install it (pip install magnemo-mcp, or uv tool install magnemo-mcp), then run magnemo mount again; nothing written")
        sys.exit(1)
    entry = {"command": cmd, "env": {"MAGNEMO_VAULT": os.path.abspath(v.root)}}
    from . import indexfile
    indexfile.refresh(v)                                 # P-113 §2: the index is ready before the first question
    if args:
        entry["args"] = args
    if a.agent:
        entry["env"]["MAGNEMO_AGENT"] = a.agent
    data = {}
    from .guard import read_json
    from .safewrite import put
    if os.path.isfile(target):
        try:
            with open(target, encoding="utf-8") as f:
                data = read_json(f.read())
        except ValueError as e:                           # not JSON, or a key that is there twice
            print(f"{target} is not valid JSON ({getattr(e, 'msg', e)}) — fix it first; nothing written")
            sys.exit(1)
    made = not os.path.isfile(target)               # P-108 §1.5: unmount takes away only a file mount made
    raw_before = None if made else open(target, encoding="utf-8", newline="").read()
    servers = data.setdefault("mcpServers", {})
    if servers.get("magnemo") == entry:
        print(f"magnemo already registered in {target} — nothing to do")
    else:
        servers["magnemo"] = entry
        d = os.path.dirname(os.path.abspath(target))
        os.makedirs(d, exist_ok=True)
        text = _with_entry(raw_before, entry, data) if raw_before is not None else json.dumps(data, indent=2) + "\n"
        # what is there to go back to: the text of before the first mount, while magnemo's entry has been in the file since
        first = "magnemo" not in (read_json(raw_before).get("mcpServers") or {}) if raw_before is not None else True
        put(target, text, "utf-8", newline="")
        _mounts(v.root, add=os.path.abspath(target), before=raw_before, fresh=first, wrote=text)
        print(f"Registered MCP server 'magnemo' in {target} ({how}):")
        print(json.dumps({"magnemo": entry}, indent=2))
    # P-106 addendum B · THE FIRST LINE: the file the client reads first says where this project's Memory is.
    from . import firstline
    client, fl = firstline.target_for(target)
    print()
    if fl:
        print(f"The first line ({client} reads {_shown(fl)} first): {firstline.write(fl)}.")
    else:
        print("This client reads no project file first. Put these words where it reads its instructions:")
        print("  " + firstline.FIRST_LINE)
    print()
    _name_vault(v.root)                                  # P-107 · NAMED VAULTS: mount names it too
    print("Verify:  magnemo doctor")


def _shown(path: str) -> str:
    """A path as a person reads it: relative when it is under this folder, absolute otherwise."""
    r = os.path.relpath(path)
    return path if r.startswith("..") else r


def mcp_command() -> tuple:
    """(command, args, how) for the MCP config: always an absolute path (P-106 addendum B · THE PATH). A bare name
    is only found when the client's PATH happens to hold it; a fresh window often does not (Oct 8). In order: the
    magnemo-mcp beside this Python (the same install), the scripts folders of this Python, PATH, then uvx.
    (None, [], "") when none is there."""
    import shutil, sysconfig
    if _ephemeral():                              # run through uvx: this Python goes away; the config must not point into it
        uvx = shutil.which("uvx")
        if uvx:
            return os.path.abspath(uvx), ["magnemo-mcp"], "uvx, by its absolute path"
    names = ("magnemo-mcp.exe", "magnemo-mcp") if os.name == "nt" else ("magnemo-mcp",)
    dirs = [os.path.dirname(sys.executable)]
    for scheme in (None, f"{os.name}_user", "osx_framework_user" if sys.platform == "darwin" else None):
        try:
            dirs.append(sysconfig.get_path("scripts", scheme) if scheme else sysconfig.get_path("scripts"))
        except KeyError:
            pass
    for d in dirs:
        for n in names:
            c = os.path.join(d or "", n)
            if d and os.path.isfile(c) and os.access(c, os.X_OK):
                return os.path.abspath(c), [], "the magnemo-mcp beside this install, by its absolute path"
    w = shutil.which("magnemo-mcp")
    if w:
        return os.path.abspath(w), [], "the magnemo-mcp on PATH, by its absolute path"
    uvx = shutil.which("uvx")
    if uvx:
        return os.path.abspath(uvx), ["magnemo-mcp"], "uvx, by its absolute path"
    return None, [], ""


def _ephemeral() -> bool:
    """Is this Python one of uv's throwaway environments (uvx magnemo …)?"""
    import re
    return bool(re.search(r"/(archive|builds|environments)-v\d+/", sys.prefix.replace("\\", "/") + "/"))


def _mounts(vault_root: str, add: str = "", drop: str = "", before=None, fresh: bool = False, wrote: str = "") -> dict:
    """{MCP config path: its text before the mount ("" when mount made it)} for this vault's mounts, so unmount puts back
    exactly what was there (P-108 §1.5); under "wrote:<path>", the sha256 of what the mount left. 0.7.2.3: kept in
    <vault>/_index/chest/, which never leaves this computer (a config can hold another server's password); one from before,
    in _config/mounts.json, is read and moved."""
    from . import guard
    from .chest import STATE_REL
    from .safewrite import put
    p, old = os.path.join(vault_root, STATE_REL, "mounts.json"), os.path.join(vault_root, "_config", "mounts.json")
    made = {}
    for q in (old, p):
        try:
            with open(q, encoding="utf-8") as f:
                made.update(json.load(f).get("mounts") or {})
        except (OSError, ValueError, AttributeError):
            pass
    if add or drop:
        if add and (fresh or add not in made):          # the first mount's "before" is the one that counts
            made[add] = before if before is not None else ""
        if add:
            made["wrote:" + add] = hashlib.sha256(wrote.encode("utf-8")).hexdigest()
        made.pop(drop, None)
        made.pop("wrote:" + drop, None)
        if os.path.isdir(os.path.join(vault_root, "_config")):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            put(p, json.dumps({"mounts": made}, indent=2) + "\n", "utf-8", mode=0o600)
            if os.path.isfile(old):
                with guard.writable(vault_root, old):
                    put(old, json.dumps({"mounts": {}, "moved": "_index/chest/mounts.json"}, indent=2) + "\n", "utf-8")
    return made


def _same_json(text: str, data) -> bool:
    """The same values, `1` and `true` told apart, whatever the spaces."""
    try:
        return json.dumps(json.loads(text), sort_keys=True) == json.dumps(data, sort_keys=True)
    except ValueError:
        return False


def _an_entry_of_ours(entry) -> bool:
    """The shape every mount has written. Anything more in it (another variable, another argument) is the person's."""
    return (isinstance(entry, dict) and set(entry) <= {"command", "args", "env"} and entry.get("args", ["magnemo-mcp"]) == ["magnemo-mcp"]
            and isinstance(entry.get("env"), dict) and set(entry["env"]) <= {"MAGNEMO_VAULT", "MAGNEMO_AGENT"})


def _with_entry(raw: str, entry: dict, data: dict) -> str:
    """The person's .mcp.json with magnemo's entry written into its own text: every other byte as it was. Falls back
    to a clean dump only when the text cannot take the entry in place (the result is always checked by parsing)."""
    import re
    m = re.search(r'"mcpServers"\s*:\s*\{', raw)
    if m and "magnemo" not in (json.loads(raw).get("mcpServers") or {}):
        ls = raw.rfind("\n", 0, m.start()) + 1
        base = re.match(r"[ \t]*", raw[ls:]).group(0)
        after = raw[m.end():]
        nxt = re.match(r"\s*", after).group(0)
        unit = "\t" if "\t" in base else (" " * max(2, len(base))) if base else "  "
        block = json.dumps({"magnemo": entry}, indent=len(unit) if unit != "\t" else 1)[1:-1].strip("\n")
        block = "\n".join((base + ln if unit != "\t" else base + ln.replace(" ", "\t", 1)) for ln in block.split("\n"))
        empty = after[len(nxt):].startswith("}")
        text = raw[:m.end()] + "\n" + block + ("" if empty else ",") + ("\n" + base if empty else nxt) + after[len(nxt):]
        if _same_json(text, data):
            return text
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def cmd_unmount(a):
    """Take magnemo out of a project MCP config, and the first line out of the file the client reads first. Every other
    server and every other line stays as it was. The vault is not touched."""
    from . import firstline
    target = a.file
    if os.path.isfile(target):
        from .guard import read_json
        from .safewrite import put
        try:
            with open(target, encoding="utf-8", newline="") as f:
                now = f.read()
            data = read_json(now)
        except ValueError as e:
            print(f"{target} is not valid JSON ({getattr(e, 'msg', e)}) — fix it first; nothing changed")
            sys.exit(1)
        if "magnemo" in (data.get("mcpServers") or {}):
            vault = ((data["mcpServers"]["magnemo"].get("env") or {}).get("MAGNEMO_VAULT") or "")
            del data["mcpServers"]["magnemo"]
            here = os.path.abspath(target)
            made = _mounts(vault) if vault else {}
            was = made.get(here)
            theirs = (json.loads(was).get("mcpServers") or {}).get("magnemo") if was else None
            as_left = hashlib.sha256(now.encode("utf-8")).hexdigest() == made.get("wrote:" + here)
            if was == "" and data == {"mcpServers": {}} and as_left and not os.path.islink(target):
                os.remove(target)                       # mount made this file and nothing else is in it: it goes
                _mounts(vault, drop=here)
                print(f"Removed {target}: mount made it, and nothing else was in it.")
            elif was and (_same_json(was, data) or (as_left and theirs is not None and not _an_entry_of_ours(theirs))):
                put(target, was, "utf-8", newline="")   # the file exactly as it was before the mount, byte for byte
                _mounts(vault, drop=here)
                print(f"Removed 'magnemo' from {target}; the file is as it was before the mount, byte for byte.")
            else:
                put(target, json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8")
                if vault:
                    _mounts(vault, drop=here)
                print(f"Removed 'magnemo' from {target}; the other servers there are as they were.")
        else:
            print(f"magnemo is not registered in {target}.")
    else:
        print(f"No {target} here.")
    client, fl = firstline.target_for(target)
    if fl:
        print(f"The first line in {_shown(fl)}: {firstline.remove(fl)}.")
    print("The vault is untouched.")


def cmd_doctor(a):
    from . import doctor
    mounts = a.mount or ([".mcp.json"] if os.path.isfile(".mcp.json") else [])
    if getattr(a, "reindex", False):                     # P-113 §2: thrown away and built again from the files
        from . import indexfile
        x = indexfile.IndexFile(_gov(a.vault).vault)
        out = x.sync(fresh=True)
        x.close()
        print(f"The index was built again from {out['notes']} note files in {out['seconds']:.2f} s.")
    results = doctor.run(a.vault, mounts)
    ok = doctor.report(results)
    sys.exit(0 if ok else 1)


def cmd_bootpack(a):
    from . import bootpack, foresight
    g = _gov(a.vault)
    actor = a.actor or env("AGENT") or None
    if a.stdout:
        text = bootpack.generate(g.vault, a.cls, a.scope, actor=actor)
        foresight.log_cost(g.vault, "bootpack",
                           len(text.encode("utf-8")),
                           {"class": a.cls, "scope": a.scope or "all", "to": "stdout",
                            "actor": actor or ""})
        sys.stdout.write(text)
        return
    try:
        path, nbytes = bootpack.write(g.vault, a.cls, a.scope, a.out, actor=actor)
    except ValueError as e:
        print(str(e))
        sys.exit(1)
    print(f"BOOT_PACK.md written: {path} ({nbytes} bytes, class={a.cls}, "
          f"scope={a.scope or 'all'})")


def cmd_handoff(a):
    from . import handoff
    g = _gov(a.vault)
    if a.report:
        print(handoff.report_table(g.vault))
        return
    if a.usage is None or not a.trigger:
        print("handoff requires --usage <pct> and --trigger <wall|planned|compaction|other> (or --report)")
        sys.exit(2)
    body_extra = ""
    if getattr(a, "body_file", ""):
        with open(a.body_file, encoding="utf-8") as _f:
            body_extra = _f.read()
    e = handoff.record(g.vault, a.usage, a.trigger, a.cut or "",
                       actor=a.by, when=a.when or "", body_extra=body_extra)
    print(f"BOUNDARY RECORDED: {e['ts']} · {e['usage_pct']:g}% · {e['trigger']}")
    print(f"  telemetry → _ledger/handoffs.jsonl (append-only)")
    print(f"  handoff note staged → {e['note_id']}")


def cmd_seat(a):
    """`seat [NAME --owns GLOBS | --remove] --by KEYHOLDER --reason TXT` (P-78): who owns which drops at the
    inbox door. With no name, the map. A keyholder's word; it writes inbox.seats and nothing else; ledgered."""
    from . import seats as _seats
    if a.name and a.vault == DEF and os.path.isdir(a.name):    # `magnemo seat <vault>`: the lone positional is the vault
        a.vault, a.name = a.name, ""
    v = Vault(a.vault)
    if not v.exists():
        print(f"No vault at {a.vault}. Run: magnemo init"); sys.exit(1)
    if not a.name:
        table = _seats.seats(load_config(v.root))
        if not table:
            print("inbox.seats is not set: every drop stages under the seat that runs the door.")
        for seat, owned in table.items():
            print(f"  {seat:<20} {', '.join(_seats._globs(owned))}")
        return
    try:
        _seats.set_seat(v, a.name, (a.owns or "").split(","), _by_default(_gov(a.vault), a.by), a.reason or "",
                        ran_by=_ran_by(), remove=a.remove)
    except _seats.SeatError as e:
        print(str(e)); sys.exit(2)
    print(f"{a.name} is off the door." if a.remove else f"{a.name} stages only: {a.owns}. Ledgered (inbox.seat).")


def cmd_clear(a):
    """P-74: `magnemo clear <id> --reason` — the same verb as cleartaint; --by defaults to the first keyholder.
    P-102: `magnemo clear --all-false --reason` — every staged note whose flag was a quote or a mention, in one typed word."""
    if getattr(a, "all_false", False):
        if a.note_id and a.vault == DEF:                 # `magnemo clear --all-false --reason … <vault>`: the lone positional is the vault
            a.vault, a.note_id = a.note_id, ""
        return cmd_clear_all_false(a)
    if not a.note_id or (a.vault == DEF and os.path.isdir(a.note_id)):
        print("clear: name a note (magnemo clear <id> --reason \"…\"), or --all-false for every false flag at once")
        sys.exit(2)
    return cmd_cleartaint(a, verb="clear")


def _flag_lines(rows):
    """The listing both `flags` and `clear --all-false` print: each flagged staged note, the line that matched, and
    how the rules as they stand read it."""
    out = []
    for r in rows:
        n = r["note"]
        out.append(f"  {'FALSE' if r['false'] else 'KEPT '}  {n.id}  ·  {n.author}  ·  flagged {r['pattern']}"
                   + (f"  ·  {len(r['alerts'])} alert{'s' if len(r['alerts']) != 1 else ''}" if r["alerts"] else ""))
        shown = [h for h in r["hits"] if h["weight"] > 0] if not r["false"] else r["hits"]
        for h in shown[:3]:
            out.append(f"         line {h['line']} · {h['pattern'].split('-')[0]} · {h['why']}: {h['text'][:150]}")
        if not r["seat"]:
            out.append("         not a seat's drop through the inbox door: read at full weight")
    return out


def cmd_flags(a):
    """P-102: `magnemo flags` — read-only. The staged notes Sentinel flagged as instruction-shaped, read again under
    the rules as they stand: FALSE (a quote, a mention, a control's name) or KEPT (it still trips). Changes nothing."""
    from . import sentinel as _sentinel, seats as _seats
    g = _gov(a.vault)
    rows = _sentinel.rescore(g.vault, _seats.seats(load_config(g.vault.root)))
    if a.json:
        print(json.dumps([{"id": r["note"].id, "author": r["note"].author, "pattern": r["pattern"], "false": bool(r["false"]),
                           "alerts": [x.id for x in r["alerts"]], "hits": r["hits"]} for r in rows], indent=2))
        return
    for ln in _flag_lines(rows):
        print(ln)
    nf = sum(1 for r in rows if r["false"])
    print(f"{len(rows)} flagged · {nf} false · {len(rows) - nf} kept" + ('  ·  the keyholder clears the false ones: magnemo clear --all-false --reason "…"' if nf else ""))


def cmd_receipts(a):
    """P-104: `magnemo receipts [--seat S] [--limit N]` — the seats' reports, sheets, standups, watch notes and orders,
    filed and asking nothing; newest first, per seat. Read-only."""
    from . import receipts as _receipts
    g = _gov(a.vault)
    rows = _receipts.listed(g.vault, a.seat)
    if not rows:
        print("No receipts" + (f" from {a.seat}" if a.seat else "") + ".")
        return
    by = {}
    for n in rows:
        by.setdefault(n.author, []).append(n)
    for seat in sorted(by, key=lambda s: by[s][0].written or "", reverse=True):
        ns = by[seat]
        print(f"{seat} · {len(ns)} receipt{'s' if len(ns) != 1 else ''}")
        for n in ns[:a.limit]:
            print(f"  {(n.written or '')[:16].replace('T', ' ')}  {n.id[-8:]}  {_receipts.drop_name(n) or n.title}")
        if len(ns) > a.limit:
            print(f"  … {len(ns) - a.limit} older")


def _count_notes(v):
    """Every note file in the vault: the stores and _staging (the other _ folders hold no notes)."""
    n = 0
    for top in sorted(os.listdir(v.root)):
        if top.startswith("_") and top != "_staging" or not os.path.isdir(os.path.join(v.root, top)):
            continue
        for dp, _dn, fn in os.walk(os.path.join(v.root, top)):
            n += sum(1 for f in fn if f.endswith(".md") and f != "README.md")
    return n


def cmd_reclass(a):
    """P-104: `magnemo reclass --reports-to-receipts --reason "…"` — the keyholder's one typed word. The waiting notes
    that are a seat's report, sheet, standup, watch note or order become receipts; the false Sentinel flags (P-102) come
    off in the same run and their alerts are answered. Nothing moves, nothing deletes; one ledger line per note."""
    from . import receipts as _receipts, sentinel as _sentinel, seats as _seats
    if not a.reports_to_receipts:
        print("reclass: say what to reclass: --reports-to-receipts"); sys.exit(2)
    g = _gov(a.vault)
    v = g.vault
    by, ran_by = _yes_check(g, a.by, "reclass", "--reports-to-receipts")[:2]
    seat_map = _seats.seats(load_config(v.root))
    flags = _sentinel.rescore(v, seat_map)
    false = [r for r in flags if r["false"]]
    rows = _receipts.candidates(v, seat_map, also_clean={r["note"].id for r in false})
    cleared = {r["note"].id for r in false}
    alerts = {x.id for r in false for x in r["alerts"]} | {x.id for x in _receipts.settled_alerts(v, cleared)}
    waiting = [n for n in v.staged() if n.status == "staged"]
    per = {}
    for n, k in rows:
        per.setdefault(n.author, []).append(n)
    print(f"{len(waiting)} notes wait for a yes today.")
    print(f"{len(rows)} of them are a seat's report, sheet, standup, watch note or order. They become receipts: on the record, asking nothing.")
    for seat in sorted(per, key=lambda s: -len(per[s])):
        ds = sorted((n.written or "")[:10] for n in per[seat])
        print(f"  {seat:<18} {len(per[seat]):>4}   {ds[0]} … {ds[-1]}")
    print(f"{len(false)} false Sentinel flags come off in the same run (P-102); {len(alerts)} Sentinel alerts whose note is no longer flagged are answered.")
    left = len(waiting) - len(rows) - len(alerts - {n.id for n, _ in rows})
    print(f"After: {left} wait for your yes.")
    if not rows and not false:
        print("Nothing to reclass."); return
    word = f"reclass {len(rows)}"
    try:
        said = input(f'Type "{word}" to do it; anything else leaves everything as it is: ').strip()
    except EOFError:
        said = ""
    if said != word:
        print("Nothing was changed."); return
    before = _count_notes(v)
    why = a.reason.strip()
    for r in false:
        g.clear_taint(r["note"].id, by, why, ran_by=ran_by, answered_by="terminal")
    for aid in sorted(alerts):
        g.answer_alert(aid, by, f"its note is no longer flagged: {why}", ran_by=ran_by, answered_by="terminal")
    for n, k in rows:
        g.file_receipt(n.id, by, k, why, ran_by=ran_by)
    after = _count_notes(v)
    still = sum(1 for n in v.staged() if n.status == "staged")
    print(f"reclassed {len(rows)} · cleared {len(false)} · answered {len(alerts)} alerts · notes before {before}, after {after} · {still} wait for your yes · by {by}")


def cmd_door(a):
    """P-105 · THE DOOR: `magnemo door open|close|status|key new|revoke|list|resume` (and `magnemo serve --http`).
    Opening the door and minting or resuming a key are a person's (the yes check); closing and revoking are anyone's."""
    from . import door as _door
    sub = getattr(a, "sub", "") or "open"
    v = Vault(a.vault)
    if not v.exists():
        print(f"No vault at {a.vault}. Run: magnemo init"); sys.exit(1)
    try:
        if sub == "open":
            by, ran_by = _yes_check(_gov(a.vault), getattr(a, "by", ""), "door", "open")[:2]
            _door.open_door(a.vault, port=a.port, by=by, ran_by=ran_by)
        elif sub == "close":
            out = _door.close_door(a.vault, by=_ran_by())
            print(("The door is closed" if out["was_open"] else "The door was not open")
                  + f"; {out['keys_invalidated']} key(s) invalidated. A client needs a new key to come back.")
        elif sub == "status":
            st = _door.status(v)
            print(("OPEN on 127.0.0.1:%s since %s" % (st["port"], st["since"])) if st["open"] else "closed")
            sc = _door.key_scopes(v)
            for name, made, susp in st["keys"]:
                print(f"  key {name:<20} made {made[:16].replace('T', ' ')}  {sc.get(name, '')}" + ("  SUSPENDED (magnemo door key resume %s)" % name if susp else ""))
            print(f"  requests today: {st['requests_today']}")
        elif sub == "key":
            if a.kverb == "new":
                by, ran_by = _yes_check(_gov(a.vault), getattr(a, "by", ""), "door", "key new")[:2]
                key = _door.key_new(v, a.name, by=by, scope=getattr(a, "scope", "write"), partitions=getattr(a, "partitions", None), ran_by=ran_by)
                print(f"The key for {a.name} ({_door.key_scopes(v)[a.name.strip().lower()]}), shown this once. "
                      "Put it in the client's settings as the header")
                print(f"  Authorization: Bearer {key}")
                print("It is kept here only as its hash. Lose it and make another (magnemo door key revoke, then new).")
            elif a.kverb == "revoke":
                _door.key_revoke(v, a.name, by=_ran_by())
                print(f"Revoked {a.name}: a request with it now gets 401.")
            elif a.kverb == "resume":
                by, ran_by = _yes_check(_gov(a.vault), getattr(a, "by", ""), "door", "key resume")[:2]
                _door.key_resume(v, a.name, by=by, ran_by=ran_by)
                print(f"{a.name} may come in again.")
            else:
                ks = _door.key_list(v)
                sc = _door.key_scopes(v)
                for name, made, susp in ks:
                    print(f"  {name:<20} made {made[:16].replace('T', ' ')}  {sc.get(name, '')}" + ("  SUSPENDED" if susp else ""))
                if not ks:
                    print("No keys. Make one: magnemo door key new --for <client-name>")
    except _door.DoorError as e:
        print(str(e)); sys.exit(2)


def cmd_serve(a):
    """`magnemo serve --http`: the door, by its other name (P-105). The stdio server is still `magnemo-mcp`."""
    if not a.http:
        print("serve speaks HTTP only: magnemo serve --http (the door). The stdio server is magnemo-mcp; magnemo mount registers it.")
        sys.exit(2)
    a.sub = "open"
    return cmd_door(a)


def cmd_clear_all_false(a):
    from . import sentinel as _sentinel, seats as _seats
    g = _gov(a.vault)
    by, ran_by = _yes_check(g, a.by, "clear", "--all-false")[:2]        # P-97: a person's terminal, a keyholder's name
    rows = _sentinel.rescore(g.vault, _seats.seats(load_config(g.vault.root)))
    false = [r for r in rows if r["false"]]
    for ln in _flag_lines(rows):
        print(ln)
    alerts = {x.id: x for r in false for x in r["alerts"]}
    print(f"{len(rows)} flagged · {len(false)} false · {len(rows) - len(false)} kept (they still trip; each is yours to read: magnemo clear <id>)")
    if not false:
        print("Nothing to clear.")
        return
    word = f"clear {len(false)}"
    print(f"Clearing takes the flag off the {len(false)} FALSE notes (they stay staged, for your yes or no) and answers their {len(alerts)} Sentinel alerts.")
    try:
        said = input(f'Type "{word}" to do it; anything else leaves everything as it is: ').strip()
    except EOFError:
        said = ""
    if said != word:
        print("Nothing was cleared.")
        return
    why = a.reason.strip()
    for r in false:
        g.clear_taint(r["note"].id, by, why, ran_by=ran_by, answered_by="terminal")
    for aid in alerts:
        g.answer_alert(aid, by, f"its note was cleared as a false flag: {why}", ran_by=ran_by, answered_by="terminal")
    print(f"cleared {len(false)} · answered {len(alerts)} alerts · by {by} · ran_by {ran_by}")


def cmd_cleartaint(a, verb="cleartaint"):
    g = _gov(a.vault)
    nid = _find(g, a.note_id).id
    by, ran_by = _yes_check(g, a.by, verb, nid)
    n = g.clear_taint(nid, by, a.reason, ran_by=ran_by, answered_by="terminal")
    print(f"taint cleared on {n.id} — lineage trusted again · by {by} · ran_by {ran_by}")


def cmd_autonomy(a):
    from . import trust
    g = _gov(a.vault)
    card = trust.scorecard(g.vault, a.actor, as_of=a.as_of or None)
    if a.json:
        print(json.dumps(card, indent=2, sort_keys=True))
    else:
        print(trust.render_scorecard(card))


def cmd_trust(a):
    from . import trust
    g = _gov(a.vault)
    if a.sub == "record":
        e = trust.record(g.vault, a.actor, a.klass, a.kind, by=a.by,
                         reason=a.reason or "", ref=a.ref or "", when=a.when or "",
                         grant=a.grant or "")
        print(f"TRUST EVENT RECORDED: {e['ts']} · {e['actor']} · {e['class']} · {e['kind']} · by {e['by']}"
              + (f" · ref {e['ref']}" if e['ref'] else ""))
        if a.kind == "violation":
            print(f"  ⚠ {a.actor} is now FROZEN (L0) in {a.klass} until a keyholder records `reinstate`.")
        return
    if a.sub == "events":
        es = trust.events(g.vault, a.actor or None, a.klass or None)
        if not es:
            print("No trust events on record.")
            return
        for e in es:
            print(f"{e['ts']}  {e.get('subject',''):<16} {e.get('class',''):<14} {e.get('kind',''):<10} "
                  f"by {e.get('actor','')}" + (f"  [{e['ref']}]" if e.get("ref") else "")
                  + (f"  {e['detail']}" if e.get("detail") else ""))


def cmd_grant(a):
    from . import grants
    g = _gov(a.vault)
    rec = grants.issue(g.vault, a.grantee, a.classes.split(","), a.level, by=a.by,
                       scope=a.scope or "", conditions=a.condition or [], kind=a.kind,
                       ref=a.ref or "", expires=a.expires or "", reason=a.reason or "",
                       when=a.when or "")
    print(f"GRANT {rec['grant_id']} ISSUED: {rec['grantee']} → L{rec['level']} in "
          f"{', '.join(rec['classes'])} · {rec['kind']} · by {rec['grantor']}"
          + (f" · ref {rec['ref']}" if rec['ref'] else ""))
    print("  append-only → _ledger/trust_ledger.jsonl · effective = min(computed, granted)")


def cmd_revoke(a):
    from . import grants
    g = _gov(a.vault)
    r = grants.revoke(g.vault, a.grant_id, by=a.by, reason=a.reason, when=a.when or "")
    print(f"GRANT {r['grant_id']} REVOKED for {r['grantee']} by {r['by']}: {r['reason']}")


def cmd_grants(a):
    from . import grants
    g = _gov(a.vault)
    gs = grants.status(g.vault, as_of=a.as_of or None)
    if a.actor:
        gs = [x for x in gs if x["grantee"] == a.actor]
    if a.json:
        print(json.dumps(gs, indent=2, sort_keys=True))
    else:
        print(grants.render(gs))


def cmd_gates(a):
    from . import gates, trust
    g = _gov(a.vault)
    as_of = a.as_of or trust.now_iso()
    gm = gates.gate_map(g.vault, as_of)
    if a.json:
        print(json.dumps(gm, indent=2, sort_keys=True))
    else:
        print(gates.render(gm, as_of))


def cmd_ledger(a):
    g = _gov(a.vault)
    es = g.ledger.entries()
    if not es:
        print("Ledger empty.")
        return
    for e in es:
        print(f"{e['ts']}  {e['action_class']:16s} {e['verdict']:9s} by {e['actor']:12s} → {e['subject']}"
              + (f"  ({e['detail']})" if e.get("detail") else ""))
    rate, n = g.ledger.pass_rate("memory.promote")
    print(f"\nmemory.promote pass-rate: {rate:.0%} over {n} decision(s)")


STAGE_EXAMPLE = """example (a new vault has dev, ops and shared; ops holds notes, playbooks, clients, decisions, style):
  magnemo stage "Invoices go out on the 1st" \\
      --body "We bill every client on the first business day of the month." \\
      --partition ops --store notes --source "the founder, at the terminal"

it lands in _staging/ and waits; nothing is canon until: magnemo yes <id>
"""


def _one_line(e):
    """What a person reads when a verb fails: one line, never a traceback (MAGNEMO_DEBUG=1 shows the trace)."""
    if isinstance(e, FileNotFoundError):
        return f"no such file: {e.filename}" if e.filename else str(e)
    if isinstance(e, PermissionError):
        return f"not allowed to read or write: {e.filename}" if e.filename else str(e)
    if isinstance(e, EOFError):
        return "this needs a terminal to answer at; nothing was changed"
    if isinstance(e, KeyError):
        return f"not found: {e.args[0] if e.args else ''}".strip()
    msg = " ".join(str(e).split()) or type(e).__name__
    return msg if isinstance(e, (ValueError, OSError)) else f"{type(e).__name__}: {msg}"


def main():
    p = argparse.ArgumentParser(prog="magnemo")
    from . import __version__
    p.add_argument("--version", action="version", version=f"magnemo {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init");    s.add_argument("--name", default="", help="P-107: the name this vault goes by (magnemo vaults, --vault <name>)"); s.add_argument("--strict", action="store_true", help="P-108: keeps take a verified yes; an agent with no declared scope sees only the Charter"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_init)
    s = sub.add_parser("rewind", help="P-109: back to a save; nothing deleted (--undo reverses the last rewind)"); s.add_argument("save", nargs="?", default=""); s.add_argument("--undo", action="store_true"); s.add_argument("--by", default=""); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_rewind)
    s = sub.add_parser("mark", help="P-107: a milestone line in the ledger (a person's act)"); s.add_argument("name"); s.add_argument("--by", default=""); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_mark)
    s = sub.add_parser("index", help="P-107: render _index/INDEX.md, the map of the record by time"); s.add_argument("--scope", default="", help="one partition"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_index)
    s = sub.add_parser("vaults", help="P-107: every vault this computer knows, by name"); s.set_defaults(f=cmd_vaults)
    s = sub.add_parser("asof", help="P-107: what was canon on a date (read-only)"); s.add_argument("when", help="YYYY-MM-DD (the end of that local day) or a stamp"); s.add_argument("query", nargs="*", help="words the note must contain"); s.add_argument("--full", action="store_true", help="print each note's body as it stood"); s.set_defaults(f=cmd_asof, vault=DEF)
    s = sub.add_parser("day", help="P-113: every note of a day, in order, with its receipt (read-only)"); s.add_argument("day", nargs="?", default="today", help="YYYY-MM-DD, or today"); s.add_argument("--to", default="", help="a later day: the whole range"); s.add_argument("--scope", default="", help="one partition"); s.add_argument("--drawer", default="", choices=[""] + list(record.DRAWERS)); s.add_argument("--full", action="store_true", help="print each note's body"); s.set_defaults(f=cmd_day, vault=DEF)
    s = sub.add_parser("rules", help="P-113: the rules that keep for you (show · keep · start · off)"); s.add_argument("sub", nargs="?", default="show", choices=["show", "keep", "start", "off"]); s.add_argument("--by", default=""); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_rules)
    s = sub.add_parser("fold", help="P-107: one receipt note for a period, from the ledger (receipts/folds/)"); s.add_argument("period", nargs="?", default="daily", choices=["daily", "weekly", "monthly", "quarterly"]); s.add_argument("--for", dest="day", default="", help="a date (YYYY-MM-DD) inside the period to fold; default: today"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_fold)
    s = sub.add_parser("review");  s.add_argument("vault", nargs="?", default=DEF); s.add_argument("--batch", type=int, default=None, help="max notes this pass (default: config review.batch)"); s.set_defaults(f=cmd_review)
    s = sub.add_parser("flag");    s.add_argument("note_id"); s.add_argument("--by", required=True); s.add_argument("--reason", default=""); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_flag)
    s = sub.add_parser("rescore"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_rescore)
    s = sub.add_parser("handoff"); s.add_argument("--usage", type=float, default=None, help="context usage percent at the boundary"); s.add_argument("--trigger", choices=["wall", "planned", "compaction", "other"], default=None); s.add_argument("--cut", default="", help="what was cut at the boundary"); s.add_argument("--body-file", dest="body_file", default="", help="a file whose text becomes the handoff note body (the boardroom's REV BLOCK)"); s.add_argument("--by", default="operator"); s.add_argument("--when", default="", help="ISO timestamp override for recording a KNOWN historical boundary"); s.add_argument("--report", action="store_true", help="print all recorded handoffs as a table"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_handoff)
    s = sub.add_parser("bootpack"); s.add_argument("--scope", default=None, help="a partition this vault declares"); s.add_argument("--class", dest="cls", choices=["worker", "partner"], default="worker", help="worker (default) = the working read; partner = the fuller read: adds bootpack.partner_excerpts (e.g. the whole codex, the baton's roles section) and the codex relationship layer"); s.add_argument("--out", default=None, help="output path (default: <vault>/_index/BOOT_PACK.md)"); s.add_argument("--stdout", action="store_true", help="print the pack instead of writing the file"); s.add_argument("--actor", default="", help="booting actor: adds YOUR AUTONOMY (default: $MAGNEMO_AGENT)"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_bootpack)
    s = sub.add_parser("show");    s.add_argument("note_id"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_show)
    s = sub.add_parser("yes");     s.add_argument("fragment", nargs="?", default=""); s.add_argument("--all", action="store_true", help="promote the whole queue, one ledger entry per note"); s.add_argument("--by", default="", help="default: the first keyholder in trust.humans"); s.add_argument("--reason", default="", help="default: approved in chat"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_yes)
    s = sub.add_parser("no");      s.add_argument("fragment"); s.add_argument("--reason", required=True, help="rejections teach — required"); s.add_argument("--by", default="", help="default: the first keyholder in trust.humans"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_no)
    s = sub.add_parser("promote"); s.add_argument("note_id"); s.add_argument("--by", required=True); s.add_argument("--reason", default=""); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_promote)
    s = sub.add_parser("reject");  s.add_argument("note_id"); s.add_argument("--by", required=True); s.add_argument("--reason", required=True); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_reject)
    s = sub.add_parser("outcome"); s.add_argument("rid"); s.add_argument("verdict", choices=["approved","denied","failed"]); s.add_argument("--by", required=True); s.add_argument("--reason", default=""); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_outcome)
    s = sub.add_parser("cleartaint"); s.add_argument("note_id"); s.add_argument("--by", required=True); s.add_argument("--reason", required=True); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_cleartaint)
    s = sub.add_parser("clear", help="clear a note's taint after reading it (the keyholder's verb; ledgered) — cleartaint's short name"); s.add_argument("note_id", nargs="?", default=""); s.add_argument("--all-false", dest="all_false", action="store_true", help="P-102: clear every staged note whose flag was a quote or a mention, after one typed word; lists them first"); s.add_argument("--by", default="", help="default: the first keyholder in trust.humans"); s.add_argument("--reason", required=True); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_clear)
    s = sub.add_parser("receipts", help="P-104: the seats' reports, sheets, standups, watch notes and orders, filed and asking nothing (read-only)"); s.add_argument("--seat", default=""); s.add_argument("--limit", type=int, default=10); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_receipts)
    s = sub.add_parser("reclass", help="P-104: the keyholder's one word: waiting reports become receipts, false flags come off"); s.add_argument("--reports-to-receipts", dest="reports_to_receipts", action="store_true"); s.add_argument("--by", default=""); s.add_argument("--reason", required=True); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_reclass)
    s = sub.add_parser("flags", help="read-only: the staged notes Sentinel flagged, read again under the rules as they stand (FALSE or KEPT), with the matched line"); s.add_argument("--json", action="store_true"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_flags)
    s = sub.add_parser("autonomy"); s.add_argument("actor"); s.add_argument("--as-of", dest="as_of", default="", help="ISO timestamp to score at (default: now)"); s.add_argument("--json", action="store_true"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_autonomy)
    s = sub.add_parser("trust");   ts = s.add_subparsers(dest="sub", required=True)
    t = ts.add_parser("record");   t.add_argument("actor"); t.add_argument("klass", metavar="class", choices=["read","stage","merge-code","promote-canon","publish"]); t.add_argument("kind", choices=["success","verified","halt","failure","denied","surprise","violation","reinstate"]); t.add_argument("--by", required=True); t.add_argument("--reason", default=""); t.add_argument("--ref", default="", help="PR number, note id, commit, ..."); t.add_argument("--when", default="", help="ISO timestamp for a KNOWN historical event"); t.add_argument("--grant", default="", help="grant id acted under (consumes a one-time grant)"); t.add_argument("vault", nargs="?", default=DEF)
    t = ts.add_parser("events");   t.add_argument("--actor", default=""); t.add_argument("--class", dest="klass", default=""); t.add_argument("vault", nargs="?", default=DEF)
    s.set_defaults(f=cmd_trust)
    s = sub.add_parser("grant");   s.add_argument("grantee"); s.add_argument("--classes", required=True, help="comma-separated action classes"); s.add_argument("--level", type=int, required=True); s.add_argument("--by", required=True, help="keyholder (config trust.humans)"); s.add_argument("--scope", default=""); s.add_argument("--condition", action="append", help="repeatable"); s.add_argument("--kind", choices=["standing","one-time"], default="standing"); s.add_argument("--ref", default="", help="e.g. P-01"); s.add_argument("--expires", default=""); s.add_argument("--reason", default=""); s.add_argument("--when", default="", help="ISO timestamp for a KNOWN historical grant"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_grant)
    s = sub.add_parser("revoke");  s.add_argument("grant_id"); s.add_argument("--by", required=True); s.add_argument("--reason", required=True); s.add_argument("--when", default=""); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_revoke)
    s = sub.add_parser("grants");  s.add_argument("--actor", default=""); s.add_argument("--as-of", dest="as_of", default=""); s.add_argument("--json", action="store_true"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_grants)
    s = sub.add_parser("gates");   s.add_argument("--as-of", dest="as_of", default=""); s.add_argument("--json", action="store_true"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_gates)
    s = sub.add_parser("ledger");  s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_ledger)
    s = sub.add_parser("costs");   s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_costs)
    s = sub.add_parser("stage", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=STAGE_EXAMPLE);   s.add_argument("title"); s.add_argument("--body", default=None, help="note body (or --file, or pipe via stdin)"); s.add_argument("--file", default=None, help="read the body from this file"); s.add_argument("--partition", required=True, help="a partition this vault declares"); s.add_argument("--store", required=True, help="a store inside that partition (a wrong one is refused with the valid ones named)"); s.add_argument("--source", required=True, help="provenance: run id / audit id / where this came from (mandatory)"); s.add_argument("--author", default="", help="default: $MAGNEMO_AGENT, else 'founder'"); s.add_argument("--tags", default=""); s.add_argument("--impact", choices=["security", "money", "correctness", "process", "info"], default="info"); s.add_argument("--supersedes", default=""); s.add_argument("--taint", default="", help="REQUIRED labelling when content came from an untrusted source"); s.add_argument("--verb", default="", choices=[""] + list(record.VERBS), help="what happened"); s.add_argument("--when", default="", help="when it happened, if not now: YYYY-MM-DD or a stamp"); s.add_argument("--quote", default="", help="with --verb said: the exact words"); s.add_argument("--who", default="", help="whose words they are"); s.add_argument("--mark", default="", choices=["", "voltage"], help="a turning point worth keeping"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_stage)
    s = sub.add_parser("seat", help="who owns which drops at the inbox door (P-78)"); s.add_argument("name", nargs="?", default=""); s.add_argument("--owns", default="", help="comma-separated file-name globs, e.g. \"marketing-*\""); s.add_argument("--remove", action="store_true"); s.add_argument("--by", default="", help="default: the first keyholder in trust.humans"); s.add_argument("--reason", default=""); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_seat)
    s = sub.add_parser("inbox");   s.add_argument("--dir", default="", help="the drop folder (default: config inbox.dir)"); s.add_argument("--as", dest="tag", default=None, help="author tag: boardroom-session | founder | cc (default: $MAGNEMO_AGENT)"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_inbox)
    s = sub.add_parser("guard");   s.add_argument("--off", action="store_true", help="lower the wall (keyholder verb, ledgered)"); s.add_argument("--status", action="store_true"); s.add_argument("--reason", default=""); s.add_argument("--by", default=""); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_guard)
    s = sub.add_parser("restore"); s.add_argument("target", help="a render path (relative to the render root) or a note id"); s.add_argument("--to", default="latest", help="archived version (ts prefix or sha12); default latest"); s.add_argument("--versions", action="store_true", help="list archived versions"); s.add_argument("--by", default=""); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_restore)
    s = sub.add_parser("room");    rs_ = s.add_subparsers(dest="sub", required=True)
    for verb, extra in (("open", ("room", "--seats")), ("say", ("room", "body", "--class", "--to", "--reply-to", "--about")), ("connect", ("room", "seat")), ("separate", ("room", "seat", "--reason")), ("watch", ("room", "--follow")), ("close", ("room",)), ("replay", ("room",)), ("list", ())):
        r_ = rs_.add_parser(verb)
        for arg in extra:
            if arg == "--seats": r_.add_argument("--seats", required=True, help="comma list of agent seats; the keyholder seat is added if absent and can never be removed")
            elif arg == "--class": r_.add_argument("--class", dest="cls", choices=["report", "proposal", "question", "alert"], default="report")
            elif arg == "--to": r_.add_argument("--to", default="")
            elif arg == "--reply-to": r_.add_argument("--reply-to", dest="reply_to", default="", help="note id this replies to (taint is inherited)")
            elif arg == "--about": r_.add_argument("--about", default="", help="a staged note id this message proposes about")
            elif arg == "--reason": r_.add_argument("--reason", default="")
            elif arg == "--follow": r_.add_argument("--follow", action="store_true")
            else: r_.add_argument(arg)
        r_.add_argument("--by", default="", help="who is speaking/acting (default: $MAGNEMO_AGENT)"); r_.add_argument("vault", nargs="?", default=DEF)
    s.set_defaults(f=cmd_room)
    s = sub.add_parser("run");     s.add_argument("task", nargs="?", default=""); s.add_argument("--engine", choices=["claude", "codex", "gemini"], default="claude", help="claude = the Claude Agent SDK through your own login (the sanctioned door). codex/gemini: not wired yet"); s.add_argument("--schedule", default="", help="5-field cron: writes a RAIL.md row and installs a launchd (macOS) / cron job"); s.add_argument("--cap-turns", dest="cap_turns", type=int, default=None); s.add_argument("--cap-usd", dest="cap_usd", type=float, default=None); s.add_argument("--trigger", choices=["manual", "schedule"], default="manual"); s.add_argument("--card", action="store_true", help="the value receipt: runs this month · tokens · API list-price avoided"); s.add_argument("--unschedule", default="", help="remove a scheduled job by label"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_run)
    s = sub.add_parser("chest");   cs = s.add_subparsers(dest="sub", required=True)
    c = cs.add_parser("add");      c.add_argument("kind", choices=["git", "path"], help="git = a git remote you own · path = a folder you own"); c.add_argument("target"); c.add_argument("--branch", default="main"); c.add_argument("--label", default=""); c.add_argument("vault", nargs="?", default=DEF)
    c = cs.add_parser("status");   c.add_argument("vault", nargs="?", default=DEF)
    c = cs.add_parser("push");     c.add_argument("--reason", default="manual"); c.add_argument("--label", default=None, help="one destination only (default: all)"); c.add_argument("--no-sweep", dest="no_sweep", action="store_true", help="KEYHOLDER ONLY, per push, ledgered: skip the secret sweep"); c.add_argument("--by", default="", help="who is disabling the sweep"); c.add_argument("vault", nargs="?", default=DEF)
    c = cs.add_parser("remote", help="one remote's grant for notes with contact details (P-106 addendum C)"); c.add_argument("label"); c.add_argument("--contacts", action="store_true", help="grant it (the person, at their own terminal)"); c.add_argument("--no-contacts", dest="no_contacts", action="store_true", help="take the grant back: the next labelled push asks again"); c.add_argument("--by", default=""); c.add_argument("vault", nargs="?", default=DEF)
    c = cs.add_parser("tick");     c.add_argument("vault", nargs="?", default=DEF)
    s.set_defaults(f=cmd_chest)
    s = sub.add_parser("mount");   s.add_argument("--from", dest="src", default="", help="restore a vault from a copy (git URL or folder) into an EMPTY vault path first"); s.add_argument("--file", default=".mcp.json", help="MCP config to write (default: .mcp.json)"); s.add_argument("--agent", default="", help="agent name recorded on this mount (default: server default)"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_mount)
    s = sub.add_parser("door", help="P-105: your vault at an address you own, for a hosted agent (open, close, status, key)"); ds_ = s.add_subparsers(dest="sub", required=True)
    d_ = ds_.add_parser("open", help="open the door on 127.0.0.1 (a person's act)"); d_.add_argument("--port", type=int, default=None); d_.add_argument("--by", default=""); d_.add_argument("vault", nargs="?", default=DEF)
    d_ = ds_.add_parser("close", help="the kill switch: end the door and every key"); d_.add_argument("vault", nargs="?", default=DEF)
    d_ = ds_.add_parser("status"); d_.add_argument("vault", nargs="?", default=DEF)
    d_ = ds_.add_parser("key"); dk_ = d_.add_subparsers(dest="kverb", required=True)
    k_ = dk_.add_parser("new", help="a key for one client, shown once (a person's act)"); k_.add_argument("--for", dest="name", required=True); k_.add_argument("--scope", default="write", choices=["read", "write"], help="read: retrieve, bootpack and pending only; write (default): those and the tools that stage"); k_.add_argument("--partitions", default=None, help="comma-separated partitions (or scope aliases) the key reads and stages in; default: every partition (on a strict vault, the Charter only)"); k_.add_argument("--by", default=""); k_.add_argument("vault", nargs="?", default=DEF)
    k_ = dk_.add_parser("revoke"); k_.add_argument("name"); k_.add_argument("vault", nargs="?", default=DEF)
    k_ = dk_.add_parser("resume", help="let a suspended key in again (a person's act)"); k_.add_argument("name"); k_.add_argument("--by", default=""); k_.add_argument("vault", nargs="?", default=DEF)
    k_ = dk_.add_parser("list"); k_.add_argument("vault", nargs="?", default=DEF)
    s.set_defaults(f=cmd_door)
    s = sub.add_parser("serve", help="serve --http: the door (P-105)"); s.add_argument("--http", action="store_true"); s.add_argument("--port", type=int, default=None); s.add_argument("--by", default=""); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_serve)
    s = sub.add_parser("unmount"); s.add_argument("--file", default=".mcp.json", help="MCP config to take magnemo out of (default: .mcp.json)"); s.set_defaults(f=cmd_unmount)
    s = sub.add_parser("doctor");  s.add_argument("--mount", action="append", help="repeatable: a .mcp.json (or its folder) to validate"); s.add_argument("--reindex", action="store_true", help="P-113: throw the index away and build it again from the files"); s.add_argument("vault", nargs="?", default=DEF); s.set_defaults(f=cmd_doctor)

    # P-107 · NAMED VAULTS: `--vault <name>` on any verb resolves a name (or a path) to the vault.
    named = None
    if "--vault" in sys.argv[1:] or any(x.startswith("--vault=") for x in sys.argv[1:]):
        argv, rest, i = sys.argv[1:], [], 0
        while i < len(argv):
            x = argv[i]
            if x == "--vault" and i + 1 < len(argv):
                named, i = argv[i + 1], i + 2
                continue
            if x.startswith("--vault="):
                named, i = x.split("=", 1)[1], i + 1
                continue
            rest.append(x); i += 1
        from . import cabinet
        path = cabinet.resolve(named)
        if path is None:
            known = ", ".join(sorted(cabinet.known_vaults())) or "none yet"
            print(f"No vault named {named!r} (known: {known}). magnemo vaults lists them.")
            sys.exit(1)
        sys.argv[1:] = rest
        named = path
    # Python 3.11's argparse gives a trailing optional positional (the vault) away too early when flags sit
    # between it and the first positional: `magnemo promote ID --by NAME VAULT` came back "unrecognized
    # arguments". 3.12+ parses it; this keeps 3.11 honest: one leftover word is the vault.
    a, extra = p.parse_known_args()
    if extra:
        if len(extra) == 1 and not extra[0].startswith("-") and getattr(a, "vault", None) == DEF:
            a.vault = extra[0]
        else:
            p.error("unrecognized arguments: " + " ".join(extra))
    if named is not None and hasattr(a, "vault"):
        if a.vault != DEF and os.path.abspath(a.vault) != os.path.abspath(named):
            p.error(f"--vault names {named}, and the command names {a.vault}: give one")
        a.vault = named
    try:
        a.f(a)
    except KeyboardInterrupt:
        print(file=sys.stderr)
        sys.exit(130)
    except BrokenPipeError:
        sys.exit(0)
    except Exception as e:                         # P-39b: no traceback ever reaches a person
        if os.environ.get("MAGNEMO_DEBUG"):
            raise
        print(f"magnemo: {_one_line(e)}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
