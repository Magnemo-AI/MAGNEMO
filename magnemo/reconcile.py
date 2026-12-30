"""magnemo.reconcile — THE TRIGGERS (P-113 §4): the tray empties, nothing piles up.

Two triggers in 0.7.2: the END OF A SESSION (a handoff, or the client going away), for the notes that session's agent
staged; and TWELVE HOURS since the oldest staged note, for every note (`triggers.hours`). They run only where rules are in
force (`charter/rules.md`).

At a trigger every staged note a rule may answer for is answered: KEPT by the rule that fits it, or FOLDED into its day's
digest: one Memory note per partition per day, one line for each folded note with its verb and its time. A folded note is
not summarised away: it moves to the archive whole, retrieval still finds its words, and the day still lists it. What no
rule may answer for (a decision, a playbook, a Charter, a held note) is left where it is for the person.

  count in = kept + folded + left        always; the ledger line (`reconcile`) carries the three numbers and the ids.

A rewind to a save taken before a trigger puts the folded notes back in staging, marked so that only a hand answers them.
"""
from __future__ import annotations
import os, secrets, sys, time
from .safewrite import put
from . import desk, record, rules as _rules
from .config import load_config
from .governance import Governance, TrustLedger
from .vault import Note, Vault, now_iso

CLASS = "reconcile"
SESSION_END, HOURS = "session-end", "12-hours"
LOCK = os.path.join("_ledger", ".reconcile.lock")
PRIOR = os.path.join("_index", "archive", "digest")
STALE_LOCK_S = 120


def digest_id(partition: str, day: str) -> str:
    return "digest-%s-%s" % (partition, day)


def _day_words(day: str) -> str:
    try:
        t = time.strptime(day, "%Y-%m-%d")
        return "%s %d, %d" % (desk._MONTHS[t.tm_mon - 1], t.tm_mday, t.tm_year)
    except ValueError:
        return day


def _clock(when: str) -> str:
    """'9:14 AM' local, or 'time unknown' for a record that knows only its day."""
    e = record.epoch(when)
    if e is None or len(str(when)) == 10:
        return "time unknown"
    lt = time.localtime(e)
    return "%d:%02d %s" % (lt.tm_hour % 12 or 12, lt.tm_min, "AM" if lt.tm_hour < 12 else "PM")


def digest_line(n) -> str:
    return "- %s · %s · %s (`%s`)" % (_clock(record.when_of(n)), record.verb_of(n), record.one_line(n.title), n.id)


class _Lock:
    """One reconcile at a time in one vault: the second leaves the notes to the first."""
    def __init__(self, vault):
        self.path, self.mine = os.path.join(vault.root, LOCK), False

    def __enter__(self):
        for _ in (1, 2):
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
                self.mine = True
                break
            except FileExistsError:
                try:
                    if time.time() - os.stat(self.path).st_mtime < STALE_LOCK_S:
                        break
                    os.remove(self.path)
                except OSError:
                    break
            except OSError:
                break
        return self.mine

    def __exit__(self, *_):
        if self.mine:
            try:
                os.remove(self.path)
            except OSError:
                pass


def sort_out(vault: Vault, notes: list, cfg: dict | None = None, rules: list | None = None) -> dict:
    """What a trigger would do with these waiting notes, and why it leaves the rest: {keep: [(note, rule)], fold, left:
    [(note, why)]}. Reads only."""
    cfg = cfg or load_config(vault.root)
    rules = _rules.in_force(vault) if rules is None else rules
    out = {"keep": [], "fold": [], "left": []}
    for n in notes:
        why = _rules.beyond_rules(vault, cfg, n) if rules else "no rules in force"
        if why:
            out["left"].append((n, why))
            continue
        r = _rules.fits(vault, cfg, n, rules)
        if r:
            out["keep"].append((n, r))
        else:
            out["fold"].append(n)
    return out


def due(vault: Vault, now: float | None = None, cfg: dict | None = None) -> bool:
    """Has the oldest staged note a rule may answer for waited the vault's hours (12)?"""
    cfg = cfg or load_config(vault.root)
    try:
        hours = float((cfg.get("triggers") or {}).get("hours", 12))
    except (TypeError, ValueError):
        hours = 12.0
    now = time.time() if now is None else now
    old = [n for n in desk.waiting(vault) if now - (record.epoch(n.written) or now) >= hours * 3600]
    if not old:
        return False
    s = sort_out(vault, old, cfg)
    return bool(s["keep"] or s["fold"])


def run(vault: Vault, trigger: str, actor: str = "magnemo", notes: list | None = None) -> dict | None:
    """Reconcile these waiting notes (default: every one). None when no rules are in force, nothing waits, or another
    process is doing it now."""
    if load_config(vault.root).get("strict") is True and not _rules.in_force(vault):
        return None
    rules = _rules.in_force(vault)
    if not rules:
        return None
    with _Lock(vault) as mine:
        if not mine:
            return None
        ids = None if notes is None else {n.id for n in notes}
        waiting = [n for n in desk.waiting(vault) if ids is None or n.id in ids]
        s = sort_out(vault, waiting, rules=rules)
        if not s["keep"] and not s["fold"]:
            return None
        gov = Governance(vault)
        rid = "rec-" + secrets.token_hex(5)
        kept, folded, digests = [], [], []
        for n, r in s["keep"]:
            gov.keep_by_rule(n.id, r)
            kept.append(n.id)
        groups: dict = {}
        for n in s["fold"]:
            groups.setdefault((n.partition, record.day_of(record.when_of(n)) or desk.local_day(n.written)), []).append(n)
        for (part, day), group in sorted(groups.items()):
            digests.append(_fold(vault, gov, rid, part, day, group))
            folded += [n.id for n in group]
        used = sorted({r for _, r in s["keep"]} | ({_rules.DIGEST_RULE} if folded else set()))
        gov.ledger.record(CLASS, trigger, actor, rid,
                          "%d in: %d kept by rule, %d folded into %d digest%s, %d left for the person"
                          % (len(waiting), len(kept), len(folded), len(digests), "" if len(digests) == 1 else "s", len(s["left"])),
                          trigger=trigger, count_in=len(waiting), kept=kept, folded=folded, left=[n.id for n, _ in s["left"]],
                          digests=digests, rules=used)
    from . import chest, indexfile
    indexfile.refresh(vault)
    if kept or folded:
        chest.notify(vault, "promote")
    return {"rid": rid, "trigger": trigger, "in": len(waiting), "kept": kept, "folded": folded, "left": s["left"],
            "digests": [d["id"] for d in digests]}


def _fold(vault: Vault, gov: Governance, rid: str, part: str, day: str, group: list) -> dict:
    """These notes into their day's digest: the digest first (so a stop half way loses nothing), then each original whole
    into the archive. The digest's bytes before this are kept."""
    did = digest_id(part, day)
    group = sorted(group, key=lambda n: (record.epoch(record.when_of(n)) or 0, n.id))
    prior = None
    path = vault.find(did)
    if path:
        d = vault.read(did)
        prior = os.path.join(PRIOR, rid, did + ".md")
        dst = os.path.join(vault.root, prior)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(path, "rb") as f:
            put(dst, f.read())
        have = d.body
        lines = [ln for ln in d.body.splitlines() if ln.startswith("- ")] + [digest_line(n) for n in group if "`%s`" % n.id not in have]
        d.status = "canonical"
        d.body = _digest_body(day, part, lines)
        vault._place_canonical(d)
    else:
        store = next((s for s in vault.stores[part] if record.drawer_of_store(load_config(vault.root), part, s) == "notes"), vault.stores[part][0])
        d = Note(id=did, title="%s — the day's notes" % _day_words(day), author="magnemo", written=now_iso(), source="reconcile:" + rid,
                 status="staged", partition=part, store=store, tags="digest", impact="process",
                 body=_digest_body(day, part, [digest_line(n) for n in group]))
        d.extra.update({"when": day, "verb": "built" if all(record.verb_of(n) == "built" for n in group) else record.UNSAID})
        labels = [n for n in group if (n.extra or {}).get("contact")]
        if labels:
            d.extra["contact"] = labels[0].extra["contact"]
        vault.stage(d)
        gov.keep_by_rule(did, _rules.DIGEST_RULE)
    for n in group:
        n = vault.read(n.id)
        n.status = "archived"
        n.extra["folded_into"] = did
        vault._place_canonical(n)
    return {"id": did, "prior": prior, "folded": [n.id for n in group]}


def _digest_body(day: str, part: str, lines: list) -> str:
    return ("The day's notes in %s, one line each, folded by rule. Every note is whole in the archive: ask for its words, or "
            "for the day.\n\n%s" % (part, "\n".join(dict.fromkeys(lines))))


def last(vault: Vault, entries: list | None = None):
    es = TrustLedger(vault).entries(CLASS) if entries is None else [e for e in entries if e.get("action_class") == CLASS]
    return es[-1] if es else None


def quietly(vault: Vault, trigger: str, actor: str, notes=None):
    """A trigger never costs the work around it: a failure is one line on stderr, and the notes stay staged."""
    try:
        return run(vault, trigger, actor, notes() if callable(notes) else notes)
    except Exception as e:  # noqa: BLE001
        sys.stderr.write("[magnemo] the %s trigger did not finish (every note is still there): %s\n" % (trigger, e))
        return None
