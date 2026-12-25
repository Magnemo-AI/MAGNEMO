"""0.7.1 · the Claude Code plugin (P-106 addendum F §2): our own marketplace in the repo; the plugin mounts the
pinned server with a vault in the project, and gives the agent mount's first line, word for word."""
import json, os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from magnemo.firstline import FIRST_LINE

SERVER = "0.7.1"                  # the engine the plugin is locked to: PyPI's, so it moves after a carry, never before
PLUGIN = SERVER + ".1"            # the plugin's directory form: the same server, started from a lock

BASE = next((b for b in (ROOT, os.path.join(ROOT, "registry", "public-root"))
             if os.path.exists(os.path.join(b, ".claude-plugin", "marketplace.json"))), None)


@unittest.skipIf(BASE is None, "no marketplace in this tree")
class ThePlugin(unittest.TestCase):
    def load(self, *p):
        with open(os.path.join(BASE, *p), encoding="utf-8") as f:
            return f.read()

    def test_the_marketplace_lists_one_plugin_at_the_pinned_version(self):
        m = json.loads(self.load(".claude-plugin", "marketplace.json"))
        self.assertEqual(m["name"], "magnemo")
        self.assertEqual([(p["name"], p["version"], p["source"]) for p in m["plugins"]],
                         [("magnemo", PLUGIN, "./plugins/magnemo")])

    def test_the_server_is_pinned_to_the_pinned_version_with_no_key(self):
        cfg = json.loads(self.load("plugins", "magnemo", ".mcp.json"))["mcpServers"]["magnemo"]
        here = "${CLAUDE_PLUGIN_ROOT}"
        self.assertEqual((cfg["command"], cfg["args"]), ("uv", [
            "run", "--directory", here, "--project", here, "--frozen", "--isolated", "--no-dev", "--no-build",
            "--no-config", "--no-python-downloads", here + "/server.py"]))
        self.assertNotIn("env", cfg)
        self.assertEqual(json.loads(self.load("plugins", "magnemo", ".claude-plugin", "plugin.json"))["version"], PLUGIN)

    def test_the_lock_is_pypis_two_packages_at_the_pinned_version(self):
        project = self.load("plugins", "magnemo", "pyproject.toml")
        self.assertIn('dependencies = ["magnemo-mcp==%s"]' % SERVER, project)
        self.assertNotIn("[tool", project)
        self.assertNotIn("[build-system]", project)
        packages = self.load("plugins", "magnemo", "uv.lock").split("[[package]]")[1:]
        fetched = [p for p in packages if 'source = { registry = "https://pypi.org/simple" }' in p]
        self.assertEqual(len(packages) - len(fetched), 1)                      # the plugin itself, virtual
        self.assertEqual([p.split('"')[1:4:2] for p in fetched], [["magnemo", SERVER], ["magnemo-mcp", SERVER]])
        for p in fetched:
            self.assertRegex(p, r'-py3-none-any\.whl", hash = "sha256:[0-9a-f]{64}"')

    def test_the_vault_is_the_projects_and_never_the_plugins(self):
        server = self.load("plugins", "magnemo", "server.py")
        stop = server.index("from magnemo.mcp import main")
        env = dict(os.environ)
        try:
            for given, want in (({"CLAUDE_PROJECT_DIR": "/p"}, os.path.join("/p", "vault")),
                                ({"CLAUDE_PROJECT_DIR": "/p", "MAGNEMO_VAULT": "/v"}, "/v")):
                os.environ.pop("MAGNEMO_VAULT", None)
                os.environ.update(given)
                exec(server[:stop], {})
                self.assertEqual(os.environ["MAGNEMO_VAULT"], want)
            os.environ.pop("MAGNEMO_VAULT", None)
            os.environ.pop("CLAUDE_PROJECT_DIR", None)
            with self.assertRaises(SystemExit):
                exec(server[:stop], {})
        finally:
            os.environ.clear()
            os.environ.update(env)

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
