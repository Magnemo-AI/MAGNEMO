# The door (0.7.0)

Your vault, at an address you own, for an agent that runs somewhere else. The door is remote MCP for Claude Code,
Claude Desktop and API connectors; custom connectors in claude.ai take the key too (Sign-in method: API key, or
Request headers where the dialog shows it; OAuth on the door rides 0.7.3 — it is what ChatGPT needs). The same tools and the same yes as the local server. Nothing of ours
in between: no account, no relay, no server of ours. The vault stays on your computer in plain files; the door is a
process you start and can end.

## Open it
```bash
magnemo door open                           # on 127.0.0.1:7777; writes door.toml the first time
cloudflared tunnel --url http://127.0.0.1:7777   # in another terminal: the public https address (or: ngrok http 127.0.0.1:7777)
magnemo door key new --for claude-code      # one key per client, shown once
```
In the client, the address is the tunnel's, with `/mcp` on the end (`https://<the tunnel's address>/mcp`), and one
request header: `Authorization: Bearer <the key>`.
- **Claude Code:** `claude mcp add --transport http magnemo https://<the tunnel's address>/mcp --header "Authorization: Bearer <the key>"`.
- **Claude Desktop:** its Code tab runs Claude Code and reads the server that line adds; its chat's connectors are
  claude.ai's (below).
- **An API connector** (the Messages API's MCP connector): the address as the server's `url`, the key as its
  `authorization_token`.
- **claude.ai custom connectors:** Add custom connector, the address, then Sign-in method: API key, sent as
  `Authorization: Bearer`, and the key alone in the key field. Where the dialog shows Request headers instead: no
  sign-in, the name `Authorization`, the value `Bearer <the key>`. Set it before you click Add: the sign-in method
  cannot be edited afterwards. OAuth on the door rides 0.7.3 — it is what ChatGPT needs.

Opening the door and making a key are yours: they need your terminal, like `magnemo yes`.

## A scope per key (0.7.1)
A key says what it may do when you make it, and a client cannot change it:
```bash
magnemo door key new --for claude-code                                  # reads and stages, every partition
magnemo door key new --for a-reader --scope read                        # reads only: retrieve, bootpack, pending
magnemo door key new --for ops-agent --partitions ops --scope write     # reads and stages in ops, nothing else
```
- A read key is offered the three tools that read and nothing else. A tool that writes (`stage`, `keep`, `drop`,
  `handoff`, `save`, `rewind`, or their other names), asked through it, is refused before the tool is looked up, and
  the refusal is ledgered (`door.scope`).
- `--partitions` is where the key reads and, if it may write, stages. A keep or a drop needs the note to sit inside
  the key's partitions; a note outside them is counted, not shown, and not touched.
- On a strict vault a key with no `--partitions` is served the Charter only and keeps nothing.
- A key made before 0.7.1 reads and stages on every partition, as it did. `magnemo door key list` says each key's scope.

## What it lets in
On every request, in this order:
1. A request a tunnel marks as plain http (`X-Forwarded-Proto: http`) is refused (403).
2. An `Origin`, when a browser sends one, must be claude.ai or one you list in `door.toml` (else 403).
3. No key, a wrong key, a revoked key, a suspended key: 401, and no body.
4. Rate limits per key (`door.toml`): 60 requests a minute and 30 stages an hour by default. Over: 429. Three times
   over in an hour suspends the key until `magnemo door key resume <name>`.
5. A stage is swept by Sentinel before it is written, as at every other door; a flagged one waits, held, beside its
   alert.
6. The yes in the chat counts through the door, and the record says so. When you say yes in the client's chat, the
   agent calls `keep`; the ledger writes `chat-text:<client> · unverified via the door` under the key's name. It
   counts half, at most 50 a day (`chat_keeps_per_day`), and a note Sentinel is holding is not kept this way. The
   keyholder's verbs (`yes`, `no`, `clear`, `promote`, `reclass`, `door key`) are not tools: asked through the door,
   they are refused. A stage through the door asks nothing and answers at once; at a handoff, a client that draws
   questions is asked once about what waits, and that click is a verified yes.

A note staged through the door is signed by the key's name, and its source says `door: <the key's name>`.

## Close it
`magnemo door close` ends the process and invalidates every key; a request after it finds nothing listening.
`magnemo door key revoke <name>` takes one key away. `magnemo door status` says whether it is open, the keys by name,
and the requests today.

## door.toml
In the vault, written by the first `door open`, commented: `port`, `origins`, `requests_per_minute`,
`stages_per_hour`, `tunnel`. Edit it, then close and open the door again.

## What it keeps
`_ledger/door.log`: one line per request, with the time, the key's name, the verb, the result code and the size.
Never a note's text, never a key. The keys themselves are kept outside the vault (`~/.magnemo/door/`), as hashes.

The limits are in [KNOWN_LIMITS.md](../KNOWN_LIMITS.md) under "The door".
