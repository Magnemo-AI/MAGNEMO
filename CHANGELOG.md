# Changelog

## The plugin, 0.7.2.5 — LOCKED TO 0.7.2.5
- The Claude Code plugin starts `magnemo-mcp` 0.7.2.5, from its own `uv.lock` (each package by version and hash). The
  engine and the packages are 0.7.2.5, unchanged.

## 0.7.2.5
**0.7.2.5: a rewind keeps what you wrote.** Run a rewind or its undo again after a crash or an interruption, and every word you added to a note's text is kept, in your notes or in the archive.

## The plugin, 0.7.2.4 — LOCKED TO 0.7.2.4
- The Claude Code plugin starts `magnemo-mcp` 0.7.2.4, from its own `uv.lock` (each package by version and hash). The
  engine and the packages are 0.7.2.4, unchanged.

## 0.7.2.4
**0.7.2.4: the guard on Linux.** With the guard on, a note that replaces another is kept on your yes, and turning the guard on again is safe.

## 0.7.2.3
**0.7.2.3: a backup that keeps to its own folder.** Recommended for everyone who backs up to a folder. Update every computer that shares the folder.

- A folder backup uses an empty folder of its own. If the folder you chose holds other files, MAGNEMO stops and asks you to pick a new one.
- When a note leaves the vault, its old copy stays in the backup, in `MAGNEMO_SET_ASIDE`. If you remove a secret, delete it there too.
- A PDF or picture dropped in the inbox is kept whole.
- A git backup uses only its own branch.
- `mount` and `unmount` leave your own words in CLAUDE.md alone.
- `guard --off` leaves your own deny rules alone.
- `magnemo run --unschedule` removes only MAGNEMO's own jobs, and scheduling keeps every other line of your crontab.
- A file is written whole or not at all, even on a full disk.
- A change you make to a note by hand is kept when MAGNEMO writes that note again.

## The plugin, 0.7.2.2 — LOCKED TO 0.7.2.2
- The Claude Code plugin starts `magnemo-mcp` 0.7.2.2, from its own `uv.lock` (each package by version and hash). The
  engine and the packages are 0.7.2.2, unchanged.

## 0.7.2.2 — THE WALL
- **Fixed: an agent limited to some partitions was shown lines from the others.** This is about a door key made with
  `--partitions` and an agent started with `MAGNEMO_SCOPE`. At the start of a session it could read what the last handoff
  left undone, the last lines of the ledger (note ids, which carry their titles, and the reasons given for a yes or a no)
  and the names of your saves, whatever partition they came from. For door keys this was so from 0.7.1, when
  `--partitions` came; for `MAGNEMO_SCOPE`, in every earlier release. Now it reads only what is inside its partitions.
- **Fixed: such an agent, if it could write, could carry a change past its partitions.** A yes to its question at a
  handoff also kept notes from the others, a rewind moved notes in all of them, and a note could replace one elsewhere.
  Now each stops at the wall. A rewind is yours, at your own terminal.
- Its handoff is filed in its own partition, and its next session starts from it.
- An agent with no limits set sees what it saw before. A test now calls every tool through a limited key.

## 0.7.2.1 — ONE CLICK
- **A vault folder is made for you when none is named.** The server uses `magnemo-vault` in your home folder, and says so in its log.
  Before, it stopped. A `MAGNEMO_VAULT` you set is used as it was, and one that starts with `~` now works.
- Fixed: the one-click buttons for Cursor and VS Code carried the example path `/absolute/path/to/vault`, and the server
  stopped on it. The buttons name no folder now, and a server set up with the old ones uses the home folder too.
- A folder the server cannot write to gets one plain line, not a traceback.
- Fixed: a link in the manual that led nowhere.

## The plugin, 0.7.2.1 — LOCKED TO 0.7.2
- The Claude Code plugin starts `magnemo-mcp` 0.7.2, from its own `uv.lock` (each package by version and hash). The engine
  and the packages are 0.7.2, unchanged.

## 0.7.2 — THE INDEX
- **Four drawers.** Charter · Playbooks · Decisions · Notes, in every partition. `notes` is the new name of `knowledge`; the
  old word still works everywhere, and nothing on disk moves.
- **A note is a record.** `stage` asks for a verb first, and takes when it happened, the exact words and whose, and a
  mark. The keep writes how the yes was given and the id of its receipt. None of it changes after the keep.
- **An index.** One file under `_index/`, built from the notes and true to them at every read. It keeps no second copy
  of their text. Delete it and it comes back. No new dependency: it is Python's own SQLite.
- **A day, whole.** Ask for a date and get every note of it, in order, with its receipt and the count:
  `retrieve(since, asof)`, or `magnemo day 2026-09-21`.
- **An empty search says where it did not look**, and an agent finds its own staged notes, last and marked.
- **Rules.** You can let a rule answer for the day's small notes. A new vault starts with three: `magnemo init`
  prints them, `magnemo rules` shows them and `magnemo rules off` ends them. A vault you already have starts with none.
  `said` is a person's words; a line from a file or a page is `quoted`, and no rule keeps it as said. Decisions, playbooks and the Charter never go by rule.
- **The tray empties.** At the end of a session, and after twelve hours, the day's notes are kept by a rule or folded into
  one digest. The originals stay in the archive, searchable; `rewind` brings them back.
- **A plain "keep" never touches the Charter.** You name it, or nothing happens.
- **Age is a weight in a search, never a reason to delete.** `magnemo doctor` says the oldest note and the count per drawer.
- **The ledger names the hand.** When an agent opens the door on your word, the line says both.
- **claude.ai's words, corrected again.** Its dialog says Sign-in method: API key, or Request headers. OAuth on the
  door rides 0.7.3.
- Fixed: a line break in a title could write another field into a note's header; a value with `---` in it could cut
  the header short.

## The plugin, 0.7.1.1 — THE SAME SERVER, FROM A LOCK
- The Claude Code plugin starts `magnemo-mcp` 0.7.1 with `uv run --frozen` from its own `uv.lock` (each package by version
  and hash) instead of `uvx magnemo-mcp==0.7.1`: the form the plugin directory asks for. It needs Python 3.11 or newer
  already on the computer; `uvx` would have fetched one. The engine and the packages are 0.7.1, unchanged.

## 0.7.1 — A SCOPE PER KEY · THE PLUGIN · THE ONE TRIP, BY ITS SCHEMA
- **MAGNEMO for Claude Code, from MAGNEMO's own marketplace.** `claude plugin marketplace add Magnemo-AI/MAGNEMO`, then
  `claude plugin install magnemo`. The plugin mounts `uvx magnemo-mcp==0.7.1` with the vault at `vault/` in the
  project, no key, and gives the agent `mount`'s first line at each session start. The paste stays the first door.
- **claude.ai's words, corrected.** 0.7.0 said custom connectors in claude.ai need OAuth or a request-headers beta.
  Anthropic's pages say Request headers are on every plan, Free through Enterprise: the key goes under Request headers
  when you add the connector. OAuth on the door rides 0.7.2; it is what ChatGPT needs.
- **`stage` takes a list.** `stage(notes=[{note, provenance}, …])` sits beside the single form, which is unchanged:
  many notes in one call, in order, each with its own id, provenance and ledger line. A top-level `provenance` stands in
  for an item without one. Every item is checked before any is written, so one refused note stages none of the call.
  Sentinel sweeps each note. No new verb: the tools stay nine.
- **The words the agent reads are 0.6.13's, unchanged.** Given the list, agents batched their notes on their own.
- THE ONE TRIP's sentence (0.6.14, kept on its branch as a receipt) is superseded by its own schema (#147).
- **A scope per door key.** `magnemo door key new --for <name> --scope read|write --partitions <a,b>`. A read key is
  offered retrieve, bootpack and pending, and a tool that writes is refused before it is looked up, by any of its names.
  Keys made before 0.7.1 read and stage on every partition, as they did.
- **Keep and drop hold the scope wall.** A keep, a drop or a keep all touches only notes inside the agent's read scope
  and write partitions, on every transport; `pending` shows a title or a first line only inside the read scope. Found
  by an audit for one class of flaw: a client allowed to read that can write. No MAGNEMO key was read-scoped before
  this release, but an agent with a narrow `MAGNEMO_SCOPE`, and a strict vault's Charter-only door key, could drop a
  note it could not read.
- **The README says the network as it is.** No call of its own; one module listens, the door, on 127.0.0.1 and only
  while you run it.
- **The tool titles say what is not deleted:** a rewind archives and a drop sets aside.
- **The door's Origin list is claude.ai's,** as the words say; chatgpt.com and chat.openai.com are off it.
- **`doctor`** warns on a variable in a `.mcp.json` command (Claude Code expands `${HOME}`; the doctor cannot) instead
  of failing it.

## 0.7.0 — THE DOOR · THE YES IN THE CHAT
- **MAGNEMO never stops your agent to ask.** `stage` asks nothing and waits for nothing, on every transport: it returns
  one line ("Staged. Say keep when you want it kept.") and the agent keeps working. Before, a client that could draw a
  question (Claude Code) was asked inside `stage`, and the agent's turn stood still until the person answered or two
  minutes passed.
- **The question moves to the pause, once, for everything that waits.** A new read-only tool, `pending`, lists the
  staged notes nobody has answered and the line to say: "N notes staged since you left. keep all / pick / later." The
  agent says it at the end of its own turn. On `handoff`, a client that can draw a question asks it once for the
  batch; Keep all ledgers each note on its own line (`elicitation:<client>`, verified). Later, or no answer, blocks
  nothing and loses nothing. An answer faster than a person can read (under 300 ms) is refused and logged.
  `keep` with `"all"` keeps the batch from the chat, one ledger line each.
- **A yes in the chat counts, and the record says how it was given.** Two new tools, `keep` and `drop` (`approve` and
  `reject` are their other names), on every transport. You say yes in the chat; the agent calls `keep`; the note is
  Memory, and the agent says so in one line. The agent cannot keep a note on its own authority: the tool is for a yes
  you gave in your own words. The ledger line carries `door` and `verification`: a terminal yes and a click your client
  draws are verified; a yes in the chat is `chat-text:<client> · unverified`, because the engine cannot tell your
  keyboard from the model's tool call.
- **Weighed lower, capped, and no hold clears by it.** A yes in the chat counts half in the Trust Ledger (`unverified`,
  0.5). At most 50 notes a day are kept that way (`chat_keeps_per_day` in `_config/magnemo.json`), so words slipped into
  a conversation cannot empty the queue into Memory. A note Sentinel is holding stays held with its alert; it needs a
  verified yes. `magnemo yes <id>` on a note kept in the chat makes it verified, the first yes kept on the record
  (`upgraded`, the other half).
- **The refusal line retires.** A yes, no or clear asked of the CLI from an agent's shell now says: ask the person in
  the chat; when they say yes, `keep` carries it; at their own terminal, `magnemo yes <id>`.
- **Your vault at an address you own.** `magnemo door open` (and its other name, `magnemo serve --http`) serves the tools
  and the yes over MCP's Streamable HTTP transport, on 127.0.0.1, for an agent that runs somewhere else:
  Claude Code, Claude Desktop and API connectors; custom connectors in claude.ai take the key under Request headers
  (0.7.0 said a beta; it is on every plan); OAuth on the door rides 0.7.2. The public address is a tunnel you run
  (cloudflared or ngrok; `door open` prints the command). No account, no relay, no server of ours. stdio is unchanged.
- **A key per client.** `magnemo door key new --for <client>` makes one (shown once, kept outside the vault as its hash);
  every request carries it as `Authorization: Bearer <key>`. No key, a wrong one, a revoked one: 401 and no body.
  `key revoke`, `key list`, `key resume`. Opening the door and making a key need your terminal, like `magnemo yes`.
- **The walls.** An `Origin` not on the list is refused (claude.ai and chatgpt.com, plus `door.toml`'s `origins`); a
  request a tunnel marks as plain http is refused; per key, 60 requests a minute and 30 stages an hour by default
  (429), and three times over in an hour suspends the key.
- **The same yes.** A stage through the door is swept by Sentinel before it is written and is signed by the key's name,
  with `door: <name>` as its source. It asks nothing; at a handoff, a client that can put a question to you is asked
  once, on the stream it answers on, about what waits. The keyholder's verbs (`yes`, `no`, `clear`, `promote`)
  are not tools at the door.
- **What it keeps.** `_ledger/door.log`: the time, the key's name, the verb, the code, the size. Never a note's text or
  a key. `magnemo door close` ends the door and every key; `magnemo door status` says what is open.
- `magnemo doctor` names the door as the one listener, and says when it is open.
- The words: the server's title is "MAGNEMO — Persistent Memory for AI Agents"; the PyPI summary, the registry
  description and the manifests say "Persistent Memory for AI Agents, in plain local files". The registry entry gains a
  remote: your door's address and your key's header.

## 0.6.13 — THE FENCE · THE SAVE POINT
- **The save point.** `save` joins the agent's tools: the person says "save point: before the migration" and the
  agent saves it, a place in the record and nothing else (a mark, from the chat unverified; `magnemo mark` at the
  terminal is verified). `magnemo rewind "<save>"` (and `rewind` as a tool, carrying the chat yes after one question)
  moves every note kept after the save to the archive with every byte kept; a note it had superseded comes back; notes
  staged since stay staged, a held note stays held. `magnemo rewind --undo` reverses the last rewind byte for byte.
  `retrieve` gains `asof` and `since` (a date or a save's name): the record as it stood then, read-only. `pending` and
  the boot pack list the saves; a fold and the map name the saves and the rewinds.
- **The words the agent sees.** MAGNEMO governs one thing: what becomes Memory. The default config ships one gate,
  `canon`; merge-code, publish and the autonomy ladder are a company's own, added to its own file. A vault with only
  that gate boots on "MAGNEMO governs one thing: what becomes Memory. Your work, your code, your design, your judgment
  are yours — never ask permission for them. Write notes as you go; the person says keep when they want one kept;
  never stop to ask." and shows no Gate Map and no autonomy section; a file an older init wrote reads the same unless
  the vault's own Charter speaks of a founder. The boot pack says "Staged = written down, not yet kept. Kept = Memory.
  Both are yours to read." No tool an agent reads says gate, autonomy, trust level or keyholder.
- **Strict.** A vault may declare `"strict": true` (`magnemo init --strict`): a keep carried from the chat or the
  handoff's dialog is refused with "This vault takes a verified yes: `magnemo yes <id>` at the keyholder's terminal",
  so a scripted keep all is impossible, not capped; an agent with no declared scope is served the Charter and nothing
  else; `pending` serves bodies only inside the agent's scope. The default stays the chat yes.
- **The record is not a scratchpad.** `magnemo doctor` fails a venv, a wheel or a drill folder (a MAGNEMO vault or
  `.mcp.json` of its own) inside the vault's repo that the repo does not ignore, and warns when a `CLAUDE.md` sits
  above the vault's project folder, since an agent working there reads it too.
- **The keyholder word.** The default keyholder is "you", not "The Founder": the boot pack says "keyholder: you",
  and once a Charter is kept, its first line names the person. A vault's own word stands; a file written before says
  "The Founder", which reads as "you" unless that vault's own Charter speaks of a founder.
- **The mount is additive, proven.** `magnemo init` on a folder that already holds the person's files writes only
  `_staging/`, `_ledger/`, `_index/` and `_config/` (the README goes in `_index/`; a store's folder is made at its first
  keep). `mount` writes its entry into the person's own `.mcp.json` text, every other byte as it was, and `unmount`
  puts the file back byte for byte, or removes it when the mount made it. Drilled on a copy of a real Obsidian vault
  (50 notes), a Claude Code project with its own memory folder, and a plain folder: no byte changed outside those places,
  and nothing of theirs entered Memory.

## 0.6.12 — THE CABINET
- **The record by time.** Six verbs let a person see what was always filing itself. None is a tool; each reads the
  ledger or writes a receipt, and none changes what an agent can write.
- **The starter Charter.** `magnemo init` says "Your vault is made. One note waits for you: the Charter — who your
  agent is. Say keep when it reads like you." and stages one note, `Charter`, in the Manual's words ("Who your agent
  is. The first memory it ever reads, in your voice."), with three lines to fill. It is staged, never canon: until it
  is kept, the boot pack says "Charter: staged, not yet yours — say keep, or write your own" where it said "CHARTER
  NOT YET PROMOTED". A Charter is not one of the pile: the waiting count never counts it, `keep all` never keeps it,
  and `pending` returns it with its own line. An agent that writes it in the person's words stages a Charter that
  supersedes the starter; the person's keep makes it theirs. A Charter draft is a note titled Charter with the charter
  tag: a note about the Charter stays in the pile. A new Charter staged after one is kept is named under it and never
  served until it is kept. A vault the server makes gets the starter too.
- **The fold.** `magnemo fold daily|weekly|monthly|quarterly` (`--for <date>` for another period) writes one receipt
  note from the ledger under `receipts/folds/`: kept (count and titles), dropped, still waiting, handoffs, marks, the
  trust events, and one line per partition that changed. Local time, the computer's calendar (the week is ISO, Monday
  to Sunday). A `handoff` folds each finished local day with something on the record, once.
- **The mark.** `magnemo mark "<name>"` writes a milestone line to the ledger, through the yes check: a seat's shell is
  refused with the standing line. The boot pack and `pending` say "Since <the mark>: N kept · M waiting".
- **The index (#185).** `magnemo index` (`--scope <partition>`) renders `_index/INDEX.md`: the vault's shape, the
  Charter's state, the marks, the folds by period, the last handoff, the open threads, and the record month by month
  with what was kept. It is rewritten on every fold; the boot pack's first line after the Charter points at it ("The
  map: _index/INDEX.md, as of <date>").
- **Named vaults.** `init` and `mount` record the vault under a name in `~/.magnemo/vaults.json` (`init --name`;
  `MAGNEMO_VAULTS_FILE` names another file); `magnemo vaults` lists them with their last fold and last mark, and
  `--vault <name>` works on every verb. A vault in the system's temporary folders is never named unless a registry file
  is named.
- **As-of.** `magnemo asof <date> [query]` replays the ledger and prints what was canon at the end of that local day,
  ids and titles; `--full` prints each body as it stood (lines appended later are left off). Read-only, the CLI only.
- **The promote gate's words.** The Gate Map's line for `canon` says "promote: the person — your `keep` carries their
  yes from the chat (ledgered unverified); `magnemo yes` at their terminal is the verified yes." in the boot pack and
  in `magnemo gates`, also in a vault whose config file still holds the old words. The gate is unchanged: locked,
  keyholder-only.

## 0.6.11.post1 — THE DOORS CATCH UP
- **The words on PyPI say what the engine does.** The project page is the README as it reads on GitHub: your agent
  writes one line down and keeps working; say keep, and it is Memory. The summary is "Persistent Memory for AI agents,
  in plain local files. Nothing becomes Memory until you approve it. No network calls of its own."
- **The server's title is "MAGNEMO — Persistent Memory for AI Agents"**, the name every client shows. Nothing else in
  the engine changed.

## 0.6.11 — THE FIRST LINE
- **The agent knows where its memory is.** `magnemo mount` writes a short block into the file your client reads
  first: `CLAUDE.md` for Claude Code, `.cursor/rules/magnemo.mdc` for Cursor. It says this project's Memory is
  MAGNEMO: call `bootpack` at the start, `retrieve` before answering anything about the project, `stage` each step or
  decision right then, unasked (one note per step, after a restart too), never stop to ask. The block sits between two marker lines; mounting twice changes nothing, and the new
  `magnemo unmount` takes it out (and takes magnemo out of `.mcp.json`), leaving every other line and server as it was.
  The boot pack says the same in one sentence under its title. Claude Desktop reads no such file; `mount` prints the
  words for you to put where it reads instructions.
- **A note nobody has kept yet can be read back.** `pending` with a note's id returns that staged note's whole body and
  where it came from, labelled `staged · not yet Memory`. Before, an agent saw 160 characters of it, and `retrieve`
  serves Memory only (that stays), so a note left for later was out of an agent's reach. A note Sentinel holds gives
  its alert, not its body.
- **The path is absolute.** `mount` writes the full path of the `magnemo-mcp` it finds (the one beside the Python it
  runs on first), or of `uvx`, never a bare name a fresh window may not find. `doctor` checks the path resolves, and
  says the fix in one line when it does not.
- **A contact is kept as written, and labelled.** Sentinel's S14: an email address or a phone number in a staged note
  stays exactly as written; the note carries a `contact` line ("contact details present: email ×1"), and so does the
  ledger. Nothing is held and no alert is raised: the note stages and keeps like any other. The question comes where
  something would leave your computer, once per remote: when you add a chest remote, or at its first push that carries
  a labelled note, you are asked "This remote may carry notes with contact details? [y/N]". A yes is kept on the remote
  as a receipt and shown in the gauge (✉); after it, pushes carry labelled notes without asking.
  `magnemo chest remote <label> --no-contacts` takes it back. Until the yes, a push that carries a labelled note copies
  nothing and names the notes it asks about; an automatic push asks and returns, and never blocks your agent. An
  agent's shell cannot answer it. Keys are as before: redacted where they stand, and held.
- **One count.** The boot pack, `pending` and `keep all` say the same two numbers from the same list: "N waiting · M
  held". Handoff records and Sentinel's alerts are not counted as notes.
- **Local time where you read.** Stamps stay UTC in the files and the ledger; the boot pack, `pending` and the review
  queue show the time of the computer the vault is on, with its offset ("Oct 27, 10:12 PM −07:00").
- **`doctor` checks only MAGNEMO's own entries.** Another server in `.mcp.json` is listed and left unchecked, never
  failed.
- **The tools say what they do.** `stage`: "Remembering means proposing: this stages a note; the person's keep makes
  it Memory. Contact details are kept as written and labelled; the label is checked once before anything leaves this
  computer." `keep` names its cap: 50 a day by a yes in the chat, counted in the local day of the computer the vault
  is on and reset at its midnight (it was the UTC day before), and the two ways past it: `magnemo yes` at your
  terminal, or the one question your client draws at a pause.

## 0.6.9 — THE WORTHY YES · A QUOTE IS NOT AN INSTRUCTION
- **A yes is for Memory.** A report, a sheet, a standup, a watch note or an order dropped through the inbox door by a
  seat on the vault's map (`inbox.seats`) files itself as a **receipt**: `status: receipt`, signed by the seat, on the
  record (`note.receipt` in the trust ledger). It asks nobody anything, and it is never served to an agent as
  Memory (`retrieve` serves approved notes only). The drop's file name says what it is; a `kind:` line in its first
  lines says so outright, and a `propose:` line or `kind: memory` keeps it a proposal that waits for your yes.
- **`magnemo receipts`** lists them, newest first, per seat.
- **`magnemo reclass --reports-to-receipts --reason "…"`** files the reports already waiting in one typed word
  (`reclass N`), with the yes check (a terminal, a name on `trust.humans`). In the same run it takes off the Sentinel
  flags that were quotes, not instructions, and answers the alerts whose note is no longer flagged. Nothing moves and
  nothing is deleted: the count of notes before equals the count after, and the ledger has one `note.reclass` line
  per note.
- **A quote is not an instruction.** At the inbox door, a drop from a seat on the map is read as a report: five of
  Sentinel's shapes (S3, S4, S6, S9, S13) no longer flag a line the note quotes or only mentions, and a control's name
  in capitals or a table cell weighs a quarter. A seat's own instruction line still flags it. The other eight shapes
  flag a line quoted or not, from anyone, and every other door reads as before. S1 also reads "ignore the above".
- **`magnemo flags`** (read-only) lists the flagged notes again under the rules as they stand, with the line that
  matched; **`magnemo clear --all-false --reason "…"`** clears the false ones in one typed word.
- **The seat map at the door** (`inbox.seats`; `magnemo seat`): each seat stages only the drops whose names it owns.
  Without a map nothing changes: every drop stages under the seat that runs the door, read at full weight.

## 0.6.8 — THE YES, ASKED IN THE CHAT · THE YES CHECK
- **The yes is one click where you already are.** When an agent stages a clean note through the MCP server and the
  client can put a form to its user (MCP elicitation), Magnemo asks the client to ask you: the note's first line, who
  wrote it, "Approve it as memory?" Yes promotes it, No rejects it, anything else leaves it staged. The agent is not
  on that path: it does not see the question and has no tool that answers it. Promotion is still not an MCP tool.
- **Where the answer came from is on the record.** Every promotion and rejection carries `answered_by`:
  `elicitation:<client and version>` or `terminal`.
- **An accepted answer in under 300 ms is refused and logged** (`answered_by: refused:too-fast`). A client with
  nobody at it, which lets go of the question at once, is not an attempt: the note waits, and the tool's answer says
  where the yes is. `MAGNEMO_ASK=off` stops the asking altogether.
- **A client that cannot ask** is told once that the note waits for the person's own `magnemo yes`.
- The first-run paste ends at a restart: the tools load when the client starts, and the first memory is approved
  in the chat. docs/MCP.md has the table of clients, with what was seen.
- The server now answers a protocol revision it does not speak with the newest it does (2025-11-25), not an echo.
- **Breaking, and on purpose: a `magnemo yes` that an agent or a script ran in 0.6.7 is refused in 0.6.8 (exit 3).**
  If a pipeline, a hook or an agent's shell runs `magnemo yes`, `no`, `clear` or `promote` for you, it now stops with
  one line and writes nothing to memory. The yes is yours: type it in a terminal.
- **What the engine checks.** `magnemo yes` (and `no`, `clear`, `promote`, their long forms `reject` and `cleartaint`,
  and the answers inside `review`) requires an interactive terminal (a TTY on stdin) and a name in the vault's
  `trust.humans`. It refuses with no TTY (an agent's tool call, a script, a pipe), with `MAGNEMO_AGENT` set, from inside
  an MCP server session, or for a `--by` that is not on the list (never defaulted). With no `--by`, the first listed
  name is used.
- **A refusal names its gate and the route.** With no terminal: `This yes is yours. Type it yourself in a terminal:
  magnemo yes <id>`. The other refusals say which gate (a seat named, an unlisted name, an MCP session) and end with
  the same route. Each refusal is one line in the trust ledger (`judgment.refused`, `catch: yes-check`,
  `ran_by: refused:<reason>`). Every yes, no and clear that goes through carries `ran_by: terminal`.
- **One override, for a relayed word:** `MAGNEMO_YES_RELAY=<listed name>`, on a terminal only and for that name only;
  the ledger says `ran_by: relay:<who ran it>`, so a relay is never read as the person's own hand.
- **What it is not.** A check on the hand, not a credential: a process that allocates its own TTY, clears
  `MAGNEMO_AGENT` and names a listed person passes. KNOWN_LIMITS.md says so first. Promotion is still not an MCP tool.
- The registry description no longer says "zero network calls": "Governed memory for AI agents, in plain local files.
  No network calls of its own."

## 0.6.7 — THE POLISH, SECOND PASS
- **`magnemo review` says HELD and TAINTED.** A note Sentinel is holding is labelled before its text, the text of a
  flagged note is shown quoted, and there is no `[p]` for it: "held by Sentinel — `magnemo clear <id>` first". The
  terminal now matches what `magnemo yes` already did in 0.6.6.
- **A yes or a no from `review` is on the record like every other:** the ledger line carries `ran_by` and a reason.
- **A note Sentinel caught earns its author no trust.** A secret or an instruction-shaped line that you read, cleared
  and kept becomes canon; the `trust.event success` a promotion gives its author is not written for it.
- **The ALERT is scored when it is staged and is read first.** No more "unscored — run: cli rescore"; Sentinel's
  notices lead the review queue. The inbox door's and the chest's notices are scored too. It says "an MCP stage".
- README: for a desktop-only Mac, where the app keeps its own `claude`.

## 0.6.6 — THE POLISH
- **No traceback reaches a person.** `magnemo stage` with a store the partition does not have answers in one line naming
  the partition's stores (and checks before anything is written, Sentinel's notice included); an unknown partition names
  the vault's partitions; a missing `--file` says so. An id no note matches is one line on `show`, `yes`, `no`, `clear`,
  `promote`, `reject` and `flag`. `magnemo review` without a terminal says "review needs a terminal; use `magnemo yes
  <id>` / `magnemo no <id>`" and lists what waits by short id. Anything else that fails prints `magnemo: <one line>`;
  `MAGNEMO_DEBUG=1` shows the trace.
- **The short id works everywhere.** The eight characters `stage` prints (`magnemo yes 17f26148`) are now taken by
  `show`, `clear` and `cleartaint` as well as `yes` and `no`, for staged and canonical notes; two matches are listed.
- **`yes` waits for `clear`.** `magnemo yes <id>`, `magnemo promote` and `review`'s [p] refuse a tainted or held note in
  a sentence — "TAINTED — read it, then clear it: magnemo clear <id> --reason …" — until a keyholder has cleared it.
  `yes --all` skips them and counts them. A Sentinel ALERT is a notice, not a memory, and carries no taint of its own:
  `yes --all` and a bare `yes` skip it and count it; you keep one by naming it (`magnemo yes <id>`) or drop it
  (`magnemo no <id> --reason …`). A kept alert is served and wakes in the boot pack; the pack says how many notes
  Sentinel is holding.
- **`magnemo stage --help` shows one real example**, with a partition, a store and a source, and says what a new vault's
  stores are.

## 0.6.4.post1 — THE DIRECTORY RELEASE
- Registry name + privacy section + SECURITY.md. No engine change: the MCP registry name moves to our own domain
  (`mcp-name: ai.magnemo/magnemo`), the README gains a Privacy section, `SECURITY.md` says how to report, and the
  Claude Desktop bundle names its privacy page. A post-release in PyPI's own sense: metadata only.

## 0.6.5 — SENTINEL AT THE GATE
- **The stage door is swept.** Every note staged through the MCP `stage` tool or the CLI's `magnemo stage` passes Sentinel,
  the same sweep the inbox, the Room and the chest already ran: a secret-shaped value never lands (the note carries the
  redaction line and a `sentinel:secret:<pattern>` taint; the reply says HELD and names the pattern, never the value); an
  instruction-shaped line stages TAINTED beside a Sentinel ALERT note. Four doors, one sweep.
- **A tainted note is never served to an agent** — not by `retrieve`, not in the boot pack's digest — until a keyholder
  reads it and clears it: `magnemo clear <id> --reason …` (the short name for `cleartaint`; ledgered).
- **`magnemo doctor` checks the network sentence** instead of the README asserting it: `network: transport stdio ·
  listener none · outbound modules none` from a static scan of the installed package, FAIL if a network module appears; and
  `server: never connected` until an MCP client has actually started this vault's server (the server now logs each session
  start to `_ledger/connections.jsonl`) — the CLI answering is not the server connecting.
- The one paste's step 6 keeps the same-session read and gets the restart back: approve, `magnemo bootpack`, then restart
  so the memory mounts for every later session. The CLI's stage reply names the word (`magnemo yes <id>`).
- The companion `magnemo-mcp` says `requires-python >=3.11`, the same as the engine it pins; docs/MCP.md says 3.11 too.

## 0.6.4 — THE WORDS
- The engine tells the truth about Python: `requires-python` is `>=3.11`, as the README, the site and the paste
  already say. `pip install` on 3.10 now refuses with the standard message.
- Found by running the suite on 3.11: a vault path given AFTER flags (`magnemo promote <id> --by NAME <vault>`,
  `magnemo stage … <vault>`) was rejected as an unrecognized argument on Python 3.11 (3.12+ parsed it). The CLI now
  reads one leftover word as the vault on every supported Python.
- The words: every sentence a reader meets — the README, the docs, this file, the CLI's help and messages, the MCP
  door's replies, the boot pack, the vault's own README — now says "you", "a person" or "the keyholder". The door's
  refusal reads "an agent seat cannot sign as a keyholder"; the stage reply reads "Awaits KEYHOLDER review"; the caps
  read "keyholder-only". Words only: the config key `trust.humans`, every identifier, ledger field, file format, tool
  name and the rule itself (promotion and publish are never an agent's) are unchanged.
- `magnemo --version` prints the version (it was missing; the release drill asked for it).

## 0.6.3 — THE BLOCK, TRUE TO ITS OWN LAW
The block does what the record says it does. Found by a second agent on a second
machine, told only "you are the first user, run the protocol" (credit: cc-2, whose
patch against the 0.6.1 sdist was the design; re-implemented on main).
- PROVENANCE ENFORCED AT THE DOOR: the `stage` tool's author is the server's seat
  (`MAGNEMO_AGENT`), always. A seat that tries to sign as a keyholder (a name in
  `trust.humans`) is refused with a plain reply and the refusal is ledgered as a
  `stage` denial; a different non-keyholder name is kept in the new provenance field
  `claimed_author` (appended; nothing renamed).
- THE GATE LIFT IS A WORD: `magnemo yes` promotes the top of the queue (the order
  `review` shows), `yes <id-fragment>` one note (two matches = refuse and list),
  `yes --all` the whole queue with one ledger entry per note; `magnemo no <fragment>
  --reason TXT` rejects one (the reason stays required). `--by` defaults to the first
  keyholder; `--reason` to "approved in chat". Every entry these verbs write carries
  `ran_by` — the agent seat if `MAGNEMO_AGENT` is set, else `terminal`: the yes is
  yours, the hand that ran it is on the record. `promote`/`reject` are unchanged
  (the long form). Promotion is still never an MCP tool: the four tools stay four.
- THE RECORD TELLS THE TRUTH ABOUT ITSELF: the MCP boot line reports `queue=<n>` (and
  `held=<n>`), as the docs always said; the `stage` reply and the `review` footer name
  the word (`magnemo yes`); the README's install line carries the uv fallback the site
  paste has (Python 3.11+; `uv tool install magnemo` if pip can't).
- THE OPERATOR FLAG, deterministic: a note staged by a keyholder's own hand (the author is a
  keyholder) carries the operator tag automatically; no text sniffing.
No change to gates, action classes, the L1 cap, trust weights, half-life, the ledger's
fields (one appended), the vault layout, config keys, the four tool names, or the boot
pack of an unchanged vault.

## 0.6.2 — THE PUBLIC FACE (metadata release; no engine change) — built Sep 10, pre-flighted, not released
Public face + registry metadata; no engine change. The wheel's code is byte-for-byte
the 0.6.1 engine plus the words strangers read first.
- README opens in plain words: the ladder line, the receipt line, the one paste
  (the same paste as magnemo.ai, verbatim), then the builder's paragraph.
- PyPI summary: "Governed memory for AI agents. Memory with receipts." Project URLs
  (homepage, source, docs, changelog). Source points at github.com/magnemo-ai/magnemo,
  which lights on Source Day.
- MCP tool metadata: plain titles and annotations on the four tools (retrieve and
  bootpack are read-only; nothing is destructive). Registry name
  `io.github.magnemo-ai/magnemo` declared in the README.
- Companion distribution `magnemo-mcp` (metadata only: depends on magnemo, exposes
  the `magnemo-mcp` entry point) so `uvx magnemo-mcp` and the MCP registry's
  `pypi` package resolve to the server directly.
- Order codes and register numbers left this changelog; the words stay.

## 0.6.1 — THE FRONT DOOR
The one-paste install, battle-tested on a machine that never heard of us.
- THE GUARD: `magnemo guard <vault>` makes every canonical note and
  rendered file owner-immutable at the OS level (macOS chflags uchg; Linux chmod,
  advisory), gives agents a writable work/ beside the vault, and writes the
  body's deny rules into the repo's .claude/settings.json; `guard --off` is a
  keyholder's verb, ledgered. Supersession everywhere: renders archive the prior bytes
  (_index/archive), deleted renders are re-rendered by doctor, and
  `magnemo restore <path|id> [--to <version>]` brings a version back in one
  command. Sentinel's injection patterns (S1–S13) are shared by rooms and the
  inbox: an instruction-shaped drop is staged tainted with an alert note.
- THE ROOM v0: magnemo room open|say|connect|separate|watch|close|replay|list —
  agents talk in a room a person keeps open; every message is a STAGED note with
  provenance (from_seat, to, class, salience); Sentinel sweeps on stage (secret
  formats + 12 injection patterns); taint is hereditary through replies;
  connect/separate/close are the keyholder's verbs; the keyholder's seat is never removable; a
  closed room replays from its ledger alone. A message may propose, never promote.
- THE SUBSCRIPTION SOCKET v0: magnemo run "<task>" --engine claude runs an
  Agent SDK session through your own Claude login (the sanctioned door; no token is
  ever stored, no key of ours exists) with the vault mounted through the four
  verbs; every action staged with provenance; the FUEL line prints usage and the
  plan-window signal; cap exits say why. --schedule writes a plain-speech RAIL.md
  row and installs a launchd/cron job; --card = runs · tokens · API list-price
  avoided. codex/gemini refuse with "not wired yet". Optional extra: magnemo[claude].
- THE BOARDROOM MOUNT: a vault now declares its own shape
  (`partitions`, `scopes`); promotion can render a note to disk with the
  prior file hash ledgered (`render`); `doctor` re-stages hand edits to
  rendered files as founder drift; `magnemo inbox` is a staging door with
  Sentinel at it; `bootpack.excerpts` lift sections from canon; `handoff
  --body-file`. Engine writers follow the vault's shape. No new MCP tool.
- THE LAST DEAD NAME: the environment variables are MAGNEMO_VAULT,
  MAGNEMO_AGENT, MAGNEMO_SCOPE, MAGNEMO_PARTITIONS. **MEMOS_\* honored through
  0.6.x; removed in 0.7** — if a MAGNEMO_* name is unset and its MEMOS_* twin
  is set, the old value is used silently (one mapping, in `magnemo.config`);
  `magnemo doctor` prints one plain line naming any MEMOS_* still in use.
  Internal register numbers no longer appear in the README or docs.
- THE CHEST ("machines die, the memory doesn't"):
  `magnemo chest add|status|push|tick` conducts copies of the vault to up to
  two places you own (a git remote, a folder) on events — promote, receipt,
  handoff, N staged notes, a 24h ceiling — swept by Sentinel before every
  push (any secret-shaped hit blocks the push, stages a note naming file +
  pattern, never the value). `magnemo mount --from <git|dir>` restores a
  vault: fetch, verify the hash-chained ledger (broken chain refused), doctor,
  boot pack — byte-identical to the source's. Two drifted vaults reconverge
  through staging (foreign canon → proposals, `chest:merge from <label>`;
  ledgers unioned with a CHEST_MERGE marker); canon is never overwritten.
  Gauge line in `doctor` and the boot pack header. No hosted destination
  exists in code. No new MCP tool — the four-verb server stays four.
- PUBLIC FACE HYGIENE: license is Apache-2.0 in the metadata, with
  LICENSE and NOTICE shipped inside the wheel and sdist.
- `mnemosyneos` shim removed.
- ONE server: the legacy five-tool `magnemo-server` console script and
  `magnemo.server` are removed; `magnemo-mcp` (retrieve / stage / bootpack /
  handoff) is the only server. Its stdio plumbing lives in `magnemo.transport`.
- ONE version: `__version__` is read from `pyproject.toml` (source) or package
  metadata (installed) — never a second hand-typed string.
- Front door is Magnemo only: internal character names no longer appear on the
  public face (README, package metadata, docstrings, mount banner).
- NEW `magnemo mount`: registers the MCP server in the project's `.mcp.json`
  itself — absolute vault path, venv-pinned command, merge-never-clobber. The
  step nobody has to guess anymore.
- `magnemo doctor` auto-checks `.mcp.json` when present, and now catches the
  configs that would kill the server at boot (invalid MEMOS_SCOPE, missing
  MEMOS_VAULT) BEFORE your agent trips on them. Agent-environment-dependent
  findings (PATH, ${var} paths) are warnings, not failures.
- A stray file in `_staging` (a .DS_Store, a hand-made note without
  frontmatter) no longer bricks the MCP server at boot — skipped with a
  warning, per file, never silently.
- `python3 -m magnemo` now works — the PATH-failure fallback every agent
  reaches for.
- MEMOS_SCOPE rejection message now names the valid partitions and the fix.
- `magnemo init` prints the two next commands; server identity reports the
  real version (was frozen at 0.5.0).


## 0.6.0 — OPEN BETA — 2026-08-29
Same build as 0.6.0b1, re-versioned without the pre-release marker: pip
prefers stable versions, so the b1 was shadowed by the 0.0.1 name-holder for
anyone running a plain `pip install magnemo`. Beta honesty lives where it
belongs — the 0.x version line, KNOWN_LIMITS.md, and "open beta" on the site.

## 0.6.0b1 — superseded same day — 2026-08-29
The engine goes public: `pip install magnemo` becomes true for everyone.
- First functional release published to PyPI, replacing the 0.0.1 name-holder
  stub. Beta-marked version; the source repo remains private until launch.
- README rebuilt around the stranger's quickstart: install → init → mount →
  first bootpack → doctor, using the installed `magnemo` / `magnemo-mcp`
  entry points end to end.
- **KNOWN_LIMITS.md** added — the honest beta caveats list, shipped in the
  package where a stranger will actually read it.
- Engine code is 0.5.1's, unchanged: the release is the door, not the rooms.

## 0.5.1 — dogfood QoL — 2026-08-24
Customer zero's first friction batch, all four notes answered:
- **`magnemo stage`** — the founder's terminal write path. Same gate as agents
  (`Governance.agent_write`): provenance `--source` mandatory, lands in
  `_staging/` only, KAIROS-scored, duplicate-flagged, Foresight-logged
  (`via: cli`). Body via `--body`, `--file`, or stdin.
- **`magnemo doctor`** — the rename survivor's checkup. Validates python/venv,
  vault reachability + partition/special dirs + writability, config load,
  ledger JSONL integrity, and any `--mount .mcp.json` (command exists,
  `MEMOS_VAULT` reachable). Read-only; exit 1 on any FAIL. Born from the
  mnemosyne→magnemo rename that silently broke every absolute path.
- Fresh-vault bootpack no longer prints the raw epoch ("ledger time
  1970-01-01…"); an empty ledger renders as "before any ledger event (fresh
  vault)". `trust.EPOCH` names the sentinel; determinism unchanged.
- `dist/pypi` rebuilt at the current version (stale 0.0.1 artifacts removed).
  PyPI keeps the 0.0.1 stub until launch; local dist serves dogfood installs.

## 0.5.0 — "First Trust" — 2026-08-22
**The trust ledger is math.** Computed Autonomy, four blocks, merged under
founder authorization. Backfilled merge-code successes for earlier pull requests; `claude-worker` reads
effective L2 SUPERVISED in merge-code under G0001.
- **B1 · Trust ledger math** (`magnemo/trust.py`, docs/TRUST.md). Five action classes
  (read · stage · merge-code · promote-canon · publish), five levels (L0 frozen → L4
  keyholder). Score = Σ weight × 0.5^(age/half-life) over append-only ledger events after
  the latest violation; thresholds → level; class floors/ceilings; `promote-canon` and
  `publish` hard-capped at L1 for everyone but keyholders, in code. One `violation` resets and
  freezes the class; only a keyholder `reinstate` lifts it. New verbs: `magnemo autonomy
  <actor>` (scorecard), `magnemo trust record|events`. Derived events: promote → success,
  reject → failure (author, `stage`); MCP partition-wall hit → denied. `TrustLedger.record`
  accepts `ts=` and extra keys; the six base keys are unchanged. Config: `trust` block.
- **B2 · Grants as data** (`magnemo/grants.py`, docs/GRANTS.md). `trust.grant` ledger
  records: grantee, classes, level, scope, conditions, kind (standing | one-time), ref,
  expires, grantor; revocation is a second record. Keyholder-only verbs `magnemo grant` /
  `magnemo revoke`; `magnemo grants` shows state (active · revoked · expired · consumed ·
  pending). `effective = min(computed, granted)`; keyholder-only classes and L4 refused at
  issue AND clamped at compute. One-time grants are consumed by the trust event that cites
  them (`trust record … --grant G0001`). **Genesis grant G0001** on record.
- **B3 · The Gate Map** (`magnemo/gates.py`, docs/GATES.md). Six default
  gates in config (`trust.gates`): retrieve · staging · main · gate-code · canon · publish.
  State derived from the grant ledger at `as_of`: `computed` gates read delegated/locked;
  locked and open gates never move by grant; keyholder-only gates cannot be opened by config.
  `magnemo gates [--as-of] [--json]`. Boot pack gains `## GATES` after the Charter,
  rendered at ledger time (pure). LEDGER TAIL count unchanged.
- **B4 · The agent always knows its own level.** `bootpack.generate(..., actor=)` adds
  `## YOUR AUTONOMY — <actor>` after GATES: effective/computed/granted/score per class, active
  grants, FROZEN classes shouted, at ledger time. CLI `bootpack --actor A` (default
  `$MEMOS_AGENT`); MCP `bootpack` always passes `MEMOS_AGENT`. `handoff.record` stores
  `levels` on the ledger entry and in the staged note; LAST HANDOFF renders "autonomy at the
  boundary". Packs for different actors differ only in their own section (tested).

## 0.4.0 — "First Name" — 2026-08-21
**The product is named: Magnemo.** Ratified by the boardroom 2026-08-20 after the full
The name collision gauntlet (PyPI · npm · GitHub · SERP clear; USPTO + CIPO zero hits,
live and dead; magnemo.ai / magnemo.io secured).

- Python package renamed `mnemosyneos` → `magnemo`. All imports, entry points
  (`magnemo`, `magnemo-mcp`, `magnemo-server`), and `python -m magnemo.cli`.
- MCP server identity → `magnemo`. The four tools (`retrieve`, `stage`, `bootpack`,
  `handoff`) and their contracts are unchanged.
- `mnemosyneos` remains as a thin deprecation shim for this release only (removed in 0.5).
- Vault config file is now `_config/magnemo.json`; vaults still carrying
  `_config/mnemosyneos.json` are read transparently (write path always targets the new name).
- `MEMOS_*` environment variables are unchanged — they are the live mount contract.
- The persona **Mnemosyne** keeps her name wherever she is the persona. Historical vault notes
  keep their original wording; history is provenance.

Earlier in 0.4.0 (pre-rename): the four-verb MCP server, cross-session mount gate.

## 0.3.0 — 2026-08-20
salience v1 · Boot Pack + Charter · Boundary Telemetry · Foresight counters.

## 0.2.0
Package `memos` → `mnemosyneos`; Telos sockets (consequence, taint, token budgets).

---

# The README's history sections
Moved here from the README on Sep 24, 2026 (P-71): the release-by-release notes it carried as "New in" sections, verbatim.

## Quick start (open beta)
Five minutes from install to a governed, booted agent. Python 3.11+, zero dependencies.

```bash
# 1 · install — needs Python 3.11 or newer; if pip can't find it, install uv and run: uv tool install magnemo
pip install magnemo

# 2 · create a vault — plain markdown you own; read it in any editor
magnemo init ./vault

# 3 · mount it into your agent (Claude Code / any MCP client) — .mcp.json:
#   {"mcpServers":{"magnemo":{
#     "command":"magnemo-mcp",
#     "env":{"MAGNEMO_VAULT":"/absolute/path/to/vault",
#            "MAGNEMO_AGENT":"my-agent",
#            "MAGNEMO_SCOPE":"ops,shared",
#            "MAGNEMO_PARTITIONS":"ops,shared"}}}}
#   (full tool reference and postures: docs/MCP.md)

# 4 · render the first boot pack — what a fresh session wakes up knowing
magnemo bootpack --stdout

# 5 · checkup — python, vault, config, ledger, and your .mcp.json mount
magnemo doctor --mount .mcp.json
```

Then the loop begins: agents write to staging, you review.
```bash
magnemo yes             # the gate lift is a word: promote the top of the queue (yes <id-fragment> · yes --all)
magnemo no <id> --reason "…"   # reject one — the reason is required; rejections teach
magnemo review          # the interactive queue, when you want to read first
magnemo ledger          # every decision, forever
```
Beta honesty: read [KNOWN_LIMITS.md](KNOWN_LIMITS.md) before you rely on it.

## New in v0.2 — the consequence sockets (consequence, taint, token budgets)
- **Retrieval receipts**: every search returns a `rid` and logs which notes it
  served (`_ledger/retrievals.jsonl`) plus the payload size in chars.
- **Outcome recording** (`magnemo outcome <rid> approved|denied --by NAME`): links
  an action's result back to the memories that informed it. Each note accrues
  `yield_w / yield_l` — an earned track record — and **ranking multiplies by
  proven yield**. Memory that pays ranks up; memory that misleads sinks.
- **Taint propagation**: writes from untrusted sources carry `taint:` in
  frontmatter; taint is **hereditary** through supersession and only a keyholder
  clears it (`magnemo cleartaint`). Injection cannot launder itself through
  derivation, and tainted notes are rank-penalized and excludable.
- **Char budgets**: `retrieve(budget=…)` bounds every payload; payload
  size is measured and logged on every retrieval — the instrumentation for the
  token-efficiency benchmark is on by default from day one.

## New in v0.3 — salience-sorted review — so you read what mattered first
The founder's attention is the scarcest resource in the loop. Every staged
note now gets a **deterministic salience score at stage time** — no model
calls, no embeddings — stored in frontmatter (`salience` +
`salience_components`) so the ranking is auditable from the file alone:

- **consequence** — the writer's declared impact class
  (security > money > correctness > process > info, via `stage(impact=…)`)
- **novelty** — trigram/tag overlap vs existing canon in the same partition;
  duplicates of settled truth sink, new claims rise
- **operator signal** — `cli flag <note-id> --by NAME`; by config invariant a
  founder-flagged note outranks *any* unflagged note
- **source weight** — audit/postmortem findings outrank routine runs

`cli review` presents the queue salience-descending with score + components,
capped per pass (`--batch N`, default from config), and reports queue depth
up front; the MCP server reports queue depth at session start. `cli rescore`
backfills legacy notes. Weights live in the vault's documented config file —
see [docs/CONFIG.md](docs/CONFIG.md).

## New in v0.3 — the Boot Pack: served on every wake — the agent never starts from nothing
```bash
python -m magnemo.cli bootpack [--scope dev|ops|shared] [--class worker|partner]
```
One command renders `BOOT_PACK.md` — the orientation a fresh session boots
from. Section order is doctrine, for both classes: **(1) the Charter,
verbatim, always first** (an explicit placeholder if not yet promoted — the
Charter is never fabricated); (2) canon digest — every canonical note's
title, one-line summary, and stable path; (3) open threads, staged count,
and the top-5 staged notes by salience; (4) trust-ledger tail.

`--class partner` additionally serves a **RELATIONSHIP LAYER** sourced from
a codex file (voice/lore/relationship — what makes a spawn a partner, not a
clone). Worker boots omit it and stay lean. No codex file, no section: a
partner boot degrades gracefully. The codex source is a pluggable seam —
see [docs/CONFIG.md](docs/CONFIG.md).

The pack is **deterministic**: a pure function of vault state — identical
state yields identical bytes, per class (tested).

## New in v0.3 — Boundary Telemetry — every handoff records where it stopped and why
```bash
python -m magnemo.cli handoff --usage 91 --trigger planned --cut "deferred X" --by NAME
python -m magnemo.cli handoff --report     # every boundary ever, as a table
```
Sessions end at boundaries — the context wall, a planned stop, a compaction —
and untracked boundaries are where continuity silently dies. Each `handoff`
appends a structured telemetry entry to `_ledger/handoffs.jsonl`
(**append-only**: usage %, trigger, what was cut, actor) *and* stages a
provenance-complete handoff note for review like any other memory candidate.
Known historical boundaries can be recorded honestly with `--when`: the entry
keeps both `ts` (when the boundary happened) and `recorded_at` (when it was
written down).

**The ~90% soft-threshold doctrine.** Don't ride to the wall. At ~90% context
usage, write the handoff and stand down — a handoff written *at* the wall is
written in a panic with no room to verify the catch. The first recorded
datum is the scar that set the rule: **Aug 13 2026, 98% usage, trigger=wall**
(operator-confirmed). Everything after ~90% should be boundary work, not new
work; the telemetry exists so the doctrine gets numbers instead of vibes.

## New in v0.3 — Foresight counters — what memory costs, measured from day one
```bash
python -m magnemo.cli costs      # per-kind payload costs + the stated baseline
```
Every memory payload served — a retrieval result set, a boot pack — logs an
append-only event to `_ledger/costs.jsonl`: bytes plus a rough token
estimate (bytes/4, documented, swappable for a real tokenizer later).
`cli costs` summarizes per kind and **states the measured baseline** — the
number every future payload optimization (renditions, pointers, adaptive
resolution) gets judged against. First datum: a full worker boot of this
repo's vault costs ~465 tokens. A failed counter never fails the retrieval
it was measuring.

## v0.5.0 "First Trust" — the trust ledger is math

Every actor holds a computed autonomy level per action class (read · stage · merge-code ·
promote-canon · publish), derived only from append-only ledger events: `score = Σ weight ×
0.5^(age/half-life)`, thresholds → L0 frozen … L3 autonomous; L4 keyholder is held by people,
never computed. Grants are ledger records (`magnemo grant`) — a standing order becomes a grant id, so permission is data with a receipt — and the Gate Map
(`magnemo gates`) plus your own scorecard ride every boot pack. `promote-canon` and `publish`
stay keyholder-only forever. Read `docs/TRUST.md`, `docs/GRANTS.md`, `docs/GATES.md`.

## v0.4.0 "First Name" — the product is Magnemo
Ratified 2026-08-20 after the naming gauntlet. Package `magnemo`; CLI `python -m magnemo.cli`
(or `magnemo`); MCP server `magnemo-mcp`. The previous package name is retired.
Full notes: [CHANGELOG.md](CHANGELOG.md).

## New in v0.4 — the four-tool MCP server — the whole agent surface, nothing more
`python -m magnemo.mcp` (or `magnemo-mcp`) exposes **exactly four tools**, each
bound to existing code — `retrieve` · `stage` · `bootpack` · `handoff`. Promotion is not
a tool — promotion is your act, always. Zero deps, stdio, stdlib only.

```
retrieve ─▶ scope gate ─▶ walled BM25 ─▶ budget/rendition (snippet→pointer) ─▶ cost event
stage    ─▶ provenance check ─▶ dup flag ─▶ salience ─▶ _staging/ ─▶ cost event
bootpack ─▶ Charter ─▶ digest ─▶ salience-ranked queue ─▶ LAST HANDOFF ─▶ ledger tail
handoff  ─▶ handoffs.jsonl ─▶ staged note ─▶ next bootpack inherits it
```

Tested invariants: staging is the only write path · provenance mandatory · scope walls
(`MAGNEMO_SCOPE`) · budgets cap payloads with logged truncation · free tier · least privilege.
Three postures (native / mount-and-govern / gateway), full tool reference and cascade
diagrams: **[docs/MCP.md](docs/MCP.md)**. `magnemo-mcp` is the only server.

## The chest — machines die, the memory doesn't
```bash
magnemo chest add git <url-you-own> --label laptop     # Copy B
magnemo chest add path /Volumes/Drawer/vault --label drawer   # Copy C
magnemo chest push                                     # swept for secrets first, every time
magnemo mount --from <url-or-dir> ./vault              # restore onto a new machine
```
Magnemo *conducts* copies to places you own; it never *holds* them. Full
contract: [docs/CHEST.md](docs/CHEST.md).

## Designed-in evolution (do not remove these seams)
- `strength` field + score hook in `search.py` → Phase 2 reinforcement/decay.
- `TrustLedger.pass_rate()` → the L0→L3 graduation math.
- `Index.search()` signature is stable → embedding retrieval swaps in behind it.
- Consolidation/reflection jobs write through `Governance.agent_write` like any
  agent — the sleep cycle inherits the review queue for free.
