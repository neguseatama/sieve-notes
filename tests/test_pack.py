"""Sieve Notes 0.8.0 — acceptance tests for the pack feature.

The pack helpers are standard-library, deterministic, and reproducible. These
tests pin the selection, formatting, receipt and verification expectations
against the wikilink example vault.
"""

import hashlib
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402

EX_VAULTS = REPO / "examples"
WIKILINK = EX_VAULTS / "vault_wikilink"

_NOTE_BLOCK_RE = re.compile(
    r"%%--note path=([^ ]+) granularity=([^ ]+) sha256=([0-9a-f]+)--%%\n"
    r"(.*?)\n%%--end--%%\n", re.DOTALL)


def _read_normalized(path):
    """Read a note file with the same path the pack uses (decode + LF)."""
    data = path.read_bytes()
    text, _ = sieve_notes._decode_policy(data)
    return sieve_notes._normalize_text(text)


class TestPackSelection(unittest.TestCase):
    """Selection: roots, hops, direction, component."""

    def test_hops_zero_selects_one_note(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0)
        self.assertNotIn("error", r)
        self.assertEqual([n["path"] for n in r["notes"]], ["index.md"])

    def test_hops_one_out_selects_three_notes(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                   direction="out")
        self.assertNotIn("error", r)
        paths = [n["path"] for n in r["notes"]]
        self.assertEqual(set(paths),
                         {"index.md", "daily/2026-11-28.md", "ideas/plan.md"})
        self.assertEqual(len(paths), 3)

    def test_component_selects_three_notes(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"],
                                   component=True)
        self.assertNotIn("error", r)
        paths = [n["path"] for n in r["notes"]]
        self.assertEqual(set(paths),
                         {"index.md", "daily/2026-11-28.md", "ideas/plan.md"})

    def test_unknown_root_is_bad_selection(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["does-not-exist.md"])
        self.assertEqual(r["error"], "bad_selection")

    def test_empty_roots_is_bad_selection(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=[])
        self.assertEqual(r["error"], "bad_selection")

    def test_where_predicate_filters(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"],
                                   hops=1, direction="out",
                                   where=["path:daily/*"])
        self.assertNotIn("error", r)
        self.assertEqual([n["path"] for n in r["notes"]],
                         ["daily/2026-11-28.md"])

    def test_exclude_drops_paths(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"],
                                   hops=1, direction="out",
                                   exclude=["ideas/plan.md"])
        self.assertNotIn("error", r)
        paths = [n["path"] for n in r["notes"]]
        self.assertNotIn("ideas/plan.md", paths)


class TestPackGranularity(unittest.TestCase):
    """Per-note formatting at the four granularities."""

    def test_full_body_bytes_unchanged(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                   direction="out")
        self.assertNotIn("error", r)
        blocks = _NOTE_BLOCK_RE.findall(r["text"])
        self.assertEqual(len(blocks), 3)
        for path, _gran, sha8, body in blocks:
            original = _read_normalized(WIKILINK / path)
            self.assertEqual(body, original)
            body_sha8 = hashlib.sha256(
                body.encode("utf-8")).hexdigest()[:8]
            self.assertEqual(body_sha8, sha8)

    def test_outline_is_headings_only(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0,
                                   default_granularity="outline")
        self.assertNotIn("error", r)
        blocks = _NOTE_BLOCK_RE.findall(r["text"])
        self.assertEqual(len(blocks), 1)
        _path, gran, _sha, body = blocks[0]
        self.assertEqual(gran, "outline")
        self.assertEqual(body, "# 索引\n")

    def test_info_block_has_fixed_fields(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0,
                                   default_granularity="info")
        self.assertNotIn("error", r)
        blocks = _NOTE_BLOCK_RE.findall(r["text"])
        self.assertEqual(len(blocks), 1)
        _path, gran, _sha, body = blocks[0]
        self.assertEqual(gran, "info")
        for key in ("path:", "title:", "tags:", "out_links:", "in_links:",
                    "chars:", "lines:", "bytes:", "tokens:"):
            self.assertIn(key, body)

    def test_sections_extracts_named_section(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["ideas/plan.md"],
                                   hops=0, default_granularity="sections",
                                   section_headings=["進め方"])
        self.assertNotIn("error", r)
        blocks = _NOTE_BLOCK_RE.findall(r["text"])
        self.assertEqual(len(blocks), 1)
        _path, gran, _sha, body = blocks[0]
        self.assertEqual(gran, "sections")
        self.assertIn("進め方", body)
        self.assertNotIn("# 企画", body)

    def test_sections_missing_heading_is_no_sections(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0,
                                   default_granularity="sections",
                                   section_headings=["存在しない見出し"])
        self.assertEqual(r["error"], "no_sections")

    def test_sections_empty_headings_is_no_sections(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0,
                                   default_granularity="sections",
                                   section_headings=[])
        self.assertEqual(r["error"], "no_sections")


class TestPackDeterminism(unittest.TestCase):
    """The same inputs produce byte-identical outputs."""

    def test_same_input_same_output(self):
        r1 = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                    direction="out")
        r2 = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                    direction="out")
        self.assertEqual(r1["text"], r2["text"])
        self.assertEqual(r1["receipt"]["output"]["sha256"],
                         r2["receipt"]["output"]["sha256"])


class TestPackReceiptAndInspection(unittest.TestCase):
    """The receipt and the inspection carry the right shape and counts."""

    def test_receipt_shape(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                   direction="out")
        receipt = r["receipt"]
        self.assertEqual(receipt["engine_version"], sieve_notes.NOTES_VERSION)
        self.assertEqual(receipt["selection"]["roots"], ["index.md"])
        self.assertEqual(receipt["selection"]["hops"], 1)
        self.assertEqual(receipt["selection"]["direction"], "out")
        self.assertFalse(receipt["selection"]["component"])
        self.assertFalse(receipt["diet"])
        self.assertIsNone(receipt["template"])
        self.assertEqual(len(receipt["notes"]), 3)
        for note in receipt["notes"]:
            self.assertEqual(sorted(note.keys()), ["path", "sha256", "source"])
        self.assertIn("sha256", receipt["output"])
        self.assertIn("tokens", receipt["output"])

    def test_inspection_reports_broken_link_in_index(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0)
        insp = r["inspection"]
        self.assertEqual(insp["broken_link"]["count"], 1)
        self.assertEqual(insp["broken_link"]["paths"], ["index.md"])

    def test_inspection_outside_reference_when_partial_selection(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0)
        insp = r["inspection"]
        # index.md links out to daily and ideas notes that are not selected.
        self.assertEqual(insp["outside_reference"]["count"], 2)
        self.assertEqual(sorted(insp["outside_reference"]["paths"]),
                         ["daily/2026-11-28.md", "ideas/plan.md"])

    def test_granularity_map_per_note(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                   direction="out",
                                   default_granularity="outline")
        gran = r["receipt"]["granularity"]
        for path in ("index.md", "daily/2026-11-28.md", "ideas/plan.md"):
            self.assertEqual(gran[path], "outline")


class TestPackDiet(unittest.TestCase):
    """The diet flag applies diet_text before formatting."""

    def test_diet_flag_recorded(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0,
                                   diet=True)
        self.assertTrue(r["receipt"]["diet"])

    def test_diet_keeps_link_set(self):
        # diet_text never changes a link, so the link set of the body is
        # the same before and after. We check that the body still has
        # [[missing-note]].
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0,
                                   diet=True)
        blocks = _NOTE_BLOCK_RE.findall(r["text"])
        self.assertEqual(len(blocks), 1)
        _p, _g, _s, body = blocks[0]
        self.assertIn("[[missing-note]]", body)


class TestPackBuffers(unittest.TestCase):
    """A buffer replaces the disk body and is recorded as source=buffer."""

    def test_buffer_used_and_recorded(self):
        buffer_text = "# 書き換えた本文\n"
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0,
                                   buffers={"index.md": buffer_text})
        self.assertNotIn("error", r)
        note = r["notes"][0]
        self.assertEqual(note["source"], "buffer")
        self.assertEqual(note["path"], "index.md")
        # The body of the buffer is in the materials text.
        self.assertIn("書き換えた本文", r["text"])

    def test_disk_source_recorded(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0)
        self.assertEqual(r["notes"][0]["source"], "disk")


class TestPackBudget(unittest.TestCase):
    """The budget split produces a parts list and over-budget flags."""

    def test_budget_returns_parts(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                   direction="out", budget_tokens=50)
        self.assertNotIn("error", r)
        self.assertIn("parts", r)
        self.assertGreater(len(r["parts"]), 1)
        for i, part in enumerate(r["parts"]):
            self.assertEqual(part["index"], i)

    def test_over_budget_flagged(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                   direction="out", budget_tokens=10)
        self.assertGreater(r["inspection"]["over_budget"]["count"], 0)


class TestPackVerify(unittest.TestCase):
    """Re-running with the same receipt reproduces the output."""

    def test_verify_reproduced(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                   direction="out")
        v = sieve_notes.pack_verify(str(WIKILINK), r["receipt"])
        self.assertEqual(v["result"], "reproduced")
        self.assertEqual(v["causes"], [])

    def test_verify_changed_when_note_modified(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                   direction="out")
        tmp = Path(tempfile.mkdtemp())
        try:
            vault2 = tmp / "vault"
            shutil.copytree(str(WIKILINK), str(vault2))
            with open(vault2 / "index.md", "a", encoding="utf-8") as fh:
                fh.write("\n# 追加セクション\n")
            v = sieve_notes.pack_verify(str(vault2), r["receipt"])
            self.assertEqual(v["result"], "changed")
            types = {c["type"] for c in v["causes"]}
            self.assertIn("note_changed", types)
        finally:
            shutil.rmtree(str(tmp))

    def test_verify_changed_when_note_missing(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                   direction="out")
        tmp = Path(tempfile.mkdtemp())
        try:
            vault2 = tmp / "vault"
            shutil.copytree(str(WIKILINK), str(vault2))
            (vault2 / "ideas" / "plan.md").unlink()
            v = sieve_notes.pack_verify(str(vault2), r["receipt"])
            self.assertEqual(v["result"], "changed")
            types = {c["type"] for c in v["causes"]}
            self.assertIn("note_missing", types)
        finally:
            shutil.rmtree(str(tmp))

    def test_verify_buffer_not_verifiable(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0,
                                   buffers={"index.md": "# buffer\n"})
        v = sieve_notes.pack_verify(str(WIKILINK), r["receipt"])
        self.assertEqual(v["result"], "changed")
        types = {c["type"] for c in v["causes"]}
        self.assertIn("buffer_not_verifiable", types)

    def test_verify_accepts_json_string(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0)
        receipt_json = json.dumps(r["receipt"], sort_keys=True,
                                  ensure_ascii=False)
        v = sieve_notes.pack_verify(str(WIKILINK), receipt_json)
        self.assertEqual(v["result"], "reproduced")


class TestPackDiff(unittest.TestCase):
    """pack_diff compares two receipts note by note."""

    def test_diff_same_receipt(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                   direction="out")
        diff = sieve_notes.pack_diff(r["receipt"], r["receipt"])
        self.assertEqual(diff["counts"],
                         {"added": 0, "removed": 0, "changed": 0,
                          "same": 3})

    def test_diff_changed_note(self):
        r1 = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=1,
                                    direction="out")
        tmp = Path(tempfile.mkdtemp())
        try:
            vault2 = tmp / "vault"
            shutil.copytree(str(WIKILINK), str(vault2))
            with open(vault2 / "index.md", "a", encoding="utf-8") as fh:
                fh.write("\n# 追加\n")
            r2 = sieve_notes.pack_vault(str(vault2), roots=["index.md"],
                                        hops=1, direction="out")
            diff = sieve_notes.pack_diff(r1["receipt"], r2["receipt"])
            self.assertEqual(diff["notes"]["index.md"], "changed")
            self.assertEqual(diff["notes"]["daily/2026-11-28.md"], "same")
            self.assertEqual(diff["notes"]["ideas/plan.md"], "same")
            self.assertEqual(diff["counts"]["changed"], 1)
            self.assertEqual(diff["counts"]["same"], 2)
        finally:
            shutil.rmtree(str(tmp))

    def test_diff_added_removed(self):
        r1 = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0)
        r2 = sieve_notes.pack_vault(str(WIKILINK), roots=["ideas/plan.md"],
                                    hops=0)
        diff = sieve_notes.pack_diff(r1["receipt"], r2["receipt"])
        self.assertEqual(diff["notes"]["index.md"], "removed")
        self.assertEqual(diff["notes"]["ideas/plan.md"], "added")
        self.assertEqual(diff["counts"]["removed"], 1)
        self.assertEqual(diff["counts"]["added"], 1)


class TestPackTemplates(unittest.TestCase):
    """The template system: list, load and substitute."""

    def test_list_templates_returns_eleven(self):
        templates = sieve_notes.list_templates()
        self.assertEqual(len(templates), 11)
        names = {t["name"] for t in templates}
        self.assertEqual(names, set(sieve_notes.PACK_TEMPLATE_NAMES))
        for t in templates:
            self.assertIn("description", t)
            self.assertTrue(t["description"])

    def test_load_template_returns_body(self):
        body = sieve_notes.load_template("basic")
        self.assertIsInstance(body, str)
        self.assertIn("{{materials}}", body)
        self.assertIn("{{ask:", body)

    def test_load_unknown_template(self):
        r = sieve_notes.load_template("does-not-exist")
        self.assertEqual(r["error"], "unknown_template")

    def test_math_verify_mentions_latex(self):
        body = sieve_notes.load_template("math_verify")
        self.assertIn("LaTeX", body)

    def test_fix_from_diff_uses_context_placeholders(self):
        body = sieve_notes.load_template("fix_from_diff")
        self.assertIn("{{context.diagnostics}}", body)
        self.assertIn("{{context.changes}}", body)

    def test_pack_with_template_substitutes_materials(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0,
                                   template="basic",
                                   values={"課題": "ノートの構造"})
        self.assertNotIn("error", r)
        self.assertIn("ノートの構造", r["text"])
        self.assertIn("%%--note path=index.md", r["text"])
        self.assertEqual(r["receipt"]["template"]["name"], "basic")

    def test_pack_ask_missing_returns_error(self):
        r = sieve_notes.pack_vault(str(WIKILINK), roots=["index.md"], hops=0,
                                   template="basic", values={})
        self.assertEqual(r["error"], "ask_missing")

    def test_pack_unknown_placeholder(self):
        # Build a fake template by patching load_template's source path is
        # overkill; instead, call the helper directly with a bad template.
        substituted, error, _unfilled, _empty = sieve_notes._pack_substitute(
            "before {{unknown_thing}} after", "", 0, "", "", "", "", "", {})
        self.assertEqual(error, "unknown_placeholder")

    def test_pack_select_placeholder(self):
        substituted, error, unfilled, _empty = sieve_notes._pack_substitute(
            "choice: {{select:赤|青|緑}}", "", 0, "", "", "", "", "",
            {"赤|青|緑": "青"})
        self.assertIsNone(error)
        self.assertEqual(unfilled, [])
        self.assertEqual(substituted, "choice: 青")

    def test_pack_select_missing_recorded(self):
        substituted, error, unfilled, _empty = sieve_notes._pack_substitute(
            "choice: {{select:赤|青|緑}}", "", 0, "", "", "", "", "", {})
        self.assertIsNone(error)
        self.assertEqual(unfilled, ["赤|青|緑"])


class TestPackVocabulary(unittest.TestCase):
    """The 0.8.0 pack vocabulary constants are present."""

    def test_pack_template_names(self):
        self.assertEqual(sieve_notes.PACK_TEMPLATE_NAMES,
                         ("basic", "check", "transform", "rewrite", "research",
                          "design", "triage", "summarize", "document",
                          "math_verify", "fix_from_diff"))


if __name__ == "__main__":
    unittest.main()
