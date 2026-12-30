# MAGNEMO for Claude Code

Persistent Memory for AI Agents, in plain local files you own. This plugin mounts the MAGNEMO server for the project
you open Claude Code in: `magnemo-mcp` 0.7.2.2 from PyPI, started by `server.py` with `uv run --frozen` from the plugin's
`uv.lock`, which pins each package by version and hash. The vault is a folder of markdown, `vault/` in that project; the
server makes it on first start. At the start of each session the plugin gives the agent one line, the same line
`magnemo mount` writes into CLAUDE.md: call `bootpack`, `retrieve` before answering, and `stage` each step as it is
finished. A staged note is a proposal: decisions wait for your yes, and rules you can read, change
or turn off keep the day's small notes.

```bash
claude plugin marketplace add Magnemo-AI/MAGNEMO
claude plugin install magnemo
```
Or in one step, inside Claude Code: `/plugin install magnemo --marketplace Magnemo-AI/MAGNEMO`.

No key, no account, no network call of its own. It needs [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer
already on your computer: the plugin never downloads a Python (`uv python install 3.12` adds one). On its first start uv
fetches the two locked packages from PyPI. The rest, and what it does not do: https://github.com/Magnemo-AI/MAGNEMO and
https://magnemo.ai/manual. Licence: Apache-2.0 (LICENSE).
