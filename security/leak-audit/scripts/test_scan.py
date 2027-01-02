#!/usr/bin/env python3
"""Regression tests for scan.py's rules. Run: python3 test_scan.py

Sample tokens are assembled at run time so this file does not itself trip scan.py or check-public.sh.
"""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scan  # noqa: E402

SECRET = re.compile(dict(scan.RULES)["secret"], re.I | re.M)
TAIL = "abcdefghijklmnopqrstuvwx"


class SecretRule(unittest.TestCase):
    def test_hyphenated_names_containing_sk_are_not_secrets(self):
        for text in ("plans/completed/task-completion-integration.md",
                     "decisions/0070-task-creation-without-instructions.md",
                     "see [notes](desk-arrangement-for-the-new-office.md)"):
            self.assertIsNone(SECRET.search(text), text)

    def test_keys_after_punctuation_are_secrets(self):
        for text in ("OPENAI_API_KEY=" + "sk-proj-" + TAIL,
                     '"' + "sk-" + TAIL + '"',
                     "token: " + "gh" + "p_" + TAIL,
                     "AK" + "IA" + "ABCDEFGHIJKLMNOP"):
            self.assertIsNotNone(SECRET.search(text), text)


class CredentialInUrl(unittest.TestCase):
    RULE = re.compile(dict(scan.RULES)["credential in URL"], re.I | re.M)

    def test_passwords_are_found_whatever_the_host(self):
        for scheme, user, host in (("postgres", "app", "db"), ("mysql+pymysql", "root", "localhost:3306"),
                                   ("mongodb+srv", "app", "c0.example.net"), ("redis", "", "cache:6379")):
            text = f"URL={scheme}://{user}:" + "hunter2" + f"@{host}/x"
            self.assertIsNotNone(self.RULE.search(text), text)

    def test_placeholders_and_plain_urls_are_not(self):
        for rest in ("user:${DB_PASS}@db/x", "user:{pw}@db/x", "user:<password>@db/x", "user:%s@db/x", "user:password@db/x",
                     "user:***@db/x", "postgres:postgres@localhost/x", "db:5432/x", "db/x"):
            text = "postgres://" + rest
            self.assertIsNone(self.RULE.search(text), text)


if __name__ == "__main__":
    unittest.main()
