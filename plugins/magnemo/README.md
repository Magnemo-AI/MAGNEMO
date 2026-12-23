# MAGNEMO for Claude Code

Persistent Memory for AI Agents, in plain local files you own. This plugin mounts the MAGNEMO server
(`uvx magnemo-mcp==0.7.1`, pinned) for the project you open Claude Code in. The vault is a folder of markdown,
`vault/` in that project; the server makes it on first start. At the start of each session the plugin gives the agent
one line, the same line `magnemo mount` writes into CLAUDE.md: call `bootpack`, `retrieve` before answering, and
`stage` each step as it is finished. A staged note is a proposal; your keep makes it Memory.

```bash
claude plugin marketplace add Magnemo-AI/MAGNEMO
claude plugin install magnemo
```
Or in one step, inside Claude Code: `/plugin install magnemo --marketplace Magnemo-AI/MAGNEMO`.

No key, no account, no network call of its own. It needs `uv` (for `uvx`). The rest, and what it does not do:
https://github.com/Magnemo-AI/MAGNEMO and https://magnemo.ai/manual. Licence: Apache-2.0 (LICENSE).
