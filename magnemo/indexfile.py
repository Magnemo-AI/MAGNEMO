"""magnemo.indexfile — THE INDEX (P-113 §2): one file the engine rebuilds and every read uses.

`_index/index.sqlite` (the standard library's sqlite3, full-text search over title, body, quotes and tags, and a column
for when, kept_at, drawer, store, partition, verb, yes, actor, supersedes, superseded_by, status). It is DERIVED: the
notes and the ledger are the record. Delete it and the next read builds it again; it never leaves this computer (the
chest does not copy it).

ALWAYS TRUE TO THE FILES. Every read first compares each note file's size and time with what the index holds and reads
again only what changed, so a note written by another agent, a hand edit or a restored copy is found by the next
question. A keep, a drop, a save and a rewind bring it up to date themselves.

IT HOLDS NO SECOND COPY OF A NOTE. A row is what a note says about itself; the text stays in the note's file and is read
from there when it is served. Two word tables, neither with the text in it: `whole` has every word of every note, once
(which notes hold a word, and how many do), and `ranked` has the first 32 KB of each note with the place of every word, to
choose the notes worth reading when hundreds match. A word past the 32 KB is still found.

SCORE = word match × drawer weight × freshness weight, times what the notes already carried (strength, the outcomes they
informed, a taint's penalty). The word match is BM25 over the notes the index's own search returned.
"""
from __future__ import annotations
import hashlib, math, os, re, secrets, sqlite3, time, unicodedata
from .safewrite import put
from . import record
from .config import load_config

FILE = "index.sqlite"
SHAPE = "3"                      # a different shape on disk is thrown away and built again
CANDIDATES = 400                 # the notes taken from the full-text search before the weights are applied
RANKED_CHARS = 32 * 1024         # how much of a note the ranking table takes; `whole` takes all of it
LONG_MOST = 100                  # at least this many long notes are read for a word that may sit past the ranked part
STALE_LEAST, STALE_SHARE = 64, 0.2   # words of notes that changed stay in the tables until this many; then it is built anew
K1, B = 1.5, 0.75
COLUMNS = ("id", "path", "mtime", "size", "title", "quotes", "tags", "when_", "when_text", "day", "written", "kept_at", "drawer",
           "store", "partition", "verb", "yes", "receipt", "actor", "source", "supersedes", "superseded_by", "status",
           "taint", "strength", "yield_w", "yield_l", "mark", "folded_into", "imported", "sha", "long")

_word = re.compile(r"[^\W_]+", re.UNICODE)


def path_of(vault) -> str:
    return os.path.join(vault.root, "_index", FILE)


def words(text: str) -> list:
    """The words of a text, the way the index's own tokenizer cuts them: letters and digits, no case, no accents."""
    t = unicodedata.normalize("NFKD", text or "")
    return _word.findall("".join(c for c in t if not unicodedata.combining(c)).lower())


def body_of(vault, rel: str) -> str:
    """A note's text, from its own file ('' when the file went away since the index looked)."""
    from .vault import Note
    try:
        with open(os.path.join(vault.root, rel), encoding="utf-8") as f:
            return Note.from_markdown(f.read()).body
    except (OSError, ValueError, UnicodeDecodeError):
        return ""


def _files(vault):
    """{path: (mtime, size)} of every note file: staging first, then every store (a store's copy wins over a ghost)."""
    out = {}
    dirs = [vault._staging_dir()] + [d for p in vault.partitions for _, d in vault.store_dirs(p)]
    for d in dirs:
        try:
            with os.scandir(d) as it:
                for e in it:
                    if e.name.endswith(".md") and e.name != "README.md" and e.is_file():
                        st = e.stat()
                        out[os.path.relpath(e.path, vault.root)] = (st.st_mtime_ns, st.st_size)
        except OSError:
            continue
    return out


class IndexFile:
    def __init__(self, vault):
        self.vault = vault
        self.db = None
        self.on_disk = True

    # ---------------- open
    def _open(self):
        if self.db is not None and (not self.on_disk or os.path.exists(path_of(self.vault))):
            return self.db
        self.close()
        p = path_of(self.vault)
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            gi = os.path.join(os.path.dirname(p), ".gitignore")     # a vault inside a repo, or copied by git: the index stays here
            if not os.path.exists(gi):
                put(gi, "index.sqlite*\n")
            self.db, self.on_disk = self._shape(p), True
            os.chmod(p, 0o600)
        except (sqlite3.DatabaseError, OSError):          # damaged, or not ours to write: throw it away once, else memory
            self.close()
            try:
                with open(p, "rb") as f:
                    odd = f.read(16) not in (b"SQLite format 3\0", b"")
                if odd:                                   # 0.7.2.3: no index of ours begins like this: it is put by, not removed
                    os.rename(p, p + ".aside-" + secrets.token_hex(4))
                else:
                    os.remove(p)
                self.db, self.on_disk = self._shape(p), True
            except (sqlite3.DatabaseError, OSError):
                self.db, self.on_disk = self._shape(":memory:"), False
        return self.db

    def _shape(self, p: str):
        db = sqlite3.connect(p, timeout=5.0, check_same_thread=False)
        try:
            db.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
            row = db.execute("SELECT v FROM meta WHERE k='shape'").fetchone()
            if row is None or row[0] != SHAPE:
                db.executescript(
                    "DROP TABLE IF EXISTS notes; DROP TABLE IF EXISTS words; DROP TABLE IF EXISTS vocab; DROP TABLE IF EXISTS stale;"
                    "DROP TABLE IF EXISTS ranked; DROP TABLE IF EXISTS whole;"
                    "CREATE TABLE notes (n INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT, path TEXT UNIQUE, mtime INTEGER, size INTEGER, title TEXT,"
                    " quotes TEXT, tags TEXT, when_ REAL, when_text TEXT, day TEXT, written TEXT, kept_at TEXT, drawer TEXT, store TEXT,"
                    " partition TEXT, verb TEXT, yes TEXT, receipt TEXT, actor TEXT, source TEXT, supersedes TEXT, superseded_by TEXT,"
                    " status TEXT, taint TEXT, strength REAL, yield_w INTEGER, yield_l INTEGER, mark TEXT, folded_into TEXT, imported TEXT, sha TEXT, long INTEGER);"
                    "CREATE INDEX notes_id ON notes(id); CREATE INDEX notes_day ON notes(day); CREATE INDEX notes_when ON notes(when_);"
                    "CREATE INDEX notes_sup ON notes(supersedes);"
                    "CREATE TABLE stale (n INTEGER PRIMARY KEY);"
                    "CREATE VIRTUAL TABLE ranked USING fts5(title, body, quotes, tags, content='',"
                    " tokenize='unicode61 remove_diacritics 2');"
                    "CREATE VIRTUAL TABLE whole USING fts5(text, content='', detail=none, tokenize='unicode61 remove_diacritics 2');"
                    "CREATE VIRTUAL TABLE vocab USING fts5vocab('whole', 'row');")
                db.execute("INSERT OR REPLACE INTO meta VALUES ('shape', ?)", (SHAPE,))
                db.commit()
        except sqlite3.DatabaseError:
            db.close()
            raise
        return db

    def close(self):
        if self.db is not None:
            try:
                self.db.close()
            except sqlite3.Error:
                pass
        self.db = None

    # ---------------- keep it true to the files
    def _row(self, rel: str, st: tuple, cfg: dict):
        """(the row, the note's text), or None when the file is not a note."""
        from .vault import Note
        try:
            with open(os.path.join(self.vault.root, rel), encoding="utf-8") as f:
                n = Note.from_markdown(f.read())
        except (OSError, ValueError, UnicodeDecodeError):
            return None
        x = n.extra or {}
        when = record.when_of(n)
        qs = "\n".join(q["text"] + ((" — " + q["who"]) if q.get("who") else "") for q in record.quotes_of(n))
        sha = hashlib.sha256("\0".join((n.title, n.body, qs, n.tags)).encode("utf-8", "replace")).hexdigest()
        return (n.id or os.path.basename(rel)[:-3], rel, st[0], st[1], n.title, qs, n.tags, record.epoch(when), when, record.day_of(when),
                n.written, n.reviewed_at if n.status in ("canonical", "archived") else "", record.drawer_of(cfg, n), n.store, n.partition,
                record.verb_of(n), x.get("yes", ""), x.get("receipt", ""), n.author, n.source, n.supersedes, "", n.status, n.taint,
                n.strength, n.yield_w, n.yield_l, x.get("mark", ""), x.get("folded_into", ""), x.get("imported", ""),
                sha, int(len(n.body) > RANKED_CHARS)), n.body

    def sync(self, fresh: bool = False) -> dict:
        """Bring the index up to the files. Returns {notes, read, gone, seconds}. `fresh` starts from nothing."""
        t0 = time.monotonic()
        for attempt in (1, 2):
            db = self._open()
            try:
                out = self._sync(db, fresh)
                out["seconds"] = time.monotonic() - t0
                return out
            except sqlite3.OperationalError as e:
                db.rollback()
                if "locked" not in str(e) and "busy" not in str(e):
                    raise
                self.close()                              # another process is writing it: this read builds its own, in memory
                self.db, self.on_disk = self._shape(":memory:"), False
            except sqlite3.DatabaseError:                 # damaged under us: it is derived, so throw it away
                self.close()
                if attempt == 1:
                    try:
                        os.remove(path_of(self.vault))
                    except OSError:
                        pass
        raise sqlite3.DatabaseError("the index could not be built")

    def _sync(self, db, fresh: bool) -> dict:
        import json
        cfg = load_config(self.vault.root)
        drawers = json.dumps(cfg.get("drawers"), sort_keys=True) + json.dumps(cfg.get("bootpack", {}).get("charter_tag"))
        was = db.execute("SELECT v FROM meta WHERE k='drawers'").fetchone()
        now = _files(self.vault)
        if fresh or (was and was[0] != drawers):          # the vault declared its drawers anew: every row says its drawer
            self._empty(db)
        have = {r[0]: (r[1], r[2]) for r in db.execute("SELECT path, mtime, size FROM notes")}
        gone = [p for p in have if p not in now]
        changed = [p for p, st in now.items() if have.get(p) != st]
        if gone or changed:
            # a note that only moved or was only stamped (a keep, a drop, an outcome) has the same words: its row keeps its number
            same, old = {}, gone + [p for p in changed if p in have]
            for rel in old:
                n, nid, sha = db.execute("SELECT n, id, sha FROM notes WHERE path=?", (rel,)).fetchone()
                same.setdefault((nid, sha), []).append(n)
                db.execute("DELETE FROM notes WHERE n=?", (n,))
            for rel in changed:
                got = self._row(rel, now[rel], cfg)
                if got is None:                           # not a note: remembered by its time, so it is read once
                    row = ("", rel, now[rel][0], now[rel][1]) + ("",) * (len(COLUMNS) - 4)
                    row = tuple(None if c in ("when_", "strength", "yield_w", "yield_l", "long") else v for c, v in zip(COLUMNS, row))
                    row, body = tuple("not-a-note" if c == "status" else v for c, v in zip(COLUMNS, row)), ""
                else:
                    row, body = got
                r = dict(zip(COLUMNS, row))
                n = (same.get((r["id"], r["sha"])) or [None]).pop() if r["sha"] else None
                cur = db.execute("INSERT INTO notes (n,%s) VALUES (?,%s)" % (",".join(COLUMNS), ",".join("?" * len(COLUMNS))), (n,) + row)
                if n is None and r["sha"]:
                    db.execute("INSERT INTO ranked(rowid, title, body, quotes, tags) VALUES (?,?,?,?,?)",
                               (cur.lastrowid, r["title"], body[:RANKED_CHARS], r["quotes"], r["tags"]))
                    db.execute("INSERT INTO whole(rowid, text) VALUES (?,?)",
                               (cur.lastrowid, "\n".join((r["title"], body, r["quotes"], r["tags"]))))
            db.executemany("INSERT OR IGNORE INTO stale VALUES (?)",
                           [(n,) for (_, sha), ns in same.items() if sha for n in ns])
            stale = db.execute("SELECT COUNT(*) FROM stale").fetchone()[0]
            if stale > max(STALE_LEAST, STALE_SHARE * len(now)):
                return self._sync(db, True)
            if len(changed) > 200:
                for t in ("ranked", "whole"):
                    db.execute("INSERT INTO %s(%s) VALUES ('optimize')" % (t, t))
            db.execute("UPDATE notes SET superseded_by=COALESCE((SELECT m.id FROM notes m WHERE m.supersedes=notes.id"
                       " AND m.status IN ('canonical','archived') ORDER BY m.kept_at DESC LIMIT 1), '')"
                       " WHERE id IN (SELECT supersedes FROM notes WHERE supersedes!='') OR superseded_by!=''")
        if gone or changed or fresh or was is None or was[0] != drawers:
            db.execute("INSERT OR REPLACE INTO meta VALUES ('drawers', ?)", (drawers,))
            db.execute("INSERT OR REPLACE INTO meta VALUES ('synced', ?)", (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),))
            db.commit()
        return {"notes": len(now), "read": len(changed), "gone": len(gone)}

    @staticmethod
    def _empty(db):
        db.execute("DELETE FROM notes")
        db.execute("DELETE FROM stale")
        for t in ("ranked", "whole"):
            db.execute("INSERT INTO %s(%s) VALUES ('delete-all')" % (t, t))

    # ---------------- reads
    def rows(self, where: str = "1", args: tuple = (), order: str = "when_, id", limit: int | None = None) -> list:
        """Rows as dicts, without the text (`body_of` reads it). A ghost (a staging copy of a note a store already holds) is never one of them."""
        cur = self.db.execute(
            "SELECT %s FROM notes WHERE status!='not-a-note' AND (%s) AND NOT (path LIKE '\\_staging/%%' ESCAPE '\\' AND EXISTS"
            " (SELECT 1 FROM notes g WHERE g.id=notes.id AND g.path!=notes.path AND g.path NOT LIKE '\\_staging/%%' ESCAPE '\\'))"
            " ORDER BY %s%s" % (",".join(COLUMNS), where, order, "" if limit is None else " LIMIT %d" % limit), args)
        return [dict(zip(COLUMNS, r)) for r in cur.fetchall()]

    def meta(self, k: str) -> str:
        r = self.db.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return r[0] if r else ""

    def match(self, query: str, where: str, args: tuple, k: int, now: float | None = None) -> list:
        """The notes that share a word with the query, scored: [(score, row)], best first. `where` walls them (partition,
        status) before anything is scored."""
        q = list(dict.fromkeys(w for w in words(query) if len(w) > 1))[:40]
        if not q:
            return []
        db, expr = self.db, " OR ".join('"%s"' % w for w in q)
        total = db.execute("SELECT COUNT(*) FROM notes WHERE status!='not-a-note'").fetchone()[0] or 1
        stale = db.execute("SELECT 1 FROM stale LIMIT 1").fetchone()
        df = {}
        for w in q:
            df[w] = (db.execute("SELECT doc FROM vocab WHERE term=?", (w,)).fetchone() or (0,))[0]
            if df[w] and stale:
                df[w] -= db.execute("SELECT COUNT(*) FROM whole WHERE whole MATCH ? AND +rowid IN (SELECT n FROM stale)", ('"%s"' % w,)).fetchone()[0]
        # `+rowid`: without the plus SQLite looks the words up again for every note (5,000 notes: 3 s; with it, 11 ms)
        inside = "+rowid IN (SELECT n FROM notes WHERE %s)"
        best = [r[0] for r in db.execute("SELECT rowid FROM ranked WHERE ranked MATCH ? AND %s ORDER BY rank LIMIT %d"
                                         % (inside % where, CANDIDATES), (expr,) + tuple(args))]
        room, have = max(CANDIDATES - len(best), LONG_MOST), set(best)
        for w in sorted((w for w in q if df[w]), key=lambda w: (df[w], w)):      # the rarest word first: a word past the ranked part
            for (n,) in db.execute("SELECT rowid FROM whole WHERE whole MATCH ? AND %s ORDER BY rowid DESC"
                                   % (inside % ("long=1 AND (%s)" % where)), ('"%s"' % w,) + tuple(args)):
                if n not in have and room > 0:
                    have.add(n)
                    best.append(n)
                    room -= 1
        rows = self.rows("n IN (%s)" % ",".join(map(str, best))) if best else []
        for r in rows:
            r["body"] = body_of(self.vault, r["path"])
        docs = [words(" ".join((r["title"], r["body"], r["quotes"], r["tags"]))) for r in rows]
        avg = (sum(len(d) for d in docs) / len(docs)) if docs else 1.0
        cfg = load_config(self.vault.root)
        now = time.time() if now is None else now
        out = []
        for r, doc in zip(rows, docs):
            s = 0.0
            for w in q:
                f = doc.count(w)
                if f:
                    idf = math.log(1 + (max(total - df[w], 0) + 0.5) / (df[w] + 0.5))
                    s += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * len(doc) / (avg or 1.0)))
            if s <= 0:
                continue
            s *= drawer_weight(cfg, r["drawer"]) * freshness(cfg, r["when_"], now)
            s *= max(r["strength"] or 0.0, 0.05) * (1.0 + (r["yield_w"] or 0)) / (1.0 + (r["yield_l"] or 0)) * (0.4 if r["taint"] else 1.0)
            out.append((s, r))
        out.sort(key=lambda x: (-x[0], x[1]["id"]))
        return out[:k]


def _num(v, d):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def drawer_weight(cfg: dict, drawer: str) -> float:
    return _num(((cfg.get("index") or {}).get("drawer_weights") or {}).get(drawer), 1.0)


def freshness(cfg: dict, when, now: float) -> float:
    """§5: hot, warm or cold by the note's own `when`. A weight in the ranking and nothing else."""
    f = (cfg.get("index") or {}).get("freshness") or {}
    if when is None:
        return _num(f.get("warm"), 0.7)
    days = (now - float(when)) / 86400.0
    if days <= _num(f.get("hot_days"), 90):
        return _num(f.get("hot"), 1.0)
    return _num(f.get("warm"), 0.7) if days <= _num(f.get("warm_days"), 365) else _num(f.get("cold"), 0.5)


def refresh(vault) -> None:
    """After a keep, a drop, a save or a rewind. The index is never the record: a failure here costs the act nothing."""
    x = IndexFile(vault)
    try:
        x.sync()
    except Exception as e:  # noqa: BLE001
        import sys
        sys.stderr.write("[magnemo] the index was not refreshed (the next read does it): %s\n" % e)
    finally:
        x.close()
