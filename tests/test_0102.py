"""Tests for Sieve Notes 0.13.0: blank ask values."""

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from sieve_notes import pack_vault  # noqa: E402

VAULT = str(REPO / "examples" / "vault_wikilink")


class TestBlankAskValue(unittest.TestCase):
    """A blank ask value counts as placeholder_unfilled."""

    def test_empty_string_counts_as_unfilled(self):
        r = pack_vault(VAULT, roots=["index.md"], hops=0,
                       template="basic", values={"課題": ""})
        self.assertNotIn("error", r)
        insp = r["inspection"]["placeholder_unfilled"]
        self.assertEqual(insp["count"], 1)
        self.assertEqual(insp["labels"], ["課題"])

    def test_whitespace_only_counts_as_unfilled(self):
        r = pack_vault(VAULT, roots=["index.md"], hops=0,
                       template="basic", values={"課題": "   "})
        self.assertNotIn("error", r)
        insp = r["inspection"]["placeholder_unfilled"]
        self.assertEqual(insp["count"], 1)
        self.assertEqual(insp["labels"], ["課題"])

    def test_missing_key_still_raises_ask_missing(self):
        r = pack_vault(VAULT, roots=["index.md"], hops=0,
                       template="basic", values={})
        self.assertEqual(r["error"], "ask_missing")

    def test_non_empty_value_is_clean(self):
        r = pack_vault(VAULT, roots=["index.md"], hops=0,
                       template="basic", values={"課題": "x"})
        self.assertNotIn("error", r)
        self.assertEqual(r["inspection"]["placeholder_unfilled"]["count"], 0)


class TestVersionBump(unittest.TestCase):
    def test_version_is_0110(self):
        import sieve_notes
        self.assertEqual(sieve_notes.__version__, "0.13.0")


if __name__ == "__main__":
    unittest.main()
