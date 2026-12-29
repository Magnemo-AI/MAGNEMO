"""0.7.2.1 · ONE CLICK: a server with no folder named makes one in the person's home; the buttons carry no example path; no link in the docs is dead."""
import base64, json, os, re, subprocess, sys, tempfile, unittest, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIT = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}}}) + "\n"


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class TestTheDefaultVault(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.home = os.path.realpath(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def start(self, vault=None):
        env = {"HOME": self.home, "USERPROFILE": self.home, "PATH": "/usr/bin:/bin", "PYTHONPATH": ROOT, "PYTHONDONTWRITEBYTECODE": "1"}
        if vault is not None:
            env["MAGNEMO_VAULT"] = vault
        return subprocess.run([sys.executable, "-m", "magnemo.mcp"], input=INIT, env=env, cwd="/", capture_output=True, text=True, timeout=60)

    def made(self, *p):
        return os.path.isdir(os.path.join(self.home, *p, "_ledger"))

    def test_no_folder_named_the_old_buttons_path_and_an_empty_one_all_use_the_home_folder(self):
        for v in (None, "", "/absolute/path/to/vault"):
            r = self.start(v)
            self.assertEqual(r.returncode, 0, r.stderr); self.assertIn('"serverInfo"', r.stdout)
            self.assertIn("using " + os.path.join(self.home, "magnemo-vault"), r.stderr)
            self.assertTrue(self.made("magnemo-vault"))
        self.assertEqual(sorted(x for x in os.listdir(self.home) if not x.startswith(".")), ["magnemo-vault"])

    def test_a_folder_the_person_names_is_the_one_used_and_a_tilde_is_the_home_folder(self):
        r = self.start(os.path.join(self.home, "mine")); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("no vault folder named", r.stderr); self.assertTrue(self.made("mine"))
        self.assertEqual(self.start("~/other").returncode, 0); self.assertTrue(self.made("other"))
        self.assertFalse(self.made("magnemo-vault"))

    def test_a_folder_that_cannot_be_made_is_said_in_one_line(self):
        block = os.path.join(self.home, "a-file"); open(block, "w").close()
        r = self.start(os.path.join(block, "vault"))
        self.assertEqual(r.returncode, 2); self.assertIn("cannot make a vault at", r.stderr); self.assertNotIn("Traceback", r.stderr)

    def test_the_doctor_reads_a_mount_with_no_folder_the_way_the_server_does(self):
        from unittest import mock
        from magnemo import doctor
        p = os.path.join(self.home, ".mcp.json")
        def look(env):
            with open(p, "w") as f:
                json.dump({"mcpServers": {"magnemo": {"command": sys.executable, "args": ["-m", "magnemo.mcp"], "env": env}}}, f)
            out = []
            with mock.patch.dict(os.environ, {"HOME": self.home, "USERPROFILE": self.home}):
                doctor.check_mount(out, p)
            return next(x for x in out if x["label"].startswith("mount"))
        first = look({}); self.assertEqual(first["level"], doctor.WARN); self.assertIn("makes it on its first start", first["detail"])
        self.start(); self.assertEqual(look({})["level"], doctor.OK)
        self.assertEqual(look({"MAGNEMO_VAULT": os.path.join(self.home, "gone")})["level"], doctor.FAIL)


class TestThePages(unittest.TestCase):
    def test_the_one_click_buttons_carry_no_folder(self):
        md = read("README.md")
        cursor = json.loads(base64.b64decode(re.search(r"mcp/install\?name=magnemo&config=([^)]+)\)", md).group(1)))
        code = json.loads(urllib.parse.unquote(re.search(r"vscode:mcp/install\?([^)]+)\)", md).group(1)))
        self.assertEqual(cursor, {"command": "uvx", "args": ["magnemo-mcp"]})
        self.assertEqual(code, {"name": "magnemo", "command": "uvx", "args": ["magnemo-mcp"]})

    def test_no_link_in_the_docs_leads_nowhere(self):
        docs = [f for f in ("README.md", "KNOWN_LIMITS.md", "SECURITY.md", "llms-install.md") if os.path.isfile(os.path.join(ROOT, f))]
        docs += ["docs/" + f for f in ("MCP.md", "DOOR.md", "CHEST.md", "TRUST.md", "ROOM.md", "GRANTS.md", "CONFIG.md", "GATES.md", "GUARD.md", "RUN.md", "COMPARED.md")]
        def ids(rel):
            out, text = set(), re.sub(r"(?ms)^```.*?^```", "", read(rel))
            for h in re.findall(r"(?m)^#+ +(.*)$", text):
                h = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h).strip().lower()
                out.add(re.sub(r" ", "-", re.sub(r"[^\w\- ]", "", h)))
            return out
        dead = []
        for rel in docs:
            text = re.sub(r"(?ms)^```.*?^```", "", read(rel))
            for href in re.findall(r"\]\(([^)\s]+)\)", text):
                if re.match(r"[a-z][a-z+.-]*:", href):
                    continue
                path, _, frag = href.partition("#")
                to = os.path.normpath(os.path.join(os.path.dirname(rel), path)) if path else rel
                if not os.path.exists(os.path.join(ROOT, to)) or (frag and to.endswith(".md") and frag not in ids(to)):
                    dead.append(rel + " → " + href)
        self.assertEqual(dead, [])


if __name__ == "__main__":
    unittest.main()
