"""The MAGNEMO server for Claude Code: magnemo-mcp from PyPI, at the version and hashes in uv.lock.

uv starts this file in the plugin's folder, so the vault's place comes from the project Claude Code opened:
`vault/` in it, or MAGNEMO_VAULT if you set one."""
import os
import sys

if not os.environ.get("MAGNEMO_VAULT"):
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    if not project:
        sys.exit("MAGNEMO: no project folder (CLAUDE_PROJECT_DIR) and no MAGNEMO_VAULT; nothing was started.")
    os.environ["MAGNEMO_VAULT"] = os.path.join(project, "vault")

from magnemo.mcp import main  # noqa: E402

if __name__ == "__main__":
    main()
