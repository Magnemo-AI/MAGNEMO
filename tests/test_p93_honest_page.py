"""P-93 · THE HONEST PAGE — the docs a stranger reads say what the code does, and nothing stronger; and the suite
runs where a stranger can see it. These tests hold the words, so a claim cannot drift back in."""
import os, re, subprocess, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELF = os.path.join(ROOT, "registry", "public-root")            # the private tree keeps the public root's files here
if not os.path.isdir(SHELF):
    SHELF = ROOT                                                 # the public tree keeps them at its root
PAGES = ("README.md", "KNOWN_LIMITS.md", os.path.join("docs", "MCP.md"))     # these are rendered on magnemo.ai


def read(*parts) -> str:
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


def prose(text: str) -> str:
    """The words a reader meets: no code blocks, no code spans, no badge pictures."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    return re.sub(r"`[^`\n]*`", " ", text).replace("![", "[")


ASYMMETRY = "Your agent gets four verbs and cannot keep a note on its own authority; it carries your yes, and the record says so."

class TestTheYesIsSaidAsItIs(unittest.TestCase):
    """Until the CLI checks who runs `magnemo yes`, the words say "promotion is not an MCP tool" and nothing stronger."""

    def test_no_page_promises_that_only_a_person_can_promote(self):
        for name in PAGES + ("llms-install.md",):
            text = " ".join(read(ROOT, name).lower().split())
            for claim in ("until you say yes", "is a person's click", "it is your act, always", "keyholders alone promote",
                          "nothing is kept until they approve", "waits in a review queue for your yes",
                          "invisible until you promote", "only on your yes", "who promoted it", "zero network calls"):
                self.assertNotIn(claim, text, f"{name}: {claim}")

    def test_the_limit_is_written_down_where_the_limits_are(self):
        limits = " ".join(read(ROOT, "KNOWN_LIMITS.md").split())
        self.assertIn("**A yes in the chat counts; the record says how it was given.**", limits)   # P-106 v3
        self.assertIn("**The terminal yes is checked.**", limits)
        self.assertIn("It is a check on the hand, not a", limits); self.assertNotIn("not checked yet", limits)
        self.assertIn("cannot keep a note on its own authority: it carries your yes", limits)
        self.assertIn("a note Sentinel is holding is not kept by it: a hold needs a verified yes", limits)
        self.assertIn("KNOWN_LIMITS.md", read(ROOT, "README.md").split(ASYMMETRY)[1][:400])
        self.assertIn("at their own terminal is the verified yes", read(ROOT, "docs", "MCP.md"))      # the CLI's door is said once, in the manual
        self.assertIn("the yes check is a check on the hand, not a credential", read(ROOT, "SECURITY.md"))
        self.assertIn("names a listed person passes — an agent with your shell and your terminal is still you", limits)   # the honest hole, last

    def test_the_network_sentence_says_what_doctor_checks_and_names_the_push(self):
        readme = " ".join(read(ROOT, "README.md").split())
        self.assertIn("The package makes no network call of its own (`magnemo doctor` scans it on every run).", readme)
        self.assertIn("One module listens: `magnemo door open` serves 127.0.0.1, only while you run it.", readme)  # 0.7.1
        self.assertIn("The only traffic it starts is `git push` to a backup destination, if you add one", readme)
        self.assertNotIn("imports no network module", readme)          # false since the door (0.7.0) listens
        self.assertIn('LISTENERS = {"door.py"', read(ROOT, "magnemo", "doctor.py"))   # the one listener the sentence names
        self.assertIn("def network_surface", read(ROOT, "magnemo", "doctor.py"))     # the scan the sentence names
        self.assertIn("def _git_push", read(ROOT, "magnemo", "chest.py"))            # and the push it admits

    def test_what_the_mcp_door_does_prove_is_still_said(self):
        self.assertIn(ASYMMETRY, read(ROOT, "README.md"))                                            # P-106 v3 §2.4, the founder's words
        self.assertIn("**The agent cannot keep a note on its own authority; it carries your yes, and the record says so.**", read(ROOT, "docs", "MCP.md"))
        self.assertNotIn("Approving is not one of them", read(ROOT, "README.md"))
        self.assertIn("Through the MCP server, agent writes NEVER reach canonical stores directly", read(ROOT, "README.md"))


class TestOneTruthInEveryPlace(unittest.TestCase):
    def test_one_python_number(self):
        floor = re.search(r'requires-python\s*=\s*">=(\d+\.\d+)"', read(ROOT, "pyproject.toml")).group(1)
        for name in ("README.md", "CONTRIBUTING.md", "KNOWN_LIMITS.md", "llms-install.md", os.path.join("docs", "MCP.md")):
            said = set(re.findall(r"[Pp]ython\s*(?:>=|≥)?\s*(\d\.\d+)", read(ROOT, name)))
            said -= {"3.9", "3.12"} if name == "README.md" else set()          # the README also names the CI's three Pythons
            self.assertLessEqual(said, {floor}, f"{name} names Python {sorted(said)}; pyproject says {floor}")

    def test_a_client_is_called_tested_only_with_a_receipt(self):
        """P-114: the one Works-with line says which clients were run, and the client's own block carries the run's date."""
        readme = read(ROOT, "README.md")
        works = re.findall(r"^Tested end to end: (.+?)\. Set up written for: (.+?)\.$", readme, re.M)
        self.assertEqual(len(works), 1)
        for client in works[0][0].split(", "):
            block = readme.split("**%s** — " % client, 1)[1].split("```", 1)[0]
            self.assertRegex(" ".join(block.split()), r"last run \w+ \d+, 20\d\d: %s [\d.]+, the 0\.\d+\.\d+ server" % client)
            self.assertIn("**One client is tested end to end.** %s." % client, " ".join(read(ROOT, "KNOWN_LIMITS.md").split()))
        for client in works[0][1].split(", "):
            self.assertRegex(readme, r"(?m)^\*\*%s\b[^*]*\*\* — " % re.escape(client))   # each has its block


    def test_the_paste_is_addressed_to_the_client_mount_writes_for(self):
        readme = " ".join(read(ROOT, "README.md").split())
        self.assertNotIn("Cursor, Windsurf, or anything that speaks MCP)", readme)
        self.assertIn("`magnemo mount` step writes `.mcp.json`, the file Claude Code reads", readme)
        cli = read(ROOT, "magnemo", "cli.py")                    # and that is what the code does: one file, .mcp.json by default
        self.assertIn('s.add_argument("--file", default=".mcp.json"', cli)

    def test_no_signature_and_no_wiring_is_claimed(self):
        for name in PAGES:
            text = read(ROOT, name).lower()
            self.assertNotIn("every entry signed", text, name)
            self.assertNotIn("wired together", text, name)


VALUE = re.compile(r"your yes|who approved|approver|plain files|nothing deletes|no network call|zero dependencies|rewind|asof|forward link|"
                   r"change and turn off|choose magnemo when|scope|verified yes|append-only|never served", re.I)
LIMIT = re.compile(r"untested|not tested|open beta|none of that|open question|before trusting|rough edges|will miss|not yet|does not (?:support|solve)|"
                   r"cannot (?!keep a note|change it|be undone)|there is no (?:graph|hosted|web)|is young|may evolve", re.I)
OTHERS = re.compile(r"\b(?:Mem0|Zep|Letta|Basic Memory|Graphiti)\b")


def docs():
    """Every page of the repo a stranger can open from the README, but the file that holds the limits and the changelog."""
    d = os.path.join(ROOT, "docs")
    return ["README.md", "SECURITY.md", "llms-install.md"] + [os.path.join("docs", f) for f in sorted(os.listdir(d)) if f.endswith(".md")]


class TestTheCase(unittest.TestCase):
    """P-114 · THE CASE LAW §4: true, and for MAGNEMO. The guard against saying too much has a twin against saying too little."""

    def test_no_page_has_more_limit_lines_than_value_lines(self):
        for name in ("README.md", os.path.join("docs", "MCP.md"), os.path.join("docs", "DOOR.md")):
            lines = [ln for ln in read(ROOT, name).splitlines() if ln.strip()]
            value, limit = sum(1 for ln in lines if VALUE.search(ln)), sum(1 for ln in lines if LIMIT.search(ln))
            self.assertGreater(value, limit, f"{name}: {value} value lines, {limit} limit lines")

    def test_the_words_that_argued_against_it_are_gone(self):
        for name in docs():
            text = read(ROOT, name).lower()
            for words in ("none of that", "open question", "untested", "before trusting it", "where each of them is ahead"):
                self.assertNotIn(words, text, f"{name}: {words}")

    def test_a_page_that_names_another_product_says_when_to_choose_this_one(self):
        for name in docs():
            text = read(ROOT, name)
            if OTHERS.search(text):
                self.assertIn("**Choose MAGNEMO when** you want to decide what your agent keeps, see who wrote and approved every line, and own the files.", text, name)

    def test_the_first_screen_says_what_it_does_when_to_choose_it_and_why(self):
        top = read(ROOT, "README.md").split("## Install in one paste")[0]
        for words in ("**Choose MAGNEMO when**", "## Why the yes", "On MAGNEMO's own test"):
            self.assertIn(words, top)
        self.assertIsNone(LIMIT.search(top))

    def test_every_number_on_the_first_screen_is_in_the_result_file_it_names(self):
        readme = read(ROOT, "README.md"); top = readme.split("## Install in one paste")[0]
        name = re.search(r"\]\([^)]*?(bench/results/[\d.]+\.md)\)", top).group(1); bench = read(ROOT, *name.split("/"))
        def row(start): return re.search(r"(?m)^\| %s[^|]*\| (.+?) \|$" % re.escape(start), bench).group(1)
        def said(start): return re.search(r"(?m)^\| %s[^|]*\| (.+?) \|$" % re.escape(start), top).group(1)
        for ours, theirs in (("The right memory came back first", "recall top-1"), ("Notes nobody had approved", "hallucinated recall"),
                             ("Memories that name their approver", "provenance: canonical")):
            self.assertEqual([int(n) for n in re.findall(r"\d+", said(ours))[:2]], [int(n) for n in re.findall(r"\d+", row(theirs))[:2]], ours)
        self.assertEqual(int(re.search(r"\d+", said("A search, at the median")).group(0)), round(float(row("retrieve, warm p50").split()[0])))

    def test_the_test_count_is_the_count(self):
        code = "import sys, unittest; print(unittest.TestLoader().discover(sys.argv[1]).countTestCases())"      # in its own process: nothing here is touched
        out = subprocess.run([sys.executable, "-W", "ignore", "-c", code, os.path.dirname(os.path.abspath(__file__))], cwd=ROOT, capture_output=True, text=True)
        n = int(out.stdout.split()[-1])
        self.assertEqual(set(re.findall(r"(\d+) tests\b", read(ROOT, "README.md"))), {str(n)})

    def test_every_limit_says_what_closes_it_and_no_feature_is_among_them(self):
        limits = read(ROOT, "KNOWN_LIMITS.md")
        bullets = re.findall(r"(?ms)^- \*\*(.+?)\*\*(.*?)(?=^- \*\*|^## |^An edge|\Z)", limits)
        self.assertGreater(len(bullets), 15)
        for lead, body in bullets:
            text = " ".join((lead + body).split())
            self.assertRegex(text, r"[Bb]y design|closes? (?:it |that )?in 0\.\d+\.\d+|no release is named yet|as of 0\.\d+\.\d+", lead)
        for feature in ("never stops your agent", "A save is a place", "unless the vault is strict"):
            self.assertNotIn(feature, limits)
        readme = read(ROOT, "README.md")
        for feature in ("It never stops your agent to ask.", "`rewind` returns to it", "`magnemo init --strict`"):
            self.assertIn(feature, readme)


class TestTheWordsLaw(unittest.TestCase):
    """The pages magnemo.ai renders: no "we", no exclamation mark, and the D5 word nowhere."""

    def test_the_rendered_docs_hold_it(self):
        for name in PAGES:
            words = prose(read(ROOT, name))
            self.assertEqual(re.findall(r"\b(?:we|our|ours)\b", words, re.I), [], name)
            self.assertEqual([m for m in re.findall(r"\bus\b", words, re.I) if m != "US"], [], name)
            self.assertNotIn("!", words, name)
            self.assertEqual(re.findall(r"\bhuman\b", words, re.I), [], name)


class TestTheSuiteRunsInPublic(unittest.TestCase):
    WF = os.path.join(SHELF, ".github", "workflows", "test.yml")

    def test_the_workflow_runs_the_whole_suite_on_three_pythons_on_every_push(self):
        wf = read(self.WF)
        self.assertRegex(wf, r"(?m)^on:\n  push:\n  pull_request:\n")
        self.assertIn('python-version: ["3.9", "3.11", "3.12"]', wf)
        self.assertIn("run: python -W ignore -m unittest discover -s tests", wf)
        self.assertIn("fail-fast: false", wf)                     # one Python failing does not hide the others

    def test_it_holds_no_secret_and_can_write_nothing(self):
        wf = read(self.WF)
        self.assertRegex(wf, r"(?m)^permissions:\n  contents: read\n")
        self.assertNotIn("secrets.", wf); self.assertNotIn("pull_request_target", wf)
        self.assertIn("persist-credentials: false", wf)
        uses = re.findall(r"uses:\s*(\S+)", wf)
        self.assertEqual(len(uses), 2)
        for u in uses:                                            # a tag can be moved; a commit cannot
            self.assertRegex(u, r"^actions/(checkout|setup-python)@[0-9a-f]{40}$")
        self.assertIn("runs-on: ubuntu-24.04", wf)                # Python 3.9 is not built for newer runner images

    def test_the_readme_shows_the_runs(self):
        readme = read(ROOT, "README.md")
        self.assertIn("actions/workflows/test.yml/badge.svg", readme)
        self.assertIn("The same suite runs on every push, on Python 3.9, 3.11 and 3.12", readme)


if __name__ == "__main__":
    unittest.main()
