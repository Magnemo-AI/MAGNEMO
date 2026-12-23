"""0.7.1 · the Claude Code plugin (P-106 addendum F §2): our own marketplace in the repo; the plugin mounts the
pinned server with a vault in the project, and gives the agent mount's first line, word for word."""
import json, os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from magnemo import __version__
from magnemo.firstline import FIRST_LINE

BASE = next((b for b in (ROOT, os.path.join(ROOT, "registry", "public-root"))
             if os.path.exists(os.path.join(b, ".claude-plugin", "marketplace.json"))), None)


@unittest.skipIf(BASE is None, "no marketplace in this tree")
class ThePlugin(unittest.TestCase):
    def load(self, *p):
        with open(os.path.join(BASE, *p), encoding="utf-8") as f:
            return f.read()

    def test_the_marketplace_lists_one_plugin_at_this_version(self):
        m = json.loads(self.load(".claude-plugin", "marketplace.json"))
        self.assertEqual(m["name"], "magnemo")
        self.assertEqual([(p["name"], p["version"], p["source"]) for p in m["plugins"]],
                         [("magnemo", __version__, "./plugins/magnemo")])

    def test_the_server_is_pinned_to_this_version_with_no_key(self):
        cfg = json.loads(self.load("plugins", "magnemo", ".mcp.json"))["mcpServers"]["magnemo"]
        self.assertEqual((cfg["command"], cfg["args"]), ("uvx", ["magnemo-mcp==" + __version__]))
        self.assertEqual(set(cfg["env"]), {"MAGNEMO_VAULT"})
        self.assertEqual(json.loads(self.load("plugins", "magnemo", ".claude-plugin", "plugin.json"))["version"], __version__)

    def test_the_first_line_is_mounts_word_for_word(self):
        self.assertEqual(self.load("plugins", "magnemo", "FIRST_LINE.txt"), FIRST_LINE + "\n")
        hook = json.loads(self.load("plugins", "magnemo", "hooks", "hooks.json"))["hooks"]["SessionStart"][0]["hooks"][0]
        self.assertEqual(hook["command"], 'cat "${CLAUDE_PLUGIN_ROOT}/FIRST_LINE.txt"')

    def test_the_readme_has_the_two_lines_and_forty_words(self):
        r = self.load("plugins", "magnemo", "README.md")
        self.assertIn("claude plugin marketplace add Magnemo-AI/MAGNEMO\nclaude plugin install magnemo", r)
        self.assertGreaterEqual(len(r.split()), 40)


if __name__ == "__main__":
    unittest.main()
