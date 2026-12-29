# Known limits (0.7.2.1)

What MAGNEMO does not do, or does only so far. Each limit says the release that closes it, or that it is by design and why.
Where neither is true yet, it says no release is named.

## The yes
- **A yes in the chat counts; the record says how it was given.** The agent
  cannot keep a note on its own authority: it carries your yes. Over MCP the
  engine cannot tell your keyboard from the model's tool call, so the ledger
  writes that yes `chat-text:<client> · unverified`; a click your client draws
  or a terminal yes is a verified one. A model that misreads you, or words
  slipped into the conversation, can call `keep` too. That is why a yes in the
  chat counts half in the Trust Ledger's arithmetic, why at most 50 notes a day
  are kept that way (`chat_keeps_per_day` in `_config/magnemo.json`; the day is
  the local day of the computer the vault is on, reset at its midnight), and why
  a note Sentinel is holding is not kept by it: a hold needs a verified yes.
  `magnemo yes <id>` at your terminal makes a chat yes verified, and the first
  yes stays on the record. By design; `magnemo init --strict` takes only verified ones.
- **The terminal yes is checked.** `magnemo yes` (and `no`, `clear`, `promote`) requires an
  interactive terminal (a TTY on stdin) and a name in `trust.humans`, the
  vault's list of people whose yes counts; a name, not a password. It refuses
  with no TTY (an agent's tool call, a script, a pipe), with `MAGNEMO_AGENT`
  set, from inside an MCP session, or for a name not on the list, and each
  refusal is a line in the ledger. It is a check on the hand, not a credential:
  a process that allocates its own TTY, clears `MAGNEMO_AGENT` and
  names a listed person passes — an agent with your shell and your terminal is
  still you. By design.
- **A new vault's starter rules keep some notes without asking you.** `magnemo init` puts three rules in force and
  prints them: a line a person said (with its exact words and their name) and a moment the agent marked are kept by
  rule at the end of a session; the other notes of the day fold into one digest. The agent chooses the label: MAGNEMO
  checks that a quote is there and that a person is named, not that the person said it. Decisions, playbooks and the
  Charter always wait for you. Everything kept by rule says so and leaves with your no. By design; `magnemo rules off` ends the rules.
- **The gate is on what is kept, not on what is written.** It stops a wrong
  thing from becoming memory without your yes or your rule; it does not stop a
  wrong thing from being written. Reading the note before you say yes is the
  part no tool does for you. By design.
- **The question at the pause is drawn by your client, not by MAGNEMO.** At a
  handoff the server asks the client to ask you (MCP elicitation) about the
  notes that wait, and takes the client's answer. A client set up to answer for
  you, by a hook or a harness, can: MAGNEMO refuses an answer that comes back in
  under 300 ms and logs it, and that catches only the crude case. Every yes says
  which surface it came through. By design: MCP gives a server no other way to ask.

## Where it runs
- **One client is tested end to end.** Claude Code. Claude Desktop and Cursor are next, and close in 0.7.3; every other
  block in the README is written from that client's own docs. `magnemo mount` writes Claude Code's `.mcp.json` and
  the first line in `CLAUDE.md` (`--file .cursor/mcp.json` writes Cursor's rule); other clients take their config by hand.
- **Local and single-machine.** The vault is plain markdown on one disk. To have it on two, you sync the folder the way
  you sync any other; git is the tested path. By design: the files are yours, and there is no server of MAGNEMO's to hold them.
- **The review queue is a command line.** `magnemo review` reads and answers it, and the files open in any editor. By design.
- **Python 3.11+ required.** Standard library only, nothing else to install. By design.
- **macOS and Linux.** Windows paths have not been run; no release is named yet.

## What it finds and records
- **Keyword retrieval, not embeddings.** Search ranks by the words in your notes (BM25): fast, repeatable, and
  explainable, with no model in the loop. A question in entirely different words can miss. By design today.
- **Sentinel reads patterns, not meaning.** It holds what looks like a secret or an injection, and labels what looks like
  an email address or a phone number, so the backup asks once per remote before that note goes there. A contact
  written another way ("jane at acme dot io"), a name, or an address on its own is not labelled. The inbox door
  and the Room do not label contacts, and notes staged before 0.6.11 carry no label. By design.
- **The record can lag the code within a turn.** An agent often writes a few steps' code at once and stages each step
  after it. The handoff closes the gap; a crash mid-turn loses what was not yet staged, as any crash does. By design.
- **The end of a session is the client's word for it.** The rules run when the client closes the server or `handoff` is
  called. A client that kills the server outright skips it, and the twelve-hour pass does the work at the next start. By design.
- **A fold counts what the ledger recorded.** Months before a vault's ledger began fold as quieter than they were. By design.
- **Token counts are estimates.** Bytes divided by four, for the trend and not for a bill. By design.
- **Trust weights are version 1, as of 0.7.2.** The half-lives and thresholds will be tuned on the record;
  `promote-canon` and `publish` stay with a person in code, whatever the weights.
- **The vault format can still change before 1.0, as of 0.7.2.** The files stay plain markdown, and a change comes with
  its migration in the CHANGELOG.

## The door
- **The door is as safe as the tunnel and the key.** It listens on 127.0.0.1; the public address and its https are the
  tunnel's (cloudflared or ngrok). Anyone who holds a key can read what the key's scope allows, stage notes, and carry a yes in the
  chat with `keep`: the engine cannot see the chat, so a key holder can claim a yes you did not give. Each one is
  ledgered unverified under the key's name, counts half, and stops at the day's cap; none clears a Sentinel hold. Give a
  key only to a client you would let keep notes, or make it `--scope read`. By design.
- **A key in a client's settings is a secret you guard.** It is shown once and kept here only as its hash. `magnemo door
  key revoke <name>` ends one; `magnemo door close` ends them all. By design.
- **A key's scope is what it was made with.** A key made before 0.7.1 reads and stages on every partition: make it again to
  narrow it. A handoff's own note lands in the vault's default partition, whatever the key's partitions. By design.
- **The door is open only while your computer is.** It is a process on your machine, and it closes when the machine
  sleeps. By design. A quick tunnel's address changes each time it starts; a fixed address closes that in 0.7.3.
- **A client that needs OAuth cannot use the door yet.** ChatGPT is one; it closes in 0.7.3. claude.ai takes the key
  (Sign-in method: API key, or Request headers where the dialog shows it).
- **In a hosted client the yes is said in the chat.** At a handoff the door asks the client to ask you once; where the
  client does not draw the question, you say keep and `keep` carries it, ledgered unverified. By design.

An edge that is not on this list is worth a report: open an issue, or write to hello@magnemo.ai.
