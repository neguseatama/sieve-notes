"""Sieve Notes 0.9.0 — acceptance tests for the reply-check feature.

The reply-check helpers are standard-library, deterministic, and reproducible.
These tests pin the quote, math and link expectations against the wikilink
example vault (with one added math note), and check that no quote or math
string ever reaches the return dict or the CLI stdout/stderr.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402

CLI = [sys.executable, str(REPO / "sieve_notes.py")]
EX_VAULTS = REPO / "examples"
WIKILINK = EX_VAULTS / "vault_wikilink"

# The 21-line reply of the canonical scenario: one blockquote (exact match),
# one bracket with extra spacing (spacing match), one short bracket, one
# absent bracket, three display-math blocks (exact, absent, spacing) and six
# wikilinks (three to index, one to ideas/plan, one broken, one more broken).
REPLY_TEXT = (
    "# reply\n"
    "\n"
    "> まず索引 [[index]] を読む。\n"
    "\n"
    "「まず索引  [[index]]  を読む。」\n"
    "\n"
    "[[index]] [[ideas/plan]] [[missing-note]] [[nothing]] 「abcdefg」\n"
    "\n"
    "「this quote does not appear anywhere」\n"
    "\n"
    "$$\n"
    "a + b\n"
    "$$\n"
    "\n"
    "$$\n"
    "c + d\n"
    "$$\n"
    "\n"
    "$$\n"
    "a   + b\n"
    "$$\n"
)

MATH_NOTE_TEXT = "$$\na + b\n$$\n"

ALL_PATHS = ["daily/2026-11-28.md", "ideas/plan.md", "index.md", "math.md"]


def run_cli(args, env_extra=None, cwd=None):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(CLI + list(args), capture_output=True,
                          encoding="utf-8", env=env, cwd=cwd)


def jrun(args, env_extra=None):
    proc = run_cli(list(args) + ["--format", "json"], env_extra=env_extra)
    parsed = json.loads(proc.stdout) if proc.stdout else None
    return proc, parsed


def _make_vault(td):
    """Copy the wikilink example vault and add the math note."""
    vault = Path(td) / "vault"
    shutil.copytree(str(WIKILINK), str(vault))
    (vault / "math.md").write_text(MATH_NOTE_TEXT, encoding="utf-8")
    return vault


def _hash8(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


class TestPathsFromReceipt(unittest.TestCase):
    """paths_from_receipt reads a pack receipt and returns sorted paths."""

    def test_dict_receipt_sorted(self):
        receipt = {"notes": [{"path": "b.md"}, {"path": "a.md"},
                             {"path": "c/d.md"}]}
        self.assertEqual(sieve_notes.paths_from_receipt(receipt),
                         ["a.md", "b.md", "c/d.md"])

    def test_json_string_receipt(self):
        receipt = json.dumps({"notes": [{"path": "z.md"}, {"path": "a.md"}]})
        self.assertEqual(sieve_notes.paths_from_receipt(receipt),
                         ["a.md", "z.md"])

    def test_empty_receipt(self):
        self.assertEqual(sieve_notes.paths_from_receipt({}), [])
        self.assertEqual(sieve_notes.paths_from_receipt({"notes": []}), [])

    def test_entries_without_path_are_skipped(self):
        receipt = {"notes": [{"path": "b.md"}, {"sha256": "deadbeef"},
                             {"path": "a.md"}]}
        self.assertEqual(sieve_notes.paths_from_receipt(receipt),
                         ["a.md", "b.md"])

    def test_round_trip_with_pack_vault(self):
        with tempfile.TemporaryDirectory() as td:
            vault = _make_vault(td)
            packed = sieve_notes.pack_vault(str(vault),
                                            roots=["index.md"], hops=1,
                                            direction="out")
            self.assertNotIn("error", packed)
            paths = sieve_notes.paths_from_receipt(packed["receipt"])
            self.assertEqual(paths, ["daily/2026-11-28.md",
                                     "ideas/plan.md", "index.md"])


class TestReplyCheckCanonical(unittest.TestCase):
    """The canonical 21-line reply against the wikilink vault with math.md."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_totals_match_expected(self):
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        t = r["totals"]
        self.assertEqual(t["quotes"], 4)
        self.assertEqual(t["quotes_by_level"],
                         {"exact": 1, "spacing": 1, "absent": 1, "short": 1})
        self.assertEqual(t["math"], 3)
        self.assertEqual(t["math_by_level"],
                         {"exact": 1, "spacing": 1, "absent": 1})
        self.assertEqual(t["links"], 6)
        self.assertEqual(t["links_by_state"],
                         {"resolved": 4, "broken": 2,
                          "ambiguous": 0, "fragment_missing": 0})
        self.assertEqual(t["links_in_scope"], 4)

    def test_blockquote_quote_exact_match(self):
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        q = r["quotes"][0]
        self.assertEqual(q["type"], "blockquote")
        self.assertEqual(q["start_line"], 3)
        self.assertEqual(q["end_line"], 3)
        self.assertEqual(q["level"], "exact")
        self.assertEqual(q["matches"],
                         [{"path": "ideas/plan.md", "line": 5}])
        # The quote string is not in the row.
        self.assertNotIn("text", q)
        self.assertNotIn("string", q)
        # The sha256 is the first 8 hex of the stripped quote.
        expected_sha = _hash8("まず索引 [[index]] を読む。")
        self.assertEqual(q["sha256"], expected_sha)
        self.assertEqual(q["chars"], len("まず索引 [[index]] を読む。"))

    def test_bracket_quote_spacing_match(self):
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        q = r["quotes"][1]
        self.assertEqual(q["type"], "bracket")
        self.assertEqual(q["start_line"], 5)
        self.assertEqual(q["level"], "spacing")
        self.assertEqual(q["matches"], [{"path": "ideas/plan.md"}])
        # No line number on spacing matches.
        self.assertNotIn("line", q["matches"][0])

    def test_bracket_quote_short(self):
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        q = r["quotes"][2]
        self.assertEqual(q["type"], "bracket")
        self.assertEqual(q["start_line"], 7)
        self.assertEqual(q["level"], "short")
        self.assertEqual(q["matches"], [])
        self.assertEqual(q["chars"], len("abcdefg"))

    def test_bracket_quote_absent(self):
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        q = r["quotes"][3]
        self.assertEqual(q["type"], "bracket")
        self.assertEqual(q["start_line"], 9)
        self.assertEqual(q["level"], "absent")
        self.assertEqual(q["matches"], [])

    def test_math_exact_match(self):
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        m = r["math"][0]
        self.assertEqual(m["start_line"], 11)
        self.assertEqual(m["end_line"], 13)
        self.assertEqual(m["level"], "exact")
        self.assertEqual(m["matches"], [{"path": "math.md"}])
        self.assertNotIn("line", m["matches"][0])
        expected_sha = _hash8("$$\na + b\n$$")
        self.assertEqual(m["sha256"], expected_sha)
        self.assertEqual(m["chars"], len("$$\na + b\n$$"))

    def test_math_absent(self):
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        m = r["math"][1]
        self.assertEqual(m["start_line"], 15)
        self.assertEqual(m["end_line"], 17)
        self.assertEqual(m["level"], "absent")
        self.assertEqual(m["matches"], [])

    def test_math_spacing_match(self):
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        m = r["math"][2]
        self.assertEqual(m["start_line"], 19)
        self.assertEqual(m["end_line"], 21)
        self.assertEqual(m["level"], "spacing")
        self.assertEqual(m["matches"], [{"path": "math.md"}])

    def test_links_six_total(self):
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        links = r["links"]
        self.assertEqual(len(links), 6)
        # Three [[index]] on lines 3, 5, 7 — all resolved to index.md.
        index_links = [l for l in links if l["target"] == "index.md"]
        self.assertEqual(len(index_links), 3)
        for l in index_links:
            self.assertEqual(l["state"], "resolved")
            self.assertEqual(l["reason"], None)
            self.assertTrue(l["in_scope"])
            self.assertEqual(l["sha256"], _hash8("index"))
        self.assertEqual([l["start_line"] for l in index_links],
                         [3, 5, 7])
        # ideas/plan on line 7 — resolved and in scope.
        plan_link = next(l for l in links if l["target"] == "ideas/plan.md")
        self.assertEqual(plan_link["start_line"], 7)
        self.assertEqual(plan_link["state"], "resolved")
        self.assertTrue(plan_link["in_scope"])
        self.assertEqual(plan_link["sha256"], _hash8("ideas/plan"))
        # Two broken links on line 7.
        broken = [l for l in links if l["state"] == "broken"]
        self.assertEqual(len(broken), 2)
        self.assertEqual(sorted(l["target"] for l in broken),
                         ["missing-note", "nothing"])
        for l in broken:
            self.assertFalse(l["in_scope"])
            self.assertEqual(l["reason"], "no_such_note")
        self.assertEqual(broken[0]["sha256"], _hash8(broken[0]["target"]))

    def test_no_quote_or_math_strings_in_result(self):
        """The quote and math strings must not appear anywhere in the row."""
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        # Quote strings: the blockquote content, the bracket contents.
        forbidden_quotes = [
            "まず索引 [[index]] を読む。",      # blockquote + bracket (collapsed)
            "まず索引  [[index]]  を読む。",    # bracket with extra spacing
            "abcdefg",
            "this quote does not appear anywhere",
        ]
        # Math strings: the three display-math blocks.
        forbidden_math = [
            "$$\na + b\n$$",
            "$$\nc + d\n$$",
            "$$\na   + b\n$$",
        ]
        blob = json.dumps(r, ensure_ascii=False)
        for s in forbidden_quotes + forbidden_math:
            self.assertNotIn(s, blob,
                             f"quote/math string leaked into result: {s!r}")

    def test_deterministic_same_input_twice(self):
        r1 = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                     paths=ALL_PATHS)
        r2 = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                     paths=ALL_PATHS)
        self.assertEqual(json.dumps(r1, sort_keys=True, ensure_ascii=False),
                         json.dumps(r2, sort_keys=True, ensure_ascii=False))

    def test_crlf_reply_same_result(self):
        crlf_reply = REPLY_TEXT.replace("\n", "\r\n")
        r_lf = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                       paths=ALL_PATHS)
        r_crlf = sieve_notes.reply_check(str(self.vault), crlf_reply,
                                         paths=ALL_PATHS)
        self.assertEqual(json.dumps(r_lf, sort_keys=True, ensure_ascii=False),
                         json.dumps(r_crlf, sort_keys=True,
                                    ensure_ascii=False))

    def test_paths_input_order_does_not_matter(self):
        r1 = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                     paths=ALL_PATHS)
        r2 = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                     paths=list(reversed(ALL_PATHS)))
        self.assertEqual(json.dumps(r1, sort_keys=True, ensure_ascii=False),
                         json.dumps(r2, sort_keys=True, ensure_ascii=False))


class TestReplyCheckBuffers(unittest.TestCase):
    """The buffers parameter overrides the on-disk body of a path."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_buffer_overrides_disk_for_matching(self):
        # The on-disk plan.md does not contain "buffered sentence here".
        # A buffer that does contain it makes the exact match succeed.
        buffered_plan = "# 企画\n\nbuffered sentence here\n"
        r = sieve_notes.reply_check(
            str(self.vault),
            "「buffered sentence here」\n",
            paths=["ideas/plan.md"],
            buffers={"ideas/plan.md": buffered_plan},
        )
        q = r["quotes"][0]
        self.assertEqual(q["level"], "exact")
        self.assertEqual(q["matches"],
                         [{"path": "ideas/plan.md", "line": 3}])

    def test_buffer_math_block_is_compared(self):
        buffered = "$$\nq + r\n$$\n"
        r = sieve_notes.reply_check(
            str(self.vault),
            "$$\nq + r\n$$\n",
            paths=["index.md"],
            buffers={"index.md": buffered},
        )
        m = r["math"][0]
        self.assertEqual(m["level"], "exact")
        self.assertEqual(m["matches"], [{"path": "index.md"}])

    def test_missing_path_skipped(self):
        # A path that is neither on disk nor in buffers is skipped silently.
        r = sieve_notes.reply_check(
            str(self.vault),
            "「buffered sentence here」\n",
            paths=["ideas/plan.md", "does-not-exist.md"],
            buffers={"ideas/plan.md": "# 企画\n\nbuffered sentence here\n"},
        )
        q = r["quotes"][0]
        self.assertEqual(q["level"], "exact")
        # The missing path did not contribute a match.
        self.assertEqual([m["path"] for m in q["matches"]], ["ideas/plan.md"])


class TestReplyCheckMinChars(unittest.TestCase):
    """The min_chars threshold marks short quotes without checking them."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_default_min_chars_eight(self):
        # "short" is 5 chars: below the default of 8.
        r = sieve_notes.reply_check(str(self.vault), "「short」\n",
                                    paths=ALL_PATHS)
        self.assertEqual(r["quotes"][0]["level"], "short")

    def test_lower_threshold_checks_short_quote(self):
        # With min_chars=3, "short" (5 chars) is checked: it is absent.
        r = sieve_notes.reply_check(str(self.vault), "「short」\n",
                                    paths=ALL_PATHS, min_chars=3)
        self.assertEqual(r["quotes"][0]["level"], "absent")

    def test_threshold_at_boundary(self):
        # At min_chars=5, "short" (5 chars) is NOT short (>= min_chars).
        r = sieve_notes.reply_check(str(self.vault), "「short」\n",
                                    paths=ALL_PATHS, min_chars=5)
        self.assertEqual(r["quotes"][0]["level"], "absent")
        # At min_chars=6, "short" (5 chars) IS short (< min_chars).
        r = sieve_notes.reply_check(str(self.vault), "「short」\n",
                                    paths=ALL_PATHS, min_chars=6)
        self.assertEqual(r["quotes"][0]["level"], "short")


class TestReplyCheckCodeFenceExclusion(unittest.TestCase):
    """Quotes, brackets and links inside code fences are not counted."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_brackets_in_code_fence_not_counted(self):
        reply = (
            "```\n"
            "「this looks like a quote but is inside a fence」\n"
            "```\n"
        )
        r = sieve_notes.reply_check(str(self.vault), reply,
                                    paths=ALL_PATHS)
        self.assertEqual(r["totals"]["quotes"], 0)

    def test_wikilink_in_code_fence_not_counted(self):
        reply = (
            "```\n"
            "[[index]] [[missing-note]]\n"
            "```\n"
        )
        r = sieve_notes.reply_check(str(self.vault), reply,
                                    paths=ALL_PATHS)
        self.assertEqual(r["totals"]["links"], 0)

    def test_brackets_in_blockquote_not_counted_as_brackets(self):
        # A bracket inside a blockquote line is excluded from bracket quotes
        # (the blockquote itself becomes one quote).
        reply = "> 「inside a blockquote」\n"
        r = sieve_notes.reply_check(str(self.vault), reply,
                                    paths=ALL_PATHS)
        # One blockquote quote, no bracket quotes.
        self.assertEqual(len(r["quotes"]), 1)
        self.assertEqual(r["quotes"][0]["type"], "blockquote")


class TestReplyCheckEmptyAndEdge(unittest.TestCase):
    """Empty replies and empty path lists are handled cleanly."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_empty_reply(self):
        r = sieve_notes.reply_check(str(self.vault), "", paths=ALL_PATHS)
        self.assertEqual(r["totals"]["quotes"], 0)
        self.assertEqual(r["totals"]["math"], 0)
        self.assertEqual(r["totals"]["links"], 0)
        self.assertEqual(r["quotes"], [])
        self.assertEqual(r["math"], [])
        self.assertEqual(r["links"], [])

    def test_empty_paths_all_quotes_absent(self):
        # With no material notes, every checkable quote is absent.
        r = sieve_notes.reply_check(str(self.vault),
                                    "「this quote does not appear anywhere」\n",
                                    paths=[])
        self.assertEqual(r["totals"]["quotes"], 1)
        self.assertEqual(r["quotes"][0]["level"], "absent")
        # Links still resolve against the vault index.
        r2 = sieve_notes.reply_check(str(self.vault), "[[index]]\n",
                                     paths=[])
        self.assertEqual(r2["totals"]["links"], 1)
        self.assertEqual(r2["links"][0]["state"], "resolved")
        self.assertFalse(r2["links"][0]["in_scope"])


class TestReplyCheckCli(unittest.TestCase):
    """The reply-check CLI command."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)
        self.reply_file = Path(self._td.name) / "reply.md"
        self.reply_file.write_text(REPLY_TEXT, encoding="utf-8")

    def tearDown(self):
        self._td.cleanup()

    def test_text_output_is_just_counts(self):
        proc = run_cli([
            "reply-check", str(self.vault), str(self.reply_file),
            "--path", "index.md",
            "--path", "ideas/plan.md",
            "--path", "daily/2026-11-28.md",
            "--path", "math.md",
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = [l for l in proc.stdout.splitlines() if l]
        self.assertEqual(lines, ["quotes 4", "math 3", "links 6"])

    def test_json_output_has_expected_shape(self):
        proc, data = jrun([
            "reply-check", str(self.vault), str(self.reply_file),
            "--path", "index.md",
            "--path", "ideas/plan.md",
            "--path", "daily/2026-11-28.md",
            "--path", "math.md",
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(data["command"], "reply-check")
        self.assertEqual(data["notes_version"], sieve_notes.NOTES_VERSION)
        self.assertEqual(data["totals"]["quotes"], 4)
        self.assertEqual(data["totals"]["math"], 3)
        self.assertEqual(data["totals"]["links"], 6)
        self.assertEqual(data["totals"]["links_in_scope"], 4)
        # The quote and math strings are not in the JSON output.
        blob = proc.stdout
        for s in ["まず索引 [[index]] を読む。", "abcdefg",
                  "this quote does not appear anywhere",
                  "$$\na + b\n$$", "$$\nc + d\n$$", "$$\na   + b\n$$"]:
            self.assertNotIn(s, blob, f"leaked string: {s!r}")
        # The link targets ARE in the output.
        self.assertIn("index.md", blob)
        self.assertIn("ideas/plan.md", blob)
        self.assertIn("missing-note", blob)
        self.assertIn("nothing", blob)

    def test_no_quote_or_math_strings_on_stdout_or_stderr(self):
        proc = run_cli([
            "reply-check", str(self.vault), str(self.reply_file),
            "--path", "index.md",
            "--path", "ideas/plan.md",
            "--path", "daily/2026-11-28.md",
            "--path", "math.md",
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        forbidden = [
            "まず索引 [[index]] を読む。",
            "まず索引  [[index]]  を読む。",
            "abcdefg",
            "this quote does not appear anywhere",
            "$$\na + b\n$$",
            "$$\nc + d\n$$",
            "$$\na   + b\n$$",
        ]
        for s in forbidden:
            self.assertNotIn(s, proc.stdout)
            self.assertNotIn(s, proc.stderr)

    def test_min_chars_option(self):
        proc, data = jrun([
            "reply-check", str(self.vault), str(self.reply_file),
            "--path", "index.md",
            "--path", "ideas/plan.md",
            "--path", "daily/2026-11-28.md",
            "--path", "math.md",
            "--min-chars", "3",
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        # With min_chars=3, the "short" bracket (5 chars) is checked: absent.
        levels = [q["level"] for q in data["quotes"]]
        self.assertEqual(levels.count("short"), 0)
        self.assertEqual(levels.count("absent"), 2)  # was 1, now 2

    def test_receipt_flag_reads_paths(self):
        # Make a receipt via pack, then feed it to reply-check.
        receipt_file = Path(self._td.name) / "receipt.json"
        packed = sieve_notes.pack_vault(str(self.vault),
                                        roots=["index.md"], hops=1,
                                        direction="out")
        self.assertNotIn("error", packed)
        receipt_file.write_text(
            json.dumps(packed["receipt"], ensure_ascii=False, sort_keys=True),
            encoding="utf-8")
        proc, data = jrun([
            "reply-check", str(self.vault), str(self.reply_file),
            "--receipt", str(receipt_file),
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        # The receipt carried 3 notes (no math.md); the totals are unaffected
        # (math.md still on disk but not in the material list, so the exact
        # and spacing math matches drop to absent).
        self.assertEqual(data["totals"]["quotes"], 4)
        self.assertEqual(data["totals"]["links"], 6)
        # math.md is not in the receipt's paths, so the math blocks do not
        # match anything.
        math_levels = [m["level"] for m in data["math"]]
        self.assertEqual(math_levels.count("absent"), 3)

    def test_missing_path_and_receipt_is_invalid(self):
        proc, data = jrun([
            "reply-check", str(self.vault), str(self.reply_file),
        ])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(data["error"], "invalid_option")

    def test_both_path_and_receipt_is_invalid(self):
        receipt_file = Path(self._td.name) / "receipt.json"
        receipt_file.write_text(json.dumps({"notes": [{"path": "x.md"}]}),
                                encoding="utf-8")
        proc, data = jrun([
            "reply-check", str(self.vault), str(self.reply_file),
            "--path", "index.md",
            "--receipt", str(receipt_file),
        ])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(data["error"], "invalid_option")

    def test_missing_vault_is_input_not_found(self):
        proc, data = jrun([
            "reply-check", str(Path(self._td.name) / "no-such-vault"),
            str(self.reply_file),
            "--path", "index.md",
        ])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(data["error"], "input_not_found")

    def test_missing_reply_file_is_input_not_found(self):
        proc, data = jrun([
            "reply-check", str(self.vault),
            str(Path(self._td.name) / "no-such-reply.md"),
            "--path", "index.md",
        ])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(data["error"], "input_not_found")

    def test_invalid_min_chars_is_invalid_option(self):
        proc, data = jrun([
            "reply-check", str(self.vault), str(self.reply_file),
            "--path", "index.md",
            "--min-chars", "not-a-number",
        ])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(data["error"], "invalid_option")

    def test_crlf_reply_same_stdout(self):
        # Write the reply with CRLF line endings.
        crlf_file = Path(self._td.name) / "reply_crlf.md"
        crlf_file.write_bytes(REPLY_TEXT.replace("\n", "\r\n").encode("utf-8"))
        proc_lf = run_cli([
            "reply-check", str(self.vault), str(self.reply_file),
            "--path", "index.md",
            "--path", "ideas/plan.md",
            "--path", "daily/2026-11-28.md",
            "--path", "math.md",
            "--format", "json",
        ])
        proc_crlf = run_cli([
            "reply-check", str(self.vault), str(crlf_file),
            "--path", "index.md",
            "--path", "ideas/plan.md",
            "--path", "daily/2026-11-28.md",
            "--path", "math.md",
            "--format", "json",
        ])
        self.assertEqual(proc_lf.stdout, proc_crlf.stdout)

    def test_deterministic_same_cli_twice(self):
        args = [
            "reply-check", str(self.vault), str(self.reply_file),
            "--path", "index.md",
            "--path", "ideas/plan.md",
            "--path", "daily/2026-11-28.md",
            "--path", "math.md",
            "--format", "json",
        ]
        proc1 = run_cli(args)
        proc2 = run_cli(args)
        self.assertEqual(proc1.stdout, proc2.stdout)


class TestReplyCheckNoLeakViaHashes(unittest.TestCase):
    """The sha256 of each row matches the source string but the string is gone."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_quote_shas_are_consistent_but_strings_absent(self):
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        # The sha256 of each quote matches the expected source string.
        expected = [
            ("まず索引 [[index]] を読む。", r["quotes"][0]),
            ("まず索引  [[index]]  を読む。", r["quotes"][1]),
            ("abcdefg", r["quotes"][2]),
            ("this quote does not appear anywhere", r["quotes"][3]),
        ]
        for src, row in expected:
            self.assertEqual(row["sha256"], _hash8(src),
                             f"sha mismatch for {row['type']} on line "
                             f"{row['start_line']}")
            self.assertEqual(row["chars"], len(src))
        # None of the source strings appear in the serialized result.
        blob = json.dumps(r, ensure_ascii=False)
        for src, _ in expected:
            self.assertNotIn(src, blob)

    def test_math_shas_are_consistent_but_strings_absent(self):
        r = sieve_notes.reply_check(str(self.vault), REPLY_TEXT,
                                    paths=ALL_PATHS)
        expected = [
            ("$$\na + b\n$$", r["math"][0]),
            ("$$\nc + d\n$$", r["math"][1]),
            ("$$\na   + b\n$$", r["math"][2]),
        ]
        for src, row in expected:
            self.assertEqual(row["sha256"], _hash8(src))
            self.assertEqual(row["chars"], len(src))
        blob = json.dumps(r, ensure_ascii=False)
        for src, _ in expected:
            self.assertNotIn(src, blob)


if __name__ == "__main__":
    unittest.main()
