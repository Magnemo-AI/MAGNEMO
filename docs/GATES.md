# GATES — the Gate Map

A **gate** is a named door onto the vault or the repo. Each belongs to one
action class, has a keyholder, and is in exactly one state at any moment.
`magnemo gates` renders the map; every boot pack carries it under `## GATES`,
so a session never has to guess where the walls are.

```
magnemo gates [--as-of ISO] [--json]
```

## States

| state | meaning |
|---|---|
| `locked` | keyholders only. Nothing computed and no grant opens it. |
| `open` | any actor may pass, inside the walls that govern the class — the scope wall for `read`, the partition wall and review queue for `stage`. |
| `delegated` | a keyholder has granted non-keyholder actors a level in the gate's class. The map names them, their level, the grant id, and its scope. |

## The default map — one gate (P-108)

MAGNEMO governs one thing: what becomes Memory. The default config ships one
gate, `canon`; the boot pack of a vault with only that gate opens on "MAGNEMO
governs one thing: what becomes Memory. Your work, your code, your design, your
judgment are yours — never ask permission for them…" and shows no Gate Map and
no autonomy ladder. A company's vault that wants MAGNEMO to govern more (the
boardroom's does) adds the gates below to its own file
(`magnemo.config.add_company_gates`, or by hand); the boot pack then shows the
whole map and each agent's own levels. A file an older init wrote (the six gates,
"The Founder" on them) reads as the one gate unless the vault's own Charter
speaks of a founder.

## A company's map

| gate | class | configured | keyholder | note |
|---|---|---|---|---|
| `retrieve` | read | open | scope wall (`MAGNEMO_SCOPE`) | canon, then the agent's own staged notes, marked; never another agent's |
| `staging` | stage | open | partition wall + review queue | the only write door; provenance mandatory; keyholders review after |
| `main` | merge-code | **computed** | you | self-merge only at effective L2+ under an active grant; one log line per merge |
| `gate-code` | merge-code | locked | you | *the gates do not merge changes to the gates* — `trust.py`, `grants.py`, `gates.py`, `governance.py`, `mcp.py`, `server.py`, `vault/_config/` |
| `canon` | promote-canon | locked | you | promote: the person — your `keep` carries their yes from the chat (ledgered unverified); `magnemo yes` at their terminal is the verified yes. · keyholder-only forever |
| `publish` | publish | locked | you | PyPI, npm, tags, releases, repo settings and renames · keyholder-only forever |

Definitions live in config (`trust.gates`, the founder's file: name, class,
state, keyholder, note, paths). Two things config cannot do: open a keyholder-only
gate (read back as `locked` whatever is written), or make a locked gate honour
a grant — a grant on `merge-code` delegates `main`, never `gate-code`.

The keyholder's word (P-108): the defaults say `you`. Once a Charter is kept, the
boot pack names the person by the Charter's first line (`keyholder: you (the
Charter: "…")`). A vault's own word shows as written; a file written before 0.6.13
says "The Founder", which reads as `you` unless the vault's own Charter speaks of a
founder.

## How state is derived

A gate configured `computed` reads as **delegated** while any *active* grant
(docs/GRANTS.md) covers its class for a non-keyholder actor at `as_of`; otherwise
**locked**. Grants to declared keyholders are not delegations — keyholders already hold
the key. `locked` and `open` gates never change by computation; only a founder
config edit moves them.

`last change` is the latest issue / revoke / consume timestamp among grants
covering the class, or `genesis` when none exist. `grant history` lists every
grant covering the class with its state, so a locked gate still shows the
grants that were *tried* against it.

## In the boot pack

`## GATES` sits directly after the Charter (and the relationship layer, for
partner boots) and before the canon digest. It is rendered at **ledger time** —
the timestamp of the latest ledger entry — never the wall clock, so the pack
remains a pure function of vault bytes: same vault, same pack.

```
## GATES

The Gate Map at ledger time 2026-08-20T10:16:26Z. …
- **main** (merge-code): DELEGATED · keyholder: you
  - delegated to `claude-worker` at L2 under grant `G0001` — own PRs to main · assigned missions only (a standing order, recorded as a grant so the permission has a receipt)
  - self-merge only at effective L2+ under an active grant; one log line per merge
- **gate-code** (merge-code): LOCKED · keyholder: you
  - the gates do not merge changes to the gates
- **canon** (promote-canon): LOCKED · keyholder: you · keyholder-only forever
```

A session reading this knows, before it reads a single memory: which doors are
open, which are its own by grant, and which will never be.
