"""magnemo.door — THE DOOR (P-105, 0.7.0): your vault, your address.

The same tools and the same yes over the MCP Streamable HTTP transport, so a remote MCP client (Claude Code,
Claude Desktop, an API connector; a claude.ai custom connector with the key under Request headers; OAuth rides
0.7.2) can reach the person's own vault. Nothing of ours in
between: no account, no relay, no server of ours. The vault stays on the person's computer in plain files; the door
is a process they start (`magnemo door open`) and can kill (`magnemo door close`).

SECURITY, in the order the door checks it on every request:
- The server binds 127.0.0.1 and nothing else. The public address is a tunnel the person runs (cloudflared or
  ngrok; `door open` prints the command). A request a tunnel marks as plain http (`X-Forwarded-Proto`) is refused.
- `Origin`, when sent, must be on the allow-list: the hosted clients below plus `origins` in `door.toml`. 403.
- A key per client, in the header: `Authorization: Bearer <key>`. `magnemo door key new --for <name>` mints one
  (32 random bytes, shown once, kept only as its SHA-256, outside the vault). No key, a wrong key, a revoked or
  suspended key: 401 and no body. Keys never appear in logs, receipts or the vault.
- A scope per key (0.7.1), declared when it is made: `--scope read` or `--scope write` (the default), and
  `--partitions <a,b>` (default: every partition; on a strict vault, the Charter only). A read key is offered the three
  tools that read (retrieve, bootpack, pending) and nothing else; a write tool asked through it, by any of its names,
  is refused and ledgered before the tool is looked up. A key made before 0.7.1 is a write key on every partition.
- Rate limits per key (`door.toml`): requests a minute and stages an hour. Over: 429, no body. Three times over in
  an hour suspends the key until `magnemo door key resume <name>`.
- Sentinel before stage: a stage through the door is the MCP stage, swept in full (secrets, S1–S13) before anything
  is written; a flagged one lands held or tainted beside its alert, exactly as a local one. Nothing through the door
  can promote: a `yes` (or any keyholder's verb) asked through the door is refused with the yes check's own line, and
  the yes is drawn in the person's client (elicitation, P-100) or typed at their terminal (P-97).
- Logs without content: `_ledger/door.log`, one line per request: when, which key's name, which verb, the result
  code, the bytes. Never a note's text, never a key. A stage through the door has `door: <key name>` as its source.
- The kill switch: `magnemo door close` ends the process and invalidates every key; a request after it gets a
  refused connection.
"""
from __future__ import annotations
import collections, hashlib, hmac, json, os, queue, re, secrets, signal, sys, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

from .vault import Vault, now_iso

DEFAULT_PORT = 7777
HOST = "127.0.0.1"
PATH = "/mcp"
MAX_BODY = 1 << 20
KNOWN_ORIGINS = ("https://claude.ai",)
KEY_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
KEY_PREFIX = "mgd_"
STRIKES_TO_SUSPEND = 3
DEFAULTS = {"port": DEFAULT_PORT, "origins": [], "requests_per_minute": 60, "stages_per_hour": 30, "tunnel": "cloudflared"}
DOOR_TOML = """# The door (magnemo door open): your vault, at an address you own. Edit, then close and open the door again.
port = {port}
# Browser origins allowed besides the one hosted client Magnemo knows (claude.ai). A request that sends
# an Origin not on either list is refused.
origins = []
# Per key. Over the limit a request is refused (429); three times over in an hour suspends the key
# until: magnemo door key resume <name>
requests_per_minute = {requests_per_minute}
stages_per_hour = {stages_per_hour}
# The tunnel `door open` prints the command for: cloudflared or ngrok (neither is bundled).
tunnel = "{tunnel}"
"""
TUNNEL_CMD = {"cloudflared": "cloudflared tunnel --url http://127.0.0.1:{port}",
              "ngrok": "ngrok http 127.0.0.1:{port}"}


class DoorError(Exception):
    """Plain English, every time."""


# ---------------------------------------------------------------- the keys and the pid: outside the vault, 0600
def _home() -> str:
    return os.environ.get("MAGNEMO_HOME") or os.path.join(os.path.expanduser("~"), ".magnemo")


def door_dir(root: str) -> str:
    """One folder per vault, outside it: the vault goes to git and the chest; a key's hash and the pid never do."""
    vid = hashlib.sha256(os.path.realpath(root).encode()).hexdigest()[:16]
    d = os.path.join(_home(), "door", vid)
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _keys_path(root: str) -> str:
    return os.path.join(door_dir(root), "keys.json")


def load_keys(root: str) -> dict:
    p = _keys_path(root)
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            return (json.load(f) or {}).get("keys", {})
    except (OSError, ValueError):
        return {}


def _save_keys(root: str, keys: dict) -> None:
    p = _keys_path(root)
    tmp = p + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"keys": keys}, f, indent=1)
    os.replace(tmp, p)


def _ledger(v: Vault, action: str, verdict: str, actor: str, subject: str, detail: str, **extra) -> None:
    try:
        from .governance import TrustLedger
        TrustLedger(v).record(action, verdict, actor, subject, detail, **extra)
    except Exception:  # noqa: BLE001 — a door that cannot write its ledger line still does what was asked
        pass


SCOPES = ("read", "write")
READ_TOOLS = ("retrieve", "bootpack", "pending")         # the three tools that write nothing (their readOnlyHint)


def _partitions(v: Vault, partitions) -> list | None:
    """None for every partition; else the declared ones, resolved against this vault (aliases too). Unknown: refused."""
    if partitions is None or (isinstance(partitions, str) and not partitions.strip()):
        return None
    asked = [p.strip() for p in (partitions.split(",") if isinstance(partitions, str) else partitions) if str(p).strip()]
    got = list(v.resolve_scope(asked))
    if not got:
        raise DoorError(f"--partitions {','.join(asked)} names no partition of this vault (its partitions: "
                        f"{', '.join(v.partitions)})")
    return got


def scope_of(k: dict) -> tuple:
    """(scope, partitions or None) for a stored key. A key made before 0.7.1 declares nothing: write, every partition."""
    s = k.get("scope") if k.get("scope") in SCOPES else "write"
    p = k.get("partitions")
    return s, (list(p) if isinstance(p, list) and p else None)


def scope_line(k: dict, strict: bool = False) -> str:
    s, p = scope_of(k)
    where = ", ".join(p) if p else ("the Charter only (a strict vault)" if strict else "every partition")
    return ("reads only" if s == "read" else "reads and stages") + " · " + where


def key_new(v: Vault, name: str, by: str = "", scope: str = "write", partitions=None, ran_by: str = "") -> str:
    """Mint a key for one client, with its scope declared (0.7.1). Returns the key: shown once, kept only as its hash."""
    name = (name or "").strip().lower()
    if not KEY_NAME.match(name):
        raise DoorError("a key's name is the client's, in lowercase letters, digits and dashes: --for claude-code")
    scope = (scope or "write").strip().lower()
    if scope not in SCOPES:
        raise DoorError(f"--scope is read or write, not {scope!r}")
    parts = _partitions(v, partitions)
    keys = load_keys(v.root)
    if name in keys:
        raise DoorError(f"there is already a key named {name}: revoke it first (magnemo door key revoke {name})")
    key = KEY_PREFIX + secrets.token_urlsafe(32)
    keys[name] = {"hash": _hash(key), "made": now_iso(), "suspended": False, "strikes": [],
                  "scope": scope, "partitions": parts}
    _save_keys(v.root, keys)
    _ledger(v, "door.key", "made", by or "terminal", name,
            "a key for one client (%s); the key itself is not recorded" % scope_line(keys[name]), **_hand(by, ran_by))
    return key


def key_revoke(v: Vault, name: str, by: str = "") -> None:
    keys = load_keys(v.root)
    if name not in keys:
        raise DoorError(f"no key named {name} (magnemo door key list)")
    del keys[name]
    _save_keys(v.root, keys)
    _ledger(v, "door.key", "revoked", by or "terminal", name, "revoked; a request with it now gets 401")


def key_resume(v: Vault, name: str, by: str = "", ran_by: str = "") -> None:
    keys = load_keys(v.root)
    if name not in keys:
        raise DoorError(f"no key named {name} (magnemo door key list)")
    keys[name].update(suspended=False, strikes=[])
    _save_keys(v.root, keys)
    _ledger(v, "door.key", "resumed", by or "terminal", name, "resumed after a suspension", **_hand(by, ran_by))


def key_list(v: Vault) -> list:
    return [(n, k.get("made", ""), bool(k.get("suspended"))) for n, k in sorted(load_keys(v.root).items())]


def key_scopes(v: Vault) -> dict:
    """Each key's scope, in words, for `door key list` and `door status`."""
    from .config import is_strict
    strict = is_strict(v.root)
    return {n: scope_line(k, strict) for n, k in load_keys(v.root).items()}


def key_for(root: str, header: str):
    """The name of the key a request carries, or None. Every stored hash is compared, in constant time."""
    m = re.match(r"(?i)^\s*bearer\s+(\S+)\s*$", header or "")
    if not m:
        return None
    h = _hash(m.group(1))
    found = None
    for name, k in load_keys(root).items():
        if hmac.compare_digest(h, k.get("hash", "")) and not k.get("suspended"):
            found = name
    return found


# ---------------------------------------------------------------- door.toml: in the vault, safe defaults, commented
def config_path(root: str) -> str:
    return os.path.join(root, "door.toml")


def _parse_toml(text: str) -> dict:
    try:
        import tomllib                                   # 3.11+
        return tomllib.loads(text)
    except ImportError:                                  # the subset door.toml uses: key = number | "string" | [ "a", … ]
        out = {}
        for ln in text.splitlines():
            ln = ln.split("#", 1)[0].strip()
            if "=" not in ln:
                continue
            k, _, val = ln.partition("=")
            val = val.strip()
            if val.startswith("["):
                out[k.strip()] = re.findall(r'"([^"]*)"', val)
            elif val.startswith('"'):
                out[k.strip()] = val.strip('"')
            else:
                out[k.strip()] = int(val)
        return out


def config(root: str) -> dict:
    c = dict(DEFAULTS)
    p = config_path(root)
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                c.update(_parse_toml(f.read()))
        except (OSError, ValueError) as e:
            raise DoorError(f"door.toml does not read: {e}")
    return c


def write_default_config(root: str, port: int = DEFAULT_PORT) -> bool:
    p = config_path(root)
    if os.path.exists(p):
        return False
    with open(p, "w", encoding="utf-8") as f:
        f.write(DOOR_TOML.format(**dict(DEFAULTS, port=port)))
    return True


# ---------------------------------------------------------------- the rate limits
class Limiter:
    def __init__(self, root: str, per_minute: int, stages_per_hour: int, clock=time.time):
        self.root, self.per_minute, self.stages_per_hour, self.clock = root, per_minute, stages_per_hour, clock
        self.reqs, self.stages = collections.defaultdict(collections.deque), collections.defaultdict(collections.deque)
        self.lock = threading.Lock()

    def _over(self, name: str) -> None:
        """One strike; the third within an hour suspends the key (kept in the key store, so a restart keeps it)."""
        keys = load_keys(self.root)
        k = keys.get(name)
        if not k:
            return
        now = self.clock()
        k["strikes"] = [t for t in k.get("strikes", []) if now - t < 3600] + [now]
        if len(k["strikes"]) >= STRIKES_TO_SUSPEND:
            k["suspended"] = True
        _save_keys(self.root, keys)

    def allow(self, name: str, stage: bool = False) -> bool:
        with self.lock:
            now = self.clock()
            q = self.reqs[name]
            while q and now - q[0] >= 60:
                q.popleft()
            s = self.stages[name]
            while s and now - s[0] >= 3600:
                s.popleft()
            if len(q) >= self.per_minute or (stage and len(s) >= self.stages_per_hour):
                self._over(name)
                return False
            q.append(now)
            if stage:
                s.append(now)
            return True


# ---------------------------------------------------------------- one client's session: the stdio server, over HTTP
def refused_line(verb: str, key: str) -> str:
    from .yescheck import Refused
    return Refused("door:" + key, "this came through the door, from a client, not a person").line(verb, [verb])


def make_session(root: str, key: str):
    from .mcp import MemoryServer
    from .governance import Governance
    from .search import Index
    from . import yescheck

    class DoorSession(MemoryServer):
        """The tools and the yes, for one client through the door. The author of what it stages is the key's
        name; the source says `door: <key name>`. A question to the person (at the pause: handoff) goes out on the open
        response stream; the client's answer arrives in another request and is handed in here."""
        def __init__(self):                              # not the stdio server's __init__: no env, no stdin
            self.vault = Vault(root)
            self.gov = Governance(self.vault)
            self.index = Index(self.vault)
            self.agent = key
            self.key = key
            self.client, self.client_caps = {}, {}
            self._inbox, self._later, self._asked, self._calling = queue.Queue(), collections.deque(), 0, None
            from .config import is_strict
            self.strict = is_strict(root)
            self.scope, parts = scope_of(load_keys(root).get(key) or {})   # 0.7.1: the scope the key was made with
            self.writes = self.scope == "write"
            if parts:                                    # declared partitions: read there, and stage there if a write key
                self.unscoped = False
                self.read_scope = tuple(self.vault.resolve_scope(parts))
            else:                                        # P-108 §1.2: no partitions declared; on a strict vault the
                self.unscoped = self.strict              # Charter only, and nothing kept
                self.read_scope = () if self.unscoped else self.vault.resolve_scope(list(self.vault.partitions))
            self.write_partitions = (tuple(self.read_scope) if parts else tuple(self.vault.partitions)) if self.writes else ()
            self.stream = None                           # the open response stream, while a tool call has one
            self.id = secrets.token_urlsafe(24)

        def _send(self, msg: dict):
            if self.stream is not None:
                self.stream(msg)

        def can_ask(self) -> bool:
            e = self.client_caps.get("elicitation")
            return self.stream is not None and isinstance(e, dict) and (not e or "form" in e)

        def client_label(self) -> str:
            return super().client_label() + " via the door"

        def tools_spec(self) -> list:
            spec = super().tools_spec()
            return spec if self.writes else [t for t in spec if t["name"] in READ_TOOLS]

        def handle(self, msg: dict):
            if msg.get("method") == "tools/call":
                name = ((msg.get("params") or {}).get("name") or "").strip()
                real = self.TOOL_ALIASES.get(name, name)
                if not self.writes and real not in READ_TOOLS:   # 0.7.1: the read key's wall, before any lookup
                    _ledger(self.vault, "door.scope", "refused", key, real[:40] or "(none)",
                            "a read key asked for a tool that writes; refused before the tool was looked up")
                    return self._result(msg.get("id"), {"content": [{"type": "text", "text": (
                        "Refused: this door key reads only (retrieve, bootpack, pending). %s writes. A key that may "
                        "stage is the person's to make: magnemo door key new --for <name> --scope write" % real)}],
                        "isError": True})
                if name in yescheck.VERBS:              # a yes through the door is a client's, never a person's
                    r = yescheck.Refused("door:" + key, "this came through the door, from a client, not a person")
                    yescheck.catch(self.gov, name, "-", key, r)
                    return self._result(msg.get("id"), {"content": [{"type": "text", "text": r.line(name, [name])}], "isError": True})
            return super().handle(msg)

        def t_stage(self, a):
            prov = a.get("provenance")
            if isinstance(prov, dict):
                src = (prov.get("source") or "").strip()
                a = dict(a, provenance=dict(prov, source=f"door: {key}" + (f" · {src}" if src else "")))
            return super().t_stage(a)

    return DoorSession()


# ---------------------------------------------------------------- the door itself
class Door:
    def __init__(self, vault_path: str, port: int | None = None):
        self.v = Vault(vault_path)
        if not self.v.exists():
            raise DoorError(f"No vault at {vault_path}. Run: magnemo init")
        c = config(self.v.root)
        self.port = DEFAULT_PORT if port is None else port
        self.origins = set(KNOWN_ORIGINS) | {str(o).rstrip("/") for o in (c.get("origins") or [])}
        self.limiter = Limiter(self.v.root, int(c["requests_per_minute"]), int(c["stages_per_hour"]))
        self.sessions, self.lock = {}, threading.Lock()
        self.httpd = None
        self.log_path = os.path.join(self.v.root, "_ledger", "door.log")

    def log(self, key: str, verb: str, code: int, nbytes: int) -> None:
        """One line per request: never a note's text, never a key."""
        try:
            os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": now_iso(), "key": key or "-", "verb": verb or "-", "code": code, "bytes": nbytes}) + "\n")
        except OSError:
            pass

    def start(self) -> int:
        door = self

        class Quiet(ThreadingHTTPServer):
            daemon_threads = True
            allow_reuse_address = True

            def handle_error(self, request, client_address):
                pass

        self.httpd = Quiet((HOST, self.port), _handler(door))
        self.port = self.httpd.server_address[1]
        return self.port

    def serve(self) -> None:
        self.httpd.serve_forever(poll_interval=0.2)

    def close(self) -> None:
        if self.httpd is not None:
            self.httpd.shutdown()
            self.httpd.server_close()
            self.httpd = None


def _handler(door: Door):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "magnemo-door"
        sys_version = ""

        def log_message(self, *a):                       # the door's own log says what happened, without content
            pass

        def _bare(self, code: int, key: str = "", verb: str = "", headers=None):
            door.log(key, verb, code, 0)                 # the line is on disk before the client hears back
            self.send_response(code)
            for k, val in (headers or {}).items():
                self.send_header(k, val)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()

        def _json(self, code: int, obj, key: str, verb: str, session=None):
            body = json.dumps(obj).encode("utf-8")
            door.log(key, verb, code, len(body))
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            if session is not None:
                self.send_header("Mcp-Session-Id", session.id)
            self.end_headers()
            self.wfile.write(body)

        def _walls(self):
            """Every wall but the key: the tunnel's https, the Origin. Returns a refusal code, or 0."""
            if (self.headers.get("X-Forwarded-Proto") or "https").lower() != "https":
                return 403
            origin = (self.headers.get("Origin") or "").rstrip("/")
            if origin and origin not in door.origins:
                return 403
            return 0

        def _key(self):
            return key_for(door.v.root, self.headers.get("Authorization", ""))

        def do_GET(self):
            code = self._walls()
            if code:
                return self._bare(code)
            key = self._key()
            if self.path.split("?")[0] != PATH:
                return self._bare(404, key or "")
            if not key:
                return self._bare(401, headers={"WWW-Authenticate": 'Bearer realm="magnemo"'})
            self._bare(405, key, "GET", {"Allow": "POST, DELETE"})   # nothing is pushed without a request: no stream to open

        def do_DELETE(self):
            code = self._walls()
            if code:
                return self._bare(code)
            key = self._key()
            if not key:
                return self._bare(401, headers={"WWW-Authenticate": 'Bearer realm="magnemo"'})
            sid = self.headers.get("Mcp-Session-Id", "")
            with door.lock:
                s = door.sessions.get(sid)
                if s is not None and s.key == key:
                    del door.sessions[sid]
                    s._inbox.put(None)
                    return self._bare(200, key, "session/end")
            self._bare(404, key, "session/end")

        def do_POST(self):
            code = self._walls()
            if code:
                return self._bare(code)
            if self.path.split("?")[0] != PATH:
                return self._bare(404)
            key = self._key()
            if not key:
                return self._bare(401, headers={"WWW-Authenticate": 'Bearer realm="magnemo"'})
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX_BODY:
                return self._bare(413 if n > MAX_BODY else 400, key)
            try:
                msg = json.loads(self.rfile.read(n).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                return self._bare(400, key)
            if not isinstance(msg, dict):
                return self._bare(400, key, "batch")
            method = msg.get("method", "")
            tool = ((msg.get("params") or {}).get("name") or "") if method == "tools/call" else ""
            verb = tool or method or "response"
            if not door.limiter.allow(key, stage=(tool == "stage")):
                return self._bare(429, key, verb)
            if method == "initialize":
                s = make_session(door.v.root, key)
                with door.lock:
                    door.sessions[s.id] = s
                return self._json(200, s.handle(msg), key, verb, s)
            sid = self.headers.get("Mcp-Session-Id", "")
            with door.lock:
                s = door.sessions.get(sid)
            if not sid:
                return self._bare(400, key, verb)
            if s is None or s.key != key:
                return self._bare(404, key, verb)        # an unknown session: the client starts a new one
            if "method" not in msg:                      # an answer to a question the door asked (the one at the pause)
                s._inbox.put((msg, time.monotonic()))
                return self._bare(202, key, "response")
            if msg.get("id") is None:                    # a notification
                if method == "notifications/cancelled":
                    s._inbox.put((msg, time.monotonic()))
                else:
                    s.handle(msg)
                return self._bare(202, key, verb)
            if method == "tools/call" and (msg.get("params") or {}).get("name") == "handoff" and isinstance(s.client_caps.get("elicitation"), dict):
                return self._stream(s, msg, key, verb)
            self._json(200, s.handle(msg), key, verb, s)

        def _stream(self, s, msg, key, verb):
            """A handoff from a client that can put a question to its person: the answer is a stream, so the door can ask
            the one question at the pause (P-106 addendum A) before it answers. Every other call is plain JSON: stage
            never waits."""
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Mcp-Session-Id", s.id)
            self.send_header("Connection", "close")
            self.end_headers()
            sent = [0]

            def emit(m):
                data = ("event: message\ndata: " + json.dumps(m) + "\n\n").encode("utf-8")
                self.wfile.write(data)
                self.wfile.flush()
                sent[0] += len(data)

            s.stream = emit
            try:
                resp = s.handle(msg)
                if resp is not None:
                    emit(resp)
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                s.stream = None
            self.close_connection = True
            door.log(key, verb, 200, sent[0])

    return H


# ---------------------------------------------------------------- open, close, status
def pid_path(root: str) -> str:
    return os.path.join(door_dir(root), "door.pid")


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def status(v: Vault) -> dict:
    p = pid_path(v.root)
    st = {"open": False, "port": None, "since": None, "keys": key_list(v), "requests_today": 0}
    if os.path.exists(p):
        try:
            d = json.load(open(p))
            if _alive(int(d["pid"])):
                st.update(open=True, port=d.get("port"), since=d.get("opened"), pid=d["pid"])
        except (OSError, ValueError, KeyError):
            pass
    lp = os.path.join(v.root, "_ledger", "door.log")
    today = now_iso()[:10]
    if os.path.exists(lp):
        with open(lp, encoding="utf-8") as f:
            st["requests_today"] = sum(1 for ln in f if ln.startswith('{"ts": "' + today))
    return st


def _hand(by: str, ran_by: str) -> dict:
    """P-113 §10: whose word it was and whose hand ran it. On a relay the two differ, and the ledger says both."""
    return {"keyholder": by, "ran_by": ran_by[6:] if ran_by.startswith("relay:") else ran_by, "relayed": ran_by.startswith("relay:")} if ran_by else {}


def open_door(vault_path: str, port: int | None = None, by: str = "", say=print, ran_by: str = "") -> None:
    """Open the door and keep it open in this terminal until `magnemo door close` or Ctrl-C."""
    v = Vault(vault_path)
    if not v.exists():
        raise DoorError(f"No vault at {vault_path}. Run: magnemo init")
    st = status(v)
    if st["open"]:
        raise DoorError(f"The door is already open on 127.0.0.1:{st['port']} (pid {st.get('pid')}). magnemo door close first.")
    made = write_default_config(v.root, port or DEFAULT_PORT)
    c = config(v.root)
    door = Door(vault_path, port if port is not None else int(c["port"]))
    try:
        door.start()
    except OSError as e:
        raise DoorError(f"The door could not open on 127.0.0.1:{door.port}: {e}")
    fd = os.open(pid_path(v.root), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"pid": os.getpid(), "port": door.port, "opened": now_iso()}, f)
    _ledger(v, "door.open", "opened", by or "terminal", "-", f"127.0.0.1:{door.port}", **_hand(by, ran_by))
    tunnel = TUNNEL_CMD.get(str(c.get("tunnel")), TUNNEL_CMD["cloudflared"]).format(port=door.port)
    keys = key_list(v)
    say(f"The door is open on 127.0.0.1:{door.port}, path {PATH}. Nothing outside this computer can reach it yet.")
    if made:
        say(f"Wrote {config_path(v.root)} (origins, rate limits, the tunnel; read it once).")
    say("Next:")
    say(f"  1. In another terminal, the tunnel that gives it a public https address:  {tunnel}")
    say(f"  2. A key for the client:  magnemo door key new --for claude-ai" + (f"   (keys now: {', '.join(k[0] for k in keys)})" if keys else ""))
    say(f"  3. In the client, the address with {PATH} on the end (https://<the tunnel's address>{PATH}) and the header")
    say("     Authorization: Bearer <the key>")
    say("Close it:  magnemo door close   (ends this process and every key)")
    stopping = threading.Event()

    def stop(*_):
        if not stopping.is_set():
            stopping.set()
            threading.Thread(target=door.close, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        door.serve()
    finally:
        try:
            os.remove(pid_path(v.root))
        except OSError:
            pass
        say("The door is closed.")


def close_door(vault_path: str, by: str = "", wait: float = 1.0) -> dict:
    """The kill switch: end the door's process and invalidate every key. Returns what it did."""
    v = Vault(vault_path)
    out = {"was_open": False, "keys_invalidated": 0}
    keys = load_keys(v.root)
    out["keys_invalidated"] = len(keys)
    _save_keys(v.root, {})                               # every key, first: a request in flight is refused from now
    p = pid_path(v.root)
    if os.path.exists(p):
        try:
            pid = int(json.load(open(p))["pid"])
        except (OSError, ValueError, KeyError):
            pid = 0
        if pid and _alive(pid) and pid != os.getpid():
            out["was_open"] = True
            os.kill(pid, signal.SIGTERM)
            t0 = time.monotonic()
            while _alive(pid) and time.monotonic() - t0 < wait:
                time.sleep(0.05)
            if _alive(pid):
                os.kill(pid, signal.SIGKILL)
        try:
            os.remove(p)
        except OSError:
            pass
    _ledger(v, "door.close", "closed", by or "terminal", "-", f"{out['keys_invalidated']} key(s) invalidated")
    return out
