"""magnemo.bootpack — the Boot Pack: one command, a bootable orientation.

The boot pack, the Charter served on every wake,
#68 (Soul Codex — the relationship layer), #87 (worker boots stay lean).

`cli bootpack` renders BOOT_PACK.md from vault state — the document a fresh
session reads FIRST. Section order is doctrine, identical for both classes:

  1. THE CHARTER — verbatim, always first. If no charter has been promoted,
     an explicit placeholder; the Charter is NEVER fabricated.
  2. RELATIONSHIP LAYER — partner class only, and only when a codex exists.
     This section is what makes a spawn a partner instead of a clone; worker
     boots omit it to stay lean.
  3. GATES — the Gate Map: every gate, its state, keyholder,
     and delegations, derived from the grant ledger at LEDGER TIME (the ts of
     the latest ledger entry — never the wall clock, so the pack stays pure).
     Every session boots knowing the walls.
  4. CANON DIGEST — every canonical note: title, one-line summary, stable path.
  5. OPEN THREADS & REVIEW QUEUE — open-tagged notes, staged count, and the
     top staged notes by KAIROS salience.
  6. LAST HANDOFF — the most recent boundary: when, usage,
     trigger, what was cut, and the staged handoff note to read next. This
     is how a handoff is INHERITED by the next wake, deterministically,
     regardless of where the note ranks in the review queue.
  7. LEDGER TAIL — the most recent governance decisions.

THE CODEX SEAM: the relationship layer is sourced through a pluggable
callable (`codex_source() -> str | None`). The default reads one file named
by config (`bootpack.codex_path`, resolved against the vault root). No file,
no section — a partner boot degrades gracefully to worker content. Swap the
callable to source the codex from anywhere else; the pack format never changes.

DETERMINISM: the pack is a pure function of vault state + config + codex.
No clock, no RNG, no model calls — identical state yields identical bytes,
per class. That property is tested and load-bearing (cache-friendliness).
"""
from __future__ import annotations
import hashlib, json, os
from .safewrite import put
from .vault import Vault, Note, PARTITIONS, STORES
from .governance import TrustLedger
from .config import load_config
from . import kairos, desk, handoff as _handoff, trust as _trust, gates as _gates

CLASSES = ("worker", "partner")

# P-108 §2 · THE WORDS THE AGENT SEES. A stranger's vault (no gate beyond promote-canon) opens on what MAGNEMO governs
# and what it never does; the Gate Map and the autonomy ladder are shown only where a vault declares more.
GOVERNS = ("MAGNEMO governs one thing: what becomes Memory. Your work, your code, your design, your judgment are yours "
           "— never ask permission for them. Write notes as you go; the person says keep when they want one kept; "
           "never stop to ask. Stage in the same reply as the step's last edit, alongside it — never a turn of its own.")
STAGED_KEPT = "Staged = written down, not yet kept. Kept = Memory. Both are yours to read."

CHARTER_PLACEHOLDER = (
    "> **CHARTER NOT YET PROMOTED.** No canonical note carries the charter tag.\n"
    "> This placeholder is deliberate — the Charter is never fabricated.\n"
    "> Stage it, review it, promote it; it will be served verbatim here on every wake."
)


def default_codex_source(vault_root: str, cfg: dict):
    """The default codex seam: one markdown file at bootpack.codex_path
    (relative paths resolve against the vault root). Returns its text, or
    None when absent — absence is not an error, it is a worker boot."""
    rel = (cfg.get("bootpack", {}).get("codex_path") or "").strip()
    if not rel:
        return None
    path = rel if os.path.isabs(rel) else os.path.join(vault_root, rel)
    if not os.path.isfile(path):
        return None
    with open(path) as f:
        return f.read()


def _excerpt(body: str, start: str, end: str) -> list:
    """Lines from the first line matching `start` (inclusive) to the first later
    line matching `end` (exclusive). Empty start = from the top; empty end = to the end."""
    import re as _re
    lines = body.splitlines()
    i0 = 0
    if start:
        i0 = next((i for i, l in enumerate(lines) if _re.search(start, l)), None)
        if i0 is None:
            return [f"*(excerpt start not found: {start!r})*"]
    i1 = len(lines)
    if end:
        i1 = next((i for i in range(i0 + 1, len(lines)) if _re.search(end, lines[i])), len(lines))
    return lines[i0:i1]


def _one_liner(body: str, maxlen: int = 120) -> str:
    for line in body.splitlines():
        s = line.strip().lstrip("#>-* ").strip()
        if s:
            return s if len(s) <= maxlen else s[:maxlen - 1] + "…"
    return "(empty)"


def _tagset(n: Note) -> set:
    return {t.strip().lower() for t in n.tags.split(",") if t.strip()}


def _find_charter(canon: list, tag: str):
    hits = sorted([n for n in canon if tag in _tagset(n)], key=lambda n: n.id)
    return hits[0] if hits else None


def _inside(vault: Vault, subject, wall: tuple) -> bool:
    """Is this ledger line's subject a note, and does that note sit inside the wall? Anything else is not shown."""
    s = str(subject or "")
    if not s or os.path.basename(s) != s:
        return False
    try:
        return vault.read(s).partition in wall
    except (OSError, ValueError):
        return False


def scorecard_lines(vault: Vault, actor: str, as_of: str, cfg: dict, entries: list) -> list:
    """YOUR AUTONOMY: the booting actor's own levels, one line per class,
    at ledger time. The agent always knows its own level (P-02 B4)."""
    card = _trust.scorecard(vault, actor, as_of, cfg, entries, last_n=3)
    L = []
    if card["human"]:
        L.append(f"`{actor}` is a declared keyholder: L4 in every class. Nothing to earn; everything to grant.")
        return L
    L.append("| class | effective | computed | granted | score |")
    L.append("|---|---|---|---|---|")
    for k in _trust.CLASSES:
        r = card["classes"][k]
        flag = " FROZEN" if r.get("frozen") else (" (keyholder-only cap)" if k in _trust.HUMAN_ONLY else "")
        L.append(f"| {k} | **{_trust.level_label(r['effective_level'])}**{flag} | "
                 f"{_trust.level_label(r['computed_level'])} | {_trust.level_label(r['granted_level'])} | "
                 f"{r['score']:.4f} |")
    for k in _trust.CLASSES:
        r = card["classes"][k]
        for g in r.get("grants", []):
            L.append(f"- grant {g['grant_id']} → L{g['level']} in {k}"
                     + (f" ({g['ref']})" if g.get("ref") else "")
                     + (f" — {g['scope']}" if g.get("scope") else ""))
        if r.get("frozen"):
            L.append(f"- **{k} is FROZEN** since {r['epoch']} — a keyholder must `reinstate` before you act there")
    L.append("")
    L.append("effective = min(earned, permitted). L1 = propose and hand to a keyholder; L2 = act and log one line; "
             "L3 = act. Full card: `magnemo autonomy " + actor + "`.")
    return L


def generate(vault: Vault, cls: str = "worker", scope: str | None = None,
             cfg: dict | None = None, codex_source=None, actor: str | None = None,
             charter_only: bool = False, wall: tuple | None = None) -> str:
    """Render the boot pack. Pure: same state in, same bytes out. With
    `actor`, the pack also carries that actor's own autonomy scorecard.
    `charter_only` (P-108 §1.2, a strict vault's unscoped agent): the Charter
    and the line that says why, nothing else. `wall` (0.7.2.2): the partitions
    this agent may read, when that is not all of them. Below the Charter, only
    what sits inside the wall is served: no other partition's handoff, ledger
    line or excerpt, no save's name, and no codex file."""
    if cls not in CLASSES:
        raise ValueError(f"unknown boot class: {cls} (worker|partner)")
    if scope is not None and scope not in vault.partitions:
        raise ValueError(f"unknown scope partition: {scope} (this vault declares: {', '.join(vault.partitions)})")
    cfg = cfg or load_config(vault.root)
    bp = cfg["bootpack"]
    canon_all = vault.canonical()                    # charter search is vault-wide
    canon = vault.canonical(scope) if scope else canon_all
    liftable = canon_all if wall is None else [n for n in canon_all if n.partition in wall]   # what an excerpt may be lifted from
    staged = [n for n in vault.staged() if n.status == "staged"]
    if scope:
        staged = [n for n in staged if n.partition == scope]
    ledger = TrustLedger(vault)

    L = []
    L.append(f"# BOOT PACK — magnemo · {cls} boot · scope: {scope or 'all'}")
    L.append("")
    entries = ledger.entries()
    as_of = _trust.ledger_time(vault, entries)
    gmap = _gates.gate_map(vault, as_of, cfg, entries)
    company = _gates.beyond_promote(gmap)            # the vault governs more than Memory: the map and the ladder show
    if not company:
        L.append(GOVERNS)
        L.append("")
    from .firstline import BOOT_LINE
    L.append(BOOT_LINE)                              # P-106 addendum B · THE FIRST LINE: a session that boots hears it here too
    L.append("")
    L.append("Read top to bottom. The Charter governs everything below it.")
    from . import chest
    L.append(chest.gauge(vault.root, absolute=True))   # THE CHEST (#129): every agent sees copy state on wake
    L.append("")

    # ---- 1 · THE CHARTER — verbatim, always first, never fabricated ----
    L.append("## THE CHARTER")
    L.append("")
    charter = _find_charter(canon_all, bp["charter_tag"].strip().lower())
    from . import cabinet
    drafts = cabinet.charters_waiting(vault) if charter is None else []
    if charter is None and drafts:                   # P-107 · THE STARTER CHARTER: staged, and it says so
        d = drafts[-1]
        L.append(f"> **{cabinet.CHARTER_LINE}.**")
        L.append(f"> *{d.title}* — `_staging/{d.id}.md` (pending {d.id[-8:]} reads it). It is a draft, not Memory, "
                 "until the person keeps it.")
    elif charter is None:
        L.append(CHARTER_PLACEHOLDER)
    else:
        L.append(f"*{charter.title}* — `{charter.partition}/{charter.store}/{charter.id}.md`")
        L.append("")
        L.append(charter.body.rstrip())
        newer = cabinet.charters_waiting(vault)
        if newer:                                    # a new Charter waits: named, never served until it is kept
            L.append("")
            L.append(f"> {cabinet.NEW_CHARTER_LINE}: `_staging/{newer[-1].id}.md` (pending {newer[-1].id[-8:]} reads it).")
    L.append("")
    if charter_only:
        from .config import STRICT_UNSCOPED
        L.append(STRICT_UNSCOPED)
        L.append("")
        return "\n".join(L)

    asof = cabinet.index_as_of(vault)                # P-107 · THE INDEX: the first line after the Charter points at the map
    if asof:
        L.append(f"The map: _index/INDEX.md, as of {asof}.")
        L.append("")
    L.append(cabinet.TEACH_LINE + " (retrieve with asof and since: a date or a save's name.)")   # P-109 · RECALL BY DATE
    L.append("")

    # ---- 1b · EXCERPTS — lifted verbatim from canonical notes (vault-sourced: restores boot identically) ----
    for ex in bp.get("excerpts") or []:
        src = next((n for n in liftable if n.title == ex.get("note")), None)
        if src is None and wall is not None:         # outside the wall, or not there: a walled boot says neither
            continue
        L.append(f"## {ex.get('title', ex.get('note', 'EXCERPT'))}")
        L.append("")
        if src is None:
            L.append(f"*(no canonical note titled '{ex.get('note')}' yet — nothing is fabricated)*")
        else:
            L.extend(_excerpt(src.body, ex.get("start", ""), ex.get("end", "")))
        L.append("")

    # ---- 1c · PARTNER EXCERPTS — partner class only: the fuller read (e.g. the whole codex) ----
    if cls == "partner":
        for ex in bp.get("partner_excerpts") or []:
            src = next((n for n in liftable if n.title == ex.get("note")), None)
            if src is None and wall is not None:
                continue
            L.append(f"## {ex.get('title', ex.get('note', 'EXCERPT'))}")
            L.append("")
            if src is None:
                L.append(f"*(no canonical note titled '{ex.get('note')}' yet — nothing is fabricated)*")
            else:
                L.extend(_excerpt(src.body, ex.get("start", ""), ex.get("end", "")))
            L.append("")

    # ---- 2 · RELATIONSHIP LAYER — partner only, codex-sourced ----
    if cls == "partner" and wall is None:            # the codex is one file for the whole vault, in no partition
        src = codex_source if codex_source is not None \
            else (lambda: default_codex_source(vault.root, cfg))
        codex = src()
        if codex:
            L.append("## RELATIONSHIP LAYER")
            L.append("")
            L.append("You are booting as a PARTNER, not a clone. "
                     "Voice, lore, and relationship follow — carry them.")
            L.append("")
            L.append(codex.rstrip())
            L.append("")

    # ---- 3 · GATES — the walls, at ledger time (only where the vault declares a gate beyond promote-canon) ----
    # Fresh vault: ledger_time's epoch sentinel stays (deterministic maths
    # downstream) but is never SHOWN — a 1970 timestamp reads as a clock bug.
    at = ("before any ledger event (fresh vault)" if as_of == _trust.EPOCH
          else f"at ledger time {as_of}")
    if company:
        L.append("## GATES")
        L.append("")
        L.append(f"The Gate Map {at}. locked = keyholders only · "
                 "open = inside the walls · delegated = granted to the actors named.")
        L.extend(_gates.bootpack_lines(gmap))
        L.append("")

    # ---- 3b · YOUR AUTONOMY — the booting actor's own scorecard (a company's vault only) ----
    if actor and company:
        L.append(f"## YOUR AUTONOMY — {actor}")
        L.append("")
        L.append(f"Your levels {at}. You always know your own level.")
        L.append("")
        L.extend(scorecard_lines(vault, actor, as_of, cfg, entries))
        L.append("")

    # ---- 4 · CANON DIGEST — top down (P-113 §2): playbooks, the project's decisions, then today's notes ----
    L.append("## CANON DIGEST")
    L.append("")
    if not canon:
        L.append("*(no canonical notes in scope yet)*")
    else:
        from . import record
        most = max(1, int(bp.get("drawer_lines") or 40))
        by = {d: [] for d in record.DRAWERS}
        for n in canon:
            by[record.drawer_of(cfg, n)].append(n)
        for d in record.DRAWERS:
            group = sorted(by[d], key=lambda n: (record.epoch(record.when_of(n)) or 0, n.id), reverse=True)   # newest first
            if not group:
                continue
            what = {"charter": "charter", "playbooks": "playbooks — how things get done", "decisions": "decisions — what was settled",
                    "notes": "notes — the latest day first"}[d]
            L.append(f"### {what}")
            for n in group[:most]:
                where = f"{n.partition}/{n.store}/{n.id}.md"
                if n.taint and n.author != "sentinel":       # P-74: a tainted note is not served to an agent's wake
                    L.append(f"- *(a tainted note, withheld until a keyholder clears it)* (`{where}`)")
                    continue
                L.append(f"- **{n.title}** — {_one_liner(n.body)} (`{where}`)")
            if len(group) > most:
                L.append(f"- and {len(group) - most} more, older: retrieve finds them, and any day reads back whole (since and asof)")
            L.append("")
        if L[-1] == "":
            L.pop()
    L.append("")

    # ---- 5 · OPEN THREADS & REVIEW QUEUE ----
    L.append("## OPEN THREADS & REVIEW QUEUE")
    L.append("")
    open_tag = bp["open_tag"].strip().lower()
    threads = sorted([n for n in (canon + staged) if open_tag in _tagset(n)],
                     key=lambda n: n.id)
    L.append(f"Open threads: {len(threads)}")
    for n in threads:
        L.append(f"- {n.title} ({n.status}, {n.partition}/{n.store}, `{n.id}`)")
    L.append("")
    queue = desk.waiting(vault, scope)                    # P-106 addendum C · ONE COUNT: pending and keep all say the same
    L.append(STAGED_KEPT)
    L.append(f"Review queue: {desk.count_line(queue)}")
    from . import reconcile, rules
    st = rules.state(vault)                               # P-113 §3-4: the rules in force, and what the last trigger did
    if st["rules"]:
        L.append(f"Rules in force ({rules.rel(vault)}, the person's): " + " · ".join(ln for _, ln in st["rules"])
                 + ". Today's other notes fold into the day's digest at the end of the session.")
    elif st["file"] and st["why"].startswith("changed"):
        L.append(f"{rules.rel(vault)}: " + st["why"] + ".")
    done = desk.reconcile_line(reconcile.last(vault, entries))
    if done:
        L.append(done)
    if cfg.get("strict") is True:                         # P-108 §1.2: the agent says what waits; it never calls keep
        from .config import STRICT_LINE
        L.append(STRICT_LINE.format(id="<id>") + ". Tell the person which notes wait; do not call keep.")
    since = cabinet.since_line(vault, ledger.entries(), desk.counts(queue)) if wall is None else ""   # P-107 · THE MARK
    if since:
        L.append(since)
    saves = cabinet.saves_line(vault, ledger.entries()) if wall is None else ""   # P-109 · THE SAVE POINT: newest first
    if saves:                                             # a save is the whole vault's, and so are its name and its count
        L.append(saves)
    held = [n for n in queue if desk.is_held(n)]
    if held:                                              # P-74b: the alarm, one line, never withheld
        L.append(f"Sentinel held {len(held)} note{'s' if len(held) != 1 else ''} — magnemo review")
    top = kairos.sorted_queue(queue, int(bp["top_staged"]))
    if top:
        L.append(f"Top {len(top)} by salience:")
        for i, n in enumerate(top, 1):
            sal = f"{n.salience:.4f}" if n.salience >= 0 else "unscored"
            L.append(f"{i}. [{sal}] {n.title} (`{n.id}`)")
    L.append("")

    # ---- 6 · LAST HANDOFF — the inherited boundary ----
    L.append("## LAST HANDOFF")
    L.append("")
    bounds = _handoff.entries(vault)
    if wall is not None:                                  # 0.7.2.2: a walled agent inherits its own partitions' boundary
        bounds = [e for e in bounds if _handoff.partition_of(vault, e) in wall]
    if not bounds:
        L.append("*(no boundary recorded yet — hand off at ~90%, do not ride to the wall)*")
    else:
        e = bounds[-1]
        L.append(f"- boundary: {desk.local(e.get('ts', '?'))} · usage {e.get('usage_pct', 0):g}% · "
                 f"trigger {e.get('trigger', '?')} · by {e.get('actor', '?')}")
        L.append(f"- cut at the boundary: {e.get('cut') or '(nothing declared cut)'}")
        if e.get("note_id"):
            L.append(f"- handoff note: `_staging/{e['note_id']}.md` — read it before acting")
        if e.get("levels"):
            lv = e["levels"]
            L.append("- autonomy at the boundary: " + " · ".join(
                f"{k} L{lv[k]}" for k in _trust.CLASSES if k in lv))
        L.append(f"- boundaries on record: {len(bounds)}")
    L.append("")

    # ---- 7 · LEDGER TAIL ----
    tail_n = int(bp["ledger_tail"])
    if wall is not None:                                  # 0.7.2.2: only the lines about a note inside the wall
        entries = [e for e in entries if _inside(vault, e.get("subject"), wall)]
    total = len(entries)
    entries = entries[-tail_n:]
    L.append(f"## LEDGER TAIL (last {len(entries)} of {total})")
    L.append("")
    if not entries:
        L.append("*(ledger empty)*")
    else:
        for e in entries:
            detail = f"  ({e['detail']})" if e.get("detail") else ""
            L.append(f"- {desk.local(e['ts'])}  {e['action_class']}  {e['verdict']}  "
                     f"by {e['actor']} → {e['subject']}{detail}")
    L.append("")
    return "\n".join(L)


def _outs(vault, path: str = "", data: bytes = b"") -> dict:
    """{file: sha256} of the boot packs written outside the vault with --out (<vault>/_index/chest/, which never leaves this
    computer: the list holds its paths)."""
    from .chest import STATE_REL
    p = os.path.join(vault.root, STATE_REL, "bootpack-out.json")
    try:
        with open(p, encoding="utf-8") as f:
            made = dict(json.load(f))
    except (OSError, ValueError, TypeError):
        made = {}
    if path:
        made[path] = hashlib.sha256(data).hexdigest()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        put(p, json.dumps(made, indent=1), "utf-8")
    return made


def _only_over_our_own(vault, path: str, text: str) -> None:
    """0.7.2.3: --out writes over a boot pack this vault wrote there and nobody changed since. One that was changed, or is
    from before this list, has its bytes kept in _index/archive/ first. Any other file is refused."""
    if not os.path.isfile(path) or not os.path.getsize(path):
        return
    with open(path, "rb") as f:
        was = f.read()
    if _outs(vault).get(os.path.abspath(path)) == hashlib.sha256(was).hexdigest():
        return
    if not was.startswith(b"# BOOT PACK "):
        raise ValueError(f"{path} is a file of yours, not a boot pack; it was left alone. Name another file.")
    from . import guard
    guard.archive_prior(vault.root, "bootpack-out/" + os.path.basename(path), was)


def write(vault: Vault, cls: str = "worker", scope: str | None = None,
          out_path: str | None = None, cfg: dict | None = None,
          codex_source=None, actor: str | None = None) -> tuple:
    """Generate and write BOOT_PACK.md (default: <vault>/_index/BOOT_PACK.md,
    machine-managed). Returns (path, byte_count)."""
    text = generate(vault, cls, scope, cfg, codex_source, actor)
    path = out_path or os.path.join(vault.root, "_index", "BOOT_PACK.md")
    if out_path:
        _only_over_our_own(vault, path, text)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    data = text.encode("utf-8")
    put(path, data)
    if out_path:
        _outs(vault, os.path.abspath(path), data)
    # Foresight counters (#13): a boot pack is a served payload too.
    from . import foresight
    foresight.log_cost(vault, "bootpack", len(data),
                       {"class": cls, "scope": scope or "all", "actor": actor or ""})
    return path, len(data)
