"""magnemo.cabinet — P-107 THE CABINET: time is the index.

The record was always filing itself; the Cabinet lets a person see it by time. Every verb here reads the ledger or
writes a receipt; none changes what an agent can write (staging stays the only agent write) and none asks mid-work.

  THE STARTER CHARTER  `magnemo init` stages one note, `Charter`, in the Manual's words, with three lines to fill. It is
                       staged, never canon, and it says so: the boot pack reads "Charter: staged, not yet yours" until
                       the person keeps it. It is not one of the pile: `keep all` never keeps it, and the waiting count
                       never counts it. The person's own keep makes it theirs.
  THE FOLD             `magnemo fold daily|weekly|monthly|quarterly` writes one receipt note for the period, from the
                       ledger: kept, dropped, still waiting, handoffs, marks, trust events, one line per partition that
                       changed. Filed under `receipts/folds/`, local time. A handoff writes the daily fold itself when a
                       local day has passed since the last one.
  THE MARK             `magnemo mark "<name>"` writes a milestone line to the ledger: a person's act, through the yes
                       check. The boot pack and `pending` say "since <last mark>, <n> kept · <m> waiting".
  THE INDEX (#185)     `magnemo index` renders `_index/INDEX.md`: the vault's shape, the marks, the folds, the last
                       handoff, the open threads, and the record month by month. Regenerated on every fold.
  NAMED VAULTS         `magnemo vaults` lists the vaults this machine knows (~/.magnemo/vaults.json, written by init and
                       mount, never by an agent); `--vault <name>` on any verb resolves a name to its path.
  AS-OF                `magnemo asof <date> [query]` replays the ledger and prints what was canon at the end of that
                       local day. Read-only, the CLI only.

Periods are the local calendar of the computer the vault is on: a day, an ISO week (Monday to Sunday), a month, a
quarter. Stamps stay UTC in the files and the ledger; every line a person reads is local (desk.local).
"""
from __future__ import annotations
import datetime as _dt, hashlib, json, os, re, time
from .safewrite import put
from .vault import Vault, Note, now_iso
from .governance import TrustLedger
from .config import load_config
from . import desk

PERIODS = ("daily", "weekly", "monthly", "quarterly")
FOLD_CLASS = "cabinet.fold"
MARK_CLASS = "cabinet.mark"
RECONCILE_CLASS = "reconcile"       # P-113 · THE TRIGGERS: rule keeps and the day's digest, one line per trigger
REWIND_CLASS = "cabinet.rewind"     # P-109 · THE SAVE POINT: a rewind (verdict rewound) and its undo (verdict undone)
INDEX_FILE = "INDEX.md"
FOLDS_DIR = os.path.join("receipts", "folds")
AUTO_DAYS = 31                    # the most days one handoff folds after a gap
FIRST_DAYS = 7                    # with no daily fold on record yet, a handoff folds at most the last week

# ---------------------------------------------------------------- 1 · THE STARTER CHARTER
CHARTER_TITLE = "Charter"
CHARTER_BODY = (
    "Who your agent is. The first memory it ever reads, in your voice.\n"
    "\n"
    "- Who I am, and what I call you: \n"
    "- What this project is for: \n"
    "- How I want you to work: \n"
    "\n"
    "This Charter becomes yours when you say \u201ckeep the charter\u201d. Until then it is a draft your agent reads, never Memory.")
CHARTER_RULES = ("Some of the day's notes are kept under rules you can read: `magnemo rules` shows them, and `magnemo rules off` ends\n"
                 "them. Decisions wait for your yes.\n")
CHARTER_LINE = "Charter: staged, not yet yours — say “keep the charter”, or write your own"
CHARTER_ASK = ("Your Charter is a blank page: tell me who you are, what this project is for and how I should work, and I'll "
               "write it in your words. It is yours when you have read it and say “keep the charter”.")
CHARTER_READY = "Your Charter is written and waits for you: read it, and say “keep the charter” when it reads like you."
CHARTER_WITH = "Your Charter waits on its own: tell me who you are, what this is for and how I should work."
NEW_CHARTER_LINE = "A new Charter is staged, not yet yours — say “keep the charter” to make it yours, or keep the one you have"
INIT_LINE = "Your vault is made. One note waits for you: the Charter — who your agent is. Say “keep the charter” when it reads like you."


def _charter_tag(vault: Vault) -> str:
    return (load_config(vault.root).get("bootpack") or {}).get("charter_tag", "charter").strip().lower()


def _tags(n: Note) -> set:
    return {t.strip().lower() for t in (n.tags or "").split(",") if t.strip()}


def is_charter(vault: Vault, n: Note, tag: str | None = None) -> bool:
    """A Charter draft: tagged with the charter tag and titled Charter. A note about the Charter (a decision that names
    it, say) is an ordinary note and stays in the pile."""
    return (tag or _charter_tag(vault)) in _tags(n) and (n.title or "").strip().lower().startswith("charter")


def charter_blank(n: Note) -> bool:
    """The starter Charter with none of its three lines filled in: nobody's Charter yet."""
    asks = [ln.strip() for ln in CHARTER_BODY.splitlines() if ln.startswith("- ")]
    have = [ln.strip() for ln in (n.body or "").splitlines()]
    return all(a in have for a in asks)


def charters_waiting(vault: Vault) -> list:
    """Charter drafts staged and not yet kept (the starter, or one the agent wrote in the person's words)."""
    tag = _charter_tag(vault)
    return sorted((n for n in vault.staged() if n.status == "staged" and is_charter(vault, n, tag)),
                  key=lambda n: (n.written or "", n.id))


def charter_kept(vault: Vault) -> bool:
    tag = _charter_tag(vault)
    return any(tag in _tags(n) for n in vault.canonical())


def starter_body(vault: Vault) -> str:
    """The starter Charter. Where the starter rules are in force, its first lines say so."""
    from . import rules
    first, rest = CHARTER_BODY.split("\n", 1)
    return first + "\n" + (CHARTER_RULES if rules.in_force(vault) else "") + rest


def stage_starter_charter(vault: Vault):
    """Stage the starter Charter once: only when the vault has no Charter at all, kept or staged. Returns the note,
    or None when one is already there. Nothing is fabricated as canon: it is staged, and it says so."""
    if charter_kept(vault) or charters_waiting(vault):
        return None
    from .governance import Governance
    part, store = vault.default_target(("ops", "style")) if "ops" in vault.partitions else vault.default_target()
    return Governance(vault).agent_write(
        title=CHARTER_TITLE, body=starter_body(vault), partition=part, store=store, author="magnemo",
        source="magnemo init: the starter Charter", tags=_charter_tag(vault) + ",starter", impact="process")


# ---------------------------------------------------------------- 2 · THE FOLD
_MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                "November", "December")


def _local_epoch(d: _dt.date) -> float:
    return time.mktime((d.year, d.month, d.day, 0, 0, 0, 0, 0, -1))


def _today(now: float | None = None) -> _dt.date:
    return _dt.date.fromtimestamp(time.time() if now is None else now)


def period_of(period: str, day: _dt.date) -> dict:
    """The local calendar period that holds `day`: {id, label, start, end} (start and end as epochs; end exclusive)."""
    if period not in PERIODS:
        raise ValueError(f"unknown period: {period!r} (one of {', '.join(PERIODS)})")
    if period == "daily":
        a, b = day, day + _dt.timedelta(days=1)
        pid, label = f"daily-{day.isoformat()}", day.strftime("%a %b ") + str(day.day) + day.strftime(", %Y")
    elif period == "weekly":
        a = day - _dt.timedelta(days=day.weekday())
        b = a + _dt.timedelta(days=7)
        y, w, _ = day.isocalendar()
        last = b - _dt.timedelta(days=1)
        pid = f"weekly-{y}-W{w:02d}"
        label = f"the week of {a.strftime('%b')} {a.day} – {last.strftime('%b')} {last.day}, {last.year}"
    elif period == "monthly":
        a = day.replace(day=1)
        b = (a + _dt.timedelta(days=32)).replace(day=1)
        pid, label = f"monthly-{a.year}-{a.month:02d}", f"{_MONTH_NAMES[a.month - 1]} {a.year}"
    else:
        q = (day.month - 1) // 3 + 1
        a = _dt.date(day.year, 3 * q - 2, 1)
        b = _dt.date(day.year + (q == 4), 1 if q == 4 else 3 * q + 1, 1)
        pid = f"quarterly-{day.year}-Q{q}"
        label = f"Q{q} {day.year} ({_MONTH_NAMES[a.month - 1][:3]}–{_MONTH_NAMES[b.month - 2 if b.month > 1 else 11][:3]})"
    return {"id": pid, "label": label, "start": _local_epoch(a), "end": _local_epoch(b), "first": a,
            "last": b - _dt.timedelta(days=1)}


def _in(ts, start: float, end: float) -> bool:
    t = desk._epoch(ts)
    return t is not None and start <= t < end


def _title(vault: Vault, note_id: str) -> str:
    try:
        return vault.read(note_id).title
    except (FileNotFoundError, ValueError):
        return note_id


def _all_notes(vault: Vault) -> list:
    """Every note file the vault holds, wherever it lives (staging and every store), any status."""
    out = list(vault.staged())
    for p in vault.partitions:
        for _, d in vault.store_dirs(p):
            if not os.path.isdir(d):
                continue
            for f in sorted(os.listdir(d)):
                if f.endswith(".md") and f != "README.md":
                    try:
                        with open(os.path.join(d, f)) as fh:
                            out.append(Note.from_markdown(fh.read()))
                    except (ValueError, OSError):
                        continue
    return out


def waiting_at(vault: Vault, end: float, entries: list) -> tuple:
    """(waiting, held) as they stood at `end`: notes written before it that no keep or drop had answered by then.
    Handoff records, Sentinel's own notes, receipts and Charters are not the pile (desk.waiting's rule)."""
    decided = {}
    for e in entries:
        if e.get("action_class") == "memory.promote" and e.get("verdict") in ("approved", "rejected"):
            t = desk._epoch(e.get("ts"))
            if t is not None:
                decided.setdefault(e.get("subject"), t)
        elif e.get("action_class") == RECONCILE_CLASS and desk._epoch(e.get("ts")) is not None:
            for nid in e.get("folded") or []:
                decided.setdefault(nid, desk._epoch(e.get("ts")))
    ctag = _charter_tag(vault)
    w = h = 0
    seen = set()
    for n in _all_notes(vault):
        if n.id in seen:
            continue
        seen.add(n.id)
        t = desk._epoch(n.written)
        tags = _tags(n)
        if t is None or t >= end or n.author == "sentinel" or "handoff" in tags or is_charter(vault, n, ctag) or n.status == "receipt":
            continue
        d = decided.get(n.id)
        if d is not None and d < end:
            continue
        if n.status in ("canonical", "archived", "rejected") and d is None:
            continue                                  # answered before the ledger kept the answer (a seeded vault)
        if desk.is_held(n):
            h += 1
        else:
            w += 1
    return w, h


def _quote(titles: list, most: int = 12) -> str:
    shown = ", ".join(f"“{t}”" for t in titles[:most])
    return shown + (f", and {len(titles) - most} more" if len(titles) > most else "")


def gather(vault: Vault, period: str, day: _dt.date | None = None, now: float | None = None) -> dict:
    """What the ledger says about one period. Read-only."""
    now = time.time() if now is None else now
    P = period_of(period, day or _today(now))
    start, end = P["start"], P["end"]
    entries = TrustLedger(vault).entries()
    inside = [e for e in entries if _in(e.get("ts"), start, end)]
    kept = [e for e in inside if e.get("action_class") == "memory.promote" and e.get("verdict") == "approved"]
    dropped = [e for e in inside if e.get("action_class") == "memory.promote" and e.get("verdict") == "rejected"]
    marks = [e for e in inside if e.get("action_class") == MARK_CLASS]
    rws = [e for e in inside if e.get("action_class") == REWIND_CLASS]
    trust = [e for e in inside if e.get("action_class") == "trust.event"]
    folded = [i for e in inside if e.get("action_class") == RECONCILE_CLASS for i in e.get("folded") or []]
    from . import handoff as _handoff
    bounds = [e for e in _handoff.entries(vault) if _in(e.get("ts"), start, end)]
    complete = now >= end
    if complete:
        w, h = waiting_at(vault, end, entries)
    else:
        w, h = desk.counts(desk.waiting(vault))
    parts: dict = {}
    for e in kept + dropped:
        try:
            p = vault.read(e.get("subject")).partition
        except (FileNotFoundError, ValueError):
            p = "?"
        parts.setdefault(p, {"staged": 0, "kept": 0, "dropped": 0})["kept" if e in kept else "dropped"] += 1
    for n in _all_notes(vault):
        if n.author != "sentinel" and n.status != "receipt" and _in(n.written, start, end):
            parts.setdefault(n.partition, {"staged": 0, "kept": 0, "dropped": 0})["staged"] += 1
    kinds: dict = {}
    for e in trust:
        k = e.get("kind") or e.get("verdict") or "?"
        kinds[k] = kinds.get(k, 0) + 1
    return {"period": period, "id": P["id"], "label": P["label"], "start": start, "end": end, "complete": complete,
            "kept": [(e.get("subject"), _title(vault, e.get("subject")), e.get("verification", "")) for e in kept],
            "dropped": [(e.get("subject"), _title(vault, e.get("subject"))) for e in dropped],
            "folded": len(folded), "waiting": w, "held": h, "handoffs": bounds,
            "marks": [(e.get("subject"), e.get("ts")) for e in marks], "trust": kinds, "partitions": parts,
            "rewinds": [(e.get("verdict"), e.get("subject"), e.get("ts"), len(e.get("rewound") or [])) for e in rws]}


def _stamp(epoch: float) -> str:
    return desk.local(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch)))


def render(g: dict) -> str:
    """The fold's body, in plain words."""
    L = [f"The {g['period']} fold for {g['label']}, from the ledger. Local time.", ""]
    k = g["kept"]
    chat, rule = sum(1 for x in k if x[2] == "unverified"), sum(1 for x in k if x[2] == "by-rule")
    how = ", ".join(w for w in (f"{chat} by a yes in the chat" if chat else "", f"{rule} by your rules" if rule else "") if w)
    L.append(f"- Kept: {len(k)}" + (f" ({how})" if how else "")
             + (" — " + _quote([x[1] for x in k]) if k else ""))
    if g.get("folded"):
        L.append(f"- Folded into a day's digest: {g['folded']} (each one whole in the archive)")
    d = g["dropped"]
    L.append(f"- Dropped: {len(d)}" + (" — " + _quote([x[1] for x in d]) if d else ""))
    when = "at the end of the period" if g["complete"] else "now"
    L.append(f"- Still waiting {when}: {g['waiting']} waiting · {g['held']} held")
    hs = g["handoffs"]
    L.append(f"- Handoffs: {len(hs)}" + (" — " + ", ".join(
        f"{e.get('trigger', '?')} at {e.get('usage_pct', 0):g}% ({desk.local(e.get('ts'))})" for e in hs[:8])
        + (f", and {len(hs) - 8} more" if len(hs) > 8 else "") if hs else ""))
    ms = g["marks"]
    L.append(f"- Saves and marks: {len(ms)}" + (" — " + ", ".join(f"“{m}” ({desk.local(ts)})" for m, ts in ms) if ms else ""))
    rw = g.get("rewinds") or []                      # P-109: a rewind, and its undo, are on the record like any act
    if rw:
        L.append(f"- Rewinds: {len(rw)} — " + ", ".join(
            (f"back to “{m}”, {n} kept after it to the archive" if v == "rewound" else f"the rewind to “{m}” undone")
            + f" ({desk.local(ts)})" for v, m, ts, n in rw))
    tr = g["trust"]
    L.append(f"- Trust events: {sum(tr.values())}" + (" — " + " · ".join(f"{k} {v}" for k, v in sorted(tr.items())) if tr else ""))
    if g["partitions"]:
        L.append("")
        L.append("What changed, by partition:")
        for p in sorted(g["partitions"]):
            c = g["partitions"][p]
            L.append(f"- {p}: {c['staged']} staged · {c['kept']} kept · {c['dropped']} dropped")
    else:
        L.append("")
        L.append("No partition changed.")
    L.append("")
    L.append(f"Period: {_stamp(g['start'])} to {_stamp(g['end'])}"
             + ("" if g["complete"] else f" (not over yet; folded at {_stamp(time.time())})") + ".")
    return "\n".join(L)


def fold(vault: Vault, period: str = "daily", day: _dt.date | None = None, by: str = "terminal",
         now: float | None = None) -> dict:
    """Write the fold for one period as a receipt note under receipts/folds/, and one ledger line. Folding the same
    period again rewrites its note (the ledger keeps every fold line). Returns {path, id, gather}."""
    g = gather(vault, period, day, now)
    part, store = vault.default_target()
    n = Note(id=f"fold-{g['id']}", title=f"The {period} fold: {g['label']}", author="magnemo", written=now_iso(),
             source=f"magnemo fold {period}", status="receipt", partition=part, store=store,
             tags=f"fold,{period}", impact="process", body=render(g),
             extra={"period": g["id"], "complete": str(g["complete"]).lower()})
    d = os.path.join(vault.root, FOLDS_DIR)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"{g['id']}.md")
    if os.path.exists(path):                              # 0.7.2.3: not as the last fold left it (or a file of the person's): its bytes are kept
        with open(path, "rb") as f:
            was = f.read()
        if hashlib.sha256(was).hexdigest() not in {e.get("sha256") for e in folds(vault) if e.get("subject") == g["id"]}:
            from . import guard
            guard.archive_prior(vault.root, os.path.relpath(path, vault.root), was)
    wrote = put(path, n.to_markdown())
    summary = (f"{len(g['kept'])} kept · {len(g['dropped'])} dropped · {g['waiting']} waiting · {g['held']} held · "
               f"{len(g['handoffs'])} handoffs · {len(g['marks'])} marks")
    TrustLedger(vault).record(FOLD_CLASS, period, by, g["id"], summary, path=os.path.relpath(path, vault.root),
                              complete=g["complete"], sha256=hashlib.sha256(wrote).hexdigest())
    write_index(vault)                               # THE INDEX is regenerated on every fold
    return {"path": path, "id": g["id"], "gather": g}


def folds(vault: Vault) -> list:
    """Every fold line in the ledger, oldest first."""
    return [e for e in TrustLedger(vault).entries() if e.get("action_class") == FOLD_CLASS]


def _active_days(vault: Vault, entries: list) -> set:
    """The local days with something on the record: a ledger line that is not the Cabinet's own, or a handoff."""
    from . import handoff as _handoff
    out = set()
    for e in entries:
        if not str(e.get("action_class", "")).startswith("cabinet."):
            t = desk._epoch(e.get("ts"))
            if t is not None:
                out.add(_dt.date.fromtimestamp(t))
    for e in _handoff.entries(vault):
        t = desk._epoch(e.get("ts"))
        if t is not None:
            out.add(_dt.date.fromtimestamp(t))
    return out


def auto_daily(vault: Vault, now: float | None = None) -> list:
    """Called by a handoff: fold each finished local day with something on the record that has no finished fold yet.
    After a gap it folds at most AUTO_DAYS days; with no daily fold on record yet, at most the last FIRST_DAYS. Once
    per day: a day already folded after it ended is never folded again. Returns the period ids written."""
    now = time.time() if now is None else now
    today = _today(now)
    entries = TrustLedger(vault).entries()
    done = {e.get("subject") for e in entries
            if e.get("action_class") == FOLD_CLASS and e.get("verdict") == "daily" and e.get("complete")}
    folded_days = sorted(_dt.date.fromisoformat(s[len("daily-"):]) for s in done if s and s.startswith("daily-"))
    floor = (folded_days[-1] + _dt.timedelta(days=1)) if folded_days else today - _dt.timedelta(days=FIRST_DAYS)
    floor = max(floor, today - _dt.timedelta(days=AUTO_DAYS))
    days = sorted(d for d in _active_days(vault, entries) if floor <= d < today and f"daily-{d.isoformat()}" not in done)
    out = []
    for d in days:
        out.append(fold(vault, "daily", d, by="handoff", now=now)["id"])
    return out


# ---------------------------------------------------------------- 3 · THE MARK
def mark(vault: Vault, name: str, by: str, ran_by: str = "terminal", answered_by: str = "terminal") -> dict:
    """Write one milestone line. A mark at the terminal has passed the yes check (verified); a save from the chat
    (P-109, the agent's `save`) carries the person's yes, ledgered as chat-text · unverified."""
    name = " ".join((name or "").split())
    if not name:
        raise ValueError("a mark needs a name: magnemo mark \"<name>\"")
    if len(name) > 120:
        raise ValueError("a mark's name is one short line (120 characters at most)")
    from .governance import grade
    door, verification = grade(answered_by)
    TrustLedger(vault).record(MARK_CLASS, "marked", by, name, "", ran_by=ran_by, answered_by=answered_by, door=door,
                              verification=verification)
    return last_mark(vault)


def marks(vault: Vault, entries: list | None = None) -> list:
    return [e for e in (TrustLedger(vault).entries() if entries is None else entries) if e.get("action_class") == MARK_CLASS]


def last_mark(vault: Vault, entries: list | None = None):
    ms = marks(vault, entries)
    return ms[-1] if ms else None


def since_line(vault: Vault, entries: list | None = None, waiting: tuple | None = None) -> str:
    """'Since "<last mark>" (<when>): <n> kept · <m> waiting', or '' when there is no mark yet."""
    entries = TrustLedger(vault).entries() if entries is None else entries
    at = max((i for i, e in enumerate(entries) if e.get("action_class") == MARK_CLASS), default=None)
    if at is None:
        return ""
    m = entries[at]
    kept = sum(1 for e in entries[at + 1:] if e.get("action_class") == "memory.promote" and e.get("verdict") == "approved")   # the ledger's order: append-only
    w = (waiting if waiting is not None else desk.counts(desk.waiting(vault)))[0]
    return f"Since “{m.get('subject')}” ({desk.local(m.get('ts'))}): {kept} kept · {w} waiting"


# ---------------------------------------------------------------- 4 · THE INDEX (#185)
def _month(ts) -> str:
    t = desk._epoch(ts)
    return time.strftime("%Y-%m", time.localtime(t)) if t is not None else ""


def _month_label(ym: str) -> str:
    y, m = ym.split("-")
    return f"{_MONTH_NAMES[int(m) - 1]} {y}"


def _dated(ts) -> str:
    """'Oct 29, 2026, 9:12 PM −07:00': desk.local with the year."""
    t = desk._epoch(ts)
    if t is None:
        return str(ts)
    lt = time.localtime(t)
    head, _, rest = desk.local(ts).partition(", ")
    return f"{head}, {lt.tm_year}, {rest}"


def render_index(vault: Vault, scope: str | None = None, per_month: int = 15) -> str:
    """The map of the record by time. A pure function of the vault's files and ledger (no clock): its as-of is the
    ledger's own time, the stamp of the newest line."""
    if scope is not None and scope not in vault.partitions:
        raise ValueError(f"unknown scope partition: {scope} (this vault declares: {', '.join(vault.partitions)})")
    entries = TrustLedger(vault).entries()
    from . import handoff as _handoff
    bounds = _handoff.entries(vault)
    stamps = [e.get("ts") for e in entries] + [e.get("ts") for e in bounds]
    stamps = [x for x in stamps if desk._epoch(x) is not None]
    as_of = max(stamps, key=desk._epoch) if stamps else None
    notes = {}
    for n in _all_notes(vault):
        if scope is None or n.partition == scope:
            notes.setdefault(n.id, n)
    ctag = _charter_tag(vault)
    L = ["# INDEX — the map of the record, by time", ""]
    L.append(f"As of {_dated(as_of) if as_of else 'no ledger line yet'} (the ledger's time) · scope: {scope or 'all'}. "
             "Regenerated by `magnemo index` and on every fold. A map, not the record: the notes and `_ledger/` are.")
    L.append("")
    L.append("Kept: Memory, a person said yes · waiting: staged, nobody has answered · held: Sentinel holds it · dropped: a "
             "person said no · receipts: reports filed, asking nothing · a fold: one period's summary · a mark: a "
             "milestone a person set.")
    L.append("")
    # -- the shape
    L.append("## The shape")
    L.append("")
    L.append("| partition | kept | waiting | held | dropped | archived | receipts |")
    L.append("|---|---|---|---|---|---|---|")
    waiting_ids = {n.id for n in desk.waiting(vault, scope)}
    for p in ([scope] if scope else list(vault.partitions)):
        ns = [n for n in notes.values() if n.partition == p]
        c = {"canonical": 0, "rejected": 0, "archived": 0, "receipt": 0}
        for n in ns:
            if n.status in c:
                c[n.status] += 1
        w = sum(1 for n in ns if n.id in waiting_ids and not desk.is_held(n))
        h = sum(1 for n in ns if n.id in waiting_ids and desk.is_held(n))
        L.append(f"| {p} | {c['canonical']} | {w} | {h} | {c['rejected']} | {c['archived']} | {c['receipt']} |")
    L.append("")
    ch = [n for n in notes.values() if n.status == "canonical" and ctag in _tags(n)]
    if ch:
        c0 = sorted(ch, key=lambda n: n.id)[0]
        L.append(f"Charter: kept — *{c0.title}* (`{c0.partition}/{c0.store}/{c0.id}.md`)")
        if charters_waiting(vault):
            L.append(f"{NEW_CHARTER_LINE}.")
    elif charters_waiting(vault):
        L.append(f"{CHARTER_LINE}.")
    else:
        L.append("Charter: none yet.")
    L.append("")
    # -- marks
    ms = marks(vault, entries)
    L.append(f"## Marks ({len(ms)})")
    L.append("")
    if not ms:
        L.append("*(no mark yet: `magnemo mark \"<name>\"` at your terminal sets one)*")
    for i, m in enumerate(ms, 1):
        L.append(f"{i}. {desk.local(m.get('ts'))} — “{m.get('subject')}” (by {m.get('actor')})")
    since = since_line(vault, entries)
    if since:
        L.append("")
        L.append(since)
    L.append("")
    # -- folds
    fl = {}
    for e in entries:
        if e.get("action_class") == FOLD_CLASS:
            fl[e.get("subject")] = e                  # the newest fold of each period
    L.append(f"## Folds ({len(fl)})")
    L.append("")
    if not fl:
        L.append("*(no fold yet: `magnemo fold weekly`, or a handoff after a day has passed)*")
        L.append("")
    for period in reversed(PERIODS):
        rows = sorted((e for e in fl.values() if e.get("verdict") == period), key=lambda e: e.get("subject"), reverse=True)
        if not rows:
            continue
        L.append(f"### {period}")
        shown = rows if period != "daily" else rows[:14]
        for e in shown:
            rel = os.path.relpath(os.path.join(vault.root, e.get("path", "")), os.path.join(vault.root, "_index"))
            L.append(f"- [{e.get('subject')}]({rel}) — {e.get('detail', '')}" + ("" if e.get("complete") else " (folded before the period ended)"))
        if len(rows) > len(shown):
            L.append(f"- and {len(rows) - len(shown)} earlier daily folds")
        L.append("")
    if fl:
        L.pop() if L[-1] == "" else None
        L.append("")
    # -- last handoff
    L.append("## Last handoff")
    L.append("")
    if bounds:
        e = bounds[-1]
        L.append(f"- {desk.local(e.get('ts'))} · {e.get('trigger', '?')} at {e.get('usage_pct', 0):g}% · by {e.get('actor', '?')}"
                 + (f" · cut: {e.get('cut')}" if e.get("cut") else ""))
        if e.get("note_id"):
            L.append(f"- its note: `_staging/{e['note_id']}.md`")
        L.append(f"- handoffs on record: {len(bounds)}")
    else:
        L.append("*(no handoff yet)*")
    L.append("")
    # -- open threads
    open_tag = (load_config(vault.root).get("bootpack") or {}).get("open_tag", "open").strip().lower()
    threads = sorted((n for n in notes.values() if n.status in ("canonical", "staged") and open_tag in _tags(n)), key=lambda n: n.id)
    L.append(f"## Open threads ({len(threads)})")
    L.append("")
    for n in threads:
        L.append(f"- {n.title} ({n.status}, `{n.partition}/{n.store}`, `{n.id}`)")
    if not threads:
        L.append("*(none)*")
    L.append("")
    # -- month by month
    L.append("## Month by month")
    L.append("")
    months: dict = {}
    def row(ym):
        return months.setdefault(ym, {"staged": 0, "kept": [], "dropped": 0, "handoffs": 0, "marks": [], "filed": [],
                                      "waiting": []})
    for n in sorted(notes.values(), key=lambda n: (n.written or "", n.id), reverse=True):   # newest first
        ym = _month(n.written)
        if not ym or n.author == "sentinel":
            continue
        if n.status == "receipt":
            row(ym)["filed"].append(n.title)
            continue
        row(ym)["staged"] += 1
        if n.id in waiting_ids:
            row(ym)["waiting"].append(n.title)
    seen_kept = set()
    for e in entries:
        ym = _month(e.get("ts"))
        if not ym:
            continue
        if e.get("action_class") == "memory.promote" and e.get("verdict") == "approved" and e.get("subject") in notes:
            if e.get("subject") not in seen_kept:
                seen_kept.add(e.get("subject"))
                row(ym)["kept"].append(notes[e["subject"]].title)
        elif e.get("action_class") == "memory.promote" and e.get("verdict") == "rejected" and e.get("subject") in notes:
            row(ym)["dropped"] += 1
        elif e.get("action_class") == MARK_CLASS:
            row(ym)["marks"].append(e.get("subject"))
        elif e.get("action_class") == REWIND_CLASS:
            row(ym).setdefault("rewinds", []).append(("back to " if e.get("verdict") == "rewound" else "undone: ")
                                                     + "\u201c%s\u201d" % e.get("subject"))
    for n in notes.values():                          # kept before the ledger kept the yes (a seeded vault): its review date
        if n.status in ("canonical", "archived") and n.id not in seen_kept and not n.extra.get("folded_into") and _month(n.reviewed_at or n.written):
            row(_month(n.reviewed_at or n.written))["kept"].append(n.title)
    for e in bounds:
        if _month(e.get("ts")):
            row(_month(e.get("ts")))["handoffs"] += 1
    if not months:
        L.append("*(nothing on the record yet)*")
    for ym in sorted(months, reverse=True):
        r = months[ym]
        L.append(f"### {_month_label(ym)}")
        L.append(f"{r['staged']} notes staged, {len(r['waiting'])} of them still waiting · {len(r['filed'])} receipts filed "
                 f"besides · kept this month: {len(r['kept'])} · dropped this month: {r['dropped']} · {r['handoffs']} handoffs"
                 + (" · saves: " + ", ".join(f"\u201c{m}\u201d" for m in r["marks"]) if r["marks"] else "")
                 + (" · rewinds: " + ", ".join(r["rewinds"]) if r.get("rewinds") else ""))
        if r["kept"]:
            L.append("- Kept: " + _quote(r["kept"], per_month))
        if r["filed"]:
            L.append("- Filed (receipts, newest first): " + _quote(r["filed"], 8))
        if r["waiting"]:
            L.append(f"- Still waiting from this month ({len(r['waiting'])}, newest first): " + _quote(r["waiting"], 8))
        L.append("")
    return "\n".join(L).rstrip() + "\n"


def write_index(vault: Vault, scope: str | None = None) -> str:
    path = os.path.join(vault.root, "_index", INDEX_FILE if scope is None else f"INDEX-{scope}.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    put(path, render_index(vault, scope))
    return path


def index_as_of(vault: Vault):
    """The as-of date the vault's INDEX.md says, as a person reads it ('Oct 29, 2026'), or None when there is none."""
    path = os.path.join(vault.root, "_index", INDEX_FILE)
    try:
        with open(path) as f:
            head = f.read(600)
    except OSError:
        return None
    m = re.search(r"^As of ([A-Z][a-z]{2} \d{1,2}, \d{4})\b", head, re.M)
    return m.group(1) if m else None


# ---------------------------------------------------------------- 5 · NAMED VAULTS
def registry_path() -> str:
    from .config import env
    return env("VAULTS_FILE", "") or os.path.join(os.path.expanduser("~"), ".magnemo", "vaults.json")


def known_vaults() -> dict:
    """{name: {"path": ..., "added": ...}} from the machine's registry. Missing or unreadable: none."""
    try:
        with open(registry_path()) as f:
            d = json.load(f)
        return {k: v for k, v in (d.get("vaults") or {}).items() if isinstance(v, dict) and v.get("path")}
    except (OSError, ValueError, AttributeError):
        return {}


def _name_for(path: str) -> str:
    p = os.path.abspath(path)
    base = os.path.basename(p)
    parent = os.path.basename(os.path.dirname(p))
    raw = parent if base in ("vault", ".vault", "memory") and parent else base
    return re.sub(r"[^a-z0-9._-]+", "-", raw.lower()).strip("-") or "vault"


def _scratch(path: str) -> bool:
    """A vault in the system's temporary folders: a drill's or a test's, never a person's project."""
    import tempfile
    real = os.path.realpath(path)
    roots = {os.path.realpath(tempfile.gettempdir()), os.path.realpath("/tmp"), "/private/var/folders", "/var/folders"}
    return any(real == r or real.startswith(r.rstrip(os.sep) + os.sep) for r in roots)


def register(vault_path: str, name: str = "") -> str:
    """Record a vault under a name (init and mount; never an agent's tool). The same path keeps its name; a taken name
    gets a number. Returns the name, or "" for a vault in the temporary folders when no registry file is named
    (MAGNEMO_VAULTS_FILE): a drill's vault never lands in the person's own list."""
    from .config import env
    path = os.path.abspath(vault_path)
    if not env("VAULTS_FILE", "") and _scratch(path):
        return ""
    vs = known_vaults()
    for k, v in vs.items():
        if os.path.abspath(v["path"]) == path and (not name or name == k):
            return k
    want = re.sub(r"[^A-Za-z0-9._-]+", "-", name.strip()).strip("-") if name else _name_for(path)
    if not want:
        raise ValueError("a vault's name is letters, digits, dot, dash or underscore")
    if name and want in vs and os.path.abspath(vs[want]["path"]) != path:
        raise ValueError(f"the name {want!r} is taken by {vs[want]['path']}")
    pick, i = want, 2
    while pick in vs and os.path.abspath(vs[pick]["path"]) != path:
        pick, i = f"{want}-{i}", i + 1
    vs = {k: v for k, v in vs.items() if os.path.abspath(v["path"]) != path}
    vs[pick] = {"path": path, "added": now_iso()}
    rp = registry_path()
    os.makedirs(os.path.dirname(rp), exist_ok=True)
    if os.path.isfile(rp) and os.path.getsize(rp):       # 0.7.2.3: a list that does not read (one stray comma) is kept beside the new one
        with open(rp, "rb") as f:
            was = f.read()
        try:
            json.loads(was)
        except ValueError:
            put(rp + ".unread-" + hashlib.sha256(was).hexdigest()[:8], was)
    put(rp, json.dumps({"vaults": dict(sorted(vs.items()))}, indent=1))
    return pick


def resolve(name_or_path: str) -> str | None:
    """A registered name → its path; an existing vault folder → itself; else None."""
    vs = known_vaults()
    if name_or_path in vs:
        return vs[name_or_path]["path"]
    if Vault(name_or_path).exists():
        return os.path.abspath(name_or_path)
    return None


def listing() -> list:
    """Every known vault, with what its own ledger says: [{name, path, here, last_fold, last_mark}]."""
    out = []
    for k, v in sorted(known_vaults().items()):
        row = {"name": k, "path": v["path"], "here": Vault(v["path"]).exists(), "last_fold": None, "last_mark": None}
        if row["here"]:
            es = TrustLedger(Vault(v["path"])).entries()
            f = [e for e in es if e.get("action_class") == FOLD_CLASS]
            m = [e for e in es if e.get("action_class") == MARK_CLASS]
            row["last_fold"] = f[-1] if f else None
            row["last_mark"] = m[-1] if m else None
        out.append(row)
    return out


# ---------------------------------------------------------------- 6 · AS-OF
def parse_moment(text: str) -> float:
    """'2026-10-20' → the end of that local day; a full stamp ('2026-10-20T15:00:00Z', or local without Z) → itself."""
    t = (text or "").strip()
    try:
        d = _dt.date.fromisoformat(t)
        return _local_epoch(d + _dt.timedelta(days=1)) - 1
    except ValueError:
        pass
    if t.endswith("Z"):
        e = desk._epoch(t)
        if e is not None:
            return e
    try:
        return time.mktime(time.strptime(t[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        raise ValueError(f"asof takes a date (YYYY-MM-DD) or a stamp (YYYY-MM-DDTHH:MM:SS[Z]), not {text!r}")


_APPENDED = re.compile(r"^> .* on (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)\b")


def body_as_of(body: str, at: float) -> str:
    """A note's body with the lines appended after `at` taken off (a superseded-by or a cleared-taint line)."""
    keep = []
    for ln in body.splitlines():
        m = _APPENDED.match(ln)
        if m and (desk._epoch(m.group(1)) or 0) > at:
            continue
        keep.append(ln)
    return "\n".join(keep).rstrip()


def canon_at(vault: Vault, at: float, upto: int | None = None) -> list:
    """What was canon at `at`, replayed from the ledger: [(note, kept_ts, by)], oldest keep first. A keep counts from
    its ledger line; a note kept before the ledger kept the yes counts from its review stamp. A note leaves canon when
    a note that supersedes it is kept. `upto` (P-109, a save): only the ledger's lines up to that one count — the
    ledger's order, which a clock's second cannot split."""
    entries = TrustLedger(vault).entries()
    ledgered = {e.get("subject") for e in entries if e.get("action_class") == "memory.promote"}   # every keep, ever
    if upto is not None:
        entries = entries[:upto + 1]
    notes = {}
    for n in _all_notes(vault):
        notes.setdefault(n.id, n)
    kept = {}
    for e in entries:
        if e.get("action_class") == "memory.promote" and e.get("verdict") == "approved":
            t = desk._epoch(e.get("ts"))
            if t is not None and t <= at and e.get("subject") in notes:
                kept.setdefault(e["subject"], (t, e.get("ts"), e.get("actor", "")))
        elif e.get("action_class") == RECONCILE_CLASS:    # P-113: folded into its day's digest, whole behind it
            t = desk._epoch(e.get("ts"))
            for nid in e.get("folded") or []:
                if t is not None and t <= at and nid in notes:
                    kept[nid] = (t, e.get("ts"), "by-rule:digest")
    for e in TrustLedger(vault).entries():
        if e.get("action_class") == RECONCILE_CLASS:
            ledgered |= set(e.get("folded") or [])
    for n in notes.values():
        if n.status in ("canonical", "archived") and n.id not in ledgered:
            ts = n.reviewed_at or n.written
            t = desk._epoch(ts)
            if t is not None and t <= at:
                kept.setdefault(n.id, (t, ts, n.reviewed_by or "?"))
    gone = set()
    for nid, (t, _, _) in kept.items():
        sup = notes[nid].supersedes
        if sup and sup in kept and kept[sup][0] <= t:
            gone.add(sup)
    rewinds = {}                                      # P-109: a rewind takes notes out of canon; its undo puts them back
    for e in entries:
        if e.get("action_class") != REWIND_CLASS or (desk._epoch(e.get("ts")) or 0) > at:
            continue
        if e.get("verdict") == "rewound":
            rewinds[e.get("rid")] = e
            gone |= set(e.get("rewound") or []) | set(e.get("unfolded") or [])
            gone -= set(e.get("restored") or [])
        elif e.get("verdict") == "undone" and e.get("rid") in rewinds:
            r = rewinds[e["rid"]]
            gone -= set(r.get("rewound") or []) | set(r.get("unfolded") or [])
            gone |= set(r.get("restored") or [])
    for e in entries:                                 # P-113 §3: a rule's keep the person struck
        if e.get("action_class") == "memory.strike" and (desk._epoch(e.get("ts")) or 0) <= at:
            gone.add(e.get("subject"))
    out = [(notes[i], ts, by) for i, (t, ts, by) in kept.items() if i not in gone]
    return sorted(out, key=lambda x: (desk._epoch(x[1]) or 0, x[0].id))


def asof(vault: Vault, when: str, query: str = "") -> dict:
    at = parse_moment(when)
    rows = canon_at(vault, at)
    words = [w.lower() for w in (query or "").split() if w.strip()]
    if words:
        rows = [r for r in rows if all(w in (r[0].title + " " + r[0].body).lower() for w in words)]
    return {"at": at, "rows": rows}


# ---------------------------------------------------------------- P-109 · THE SAVE POINT
# A save is a mark. A rewind is a supersession back to a save. Recall by date is as-of, handed to the agent. Nothing
# is deleted on any path; every rewind is itself undoable (rewind --undo).
SAVE_LINE_MOST = 5
TEACH_LINE = "Ask me about any day or any save: I can read the record as it stood then."
REWIND_ARCHIVE = os.path.join("_index", "archive", "rewind")


def saves(vault: Vault, entries: list | None = None) -> list:
    """Every save (a mark), newest first."""
    return list(reversed(marks(vault, entries)))


def find_save(vault: Vault, name: str, entries: list | None = None):
    want = " ".join((name or "").split()).lower()
    return next((m for m in saves(vault, entries) if (m.get("subject") or "").lower() == want), None)


def saves_line(vault: Vault, entries: list | None = None, most: int = SAVE_LINE_MOST) -> str:
    """'Saves: before the migration (Nov 1, 5:10 PM) · first cut (Oct 29)…', newest first; '' with no save."""
    ss = saves(vault, entries)
    if not ss:
        return ""
    def when(m, i):
        t = desk._epoch(m.get("ts"))
        if t is None:
            return ""
        lt = time.localtime(t)
        day = "%s %d" % (desk._MONTHS[lt.tm_mon - 1], lt.tm_mday)
        return day + (", %d:%02d %s" % (lt.tm_hour % 12 or 12, lt.tm_min, "AM" if lt.tm_hour < 12 else "PM") if i == 0 else "")
    shown = ["%s (%s)" % (m.get("subject"), when(m, i)) for i, m in enumerate(ss[:most])]
    return "Saves: " + " · ".join(shown) + ("…" if len(ss) > most else "")


def save_index(vault: Vault, text: str, entries: list | None = None):
    """The ledger line a save's name stands for (its index), or None when the text names no save."""
    entries = TrustLedger(vault).entries() if entries is None else entries
    m = find_save(vault, text, entries)
    return None if m is None else next(i for i, e in enumerate(entries) if e is m)


def moment(vault: Vault, text: str, start: bool = False) -> float:
    """A save's name → its moment; a date → the end of that local day (start=True: its first second); a stamp → itself."""
    m = find_save(vault, text)
    if m is not None:
        return desk._epoch(m.get("ts"))
    t = (text or "").strip()
    if start:
        try:
            return _local_epoch(_dt.date.fromisoformat(t))
        except ValueError:
            pass
    return parse_moment(t)


def record_at(vault: Vault, asof: str = "", since: str = "", query: str = "") -> list:
    """P-109 · RECALL BY DATE: Memory as it stood at `asof` (a date or a save; default now), only what was written or
    kept from `since` on (a date or a save). [(note, kept_ts, body_as_of)], newest first. Read-only."""
    entries = TrustLedger(vault).entries()
    at = moment(vault, asof) if (asof or "").strip() else time.time()
    upto = save_index(vault, asof, entries) if (asof or "").strip() else None
    rows = canon_at(vault, at, upto=upto)
    if (since or "").strip():
        i = save_index(vault, since, entries)
        if i is not None:                             # a save: what was kept after its line, in the ledger's order
            later = {e.get("subject") for e in entries[i + 1:] if e.get("action_class") == "memory.promote"}
            later |= {x for e in entries[i + 1:] if e.get("action_class") == RECONCILE_CLASS for x in e.get("folded") or []}
            rows = [r for r in rows if r[0].id in later]
        else:
            frm = moment(vault, since, start=True)
            rows = [r for r in rows if max(desk._epoch(r[0].written) or 0, desk._epoch(r[1]) or 0) >= frm]
    words = [w.lower() for w in re.findall(r"\w+", query or "") if len(w) > 2]
    out = [(n, ts, body_as_of(digest_as_of(vault, n, at, entries, upto) if n.id.startswith("digest-") else n.body, at)) for n, ts, _ in rows]
    if words:
        scored = [(sum((n.title + " " + b).lower().count(w) for w in words), n, ts, b) for n, ts, b in out]
        out = [(n, ts, b) for sc, n, ts, b in sorted(scored, key=lambda x: -x[0]) if sc > 0] or out
    else:
        out.sort(key=lambda x: -(desk._epoch(x[1]) or 0))
    return out


def digest_as_of(vault: Vault, n: Note, at: float, entries: list, upto: int | None = None) -> str:
    """A day's digest grows at each trigger; its body at a moment is the bytes the next trigger set aside."""
    for i, e in enumerate(entries):
        if e.get("action_class") != RECONCILE_CLASS or ((i <= upto) if upto is not None else (desk._epoch(e.get("ts")) or 0) <= at):
            continue
        for d in e.get("digests") or []:
            if d.get("id") == n.id and d.get("prior"):
                try:
                    with open(os.path.join(vault.root, d["prior"]), encoding="utf-8") as f:
                        return Note.from_markdown(f.read()).body
                except (OSError, ValueError):
                    return n.body
    return n.body


def _copy_bytes(vault: Vault, rid: str, note_id: str) -> str:
    """Every byte kept: the note's file as it is, copied under _index/archive/rewind/<rid>/ before anything changes."""
    src = vault.find(note_id)
    rel = os.path.relpath(src, vault.root)
    dst = os.path.join(vault.root, REWIND_ARCHIVE, rid, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(src, "rb") as f:
        put(dst, f.read())
    return os.path.relpath(dst, vault.root)


def _put_back(vault: Vault, rid: str, rel: str) -> None:
    """The exact bytes a rewind kept, back where they were."""
    from . import guard
    src = os.path.join(vault.root, REWIND_ARCHIVE, rid, rel)
    dst = os.path.join(vault.root, rel)
    with open(src, "rb") as f:
        data = f.read()
    _keep_undone(vault, rid, dst, data)
    with guard.writable(vault.root, dst):
        put(dst, data)


def _archive_once(vault: Vault, path: str, was: bytes) -> None:
    """These bytes of a file into _index/archive/, unless they are there already."""
    from . import guard
    rel = os.path.relpath(path, vault.root).replace(os.sep, "/")
    d = os.path.join(vault.root, guard.ARCHIVE_REL, rel)
    for name in os.listdir(d) if os.path.isdir(d) else []:
        if name.endswith("-" + hashlib.sha256(was).hexdigest()[:12]):      # a finished copy, by its own name: never a half-made one
            try:
                with open(os.path.join(d, name), "rb") as f:
                    if f.read() == was:
                        return
            except OSError:                           # one that can't be read is no copy to count on
                pass
    guard.archive_prior(vault.root, rel, was)


def _keep_undone(vault: Vault, rid: str, path: str, data: bytes | None = None) -> None:
    """0.7.2.3: what an undo is about to replace, kept beside the rewind's own bytes (a hand may have changed it since). 0.7.2.5:
    an undo that is asked for again leaves that copy as it is. `data`: what is about to be written there."""
    if os.path.isfile(path):
        with open(path, "rb") as f:
            was = f.read()
        dst = os.path.join(vault.root, REWIND_ARCHIVE, rid, "before-undo", os.path.relpath(path, vault.root))
        if os.path.exists(dst):
            with open(dst, "rb") as f:
                if was not in (f.read(), data):
                    _archive_once(vault, path, was)
            return
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        put(dst, was)


def _set(vault: Vault, n: Note, status: str, line: str) -> None:
    n.status = status
    n.body = n.body.rstrip() + "\n\n" + line
    vault._place_canonical(n)


def _keep_draft(vault: Vault, n: Note) -> None:
    """0.7.2.5: a rewind that was cut off left this draft, and a person may have written in it since: its bytes are kept in
    _index/archive/ when they are not the ones the rewind is about to write there."""
    p = os.path.join(vault.root, "_staging", n.id + ".md")
    if os.path.isfile(p):
        with open(p, "rb") as f:
            was = f.read()
        n.status = "staged"
        if was != n.to_markdown().encode("utf-8"):
            _archive_once(vault, p, was)


def _unlink(vault: Vault, path: str) -> None:
    """Take away one file whose bytes are already kept elsewhere (a note going back to staging)."""
    from . import guard
    with guard.writable(vault.root, path):
        os.remove(path)


def last_rewind(vault: Vault, entries: list | None = None):
    """The newest rewind not yet undone, or None."""
    entries = TrustLedger(vault).entries() if entries is None else entries
    undone = {e.get("rid") for e in entries if e.get("action_class") == REWIND_CLASS and e.get("verdict") == "undone"}
    return next((e for e in reversed(entries) if e.get("action_class") == REWIND_CLASS and e.get("verdict") == "rewound"
                 and e.get("rid") not in undone), None)


def rewind(vault: Vault, name: str, by: str, ran_by: str = "terminal", answered_by: str = "terminal") -> dict:
    """Every note kept after the save leaves canon: its exact bytes are kept under _index/archive/rewind/<rid>/, and it
    is marked archived with a forward line; a note it had superseded comes back. Notes staged after the save stay
    staged, a held note stays held. The ledger writes cabinet.rewind with both lists. Nothing is deleted."""
    import secrets
    from .governance import grade
    entries = TrustLedger(vault).entries()
    save = find_save(vault, name, entries)
    if save is None:
        known = [m.get("subject") for m in saves(vault, entries)]
        raise ValueError("No save named \u201c%s\u201d.%s" % (name, (" Saves: " + ", ".join("\u201c%s\u201d" % k for k in known))
                                                        if known else " Make one first: magnemo mark \"<name>\"."))
    at = next(i for i, e in enumerate(entries) if e is save)
    after = []
    for e in entries[at + 1:]:
        if e.get("action_class") == "memory.promote" and e.get("verdict") == "approved" and e.get("subject") not in after:
            after.append(e.get("subject"))
    rid = time.strftime("%Y%m%dT%H%M%S") + "-" + secrets.token_hex(3)
    stamp = now_iso()
    rewound, restored, kept_bytes = [], [], {}
    for nid in after:
        try:
            n = vault.read(nid)
        except FileNotFoundError:
            continue
        if n.status != "canonical":
            continue                                  # superseded later, or rewound already: not in canon now
        kept_bytes[nid] = _copy_bytes(vault, rid, nid)
        _set(vault, n, "archived", "> rewound to the save \u201c%s\u201d on %s (rewind %s; `magnemo rewind --undo` brings it "
                                   "back)" % (save.get("subject"), stamp, rid))
        rewound.append(nid)
        if n.supersedes and n.supersedes not in after:
            try:
                old = vault.read(n.supersedes)
            except FileNotFoundError:
                old = None
            if old is not None and old.status == "archived":
                kept_bytes[old.id] = _copy_bytes(vault, rid, old.id)
                old.status = "canonical"                  # as it stood at the save: the line the rewound note added
                old.body = "\n".join(ln for ln in old.body.splitlines()  # comes off (every byte is in the archive)
                                     if not ln.startswith("> superseded by [[%s]]" % n.id)).rstrip()
                vault._place_canonical(old)
                restored.append(old.id)
    # P-113 §4: what a trigger folded after the save goes back to staging, for a hand to answer; a digest that was there at
    # the save reads as it did then
    unfolded, reread = [], set()
    for e in entries[at + 1:]:
        if e.get("action_class") != RECONCILE_CLASS:
            continue
        for d in e.get("digests") or []:
            if d.get("prior") and d["id"] not in reread and d["id"] not in after and vault.find(d["id"]):
                kept_bytes.setdefault(d["id"], _copy_bytes(vault, rid, d["id"]))
                from . import guard
                with open(os.path.join(vault.root, d["prior"]), "rb") as f:
                    data = f.read()
                p = vault.find(d["id"])
                with guard.writable(vault.root, p):
                    put(p, data)
            reread.add(d["id"])
        for nid in e.get("folded") or []:
            p = vault.find(nid)
            n = vault.read(nid) if p else None
            if n is None or n.status != "archived" or not n.extra.get("folded_into"):
                continue
            kept_bytes[nid] = _copy_bytes(vault, rid, nid)
            n.extra.pop("folded_into")
            n.extra["by_hand"] = "a rewind brought it back"
            _keep_draft(vault, n)
            vault.stage(n)                                # written in staging first, then the archive's copy goes
            _unlink(vault, p)
            unfolded.append(nid)
    door, verification = grade(answered_by)
    TrustLedger(vault).record(REWIND_CLASS, "rewound", by, save.get("subject"),
                              "%d kept after the save moved to the archive; %d back in canon" % (len(rewound), len(restored))
                              + ("; %d folded notes back in staging" % len(unfolded) if unfolded else ""),
                              rid=rid, save_ts=save.get("ts"), rewound=rewound, restored=restored,
                              **({"unfolded": unfolded} if unfolded else {}),
                              bytes={k: v for k, v in kept_bytes.items()}, ran_by=ran_by, answered_by=answered_by,
                              door=door, verification=verification)
    from . import indexfile
    indexfile.refresh(vault)
    return {"rid": rid, "save": save.get("subject"), "save_ts": save.get("ts"), "rewound": rewound, "restored": restored,
            "unfolded": unfolded}


def undo_rewind(vault: Vault, by: str, ran_by: str = "terminal", answered_by: str = "terminal") -> dict:
    """`rewind --undo`: the last rewind reversed exactly — every note it touched gets back the bytes it had before."""
    from .governance import grade
    entries = TrustLedger(vault).entries()
    r = last_rewind(vault, entries)
    if r is None:
        raise ValueError("No rewind to undo.")
    for nid, rel in (r.get("bytes") or {}).items():
        dst_rel = os.path.relpath(os.path.join(vault.root, rel), os.path.join(vault.root, REWIND_ARCHIVE, r["rid"]))
        _put_back(vault, r["rid"], dst_rel)
        if nid in (r.get("unfolded") or []):              # it is whole in the archive again; the copy a rewind staged goes
            sp = os.path.join(vault.root, "_staging", nid + ".md")
            if os.path.exists(sp):
                _keep_undone(vault, r["rid"], sp)
                os.remove(sp)
    door, verification = grade(answered_by)
    TrustLedger(vault).record(REWIND_CLASS, "undone", by, r.get("subject"),
                              "the rewind %s undone: %d back in canon, %d archived again" % (r["rid"], len(r.get("rewound") or []),
                                                                                         len(r.get("restored") or [])),
                              rid=r["rid"], ran_by=ran_by, answered_by=answered_by, door=door, verification=verification)
    from . import indexfile
    indexfile.refresh(vault)
    return {"rid": r["rid"], "save": r.get("subject"), "back": r.get("rewound") or [], "archived": r.get("restored") or []}


def rewinds(vault: Vault, entries: list | None = None) -> list:
    return [e for e in (TrustLedger(vault).entries() if entries is None else entries) if e.get("action_class") == REWIND_CLASS]
