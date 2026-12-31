"""magnemo.vault — Layer 1: the vault substrate.

Plain markdown notes with provenance frontmatter, arranged in the six-store
partitioned tree from the SVTech Orchestration Blueprint. Editable by hand in any editor (the files are yours); machine-accessed
through this module only.

Zero dependencies. The frontmatter format is a strict, tiny YAML subset that
we fully control (key: value, one per line) so parsing is exact and safe.
"""
from __future__ import annotations
import os, re, json, sys, time, hashlib
from .safewrite import put
from dataclasses import dataclass, field, asdict
from . import record

# ---------------------------------------------------------------- structure
PARTITIONS = ("dev", "ops", "shared")
STORES = {
    "dev":    ("notes", "playbooks", "decisions", "debt"),
    "ops":    ("notes", "playbooks", "clients", "decisions", "style"),
    "shared": ("tickets", "changelog"),
}
SYSTEM_DIRS = ("_staging", "_index", "_ledger", "_config")
OUR_NAMES = ("_index/index.sqlite", "_index/INDEX.md", "_index/BOOT_PACK.md", "_index/guard.json", "_index/archive", "_index/chest",
             "_config/chest.json", "_config/mounts.json", "_ledger/chest.jsonl", "_ledger/retrievals.jsonl", "_ledger/costs.jsonl")
CHARTER_DIR = "charter"                                   # P-113 §3: charter/rules.md, the rules the person kept

VALID_STATUS = ("staged", "canonical", "rejected", "archived", "receipt")   # P-104: a seat's report, filed; asks nothing

FM_OPEN = "---"
FM_KEYS = ("id", "title", "author", "written", "source", "status",
           "reviewed_by", "reviewed_at", "supersedes", "partition", "store",
           "strength", "tags", "taint", "yield_w", "yield_l",
           "impact", "salience", "salience_components")

_fence_re = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
_slug_re = re.compile(r"[^a-z0-9]+")


def slugify(text: str, maxlen: int = 60) -> str:
    s = _slug_re.sub("-", text.lower()).strip("-")
    return s[:maxlen] or "note"


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ---------------------------------------------------------------- note model
@dataclass
class Note:
    id: str
    title: str
    author: str            # agent name or "founder"
    written: str           # ISO timestamp
    source: str            # run id / gate id / "manual"
    status: str            # staged | canonical | rejected | archived | receipt
    partition: str         # dev | ops | shared
    store: str             # knowledge | playbooks | ...
    body: str = ""
    reviewed_by: str = ""
    reviewed_at: str = ""
    supersedes: str = ""   # id of the note this replaces, if any
    strength: float = 1.0  # retrieval-strength (Phase 2 dynamics; recorded now)
    tags: str = ""         # comma-separated
    taint: str = ""        # non-empty = untrusted lineage (source label); HEREDITARY
    yield_w: int = 0       # Telos: outcomes this note informed that were approved
    yield_l: int = 0       # Telos: outcomes this note informed that were denied/failed
    impact: str = "info"   # KAIROS: declared impact class (security|money|correctness|process|info)
    salience: float = -1.0  # KAIROS: computed at stage time; -1 = unscored (legacy)
    salience_components: str = ""  # KAIROS: JSON dict of raw components (auditable)
    extra: dict = field(default_factory=dict)  # unknown frontmatter keys, preserved verbatim on rewrite

    # -------- serialization: markdown w/ frontmatter --------
    def to_markdown(self) -> str:
        lines = [FM_OPEN]
        d = asdict(self)
        body = d.pop("body")
        extra = d.pop("extra") or {}
        for k in FM_KEYS:
            v = d.get(k, "")
            if isinstance(v, float):
                v = f"{v:.4f}"
            if isinstance(v, bool):
                v = str(v).lower()
            lines.append(f"{k}: {record.one_line(v)}")
        for k in sorted(extra):  # unknown keys survive the roundtrip
            lines.append(f"{record.one_line(k)}: {record.one_line(extra[k])}")
        lines.append(FM_OPEN)
        lines.append("")
        lines.append(f"# {record.one_line(self.title)}")
        lines.append("")
        lines.append(body.rstrip() + "\n")
        return "\n".join(lines)

    @staticmethod
    def from_markdown(text: str) -> "Note":
        if not text.startswith(FM_OPEN):
            raise ValueError("note missing frontmatter")
        m = _fence_re.match(text)                         # the fence is a line of its own: a value may hold "---"
        if m:
            fm, rest = m.group(1), text[m.end():]
        else:
            try:
                _, fm, rest = text.split(FM_OPEN, 2)
            except ValueError:
                raise ValueError("malformed frontmatter fence")
        meta: dict = {}
        for line in fm.strip().splitlines():
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
        body = rest.lstrip("\n")
        # strip the H1 title line if present (it's derived)
        if body.startswith("# "):
            body = body.split("\n", 1)[1] if "\n" in body else ""
        return Note(
            id=meta.get("id", ""),
            title=meta.get("title", ""),
            author=meta.get("author", "unknown"),
            written=meta.get("written", ""),
            source=meta.get("source", ""),
            status=meta.get("status", "staged"),
            partition=meta.get("partition", ""),
            store=meta.get("store", ""),
            reviewed_by=meta.get("reviewed_by", ""),
            reviewed_at=meta.get("reviewed_at", ""),
            supersedes=meta.get("supersedes", ""),
            strength=float(meta.get("strength", "1.0") or 1.0),
            tags=meta.get("tags", ""),
            taint=meta.get("taint", ""),
            yield_w=int(meta.get("yield_w", "0") or 0),
            yield_l=int(meta.get("yield_l", "0") or 0),
            impact=meta.get("impact", "info") or "info",
            salience=float(meta.get("salience", "-1.0") or -1.0),
            salience_components=meta.get("salience_components", ""),
            extra={k: v for k, v in meta.items() if k not in FM_KEYS},
            body=body.strip("\n"),
        )


# ---------------------------------------------------------------- the vault
_THE_PERSONS = ("title", "tags", "author", "source", "written", "impact")      # what a keep leaves as it was in the draft


class Vault:
    """Filesystem operations on a Magnemo vault. All paths validated; no
    traversal outside the vault root, ever."""

    def __init__(self, root: str):
        self.root = os.path.abspath(root)
        self._shape = None

    # -------- the vault's shape: partitions and stores, declared by the vault --------
    @property
    def stores(self) -> dict:
        if self._shape is None:
            from .config import load_config
            pm = load_config(self.root).get("partitions") or {}
            self._shape = {p: tuple(s) for p, s in pm.items()} if pm else {p: tuple(s) for p, s in STORES.items()}
        return self._shape

    @property
    def partitions(self) -> tuple:
        return tuple(self.stores.keys())

    def scopes(self) -> dict:
        from .config import load_config
        return load_config(self.root).get("scopes") or {}

    def store_name(self, partition: str, store: str) -> str:
        """The store as this vault declares it. `notes` and `knowledge` are one store (P-113 §1.1): either word is
        answered with the one the vault has. Any other name comes back as it was given."""
        have = self.stores.get(partition, ())
        if store in have:
            return store
        other = record.STORE_ALIASES.get(store)
        return other if other in have else store

    def store_dirs(self, partition: str) -> list:
        """[(store, folder)] for every folder this partition's notes may sit in: each declared store, and the other
        name of `notes` where that folder is on disk (a vault made before the rename, or with no config of its own)."""
        out = []
        for s in self.stores.get(partition, ()):
            out.append((s, os.path.join(self.root, partition, s)))
            other = record.STORE_ALIASES.get(s)
            if other and other not in self.stores[partition]:
                d = os.path.join(self.root, partition, other)
                if os.path.isdir(d):
                    out.append((s, d))
        return out

    def default_target(self, prefer: tuple = ("dev", "notes")) -> tuple:
        """Where engine-written notes land in THIS vault: the preferred
        partition/store if the vault declares it, else its first partition and
        that partition's first store. Engine writers never assume the trio."""
        p, s = prefer
        if p in self.partitions and self.store_name(p, s) in self.stores[p]:
            return p, self.store_name(p, s)
        p0 = self.partitions[0]
        return p0, self.stores[p0][0]

    def resolve_scope(self, names) -> tuple:
        """Comma list of partitions and/or scope aliases → tuple of partitions."""
        out = []
        for n in names:
            n = n.strip()
            if not n:
                continue
            if n in self.partitions:
                out.append(n)
            elif n in self.scopes():
                out.extend(p for p in self.scopes()[n] if p in self.partitions)
        return tuple(dict.fromkeys(out))

    # -------- lifecycle --------
    def init(self) -> None:
        # P-108 §1.5 · THE MOUNT IS ADDITIVE: a folder that already holds the person's files when it first becomes a
        # vault (an Obsidian vault, a project) gets only MAGNEMO's own folders; the README goes in _index/, each
        # store's folder is made at its first keep, and the config says so (stores_on_first_keep). A new, empty folder
        # gets the whole shape, as before; a re-init keeps whichever the vault began with.
        existed = os.path.isdir(os.path.join(self.root, "_staging"))
        ours = set(SYSTEM_DIRS) | ({CHARTER_DIR} if self._our_charter() else set()) | {".DS_Store"} | set(self.partitions)   # a vault being repaired or restored is ours
        try:
            theirs = [x for x in os.listdir(self.root) if x not in ours and not self._our_readme(x)]
        except FileNotFoundError:
            theirs = []
        if not existed:
            self._not_over_theirs()
        for d in SYSTEM_DIRS:
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        from .config import ensure_config, load_config, set_key
        ensure_config(self.root)
        lazy = load_config(self.root).get("stores_on_first_keep") is True
        if not existed and theirs and not lazy:
            set_key(self.root, "stores_on_first_keep", True)
            lazy = True
        self._shape = None
        if not lazy:
            for p in self.partitions:
                for s in self.stores[p]:
                    os.makedirs(os.path.join(self.root, p, s), exist_ok=True)
        readme = os.path.join(self.root, "_index" if lazy else "", "README.md")
        if not os.path.exists(readme):
            put(readme, VAULT_README)

    def _not_over_theirs(self) -> None:
        """0.7.2.3: a folder that is not a vault yet and has a file under a name MAGNEMO writes is refused, untouched."""
        if os.path.isfile(os.path.join(self.root, "_config", "magnemo.json")) or os.path.isfile(os.path.join(self.root, "_ledger", "trust_ledger.jsonl")):
            return                                        # a vault being restored or repaired
        for rel in OUR_NAMES:
            if os.path.lexists(os.path.join(self.root, *rel.split("/"))):
                raise ValueError(f"{self.root} already has a file of yours at {rel}, a name MAGNEMO writes to. Nothing was changed. "
                                 "Rename it, or pick another folder.")

    def _our_charter(self) -> bool:
        """A charter/ folder with MAGNEMO's own rules file in it, not one the person had."""
        try:
            with open(os.path.join(self.root, CHARTER_DIR, "rules.md")) as f:
                return f.read(12).startswith("---\nid: rule")
        except (OSError, UnicodeDecodeError):
            return False

    def _our_readme(self, name: str) -> bool:
        if name != "README.md":
            return False
        try:
            with open(os.path.join(self.root, name)) as f:
                return f.read() == VAULT_README
        except OSError:
            return False

    def exists(self) -> bool:
        return os.path.isdir(os.path.join(self.root, "_staging"))

    # -------- path discipline --------
    def _canonical_dir(self, partition: str, store: str) -> str:
        if partition not in self.partitions:
            raise ValueError(f"unknown partition: {partition} (this vault declares: {', '.join(self.partitions)})")
        store = self.store_name(partition, store)
        if store not in self.stores[partition]:
            raise ValueError(f"store '{store}' not valid in partition '{partition}' (valid: {', '.join(self.stores[partition])})")
        d = os.path.join(self.root, partition, store)
        if not os.path.isdir(d):                          # the folder an older vault already has, under its other name
            d = next((x for s, x in self.store_dirs(partition) if s == store and os.path.isdir(x)), d)
        return d

    def _staging_dir(self) -> str:
        return os.path.join(self.root, "_staging")

    def _safe(self, path: str) -> str:
        ap = os.path.abspath(path)
        if not ap.startswith(self.root + os.sep) and ap != self.root:
            raise PermissionError("path escapes vault root")
        return ap

    # -------- id --------
    def new_id(self, title: str) -> str:
        h = hashlib.sha1(f"{title}{time.time_ns()}".encode()).hexdigest()[:8]
        return f"{time.strftime('%Y%m%d')}-{slugify(title, 40)}-{h}"

    # -------- write (ALWAYS to staging) --------
    def stage(self, note: Note) -> str:
        """Agent-facing write. Notes land in _staging/ only. Promotion to a
        canonical store is a separate, keyholder-gated act (governance.promote)."""
        self._canonical_dir(note.partition, note.store)  # validate target early
        note.store = self.store_name(note.partition, note.store)
        note.status = "staged"
        path = self._safe(os.path.join(self._staging_dir(), f"{note.id}.md"))
        put(path, note.to_markdown())
        return path

    # -------- read --------
    def read(self, note_id: str) -> Note:
        p = self.find(note_id)
        if p is None:
            raise FileNotFoundError(note_id)
        with open(p) as f:
            return Note.from_markdown(f.read())

    def find(self, note_id: str):
        """Locate a note by id. PRECEDENCE IS DELIBERATE: canonical stores are
        searched before _staging, so if a stale staging copy ever reappears
        (a VCS checkout restoring a consumed file — the 2026-08-20 ghost),
        canon wins and the result does not depend on directory walk order."""
        fname = f"{note_id}.md"
        for p in self.partitions:
            for _, d in self.store_dirs(p):
                cand = os.path.join(d, fname)
                if os.path.exists(cand):
                    return cand
        cand = os.path.join(self._staging_dir(), fname)
        if os.path.exists(cand):
            return cand
        return None

    def _canonical_ids(self) -> set:
        out = set()
        for p in self.partitions:
            for _, d in self.store_dirs(p):
                if os.path.isdir(d):
                    out.update(f[:-3] for f in os.listdir(d) if f.endswith(".md") and f != "README.md")
        return out

    def ghosts(self) -> list:
        """Ids present in _staging that ALSO exist in a canonical store. A
        ghost is never an active candidate; it is a stale copy to be removed
        by a person (or VCS). Reported, never silently deleted."""
        canon = self._canonical_ids()
        d = self._staging_dir()
        return sorted(f[:-3] for f in os.listdir(d) if f.endswith(".md") and f[:-3] in canon)

    # -------- listings --------
    def staged(self) -> list:
        """Notes in _staging. Ghosts (ids already canonical) are excluded —
        a promoted note can never re-enter the review queue, the boot pack's
        top-N, or rescore by way of a stale file. See ghosts()."""
        out = []
        d = self._staging_dir()
        canon = self._canonical_ids()
        for fname in sorted(os.listdir(d)):
            if fname.endswith(".md") and fname[:-3] not in canon:
                with open(os.path.join(d, fname)) as f:
                    try:
                        out.append(Note.from_markdown(f.read()))
                    except ValueError:
                        # a stray non-note file must never brick the queue or
                        # the MCP server boot; reported, never silently eaten
                        sys.stderr.write(f"[magnemo] _staging/{fname}: not a note (no frontmatter) — skipped\n")
        return out

    def canonical(self, partition: str | None = None) -> list:
        out = []
        parts = [partition] if partition else list(self.partitions)
        for p in parts:
            for _, d in self.store_dirs(p):
                if not os.path.isdir(d):
                    continue
                for fname in sorted(os.listdir(d)):
                    if fname.endswith(".md") and fname != "README.md":
                        with open(os.path.join(d, fname)) as f:
                            try:
                                n = Note.from_markdown(f.read())
                            except ValueError:
                                continue
                            if n.status == "canonical":
                                out.append(n)
        return out

    # -------- internal move used by governance --------
    def _place_canonical(self, note: Note) -> str:
        from . import guard
        d = self._canonical_dir(note.partition, note.store)
        os.makedirs(d, exist_ok=True)                    # a store's folder is made at its first keep (P-108 §1.5)
        path = self._safe(os.path.join(d, f"{note.id}.md"))
        self._keep_hand(path)
        with guard.writable(self.root, path):
            put(path, note.to_markdown())
        sp = os.path.join(self._staging_dir(), f"{note.id}.md")
        if os.path.exists(sp):
            self._keep_hand(sp, note)
            os.remove(sp)
        return path

    def _keep_hand(self, path: str, now: "Note | None" = None) -> None:
        """0.7.2.3: a note a hand has changed in a way the engine would not write back (a list under `aliases:`, a comment,
        another first heading) has its bytes kept in _index/archive/ before the engine writes it. With `now`: a waiting copy
        that goes, when its words are not in the kept note."""
        try:
            with open(path, "rb") as f:
                was = f.read()
        except FileNotFoundError:
            return
        try:
            n = Note.from_markdown(was.decode("utf-8"))
            same = n.to_markdown().encode("utf-8") == was.replace(b"\r\n", b"\n")
        except ValueError:
            n, same = None, False
        if same and (now is None or (n.body.strip() in now.body and all(getattr(n, x) == getattr(now, x) for x in _THE_PERSONS))):
            return
        from . import guard
        guard.archive_prior(self.root, os.path.relpath(path, self.root).replace(os.sep, "/"), was)

    def rewrite(self, note: Note) -> str:
        """Overwrite an existing note wherever it lives (yield/taint updates)."""
        p = self.find(note.id)
        if p is None:
            raise FileNotFoundError(note.id)
        p = self._safe(p)
        with open(p) as f:
            try:
                changed = record.frozen(Note.from_markdown(f.read()), note)
            except ValueError:
                changed = ""
        if changed:                                       # P-113 §1.2: the record form never changes after the keep
            raise ValueError(f"{note.id}: '{changed}' does not change after the keep")
        from . import guard
        self._keep_hand(p)
        with guard.writable(self.root, p):
            put(p, note.to_markdown())
        return p


VAULT_README = """# Magnemo Vault

This folder is a Magnemo memory vault — the canonical memory, owned by you, of an
agentic operation, governed by the Magnemo Protocol.

- Everything is plain markdown. View it in any editor; you own the files.
- `dev/ ops/ shared/` are the partitions; folders inside are the stores.
- `_staging/` holds agent writes awaiting your review. Review with:
      python -m magnemo.cli review
- Never hand-edit `_index/` or `_ledger/` (machine-managed).
- Every note's frontmatter is its provenance. Provenance is the file format.
"""
