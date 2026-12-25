"""magnemo.desk — what a person reads about the queue (P-106 addendum C).

ONE COUNT. The boot pack, `pending`'s header and `keep all` say the same two numbers from the same list: "N waiting ·
M held". The list is the notes a person is asked about: staged, not Sentinel's own alert notes, not handoff records.
A held note is one Sentinel holds (a secret's redaction, an injection's taint); it is counted once, as held, never as
waiting too. Handoffs and alerts are never counted as notes anywhere a person reads.

LOCAL TIME. Stamps stay UTC in the files and the ledger. Every line a person reads shows the time of the computer the
vault is on, with its offset: "Oct 27, 10:12 PM −07:00".
"""
from __future__ import annotations
import calendar, time

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def is_held(n) -> bool:
    return bool(n.taint) or n.status == "held"


def waiting(vault, scope: str | None = None) -> list:
    """The notes a person is asked about, in the order they were written. A Charter is not one of the pile (P-107): it
    has its own line and its own keep, in the person's voice."""
    from .cabinet import _charter_tag, is_charter
    ctag = _charter_tag(vault)
    out = []
    for n in vault.staged():
        tags = {t.strip() for t in (n.tags or "").split(",")}
        if n.status in ("staged", "held") and n.author != "sentinel" and "handoff" not in tags \
                and not is_charter(vault, n, ctag) and (scope is None or n.partition == scope):
            out.append(n)
    return sorted(out, key=lambda n: (n.written or "", n.id))


def counts(notes) -> tuple:
    """(waiting, held) over one list: each note is one or the other."""
    held = sum(1 for n in notes if is_held(n))
    return len(notes) - held, held


def count_line(notes) -> str:
    w, h = counts(notes)
    return f"{w} waiting · {h} held"


def _epoch(ts):
    try:
        return calendar.timegm(time.strptime(str(ts)[:19], "%Y-%m-%dT%H:%M:%S"))
    except (TypeError, ValueError):
        return None


def local(ts) -> str:
    """A UTC stamp (…Z) as a person reads it: 'Oct 27, 10:12 PM −07:00'. Anything that is not a stamp comes back as is."""
    t = _epoch(ts)
    if t is None:
        return str(ts)
    lt = time.localtime(t)
    off = lt.tm_gmtoff if lt.tm_gmtoff is not None else -time.timezone
    sign, off = ("−" if off < 0 else "+"), abs(int(off))
    return "%s %d, %d:%02d %s %s%02d:%02d" % (_MONTHS[lt.tm_mon - 1], lt.tm_mday, lt.tm_hour % 12 or 12, lt.tm_min,
                                             "AM" if lt.tm_hour < 12 else "PM", sign, off // 3600, off % 3600 // 60)


def local_day(ts: str | None = None) -> str:
    """YYYY-MM-DD in this computer's local time, for a ledger stamp (UTC, ...Z) or for now."""
    if ts is None:
        return time.strftime("%Y-%m-%d", time.localtime())
    t = _epoch(ts)
    return time.strftime("%Y-%m-%d", time.localtime(t)) if t is not None else str(ts)[:10]


def asks(vault, notes: list) -> dict:
    """P-113 §3 · WHO PRESSES KEEP, over one list of waiting notes: `batch` (one yes at the pause, every line shown),
    `hand` (a playbook: its own yes, read in full, never in a batch) and `rule` (today's notes, which the person's rules
    answer at the end of the session: nobody is asked). With no rules in force, today's notes are asked about too."""
    from . import record, rules
    from .config import load_config
    cfg, on = load_config(vault.root), rules.in_force(vault)
    out = {"batch": [], "hand": [], "rule": []}
    for n in notes:
        if is_held(n):
            continue
        d = record.drawer_of(cfg, n)
        if d in ("playbooks", "charter"):
            out["hand"].append(n)
        elif on and not rules.beyond_rules(vault, cfg, n):
            out["rule"].append(n)
        else:
            out["batch"].append(n)
    return out


def hand_line(notes: list) -> str:
    k = len(notes)
    return "" if not k else ("%d waits for a yes of its own, read in full: %s." % (k, "“%s”" % notes[0].title) if k == 1 else
                             "%d wait for a yes each, read in full: %s." % (k, ", ".join("“%s”" % n.title for n in notes[:4])
                                                                           + (" and %d more" % (k - 4) if k > 4 else "")))


def rule_line(notes: list) -> str:
    k = len(notes)
    return "" if not k else "%d of today's note%s need%s nothing from you: your rules keep or fold %s at the end of the session." % (
        k, "" if k == 1 else "s", "s" if k == 1 else "", "it" if k == 1 else "them")


def reconcile_line(e) -> str:
    """The last trigger, as a person reads it."""
    if not e:
        return ""
    why = "At the end of a session" if e.get("trigger") == "session-end" else "After twelve hours"
    return "%s (%s), by your rules: %d kept, %d folded into the day's digest, %d left for you." % (
        why, local(e.get("ts")), len(e.get("kept") or []), len(e.get("folded") or []), len(e.get("left") or []))
