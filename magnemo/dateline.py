"""magnemo.dateline — THE DATE LINE (P-113 §2): exact, not scored.

"What did we do on Sept 21" is a complete answer, not the best five: every note of those days, in order, every drawer,
each with the receipt of its yes, and the count. Age and score play no part. What is not shown (a note the person said
no to, a filed report, another agent's staged note, a held one) is counted by kind, so the answer says what it left out.
"""
from __future__ import annotations
import re, time
from . import cabinet, desk, record
from .governance import TrustLedger
from .indexfile import IndexFile, body_of
from .search import wall

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KINDS = {"rejected": "dropped by the person", "receipt": "filed reports", "staged": "staged by someone else", "held": "held by Sentinel",
         "draft": "a Charter or rules draft"}


def is_day(text: str) -> bool:
    return bool(DATE.match((text or "").strip())) and bool(record.parse_when(text))


def read(vault, since: str, asof: str = "", partitions=None, drawer: str | None = None, agent: str | None = None,
         everything: bool = False) -> dict:
    """Every note from the local day `since` to the local day `asof` (default: today), oldest first: a note belongs to the
    day it happened (`when`); one kept inside the range but written before it is there too, and says so. `agent`: whose
    staged notes may be shown; `everything`: a keyholder at the terminal, who sees every staged note."""
    since, asof = since.strip(), (asof or "").strip() or time.strftime("%Y-%m-%d")
    if not is_day(since) or not is_day(asof):
        raise ValueError("the date line takes days: YYYY-MM-DD")
    if asof < since:
        raise ValueError("since (%s) is after asof (%s)" % (since, asof))
    at = cabinet.parse_moment(asof)
    x = IndexFile(vault)
    try:
        x.sync()
        w, a = wall(None, partitions, drawer)
        start, end = record.epoch(since), at + 1
        found = x.rows("(day BETWEEN ? AND ? OR kept_at!='') AND " + w, (since, asof) + a, order="when_, id")
        holds = {r["folded_into"] for r in x.rows("folded_into!=''")}
    finally:
        x.close()
    rows, withheld, late = [], {}, 0
    entries = None
    for r in found:
        inside = bool(r["day"]) and since <= r["day"] <= asof
        if not inside and not (start <= (record.epoch(r["kept_at"]) or 0) < end):
            continue
        if r["id"] in holds:                              # a digest stands aside for the notes behind it
            continue
        kind = ("held" if r["status"] in ("staged", "held") and r["taint"] and r["actor"] != "sentinel" else
                r["status"] if r["status"] == "rejected" or (r["status"] == "receipt" and not everything) else
                "draft" if r["status"] == "staged" and r["drawer"] == "charter" and not everything else
                "staged" if r["status"] == "staged" and not (everything or r["actor"] == agent) else
                "held" if r["taint"] and r["actor"] != "sentinel" and not everything else "")
        if kind:
            withheld[kind] = withheld.get(kind, 0) + 1
            continue
        body = body_of(vault, r["path"])
        if r["id"].startswith("digest-"):
            entries = TrustLedger(vault).entries() if entries is None else entries
            body = cabinet.digest_as_of(vault, vault.read(r["id"]), at, entries)
        r["body"] = cabinet.body_as_of(body, at)
        r["inside"] = inside
        late += not inside
        rows.append(r)
    return {"since": since, "asof": asof, "rows": rows, "written": len(rows) - late, "kept_only": late, "withheld": withheld}


def status_words(r: dict) -> str:
    s = r["status"]
    if s == "staged":
        return "staged, not Memory"
    if s == "receipt":
        return "a filed report, not Memory"
    if s == "archived":
        if r["folded_into"]:
            return "kept in the day's digest"
        return ("replaced since by %s" % r["superseded_by"]) if r["superseded_by"] else "in the archive"
    return record.yes_words(r["yes"]) or "kept"


def receipt_words(r: dict) -> str:
    """The receipt of the note's yes: its ledger line, or, for a note kept before 0.7.2, when it was kept."""
    if r["folded_into"]:
        return r["folded_into"]
    if r["receipt"]:
        return r["receipt"]
    return ("kept " + desk.local(r["kept_at"])) if r["kept_at"] else ""


def clock(r: dict) -> str:
    """The note's own time as a person reads it: 'Dec 21, 9:14 AM −07:00', or the day alone when that is all it knows."""
    e = r["when_"]
    if e is None:
        return r["written"]
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(e))
    lt = time.localtime(e)
    return "%s %d" % (desk._MONTHS[lt.tm_mon - 1], lt.tm_mday) if len(r["when_text"] or "") == 10 else desk.local(stamp)


def quote_words(r: dict) -> list:
    return [q for q in (r["quotes"] or "").split("\n") if q]


def withheld_words(w: dict) -> str:
    return " · ".join("%d %s" % (n, KINDS[k]) for k, n in sorted(w.items()))


def count_words(d: dict) -> str:
    span = d["since"] if d["since"] == d["asof"] else "%s to %s" % (d["since"], d["asof"])
    s = "%d note%s on %s" % (d["written"], "" if d["written"] == 1 else "s", span) if d["since"] == d["asof"] else \
        "%d note%s from %s" % (d["written"], "" if d["written"] == 1 else "s", span)
    if d["kept_only"]:
        s += ", and %d written earlier and kept then" % d["kept_only"]
    if d["withheld"]:
        s += ". Not shown: " + withheld_words(d["withheld"])
    return s + "."
