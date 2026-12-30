"""magnemo.rules — RULES ARE THE PERSON'S YES (P-113 §3).

A rule is one line in `charter/rules.md`. The person keeps the rules once, by hand; from then on a rule answers for its
own class of note and nothing else: the person's authority carried out, not the agent's judgment (#132).

  keep said lines by rule              a note with verb `said`, the exact line quoted, and a person named as its speaker
  keep marked moments by rule          a note the agent marked (mark: voltage)
  keep notes in <partition> by rule    every note in the notes drawer of that partition
  batch decisions at the pause         decisions wait for one yes at the pause, every line shown

WHAT NO RULE EVER KEEPS, whatever it says: anything outside the notes drawer (decisions take the person's yes; playbooks
and the Charter take a hand, read in full); a note Sentinel holds; a note that would replace another one; a note that
renders to a file.

IN FORCE means kept: the ledger holds the hash of the rules the person kept, and a file that no longer matches it is not
in force until they keep it again (`magnemo rules keep`, at their own terminal). A vault with no rules file behaves as
every vault did before 0.7.2: nothing is kept but by a person's word, and no trigger runs.
"""
from __future__ import annotations
import hashlib, os, re
from .safewrite import put
from . import record
from .vault import CHARTER_DIR, Note, Vault, now_iso

FILE = os.path.join(CHARTER_DIR, "rules.md")
CLASS = "rules.keep"
DIGEST_RULE = "digest"
STARTER = ("keep said lines by rule", "keep marked moments by rule", "batch decisions at the pause")
STARTER_LINE = ("So a line a person said, quoted exactly and with their name, and a moment your agent marked are kept without "
                "asking. The day's other notes fold into one digest. Decisions still ask you, once, at a pause. Your Charter "
                "and playbooks only ever take your own yes.")
FORMS = ("keep notes in <partition> by rule", "keep said lines by rule", "keep marked moments by rule", "batch decisions at the pause")

_IN = re.compile(r"^keep notes in ([A-Za-z0-9._-]+) by rule$")


def parse(body: str, partitions) -> tuple:
    """([(id, line)], [lines that are not a rule]) from a rules file's body: one rule per line, a dash in front or not."""
    good, bad = [], []
    for raw in (body or "").splitlines():
        ln = " ".join(raw.strip().lstrip("-*").strip().rstrip(".").split())
        if not ln or ln.startswith(("#", ">")):
            continue
        low = ln.lower()
        m = _IN.match(ln)
        if low == STARTER[0]:
            rid = "said"
        elif low == STARTER[1]:
            rid = "marked"
        elif low == STARTER[2]:
            rid = "decisions"
        elif m and m.group(1) in partitions:
            rid = "notes-" + m.group(1)
        else:
            bad.append(ln)
            continue
        if rid not in [g[0] for g in good]:
            good.append((rid, ln))
    return good, bad


def _sha(body: str) -> str:
    return hashlib.sha256((body or "").strip().encode("utf-8")).hexdigest()


def rel(vault: Vault) -> str:
    """charter/rules.md; in a folder that was the person's before it was a vault (an Obsidian vault, a project), MAGNEMO
    adds no folder of its own beside theirs (P-108 §1.5), so the rules sit with its config: _config/rules.md."""
    from .config import load_config
    return os.path.join("_config", "rules.md") if load_config(vault.root).get("stores_on_first_keep") is True else FILE


def path_of(vault: Vault) -> str:
    return os.path.join(vault.root, rel(vault))


def read_file(vault: Vault):
    """The rules file as a note, or None: no file, or a file by that name that is not MAGNEMO's."""
    try:
        with open(path_of(vault), encoding="utf-8") as f:
            n = Note.from_markdown(f.read())
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    return n if n.id == "rules" else None


def state(vault: Vault) -> dict:
    """{file, rules: [(id, line)] in force, bad, why}: why is '' when the file is in force."""
    from .governance import TrustLedger
    n = read_file(vault)
    if n is None:
        return {"file": os.path.exists(path_of(vault)), "rules": [], "bad": [],
                "why": f"a file of yours is at {rel(vault)}; MAGNEMO leaves it alone" if os.path.exists(path_of(vault)) else "none"}
    good, bad = parse(n.body, vault.partitions)
    last = (TrustLedger(vault).entries(CLASS) or [{}])[-1]
    if last.get("sha256") != _sha(n.body):
        return {"file": True, "rules": [], "bad": bad, "why": "changed since you kept them; not in force until you keep them again (magnemo rules keep)"}
    return {"file": True, "rules": good, "bad": bad, "why": ""}


def in_force(vault: Vault) -> list:
    return state(vault)["rules"]


def write(vault: Vault, body: str, by: str, verdict: str, yes: str, **ledger) -> list:
    """Put rules in force: the file, and the ledger line that holds their hash."""
    from . import guard
    from .governance import TrustLedger
    good, bad = parse(body, vault.partitions)
    if bad:
        raise ValueError("Not a rule: %s. A rule is one of: %s" % ("; ".join(repr(b) for b in bad[:3]), " · ".join(FORMS)))
    p = path_of(vault)
    if os.path.exists(p) and read_file(vault) is None:
        raise ValueError(f"{rel(vault)} is a file of yours, not MAGNEMO's; it was left alone")
    n = Note(id="rules", title="Rules", author=by, written=now_iso(), source="rules", status="canonical", partition="", store="",
             tags="rules", reviewed_by=by, reviewed_at=now_iso(), body="\n".join("- " + ln for _, ln in good),
             extra={"yes": yes})
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p):                                 # 0.7.2.3: the file as it was (a heading, a line of theirs) is kept
        with open(p, "rb") as f:
            guard.archive_prior(vault.root, rel(vault), f.read())
    with guard.writable(vault.root, p):
        put(p, n.to_markdown(), "utf-8")
    TrustLedger(vault).record(CLASS, verdict, by, rel(vault), " · ".join(ln for _, ln in good) or "(no rules)", sha256=_sha(n.body),
                              rules=[r for r, _ in good], **ledger)
    return good


def start(vault: Vault, by: str = "magnemo init", ran_by: str = "init") -> list:
    """The starter rules: written when a vault is made (its maker is told so in plain words), or by the person later."""
    return write(vault, "\n".join(STARTER), by, "starter", "at-init" if ran_by == "init" else "by-hand", ran_by=ran_by)


# ---------------------------------------------------------------- which rule answers for a note
def _kept_by_the_person(vault: Vault, note_id: str) -> bool:
    try:
        t = vault.read(note_id)
    except (OSError, ValueError, KeyError):
        return False
    return t.status == "canonical" and not (t.extra or {}).get("yes", "").startswith("by-rule:")


def beyond_rules(vault: Vault, cfg: dict, n) -> str:
    """Why no rule may ever keep or fold this note, or ''."""
    d = record.drawer_of(cfg, n)
    if d != "notes":
        return d
    if n.taint or n.status != "staged":
        return "held"
    if n.supersedes and _kept_by_the_person(vault, n.supersedes):
        return "it replaces a note you kept"
    if (n.extra or {}).get("render"):
        return "it renders to a file"
    if (n.extra or {}).get("by_hand"):
        return (n.extra or {}).get("by_hand")
    return ""


def fits(vault: Vault, cfg: dict, n, rules: list) -> str:
    """The id of the first rule in force that keeps this note, or ''."""
    if n.supersedes or beyond_rules(vault, cfg, n):      # a rule never retires a note: a correction folds, and says so there
        return ""
    for rid, _ in rules:
        if rid == "said" and record.verb_of(n) == "said" and record.said_by_a_person(n):
            return rid
        if rid == "marked" and (n.extra or {}).get("mark"):
            return rid
        if rid == "notes-" + n.partition:
            return rid
    return ""


def begin(vault: Vault, new: bool) -> str:
    """A vault being made: the starter rules, unless it is strict (there every keep is the person's verified yes) or it was
    here before (its person turns them on: `magnemo rules start`). Returns the line that says so, or ''."""
    from .config import is_strict
    if not new or is_strict(vault.root) or os.path.exists(path_of(vault)):
        return ""
    good = start(vault)
    return "\n".join(["Your vault starts with %d rules:" % len(good)] + ["  - " + ln for _, ln in good]
                     + [STARTER_LINE, "Read them any time: magnemo rules. Change them: edit %s, then magnemo rules keep. "
                        "End them: magnemo rules off." % rel(vault)])
