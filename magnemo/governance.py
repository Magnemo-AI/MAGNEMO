"""magnemo.governance — Layer 3: the Magnemo spine (Phase 1 surface).

The governed write: agents stage; keyholders promote. Every review action is
recorded to the Trust Ledger. Supersession is explicit and never silent.
"""
from __future__ import annotations
import os as _os
import os, json, time
from .vault import Vault, Note, now_iso
from .config import load_config
from . import kairos, record

LEDGER_FILE = "trust_ledger.jsonl"


def grade(answered_by) -> tuple:
    """P-106 · THE YES HAS GRADES: (door, verification) from where the answer came.
    terminal (a TTY and a keyholder), elicitation:<client> (the client drew the question), door-pane:<key> (the review
    link, clicked) are verified. chat-text:<client> (a person said yes in the chat; the model relayed it) is unverified."""
    a = (answered_by or "terminal").strip()
    if a.startswith("by-rule:"):                         # P-113 §3: the person's rule answered, not a person at that moment
        return "rule", "by-rule"
    for door in ("elicitation", "door-pane", "chat-text"):
        if a.startswith(door + ":") or a == door:
            return door, ("unverified" if door == "chat-text" else "verified")
    return "terminal", "verified"


class TrustLedger:
    """v0: an append-only record of every governance event, keyed by action
    class. Phase 1 records; the graduation math (L0→L3) reads this file in a
    later phase. Append-only JSONL — the ledger never forgets."""

    def __init__(self, vault: Vault):
        self.path = os.path.join(vault.root, "_ledger", LEDGER_FILE)

    def record(self, action_class: str, verdict: str, actor: str,
               subject: str, detail: str = "", ts: str | None = None,
               **extra) -> None:
        """Append one entry. The six base keys never change; `extra` keys
        (trust events, grants) ride alongside them. `ts` backdates a KNOWN
        historical event — callers that do so also set `recorded_at`."""
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        entry = {
            "ts": ts or now_iso(),
            "action_class": action_class,   # e.g. "memory.promote" | "trust.event" | "trust.grant"
            "verdict": verdict,             # approved | rejected | <event kind> | issued | revoked
            "actor": actor,                 # who decided / recorded (a person or a subsystem)
            "subject": subject,             # note id | scored actor | grantee
            "detail": detail,
        }
        entry.update(extra)
        with open(self.path, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def entries(self, action_class: str | None = None) -> list:
        if not os.path.exists(self.path):
            return []
        out = []
        with open(self.path) as f:
            for line in f:
                try:
                    e = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if action_class is None or e.get("action_class") == action_class:
                    out.append(e)
        return out

    def pass_rate(self, action_class: str) -> tuple:
        es = self.entries(action_class)
        if not es:
            return (0.0, 0)
        ok = sum(1 for e in es if e["verdict"] == "approved")
        return (ok / len(es), len(es))


class Governance:
    def __init__(self, vault: Vault):
        self.vault = vault
        self.ledger = TrustLedger(vault)

    # ---------------- agent-facing ----------------
    def agent_write(self, *, title: str, body: str, partition: str, store: str,
                    author: str, source: str, tags: str = "",
                    supersedes: str = "", taint: str = "",
                    impact: str = "info", contact: str = "", when: str = "", verb: str = "", quotes=None,
                    mark: str = "") -> Note:
        """The ONLY write path agents get. Always lands in _staging/.

        KAIROS (v0.3): salience is computed HERE, at stage time — a
        deterministic weighted sum of declared consequence, novelty vs
        canon, operator signal, and source weight. Stored in frontmatter
        so the review queue can present what matters most, first.

        TAINT IS HEREDITARY: if this note supersedes (derives from) a tainted
        note, it inherits the taint automatically — only a keyholder clears a
        lineage (cli: cleartaint). Injection cannot launder itself through
        derivation.

        CONTACT IS A LABEL (P-106 addendum C · S14): `contact` is Sentinel's line ("contact details present: email ×1").
        The note carries it in its frontmatter from the moment it is staged, and the ledger gets one `note.contact`
        line; the text is kept as written. The chest asks once before a labelled note leaves the machine."""
        self.vault._canonical_dir(partition, store)  # validate target early
        inherited = taint
        if supersedes and not inherited:
            try:
                parent = self.vault.read(supersedes)
                if parent.taint:
                    inherited = parent.taint
            except FileNotFoundError:
                pass
        note = Note(
            id=self.vault.new_id(title),
            title=title, body=body,
            author=author, written=now_iso(), source=source,
            status="staged", partition=partition, store=store,
            tags=tags, supersedes=supersedes, taint=inherited,
            impact=impact,
        )
        record.stamp(note, when, verb, quotes, mark)       # P-113 §1.2 · THE RECORD FORM, written once, at the stage
        if contact:
            note.extra["contact"] = contact
        cfg = load_config(self.vault.root)
        kairos.apply(note, self.vault.canonical(partition), cfg)
        self.vault.stage(note)
        if contact:
            self.ledger.record("note.contact", "labelled", "sentinel", note.id, contact)
        from . import chest
        chest.notify(self.vault, "stage")      # THE CHEST (#129): counts toward the N trigger
        return note

    # ---------------- KAIROS: operator signal + rescoring ----------------
    def flag(self, note_id: str, reviewer: str, reason: str = "") -> Note:
        """Founder-only: flag a staged note as operator-salient. Adds the
        operator tag and recomputes salience — by config invariant the note
        now outranks every unflagged note in the queue."""
        n = self.vault.read(note_id)
        if n.status != "staged":
            raise ValueError(f"{note_id} is not staged (status={n.status})")
        cfg = load_config(self.vault.root)
        tag = cfg["kairos"]["operator_tag"]
        tags = [t.strip() for t in n.tags.split(",") if t.strip()]
        if tag not in tags:
            tags.append(tag)
        n.tags = ",".join(tags)
        kairos.apply(n, self.vault.canonical(n.partition), cfg)
        self.vault.rewrite(n)
        self.ledger.record("memory.flag", "approved", reviewer, note_id, reason)
        return n

    def rescore(self) -> list:
        """Recompute salience for every staged note (legacy notes staged
        before KAIROS, or after canon has grown and novelty shifted)."""
        cfg = load_config(self.vault.root)
        canon_by_part: dict = {}
        touched = []
        for n in self.vault.staged():
            if n.status != "staged":
                continue
            if n.partition not in canon_by_part:
                try:
                    canon_by_part[n.partition] = self.vault.canonical(n.partition)
                except (KeyError, ValueError):
                    canon_by_part[n.partition] = []
            kairos.apply(n, canon_by_part[n.partition], cfg)
            self.vault.rewrite(n)
            touched.append(n)
        return touched

    # ---------------- Telos: consequence recording ----------------
    def record_outcome(self, rid: str, verdict: str, actor: str,
                       detail: str = "") -> list:
        """Link an action's outcome back to the memories that informed it.
        verdict: 'approved' (credit every note in the retrieval receipt) or
        'denied'/'failed' (debit). This is how individual memories earn a
        track record — retrieval ranking reads these yields on every search."""
        import json as _json, os as _os
        path = _os.path.join(self.vault.root, "_ledger", "retrievals.jsonl")
        receipt = None
        if _os.path.exists(path):
            with open(path) as f:
                for line in f:
                    try:
                        e = _json.loads(line)
                    except _json.JSONDecodeError:
                        continue
                    if e.get("rid") == rid:
                        receipt = e
        if receipt is None:
            raise FileNotFoundError(f"no retrieval receipt {rid}")
        touched = []
        good = verdict == "approved"
        for nid in receipt["note_ids"]:
            try:
                n = self.vault.read(nid)
            except FileNotFoundError:
                continue
            if good:
                n.yield_w += 1
            else:
                n.yield_l += 1
            self.vault.rewrite(n)
            touched.append(nid)
        self.ledger.record("memory.outcome", verdict, actor, rid,
                           detail or f"{len(touched)} notes {'credited' if good else 'debited'}")
        from . import chest
        chest.notify(self.vault, "receipt")    # THE CHEST (#129): a receipt resolved with an outcome
        return touched

    def clear_taint(self, note_id: str, reviewer: str, reason: str, ran_by: str | None = None, answered_by: str | None = None) -> Note:
        """Keyholder-only: clear taint on a note after verification."""
        n = self.vault.read(note_id)
        old = n.taint
        n.taint = ""
        n.body += f"\n\n> taint '{old}' CLEARED by {reviewer} on {now_iso()}: {reason}"
        self.vault.rewrite(n)
        self.ledger.record("memory.cleartaint", "approved", reviewer, note_id, reason, **({"ran_by": ran_by} if ran_by else {}),
                           **({"answered_by": answered_by} if answered_by else {}))
        return n

    def answer_alert(self, alert_id: str, reviewer: str, reason: str, ran_by: str | None = None, answered_by: str | None = None) -> Note:
        """P-102: a Sentinel ALERT whose note the keyholder cleared as a false positive is answered, and leaves the
        queue. It is not a no on anyone's work: no trust event, no judgment receipt. One ledger line, `sentinel.alert`."""
        n = self.vault.read(alert_id)
        if n.author != "sentinel" or n.status != "staged":
            raise ValueError(f"{alert_id} is not a staged Sentinel alert")
        n.status, n.reviewed_by, n.reviewed_at, n.taint = "rejected", reviewer, now_iso(), ""
        n.body += f"\n\n> ANSWERED by {reviewer} on {now_iso()}: {reason}"
        self.vault.rewrite(n)
        self.ledger.record("sentinel.alert", "answered", reviewer, alert_id, reason,
                           **({"ran_by": ran_by} if ran_by else {}), **({"answered_by": answered_by} if answered_by else {}))
        return n

    def file_receipt(self, note_id: str, by: str, kind: str, reason: str, ran_by: str | None = None, at_door: bool = False) -> Note:
        """P-104: a seat's report, sheet, standup, watch note or order is a receipt: on the record, asking nothing.
        At the door it files itself (`note.receipt`); a waiting one is reclassed once by a keyholder (`note.reclass`,
        staged → receipt). Nothing moves and nothing deletes: the file stays where it is, its status says what it is."""
        n = self.vault.read(note_id)
        if n.status != "staged" or n.taint:
            raise ValueError(f"{note_id} is not a clean staged note (status={n.status}{', flagged' if n.taint else ''})")
        n.status = "receipt"
        self.vault.rewrite(n)
        if at_door:
            self.ledger.record("note.receipt", "filed", by, note_id, f"{kind}: {reason}", **({"ran_by": ran_by} if ran_by else {}))
        else:
            self.ledger.record("note.reclass", "receipt", by, note_id, f"staged → receipt ({kind}): {reason}",
                               **({"ran_by": ran_by} if ran_by else {}))
        return n

    def last_yes(self, note_id: str):
        """The ledger line that made this note canon, or None."""
        for e in reversed(self.ledger.entries()):
            if e.get("action_class") == "memory.promote" and e.get("subject") == note_id and e.get("verdict") in ("approved", "upgraded"):
                return e
        return None

    def upgrade(self, note_id: str, reviewer: str, answered_by: str, ran_by: str | None = None) -> dict:
        """P-106: a note kept on a yes relayed from the chat, confirmed by a verified yes (a terminal or a pane click):
        the first approval stays, an `upgraded` line is added, and the author's trust gets the other half."""
        n = self.vault.read(note_id)
        last = self.last_yes(note_id)
        if n.status != "canonical" or not last or last.get("verification") != "unverified":
            raise ValueError(f"{note_id} has no unverified yes to make verified")
        door, verification = grade(answered_by)
        if verification != "verified":
            raise ValueError("an upgrade needs a verified yes: a terminal or the review link")
        self.ledger.record("memory.promote", "upgraded", reviewer, note_id, "the chat's yes, now verified",
                           **({"ran_by": ran_by} if ran_by else {}), answered_by=answered_by, door=door, verification="verified",
                           first=last.get("answered_by", ""))
        e = {"note": note_id, "first": last.get("answered_by", ""), "now": answered_by}
        from . import trust
        trust.record(self.vault, n.author, "stage", "upgraded", by=reviewer, reason=f"verified the chat's yes on {note_id}", ref=note_id)
        return e

    # ---------------- keyholder-facing (CLI only; never an MCP tool) ----------------
    def keep_by_rule(self, note_id: str, rule: str) -> Note:
        """P-113 §3: a keep by a rule the person keeps. The caller has checked that the rule fits (rules.fits)."""
        label = "by-rule:" + rule
        return self.promote(note_id, label, "kept by rule", ran_by="magnemo", answered_by=label, yes=label)

    def promote(self, note_id: str, reviewer: str, reason: str = "", ran_by: str | None = None, answered_by: str | None = None,
                yes: str = "by-hand", said: str = "") -> Note:
        door, verification = grade(answered_by)
        """`ran_by` (P-54, the two-yes law): the yes is the keyholder's (`reviewer`); the hand
        that ran the command is on the record too, as an appended ledger field."""
        note = self.vault.read(note_id)
        if note.status != "staged":
            raise ValueError(f"{note_id} is not staged (status={note.status})")
        if note.taint and note.author != "sentinel":
            # P-74b · ONE VERB, ONE RULE: a held or tainted note is read and cleared before it can become canon.
            # (A Sentinel note is the alarm itself — never tainted, never refused, never withheld.)
            word = "HELD" if ("secret" in note.taint or note.taint.count(":") == 1) else "TAINTED"
            raise ValueError(f"{word} — read it, then clear it: magnemo clear {note_id[-8:]} --reason \"…\"")
        cfg = load_config(self.vault.root)
        drawer = record.drawer_of(cfg, note)
        if yes != "by-hand" and drawer in ("charter", "playbooks"):      # P-113 §3: never by rule, never in a batch
            raise ValueError(f"{note_id} is in the {drawer} drawer: it takes the person's own yes, read in full, by itself")
        new_rules = record.is_rules(note)
        if new_rules:                                     # a rules note is read before it is kept: every line must be a rule
            from . import rules
            _, bad = rules.parse(note.body, self.vault.partitions)
            if bad:
                raise ValueError("Not a rule: %r. A rule is one of: %s" % (bad[0], " · ".join(rules.FORMS)))
        import secrets
        receipt = secrets.token_hex(5)
        note.extra["yes"], note.extra["receipt"] = yes, receipt
        note.extra.setdefault("verb", record.UNSAID)
        note.extra.setdefault("when", note.written)
        note.extra.pop("by_hand", None)
        note.status = "canonical"
        note.reviewed_by = reviewer
        note.reviewed_at = now_iso()
        lifted = None
        # explicit supersession: archive the old note, link forward
        if note.supersedes:
            try:
                old = self.vault.read(note.supersedes)
                was = record.drawer_of(cfg, old)
                if old.status == "canonical" and record.DRAWERS.index(drawer) < record.DRAWERS.index(was):
                    lifted = (old.id, was)                # P-113 §1.4 · a lift: up a drawer, on this yes; the old slot points here
                old.status = "archived"
                old.body += f"\n\n> superseded by [[{note.id}]] on {now_iso()}"
                self.vault._place_canonical(old)
            except FileNotFoundError:
                pass  # superseded target already gone; link remains in frontmatter
        self.vault._place_canonical(note)
        self.ledger.record("memory.promote", "approved", reviewer, note_id, reason,
                           **({"ran_by": ran_by} if ran_by else {}),
                           **({"answered_by": answered_by} if answered_by else {}),   # the surface the answer came through: elicitation:<client> · terminal
                           door=door, verification=verification,                      # P-106: the yes's grade is on the receipt
                           yes=yes, receipt=receipt, drawer=drawer, **({"said": said[:300]} if said else {}),   # P-113 §1.2
                           **({"contact": note.extra["contact"]} if note.extra.get("contact") else {}))   # addendum C: S14's label rides the yes
        if lifted:
            self.ledger.record("memory.lift", drawer, reviewer, note_id, f"{lifted[1]} → {drawer}, from {lifted[0]}", source=lifted[0], receipt=receipt)
        if new_rules:
            from . import rules
            rules.write(self.vault, note.body, reviewer, "kept", "by-hand", note=note_id, answered_by=answered_by or "terminal",
                        door=door, verification=verification)
        self._render(note, reviewer)
        from . import indexfile
        if verification == "by-rule":                     # a rule's keep earns its author nothing: an agent cannot farm trust with it
            return note                                   # (the index and the backup's count follow once, after the whole run)
        indexfile.refresh(self.vault)
        # P-02: a promoted candidate is a verified success for its author in `stage` — unless Sentinel caught it.
        # A secret or an instruction-shaped line that a keyholder read, cleared and kept is a catch, not labor:
        # the note is canon, and its author earns nothing for having staged it (P-39b).
        if "\n> taint 'sentinel:" not in note.body:
            from . import trust
            trust.record(self.vault, note.author, "stage", "success" if verification == "verified" else "unverified", by=reviewer,
                         reason=f"promoted {note_id}" + (f": {reason}" if reason else "") + ("" if verification == "verified" else " (a yes relayed from the chat)"),
                         ref=note_id)
        from . import chest
        chest.notify(self.vault, "promote")    # THE CHEST (#129): a canon change is a copy event
        return note

    def render_path(self, note: Note):
        """Where this note's body renders on disk, or None: <vault>/<render.root>/<note.render>."""
        from .config import load_config
        root = (load_config(self.vault.root).get("render") or {}).get("root", "")
        rel = (note.extra or {}).get("render", "")
        if not root or not rel:
            return None
        return _os.path.normpath(_os.path.join(self.vault.root, root, rel))

    def _render(self, note: Note, reviewer: str) -> None:
        """RENDER-ON-PROMOTE (P-19): the file on disk is the rendered view of a
        promoted memory. The prior file's hash is ledgered BEFORE it is replaced —
        an overwrite is a receipt, never a loss."""
        import hashlib as _h
        path = self.render_path(note)
        if path is None:
            return
        from . import guard
        prior, archived = None, None
        if _os.path.exists(path):
            with open(path, "rb") as f:
                prior_bytes = f.read()
            prior = _h.sha256(prior_bytes).hexdigest()
            archived = guard.archive_prior(self.vault.root, note.extra.get("render", ""), prior_bytes)   # SUPERSESSION: the prior body is kept
        data = (note.body.rstrip("\n") + "\n").encode("utf-8")   # a rendered file ends with one newline
        _os.makedirs(_os.path.dirname(path), exist_ok=True)
        with guard.writable(self.vault.root, path):
            with open(path, "wb") as f:
                f.write(data)
        guard.relock_new(self.vault)
        self.ledger.record("memory.render", "rendered", reviewer, note.id, note.extra.get("render", ""),
                           prior_sha256=prior, new_sha256=_h.sha256(data).hexdigest(),
                           archived=(_os.path.relpath(archived, self.vault.root) if archived else None))

    def reject(self, note_id: str, reviewer: str, reason: str, ran_by: str | None = None, answered_by: str | None = None) -> Note:
        note = self.vault.read(note_id)
        if note.status != "staged":
            raise ValueError(f"{note_id} is not staged (status={note.status})")
        note.status = "rejected"
        note.reviewed_by = reviewer
        note.reviewed_at = now_iso()
        note.body += f"\n\n> REJECTED by {reviewer} on {now_iso()}: {reason}"
        # rejected notes are kept in staging with rejected status: rejections teach
        path = os.path.join(self.vault.root, "_staging", f"{note_id}.md")
        with open(path, "w") as f:
            f.write(note.to_markdown())
        door, verification = grade(answered_by)
        self.ledger.record("memory.promote", "rejected", reviewer, note_id, reason,
                           **({"ran_by": ran_by} if ran_by else {}),
                           **({"answered_by": answered_by} if answered_by else {}),   # the surface the answer came through: elicitation:<client> · terminal
                           door=door, verification=verification)
        from . import indexfile
        indexfile.refresh(self.vault)
        # P-02: a rejection is a recorded failure for the author in `stage` — rejections teach.
        from . import trust
        trust.record(self.vault, note.author, "stage", "failure", by=reviewer,
                     reason=f"rejected {note_id}: {reason}", ref=note_id)
        return note

    def strike(self, note_id: str, reviewer: str, reason: str, ran_by: str | None = None, answered_by: str | None = None) -> Note:
        """P-113 §3: the person's no to a note a rule kept. It leaves Memory for the archive, whole; nothing is deleted.
        A note a person kept themself is not struck this way: `rewind`, or a note that supersedes it."""
        n = self.vault.read(note_id)
        if n.status != "canonical" or not (n.extra or {}).get("yes", "").startswith("by-rule:") or n.id.startswith("digest-"):
            raise ValueError(f"{note_id} was not kept by a rule")
        n.status = "archived"
        n.body = n.body.rstrip() + f"\n\n> STRUCK by {reviewer} on {now_iso()}: {reason}"
        self.vault._place_canonical(n)
        door, verification = grade(answered_by)
        self.ledger.record("memory.strike", "struck", reviewer, note_id, reason, **({"ran_by": ran_by} if ran_by else {}),
                           answered_by=answered_by or "terminal", door=door, verification=verification)
        from . import indexfile
        indexfile.refresh(self.vault)
        return n

    # ---------------- provenance ----------------
    def provenance(self, note_id: str) -> dict:
        n = self.vault.read(note_id)
        chain = []
        cur = n
        seen = set()
        while cur.supersedes and cur.supersedes not in seen:
            seen.add(cur.supersedes)
            try:
                prev = self.vault.read(cur.supersedes)
            except FileNotFoundError:
                break
            chain.append({"id": prev.id, "title": prev.title,
                          "written": prev.written, "status": prev.status})
            cur = prev
        return {
            "id": n.id, "title": n.title, "author": n.author,
            "written": n.written, "source": n.source, "status": n.status,
            "reviewed_by": n.reviewed_by, "reviewed_at": n.reviewed_at,
            "partition": n.partition, "store": n.store,
            "supersession_chain": chain,
            "ledger": self.ledger.entries("memory.promote"),
        }
