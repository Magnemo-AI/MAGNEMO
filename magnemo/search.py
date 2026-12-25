"""magnemo.search — Layer 2: retrieval, over THE INDEX (P-113 §2). Zero dependencies.

Memory first: the notes the person's yes made Memory (kept by hand, in a batch, or by a rule they keep), and the notes a
day's digest folded in, which stay whole behind it. After them, marked `staged`, the calling agent's own notes that
nobody has answered yet: what it wrote is its to read back; it is not Memory, and no other agent is served it.

A retrieval is a receipt: its rid is what `magnemo outcome` credits or debits when the action resolves.
"""
from __future__ import annotations
import hashlib, json, os, threading, time
from .indexfile import IndexFile, words
from .vault import Vault

# Memory, as retrieval reads it: canonical, or folded into a digest that is still Memory
MEMORY = ("(status='canonical' OR (status='archived' AND folded_into!='' AND EXISTS"
          " (SELECT 1 FROM notes d WHERE d.id=notes.folded_into AND d.status='canonical')))")
DIGEST = "digest-"
STAGED_MOST = 10                 # the agent's own staged notes at the tail of one answer


def tokenize(text: str) -> list:
    return [w for w in words(text) if len(w) > 1]


def wall(partition=None, partitions=None, drawer=None) -> tuple:
    """(sql, args) for the partition wall and the drawer asked for."""
    sql, args = [], []
    if partition is not None:
        sql.append("partition=?"); args.append(partition)
    if partitions is not None:
        sql.append("partition IN (%s)" % ",".join("?" * len(partitions)) if partitions else "0")
        args += list(partitions)
    if drawer:
        sql.append("drawer=?"); args.append(drawer)
    return " AND ".join(sql) or "1", tuple(args)


class Index:
    def __init__(self, vault: Vault):
        self.vault = vault
        self.file = IndexFile(vault)
        self.lock = threading.RLock()

    def rebuild(self, partition: str | None = None, include_staged: bool = False, partitions: tuple | None = None) -> int:
        """Bring the index up to the files; returns how many notes are Memory inside the wall (with the staged ones, if asked)."""
        with self.lock:
            self.file.sync()
            w, a = wall(partition, partitions)
            st = "(status='canonical'" + (" OR status='staged')" if include_staged else ")")
            return len(self.file.rows(st + " AND " + w, a))

    def search(self, query: str, k: int = 5, partition: str | None = None,
               max_chars: int = 240, include_tainted: bool = True,
               agent: str = "agent", log_receipt: bool = True,
               partitions: tuple | None = None, log_cost: bool = True,
               staged_for: str | None = None, drawer: str | None = None) -> dict:
        """{"rid", "results", "payload_chars", "payload_bytes"}. `staged_for` adds, at the tail, the staged notes that
        agent wrote (never a held one), each marked; `drawer` looks in one drawer only."""
        with self.lock:
            self.file.sync()
            w, a = wall(partition, partitions, drawer)
            clean = "" if include_tainted else " AND (taint='' OR actor='sentinel')"     # P-74b: the alarm is never withheld
            hits = self.file.match(query, MEMORY + clean + " AND " + w, a, max(k * 3, k + 20))
            whole = {r["folded_into"] for _, r in hits if r["folded_into"]}
            hits = [(s, r) for s, r in hits if r["id"] not in whole][:k]                  # a day's digest stands aside for its own notes
            own = []
            if staged_for:
                own = self.file.match(query, "status='staged' AND taint='' AND actor=? AND " + w, (staged_for,) + a, max(STAGED_MOST, k))
        results, chars = [], 0
        for s, r in hits + own:
            snip = r["body"] if len(r["body"]) <= max_chars else r["body"][:max_chars] + "\u2026"
            chars += len(snip) + len(r["title"])
            d = {"id": r["id"], "title": r["title"], "score": round(s, 3), "partition": r["partition"], "store": r["store"],
                 "yield": f"+{r['yield_w'] or 0}/-{r['yield_l'] or 0}", "snippet": snip}
            if r["taint"]:
                d["taint"] = r["taint"]
            if r["status"] == "staged":
                d["status"] = "staged"
            elif r["folded_into"]:
                d["status"] = "in the day's digest"
            results.append(d)
        rid = hashlib.sha1(f"{query}{time.time_ns()}".encode()).hexdigest()[:10]
        payload_bytes = len(json.dumps(results).encode("utf-8"))
        if log_receipt and results:
            self._receipt(rid, agent, query, [r["id"] for r in results], chars)
        if log_receipt and log_cost:
            # Foresight counters (#13): every payload served is measured. (log_cost=False lets a caller that re-renders
            # the payload — the MCP budget step — log the bytes it actually serves.)
            from . import foresight
            foresight.log_cost(self.vault, "retrieval", payload_bytes,
                               {"rid": rid, "agent": agent, "k": k, "results": len(results)})
        return {"rid": rid, "results": results, "payload_chars": chars, "payload_bytes": payload_bytes}

    def _receipt(self, rid, agent, query, note_ids, chars):
        d = os.path.join(self.vault.root, "_ledger")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "retrievals.jsonl"), "a") as f:
            f.write(json.dumps({"rid": rid, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                "agent": agent, "query": query, "note_ids": note_ids,
                                "payload_chars": chars}) + "\n")
