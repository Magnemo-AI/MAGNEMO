<h1 align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Magnemo-AI/MAGNEMO/main/docs/assets/lockup-light.svg"><img alt="MAGNEMO" src="https://raw.githubusercontent.com/Magnemo-AI/MAGNEMO/main/docs/assets/lockup-dark.svg" width="440"></picture></h1>
**The Memory MCP. Your AI remembers. You keep what matters.**

Memory for your AI agent, kept in plain files on your computer. Saved by your rules; decisions wait for your yes. Every memory shows who wrote it and who approved it.

Your agent writes one line down and keeps working. Say keep, and it is Memory.

**Choose MAGNEMO when** you want to decide what your agent keeps, see who wrote and approved every line, and own the files. It runs beside the memory you already use.

[![PyPI](https://img.shields.io/pypi/v/magnemo)](https://pypi.org/project/magnemo/)
[![downloads](https://img.shields.io/pypi/dm/magnemo)](https://pypi.org/project/magnemo/)
[![tests](https://github.com/Magnemo-AI/magnemo/actions/workflows/test.yml/badge.svg)](https://github.com/Magnemo-AI/magnemo/actions/workflows/test.yml)
[![license](https://img.shields.io/pypi/l/magnemo)](LICENSE)
[![stars](https://img.shields.io/github/stars/Magnemo-AI/magnemo)](https://github.com/Magnemo-AI/magnemo/stargazers)
[![MCP registry](https://img.shields.io/badge/MCP_registry-ai.magnemo%2Fmagnemo-blue)](https://registry.modelcontextprotocol.io/?q=magnemo)

[Site](https://magnemo.ai) · [Manual](docs/MCP.md) · [Changelog](CHANGELOG.md) · [X @Magnemo_AI](https://x.com/Magnemo_AI) · [Known limits](KNOWN_LIMITS.md)

## Why the yes
- **A wrong fact, kept, is repeated in every session after.** Here a decision waits for your yes, and a no is kept with its reason.
- **Words slipped into a page or a chat can be written into memory as if you had said them.** Every note is scanned when it is written (the scan is called Sentinel); one that looks like an injection or a secret is held, and only a verified yes lets it through.
- **A record with no name on it is only a claim.** Every memory says who wrote it, who approved it and how, in a file you can open.

**On MAGNEMO's own test** (200 planted facts among 600 memories; 0.7.2, Dec 27, 2026):

| | |
|---|---|
| The right memory came back first | 200 of 200 |
| Notes nobody had approved that came back as memory | 0 of 40 |
| Memories that name their approver | 600 of 600 |
| A search, at the median, on one laptop | 27 ms |

Run it yourself, from a clone: `python3 bench/run.py`, about 25 seconds. The whole table: [bench/results/0.7.2.md](https://github.com/Magnemo-AI/MAGNEMO/blob/main/bench/results/0.7.2.md).

## Install in one paste
In three lines:

```bash
pip install MAGNEMO      # Python 3.11 or newer
magnemo init             # makes the vault: a folder of plain files
magnemo mount            # writes .mcp.json, the file Claude Code reads, and the first line in CLAUDE.md
```

Or let your agent do it. Open Claude Code in any of your project folders, and paste this. (Its `magnemo mount` step writes `.mcp.json`, the file Claude Code reads, and a short block in `CLAUDE.md` that tells every new session where this project's Memory is. In Cursor, Windsurf or another client, use the block for your client under "Install in your client".)

```text
Set up MAGNEMO in this project:
1. Install it: pip install MAGNEMO. It needs Python 3.11 or newer. If pip can't find it, install uv (curl -LsSf https://astral.sh/uv/install.sh | sh) and then run: uv tool install MAGNEMO
2. Initialize the vault: magnemo init
3. Register the MCP server: run magnemo mount — it adds MAGNEMO to this project's MCP config and keeps any servers already there.
4. Verify: run magnemo doctor and confirm everything passes.
5. Then ask me to restart you, so MAGNEMO's tools load, and to say this when you are back: "Look around this folder, tell me what this project is for, and stage that as the first note." Your agent never waits on you. When you want something kept, say keep.
If anything fails, show me what went wrong and fix it if you can.
```

Plant the seed: one paste, and your agent grows a Memory.

After the restart, say it: **Look around this folder, tell me what this project is for, and stage that as the first note.**
Your agent writes one line down and
keeps working. Say keep, and it is Memory. Then ask what it remembers.

Or as a Claude Code plugin, from MAGNEMO's own marketplace (no key; the vault is `vault/` in the project you open):
```bash
claude plugin marketplace add Magnemo-AI/MAGNEMO
claude plugin install magnemo
```

## Works with
Tested end to end: Claude Code. Set up written for: Claude Desktop, Cursor, VS Code, Windsurf, Cline, Continue, Gemini CLI, Codex CLI, Zed.

One server, the same in every client. In Claude Code, `magnemo mount` sets it up; each client's exact block is under "Install in your client".

## How it compares
Six questions, answered from each project's own docs.

| | MAGNEMO | Mem0 | Zep | Letta | Basic Memory |
|---|---|---|---|---|---|
| **Where the memory lives** | Plain markdown files in a folder on your computer | A hosted platform run by Mem0; open source: a local Qdrant store and a SQLite history file | Zep: a managed cloud service, or in your own VPC. Graphiti, its open-source engine: a graph database you run | Markdown files in a git repository that belongs to the agent: hosted by Letta, or on your device in local mode | Markdown files on your disk with a local SQLite index; an optional cloud |
| **Who approves a write** | You. Decisions wait for your yes; the day's small notes follow rules you can read, change and turn off. | An LLM extracts facts from the messages and stores them; their docs describe no approval step | Messages are ingested into the graph as they arrive; their docs describe no approval step | The agent updates its own memory; the background review "does not ask you for approval" | The assistant writes notes directly; the cloud has suggested edits that can be accepted or rejected |
| **Author and approver on every entry** | Both, in each file's header (`author`, `reviewed_by`) and in an append-only ledger | User, agent, app and run ids, timestamps, and a change history per memory; their docs name no approver field | When a fact was true and when it stopped, traced to its source episode; their docs name no approver field | Every memory edit is a git commit; their docs do not say what the commit records | Title, type, tags and dates; `author` is a field you may add; their docs name no approver field |
| **Network calls of its own** | None. No model call and no embedding call; `git push` to a backup, if you add one | OpenAI by default for the model and the embeddings; other providers are listed, Ollama among them | Zep is a cloud API. Graphiti defaults to OpenAI; local model servers are documented | Local mode keeps state on your device; inference goes to the provider you choose, which can be a local one | Runs locally; the default embeddings run on your machine with no API key |
| **What you can take back** | `save` marks a point; `rewind` returns to it, and can itself be undone; `asof` reads the record as it stood on a past day. A replaced note is archived with a forward link, a no is kept with its reason, and nothing deletes on its own; the files are yours to edit or remove | Delete, update, and a history per memory; export is on the hosted platform | Delete nodes, edges and episodes; a replaced fact is invalidated, not deleted | The git history of every memory edit; the files can be read and edited | Plain files you edit and can track with git; a delete tool; the cloud keeps every saved version |
| **An agent on another machine** | The door: your own computer, through a tunnel you start. One key per client; a key can be made read-only, or walled to the partitions you name | A server hosted by Mem0, with an API key; open source: a server you host, with per-user keys you can revoke | A cloud API, or Zep in your own VPC; read-only keys are on the Enterprise plan | Memory hosted by Letta, with project keys and an agent allowlist; or an App Server you host, with a token | A hosted cloud endpoint with a browser sign-in; the local server runs on your machine |

**Where MAGNEMO is ahead.**
- **The yes, with a name on it.** A decision waits for you before it is kept, and every memory carries its author and its approver, in the file and in an append-only ledger. None of the four names an approver for each entry in the docs read.
- **It deletes nothing.** Every replaced note, every no and every rewind stays in the record, and a past day reads back as it stood.
- **It never stops your agent to ask.** Notes wait in staging until you say keep, or until a rule you can read, change and turn off answers for them; a yes in the chat counts, and the record says how it was given. You are asked once, at a pause, about everything that waits: keep all, pick, or later.
- **As strict as you want it.** `magnemo init --strict` makes every keep a verified yes at your own keyboard, and an agent with no declared scope reads only the Charter.
- **Yours, whole.** Plain files you can open, no network calls of its own, zero dependencies, and 534 tests on every push.

**Choose MAGNEMO when** you want to decide what your agent keeps, see who wrote and approved every line, and own the files. Already using one of the four? Run MAGNEMO beside it: it mounts next to any memory you have, and holds the decisions you want to be sure of. Already keeping markdown in git? What you add is the gate: staging, your yes or your rule, the approver's name on every entry, and a ledger of how each yes was given, kept by the server your agent talks to and not by habit.

[Sources](https://github.com/Magnemo-AI/MAGNEMO/blob/main/docs/COMPARED.md), read Oct 22, 2026; the last row, Dec 27. A cell that is wrong or out of date: open an issue and it is fixed.

**Listed on** the [official MCP registry](https://registry.modelcontextprotocol.io/?q=magnemo) (`ai.magnemo/magnemo`) · [PyPI](https://pypi.org/project/magnemo/) · [mcpservers.org](https://mcpservers.org/servers/magnemo-ai/magnemo) · [Glama](https://glama.ai/mcp/servers/Magnemo-AI/magnemo) · [awesome-mcp-servers](https://github.com/punkpeye/awesome-mcp-servers).
**Tested on** every push, on Python 3.11 and 3.12, and on 3.9, older than the package asks for: 534 tests, as of Dec 29, 2026 ([the runs](https://github.com/Magnemo-AI/magnemo/actions/workflows/test.yml)).

## What's new
- **0.7.2.1** · Dec 29, 2026 · The one-click buttons work with nothing to fill in: with no folder named, your Memory goes in `magnemo-vault` in your home folder.
- **0.7.2** · Dec 28, 2026 · The index: ask for a day and get every note of it, in order. Three starter rules keep the day's small notes, and you can read, change or turn them off. Four drawers: Charter, Playbooks, Decisions, Notes.
- **0.7.1** · Dec 23, 2026 · A scope for every door key: read-only, or walled to the partitions you name. The Claude Code plugin, from MAGNEMO's own marketplace.
- **0.7.0** · Dec 22, 2026 · The door: your vault at an address you own, for an agent that runs somewhere else. A key per client; your yes in the chat counts, and the record says how it was given.

Every release: [CHANGELOG.md](CHANGELOG.md).

**For builders.** MAGNEMO is an MCP server with four verbs — `retrieve`, `stage`,
`bootpack`, `handoff` — plus `keep`, `drop`, `pending`, and `save` and `rewind`, and a CLI for your side: review, promote, reject.
It runs on your machine, in plain markdown files you own. The package makes no network call
of its own (`magnemo doctor` scans it on every run). One module listens: `magnemo door open`
serves 127.0.0.1, only while you run it. The only traffic it starts is `git push` to a
backup destination, if you add one. Every promotion is recorded with who wrote the entry,
the name given for the yes, when, and through which gate. Trust is computed from that
record, never asserted. It mounts beside any memory you already
run (a folder of notes, Obsidian, a RAG stack). Python 3.11+, zero dependencies,
Apache-2.0.

Fresh vault? THE CHARTER section will say it isn't promoted yet — that is the
governance speaking: MAGNEMO never fabricates canon. Stage a charter, review it,
promote it, and every boot thereafter serves it back verbatim.
(`magnemo` not found after install? pip's script folder isn't on PATH —
`python3 -m magnemo` always works.)

**Early.** The limits are in [KNOWN_LIMITS.md](KNOWN_LIMITS.md), each with the release that closes it or the reason it stays.

## Install in your client
One server, said ten ways. Every block below is the same thing: `uvx magnemo-mcp` with `MAGNEMO_VAULT` pointing at
the folder your Memory lives in (make one with `magnemo init ./vault`). Name no folder and the server uses
`magnemo-vault` in your home folder, and makes it the first time it starts; the one-click buttons do that. Each block
follows the client's own docs; a correction is welcome, open an issue.

**Claude Code** — a session mounts the server, lists the nine tools, writes a note, keeps it, and finds it again
(last run Dec 27, 2026: Claude Code 2.1.357, the 0.7.2 server).
```bash
claude mcp add magnemo -e MAGNEMO_VAULT=/absolute/path/to/vault -- uvx magnemo-mcp
```
(`claude mcp list` shows `magnemo … ✔ Connected`. Add `-s project` to write it into the repo's `.mcp.json` for your team.)
Only have the desktop app? `claude` may not be a command in your shell. On a Mac the app keeps its own copy at
`~/Library/Application Support/Claude/claude-code/<version>/claude.app/Contents/MacOS/claude`; run that in place of `claude`.

**Claude Desktop** — Claude Desktop → Settings → Developer → Edit Config, then
`claude_desktop_config.json`. Claude Desktop does not read your shell's PATH, so both paths are absolute: `which uvx`
prints the first.
```json
{
  "mcpServers": {
    "magnemo": {
      "command": "/absolute/path/to/uvx",
      "args": ["magnemo-mcp"],
      "env": { "MAGNEMO_VAULT": "/absolute/path/to/vault", "MAGNEMO_AGENT": "claude-desktop" }
    }
  }
}
```
Restart Claude Desktop after saving.

**Cursor** — one click, or the block below.
[![Add to Cursor](https://img.shields.io/badge/Cursor-Add_Magnemo-000000?style=flat-square)](cursor://anysphere.cursor-deeplink/mcp/install?name=magnemo&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyJtYWduZW1vLW1jcCJdfQ==)
Or `~/.cursor/mcp.json` (or `.cursor/mcp.json` in the project):
```json
{
  "mcpServers": {
    "magnemo": {
      "command": "uvx",
      "args": ["magnemo-mcp"],
      "env": { "MAGNEMO_VAULT": "/absolute/path/to/vault" }
    }
  }
}
```

**VS Code / Copilot** — one click, or the block below.
[![Install in VS Code](https://img.shields.io/badge/VS_Code-Install_Magnemo-0098FF?style=flat-square&logo=visualstudiocode&logoColor=white)](vscode:mcp/install?%7B%22name%22%3A%22magnemo%22%2C%22command%22%3A%22uvx%22%2C%22args%22%3A%5B%22magnemo-mcp%22%5D%7D)
Or `.vscode/mcp.json` in the workspace:
```json
{
  "servers": {
    "magnemo": {
      "type": "stdio",
      "command": "uvx",
      "args": ["magnemo-mcp"],
      "env": { "MAGNEMO_VAULT": "/absolute/path/to/vault" }
    }
  }
}
```

**Windsurf** — `~/.codeium/windsurf/mcp_config.json`:
```json
{
  "mcpServers": {
    "magnemo": {
      "command": "uvx",
      "args": ["magnemo-mcp"],
      "env": { "MAGNEMO_VAULT": "/absolute/path/to/vault" }
    }
  }
}
```

**Cline** — Cline → MCP Servers → Configure → `cline_mcp_settings.json`:
```json
{
  "mcpServers": {
    "magnemo": {
      "command": "uvx",
      "args": ["magnemo-mcp"],
      "env": { "MAGNEMO_VAULT": "/absolute/path/to/vault" },
      "disabled": false
    }
  }
}
```

**Continue** — `~/.continue/config.yaml` (or a file in `.continue/mcpServers/`):
```yaml
mcpServers:
  - name: magnemo
    command: uvx
    args: ["magnemo-mcp"]
    env:
      MAGNEMO_VAULT: /absolute/path/to/vault
```

**Gemini CLI** — `~/.gemini/settings.json`:
```json
{
  "mcpServers": {
    "magnemo": {
      "command": "uvx",
      "args": ["magnemo-mcp"],
      "env": { "MAGNEMO_VAULT": "/absolute/path/to/vault" }
    }
  }
}
```

**Codex CLI** — `~/.codex/config.toml`:
```toml
[mcp_servers.magnemo]
command = "uvx"
args = ["magnemo-mcp"]
env = { MAGNEMO_VAULT = "/absolute/path/to/vault" }
```

**Zed** — `settings.json` → `context_servers`:
```json
{
  "context_servers": {
    "magnemo": {
      "source": "custom",
      "command": "uvx",
      "args": ["magnemo-mcp"],
      "env": { "MAGNEMO_VAULT": "/absolute/path/to/vault" }
    }
  }
}
```

**After the install**, the loop is the same everywhere: your agent writes to staging, you review.
```bash
magnemo yes             # promote the top of the queue (yes <id-fragment> · yes --all)
magnemo no <id> --reason "…"   # reject one — the reason is required; rejections teach
magnemo review          # the interactive queue, when you want to read first
magnemo doctor          # python, vault, config, ledger, and the mount — scans the package for network modules too
```
Anything that speaks MCP over stdio mounts the same way. For an agent that runs somewhere else, the door, below.

## How it works
**The yes is checked: a decision becomes Memory on your yes, the day's small notes on your rules. A click, or a yes at your own command line, is a verified one; a yes in the chat counts, and the record marks it unverified.**

Every agent write lands in staging first. What becomes Memory from there does it on your yes or on a rule you can read,
and each one lands in the Trust Ledger with its author, its approver and how the yes was given.

Your agent gets four verbs and cannot keep a note on its own authority; it carries your yes, and the record says so. The day's small notes follow your rules, and the record says that too.
Say yes in the chat and `keep` carries it, ledgered unverified; a click your client draws or a yes at your terminal is a verified one. [KNOWN_LIMITS.md](KNOWN_LIMITS.md) says what that does and does not stop; [docs/MCP.md](docs/MCP.md) has the clients it works in.

| Actor  | Door                | Can do |
|--------|---------------------|--------|
| Agents | MCP server (stdio)  | `retrieve` Memory · `stage` → **staging only, the one tool that writes a note** · `bootpack` on wake · `handoff` at the boundary · `keep` / `drop` carry your yes or no · `pending` lists what waits |
| You    | CLI + git (any editor)| review the queue · **promote / reject** · edit anything · own everything |

**Zero dependencies.** Pure Python standard library, 3.11 or newer. Nothing else to install, nothing to trust but this code.

## The door (0.7.0)
The door is remote MCP for Claude Code, Claude Desktop and API connectors: the same tools and the same yes over HTTP,
from your own computer. Custom connectors in claude.ai take the key too (Sign-in method: API key, or Request headers
where the dialog shows it); OAuth on the door rides 0.7.3 — it is what ChatGPT needs.
```bash
magnemo door open                           # on 127.0.0.1; your tunnel gives it a public https address
magnemo door key new --for claude-code      # one key per client, shown once (--scope read: a key that only reads)
magnemo door close                          # ends the door and every key
```
A key per client, in the `Authorization` header, with its scope declared when you make it; Sentinel before every stage; a yes in the chat carried through it
is ledgered unverified under the key's name, and no hold clears through it. The whole of it: [docs/DOOR.md](docs/DOOR.md). Its limits: [KNOWN_LIMITS.md](KNOWN_LIMITS.md).

## The vault
```
vault/
  dev/      notes/ playbooks/ decisions/ debt/            ← example: a dev team's partition
  ops/      notes/ playbooks/ clients/ decisions/ style/      ← example: an ops team's partition
  shared/   tickets/ changelog/                            ← interop bus (gated)
  _staging/   agent writes await review here
  _index/     machine-managed
  _ledger/    trust_ledger.jsonl — append-only, never forgets
```
Every note is markdown with provenance frontmatter (author, written, source,
status, reviewed_by, supersedes, strength). **Provenance is the file format.**

## Privacy
Your Memory lives on your computer, in plain files you can open. No network calls of its own. Add a backup remote and it pushes there, nowhere else.
The precise version: the package imports no module that reaches out, and `magnemo doctor` scans for one every time it runs. One module listens: the door (`magnemo door open`) serves 127.0.0.1, only while you run it, and answers a client that has a key; outside your computer only through a tunnel you start. If you add a backup destination, the engine runs `git push` to it. The full page: https://magnemo.ai/privacy

## Guarantees (Phase 1 — Governed Recall)
- Through the MCP server, agent writes NEVER reach canonical stores directly — staging only, always.
- Search returns canonical (promoted) notes, then the agent's own staged notes, marked `staged`; never another agent's. The boot pack shows staged material marked as staged: the titles of open threads and of the top staged notes, and the last handoff's cut line with a pointer to its note.
- Partition walls enforced per agent (`MAGNEMO_PARTITIONS`); cross-partition = DENIED.
- Supersession is explicit: old notes archive with a forward link. Nothing deletes.
- Rejections are kept and recorded — rejections teach.
- Every promote/reject lands in the append-only Trust Ledger with actor + reason.

## Tests
```bash
python -m unittest discover -s tests -v     # incl. full MCP round-trips (legacy + four-verb)
# or: pip install -e ".[test]" && pytest
```
The same suite runs on every push, on Python 3.9, 3.11 and 3.12: [the runs](https://github.com/Magnemo-AI/magnemo/actions/workflows/test.yml).

## Everything that shipped
Release by release, with the design notes that used to live here: [CHANGELOG.md](CHANGELOG.md).

— Silver Valley Technologies Inc. · Phase 1 of 3 · The memory that learns is
the memory that is governed.

---
`mcp-name: ai.magnemo/magnemo` · [Source](https://github.com/Magnemo-AI/magnemo) · [Security](SECURITY.md) · [Privacy](https://magnemo.ai/privacy)

If MAGNEMO is useful, a star on GitHub helps others find it.
