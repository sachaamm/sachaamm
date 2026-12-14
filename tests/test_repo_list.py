"""Liste des depots ecrite dans le README : contenu, et surtout ce qui n'en sort pas."""
import json, os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import render_repo_list as rl
from statslib import repo_kind

SECRET = "Client Acme invoicing portal"


def repo(rid, private, commits, **kw):
    r = {"id": rid, "private": private, "fork": False, "is_mine": True,
         "my_commits": commits, "languages": {}, "markers": [], "dependencies": [],
         "loc": {"written": {"TypeScript": 12000}, "vendored": {}}}
    r.update(kw)
    return r


DATA = {
    "generated_at": "2026-12-14T04:17:00Z",
    "account": {"login": "sachaamm"},
    "repos": [
        repo("sachaamm/public-lib", False, 40, description="A public | library",
             pull_requests=7),
        repo("sachaamm/secret-app", True, 300, description=SECRET,
             readme={"excerpt": SECRET}, markers=["Angular"],
             languages={"C#": 10, "TypeScript": 10}, pull_requests=12),
        repo("private-042", True, 5, languages={"Python": 10}, pull_requests=0),
        repo("someone/forked", False, 0, fork=True),
        repo("org/not-mine", False, 0, is_mine=False),
        repo("org/contrib", True, 9, is_mine=False),
        repo("sachaamm/old", False, 2, loc=None),
    ],
}


class TestTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.md = rl.table(DATA)

    def test_private_text_never_leaks(self):
        self.assertNotIn("Acme", self.md)

    def test_private_gets_a_stack_based_description(self):
        self.assertIn("| **secret-app** \U0001F512 | Angular + .NET web app |", self.md)

    def test_anonymous_repo_keeps_its_id(self):
        self.assertIn("`private-042` \U0001F512 | Python tooling", self.md)

    def test_public_repo_is_linked_with_its_own_description(self):
        self.assertIn("[**public-lib**](https://github.com/sachaamm/public-lib)", self.md)
        self.assertIn("A public \\| library", self.md)

    def test_forks_and_foreign_repos_without_commits_are_left_out(self):
        self.assertNotIn("forked", self.md)
        self.assertNotIn("not-mine", self.md)

    def test_foreign_repo_i_committed_to_shows_its_owner(self):
        self.assertIn("**org/contrib** \U0001F512", self.md)

    def test_sorted_by_my_commits(self):
        self.assertLess(self.md.index("secret-app"), self.md.index("public-lib"))

    def test_missing_measures_show_a_dash_not_zero(self):
        line = [l for l in self.md.splitlines() if "/old)" in l][0]
        self.assertIn("| — | — | 2 |", line)

    def test_summary_and_totals(self):
        self.assertIn("All 5 repositories</b> (2 public · 3 private)", self.md)
        self.assertIn("| **Total** | | **48k** | **19** | **356** |", self.md)


class TestSplice(unittest.TestCase):
    def test_replaces_between_markers_and_keeps_crlf(self):
        fd, path = tempfile.mkstemp(suffix=".md")
        os.close(fd)
        with open(path, "wb") as f:
            f.write(b"top\r\n<!-- REPO-LIST:START -->\r\nSTALE-CONTENT\r\n<!-- REPO-LIST:END -->\r\nbottom\r\n")
        dfd, dpath = tempfile.mkstemp(suffix=".json")
        with os.fdopen(dfd, "w", encoding="utf-8") as f:
            json.dump(DATA, f)
        rl.README, rl.DATA = path, dpath
        try:
            rl.main()
            rl.main()                      # idempotent
            out = open(path, "rb").read().decode("utf-8")
        finally:
            os.unlink(path); os.unlink(dpath)
        self.assertNotIn("STALE-CONTENT", out)
        self.assertEqual(out.count("REPO-LIST:START"), 1)
        self.assertTrue(out.startswith("top\r\n") and out.endswith("bottom\r\n"))
        self.assertNotIn("\r\r", out)
        self.assertNotIn("\n", out.replace("\r\n", ""))

    def test_missing_markers_fail_loudly(self):
        with self.assertRaises(SystemExit):
            rl.splice("no markers here", "x")


class TestRepoKind(unittest.TestCase):
    def test_unity(self):
        self.assertEqual(repo_kind({"languages": {"C#": 1, "ShaderLab": 1}}),
                         "Unity game project")

    def test_llm_suffix(self):
        self.assertEqual(repo_kind({"languages": {"TypeScript": 1},
                                    "dependencies": ["@anthropic-ai/sdk"]}),
                         "Node.js / TypeScript project · LLM integration")

    def test_nothing_known(self):
        self.assertEqual(repo_kind({}), "—")


if __name__ == "__main__":
    unittest.main()
