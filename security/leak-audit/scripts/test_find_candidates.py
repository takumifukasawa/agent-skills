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

    def run_script(self, *args, code=0, env=None):
        r = subprocess.run([sys.executable, *(["-S"] if env else []), SCRIPT, *args], cwd=self.repo, capture_output=True,
                           encoding="utf-8")
        self.assertEqual(r.returncode, code, r.stderr)
        return r

    def gate(self, *args):
        out = self.run_script("--names", "--strict", "--top", "0", *args).stdout
        return {line.split("\t")[2].lower() for line in out.splitlines() if line and not line.startswith("#")}

    def commit(self, name, text, msg="add"):
        os.makedirs(os.path.dirname(os.path.join(self.repo, name)) or self.repo, exist_ok=True)
        self.write(name, text)
        self.git("add", ".")
        self.git("commit", "-q", "-m", msg)

    def test_range_lists_only_what_the_commits_publish(self):
        self.commit("a.md", "zorvexa")
        self.git("tag", "base")
        self.commit("b.md", "quildrax", "support blenquor")
        self.commit("b.md", "nothing")  # removed later, but still published by the earlier commit
        self.commit("vimdrosk.md", "nothing")
        found = self.gate("--range", "HEAD --not base", "--ref", "refs/heads/drimpolva")
        self.assertLessEqual({"quildrax", "blenquor", "vimdrosk", "drimpolva"}, found)
        self.assertNotIn("zorvexa", found)

    def test_range_sees_what_a_merge_commit_wrote(self):
        self.commit("a.md", "one")
        self.git("checkout", "-q", "-b", "side")
        self.commit("b.md", "two")
        self.git("checkout", "-q", "main")
        self.commit("c.md", "three")
        self.git("tag", "base")
        self.git("merge", "-q", "--no-commit", "side")
        self.write("a.md", "one zorvexa")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "merge")
        self.assertIn("zorvexa", self.gate("--range", "HEAD --not base"))

    def kinds(self, text):
        self.write("../t.txt", text)
        out = self.run_script("--names", "--strict", "--top", "0", "--text", os.path.join(self.tmp.name, "t.txt")).stdout
        return {f[2]: f[1] for f in (line.split("\t") for line in out.splitlines() if not line.startswith("#"))}

    def test_ordinary_japanese_words_are_guesses_but_names_are_not(self):
        k = self.kinds("マテリアル\nオフ\nコンパイル\nつきの\n")
        self.assertEqual({k.get(w) for w in ("マテリアル", "オフ", "コンパイル", "つきの")}, {"ja-guess"}, k)
        # a surname in the dictionary, however frequent; a made-up name that is in no word list
        # (the surname is assembled: once a name is in this repo, a push gate no longer reports it)
        k = self.kinds("田" + "中\nサンプラリア\n")
        self.assertEqual({w: v for w, v in k.items() if v not in ("ja-proper-org", "ja-proper-person")}, {})
        self.assertEqual(len(k), 2)

    def test_ticket_key_inside_a_file_name(self):
        key = "FOO" + "-2"
        self.assertEqual(self.kinds(f"see 1-{key}.jpg")[key], "ticket-in-filename")
        self.assertEqual(self.kinds(f"see 1-{key}.jpg\nfixes {key}")[key], "ticket-key")

    def test_base_reads_the_tree_once_however_many_terms(self):
        names = [f"zorv{i:03d}x-quil" for i in range(600)]
        self.commit("a.md", "\n".join(names[:300]))
        self.git("tag", "base")
        self.commit("b.md", "\n".join(names))
        trace = os.path.join(self.tmp.name, "trace")
        os.environ["GIT_TRACE"] = trace
        try:
            found = self.gate("--range", "HEAD --not base", "--base", "base")
        finally:
            del os.environ["GIT_TRACE"]
        self.assertEqual({n for n in found if n.startswith("zorv")}, set(names[300:]))
        with open(trace, encoding="utf-8") as f:
            runs = [line for line in f if "built-in: git" in line]
        self.assertEqual(sum("git cat-file" in r for r in runs), 1)
        self.assertFalse([r for r in runs if "git grep" in r])

    def test_each_text_is_scanned_once_for_all_terms(self):
        sys.path.insert(0, os.path.dirname(SCRIPT))
        import find_candidates
        terms = {"foo", "foo-bar", "_lead", "tail-", "a.b"}
        for text, want in (("foo-barn foot", {"foo"}), ("x_lead _lead", {"_lead"}), ("x_lead", set()), ("tail-x", set()),
                           ("tail- a.b.", {"tail-", "a.b"}), ("foo-bar", {"foo", "foo-bar"}), ("", set())):
            self.assertEqual(find_candidates.WholeWords(terms).find(text), want, text)

    def test_timeout(self):
        r = self.run_script("--timeout", "0.001", "--text", SCRIPT, code=3)
        self.assertIn("not finished", r.stderr)

    def test_base_hides_whole_words_only(self):
        self.commit("a.py", "zorvexa = 1  # quildraxes, サンプラリア")
        self.git("tag", "base")
        self.commit("b.md", "Zorvexa quildrax サンプラリア ミドラリア")
        found = self.gate("--range", "HEAD --not base", "--base", "base")
        self.assertFalse({"zorvexa", "サンプラリア"} & found)
        self.assertLessEqual({"quildrax", "ミドラリア"}, found)

    def test_opening_verbs_are_not_names(self):
        self.commit("a.md", "- Reorder it. Renaming is next. 直す。Rename it\nsold by Refactor\nZorvexa is here", "Rename the file")
        found = self.gate("--range", "HEAD")
        self.assertFalse({"rename", "reorder", "renaming"} & found)
        self.assertLessEqual({"refactor", "zorvexa"}, found)  # mid-sentence it may be a name

    def test_claude_trailer_is_skipped_but_people_are_not(self):
        at = "@"
        self.commit("a.md", "one", f"add\n\nCo-Authored-By: Claude Zorvexa 9 <noreply{at}anthropic.com>\n"
                                   f"Co-Authored-By: Quildrax <q{at}example.com>")
        found = self.gate("--range", "HEAD")
        self.assertNotIn("zorvexa", found)
        self.assertIn("quildrax", found)

    def test_names_leaves_out_numbers_and_plans(self):
        self.commit("a.md", "revenue is 30%\nrelease on 2030-01-02")
        self.assertEqual(set(), self.gate("--range", "HEAD"))

    def test_top_zero_prints_everything(self):
        self.commit("a.md", " ".join("zorvexa" + chr(97 + i) + chr(97 + j) for i in range(20) for j in range(20)))
        self.assertGreaterEqual(len(self.gate("--range", "HEAD")), 400)

    def test_text(self):
        self.write("t.txt", "ask Zorvexa about it")
        self.assertEqual({"zorvexa"}, self.gate("--text", "t.txt"))

    def test_strict_fails_when_it_cannot_check(self):
        self.commit("a.md", "zorvexa")
        r = self.run_script("--range", "HEAD --not nowhere", "--strict", code=2)
        self.assertIn("could not check", r.stderr)
        self.run_script("--range", "HEAD", "--base", "nowhere", "--strict", code=2)
        # -S: no site-packages, so neither janome nor wordfreq can be imported
        self.run_script("--range", "HEAD", "--strict", code=2, env=True)
        self.run_script("--range", "HEAD", env=True)


if __name__ == "__main__":
    unittest.main()
