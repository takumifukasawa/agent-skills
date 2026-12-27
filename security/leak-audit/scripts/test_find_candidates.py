#!/usr/bin/env python3
"""Regression tests for find_candidates.py. Run: uv run --with janome --with wordfreq python test_find_candidates.py

Names are made up. Each test builds a throwaway repo.
"""
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "find_candidates.py")


class Candidates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.tmp.name, "r")
        os.mkdir(self.repo)
        self.git("init", "-q", "-b", "main")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-c", "user.email=t" + "@" + "t", "-c", "user.name=t", *args], cwd=self.repo, check=True)

    def write(self, name, text):
        with open(os.path.join(self.repo, name), "w", encoding="utf-8") as f:
            f.write(text + "\n")

    def terms(self, cwd=None):
        out = subprocess.run([sys.executable, SCRIPT, "--history"], cwd=cwd or self.repo, capture_output=True,
                             encoding="utf-8", check=True).stdout
        return {line.split("\t")[2].lower() for line in out.splitlines() if line and not line.startswith("#")}

    def test_unlisted_single_words_in_prose(self):
        self.write("a.md", "shipped with zorvexa and QUILDRAX; the common word yesterday; fixed in df3d2e8 (ETA25)")
        self.write("tool", "#!/bin/sh\nplivotar=1")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "support blenquor")
        self.git("branch", "feat/drimpolva")
        found = self.terms()
        self.assertLessEqual({"zorvexa", "quildrax", "blenquor", "drimpolva"}, found)
        self.assertFalse({"yesterday", "common", "df3d2e8", "eta25", "plivotar"} & found)

    def test_lowercase_identifiers_in_code_stay_out(self):
        self.write("a.py", "zorvexa = 1")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "add")
        self.assertNotIn("zorvexa", self.terms())

    def test_linked_worktree_uses_the_known_file_of_the_main_tree(self):
        self.write(".gitignore", ".public-check.*")
        self.write("a.md", "zorvexa and quildrax")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "add")
        self.write(".public-check.known", "zorvexa")
        wt = os.path.join(self.tmp.name, "wt")
        self.git("worktree", "add", "-q", "--detach", wt)
        found = self.terms(wt)
        self.assertIn("quildrax", found)
        self.assertNotIn("zorvexa", found)


if __name__ == "__main__":
    unittest.main()
