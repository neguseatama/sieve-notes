"""Sieve Notes 0.8.0 — acceptance tests for `diet_text` and `chunks`.

The two helpers are standard-library, deterministic, and idempotent. These
tests pin the diet-text and chunks expectations from the release notes
against the wikilink example vault.
"""

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402

EX_VAULTS = REPO / "examples"


class TestDietText(unittest.TestCase):
    """Diet-text expectations for `diet_text`."""

    def test_fullwidth_alnum(self):
        result = sieve_notes.diet_text("ＡＢＣ１２３ test")
        self.assertEqual(result["text"], "ABC123 test")
        self.assertEqual(result["before"]["tokens"], 11)
        self.assertEqual(result["after"]["tokens"], 3)
        self.assertEqual(result["saved_tokens"], 8)
        self.assertEqual(result["saved_percent"], 73)
        self.assertEqual(result["applied"], {
            "fullwidth_alnum": 1,
            "trailing_space": 0,
            "blank_runs": 0,
            "space_runs": 0,
        })

    def test_space_runs(self):
        result = sieve_notes.diet_text("a  b")
        self.assertEqual(result["text"], "a b")
        self.assertEqual(result["applied"]["space_runs"], 1)
        self.assertEqual(result["applied"]["fullwidth_alnum"], 0)
        self.assertEqual(result["applied"]["trailing_space"], 0)
        self.assertEqual(result["applied"]["blank_runs"], 0)

    def test_trailing_space(self):
        result = sieve_notes.diet_text("a \nb")
        self.assertEqual(result["text"], "a\nb")
        self.assertEqual(result["applied"]["trailing_space"], 1)

    def test_hard_break_preserved(self):
        # 2+ trailing spaces with a non-empty next line is a hard break: kept.
        result = sieve_notes.diet_text("a  \nb")
        self.assertEqual(result["text"], "a  \nb")
        self.assertEqual(result["applied"]["trailing_space"], 0)

    def test_blank_runs(self):
        result = sieve_notes.diet_text("a\n\n\n\nb\n")
        self.assertEqual(result["text"], "a\n\nb\n")
        self.assertEqual(result["applied"]["blank_runs"], 1)

    def test_code_fence_protected(self):
        text = "```\nx  y\n\n\n\nz\n```\n"
        result = sieve_notes.diet_text(text)
        self.assertEqual(result["text"], text)
        self.assertEqual(result["applied"], {
            "fullwidth_alnum": 0,
            "trailing_space": 0,
            "blank_runs": 0,
            "space_runs": 0,
        })

    def test_table_protected(self):
        text = "| a  | b |\n|---|---|\n"
        result = sieve_notes.diet_text(text)
        self.assertEqual(result["text"], text)
        self.assertEqual(result["applied"]["space_runs"], 0)

    def test_link_span_protected(self):
        result = sieve_notes.diet_text("[[a  b]] and  c")
        self.assertEqual(result["text"], "[[a  b]] and c")
        self.assertEqual(result["applied"]["space_runs"], 1)

    def test_indented_code_protected(self):
        text = "    code  here\n"
        result = sieve_notes.diet_text(text)
        self.assertEqual(result["text"], text)
        self.assertEqual(result["applied"]["space_runs"], 0)

    def test_idempotent(self):
        text = "ＡＢＣ  test  \n\n\n\nb\n"
        r1 = sieve_notes.diet_text(text)
        r2 = sieve_notes.diet_text(r1["text"])
        self.assertEqual(r2["saved_tokens"], 0)
        self.assertEqual(r2["saved_percent"], 0)
        self.assertEqual(r2["applied"], {
            "fullwidth_alnum": 0,
            "trailing_space": 0,
            "blank_runs": 0,
            "space_runs": 0,
        })
        # The second call's text must equal the first call's text.
        self.assertEqual(r2["text"], r1["text"])

    def test_abc_no_change(self):
        result = sieve_notes.diet_text("abc")
        self.assertEqual(result["saved_tokens"], 0)
        self.assertEqual(result["saved_percent"], 0)
        self.assertEqual(result["applied"], {
            "fullwidth_alnum": 0,
            "trailing_space": 0,
            "blank_runs": 0,
            "space_runs": 0,
        })

    def test_link_guard_preserves_links(self):
        # The trailing-space rule must not strip a hard break that is the
        # only separator inside a wikilink target — the guard keeps the
        # link set Φ stable.
        text = "[[a|b]] c  \nd"
        result = sieve_notes.diet_text(text)
        # The link span [[a|b]] is preserved; the trailing spaces on the
        # first line are removed (next line is non-empty, but only 2 spaces
        # would be a hard break — here the rule keeps hard breaks, so the
        # text should be unchanged on that line).
        # Actually, 2 trailing spaces + non-empty next line = hard break, kept.
        self.assertEqual(result["text"], "[[a|b]] c  \nd")

    def test_fullwidth_only_letters_and_digits(self):
        # Fullwidth colon (：) is NOT touched (only alnum).
        result = sieve_notes.diet_text("Ａ：Ｂ")
        self.assertEqual(result["text"], "A：B")
        self.assertEqual(result["applied"]["fullwidth_alnum"], 1)


class TestChunks(unittest.TestCase):
    """Chunks expectations for `chunks` on the wikilink example."""

    @classmethod
    def setUpClass(cls):
        cls.text = sieve_notes._normalize_text(
            (EX_VAULTS / "vault_wikilink" / "index.md").read_text("utf-8"))

    def _assert_concat_equals_text(self, result):
        combined = "".join(c["text"] for c in result)
        self.assertEqual(combined, self.text)

    def test_max_200_one_chunk(self):
        result = sieve_notes.chunks(self.text, 200)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["tokens"], 129)
        self.assertFalse(result[0]["oversize"])
        self._assert_concat_equals_text(result)

    def test_max_100_two_chunks(self):
        result = sieve_notes.chunks(self.text, 100)
        self.assertEqual(len(result), 2)
        self.assertEqual([c["tokens"] for c in result], [79, 50])
        self.assertFalse(any(c["oversize"] for c in result))
        self._assert_concat_equals_text(result)

    def test_max_60_three_chunks_first_oversize(self):
        result = sieve_notes.chunks(self.text, 60)
        self.assertEqual(len(result), 3)
        self.assertEqual([c["tokens"] for c in result], [63, 45, 22])
        self.assertTrue(result[0]["oversize"])
        self.assertFalse(result[1]["oversize"])
        self.assertFalse(result[2]["oversize"])
        self._assert_concat_equals_text(result)

    def test_max_30_four_chunks_first_oversize(self):
        result = sieve_notes.chunks(self.text, 30)
        self.assertEqual(len(result), 4)
        self.assertEqual([c["tokens"] for c in result], [63, 16, 29, 22])
        self.assertTrue(result[0]["oversize"])
        self.assertFalse(result[1]["oversize"])
        self.assertFalse(result[2]["oversize"])
        self.assertFalse(result[3]["oversize"])
        self._assert_concat_equals_text(result)

    def test_indices_are_sequential(self):
        result = sieve_notes.chunks(self.text, 30)
        self.assertEqual([c["index"] for c in result], [0, 1, 2, 3])

    def test_start_end_lines_cover_full_range(self):
        result = sieve_notes.chunks(self.text, 30)
        self.assertEqual(result[0]["start_line"], 1)
        # The text has 19 lines (including the trailing empty line).
        self.assertEqual(result[-1]["end_line"], 19)
        # Each chunk's start_line is the previous chunk's end_line + 1.
        for i in range(1, len(result)):
            self.assertEqual(result[i]["start_line"],
                             result[i - 1]["end_line"] + 1)

    def test_frontmatter_is_one_atom(self):
        text = "---\nkey: value\n\n\nkey2: value2\n---\nbody\n"
        result = sieve_notes.chunks(text, 1000)
        # The frontmatter is one atom (not split by the internal blank line).
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["text"], text)

    def test_code_fence_is_one_atom(self):
        text = "intro\n\n```\n\n\n\ncode\n```\n\noutro\n"
        result = sieve_notes.chunks(text, 1000)
        # Three atoms: intro, code fence, outro — packed into one chunk.
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["text"], text)

    def test_table_is_one_atom(self):
        text = "intro\n\n| a | b |\n|---|---|\n| c | d |\n\noutro\n"
        result = sieve_notes.chunks(text, 1000)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["text"], text)

    def test_heading_attaches_to_next_atom(self):
        # A heading alone never ends up as the last chunk; it attaches to
        # the next atom.
        text = "# Title\n\nparagraph\n"
        result = sieve_notes.chunks(text, 1000)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["text"], text)

    def test_trailing_headings_form_own_atom(self):
        # If headings are at the end with no following atom, they form
        # their own atom.
        text = "paragraph\n\n# Trailing\n"
        result = sieve_notes.chunks(text, 1000)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["text"], text)


class TestVocabulary(unittest.TestCase):
    """The 0.8.0 vocabulary constants are present and well-formed."""

    def test_diet_rules(self):
        self.assertEqual(sieve_notes.DIET_RULES,
                         ("fullwidth_alnum", "trailing_space", "blank_runs",
                          "space_runs"))

    def test_pack_granularities(self):
        self.assertEqual(sieve_notes.PACK_GRANULARITIES,
                         ("full", "sections", "outline", "info"))

    def test_pack_directions(self):
        self.assertEqual(sieve_notes.PACK_DIRECTIONS, ("out", "in", "both"))

    def test_pack_inspection_words(self):
        self.assertEqual(sieve_notes.PACK_INSPECTION_WORDS,
                         ("outside_reference", "broken_link",
                          "placeholder_unfilled", "over_budget"))

    def test_pack_verify_words(self):
        self.assertEqual(sieve_notes.PACK_VERIFY_WORDS,
                         ("reproduced", "changed"))

    def test_pack_verify_causes(self):
        self.assertEqual(sieve_notes.PACK_VERIFY_CAUSES,
                         ("note_changed", "note_missing", "template_changed",
                          "buffer_not_verifiable"))

    def test_pack_error_words(self):
        self.assertEqual(sieve_notes.PACK_ERROR_WORDS,
                         ("no_sections", "unknown_template",
                          "unknown_placeholder", "ask_missing",
                          "bad_selection", "output_exists",
                          "output_inside_vault"))

    def test_pack_placeholder_words(self):
        self.assertEqual(sieve_notes.PACK_PLACEHOLDER_WORDS,
                         ("materials", "note.count", "note.paths",
                          "context.diagnostics", "context.changes", "goal",
                          "constraints"))


if __name__ == "__main__":
    unittest.main()
