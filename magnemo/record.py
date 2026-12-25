"""magnemo.record — what every note carries (P-113 §1): four drawers, and the record form.

FOUR DRAWERS: `charter` (who you are, how you work) · `playbooks` (how things get done) · `decisions` (what this project
settled) · `notes` (today's work). Every store belongs to exactly one drawer; a vault says which in its config
(`drawers`), by store name or by partition name. A Charter, and the rules, are in the charter drawer wherever they sit.

`notes` IS THE STORE THAT WAS `knowledge`. Either word names it, in every vault. Nothing moves on disk: a vault that
has a `knowledge/` folder keeps it, and both folders are read where both exist.

THE RECORD FORM, in the frontmatter: `when` (the moment it happened; else the stage time), `verb` (agreed · decided ·
built · said · quoted · asked · changed · set-aside; `unsaid` when the agent gave none), `quotes` (the exact line and
whose it is; `said` is a person's words, a line from a file or a page is `quoted`), `mark` (voltage: a turning point), `supersedes`; and, filled by the engine at the keep, `yes`
(`by-hand` · `by-rule:<rule>` · `batch:<pause>`) and `receipt` (the id of the ledger line). These do not change after
the keep (`frozen`). They ride as extra frontmatter keys, so an older engine carries them through untouched.
"""
from __future__ import annotations
import calendar, datetime as _dt, json, re, time

DRAWERS = ("charter", "playbooks", "decisions", "notes")
VERBS = ("agreed", "decided", "built", "said", "quoted", "asked", "changed", "set-aside")
UNSAID = "unsaid"
MARKS = ("voltage",)
STORE_ALIASES = {"knowledge": "notes", "notes": "knowledge"}
RECORD_KEYS = ("when", "verb", "yes", "receipt", "quotes", "mark", "imported")
MOST_QUOTES = 8
MOST_QUOTE_CHARS = 2000

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_STAMP = re.compile(r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})(?::(\d{2}))?(?:\.\d+)?\s*(Z|[+-]\d{2}:?\d{2})?$")
_LINE_BREAKS = re.compile("[\r\n\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029]+")


def one_line(v) -> str:
    """A frontmatter value is one line, always: a line break inside one would read back as another field."""
    return _LINE_BREAKS.sub(" ", str(v))


# ---------------------------------------------------------------- drawers
def drawer_map(cfg: dict) -> dict:
    return {str(k): v for k, v in (cfg.get("drawers") or {}).items() if v in DRAWERS}


def drawer_of_store(cfg: dict, partition: str, store: str) -> str:
    """The drawer a store belongs to: declared for `partition/store`, for the store, for the partition, else notes."""
    m = drawer_map(cfg)
    for key in ("%s/%s" % (partition, store), store, partition):
        if key in m:
            return m[key]
    return "notes"


def is_rules(n) -> bool:
    return "rules" in tags_of(n) and (n.title or "").strip().lower() == "rules"


def tags_of(n) -> set:
    return {t.strip().lower() for t in (n.tags or "").split(",") if t.strip()}


def drawer_of(cfg: dict, n) -> str:
    """The one drawer a note is in. Anything tagged with the charter tag is the charter's, whatever store it names:
    the boot pack serves that tag verbatim and first, so no rule and no batch may keep it."""
    ctag = str((cfg.get("bootpack") or {}).get("charter_tag", "charter")).strip().lower()
    if ctag in tags_of(n) or is_rules(n):
        return "charter"
    return drawer_of_store(cfg, n.partition, n.store)


# ---------------------------------------------------------------- when
def parse_when(text) -> str:
    """What the agent gave as `when`, as the record keeps it: a UTC stamp (a stamp with no zone is this computer's
    local time), or a bare date when only the day is known. '' when it is neither."""
    t = one_line(text or "").strip()
    if _DATE.match(t):
        try:
            _dt.date.fromisoformat(t)
            return t
        except ValueError:
            return ""
    m = _STAMP.match(t)
    if not m:
        return ""
    try:
        base = time.strptime("%sT%s:%s" % (m.group(1), m.group(2), m.group(3) or "00"), "%Y-%m-%dT%H:%M:%S")
        zone = m.group(4)
        if not zone:
            e = time.mktime(base[:8] + (-1,))
        else:
            e = calendar.timegm(base)
            if zone != "Z":
                z = zone.replace(":", "")
                e -= (1 if z[0] == "+" else -1) * (int(z[1:3]) * 3600 + int(z[3:5]) * 60)
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(e))
    except (ValueError, OverflowError):
        return ""


def epoch(ts):
    """A record's `when` (or any UTC stamp) as an epoch: a bare date is that local day's first second. None if neither."""
    t = str(ts or "").strip()
    try:
        if _DATE.match(t):
            d = _dt.date.fromisoformat(t)
            return time.mktime((d.year, d.month, d.day, 0, 0, 0, 0, 0, -1))
        return float(calendar.timegm(time.strptime(t[:19], "%Y-%m-%dT%H:%M:%S")))
    except (ValueError, OverflowError):
        return None


def when_of(n) -> str:
    return (n.extra or {}).get("when") or n.written or ""


def day_of(ts) -> str:
    """The local day a stamp or a bare date falls on, YYYY-MM-DD ('' if it is neither)."""
    t = str(ts or "").strip()
    if _DATE.match(t):
        return t
    e = epoch(t)
    return time.strftime("%Y-%m-%d", time.localtime(e)) if e is not None else ""


def verb_of(n) -> str:
    return (n.extra or {}).get("verb") or UNSAID


# ---------------------------------------------------------------- quotes
def pack_quotes(quotes) -> str:
    """The quotes as one frontmatter line that reads back byte for byte."""
    if not quotes:
        return ""
    if isinstance(quotes, (str, dict)):
        quotes = [quotes]
    out = []
    for q in list(quotes)[:MOST_QUOTES]:
        text, who = (q.get("text"), q.get("who")) if isinstance(q, dict) else (q, "")
        if not isinstance(text, str) or not text:
            continue
        if len(text) > MOST_QUOTE_CHARS:
            raise ValueError("REFUSED: a quote is one line someone said (%d characters at most), kept exactly" % MOST_QUOTE_CHARS)
        out.append({"text": text, "who": one_line(who or "").strip()[:80]})
    if not out:
        return ""
    s = json.dumps(out, ensure_ascii=False)
    return json.dumps(out) if _LINE_BREAKS.search(s) else s


def quotes_of(n) -> list:
    try:
        q = json.loads((n.extra or {}).get("quotes") or "[]")
    except ValueError:
        return []
    return [x for x in q if isinstance(x, dict) and x.get("text")] if isinstance(q, list) else []


# `said` is a person's words. What is checked is the name the agent gave, never that the person said it.
_A_PLACE = re.compile(r"[/\\]|\w\.(?:md|txt|py|js|ts|json|csv|pdf|html?)\b|\w\w\.[a-z][a-z0-9]{0,9}(?=$|[\s:#,;)\]])|^#?\d|\b(?:readme|changelog|license|docs?|documentation|manual|"
                      r"files?|page|web ?page|web ?site|article|spec|tickets?|issue|commit|pull request|pr|log|output|"
                      r"tests?|error|code|config|template|schema|url|link)\b", re.I)
_NO_ONE = {"", "agent", "an agent", "the agent", "assistant", "the assistant", "ai", "the ai", "bot", "model", "the model", "system",
           "claude", "claude code", "codex", "cursor", "gemini", "gpt", "chatgpt", "magnemo", "unknown", "someone", "n/a", "none"}


def is_person(who: str, author: str = "") -> bool:
    """Whether `who` reads as a person's name or role ("Ada", "the founder"): not a file, a page or a link, and not the agent."""
    w = " ".join(one_line(who or "").split()).lower()
    return bool(w) and w not in _NO_ONE and w != (author or "").strip().lower() and not _A_PLACE.search(w)


def said_by_a_person(n) -> bool:
    """Every quote on the note is credited to a person, and there is one."""
    q = quotes_of(n)
    return bool(q) and all(is_person(x.get("who", ""), n.author) for x in q)


# ---------------------------------------------------------------- at the stage, at the keep
def stamp(n, when="", verb="", quotes=None, mark="") -> None:
    """The record form, written at stage time. A verb the form does not have is kept as unsaid, never refused."""
    v = one_line(verb or "").strip().lower()
    n.extra["verb"] = v if v in VERBS else UNSAID
    n.extra["when"] = parse_when(when) or n.written
    q = pack_quotes(quotes)
    if q:
        n.extra["quotes"] = q
    if n.extra["verb"] == "said" and q and not said_by_a_person(n):
        n.extra["verb"] = "quoted"
    m = one_line(mark or "").strip().lower()
    if m in MARKS:
        n.extra["mark"] = m


def frozen(old, new) -> str:
    """The first record field a rewrite would change on a note already kept, or ''."""
    if not (old.extra or {}).get("yes"):
        return ""
    return next((k for k in RECORD_KEYS if (old.extra or {}).get(k, "") != (new.extra or {}).get(k, "")), "")


def yes_words(yes: str) -> str:
    """The `yes` as a person reads it."""
    y = yes or ""
    if y.startswith("by-rule:"):
        return "kept by rule (%s)" % y[8:]
    if y.startswith("batch:"):
        return "kept in one yes at a pause"
    return "kept by hand" if y == "by-hand" else ""
