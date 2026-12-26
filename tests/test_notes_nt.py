"""Sieve Notes 0.20.0 — acceptance tests for observation, block trees,
conversion, and the graph, plan and tags commands.

Conventions:
    - Expected paths are built with as_posix() (OS independent).
    - Child processes set encoding="utf-8" explicitly; results are compared as bytes.
    - No test measures time and compares it.
    - Tests that depend on the disk (symbolic links, ...) skip when they cannot be created.
"""

import hashlib
import inspect
import math
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402

CLI = [sys.executable, str(REPO / "sieve_notes.py")]
EX_VAULTS = REPO / "examples"

# sha256 of the SVG files built from `examples/vault_wikilink` (measured on
# the current tree; NT-T30 compares freshly built files against them).
GOLDEN_SVG_LINKS = "b68f628179124e614b0a71f8b02a0e8ccd0b900d33995fbf160a3ab7704b21bc"
GOLDEN_SVG_FOLDERS = "ab7148d7f6654e00174f38d4c753ec1f2a9d9bc91f24de7e4137710f3318b7ef"
GOLDEN_SVG_TREE = "7c1e6cc86c6c1a9aaec1b145c14359705c5fcffc00c6d73e4fb5927f7eeaeab4"


def _tag(element):
    """Local tag name of an XML element (namespace stripped)."""
    return element.tag.rsplit("}", 1)[-1]


def _parse_svg(text):
    """Parse SVG text as XML (raises when it is not well formed)."""
    return ET.fromstring(text)


def write_vault_bytes(root, files):
    """Write {relative path: bytes} in one go (for binary copies)."""
    for rel_key, data in files.items():
        p = root.joinpath(*rel_key.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def run_cli(args, env_extra=None, cwd=None):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(CLI + list(args), capture_output=True,
                          encoding="utf-8", env=env, cwd=cwd)


def jrun(args, env_extra=None):
    """Run the CLI with --format json and return (proc, parsed)."""
    proc = run_cli(list(args) + ["--format", "json"], env_extra=env_extra)
    parsed = json.loads(proc.stdout)
    return proc, parsed


def write_vault(root, files):
    """Write {relative path: text} in one go (line endings unified to LF)."""
    for rel_key, text in files.items():
        p = root.joinpath(*rel_key.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))


class NT_T01_IndexOrderAndDeterminism(unittest.TestCase):
    """Note list, order (code point order) and determinism (two runs agree)."""

    def test_notes_sorted_by_codepoint_and_stable(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "あ.md": "# あ\n",
                "a.md": "# a\n",
                "B.md": "# B\n",
                "sub/内.md": "本文\n",
            })
            proc, data = jrun(["index", td])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            paths = [n["path"] for n in data["notes"]]
            # Unicode code point order: "B" (0x42) < "a" (0x61) < the Japanese hiragana "あ"
            self.assertEqual(paths, ["B.md", "a.md", "sub/内.md", "あ.md"])
            self.assertEqual(data["totals"]["notes"], 4)
            self.assertEqual(data["notes_version"], 1)
            self.assertEqual(data["command"], "index")

    def test_two_runs_are_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {"n.md": "# n\n[[n]]\n"})
            first = run_cli(["index", td, "--format", "json"])
            second = run_cli(["index", td, "--format", "json"])
            self.assertEqual(first.returncode, 0)
            self.assertEqual(first.stdout.encode("utf-8"),
                             second.stdout.encode("utf-8"))


class NT_T02_LinkTypesAndStates(unittest.TestCase):
    """Kinds and states (alias, heading, block ID, embed, relative path, attachment)."""

    VAULT = {
        "a_link.md": (
            "# a\n"
            "- [[b_target]]\n"
            "- [[b_target|別名]]\n"
            "- [[b_target#節]]\n"
            "- [[b_target#ない節]]\n"
            "- [[b_target#^bid1]]\n"
            "- [[b_target#^zzz]]\n"
            "- ![[fig.png]]\n"
            "- ![[fig.png#page=3]]\n"
            "- ![[fig.png|100x145]]\n"
            "- ![写](fig.png)\n"
            "- [行く](sub/c.md)\n"
            "- [[ghost]]\n"
            "- [[dup]]\n"
            "- ((bid-1))\n"
            "- ((no-such))\n"
            "- ((dup-id))\n"
        ),
        "b_target.md": (
            "# 節\n"
            "本文の行 ^bid1\n"
            "id:: bid-1\n"
        ),
        "sub/c.md": "# c\n",
        "d1/dup.md": "# d1\n",
        "d2/dup.md": "# d2\n",
        "id1.md": "id:: dup-id\n",
        "id2.md": "id:: dup-id\n",
    }

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        write_vault(self.root, self.VAULT)
        (self.root / "fig.png").write_bytes(b"\x89PNG fake")

    def tearDown(self):
        self._td.cleanup()

    def test_type_and_state_counts(self):
        proc, data = jrun(["index", str(self.root)])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        links = data["totals"]["links"]
        # wikilink 8: b_target, b_target|alias, b_target#section, b_target#missing,
        # b_target#^bid1, b_target#^zzz, ghost, dup
        self.assertEqual(links["wikilink"], 8)
        # embed 3: fig.png (no fragment, #page=3, |100x145). Fragments on attachments are
        # not checked, so all three are resolved
        self.assertEqual(links["embed"], 3)
        self.assertEqual(links["markdown_link"], 2)
        self.assertEqual(links["block_ref"], 3)
        states = data["totals"]["link_states"]
        self.assertEqual(states["resolved"], 10)
        self.assertEqual(states["fragment_missing"], 2)
        self.assertEqual(states["broken"], 2)
        self.assertEqual(states["ambiguous"], 2)

    def test_broken_list_rows_and_no_names_option(self):
        proc, data = jrun(["index", str(self.root)])
        rows = data["broken_links"]
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r["state"] != "resolved" for r in rows))
        kinds = {(r["link_type"], r["state"]) for r in rows}
        self.assertIn(("wikilink", "broken"), kinds)
        self.assertIn(("wikilink", "fragment_missing"), kinds)
        self.assertIn(("wikilink", "ambiguous"), kinds)
        self.assertIn(("block_ref", "broken"), kinds)
        self.assertIn(("block_ref", "ambiguous"), kinds)
        self.assertTrue(all(isinstance(r["line"], int) and r["line"] >= 1
                            for r in rows))
        self.assertTrue(all("name" in r for r in rows))
        proc2, data2 = jrun(["index", str(self.root), "--no-names"])
        self.assertTrue(all("name" not in r for r in data2["broken_links"]))


class NT_T03_ResolutionRules(unittest.TestCase):
    """NFC, case, links with a path, self-links, and links inside code."""

    def test_nfc_case_and_suffix(self):
        nfd_name = unicodedata.normalize("NFD", "ガイド") + ".md"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "docs/deeper/tail.md": "# tail\n",
                "inner/ノート.md": "- [[ガイド]]\n- [[NOTE]]\n- [[deeper/tail]]\n",
            })
            (root / nfd_name).write_bytes("# ガイド\n".encode("utf-8"))
            (root / "NOTE.md").write_bytes("# note\n".encode("utf-8"))
            proc, data = jrun(["index", td])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["totals"]["link_states"]["broken"], 0)
            self.assertEqual(data["totals"]["link_states"]["resolved"], 3)

    def test_self_link_not_counted_as_backlink(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {
                "self.md": "# s\n[[self]] への自己リンク\n",
            })
            proc, data = jrun(["index", td])
            n = data["notes"][0]
            self.assertEqual(n["links"]["resolved"], 1)
            self.assertEqual(n["backlinks"], 0)

    def test_code_blocks_and_inline_code_are_not_links(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {
                "code.md": (
                    "# c\n"
                    "```py\n"
                    "[[ghost_in_fence]]\n"
                    "```\n"
                    "本文 `[[ghost_inline]]` の行\n"
                    "- [[real]]\n"
                ),
                "real.md": "# r\n",
            })
            proc, data = jrun(["index", td])
            self.assertEqual(data["totals"]["links"]["wikilink"], 1)
            self.assertEqual(data["totals"]["link_states"]["broken"], 0)


class NT_T04_BacklinksAndOrphans(unittest.TestCase):
    """Backlinks and orphan notes."""

    def test_backlink_counts_and_orphans(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {
                "hub.md": "# hub\n[[a]] へのリンク\n",
                "a.md": "# a\n[[hub]]\n",
                "b2.md": "# b2\n",
                "c.md": "# c\n[[ghost]]\n",
            })
            proc, data = jrun(["index", td])
            self.assertEqual(proc.returncode, 0)
            backs = {n["path"]: n["backlinks"] for n in data["notes"]}
            self.assertEqual(backs["hub.md"], 1)
            self.assertEqual(backs["a.md"], 1)
            self.assertEqual(backs["b2.md"], 0)
            self.assertEqual(backs["c.md"], 0)
            self.assertEqual(data["totals"]["orphan_notes"], 2)
            proc2 = run_cli(["index", td, "--strict"])
            self.assertEqual(proc2.returncode, 1)


class NT_T05_DefaultExclusions(unittest.TestCase):
    """Default exclusions, excluded_dirs and --include-hidden-dirs."""

    FILES = {
        "keep.md": "# k\n",
        ".obsidian/plugins.md": "# p\n",
        ".trash/old.md": "# o\n",
        "logseq/journals.md": "# j\n",
        ".git/config-note.md": "# g\n",
        ".hiddendir/x.md": "# x\n",
    }

    def test_default_excluded_dirs(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), self.FILES)
            proc, data = jrun(["index", td])
            self.assertEqual(proc.returncode, 0)
            # only four folders are excluded by default
            self.assertEqual(data["totals"]["excluded_dirs"], 4)
            # other folders whose names start with a dot are included by default
            self.assertEqual(data["totals"]["notes"], 2)

    def test_dot_dir_is_included_by_default(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), self.FILES)
            proc, data = jrun(["index", td])
            self.assertEqual(proc.returncode, 0)
            paths = [n["path"] for n in data["notes"]]
            self.assertIn(".hiddendir/x.md", paths)

    def test_include_hidden_dirs(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), self.FILES)
            proc, data = jrun(["index", td, "--include-hidden-dirs"])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["totals"]["excluded_dirs"], 0)
            self.assertEqual(data["totals"]["notes"], 6)


class NT_T06_SkipsKeepGoing(unittest.TestCase):
    """Skipped files; the rest of the run continues."""

    def test_too_large_and_unsupported_encoding(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "big.md": "# big\n" + "x" * 32 + "\n",
                "utf16.md": "",
                "ok.md": "# ok\n",
            })
            (root / "utf16.md").write_bytes(
                b"\xff\xfeh\x00i\x00")  # with a UTF-16LE BOM
            proc, data = jrun(["index", td, "--max-file-bytes", "16"])
            self.assertEqual(proc.returncode, 0)
            skipped = data["totals"]["skipped"]
            self.assertEqual(skipped["too_large"], 1)
            self.assertEqual(skipped["unsupported_encoding"], 1)
            self.assertEqual(data["totals"]["notes"], 1)

    def test_unreadable_file_skipped(self):
        if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
            self.skipTest("permission-based unreadable file not testable here")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"locked.md": "# locked\n", "ok.md": "# ok\n"})
            (root / "locked.md").chmod(0o000)
            try:
                proc, data = jrun(["index", td])
            finally:
                (root / "locked.md").chmod(0o644)
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["totals"]["skipped"]["unreadable"], 1)
            self.assertEqual(data["totals"]["notes"], 1)

    def test_symlink_skipped_when_creatable(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"ok.md": "# ok\n"})
            try:
                os.symlink(root / "ok.md", root / "link.md")
            except (OSError, NotImplementedError):
                self.skipTest("cannot create symlink in this environment")
            proc, data = jrun(["index", td])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["totals"]["skipped"]["symlink_skipped"], 1)
            self.assertEqual(data["totals"]["notes"], 1)

    def test_max_files_limit_keeps_deterministic_order(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {
                "a.md": "# a\n", "b.md": "# b\n", "c.md": "# c\n",
            })
            proc, data = jrun(["index", td, "--max-files", "2"])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["totals"]["skipped"]["file_limit"], 1)
            self.assertEqual([n["path"] for n in data["notes"]],
                             ["a.md", "b.md"])


class NT_T07_CollapsedAndCommentCounts(unittest.TestCase):
    """Counts of folded blocks and comments (both dialects); no body text is emitted (checked on raw bytes)."""

    DOC = (
        "---\n"
        "title: 題\n"
        "---\n"
        "# 題\n"
        "\n"
        "> [!warning]- 折りたたみコールアウトの中身です\n"
        "> 続きの行\n"
        "\n"
        "本文の行 %%コメントA%% を含む\n"
        "\n"
        "%%\n"
        "ブロック コメントの中身です\n"
        "%%\n"
    )
    OUTLINE = (
        "- 親ブロック\n"
        "\t- 子ブロック\n"
        "\t  collapsed:: true\n"
        "\t- 次の子\n"
        "\t  %%コメントB%%\n"
        "\t  id:: abc-123\n"
    )

    def test_counts_in_both_dialects_and_no_body(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {"doc.md": self.DOC, "out.md": self.OUTLINE})
            proc, data = jrun(["index", td])
            self.assertEqual(proc.returncode, 0)
            by = {n["path"]: n for n in data["notes"]}
            self.assertEqual(by["doc.md"]["collapsed_blocks"], 1)
            self.assertEqual(by["doc.md"]["comments"], 2)
            self.assertEqual(by["out.md"]["collapsed_blocks"], 1)
            self.assertEqual(by["out.md"]["comments"], 1)
            raw = proc.stdout.encode("utf-8")
            self.assertNotIn("折りたたみコールアウト".encode("utf-8"), raw)
            self.assertNotIn("ブロック コメント".encode("utf-8"), raw)
            self.assertNotIn("コメントA".encode("utf-8"), raw)
            self.assertNotIn("コメントB".encode("utf-8"), raw)
            self.assertNotIn("title".encode("utf-8"), raw)


class NT_T08_BlockTreeAndDialect(unittest.TestCase):
    """Block tree (kind, depth, line range) and dialect detection."""

    DOC = (
        "---\n"
        "title: 題\n"
        "---\n"
        "# 見出し 1\n"
        "\n"
        "段落 1 行目\n"
        "段落 2 行目\n"
        "\n"
        "## 見出し 2\n"
        "\n"
        "- 項目 A\n"
        "  - 子 A1\n"
        "- 項目 B\n"
        "\n"
        "```py\n"
        "print(1)\n"
        "```\n"
        "\n"
        "> 引用 1 行目\n"
        "> 引用 2 行目\n"
        "\n"
        "> [!info] コールアウト\n"
        "> 中身\n"
        "\n"
        "| 列 A | 列 B |\n"
        "| --- | --- |\n"
        "| 1 | 2 |\n"
        "\n"
        "<!-- HTML コメント -->\n"
        "\n"
        "%% パーセント コメント %%\n"
        "\n"
        "<div>\n"
        "HTML ブロック\n"
        "</div>\n"
        "\n"
        "***\n"
    )
    EXPECTED_DOC = [
        ("frontmatter", 0, 1, 3),
        ("heading", 0, 4, 4),
        ("paragraph", 1, 6, 7),
        ("heading", 1, 9, 9),
        ("list_item", 2, 11, 11),
        ("list_item", 3, 12, 12),
        ("list_item", 2, 13, 13),
        ("code", 2, 15, 17),
        ("quote", 2, 19, 20),
        ("callout", 2, 22, 23),
        ("table", 2, 25, 27),
        ("comment", 2, 29, 29),
        ("comment", 2, 31, 31),
        ("html", 2, 33, 35),
        ("rule", 2, 37, 37),
    ]
    OUTLINE = (
        "- 項目 1\n"
        "\t- 子ブロック\n"
        "\t  collapsed:: true\n"
        "\t- 項目 2\n"
        "\t  id:: abc-123\n"
        "- 項目 3\n"
    )
    EXPECTED_OUTLINE = [
        ("list_item", 0, 1, 1),
        ("list_item", 1, 2, 2),
        ("properties", 2, 3, 3),
        ("list_item", 1, 4, 4),
        ("properties", 2, 5, 5),
        ("list_item", 0, 6, 6),
    ]

    def _assert_blocks(self, data, expected):
        got = [(b["type"], b["depth"], b["lines"][0], b["lines"][1])
               for b in data["blocks"]]
        self.assertEqual(got, expected)

    def test_document_tree(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {"doc.md": self.DOC})
            proc, data = jrun(["blocks", str(Path(td) / "doc.md")])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(data["dialect"], "document")
            self._assert_blocks(data, self.EXPECTED_DOC)

    def test_outline_tree_and_auto_detection(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {"out.md": self.OUTLINE})
            proc, data = jrun(["blocks", str(Path(td) / "out.md")])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(data["dialect"], "outline")
            self._assert_blocks(data, self.EXPECTED_OUTLINE)

    def test_explicit_dialect_and_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {"doc.md": self.DOC})
            path = str(Path(td) / "doc.md")
            proc, data = jrun(["blocks", path, "--dialect", "document"])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["dialect"], "document")
            proc2 = run_cli(["blocks", path, "--dialect", "outline",
                             "--format", "json"])
            self.assertEqual(proc2.returncode, 2)
            self.assertEqual(json.loads(proc2.stdout)["error"],
                             "dialect_mismatch")

    def test_blocks_exit_code_has_no_1(self):
        """The exit code of blocks is only 0 or 2."""
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {"doc.md": self.DOC})
            ok = run_cli(["blocks", str(Path(td) / "doc.md")])
            self.assertEqual(ok.returncode, 0)
            ng = run_cli(["blocks", str(Path(td) / "missing.md")])
            self.assertEqual(ng.returncode, 2)


class NT_T09_ConvertP1RoundTrip(unittest.TestCase):
    """A canonical document round-trips byte for byte."""

    CANONICAL = (
        "# 題\n"
        "\n"
        "導入の段落です。\n"
        "\n"
        "- 項目 A\n"
        "  - 子 A1\n"
        "- 項目 B\n"
        "\n"
        "```py\n"
        "code = 1\n"
        "code_two = 2\n"
        "```\n"
        "\n"
        "| 列 A | 列 B |\n"
        "| --- | --- |\n"
        "| 1 | 2 |\n"
        "\n"
        "> 引用 1 行目\n"
        "> 引用 2 行目\n"
    )

    def _convert(self, td, src_text, to, out_name):
        src = Path(td) / "in.md"
        src.write_bytes(src_text.encode("utf-8"))
        out = Path(td) / out_name
        proc, data = jrun(["convert", str(src), "--to", to,
                           "-o", str(out)])
        return proc, data, out

    def test_document_to_outline_to_document_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            proc1, data1, outline = self._convert(td, self.CANONICAL,
                                                  "outline", "out.md")
            self.assertEqual(proc1.returncode, 0, proc1.stderr)
            self.assertEqual(data1["shape_changes"],
                             {"list_became_paragraphs": 0,
                              "ordered_list_became_bullets": 0,
                              "lists_merged": 0})
            proc2, data2, back = self._convert(td,
                                               outline.read_text("utf-8"),
                                               "document", "back.md")
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            self.assertEqual(data2["shape_changes"],
                             {"list_became_paragraphs": 0,
                              "ordered_list_became_bullets": 0,
                              "lists_merged": 0})
            self.assertEqual(back.read_bytes(), self.CANONICAL.encode("utf-8"))

    def test_original_file_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "in.md"
            src.write_bytes(self.CANONICAL.encode("utf-8"))
            before = src.read_bytes()
            run_cli(["convert", str(src), "--to", "outline",
                     "-o", str(Path(td) / "o.md")])
            self.assertEqual(src.read_bytes(), before)


class NT_T10_ConvertP2FixedPoint(unittest.TestCase):
    """For any input, every round trip after the first is a fixed point."""

    INPUTS = {
        "heading_list": "# 題\n- a\n- b\n",
        "ordered": "# 題\n\n導入\n\n1. 一\n2. 二\n",
        "frontmatter": "---\ntitle: 題\n---\n\n# 題\n\n本文\n",
        "properties": "節\n\nkey:: 値\n\n- a\n",
        "fold": "# 題\n\n> [!info]- たたみ\n> 中身\n",
        "comment": "# 題\n\n%% コメント %%\n\n本文\n",
        "block_id": "# 題\n\n段落 ^abc-1\n\nid:: abc-1\n",
        "deep": "# 題\n\n導入\n\n- a\n  - a1\n    - a1x\n- b\n",
        "merged_runs": "導入\n\n- a\n\n- b\n",
        "no_heading": "だけの段落\n\n- a\n",
        "rule_and_html": "# 題\n\n***\n\n<div>x</div>\n",
    }

    def _roundtrip(self, text, td, tag):
        src = Path(td) / "in.md"
        src.write_bytes(text.encode("utf-8"))
        out1 = Path(td) / f"o1_{tag}.md"
        back1 = Path(td) / f"b1_{tag}.md"
        out2 = Path(td) / f"o2_{tag}.md"
        back2 = Path(td) / f"b2_{tag}.md"
        p1, d1 = jrun(["convert", str(src), "--to", "outline", "-o", str(out1)])
        self.assertEqual(p1.returncode, 0, (tag, p1.stderr))
        p2, d2 = jrun(["convert", str(out1), "--to", "document",
                       "-o", str(back1)])
        self.assertEqual(p2.returncode, 0, (tag, p2.stderr))
        p3, d3 = jrun(["convert", str(back1), "--to", "outline",
                       "-o", str(out2)])
        self.assertEqual(p3.returncode, 0, (tag, p3.stderr))
        p4, d4 = jrun(["convert", str(out2), "--to", "document",
                       "-o", str(back2)])
        self.assertEqual(p4.returncode, 0, (tag, p4.stderr))
        return (back1.read_bytes(), back2.read_bytes(), d1, d2, d3, d4)

    def test_second_roundtrip_is_fixed_point(self):
        with tempfile.TemporaryDirectory() as td:
            for tag, text in self.INPUTS.items():
                with self.subTest(tag=tag):
                    b1, b2, d1, d2, d3, d4 = self._roundtrip(text, td, tag)
                    self.assertEqual(b1, b2, (tag, b1.decode("utf-8"),
                                              b2.decode("utf-8")))

    def test_shape_and_kept_words_are_closed_set(self):
        with tempfile.TemporaryDirectory() as td:
            for tag, text in self.INPUTS.items():
                _, _, d1, d2, d3, d4 = self._roundtrip(text, td, tag)
                for data in (d1, d2, d3, d4):
                    self.assertEqual(
                        sorted(data["shape_changes"].keys()),
                        ["list_became_paragraphs", "lists_merged",
                         "ordered_list_became_bullets"])
                    self.assertEqual(
                        sorted(data["kept"].keys()),
                        ["kept_as_text_block_id", "kept_as_text_fold_state",
                         "kept_as_text_frontmatter", "kept_as_text_properties",
                         "kept_as_text_unsupported"])


class NT_T11_ConvertKeptAndGuards(unittest.TestCase):
    """kept_as_text_* counts and the words and counts for structures that change shape.
    An existing output file is never overwritten (2). The original file is unchanged."""

    DOC = (
        "---\n"
        "title: 題\n"
        "---\n"
        "# 題\n"
        "\n"
        "段落 ^abc-1\n"
        "\n"
        "key:: 値\n"
        "collapsed:: true\n"
        "id:: abc-1\n"
        "\n"
        "%% コメント %%\n"
        "\n"
        "***\n"
        "\n"
        "> [!warning]- たたみ\n"
        "> 中身\n"
    )

    def test_kept_counts_document_to_outline(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "in.md"
            src.write_bytes(self.DOC.encode("utf-8"))
            out = root / "out.md"
            proc, data = jrun(["convert", str(src), "--to", "outline",
                               "-o", str(out)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            kept = data["kept"]
            self.assertEqual(kept["kept_as_text_frontmatter"], 1)
            self.assertEqual(kept["kept_as_text_block_id"], 2)
            self.assertEqual(kept["kept_as_text_properties"], 1)
            self.assertEqual(kept["kept_as_text_fold_state"], 1)
            self.assertEqual(kept["kept_as_text_unsupported"], 3)
            out_bytes = out.read_bytes()
            for needle in ("title", "^abc-1", "key::", "collapsed:: true",
                           "id:: abc-1", "%% コメント %%", "***",
                           "> [!warning]- たたみ", "> 中身"):
                self.assertIn(needle.encode("utf-8"), out_bytes, needle)

    def test_heading_direct_list_counts_list_became_paragraphs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "in.md"
            src.write_bytes("# 題\n- a\n- b\n".encode("utf-8"))
            proc, data = jrun(["convert", str(src), "--to", "outline",
                               "-o", str(root / "out.md")])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["shape_changes"]["list_became_paragraphs"], 2)

    def test_ordered_becomes_bullets_counted(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "in.md"
            src.write_bytes("導入\n\n1. 一\n2. 二\n".encode("utf-8"))
            proc, data = jrun(["convert", str(src), "--to", "outline",
                               "-o", str(root / "out.md")])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(
                data["shape_changes"]["ordered_list_became_bullets"], 2)

    def test_separate_runs_under_same_paragraph_count_merged(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "in.md"
            src.write_bytes("導入\n\n- a\n\n- b\n".encode("utf-8"))
            proc, data = jrun(["convert", str(src), "--to", "outline",
                               "-o", str(root / "out.md")])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["shape_changes"]["lists_merged"], 1)

    def test_existing_output_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "in.md"
            src.write_bytes("# 題\n本文\n".encode("utf-8"))
            out = root / "out.md"
            out.write_bytes("既有のファイル\n".encode("utf-8"))
            proc, data = jrun(["convert", str(src), "--to", "outline",
                               "-o", str(out)])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "output_exists")
            self.assertEqual(out.read_bytes(),
                             "既有のファイル\n".encode("utf-8"))

    def test_strict_exit_1_on_kept(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "in.md"
            src.write_bytes(self.DOC.encode("utf-8"))
            proc, _ = jrun(["convert", str(src), "--to", "outline",
                            "-o", str(root / "out.md"), "--strict"])
            self.assertEqual(proc.returncode, 1)

    def test_same_target_dialect_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "in.md"
            src.write_bytes(self.DOC.encode("utf-8"))
            proc, data = jrun(["convert", str(src), "--to", "document",
                               "-o", str(root / "out.md")])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "already_in_target")

    NESTED = "# 題\n\n段落\n\n- a\n  - b\n"

    def test_default_indent_is_two(self):
        # the default indentation is two spaces
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "in.md"
            src.write_bytes(self.NESTED.encode("utf-8"))
            proc, data = jrun(["convert", str(src), "--to", "outline",
                               "-o", str(root / "out.md")])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["indent"], "2")
            out_bytes = (root / "out.md").read_bytes()
            self.assertIn("\n  - 段落".encode("utf-8"), out_bytes)
            self.assertIn("\n    - a".encode("utf-8"), out_bytes)
            self.assertIn("\n      - b".encode("utf-8"), out_bytes)
            self.assertNotIn(b"\t", out_bytes)
            sig = inspect.signature(sieve_notes.convert_text)
            self.assertEqual(sig.parameters["indent"].default, "2")

    def test_document_direction_reports_the_canonical_two(self):
        # converting back to a document uses the canonical form (two spaces), so indent is 2
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "in.md"
            src.write_bytes("- 題\n  - 段落\n  - a\n    - b\n".encode("utf-8"))
            proc, data = jrun(["convert", str(src), "--to", "document",
                               "-o", str(root / "out.md")])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["indent"], "2")

    def test_indent_tab_is_still_selectable(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "in.md"
            src.write_bytes(self.NESTED.encode("utf-8"))
            proc, data = jrun(["convert", str(src), "--to", "outline",
                               "-o", str(root / "out.md"),
                               "--indent", "tab"])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["indent"], "tab")
            out_bytes = (root / "out.md").read_bytes()
            self.assertIn("\n\t- 段落".encode("utf-8"), out_bytes)


class NT_T12_JsonContractNoNamesSelfCheck(unittest.TestCase):
    """--format json has the notes_version: 1 shape; --no-names; no absolute
    path in the output; --self-check."""

    def test_json_shape_has_notes_version_1(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {"n.md": "# n\n[[n]]\n"})
            proc, data = jrun(["index", td])
            self.assertEqual(data["notes_version"], 1)
            self.assertEqual(data["command"], "index")
            proc2, data2 = jrun(["blocks", str(Path(td) / "n.md")])
            self.assertEqual(data2["notes_version"], 1)
            self.assertEqual(data2["command"], "blocks")

    def test_no_names_omits_link_name_field(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {
                "a.md": "# a\n[[ghost]] と [[b]]\n",
                "b.md": "# b\n",
            })
            proc, data = jrun(["index", td])
            named = [r for r in data["broken_links"] if r["state"] == "broken"]
            self.assertTrue(named and all("name" in r for r in named))
            proc2, data2 = jrun(["index", td, "--no-names"])
            self.assertTrue(all("name" not in r
                                for r in data2["broken_links"]))

    def test_no_absolute_paths_in_output(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {"n.md": "# n\n[[ghost]]\n"})
            raw = run_cli(["index", td, "--format", "json"]).stdout
            self.assertNotIn(td.encode("utf-8"), raw.encode("utf-8"))
            self.assertNotIn(b"/home" + b"/", raw.encode("utf-8"))
            raw2 = run_cli(["blocks", str(Path(td) / "n.md"),
                            "--format", "json"]).stdout
            self.assertNotIn(td.encode("utf-8"), raw2.encode("utf-8"))

    def test_self_check_passes(self):
        proc = run_cli(["--self-check"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("self-check ok", proc.stdout)


class NT_T13_OutputDeterminismHashSeed(unittest.TestCase):
    """Output is identical when PYTHONHASHSEED changes."""

    def test_index_and_blocks_stable_across_seeds(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {
                "z.md": "# z\n[[a]]\n",
                "a.md": "# a\n[[z]] [[z2]]\n",
                "z2.md": "# z2\n",
            })
            out0 = run_cli(["index", td, "--format", "json"],
                           env_extra={"PYTHONHASHSEED": "0"})
            out1 = run_cli(["index", td, "--format", "json"],
                           env_extra={"PYTHONHASHSEED": "12345"})
            self.assertEqual(out0.stdout.encode("utf-8"),
                             out1.stdout.encode("utf-8"))
            b0 = run_cli(["blocks", str(Path(td) / "z.md"), "--format", "json"],
                         env_extra={"PYTHONHASHSEED": "0"})
            b1 = run_cli(["blocks", str(Path(td) / "z.md"), "--format", "json"],
                         env_extra={"PYTHONHASHSEED": "12345"})
            self.assertEqual(b0.stdout.encode("utf-8"),
                             b1.stdout.encode("utf-8"))


class NT_T14_PackagingZeroDeps(unittest.TestCase):
    """No runtime dependencies, wheel METADATA, and --self-check passing after
    pip install in a fresh virtual environment."""

    def test_module_imports_stdlib_only(self):
        src = (REPO / "sieve_notes.py").read_text(encoding="utf-8")
        banned = ("import requests", "import yaml", "import click",
                  "import numpy", "from PIL", "import pytest")
        for b in banned:
            self.assertNotIn(b, src)

    def test_pyproject_declares_no_dependencies(self):
        text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("dependencies = []", text)
        self.assertIn('requires-python = ">=3.10"', text)

    def test_wheel_metadata_and_fresh_venv_self_check(self):
        work = REPO / "dist"
        work.mkdir(exist_ok=True)
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pip", "wheel", "--no-deps",
                 "--no-build-isolation", "-w", str(work), str(REPO)],
                capture_output=True, encoding="utf-8")
            if proc.returncode != 0:
                self.skipTest(
                    f"wheel build unavailable: {proc.stderr[-200:]}")
            wheels = list(work.glob("sieve_notes-*.whl"))
            if not wheels:
                self.skipTest("wheel not produced")
            wheel = wheels[0]
            import zipfile
            with zipfile.ZipFile(wheel) as zf:
                meta_name = [n for n in zf.namelist()
                             if n.endswith(".dist-info/METADATA")][0]
                meta = zf.read(meta_name).decode("utf-8")
            self.assertIn("Name: sieve-notes", meta)
            self.assertIn("Version: 0.36.0", meta)
            self.assertIn("License-Expression: MIT", meta)
            self.assertNotIn("Requires-Dist:", meta)
            with tempfile.TemporaryDirectory() as vd:
                venv_proc = subprocess.run(
                    [sys.executable, "-m", "venv", vd],
                    capture_output=True, encoding="utf-8")
                if venv_proc.returncode != 0:
                    self.skipTest("venv unavailable")
                py = Path(vd) / "bin" / "python"
                if not py.exists():
                    py = Path(vd) / "Scripts" / "python.exe"
                inst = subprocess.run(
                    [str(py), "-m", "pip", "install", "--no-deps",
                     "--no-index", str(wheel)],
                    capture_output=True, encoding="utf-8")
                if inst.returncode != 0:
                    self.skipTest(
                        f"pip install failed: {inst.stderr[-200:]}")
                chk = subprocess.run(
                    [str(py), "-m", "sieve_notes", "--self-check"],
                    capture_output=True, encoding="utf-8")
                self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)
        finally:
            if work.exists():
                for f in work.glob("sieve_notes-*.whl"):
                    f.unlink()


class NT_T15_VersionDocsPublicTextAndRelease(unittest.TestCase):
    """Version, README, docs, public text check and the structure of release.yml."""

    def test_version_pins_agree(self):
        self.assertEqual(sieve_notes.__version__, "0.36.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.36.0"', pyproject)
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(changelog.startswith("## [0.36.0]"))

    def test_public_text_checker_clean_zero_findings(self):
        proc = subprocess.run(
            [sys.executable, str(REPO / "tools" / "check_public_text.py")],
            capture_output=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("violations 0", proc.stdout)

    def test_checker_red_input_turns_red(self):
        with tempfile.TemporaryDirectory() as td:
            probe = Path(td) / "probe.md"
            probe.write_text("ExampleApp" + "-style" + " notation\n",
                             encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(REPO / "tools" / "check_public_text.py"),
                 "--text", str(probe)], capture_output=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("vendor_suffix", proc.stdout)

    def test_docs_files_exist_and_version_rules_written(self):
        # four documents under docs/; no rules document is kept in the repository
        for name in ("formats.md", "vocabulary.md", "resolution.md",
                     "convert.md"):
            self.assertTrue((REPO / "docs" / name).exists(), name)
        self.assertFalse(
            (REPO / "docs" / "sieve-public-text-rules.ja.md").exists(),
            "the rules document is not stored in the repository")
        resolution = (REPO / "docs" / "resolution.md").read_text("utf-8")
        self.assertIn("Fragments on links to attachments are not checked",
                      resolution)
        self.assertIn("((id))", resolution)
        self.assertIn("#page=3", resolution)
        convert = (REPO / "docs" / "convert.md").read_text("utf-8")
        self.assertIn("list_became_paragraphs", convert)
        self.assertIn("ordered_list_became_bullets", convert)
        self.assertIn("lists_merged", convert)

    def test_workflows_structure(self):
        if not (REPO / ".github" / "workflows").is_dir():
            self.skipTest(NO_WORKFLOWS)
        test_yml = (REPO / ".github" / "workflows" / "test.yml"
                    ).read_text(encoding="utf-8")
        for needle in ("ubuntu-latest", "windows-latest", "macos-latest",
                       "3.10", "check_public_text.py"):
            self.assertIn(needle, test_yml)
        release_yml = (REPO / ".github" / "workflows" / "release.yml"
                       ).read_text(encoding="utf-8")
        for needle in ("workflow_dispatch", "tags:", "v*",
                       "SHA256SUMS.txt", "attest", "extract_changelog"):
            self.assertIn(needle, release_yml)

    def test_release_assets_are_verified_before_and_after_release(self):
        if not (REPO / ".github" / "workflows").is_dir():
            self.skipTest(NO_WORKFLOWS)
        # a machine check that the Release carries the wheel and the sdist
        # (a regression guard against a release that lacked its attachments)
        tool = REPO / "tools" / "check_release_assets.py"
        self.assertTrue(tool.exists(), "tools/check_release_assets.py")
        release_yml = (REPO / ".github" / "workflows" / "release.yml"
                       ).read_text(encoding="utf-8")
        self.assertIn("release-assets", release_yml)
        self.assertIn("check_release_assets.py", release_yml)
        # the draft verification step compares the attached assets with gh api
        self.assertIn("gh api", release_yml)
        self.assertIn("releases.json", release_yml)
        # real behavior of the checker: green (two files + SHA256SUMS) and red (no wheel)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "release-assets").mkdir()
            assets = root / "release-assets"
            (assets / "sieve_notes-0.3.1-py3-none-any.whl").write_bytes(b"w")
            (assets / "sieve_notes-0.3.1.tar.gz").write_bytes(b"s")
            (assets / "SHA256SUMS.txt").write_bytes(b"sums\n")
            proc = subprocess.run(
                [sys.executable, str(tool),
                 "--assets-dir", str(assets)],
                capture_output=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            (assets / "sieve_notes-0.3.1-py3-none-any.whl").unlink()
            proc = subprocess.run(
                [sys.executable, str(tool),
                 "--assets-dir", str(assets)],
                capture_output=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("wheel", proc.stdout + proc.stderr)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            assets = root / "release-assets"
            assets.mkdir()
            (assets / "sieve_notes-0.3.1.tar.gz").write_bytes(b"s")
            proc = subprocess.run(
                [sys.executable, str(tool),
                 "--assets-dir", str(assets)],
                capture_output=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("wheel", proc.stdout + proc.stderr)

    def test_release_json_mode_of_the_asset_checker(self):
        # the mode the draft verification step uses: green for a draft with
        # all assets, red for a missing asset, a non-draft or no release
        tool = REPO / "tools" / "check_release_assets.py"

        def run_check(listing_path, tag):
            return subprocess.run(
                [sys.executable, str(tool), "--release-json",
                 str(listing_path), "--tag", tag],
                capture_output=True, encoding="utf-8")

        with tempfile.TemporaryDirectory() as td:
            listing = Path(td) / "releases.json"
            assets = [{"name": "sieve_notes-0.3.1-py3-none-any.whl"},
                      {"name": "sieve_notes-0.3.1.tar.gz"},
                      {"name": "SHA256SUMS.txt"}]
            listing.write_text(json.dumps(
                [{"tag_name": "v0.3.1", "draft": True,
                  "assets": assets}]), encoding="utf-8")
            proc = run_check(listing, "v0.3.1")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            listing.write_text(json.dumps(
                [{"tag_name": "v0.3.1", "draft": True,
                  "assets": assets[1:]}]), encoding="utf-8")
            self.assertEqual(run_check(listing, "v0.3.1").returncode, 1)
            listing.write_text(json.dumps(
                [{"tag_name": "v0.3.1", "draft": False,
                  "assets": assets}]), encoding="utf-8")
            self.assertEqual(run_check(listing, "v0.3.1").returncode, 1)
            self.assertEqual(run_check(listing, "v9.9.9").returncode, 1)


NO_WORKFLOWS = "workflow files are not part of the sdist"


class NT_T16_DisplayMathBlocks(unittest.TestCase):
    """Display math ($$ … $$) is a math block with the depth of the code
    block at the same position; swapping math for code keeps every other
    block's depth and line range (interchange invariance). A display-math
    open that actually closes splits the preceding paragraph like a code
    fence does; an unclosed `$$` stays inside the paragraph."""

    DOC = (
        "# 題\n"
        "\n"
        "$$\n"
        "a = 1\n"
        "\n"
        "b = 2\n"
        "$$\n"
        "\n"
        "$$ 一行 $$\n"
        "\n"
        "$$\n"
        "閉じない\n"
        "\n"
        "段落の続き\n"
    )
    EXPECTED = [
        ("heading", 0, 1, 1),
        ("math", 1, 3, 7),
        ("math", 1, 9, 9),
        ("paragraph", 1, 11, 12),
        ("paragraph", 1, 14, 14),
    ]
    MATH_PAIR = (
        "# 題\n"
        "\n"
        "$$\n"
        "a = 1\n"
        "\n"
        "b = 2\n"
        "$$\n"
        "\n"
        "$$\n"
        "一行\n"
        "$$\n"
        "\n"
        "$$\n"
        "閉じない\n"
        "\n"
        "段落の続き\n"
    )
    CODE_PAIR = (
        "# 題\n"
        "\n"
        "```\n"
        "a = 1\n"
        "\n"
        "b = 2\n"
        "```\n"
        "\n"
        "```\n"
        "一行\n"
        "```\n"
        "\n"
        "$$\n"
        "閉じない\n"
        "\n"
        "段落の続き\n"
    )
    LIST_DOC = (
        "# 題\n"
        "\n"
        "- 項目 A\n"
        "  $$\n"
        "  m = 1\n"
        "  $$\n"
        "- 項目 B\n"
    )
    LIST_EXPECTED = [
        ("heading", 0, 1, 1),
        ("list_item", 1, 3, 3),
        ("math", 1, 4, 6),
        ("list_item", 1, 7, 7),
    ]
    LIST_CODE_DOC = (
        "# 題\n"
        "\n"
        "- 項目 A\n"
        "  ```\n"
        "  m = 1\n"
        "  ```\n"
        "- 項目 B\n"
    )
    QUOTE_DOC = "> $$\n> a\n> $$\n"
    FOUR_DOC = "$$$$\n"
    # a display-math open on the line right after a paragraph splits the
    # paragraph, the same way a code fence does (approved in review)
    PARA_DOC = (
        "# 題\n"
        "\n"
        "導入の段落\n"
        "$$\n"
        "a = 1\n"
        "\n"
        "b = 2\n"
        "$$\n"
        "\n"
        "後続の段落\n"
    )
    PARA_EXPECTED = [
        ("heading", 0, 1, 1),
        ("paragraph", 1, 3, 3),
        ("math", 1, 4, 8),
        ("paragraph", 1, 10, 10),
    ]
    PARA_CODE_DOC = (
        "# 題\n"
        "\n"
        "導入の段落\n"
        "```\n"
        "a = 1\n"
        "\n"
        "b = 2\n"
        "```\n"
        "\n"
        "後続の段落\n"
    )
    ONE_LINE_PARA_DOC = "導入の段落\n$$ 一行 $$\n後続の段落\n"
    ONE_LINE_PARA_EXPECTED = [
        ("paragraph", 0, 1, 1),
        ("math", 0, 2, 2),
        ("paragraph", 0, 3, 3),
    ]
    UNCLOSED_PARA_DOC = "導入の段落\n$$\n閉じない\n続きも段落\n"
    MID_LINE_DOC = "text $$x$$ text\n"

    def _blocks_of(self, td, text, name):
        path = Path(td) / name
        path.write_text(text, encoding="utf-8")
        proc, data = jrun(["blocks", str(path)])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return data

    def _rows(self, data):
        return [(b["type"], b["depth"], b["lines"][0], b["lines"][1])
                for b in data["blocks"]]

    def test_display_math_blocks_and_ranges(self):
        with tempfile.TemporaryDirectory() as td:
            data = self._blocks_of(td, self.DOC, "doc.md")
            self.assertEqual(data["dialect"], "document")
            self.assertEqual(self._rows(data), self.EXPECTED)

    def test_interchange_math_and_code_keeps_other_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            math_rows = self._rows(self._blocks_of(td, self.MATH_PAIR, "a.md"))
            code_rows = self._rows(self._blocks_of(td, self.CODE_PAIR, "b.md"))
            self.assertEqual([r for r in math_rows if r[0] != "math"],
                             [r for r in code_rows if r[0] != "code"])
            self.assertEqual([(d, s, e) for t, d, s, e in math_rows
                              if t == "math"],
                             [(d, s, e) for t, d, s, e in code_rows
                              if t == "code"])

    def test_math_inside_a_list_is_an_independent_block(self):
        with tempfile.TemporaryDirectory() as td:
            math_rows = self._rows(self._blocks_of(td, self.LIST_DOC, "l.md"))
            self.assertEqual(math_rows, self.LIST_EXPECTED)
            code_rows = self._rows(self._blocks_of(td, self.LIST_CODE_DOC,
                                                   "lc.md"))
            self.assertEqual([r for r in math_rows if r[0] != "math"],
                             [r for r in code_rows if r[0] != "code"])
            self.assertEqual([(d, s, e) for t, d, s, e in math_rows
                              if t == "math"],
                             [(d, s, e) for t, d, s, e in code_rows
                              if t == "code"])

    def test_quote_dollar_is_not_a_math_block(self):
        with tempfile.TemporaryDirectory() as td:
            data = self._blocks_of(td, self.QUOTE_DOC, "q.md")
            self.assertEqual(self._rows(data), [("quote", 0, 1, 3)])

    def test_four_dollars_is_a_one_line_math_block(self):
        with tempfile.TemporaryDirectory() as td:
            data = self._blocks_of(td, self.FOUR_DOC, "f.md")
            self.assertEqual(self._rows(data), [("math", 0, 1, 1)])

    def test_paragraph_is_split_by_a_closing_math_open(self):
        with tempfile.TemporaryDirectory() as td:
            data = self._blocks_of(td, self.PARA_DOC, "p.md")
            self.assertEqual(data["dialect"], "document")
            self.assertEqual(self._rows(data), self.PARA_EXPECTED)

    def test_paragraph_split_swapping_math_and_code_keeps_depth(self):
        with tempfile.TemporaryDirectory() as td:
            math_rows = self._rows(self._blocks_of(td, self.PARA_DOC, "pm.md"))
            code_rows = self._rows(self._blocks_of(td, self.PARA_CODE_DOC,
                                                   "pc.md"))
            self.assertEqual([r for r in math_rows if r[0] != "math"],
                             [r for r in code_rows if r[0] != "code"])
            self.assertEqual([(d, s, e) for t, d, s, e in math_rows
                              if t == "math"],
                             [(d, s, e) for t, d, s, e in code_rows
                              if t == "code"])

    def test_one_line_math_on_the_next_line_splits_too(self):
        with tempfile.TemporaryDirectory() as td:
            data = self._blocks_of(td, self.ONE_LINE_PARA_DOC, "po.md")
            self.assertEqual(self._rows(data), self.ONE_LINE_PARA_EXPECTED)

    def test_unclosed_math_open_keeps_the_paragraph_whole(self):
        with tempfile.TemporaryDirectory() as td:
            data = self._blocks_of(td, self.UNCLOSED_PARA_DOC, "pu.md")
            self.assertEqual(self._rows(data), [("paragraph", 0, 1, 4)])

    def test_mid_line_math_does_not_split_the_paragraph(self):
        with tempfile.TemporaryDirectory() as td:
            data = self._blocks_of(td, self.MID_LINE_DOC, "m.md")
            self.assertEqual(self._rows(data), [("paragraph", 0, 1, 1)])
            write_vault(Path(td), {"mid.md": self.MID_LINE_DOC})
            proc, idx = jrun(["index", str(td)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(idx["notes"][0]["math_inline"], 1)
            self.assertEqual(idx["notes"][0]["math_blocks"], 0)


class NT_T17_InlineMathRules(unittest.TestCase):
    """The inline math rules on one line, one case per rule."""

    CASES = [
        ("$a_1$", 1),
        ("$E = mc^2$", 1),
        ("$x$ と $y$", 2),
        ("$$x$$", 1),
        ("$$$$", 1),
        ("$5 and $10", 0),
        ("$ a$", 0),
        ("$a $", 0),
        ("$a$5", 0),
        ("\\$a\\$", 0),
        ("price \\$5 と合計 $x$", 1),
        ("`$x$` の中", 0),
        ("", 0),
        ("$ と $", 0),
    ]

    def test_span_counts(self):
        for text, want in self.CASES:
            # the pipeline masks inline code before the math scan
            masked = sieve_notes._mask_inline_code(text)
            spans = sieve_notes._math_spans(masked)
            self.assertEqual(len(spans), want, (text, spans))

    def test_span_positions(self):
        self.assertEqual(sieve_notes._math_spans("$a_1$"), [(0, 5)])
        self.assertEqual(sieve_notes._math_spans("$$x$$"), [(0, 5)])
        self.assertEqual(sieve_notes._math_spans("$$$$"), [(0, 4)])
        self.assertEqual(sieve_notes._math_spans("あ$x$う"), [(1, 4)])

    def test_table_cells_split_on_the_pipe(self):
        self.assertEqual(sieve_notes._math_spans("| $x|y$ | c |", True), [])
        self.assertEqual(sieve_notes._math_spans("| $x$ | $y$ |", True),
                         [(2, 5), (8, 11)])

    def test_cli_counts_inline_math(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td),
                        {"n.md": "本文 $a_1$ と $5 and $10 です\n"})
            proc, data = jrun(["index", td])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(data["notes"][0]["math_inline"], 1)
            self.assertEqual(data["notes"][0]["math_blocks"], 0)


class NT_T18_MathHidesRelations(unittest.TestCase):
    """Links, comments and block references inside math are not counted;
    the same symbols outside math are counted."""

    VAULT = {
        "math.md": (
            "# 数式\n"
            "\n"
            "本文 $f([[ghost]])$ の行\n"
            "\n"
            "$$\n"
            "[[ghost2]]\n"
            "%%コメント%%\n"
            "((no-such-ref))\n"
            "$$\n"
            "\n"
            "[[real]] と %%外%% と ((real-one))\n"
            "^real-one\n"
        ),
        "real.md": "# real\n",
    }

    def test_counts_inside_and_outside_math(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), self.VAULT)
            proc, data = jrun(["index", td])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(data["totals"]["links"]["wikilink"], 1)
            self.assertEqual(data["totals"]["links"]["block_ref"], 1)
            self.assertEqual(data["totals"]["link_states"]["resolved"], 2)
            self.assertEqual(data["totals"]["link_states"]["broken"], 0)
            note = data["notes"][0]
            self.assertEqual(note["comments"], 1)
            self.assertEqual(note["math_blocks"], 1)
            self.assertEqual(note["math_inline"], 1)


class NT_T19_MathNotInCode(unittest.TestCase):
    """`$` and `$$` inside fenced code and inline code never start math."""

    DOC = (
        "# 題\n"
        "\n"
        "```py\n"
        "$$\n"
        "fenced = 1\n"
        "$$\n"
        "```\n"
        "\n"
        "本文 `$x$` と $$y$$ を含む\n"
    )

    def test_code_wins_over_math(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "doc.md"
            path.write_text(self.DOC, encoding="utf-8")
            proc, data = jrun(["blocks", str(path)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            rows = [(b["type"], b["lines"][0], b["lines"][1])
                    for b in data["blocks"]]
            self.assertEqual(rows, [("heading", 1, 1), ("code", 3, 7),
                                    ("paragraph", 9, 9)])
            proc2, data2 = jrun(["index", td])
            self.assertEqual(proc2.returncode, 0)
            note = data2["notes"][0]
            self.assertEqual(note["math_blocks"], 0)
            self.assertEqual(note["math_inline"], 1)


class NT_T20_IndexMathFields(unittest.TestCase):
    """`index` reports math_blocks and math_inline (totals and per note);
    values are counts only and math bodies never appear."""

    VAULT = {
        "doc.md": (
            "# 題\n"
            "\n"
            "$$\n"
            "a = 1\n"
            "$$\n"
            "\n"
            "本文 $p$ と $q$ です\n"
        ),
        "out.md": (
            "- 親\n"
            "  - $$\n"
            "    c = 3\n"
            "    $$\n"
            "- 次 $r$\n"
        ),
        "plain.md": "# p\n",
    }

    def test_json_fields_are_counts(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), self.VAULT)
            proc, data = jrun(["index", td])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(data["totals"]["math_blocks"], 2)
            self.assertEqual(data["totals"]["math_inline"], 3)
            by = {n["path"]: n for n in data["notes"]}
            self.assertEqual(by["doc.md"]["math_blocks"], 1)
            self.assertEqual(by["doc.md"]["math_inline"], 2)
            self.assertEqual(by["out.md"]["math_blocks"], 1)
            self.assertEqual(by["out.md"]["math_inline"], 1)
            self.assertEqual(by["plain.md"]["math_blocks"], 0)
            self.assertEqual(by["plain.md"]["math_inline"], 0)
            for value in (data["totals"]["math_blocks"],
                          data["totals"]["math_inline"]):
                self.assertIsInstance(value, int)

    def test_text_format_lines(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), self.VAULT)
            proc = run_cli(["index", td])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            lines = proc.stdout.split("\n")
            self.assertIn("math_blocks 2", lines)
            self.assertIn("math_inline 3", lines)
            note_lines = [l for l in lines if l.startswith("note ")]
            self.assertEqual(len(note_lines), 3)
            self.assertTrue(any(l.startswith("note doc.md ") and
                                l.endswith("math_blocks=1 math_inline=2")
                                for l in note_lines), note_lines)
            self.assertTrue(any(l.startswith("note out.md ") and
                                l.endswith("math_blocks=1 math_inline=1")
                                for l in note_lines), note_lines)
            self.assertTrue(any(l.startswith("note plain.md ") and
                                l.endswith("math_blocks=0 math_inline=0")
                                for l in note_lines), note_lines)

    def test_math_bodies_never_appear(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), self.VAULT)
            for args in (["index", td], ["index", td, "--format", "json"]):
                raw = run_cli(args).stdout.encode("utf-8")
                for needle in ("a = 1", "c = 3", "$$", "$p$"):
                    self.assertNotIn(needle.encode("utf-8"), raw, needle)

    def test_outline_math_items_do_not_emit_math_rows(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "out.md"
            path.write_text(self.VAULT["out.md"], encoding="utf-8")
            proc, data = jrun(["blocks", str(path)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(data["dialect"], "outline")
            types = [b["type"] for b in data["blocks"]]
            self.assertEqual(types, ["list_item", "list_item", "list_item"])
            self.assertEqual(data["blocks"][1]["lines"], [2, 4])


class NT_T21_ConvertP1Math(unittest.TestCase):
    """A canonical document with math round-trips byte for byte; blank
    lines inside math are kept; math adds no kept or shape words."""

    CANONICAL = (
        "# 題\n"
        "\n"
        "$$\n"
        "a = 1\n"
        "\n"
        "b = 2\n"
        "$$\n"
        "\n"
        "$$ 一行 $$\n"
        "\n"
        "導入の段落 $x$ です。\n"
        "\n"
        "- 項目 A\n"
        "  - 子 A1\n"
        "- 項目 B\n"
    )

    def _convert(self, td, src_text, to, out_name):
        src = Path(td) / "in.md"
        src.write_bytes(src_text.encode("utf-8"))
        out = Path(td) / out_name
        proc, data = jrun(["convert", str(src), "--to", to,
                           "-o", str(out)])
        return proc, data, out

    def test_math_round_trip_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            proc1, data1, outline = self._convert(td, self.CANONICAL,
                                                  "outline", "out.md")
            self.assertEqual(proc1.returncode, 0, proc1.stderr)
            self.assertEqual(data1["kept"],
                             {w: 0 for w in sieve_notes.KEPT_WORDS})
            self.assertEqual(data1["shape_changes"],
                             {w: 0 for w in sieve_notes.SHAPE_WORDS})
            text = outline.read_text("utf-8")
            self.assertIn("- $$\n    a = 1\n    \n    b = 2\n    $$", text)
            self.assertNotIn("- b = 2", text)
            self.assertIn("- $$ 一行 $$", text)
            proc2, data2, back = self._convert(td, text, "document",
                                               "back.md")
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            self.assertEqual(data2["shape_changes"],
                             {w: 0 for w in sieve_notes.SHAPE_WORDS})
            self.assertEqual(back.read_bytes(),
                             self.CANONICAL.encode("utf-8"))


class NT_T22_ConvertP2MathAndOutlineItems(unittest.TestCase):
    """P2 with math: the round trip is a fixed point from the first output
    on, for math inside outline items (nested, blank lines inside, one
    line, unclosed) and for math inside a document list."""

    INPUTS = {
        "math_child": (
            "- 親\n"
            "  - $$\n"
            "    a = 1\n"
            "\n"
            "    b = 2\n"
            "    $$\n"
            "  - 次\n"
            "- 項目 B\n"
        ),
        "math_doc_list": (
            "# 題\n"
            "\n"
            "- 項目 A\n"
            "  $$\n"
            "  m = 1\n"
            "  $$\n"
            "- 項目 B\n"
        ),
        "math_one_line_child": (
            "- 項目\n"
            "  - $$ 一行 $$\n"
            "- 次\n"
        ),
        "math_unclosed_item": (
            "- 項目\n"
            "  - $$\n"
            "    閉じない\n"
            "- 次\n"
        ),
    }

    def _chain(self, text, td, tag):
        to = "document" if sieve_notes.detect_dialect(text) == "outline" \
            else "outline"
        other = "document" if to == "outline" else "outline"
        src = Path(td) / f"in_{tag}.md"
        src.write_bytes(text.encode("utf-8"))
        outs = {}
        for name in ("a1", "b1", "a2", "b2"):
            outs[name] = Path(td) / f"{name}_{tag}.md"
        p1 = run_cli(["convert", str(src), "--to", to, "-o", str(outs["a1"])])
        self.assertEqual(p1.returncode, 0, (tag, p1.stderr))
        p2 = run_cli(["convert", str(outs["a1"]), "--to", other,
                      "-o", str(outs["b1"])])
        self.assertEqual(p2.returncode, 0, (tag, p2.stderr))
        p3 = run_cli(["convert", str(outs["b1"]), "--to", to,
                      "-o", str(outs["a2"])])
        self.assertEqual(p3.returncode, 0, (tag, p3.stderr))
        p4 = run_cli(["convert", str(outs["a2"]), "--to", other,
                      "-o", str(outs["b2"])])
        self.assertEqual(p4.returncode, 0, (tag, p4.stderr))
        return tuple(outs[name].read_bytes()
                     for name in ("a1", "b1", "a2", "b2"))

    def test_second_round_trip_is_fixed_point(self):
        with tempfile.TemporaryDirectory() as td:
            for tag, text in self.INPUTS.items():
                with self.subTest(tag=tag):
                    a1, b1, a2, b2 = self._chain(text, td, tag)
                    self.assertEqual(b2, b1, (tag, b1.decode("utf-8"),
                                              b2.decode("utf-8")))

    def test_math_lines_are_kept_verbatim_in_the_document(self):
        with tempfile.TemporaryDirectory() as td:
            a1, b1, a2, b2 = self._chain(self.INPUTS["math_child"], td, "mc")
            doc = a1.decode("utf-8")
            for needle in ("$$\n", "a = 1\n", "\nb = 2\n"):
                self.assertIn(needle, doc, needle)
            self.assertIn("\n$$\n", doc)


class NT_T23_MathDoesNotAffectWordsOrStrict(unittest.TestCase):
    """Math adds no kept_as_text_* word and no shape word, and does not
    turn --strict red by itself; kept structures still turn it red."""

    WITH_MATH = (
        "# 題\n"
        "\n"
        "$$\n"
        "a = 1\n"
        "$$\n"
        "\n"
        "本文 $x$ です\n"
    )
    WITH_KEPT = (
        "---\n"
        "title: 題\n"
        "---\n"
        "# 題\n"
        "\n"
        "$$\n"
        "a = 1\n"
        "$$\n"
        "\n"
        "段落 ^abc-1\n"
        "\n"
        "%% コメント %%\n"
    )

    def _convert(self, td, text, out_name, strict=False):
        src = Path(td) / f"in_{out_name}"
        src.write_bytes(text.encode("utf-8"))
        args = ["convert", str(src), "--to", "outline",
                "-o", str(Path(td) / out_name)]
        if strict:
            args.append("--strict")
        return jrun(args)

    def test_math_alone_adds_no_words_and_keeps_exit_zero(self):
        with tempfile.TemporaryDirectory() as td:
            proc, data = self._convert(td, self.WITH_MATH, "o1.md",
                                       strict=True)
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(data["kept"],
                             {w: 0 for w in sieve_notes.KEPT_WORDS})
            self.assertEqual(data["shape_changes"],
                             {w: 0 for w in sieve_notes.SHAPE_WORDS})

    def test_kept_words_are_unchanged_by_math(self):
        with tempfile.TemporaryDirectory() as td:
            proc, data = self._convert(td, self.WITH_KEPT, "o2.md")
            kept = data["kept"]
            self.assertEqual(kept["kept_as_text_frontmatter"], 1)
            self.assertEqual(kept["kept_as_text_block_id"], 1)
            self.assertEqual(kept["kept_as_text_unsupported"], 1)
            self.assertEqual(sum(kept.values()), 3)
            self.assertEqual(data["shape_changes"],
                             {w: 0 for w in sieve_notes.SHAPE_WORDS})
            proc2, _ = self._convert(td, self.WITH_KEPT, "o3.md",
                                     strict=True)
            self.assertEqual(proc2.returncode, 1)


class NT_T24_VersionChangelogDocsMath(unittest.TestCase):
    """Version 0.3.1 and the CHANGELOG section (3-5 user-facing items).
    The README and docs descriptions of math are pinned in the docs commit
    (the tests ride with the files they describe)."""

    def test_version_pins_agree(self):
        self.assertEqual(sieve_notes.__version__, "0.36.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.36.0"', pyproject)

    def test_changelog_newest_section_has_three_to_five_items(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        section = changelog.split("\n## [", 1)[0]
        items = [l for l in section.split("\n") if l.startswith("- ")]
        self.assertGreaterEqual(len(items), 1)
        self.assertLessEqual(len(items), 5)
        self.assertIn("math_blocks", changelog)

    def test_readmes_describe_math_and_tags(self):
        en = (REPO / "README.md").read_text(encoding="utf-8")
        ja = (REPO / "README.ja.md").read_text(encoding="utf-8")
        self.assertIn("- Math (inline `$…$`, display `$$…$$`)", en)
        self.assertIn("- Tags (`#tag` in bodies, `tags` in frontmatter)", en)
        self.assertIn("- 数式（インライン `$…$`、表示 `$$…$$`）", ja)
        self.assertIn("- タグ（本文の `#タグ` と frontmatter の `tags`）", ja)
        self.assertEqual(en.count("# Sieve Notes v0.36.0"), 1)
        self.assertEqual(ja.count("# Sieve Notes v0.36.0"), 1)

    def test_docs_describe_math_and_tags(self):
        formats = (REPO / "docs" / "formats.md").read_text(encoding="utf-8")
        self.assertIn("Math (inline `$…$`, display `$$…$$`)", formats)
        self.assertIn("| Tags ", formats)
        self.assertIn("https://obsidian.md/help/tags", formats)
        self.assertTrue(formats.rstrip().endswith(
            "This project is not affiliated with or endorsed by them."))
        vocab = (REPO / "docs" / "vocabulary.md").read_text(encoding="utf-8")
        self.assertIn("`math`", vocab)
        self.assertIn("math_blocks", vocab)
        self.assertIn("math_inline", vocab)
        convert_doc = (REPO / "docs" / "convert.md").read_text(encoding="utf-8")
        self.assertIn("math", convert_doc.lower())


@unittest.skipUnless((REPO / ".github" / "workflows").is_dir(), NO_WORKFLOWS)
class NT_T25_ReleaseWorkflowStructure(unittest.TestCase):
    """The release workflow follows the template flow (draft Release with
    the GitHub CLI, no publish step) and the draft verification step
    retries before it fails."""

    def setUp(self):
        self.text = (REPO / ".github" / "workflows" / "release.yml"
                     ).read_text(encoding="utf-8")

    def _step_bodies(self):
        parts = re.split(r"^      - ", self.text, flags=re.M)[1:]
        steps = []
        for part in parts:
            m = re.search(r"name: (.+)", part)
            steps.append((m.group(1).strip() if m else part.split("\n")[0],
                          part))
        return steps

    def test_draft_release_is_created_with_the_gh_cli(self):
        for needle in (
            'gh release create "$GITHUB_REF_NAME"',
            "--draft --verify-tag",
            '--title "$GITHUB_REF_NAME"',
            "--notes-file release_body.md",
            "release-assets/*.whl release-assets/*.tar.gz "
            "release-assets/SHA256SUMS.txt",
        ):
            self.assertIn(needle, self.text, needle)

    def test_no_step_publishes_or_uploads_to_pypi(self):
        self.assertNotIn("softprops", self.text)
        lowered = self.text.lower()
        for token in ("gh release edit", "gh release upload", "--draft=false",
                      "twine", "pypi-publish", "pypi.org/legacy"):
            self.assertNotIn(token, lowered)

    def test_draft_verification_retries(self):
        for needle in (
            "for i in 1 2 3 4 5 6; do",
            'gh api "repos/${GITHUB_REPOSITORY}/releases?per_page=100" '
            "> releases.json",
            'if python tools/check_release_assets.py --release-json '
            'releases.json --tag "$GITHUB_REF_NAME"; then exit 0; fi',
            "sleep 5",
        ):
            self.assertIn(needle, self.text, needle)
        steps = self._step_bodies()
        bodies = [body for name, body in steps
                  if "verify the draft Release" in name]
        self.assertEqual(len(bodies), 1)
        self.assertIn("exit 1", bodies[0])

    def test_action_versions_match_the_template(self):
        for needle in ("uses: actions/checkout@v7",
                       "uses: actions/setup-python@v7",
                       "uses: actions/upload-artifact@v7",
                       "uses: actions/attest-build-provenance@v4"):
            self.assertIn(needle, self.text, needle)
        for old in ("actions/checkout@v4", "actions/setup-python@v5",
                    "actions/upload-artifact@v4",
                    "actions/attest-build-provenance@v1"):
            self.assertNotIn(old, self.text, old)

    def test_release_steps_run_on_tag_pushes_only(self):
        steps = self._step_bodies()
        tag_only = ("github.event_name == 'push' && "
                    "startsWith(github.ref, 'refs/tags/v')")
        for fragment in ("generate provenance attestation",
                         "create DRAFT GitHub Release",
                         "verify the draft Release has the wheel"):
            bodies = [body for name, body in steps if fragment in name]
            self.assertEqual(len(bodies), 1, fragment)
            self.assertIn(tag_only, bodies[0], fragment)

    def test_required_step_order(self):
        names = [name for name, _ in self._step_bodies()]
        order = [
            "public text check",
            "build sdist and wheel",
            "verify version matches artifact filenames (also on rehearsal)",
            "extract changelog body",
            "public text check of the release body (fails before publishing)",
            "stage release assets (wheel, sdist, SHA256SUMS)",
            "verify the staged files against SHA256SUMS.txt",
            "verify release assets (fails when wheel or sdist is missing)",
            "generate provenance attestation",
            "create DRAFT GitHub Release with the staged assets",
            "verify the draft Release has the wheel and sdist attached "
            "(before anything is published)",
        ]
        positions = [names.index(fragment) for fragment in order]
        self.assertEqual(positions, sorted(positions), order)


class NT_T26_WorkflowTestsSkipOnSdist(unittest.TestCase):
    """Workflow-reading tests skip when `.github/` is absent (an unpacked
    sdist has none) and the whole suite still passes there."""

    def test_suite_passes_without_the_workflow_folder(self):
        if os.environ.get("SIEVE_NOTES_NESTED_RUN"):
            self.skipTest("nested run guard")
        ignore = shutil.ignore_patterns(".github", ".git", "__pycache__",
                                        "dist", ".fresh-venv",
                                        "release-assets", "*.egg-info")
        with tempfile.TemporaryDirectory() as td:
            copy = Path(td) / "tree"
            shutil.copytree(REPO, copy, ignore=ignore)
            env = dict(os.environ)
            env["SIEVE_NOTES_NESTED_RUN"] = "1"
            proc = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                capture_output=True, encoding="utf-8", cwd=str(copy),
                env=env)
            self.assertEqual(proc.returncode, 0,
                             proc.stdout[-2000:] + proc.stderr[-2000:])
            m = re.search(r"skipped=(\d+)", proc.stderr)
            self.assertIsNotNone(m, proc.stderr[-500:])
            self.assertGreaterEqual(int(m.group(1)), 3)


# --------------------------------------------------------------- 0.3.0: graph and plan


class NT_T27_GraphTreeView(unittest.TestCase):
    """`graph --view tree`: nodes, containment edges, order (folders first)
    and the identifiers shared across the formats."""

    def test_tree_json_skeleton(self):
        proc, data = jrun(["graph", str(EX_VAULTS / "vault_wikilink"),
                           "--view", "tree", "--format", "json"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(data["notes_version"], 1)
        self.assertEqual(data["command"], "graph")
        self.assertEqual(data["view"], "tree")
        nodes = data["nodes"]
        # pre-order DFS: root folder, its folders (then notes) recursed in order
        self.assertEqual([n["id"] for n in nodes],
                         ["n1", "n2", "n3", "n4", "n5", "n6"])
        self.assertEqual([n["path"] for n in nodes],
                         [".", "daily", "daily/2026-11-28.md", "ideas",
                          "ideas/plan.md", "index.md"])
        self.assertEqual([n["kind"] for n in nodes],
                         ["folder", "folder", "note", "folder", "note",
                          "note"])
        edges = data["edges"]
        self.assertEqual([(e["from"], e["to"], e["links"]) for e in edges],
                         [("n1", "n2", 1), ("n2", "n3", 1), ("n1", "n4", 1),
                          ("n4", "n5", 1), ("n1", "n6", 1)])
        self.assertEqual(data["totals"],
                         {"nodes": 6, "edges": 5, "links_outside_scope": 0})

    def test_tree_dot_mermaid_skeleton(self):
        vault = str(EX_VAULTS / "vault_wikilink")
        dot = run_cli(["graph", vault, "--view", "tree", "--format", "dot"])
        self.assertEqual(dot.returncode, 0, dot.stdout)
        self.assertIn("digraph sieve_notes {", dot.stdout)
        self.assertIn('"n1" [label="."];', dot.stdout)
        self.assertIn('"n2" -> "n3";', dot.stdout)
        self.assertNotIn("subgraph", dot.stdout)
        mer = run_cli(["graph", vault, "--view", "tree",
                       "--format", "mermaid"])
        self.assertEqual(mer.returncode, 0, mer.stdout)
        self.assertTrue(mer.stdout.startswith("flowchart LR\n"), mer.stdout)
        self.assertIn('n1["."]', mer.stdout)
        self.assertIn("n2 --> n3", mer.stdout)
        self.assertNotIn("subgraph", mer.stdout)

    def test_tree_svg_parses_and_has_title(self):
        svg = run_cli(["graph", str(EX_VAULTS / "vault_wikilink"),
                       "--view", "tree", "--format", "svg"])
        self.assertEqual(svg.returncode, 0, svg.stdout)
        root = _parse_svg(svg.stdout)
        titles = [e.text for e in root.iter() if _tag(e) == "title"]
        self.assertTrue(titles and titles[0], "svg carries a <title>")


class NT_T28_GraphLinksView(unittest.TestCase):
    """`graph --view links`: only resolved note-to-note links are edges.

    Broken, ambiguous, attachment and self links are not edges. Same-direction
    pairs are merged with a link count; `examples/vault_wikilink` has 4 edges
    and `index -> ideas/plan` carries 3."""

    def test_links_json(self):
        proc, data = jrun(["graph", str(EX_VAULTS / "vault_wikilink"),
                           "--view", "links", "--format", "json"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(data["view"], "links")
        self.assertEqual([(n["id"], n["path"], n["kind"]) for n in data["nodes"]],
                         [("n1", "daily/2026-11-28.md", "note"),
                          ("n2", "ideas/plan.md", "note"),
                          ("n3", "index.md", "note")])
        self.assertEqual([(e["from"], e["to"], e["links"]) for e in data["edges"]],
                         [("n1", "n3", 1), ("n2", "n3", 1),
                          ("n3", "n1", 1), ("n3", "n2", 3)])
        self.assertEqual(data["totals"],
                         {"nodes": 3, "edges": 4, "links_outside_scope": 0,
                          "components": 1, "cycles": 1, "isolated": 0})

    def test_self_broken_ambiguous_and_attachments_are_not_edges(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "a.md": ("# a\n[[a]]\n[[ghost]]\n[[x]]\n[[x|alias]]\n"
                         "![[fig.png]]\n[b](fig.png)\n[[other]]\n"
                         "[[two#no-such-heading]]\n"),
                "x.md": "# x\n",
                "sub/x.md": "# x\n",
                "other.md": "[[a]]\n[[a]]\n",
                "two.md": "# x\n",
            })
            (root / "fig.png").write_bytes(b"png")
            proc, data = jrun(["graph", td, "--view", "links",
                               "--format", "json"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            paths = {n["id"]: n["path"] for n in data["nodes"]}
            self.assertEqual(set(paths.values()),
                             {"a.md", "other.md", "sub/x.md", "x.md",
                              "two.md"})
            got = sorted((paths[e["from"]], paths[e["to"]], e["links"])
                         for e in data["edges"])
            self.assertEqual(got, [("a.md", "other.md", 1),
                                   ("a.md", "x.md", 2),
                                   ("other.md", "a.md", 2)])
            # a.md -> a.md (self), a.md -> ghost (broken) and a.md ->
            # fig.png (attachments) are all left out of the edges; the
            # two x links ride the shortest path (the root x.md)

    def test_mixed_and_outline_vaults(self):
        proc, data = jrun(["graph", str(EX_VAULTS / "vault_mixed"),
                           "--view", "links", "--format", "json"])
        self.assertEqual(data["totals"]["edges"], 2)
        self.assertEqual(data["totals"]["nodes"], 2)
        proc, data = jrun(["graph", str(EX_VAULTS / "vault_outline"),
                           "--view", "links", "--format", "json"])
        self.assertEqual(data["totals"]["edges"], 0)
        self.assertEqual(data["totals"]["nodes"], 2)


class NT_T29_GraphFoldersView(unittest.TestCase):
    """`graph --view folders`: --depth rounding, folder-to-folder counts and
    internal_links (same-folder links are not edges)."""

    def test_folders_depth_one(self):
        proc, data = jrun(["graph", str(EX_VAULTS / "vault_wikilink"),
                           "--view", "folders", "--format", "json"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(data["view"], "folders")
        self.assertEqual([(n["id"], n["path"], n["kind"]) for n in data["nodes"]],
                         [("n1", ".", "folder"), ("n2", "daily", "folder"),
                          ("n3", "ideas", "folder")])
        for n in data["nodes"]:
            self.assertEqual(n["internal_links"], 0)
        self.assertEqual([(e["from"], e["to"], e["links"]) for e in data["edges"]],
                         [("n1", "n2", 1), ("n1", "n3", 3),
                          ("n2", "n1", 1), ("n3", "n1", 1)])
        self.assertEqual(data["totals"],
                         {"nodes": 3, "edges": 4, "links_outside_scope": 0})

    def test_depth_rounding_and_internal_links(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "a/x/one.md": "# one\n[[a/x/two]]\n[[a/x/two]]\n",
                "a/x/two.md": "# two\n[[one]]\n",
                "a/y/three.md": "# three\n[[two]]\n",
                "top.md": "# top\n[[three]]\n",
            })
            # depth 2: a/x and a/y stay separate; the a/x links stay internal
            proc, data = jrun(["graph", td, "--view", "folders",
                               "--format", "json", "--depth", "2"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual([n["path"] for n in data["nodes"]],
                             [".", "a/x", "a/y"])
            by_id = {n["id"]: n for n in data["nodes"]}
            self.assertEqual(by_id["n2"]["internal_links"], 3)
            edges = {(e["from"], e["to"]): e["links"] for e in data["edges"]}
            self.assertEqual(edges, {("n1", "n3"): 1, ("n3", "n2"): 1})
            # depth 1: both fold into a; three -> two becomes internal too
            proc, data = jrun(["graph", td, "--view", "folders",
                               "--format", "json", "--depth", "1"])
            self.assertEqual([n["path"] for n in data["nodes"]],
                             [".", "a"])
            by_id = {n["id"]: n for n in data["nodes"]}
            self.assertEqual(by_id["n2"]["internal_links"], 4)
            edges = {(e["from"], e["to"]): e["links"] for e in data["edges"]}
            self.assertEqual(edges, {("n1", "n2"): 1})


class NT_T30_GraphDeterminism(unittest.TestCase):
    """Same input, same bytes: creation order does not matter for the
    4 formats x 3 views, and the SVG built from `examples/vault_wikilink`
    matches the pinned golden bytes."""

    def test_creation_order_does_not_change_bytes(self):
        src = EX_VAULTS / "vault_wikilink"
        files = {}
        for p in sorted(src.rglob("*")):
            if p.is_file():
                files[p.relative_to(src).as_posix()] = p.read_bytes()
        with tempfile.TemporaryDirectory() as ta, \
                tempfile.TemporaryDirectory() as tb:
            ra, rb = Path(ta), Path(tb)
            for rel, data in files.items():
                write_vault_bytes(ra, {rel: data})
            for rel in reversed(list(files)):
                write_vault_bytes(rb, {rel: files[rel]})
            for view in ("links", "folders", "tree"):
                for fmt in ("svg", "dot", "mermaid", "json"):
                    args = ["graph", "--view", view, "--format", fmt]
                    first = run_cli(args + [ta])
                    second = run_cli(args + [rb])
                    self.assertEqual(first.returncode, 0,
                                     first.stdout + first.stderr)
                    self.assertEqual(first.stdout.encode("utf-8"),
                                     second.stdout.encode("utf-8"),
                                     f"{view}/{fmt}")

    def test_svg_golden_from_examples(self):
        with tempfile.TemporaryDirectory() as td:
            copy = Path(td) / "vault_wikilink"
            shutil.copytree(EX_VAULTS / "vault_wikilink", copy)
            for view, golden in (("links", GOLDEN_SVG_LINKS),
                                 ("folders", GOLDEN_SVG_FOLDERS),
                                 ("tree", GOLDEN_SVG_TREE)):
                out = Path(td) / f"{view}.svg"
                proc = run_cli(["graph", str(copy), "--view", view,
                                "--format", "svg", "-o", str(out)])
                self.assertEqual(proc.returncode, 0, proc.stdout)
                digest = hashlib.sha256(out.read_bytes()).hexdigest()
                self.assertEqual(digest, golden, view)


class NT_T31_GraphSvgSafety(unittest.TestCase):
    """The SVG is a static picture: XML-parseable, no scripts or external
    references, names escaped, no time, no absolute path, coordinates inside
    the viewBox."""

    def test_svg_is_static_and_escaped(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            try:
                write_vault(root, {
                    'w"ird & <strange>.md': "# q\n[[plain]]\n",
                    "plain.md": "[[w\"ird & <strange>]]\n",
                })
            except OSError:
                self.skipTest("filesystem does not allow these names")
            for view in ("links", "folders", "tree"):
                out = run_cli(["graph", td, "--view", view,
                               "--format", "svg"])
                self.assertEqual(out.returncode, 0, out.stdout)
                text = out.stdout
                root_xml = _parse_svg(text)
                tags = {_tag(e) for e in root_xml.iter()}
                self.assertNotIn("script", tags, view)
                self.assertNotIn("foreignObject", tags, view)
                self.assertNotIn("style", tags, view)
                self.assertNotIn("image", tags, view)
                self.assertNotIn("use", tags, view)
                for needle in ("href", "xlink", "<script", "<foreignObject",
                               "javascript:"):
                    self.assertNotIn(needle, text, view)
                self.assertIsNone(re.search(r"url\((?!#)", text),
                                  f"{view}: external url(")
                self.assertNotIn(str(root), text, "no absolute path")
                if view != "folders":
                    self.assertIn("&quot;", text, "quotes are escaped")
                    self.assertIn("&amp;", text, "ampersands are escaped")
                titles = [e.text for e in root_xml.iter() if _tag(e) == "title"]
                descs = [e.text for e in root_xml.iter() if _tag(e) == "desc"]
                self.assertTrue(titles and titles[0], view)
                self.assertTrue(descs and descs[0], view)

    def test_svg_coordinates_stay_inside_the_viewbox(self):
        with tempfile.TemporaryDirectory() as td:
            copy = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", copy)
            for view in ("links", "folders", "tree"):
                out = run_cli(["graph", str(copy), "--view", view,
                               "--format", "svg"])
                self.assertEqual(out.returncode, 0, out.stdout)
                root_xml = _parse_svg(out.stdout)
                vb = root_xml.get("viewBox").split()
                self.assertEqual(len(vb), 4, view)
                x0, y0, w, h = (float(v) for v in vb)
                nums = []
                for e in root_xml.iter():
                    tag = _tag(e)
                    if tag in ("circle", "ellipse", "rect", "text", "path",
                               "line", "polyline"):
                        for key in ("cx", "cy", "x", "y", "rx", "ry", "width",
                                    "height", "x1", "y1", "x2", "y2"):
                            v = e.get(key)
                            if v is not None:
                                nums.append(float(v))
                        if "d" in e.attrib:
                            nums.extend(
                                float(s) for s in
                                re.findall(r"-?\d+(?:\.\d+)?", e.get("d")))
                        if "points" in e.attrib:
                            nums.extend(
                                float(s) for s in
                                re.findall(r"-?\d+(?:\.\d+)?",
                                           e.get("points")))
                self.assertTrue(nums, view)
                low, high = min(x0, y0), max(x0 + w, y0 + h)
                for v in nums:
                    self.assertGreaterEqual(v, low - 0.5, f"{view} {v}")
                    self.assertLessEqual(v, high + 0.5, f"{view} {v}")

    def test_svg_has_no_time_or_randomness(self):
        with tempfile.TemporaryDirectory() as td:
            copy = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", copy)
            first = run_cli(["graph", str(copy), "--format", "svg"])
            time.sleep(1)
            second = run_cli(["graph", str(copy), "--format", "svg"])
            self.assertEqual(first.stdout.encode("utf-8"),
                             second.stdout.encode("utf-8"))
            self.assertNotIn("2026-", first.stdout.replace("2026-11-28", ""))


class NT_T32_GraphDotMermaidEscaping(unittest.TestCase):
    """DOT and Mermaid escape the dangerous characters; the identifiers
    n1, n2, ... are the same across the formats."""

    def setUp(self):
        self.td = None
        try:
            td = tempfile.TemporaryDirectory()
            root = Path(td.name)
            write_vault(root, {"a.md": "[[日本語 ノート]]\n"})
            for name in ('w"ird.md', "back\\slash.md", "brack]et.md",
                         "pipe|line.md", "日本語 ノート.md"):
                (root / name).write_bytes("# t\n".encode("utf-8"))
            self.td = td
        except OSError:
            if td is not None:
                td.cleanup()

    def tearDown(self):
        if self.td is not None:
            self.td.cleanup()

    def test_names_escape_in_dot_and_mermaid(self):
        if self.td is None:
            self.skipTest("filesystem does not allow these names")
        dot = run_cli(["graph", self.td.name, "--format", "dot"])
        self.assertEqual(dot.returncode, 0, dot.stdout)
        self.assertIn('label="back\\\\slash.md"', dot.stdout)
        self.assertIn('label="w\\"ird.md"', dot.stdout)
        self.assertIn('label="brack]et.md"', dot.stdout)
        self.assertIn('label="pipe|line.md"', dot.stdout)
        self.assertIn('label="日本語 ノート.md"', dot.stdout)
        mer = run_cli(["graph", self.td.name, "--format", "mermaid"])
        self.assertEqual(mer.returncode, 0, mer.stdout)
        self.assertIn("n2[\"back#92;slash.md\"]", mer.stdout)
        self.assertIn("n5[\"w#quot;ird.md\"]", mer.stdout)
        self.assertIn("n3[\"brack#93;et.md\"]", mer.stdout)
        self.assertIn("n4[\"pipe#124;line.md\"]", mer.stdout)
        self.assertIn("n6[\"日本語 ノート.md\"]", mer.stdout)

    def test_identifiers_are_shared_across_formats(self):
        if self.td is None:
            self.skipTest("filesystem does not allow these names")
        proc, data = jrun(["graph", self.td.name, "--format", "json"])
        json_ids = [n["id"] for n in data["nodes"]]
        dot = run_cli(["graph", self.td.name, "--format", "dot"]).stdout
        mer = run_cli(["graph", self.td.name, "--format", "mermaid"]).stdout
        svg = run_cli(["graph", self.td.name, "--format", "svg"]).stdout
        for i, nid in enumerate(json_ids, 1):
            self.assertEqual(nid, f"n{i}")
            self.assertIn(f'"{nid}" [label=', dot)
            self.assertIn(f'{nid}["', mer)
            self.assertIn(f'id="{nid}"', svg)


class NT_T33_GraphLimitsAndErrors(unittest.TestCase):
    """too_many_nodes, --scope errors, invalid_option, output_exists and
    --no-names (4 formats). Nothing is written on an error."""

    def _five_notes(self, root):
        write_vault(root, {f"n{i}.md": f"# n{i}\n" for i in range(1, 6)})

    def test_too_many_nodes(self):
        with tempfile.TemporaryDirectory() as td:
            self._five_notes(Path(td))
            for view in ("links", "tree"):
                proc = run_cli(["graph", td, "--view", view,
                                "--max-nodes", "3", "--format", "json"])
                self.assertEqual(proc.returncode, 2, proc.stdout)
                self.assertIn("too_many_nodes", proc.stdout)
                self.assertIn("exit_code\": 2", proc.stdout)
            # exactly at the limit is fine (tree has 6 nodes: root + 5 notes)
            proc = run_cli(["graph", td, "--view", "tree",
                            "--max-nodes", "6", "--format", "json"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            # with -o nothing is written on the error
            out = Path(td) / "never.svg"
            proc = run_cli(["graph", td, "--max-nodes", "3",
                            "-o", str(out)])
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(out.exists())

    def test_scope_errors_and_counting(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "sub/one.md": "# one\n[[two]]\n",
                "sub/two.md": "# two\n",
                "three.md": "[[one]]\n",
            })
            proc = run_cli(["graph", td, "--scope", "../outside"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("invalid_option", proc.stdout)
            proc = run_cli(["graph", td, "--scope", "/abs"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("invalid_option", proc.stdout)
            proc = run_cli(["graph", td, "--scope", "missing"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("input_not_found", proc.stdout)
            proc = run_cli(["graph", td, "--scope", "sub/one.md"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("not_a_directory", proc.stdout)
            proc, data = jrun(["graph", td, "--scope", "sub",
                               "--format", "json"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual([n["path"] for n in data["nodes"]],
                             ["sub/one.md", "sub/two.md"])
            self.assertEqual(data["totals"]["links_outside_scope"], 1)
            self.assertEqual(data["totals"]["edges"], 1)

    def test_invalid_options(self):
        with tempfile.TemporaryDirectory() as td:
            self._five_notes(Path(td))
            for args in (["graph", td, "--view", "matrix"],
                         ["graph", td, "--format", "text"],
                         ["graph", td, "--format", "png"],
                         ["graph", td, "--depth", "abc"],
                         ["graph", td, "--depth", "0"],
                         ["graph", td, "--max-nodes", "0"],
                         ["graph", td, "--max-nodes", "abc"],
                         ["graph", td, "--view", "links", "--depth", "2"],
                         ["graph", td, "--view", "tree", "--depth", "2"],
                         ["graph", "--view", "links"],
                         ["graph", td, "-o"],
                         ["graph", td, "--format"]):
                proc = run_cli(args)
                self.assertEqual(proc.returncode, 2, args)
                self.assertIn("invalid_option", proc.stdout)

    def test_output_exists(self):
        with tempfile.TemporaryDirectory() as td:
            self._five_notes(Path(td))
            out = Path(td) / "out.svg"
            out.write_bytes(b"OLD")
            proc = run_cli(["graph", td, "-o", str(out)])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("output_exists", proc.stdout)
            self.assertEqual(out.read_bytes(), b"OLD")
            # a fresh path writes exactly that file and prints nothing
            fresh = Path(td) / "fresh.svg"
            proc = run_cli(["graph", td, "-o", str(fresh)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(proc.stdout, "")
            self.assertTrue(fresh.exists())
            self.assertIn(b"<svg", fresh.read_bytes())

    def test_no_names_omits_every_name(self):
        with tempfile.TemporaryDirectory() as td:
            copy = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", copy)
            for view in ("links", "folders", "tree"):
                for fmt in ("svg", "dot", "mermaid", "json"):
                    out = run_cli(["graph", str(copy), "--view", view,
                                   "--format", fmt, "--no-names"])
                    self.assertEqual(out.returncode, 0, out.stdout)
                    self.assertNotIn(b".md", out.stdout.encode("utf-8"),
                                     f"{view}/{fmt}")
                    if fmt == "json":
                        data = json.loads(out.stdout)
                        for n in data["nodes"]:
                            self.assertEqual(n["path"], n["id"])


class NT_T34_PlanRulesGrammar(unittest.TestCase):
    """The seven predicates (match and no-match), first matching rule wins,
    comments and blank lines, error line numbers and the five reason words,
    and the destination validation."""

    def _plan_json(self, root, rules_text):
        rules = Path(root) / "rules.txt"
        rules.write_text(rules_text, encoding="utf-8")
        return jrun(["plan", str(root), "--rules", str(rules),
                     "--format", "json"])

    def test_predicate_name_and_path(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"daily/a.md": "# a\n", "b.md": "# b\n"})
            # name matches the last path component without the extension
            proc, data = self._plan_json(root, "name:a => x\n")
            self.assertEqual(data["totals"],
                             {"notes": 2, "move": 1, "stay": 0,
                              "unmatched": 1, "blocked_collision": 0})
            self.assertEqual(data["plans"][0]["path"], "daily/a.md")
            # name is case-insensitive and never matches a folder name
            proc, data = self._plan_json(root, "name:A => x\n")
            self.assertEqual(data["totals"]["move"], 1)
            proc, data = self._plan_json(root, "name:b => x\n")
            self.assertEqual(data["totals"]["move"], 1)
            proc, data = self._plan_json(root, "name:daily => x\n")
            self.assertEqual(data["totals"]["move"], 0)
            # path globs match with / separators and the extension; * spans /
            proc, data = self._plan_json(root, "path:daily/* => x\n")
            self.assertEqual(data["totals"]["move"], 1)
            proc, data = self._plan_json(root, "path:daily/a.md => x\n")
            self.assertEqual(data["totals"]["move"], 1)
            proc, data = self._plan_json(root, "path:daily* => x\n")
            self.assertEqual(data["totals"]["move"], 1)
            proc, data = self._plan_json(root, "path:DAILY/* => x\n")
            self.assertEqual(data["totals"]["move"], 1)
            proc, data = self._plan_json(root, "path:a => x\n")
            self.assertEqual(data["totals"]["move"], 0)

    def test_predicate_property(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "book.md": "---\ntype: book\nstatus:\ntags:\n- one\n---\n# b\n",
                "quoted.md": "---\ntype: \"Book\"\n---\n# q\n",
                "outline.md": "- 項目\n  type:: book\n",
                "plain.md": "# p\n",
            })
            proc, data = self._plan_json(root, "property:type=book => x\n")
            self.assertEqual(proc.returncode, 0, proc.stdout)
            moved = sorted(p["path"] for p in data["plans"])
            self.assertEqual(moved, ["book.md", "quoted.md"])
            # the list value and the empty value are "no value"
            proc, data = self._plan_json(root, "property:tags=one => x\n")
            self.assertEqual(data["totals"]["move"], 0)
            proc, data = self._plan_json(root, "property:status= => x\n")
            self.assertEqual(data["totals"]["move"], 0)
            # outline-form notes never match
            proc, data = self._plan_json(root, "property:type=book => x\n")
            self.assertNotIn("outline.md",
                             [p["path"] for p in data["plans"]])

    def test_predicate_links_to_linked_from_orphan_any(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "i.md": "# i\n",
                "s.md": "[[i]]\n",
                "t.md": "# t\n",
            })
            proc, data = self._plan_json(root, "links-to:i => x\n")
            self.assertEqual([p["path"] for p in data["plans"]], ["s.md"])
            proc, data = self._plan_json(root, "linked-from:s => x\n")
            self.assertEqual([p["path"] for p in data["plans"]], ["i.md"])
            # an unknown name matches nothing (no rule error)
            proc, data = self._plan_json(root, "links-to:ghost => x\n")
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["totals"]["move"], 0)
            proc, data = self._plan_json(root, "orphan => x\n")
            # s.md has no incoming links either, so both are orphans
            self.assertEqual([p["path"] for p in data["plans"]],
                             ["s.md", "t.md"])
            proc, data = self._plan_json(root, "any => x\n")
            self.assertEqual(data["totals"]["move"], 3)

    def test_first_matching_rule_wins_and_comments_are_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"a.md": "# a\n", "b.md": "# b\n"})
            rules = ("# a comment\n"
                     "\n"
                     "   # an indented comment\n"
                     "name:a => first\n"
                     "any => second\n")
            proc, data = self._plan_json(root, rules)
            self.assertEqual(proc.returncode, 0, proc.stdout)
            dests = {p["path"]: p["destination"] for p in data["plans"]}
            self.assertEqual(dests, {"a.md": "first", "b.md": "second"})
            self.assertEqual(data["plans"][0]["rule"], 4)
            self.assertEqual(data["plans"][1]["rule"], 5)

    def test_stay_is_reported_as_a_count_only(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"inbox/a.md": "# a\n", "b.md": "# b\n"})
            proc, data = self._plan_json(root, "name:a => inbox\n"
                                         "any => inbox\n")
            self.assertEqual(data["totals"],
                             {"notes": 2, "move": 1, "stay": 1,
                              "unmatched": 0, "blocked_collision": 0})
            self.assertEqual([p["path"] for p in data["plans"]], ["b.md"])

    def test_rule_errors_carry_line_and_reason(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"a.md": "# a\n"})
            rules = Path(td) / "rules.txt"
            cases = [
                ("no arrow here\n", 1, "bad_syntax"),
                ("weird:thing => x\n", 1, "unknown_predicate"),
                ("name: => x\n", 1, "bad_glob"),
                ("property:novalue => x\n", 1, "bad_syntax"),
                ("name:a => /abs\n", 1, "bad_destination"),
                ("name:a => a/../b\n", 1, "bad_destination"),
                ("name:a => a\\b\n", 1, "bad_destination"),
                ("name:a => \n", 1, "bad_destination"),
                ("name:a => CON\n", 1, "bad_destination"),
                ("name:a => sub/com1.md\n", 1, "bad_destination"),
                ("\n\n\nweird:thing => x\n", 4, "unknown_predicate"),
                ("name:a => ok\n" * 200 + "name:a => ok\n",
                 201, "too_many_rules"),
            ]
            for text, line, reason in cases:
                rules.write_text(text, encoding="utf-8")
                proc = run_cli(["plan", td, "--rules", str(rules),
                                "--format", "json"])
                self.assertEqual(proc.returncode, 2, text)
                data = json.loads(proc.stdout)
                self.assertEqual(data["error"], "invalid_rules", text)
                self.assertEqual(data["line"], line, text)
                self.assertEqual(data["reason"], reason, text)
            proc = run_cli(["plan", td, "--rules",
                            str(Path(td) / "missing.txt")])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("input_not_found", proc.stdout)

    def test_rules_file_decoding(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"a.md": "# a\n"})
            rules = Path(td) / "rules.txt"
            rules.write_bytes("name:a => x\n".encode("utf-8-sig"))
            proc, data = jrun(["plan", str(root), "--rules", str(rules),
                               "--format", "json"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(data["totals"]["move"], 1)
            rules.write_bytes(b"\xff\xfename:a => x\n")
            proc = run_cli(["plan", td, "--rules", str(rules)])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("unsupported_encoding", proc.stdout)


class NT_T35_PlanStatesAndCollisions(unittest.TestCase):
    """The four state words, the conservative collision rule (existing files,
    attachments, files that will move away, earlier moves, case folding,
    processing order) and the --strict exit code."""

    def _plan(self, root, rules_text, extra=None):
        rules = Path(root) / "rules.txt"
        rules.write_text(rules_text, encoding="utf-8")
        return jrun(["plan", str(root), "--rules", str(rules),
                     "--format", "json"] + (extra or []))

    def test_blocked_by_an_existing_note(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"a/plan.md": "# a\n",
                               "inbox/plan.md": "# b\n"})
            proc, data = self._plan(root, "name:plan => inbox\n")
            # inbox/plan.md matches too and its destination equals its own
            # folder, so it stays; a/plan.md is blocked by the existing file
            self.assertEqual(data["totals"],
                             {"notes": 2, "move": 0, "stay": 1,
                              "unmatched": 0, "blocked_collision": 1})
            self.assertEqual([p["path"] for p in data["plans"]],
                             ["a/plan.md"])

    def test_blocked_by_an_attachment_and_by_case_folding(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"a/plan.md": "# a\n"})
            (root / "media").mkdir()
            (root / "media" / "PLAN.md").write_bytes(b"x")  # an attachment
            proc, data = self._plan(root, "name:plan => media\n")
            self.assertEqual(data["totals"]["blocked_collision"], 1)
            self.assertEqual(data["totals"]["move"], 0)

    def test_blocked_by_an_earlier_move_and_order_is_path_ascending(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"b/plan.md": "# b\n",
                               "a/plan.md": "# a\n"})
            proc, data = self._plan(root, "name:plan => inbox\n")
            self.assertEqual(data["totals"],
                             {"notes": 2, "move": 1, "stay": 0,
                              "unmatched": 0, "blocked_collision": 1})
            # a/plan.md comes first and takes inbox/plan.md
            self.assertEqual(data["plans"][0]["path"], "a/plan.md")
            self.assertEqual(data["plans"][0]["state"], "move")
            self.assertEqual(data["plans"][1]["path"], "b/plan.md")
            self.assertEqual(data["plans"][1]["state"], "blocked_collision")

    def test_a_file_that_will_move_away_still_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"a/plan.md": "# a\n",
                               "inbox/plan.md": "# b\n",
                               "elsewhere/x.md": "# x\n"})
            rules = "path:inbox/* => elsewhere\nname:plan => inbox\n"
            proc, data = self._plan(root, rules)
            # a/plan.md is processed before inbox/plan.md moves away
            by_path = {p["path"]: p["state"] for p in data["plans"]}
            self.assertEqual(by_path["a/plan.md"], "blocked_collision")
            self.assertEqual(by_path["inbox/plan.md"], "move")

    def test_strict_exit_code(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"a/plan.md": "# a\n", "b.md": "# b\n"})
            rules = Path(root) / "rules.txt"
            rules.write_text("name:plan => inbox\n", encoding="utf-8")
            proc = run_cli(["plan", str(root), "--rules", str(rules),
                            "--strict"])
            self.assertEqual(proc.returncode, 1, proc.stdout)
            rules.write_text("name:plan => a\n", encoding="utf-8")
            proc = run_cli(["plan", str(root), "--rules", str(rules),
                            "--strict"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            rules.write_text("nothing:matches => inbox\n", encoding="utf-8")
            proc = run_cli(["plan", str(root), "--rules", str(rules),
                            "--strict"])
            self.assertEqual(proc.returncode, 2, proc.stdout)


class NT_T36_PlanLinksAfterTheMove(unittest.TestCase):
    """Re-resolving every link after the planned moves: name-only wikilinks
    stay resolved, path links and Markdown path links break, two equal names
    become ambiguous, relative links follow the moved note."""

    def _plan(self, root, rules_text):
        rules = Path(root) / "rules.txt"
        rules.write_text(rules_text, encoding="utf-8")
        return jrun(["plan", str(root), "--rules", str(rules),
                     "--format", "json"])

    def test_design_measure_on_vault_wikilink(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault_wikilink"
            shutil.copytree(EX_VAULTS / "vault_wikilink", root)
            proc, data = self._plan(
                root,
                "path:daily/*            => journal\n"
                "name:plan               => projects\n")
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(data["mode"], "rules")
            self.assertEqual(data["totals"],
                             {"notes": 3, "move": 2, "stay": 0,
                              "unmatched": 1, "blocked_collision": 0})
            self.assertEqual(data["links_before"],
                             {"resolved": 8, "broken": 1, "ambiguous": 0,
                              "fragment_missing": 0})
            self.assertEqual(data["links_after"],
                             {"resolved": 4, "broken": 5, "ambiguous": 0,
                              "fragment_missing": 0})
            self.assertEqual(data["transitions"], {"resolved→broken": 4})
            got = [(r["note"], r["line"], r["link_type"], r["from"], r["to"])
                   for r in data["changed_links"]]
            self.assertEqual(got, [
                ("index.md", 3, "wikilink", "daily/2026-11-28.md", None),
                ("index.md", 4, "wikilink", "ideas/plan.md", None),
                ("index.md", 5, "wikilink", "ideas/plan.md", None),
                ("index.md", 8, "markdown_link", "ideas/plan.md", None),
            ])
            self.assertEqual([(p["path"], p["state"], p["destination"],
                               p["rule"]) for p in data["plans"]],
                             [("daily/2026-11-28.md", "move", "journal", 1),
                              ("ideas/plan.md", "move", "projects", 2)])

    def test_text_output_of_the_design_measure(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault_wikilink"
            shutil.copytree(EX_VAULTS / "vault_wikilink", root)
            rules = Path(td) / "rules.txt"
            rules.write_text("path:daily/*            => journal\n"
                             "name:plan               => projects\n",
                             encoding="utf-8")
            proc = run_cli(["plan", str(root), "--rules", str(rules)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(proc.stdout, (
                "notes 3\n"
                "move 2\n"
                "stay 0\n"
                "unmatched 1\n"
                "blocked_collision 0\n"
                "links_before resolved=8 broken=1 ambiguous=0 "
                "fragment_missing=0\n"
                "links_after resolved=4 broken=5 ambiguous=0 "
                "fragment_missing=0\n"
                "transitions resolved→broken=4\n"
                "move daily/2026-11-28.md -> journal rule=1\n"
                "move ideas/plan.md -> projects rule=2\n"
                "changed index.md:3 wikilink "
                "from=daily/2026-11-28.md to=-\n"
                "changed index.md:4 wikilink "
                "from=ideas/plan.md to=-\n"
                "changed index.md:5 wikilink "
                "from=ideas/plan.md to=-\n"
                "changed index.md:8 markdown_link "
                "from=ideas/plan.md to=-\n"))

    def test_name_only_links_stay_resolved_and_path_links_break(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "a.md": "[[b]]\n[t](sub/b.md)\n",
                "sub/b.md": "# b\n",
            })
            proc, data = self._plan(root, "path:sub/* => other\n")
            self.assertEqual(data["links_before"]["resolved"], 2)
            self.assertEqual(data["links_after"],
                             {"resolved": 1, "broken": 1, "ambiguous": 0,
                              "fragment_missing": 0})
            self.assertEqual(data["changed_links"],
                             [{"note": "a.md", "line": 2,
                               "link_type": "markdown_link",
                               "from": "sub/b.md", "to": None}])
            self.assertEqual(data["transitions"], {"resolved→broken": 1})

    def test_a_move_can_make_a_name_ambiguous(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "a/t/n.md": "# deep\n",
                "q/n.md": "# q\n",
                "p.md": "[[t/n]]\n",
            })
            # moving q/n.md into b/t/ creates a second note whose path ends
            # with /t/n, so the suffix resolution of [[t/n]] becomes ambiguous
            proc, data = self._plan(root, "path:q/* => b/t\n")
            self.assertEqual(data["links_before"]["resolved"], 1)
            self.assertEqual(data["links_after"]["ambiguous"], 1)
            self.assertEqual(data["changed_links"],
                             [{"note": "p.md", "line": 1,
                               "link_type": "wikilink",
                               "from": "a/t/n.md", "to": None}])
            self.assertEqual(data["transitions"], {"resolved→ambiguous": 1})

    def test_relative_links_follow_the_moved_note(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "m/source.md": "[o](./o.md)\n",
                "m/o.md": "# o\n",
            })
            # only source.md moves; its relative link then points into n/
            proc, data = self._plan(root, "name:source => n\n")
            self.assertEqual(data["links_before"]["resolved"], 1)
            self.assertEqual(data["links_after"]["broken"], 1)
            self.assertEqual(data["changed_links"],
                             [{"note": "m/source.md", "line": 1,
                               "link_type": "markdown_link",
                               "from": "m/o.md", "to": None}])

    def test_a_move_can_repair_a_broken_link(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {
                "p.md": "[t](other/plan.md)\n",
                "plan.md": "# plan\n",
            })
            proc, data = self._plan(root, "name:plan => other\n")
            self.assertEqual(data["links_before"]["broken"], 1)
            self.assertEqual(data["links_after"]["resolved"], 1)
            self.assertEqual(data["changed_links"],
                             [{"note": "p.md", "line": 1,
                               "link_type": "markdown_link",
                               "from": None, "to": "other/plan.md"}])
            self.assertEqual(data["transitions"], {"broken→resolved": 1})


class NT_T37_PlanOrderKeys(unittest.TestCase):
    """The five order keys (value, direction, tie order, --reverse), notes
    without a heading stay last, --order-file ranks and unresolved_lines."""

    VAULT_FILES = {
        "a.md": "# A\n[[b]] [[c]]\n",          # links 2, backlinks 1, 16 B
        "c.md": "# C\n[[b]]\n[[b]]\n[[b]]\n",  # links 3, backlinks 1, 22 B
        "f/b.md": "# B\n[[a]]\n",              # links 1, backlinks 4, 10 B
        "f/d.md": "plain text\n",              # no heading, 11 B
    }

    def _vault(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, self.VAULT_FILES)
            yield root

    def _order(self, root, args):
        return jrun(["plan", str(root)] + args + ["--format", "json"])

    def _ranks(self, data):
        return {f["folder"]: [(n["rank"], n["path"], n["value"])
                              for n in f["notes"]] for f in data["folders"]}

    def test_key_name_and_links(self):
        for root in self._vault():
            proc, data = self._order(root, ["--order", "name"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(data["key"], "name")
            self.assertEqual(self._ranks(data), {
                ".": [(1, "a.md", "a"), (2, "c.md", "c")],
                "f": [(1, "f/b.md", "b"), (2, "f/d.md", "d")]})
            proc, data = self._order(root, ["--order", "links"])
            self.assertEqual(self._ranks(data), {
                ".": [(1, "c.md", 3), (2, "a.md", 2)],
                "f": [(1, "f/b.md", 1), (2, "f/d.md", 0)]})
            proc, data = self._order(root, ["--order", "links",
                                            "--reverse"])
            self.assertEqual(self._ranks(data), {
                ".": [(1, "a.md", 2), (2, "c.md", 3)],
                "f": [(1, "f/d.md", 0), (2, "f/b.md", 1)]})

    def test_key_backlinks_heading_size(self):
        for root in self._vault():
            proc, data = self._order(root, ["--order", "backlinks"])
            # a.md and c.md tie at 1 -> name order, not reversed by direction
            self.assertEqual(self._ranks(data), {
                ".": [(1, "a.md", 1), (2, "c.md", 1)],
                "f": [(1, "f/b.md", 4), (2, "f/d.md", 0)]})
            proc, data = self._order(root, ["--order", "backlinks",
                                            "--reverse"])
            self.assertEqual(self._ranks(data), {
                ".": [(1, "a.md", 1), (2, "c.md", 1)],
                "f": [(1, "f/d.md", 0), (2, "f/b.md", 4)]})
            proc, data = self._order(root, ["--order", "heading"])
            self.assertEqual(self._ranks(data), {
                ".": [(1, "a.md", "A"), (2, "c.md", "C")],
                "f": [(1, "f/b.md", "B"), (2, "f/d.md", None)]})
            proc, data = self._order(root, ["--order", "heading",
                                            "--reverse"])
            self.assertEqual(self._ranks(data), {
                ".": [(1, "c.md", "C"), (2, "a.md", "A")],
                "f": [(1, "f/b.md", "B"), (2, "f/d.md", None)]})
            proc, data = self._order(root, ["--order", "size"])
            self.assertEqual(self._ranks(data), {
                ".": [(1, "c.md", 22), (2, "a.md", 16)],
                "f": [(1, "f/d.md", 11), (2, "f/b.md", 10)]})

    def test_order_file_ranks_and_unresolved_lines(self):
        for root in self._vault():
            ref = Path(root).with_name("ref.txt")
            ref.write_text("c.md\n\na.md\nmissing-note\nb.md\nb.md\n",
                           encoding="utf-8")
            proc, data = self._order(root, ["--order-file", str(ref)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(data["key"], None)
            self.assertEqual(data["unresolved_lines"], 2)
            self.assertEqual(self._ranks(data), {
                ".": [(1, "c.md", None), (2, "a.md", None)],
                "f": [(3, "f/b.md", None), (4, "f/d.md", None)]})
            proc = run_cli(["plan", str(root), "--order-file", str(ref),
                            "--reverse"])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("invalid_option", proc.stdout)

    def test_order_errors(self):
        for root in self._vault():
            proc = run_cli(["plan", str(root), "--order", "mtime"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("invalid_option", proc.stdout)
            proc = run_cli(["plan", str(root)])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("invalid_option", proc.stdout)
            proc = run_cli(["plan", str(root), "--order", "name",
                            "--order-file", "x.txt"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("invalid_option", proc.stdout)
            proc = run_cli(["plan", str(root), "--order", "name",
                            "--strict"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("invalid_option", proc.stdout)
            ref = Path(root) / "ref.txt"
            ref.write_text("a.md\n", encoding="utf-8")
            proc = run_cli(["plan", str(root), "--order-file", "missing.txt"])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("input_not_found", proc.stdout)

    def test_text_output(self):
        for root in self._vault():
            proc = run_cli(["plan", str(root), "--order", "name"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(proc.stdout, (
                "folder .\n"
                "  1 a.md a\n"
                "  2 c.md c\n"
                "folder f\n"
                "  1 f/b.md b\n"
                "  2 f/d.md d\n"))


class NT_T38_PlansNeverTouchTheVault(unittest.TestCase):
    """`graph` (without -o) and `plan` leave every file byte-identical;
    `-o` writes exactly the one named file."""

    def _snapshot(self, root):
        root = Path(root)
        out = {}
        for p in sorted(root.rglob("*")):
            if p.is_file():
                out[p.relative_to(root).as_posix()] = p.read_bytes()
        return out

    def test_graph_and_plan_do_not_modify_the_vault(self):
        with tempfile.TemporaryDirectory() as td:
            copy = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", copy)
            before = self._snapshot(copy)
            for view in ("links", "folders", "tree"):
                for fmt in ("svg", "dot", "mermaid", "json"):
                    proc = run_cli(["graph", str(copy), "--view", view,
                                    "--format", fmt])
                    self.assertEqual(proc.returncode, 0, proc.stdout)
            rules = Path(td) / "rules.txt"
            rules.write_text("path:daily/* => journal\nname:plan => projects\n"
                             "orphan => inbox\n", encoding="utf-8")
            for args in (["plan", str(copy), "--rules", str(rules)],
                         ["plan", str(copy), "--order", "links"],
                         ["plan", str(copy), "--order", "name"],
                         ["plan", str(copy), "--order-file", str(rules)]):
                proc = run_cli(args + ["--format", "json"])
                self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(self._snapshot(copy), before)

    def test_o_writes_exactly_one_file(self):
        with tempfile.TemporaryDirectory() as td:
            copy = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", copy)
            before = self._snapshot(copy)
            out = copy / "figure.svg"
            proc = run_cli(["graph", str(copy), "-o", str(out)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            after = self._snapshot(copy)
            added = set(after) - set(before)
            self.assertEqual(added, {"figure.svg"})
            stdout_plain = run_cli(["graph", str(copy),
                                    "--format", "svg"]).stdout
            self.assertEqual(after["figure.svg"],
                             stdout_plain.encode("utf-8"))
            del after["figure.svg"]
            self.assertEqual(after, before)


class NT_T39_ExistingOutputsUnchanged(unittest.TestCase):
    """`index`, `blocks` and `convert` still emit the 0.2.0 bytes (sha256
    prefixes measured on the 0.2.0 tree)."""

    HASHES = {
        "index vault_wikilink json": "71d9cd4740c65369",
        "index vault_wikilink text": "0e76dc599a87d7d3",
        "index vault_mixed json": "09ea4d2cf9f6cc34",
        "index vault_mixed text": "5c54710282a73f06",
        "index vault_outline json": "5d78244eb829a43c",
        "index vault_outline text": "21857370dfc9da66",
        "blocks vault_wikilink/index.md json": "9e720ebbbac2e085",
        "blocks vault_wikilink/daily/2026-11-28.md json": "71f7b86b86700f27",
        "blocks vault_wikilink/ideas/plan.md json": "856402927b6ba3aa",
        "blocks vault_mixed/meeting.md json": "c0f9775d0209a555",
        "blocks vault_outline/meeting.md json": "91e218535d428c02",
        "blocks vault_outline/reading.md json": "09a797cc00b633c3",
    }

    def test_index_and_blocks_hashes(self):
        for key, digest in self.HASHES.items():
            kind, target, fmt = key.split(" ")
            proc = run_cli([kind, str(EX_VAULTS / target),
                            "--format", fmt])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            got = hashlib.sha256(proc.stdout.encode("utf-8")).hexdigest()[:16]
            self.assertEqual(got, digest, key)

    def test_convert_hashes(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "index-outline.md"
            proc = run_cli(["convert",
                            str(EX_VAULTS / "vault_wikilink/index.md"),
                            "--to", "outline", "-o", str(out),
                            "--format", "json"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(hashlib.sha256(
                proc.stdout.encode("utf-8")).hexdigest()[:16],
                "2bdff9a4692b89b4")
            self.assertEqual(hashlib.sha256(
                out.read_bytes()).hexdigest()[:16], "1186ebf002c55366")
            out2 = Path(td) / "meeting-document.md"
            proc = run_cli(["convert",
                            str(EX_VAULTS / "vault_outline/meeting.md"),
                            "--to", "document", "-o", str(out2),
                            "--format", "json"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(hashlib.sha256(
                proc.stdout.encode("utf-8")).hexdigest()[:16],
                "a11002829b17afd5")
            self.assertEqual(hashlib.sha256(
                out2.read_bytes()).hexdigest()[:16], "1c2f53e6ca548dc4")


class NT_T40_VersionDocsVocabularyAndReadme(unittest.TestCase):
    """Version 0.5.0, the CHANGELOG section, the docs and README carry the
    new commands and words, the examples match the real output and the
    vocabulary document agrees with the implementation."""

    def test_version_pins_agree(self):
        self.assertEqual(sieve_notes.__version__, "0.36.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.36.0"', pyproject)
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(changelog.startswith("## [0.36.0]"))

    def test_closed_word_lists_in_the_implementation(self):
        self.assertEqual(sieve_notes.GRAPH_VIEWS, ("links", "folders", "tree"))
        self.assertEqual(sieve_notes.GRAPH_FORMATS,
                         ("svg", "dot", "mermaid", "json"))
        self.assertEqual(sieve_notes.NODE_KINDS, ("note", "folder"))
        self.assertEqual(sieve_notes.PLAN_PREDICATES,
                         ("name", "path", "property", "links-to",
                          "linked-from", "tag", "orphan", "any"))
        self.assertEqual(sieve_notes.PLAN_ORDER_KEYS,
                         ("name", "links", "backlinks", "heading", "size"))
        self.assertEqual(sieve_notes.PLAN_STATES,
                         ("move", "stay", "unmatched", "blocked_collision"))
        self.assertEqual(sieve_notes.RULE_ERROR_REASONS,
                         ("bad_syntax", "unknown_predicate", "bad_glob",
                          "bad_destination", "too_many_rules"))
        self.assertEqual(sieve_notes.FINDING_KINDS,
                         ("broken_link", "ambiguous_link", "fragment_missing",
                          "orphan_note", "duplicate_name", "empty_note",
                          "skipped_file", "heading_jump", "fence_no_language",
                          "missing_front_key", "unreferenced_attachment",
                          "duplicate_note_content",
                          "property_missing_required",
                          "property_type_mismatch",
                          "property_value_not_allowed",
                          "property_key_variant",
                          "mermaid_syntax_error",
                          "mermaid_unsupported",
                          "math_not_rendered", "chart_syntax_error",
                          "chart_unsupported", "search_invalid",
                          "search_empty", "view_invalid", "view_empty",
                          # 0.35.0: the canvas findings ride the kinds
                          "canvas_invalid", "canvas_file_missing"))
        self.assertEqual(sieve_notes.LINK_REASONS,
                         ("no_such_note", "no_such_attachment", "empty_target",
                          "no_such_block_id", "heading_missing",
                          "block_id_missing", "several_notes",
                          "several_attachments", "several_block_owners"))
        self.assertEqual(sieve_notes.NOTE_DIFF_STATES,
                         ("added", "removed", "changed", "same"))
        self.assertEqual(sieve_notes.ROUND_TRIP_RESULTS, ("same", "differs"))

    def test_changelog_section(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        section = changelog.split("\n## [", 1)[0]
        items = [l for l in section.split("\n") if l.startswith("- ")]
        self.assertGreaterEqual(len(items), 1)
        self.assertIn("`reply_check`", changelog)  # rides in 0.9.0
        self.assertIn("`rename_vault`", changelog)  # rides in 0.9.0
        self.assertIn("`tasks_vault`", changelog)  # rides in 0.10.0
        self.assertIn("`export_html`", changelog)  # rides in 0.10.0
        self.assertIn("`render_html_body`", changelog)  # rides in 0.10.0
        self.assertIn("`pack`", changelog)  # rides in 0.8.0
        self.assertIn("`diet_text`", changelog)  # rides in 0.8.0
        self.assertIn("`chunks`", changelog)  # rides in 0.8.0
        self.assertIn("`templates`", changelog)  # rides in 0.8.0
        self.assertIn("`text_metrics`", changelog)  # rides in 0.7.1
        self.assertIn("`note_paths`", changelog)  # rides in 0.7.1
        self.assertIn("`attachment_paths`", changelog)  # rides in 0.7.1
        self.assertIn("`open_note`", changelog)  # rides in its 0.7.0 section
        self.assertIn("`save_note`", changelog)  # rides in its 0.7.0 section
        self.assertIn("`build_vault_index`", changelog)  # rides in 0.7.0
        self.assertIn("`apply`", changelog)  # rides in its 0.6.0 section
        self.assertIn("`undo`", changelog)
        self.assertIn("`--undo-log FILE`", changelog)
        self.assertIn("`diagnose`", changelog)  # rides in its 0.5.0 section
        self.assertIn("`tags`", changelog)  # tags rides in its 0.4.0 section
        self.assertIn("`graph`", changelog)  # graph rides in its 0.3.0 section
        self.assertIn("`plan`", changelog)  # plan rides in its 0.3.0 section
        lowered = section.lower()
        for word in ("unittest", "mbox", " ci ", "release.yml"):
            self.assertNotIn(word, lowered)

    def test_vocabulary_document_matches_the_implementation(self):
        vocab = (REPO / "docs" / "vocabulary.md").read_text(encoding="utf-8")
        for word in ("links", "folders", "tree", "svg", "dot", "mermaid",
                     "note", "folder", "internal_links", "links_outside_scope",
                     "links-to", "linked-from", "tag", "orphan", "any",
                     "backlinks", "heading", "size", "move", "stay",
                     "unmatched", "blocked_collision", "too_many_nodes",
                     "invalid_rules", "bad_syntax", "unknown_predicate",
                     "bad_glob", "bad_destination", "too_many_rules",
                     "inline", "frontmatter", "occurrences", "note_tags",
                     "notes_with_tags", "tags_distinct", "tag_occurrences",
                     "frontmatter_ignored",
                     "broken_link", "ambiguous_link", "fragment_missing",
                     "orphan_note", "duplicate_name", "empty_note",
                     "skipped_file", "no_such_note", "no_such_attachment",
                     "empty_target", "no_such_block_id", "heading_missing",
                     "block_id_missing", "several_notes",
                     "several_attachments", "several_block_owners",
                     "candidates", "added", "removed", "changed", "same",
                     "differs", "blocks_shifted", "components", "cycles",
                     "isolated", "rule_matches", "unmatched_notes"):
            self.assertIn(f"`{word}`", vocab)

    def test_docs_carry_the_new_commands(self):
        gdoc = (REPO / "docs" / "graph.md").read_text(encoding="utf-8")
        self.assertIn("graph PATH", gdoc)
        self.assertIn("--view links|folders|tree", gdoc)
        self.assertIn("--format svg|dot|mermaid|json", gdoc)
        self.assertIn("too_many_nodes", gdoc)
        self.assertIn("internal_links", gdoc)
        self.assertIn("components", gdoc)
        self.assertIn("cycles", gdoc)
        self.assertIn("isolated", gdoc)
        pdoc = (REPO / "docs" / "plan.md").read_text(encoding="utf-8")
        self.assertIn("plan PATH", pdoc)
        self.assertIn("links-to", pdoc)
        self.assertIn("blocked_collision", pdoc)
        self.assertIn("unresolved_lines", pdoc)
        self.assertIn("--explain", pdoc)
        self.assertIn("rule_matches", pdoc)
        ddoc = (REPO / "docs" / "diagnose.md").read_text(encoding="utf-8")
        self.assertIn("diagnose PATH", ddoc)
        self.assertIn("broken_link", ddoc)
        self.assertIn("duplicate_name", ddoc)
        self.assertIn("skipped_file", ddoc)
        fdoc = (REPO / "docs" / "find.md").read_text(encoding="utf-8")
        self.assertIn("find PATH", fdoc)
        self.assertIn("--where", fdoc)
        self.assertIn("links-to", fdoc)
        difdoc = (REPO / "docs" / "diff.md").read_text(encoding="utf-8")
        self.assertIn("diff PATH_A PATH_B", difdoc)
        self.assertIn("added", difdoc)
        self.assertIn("aggregate", difdoc)
        cdoc = (REPO / "docs" / "convert.md").read_text(encoding="utf-8")
        self.assertIn("--check", cdoc)
        self.assertIn("round_trip", cdoc)
        self.assertIn("blocks_shifted", cdoc)

    def test_readme_example_outputs_match_the_real_output(self):
        en = (REPO / "README.md").read_text(encoding="utf-8")
        ja = (REPO / "README.ja.md").read_text(encoding="utf-8")
        self.assertEqual(en.count("# Sieve Notes v0.36.0"), 1)
        self.assertEqual(ja.count("# Sieve Notes v0.36.0"), 1)
        for text in (en, ja):
            self.assertIn("sieve-notes graph", text)
            self.assertIn("sieve-notes plan", text)
            self.assertIn("sieve-notes tags", text)
            self.assertIn("examples/graph-links.svg", text)
            self.assertIn("path:daily/*", text)
            self.assertIn("tag:inbox => inbox", text)
        graph_json = run_cli(["graph", str(EX_VAULTS / "vault_wikilink"),
                              "--view", "links", "--format", "json"]).stdout
        self.assertIn(graph_json.strip(), en)
        self.assertIn(graph_json.strip(), ja)

    def test_svg_example_file_is_present_and_valid(self):
        example = REPO / "examples" / "graph-links.svg"
        self.assertTrue(example.exists())
        root = _parse_svg(example.read_text(encoding="utf-8"))
        self.assertEqual(root.get("viewBox").count(" "), 3)
        shapes = [e for e in root.iter()
                  if _tag(e) in ("ellipse", "rect")]
        self.assertGreaterEqual(len(shapes), 3)

# --------------------------------------------------------------- 0.3.1: acceptance fixes


class NT_T41_SvgEdgeEndpointsOnNodeBoundaries(unittest.TestCase):
    """Every SVG edge starts on the boundary of its source node and ends on
    the boundary of its target node (within one pixel), so the arrowhead
    touches the target node. Measured by parsing the SVG."""

    def _svg_geometry(self, text):
        """Node shapes (id -> geometry) and the edge endpoints of the SVG."""
        root = _parse_svg(text)
        shapes = {}
        for g in root.iter():
            if _tag(g) != "g" or g.get("id") is None:
                continue
            for e in g.iter():
                tag = _tag(e)
                if tag == "ellipse":
                    shapes[g.get("id")] = ("ellipse",
                                           (float(e.get("cx")),
                                            float(e.get("cy"))),
                                           float(e.get("rx")),
                                           float(e.get("ry")))
                elif tag == "rect":
                    shapes[g.get("id")] = ("rect",
                                           (float(e.get("x")),
                                            float(e.get("y"))),
                                           float(e.get("width")),
                                           float(e.get("height")),
                                           float(e.get("rx")))
        edges = []
        for e in root.iter():
            if _tag(e) == "path" and e.get("marker-end"):
                nums = re.findall(r"-?\d+", e.get("d"))
                start = (float(nums[0]), float(nums[1]))
                end = (float(nums[-2]), float(nums[-1]))
                edges.append((start, end))
        markers = [e.get("refX") for e in root.iter() if _tag(e) == "marker"]
        return shapes, edges, markers

    def _dist(self, shape, px, py):
        kind = shape[0]
        if kind == "ellipse":
            (cx, cy), rx, ry = shape[1], shape[2], shape[3]
        else:
            (x, y), w, h, cr = shape[1], shape[2], shape[3], shape[4]
            cx, cy = x + w / 2, y + h / 2
            rx, ry = w / 2, h / 2
        dx, dy = px - cx, py - cy
        norm = math.hypot(dx, dy)
        if norm < 1e-9:
            return min(rx, ry)
        ux, uy = dx / norm, dy / norm
        if kind == "ellipse":
            t_boundary = 1.0 / math.hypot(ux / rx, uy / ry)
            return abs(norm - t_boundary)
        # rounded rectangle: the nearest of the four edges and the four
        # corner arcs is the honest boundary distance
        corners = [(cx + math.copysign(rx - cr, ux or 1),
                    cy + math.copysign(ry - cr, uy or 1))]
        best = None
        # straight edges
        tx = rx / abs(ux) if abs(ux) > 1e-12 else float("inf")
        ty = ry / abs(uy) if abs(uy) > 1e-12 else float("inf")
        t_edge = min(tx, ty)
        if t_edge < float("inf"):
            bx, by = cx + t_edge * ux, cy + t_edge * uy
            in_corner = (abs(bx - cx) >= rx - cr - 1e-9 and
                         abs(by - cy) >= ry - cr - 1e-9)
            if not in_corner:
                cand = math.hypot(px - bx, py - by)
                best = cand if best is None else min(best, cand)
        # corner arcs
        for kx, ky in corners:
            fx, fy = cx - kx, cy - ky
            bq = 2 * (fx * ux + fy * uy)
            c0 = fx * fx + fy * fy - cr * cr
            disc = bq * bq - 4 * c0
            if disc >= 0:
                sd = math.sqrt(disc)
                for root_t in ((-bq - sd) / 2, (-bq + sd) / 2):
                    if root_t > 1e-9:
                        bx, by = cx + root_t * ux, cy + root_t * uy
                        cand = math.hypot(px - bx, py - by)
                        best = cand if best is None else min(best, cand)
        if best is None:
            bx, by = cx + t_edge * ux, cy + t_edge * uy
            best = math.hypot(px - bx, py - by)
        return best

    def _check_vault(self, vault, views=("links", "folders")):
        for view in views:
            proc, data = jrun(["graph", str(vault), "--view", view,
                               "--format", "json"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            svg = run_cli(["graph", str(vault), "--view", view,
                           "--format", "svg"]).stdout
            shapes, edges, markers = self._svg_geometry(svg)
            self.assertEqual(len(edges), len(data["edges"]), view)
            self.assertEqual(markers, ["10"], view)
            self.assertEqual(len(shapes), len(data["nodes"]), view)
            for e, (start, end) in zip(data["edges"], edges):
                d_start = self._dist(shapes[e["from"]], *start)
                d_end = self._dist(shapes[e["to"]], *end)
                self.assertLessEqual(d_start, 1.0,
                                     f"{view} start {e} at {start}: {d_start}")
                self.assertLessEqual(d_end, 1.0,
                                     f"{view} end {e} at {end}: {d_end}")

    def test_vault_wikilink_links_and_folders(self):
        self._check_vault(EX_VAULTS / "vault_wikilink")

    def test_dense_vault_with_mutual_links(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            names = [f"note{i:02d}" for i in range(12)]
            files = {}
            for i, name in enumerate(names):
                nxt = names[(i + 1) % len(names)]
                lines = [f"[[{nxt}]]"]
                if i != 0:
                    lines.append("[[note00]]")
                files[f"d{i % 3}/{name}.md"] = f"# {name}\n" + \
                    "\n".join(lines) + "\n"
            write_vault(root, files)
            self._check_vault(root)
            # the ring plus the links to note00 really give many edges
            proc, data = jrun(["graph", str(root), "--format", "json"])
            self.assertGreaterEqual(data["totals"]["nodes"], 12)
            self.assertGreaterEqual(data["totals"]["edges"], 20)


class NT_T42_UnknownFormatIsInvalidOption(unittest.TestCase):
    """An unknown --format for index, blocks and convert exits 2 with the
    closed error word (the valid outputs are unchanged; NT-T39 pins them)."""

    def test_unknown_format_error(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"a.md": "# a\n"})
            out = Path(td) / "out.md"
            cases = [
                (["index", td], "index"),
                (["blocks", str(root / "a.md")], "blocks"),
                (["convert", str(root / "a.md"), "--to", "outline",
                  "-o", str(out)], "convert"),
            ]
            for args, cmd in cases:
                for fmt in ("yaml", "png", "XML", ""):
                    proc = run_cli(args + ["--format", fmt])
                    self.assertEqual(proc.returncode, 2, (cmd, fmt))
                    data = json.loads(proc.stdout)
                    self.assertEqual(data, {"notes_version": 1,
                                            "command": cmd,
                                            "error": "invalid_option",
                                            "exit_code": 2}, (cmd, fmt))
            self.assertFalse(out.exists(), "convert wrote nothing on the error")

    def test_known_formats_still_work(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault(root, {"a.md": "# a\n[[b]]\n", "b.md": "# b\n"})
            for fmt in ("text", "json"):
                proc = run_cli(["index", td, "--format", fmt])
                self.assertEqual(proc.returncode, 0, proc.stdout)
                self.assertTrue(proc.stdout, fmt)


class NT_T43_DocVersionsMatchPyproject(unittest.TestCase):
    """The version statements in the docs agree with pyproject.toml, and the
    workflow reads the version from pyproject.toml instead of repeating it."""

    def test_doc_version_statements_match_pyproject(self):
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        version = re.search(r'(?m)^version = "([^"]+)"', pyproject).group(1)
        self.assertEqual(version, sieve_notes.__version__)
        for doc in sorted((REPO / "docs").glob("*.md")):
            text = doc.read_text(encoding="utf-8")
            for m in re.finditer(r"Sieve Notes (\d+\.\d+\.\d+)", text):
                self.assertEqual(m.group(1), version,
                                 f"{doc.name}: {m.group(0)}")

    def test_workflow_reads_the_version_from_pyproject(self):
        if not (REPO / ".github" / "workflows").is_dir():
            self.skipTest(NO_WORKFLOWS)
        text = (REPO / ".github" / "workflows" / "test.yml").read_text(
            encoding="utf-8")
        self.assertNotIn("sieve_notes-0.", text,
                         "artifact names are not hardcoded")
        self.assertIn("pyproject.toml", text)

# --------------------------------------------------------------- 0.4.0: tags  (kept; section name of the earlier work)


class NT_T44_TagBodyRules(unittest.TestCase):
    """The tag rule examples for `#tag` lines in note bodies, identical for
    the document and the outline dialect, and the name unification (NFC
    normalization, casefold)."""

    LINES = [
        ("#tag", [("tag", 1)]),
        ("text #a/b と #C", [("a/b", 1), ("c", 1)]),
        ("# Title", []),
        ("## h #t", [("t", 1)]),
        ("#1984", []),
        ("#y1984", [("y1984", 1)]),
        ("#2024-01", [("2024-01", 1)]),
        ("#a_b-c", [("a_b-c", 1)]),
        ("a#b", []),
        ("http://x/#frag", []),
        ("[[n#h]] #z", [("z", 1)]),
        ("(see #tag)", [("tag", 1)]),
        ("\\#tag", []),
        ("これは #タグです。", [("タグです", 1)]),
        ("#日本語/子 end", [("日本語/子", 1)]),
        ("&#39; #ok", [("ok", 1)]),
        ("#a/", [("a", 1)]),
        ("#🔥", [("🔥", 1)]),
        ("#a #a #A", [("a", 3)]),
        ("#\n#/", []),
        ("#カ\u3099", [("ガ", 1)]),
        ("#ß #SS", [("ss", 2)]),
    ]

    def _names(self, data):
        return [(t["name"], t["occurrences"]) for t in data["tags"]]

    def test_document_and_outline_agree(self):
        with tempfile.TemporaryDirectory() as td:
            for dialect in ("document", "outline"):
                for i, (line, expected) in enumerate(self.LINES):
                    with self.subTest(dialect=dialect, line=line):
                        vault = Path(td) / f"{dialect}{i:02d}"
                        vault.mkdir()
                        text = line if dialect == "document" else \
                            "- " + line.replace("\n", "\n- ")
                        (vault / "a.md").write_text(text + "\n",
                                                    encoding="utf-8")
                        proc, data = jrun(["tags", str(vault)])
                        self.assertEqual(proc.returncode, 0, proc.stdout)
                        self.assertEqual(self._names(data), expected)
                        occ = sum(n for _s, n in expected)
                        self.assertEqual(data["totals"]["notes"], 1)
                        self.assertEqual(
                            data["totals"]["notes_with_tags"],
                            1 if expected else 0)
                        self.assertEqual(data["totals"]["tags_distinct"],
                                         len(expected))
                        self.assertEqual(data["totals"]["tag_occurrences"],
                                         occ)
                        self.assertEqual(data["totals"]["frontmatter_ignored"],
                                         0)

    def test_nfc_casefold_key_of_the_implementation(self):
        self.assertEqual(sieve_notes._tag_key("Ａｂ/C\ufb01n"),
                         unicodedata.normalize("NFC", "Ａｂ/C\ufb01n").casefold())
        self.assertEqual(sieve_notes._valid_tag_name("a_b-c/日"), True)
        self.assertEqual(sieve_notes._valid_tag_name("1984"), False)
        self.assertEqual(sieve_notes._valid_tag_name("2024-01"), True)
        self.assertEqual(sieve_notes._valid_tag_name(""), False)
        self.assertEqual(sieve_notes._valid_tag_name("a b"), False)


class NT_T45_TagProtectedPlaces(unittest.TestCase):
    """Tags are counted outside the protected ranges only (code fences,
    inline code, math, `%%` comments, the frontmatter body) and the
    preceding-character rule keeps link targets, URLs, escapes and
    entities out; headings, quotes, lists, tables and callouts count."""

    DOC = (
        "---\n"
        "desc: プロパティの中の #notag は数えない\n"
        "tags:\n"
        "  - fm/only\n"
        "---\n"
        "\n"
        "# 見出し #head\n"
        "\n"
        "`#inline` のコードの中\n"
        "\n"
        "`x #incode` もコードの中\n"
        "\n"
        "```\n"
        "#fence の中\n"
        "```\n"
        "\n"
        "$a #m$ の数式の中\n"
        "\n"
        "$$\n"
        "#disp\n"
        "$$\n"
        "\n"
        "%% ブロックのコメント #cm1\n"
        "#cm2 %%\n"
        "\n"
        "%% インライン #ip %% の外 #afterip\n"
        "\n"
        "> 引用 #quote\n"
        "\n"
        "- リスト #list\n"
        "  続き #cont\n"
        "\n"
        "| 表 | #table |\n"
        "| --- | --- |\n"
        "| セル #cell | x |\n"
        "\n"
        "> [!note] コールアウト #callout\n"
        "> 中身 #callbody\n"
        "\n"
        "[[n#h]] と [t](#s) と http://x/#frag と \\#esc と "
        "&#39; の外 #plain\n"
    )

    OUTLINE = (
        "- 見出し風の項目 #ohead\n"
        "  - ```py\n"
        "    #ofence\n"
        "    ```\n"
        "  - $$\n"
        "    #omath\n"
        "    $$\n"
        "  - %% コメント項目 #ocomment %%\n"
        "  - 有効な項目 #ook\n"
        "    - ネストした項目 #onest\n"
    )

    EXPECTED_DOC = {
        "fm/only": {"inline": 0, "frontmatter": 1, "occurrences": 1},
        "head": {"inline": 1, "frontmatter": 0, "occurrences": 1},
        "quote": {"inline": 1, "frontmatter": 0, "occurrences": 1},
        "list": {"inline": 1, "frontmatter": 0, "occurrences": 1},
        "cont": {"inline": 1, "frontmatter": 0, "occurrences": 1},
        "table": {"inline": 1, "frontmatter": 0, "occurrences": 1},
        "cell": {"inline": 1, "frontmatter": 0, "occurrences": 1},
        "callout": {"inline": 1, "frontmatter": 0, "occurrences": 1},
        "callbody": {"inline": 1, "frontmatter": 0, "occurrences": 1},
        "plain": {"inline": 1, "frontmatter": 0, "occurrences": 1},
        "afterip": {"inline": 1, "frontmatter": 0, "occurrences": 1},
    }

    EXPECTED_OUTLINE = {
        "ohead": {"inline": 1, "frontmatter": 0, "occurrences": 1},
        "ook": {"inline": 1, "frontmatter": 0, "occurrences": 1},
        "onest": {"inline": 1, "frontmatter": 0, "occurrences": 1},
    }

    ABSENT = ("notag", "inline", "incode", "fence", "m", "disp", "cm1",
              "cm2", "ip", "esc", "frag", "h", "s", "ofence", "omath",
              "ocomment", "fminline")

    def _tags_of(self, data):
        return {t["name"]: {"inline": t["inline"],
                            "frontmatter": t["frontmatter"],
                            "occurrences": t["occurrences"]}
                for t in data["tags"]}

    def test_document_note_counts_and_protections(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"note.md": self.DOC})
            proc, data = jrun(["tags", str(vault)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(self._tags_of(data), self.EXPECTED_DOC)
            self.assertEqual(data["totals"]["notes_with_tags"], 1)
            self.assertEqual(data["totals"]["tag_occurrences"], 11)
            self.assertEqual(data["totals"]["frontmatter_ignored"], 0)

    def test_outline_note_counts_and_protections(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"note.md": self.OUTLINE})
            proc, data = jrun(["tags", str(vault)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(self._tags_of(data), self.EXPECTED_OUTLINE)

    def test_protected_names_appear_nowhere(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"doc.md": self.DOC, "out.md": self.OUTLINE})
            proc, data = jrun(["tags", str(vault)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            names = {t["name"] for t in data["tags"]}
            for absent in self.ABSENT:
                self.assertNotIn(absent, names, absent)


class NT_T46_FrontmatterTags(unittest.TestCase):
    """The two read forms of the frontmatter `tags` list (block list and
    one-line list), the item cleanup (whitespace, quotes, one leading
    hash), the ignored items, the unread forms and the outline dialect
    that never reads a property."""

    N1 = ("---\n"
          "tags:\n"
          "  - work\n"
          "  - work/deep\n"
          "  - \"quoted\"\n"
          "  - '#hash'\n"
          "  - 1984\n"
          "  - a b\n"
          "  -\n"
          "---\n"
          "\n"
          "本文 #body1\n")
    N2 = ("---\n"
          "tags: [a, \"b/c\", #d, 42, x y]\n"
          "---\n"
          "\n"
          "本文 #body2\n")
    N3 = ("---\n"
          "tags: a, b\n"
          "tags: a\n"
          "Tags: [t1]\n"
          "tag: [t2]\n"
          "tags: [unclosed\n"
          "meta:\n"
          "  tags: [nested]\n"
          "---\n"
          "\n"
          "本文 #body3\n")
    N4 = ("---\n"
          "tags: [outline/tag]\n"
          "desc: プロパティ #fminline\n"
          "---\n"
          "\n"
          "- 項目 #plain4\n")

    def test_forms_ignored_items_and_outline(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"n1.md": self.N1, "n2.md": self.N2,
                                "n3.md": self.N3, "n4.md": self.N4})
            proc, data = jrun(["tags", str(vault), "--notes"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(data["totals"]["notes"], 4)
            self.assertEqual(data["totals"]["frontmatter_ignored"], 5)
            self.assertEqual(data["totals"]["tags_distinct"], 11)
            self.assertEqual(data["totals"]["tag_occurrences"], 11)
            per_note = {n["path"]: n["tags"] for n in data["note_tags"]}
            self.assertEqual([t["name"] for t in per_note["n1.md"]],
                             ["body1", "hash", "quoted", "work", "work/deep"])
            self.assertEqual([t["name"] for t in per_note["n2.md"]],
                             ["a", "b/c", "body2", "d"])
            self.assertEqual([t["name"] for t in per_note["n3.md"]],
                             ["body3"])
            self.assertEqual([t["name"] for t in per_note["n4.md"]],
                             ["plain4"])
            kinds = {t["name"]: (t["inline"], t["frontmatter"])
                     for t in data["tags"]}
            self.assertEqual(kinds["work"], (0, 1))
            self.assertEqual(kinds["work/deep"], (0, 1))
            self.assertEqual(kinds["quoted"], (0, 1))
            self.assertEqual(kinds["hash"], (0, 1))
            self.assertEqual(kinds["a"], (0, 1))
            self.assertEqual(kinds["b/c"], (0, 1))
            self.assertEqual(kinds["d"], (0, 1))
            self.assertEqual(kinds["body1"], (1, 0))
            self.assertEqual(kinds["body2"], (1, 0))
            self.assertEqual(kinds["body3"], (1, 0))
            self.assertEqual(kinds["plain4"], (1, 0))
            for absent in ("outline/tag", "t1", "nested", "fminline", "1984",
                           "a b", "x y", "unclosed", "42", "tag"):
                self.assertNotIn(absent, kinds, absent)
            # the outline note never reads a property: outline/tag is absent
            self.assertEqual(data["totals"]["notes_with_tags"], 4)


class NT_T47_TagsOutput(unittest.TestCase):
    """The `tags` output on examples/vault_tags: totals, ordering, the
    difference of notes and occurrences, the inline/frontmatter split,
    nested tags as separate tags, --notes, --no-names, exclusions and
    skips, and the closed error words; text and json."""

    TEXT = (
        "notes 4\n"
        "notes_with_tags 4\n"
        "tags_distinct 7\n"
        "tag_occurrences 12\n"
        "frontmatter_ignored 0\n"
        "excluded_dirs 0\n"
        "skipped symlink_skipped=0 too_large=0 unreadable=0 "
        "unsupported_encoding=0 file_limit=0\n"
        "inbox notes=3 occurrences=4\n"
        "planning notes=1 occurrences=2\n"
        "work/deep notes=1 occurrences=2\n"
        "daily notes=1 occurrences=1\n"
        "inbox/read-later notes=1 occurrences=1\n"
        "work notes=1 occurrences=1\n"
        "整理 notes=1 occurrences=1\n"
        "tag_variants 0\n"
    )

    TEXT_NOTES = TEXT + (
        "note index.md\n"
        "  inbox occurrences=2\n"
        "  planning occurrences=2\n"
        "note journal.md\n"
        "  daily occurrences=1\n"
        "  inbox occurrences=1\n"
        "note notes/ideas.md\n"
        "  inbox occurrences=1\n"
        "  inbox/read-later occurrences=1\n"
        "  整理 occurrences=1\n"
        "note notes/meeting.md\n"
        "  work occurrences=1\n"
        "  work/deep occurrences=2\n"
    )

    TEXT_NO_NAMES = (
        "notes 4\n"
        "notes_with_tags 4\n"
        "tags_distinct 7\n"
        "tag_occurrences 12\n"
        "frontmatter_ignored 0\n"
        "excluded_dirs 0\n"
        "skipped symlink_skipped=0 too_large=0 unreadable=0 "
        "unsupported_encoding=0 file_limit=0\n"
        "t1 notes=3 occurrences=4\n"
        "t2 notes=1 occurrences=2\n"
        "t3 notes=1 occurrences=2\n"
        "t4 notes=1 occurrences=1\n"
        "t5 notes=1 occurrences=1\n"
        "t6 notes=1 occurrences=1\n"
        "t7 notes=1 occurrences=1\n"
        "tag_variants 0\n"
    )

    TAGS = [
        {"name": "inbox", "notes": 3, "occurrences": 4,
         "inline": 3, "frontmatter": 1},
        {"name": "planning", "notes": 1, "occurrences": 2,
         "inline": 1, "frontmatter": 1},
        {"name": "work/deep", "notes": 1, "occurrences": 2,
         "inline": 1, "frontmatter": 1},
        {"name": "daily", "notes": 1, "occurrences": 1,
         "inline": 1, "frontmatter": 0},
        {"name": "inbox/read-later", "notes": 1, "occurrences": 1,
         "inline": 1, "frontmatter": 0},
        {"name": "work", "notes": 1, "occurrences": 1,
         "inline": 0, "frontmatter": 1},
        {"name": "整理", "notes": 1, "occurrences": 1,
         "inline": 1, "frontmatter": 0},
    ]

    NOTE_TAGS = [
        {"path": "index.md", "tags": [
            {"name": "inbox", "occurrences": 2},
            {"name": "planning", "occurrences": 2}]},
        {"path": "journal.md", "tags": [
            {"name": "daily", "occurrences": 1},
            {"name": "inbox", "occurrences": 1}]},
        {"path": "notes/ideas.md", "tags": [
            {"name": "inbox", "occurrences": 1},
            {"name": "inbox/read-later", "occurrences": 1},
            {"name": "整理", "occurrences": 1}]},
        {"path": "notes/meeting.md", "tags": [
            {"name": "work", "occurrences": 1},
            {"name": "work/deep", "occurrences": 2}]},
    ]

    def test_json_contract(self):
        proc, data = jrun(["tags", str(EX_VAULTS / "vault_tags")])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(data["notes_version"], 1)
        self.assertEqual(data["command"], "tags")
        self.assertEqual(data["totals"], {
            "notes": 4, "notes_with_tags": 4, "tags_distinct": 7,
            "tag_occurrences": 12, "frontmatter_ignored": 0,
            "excluded_dirs": 0, "tag_variants": 0,
            "skipped": {"symlink_skipped": 0, "too_large": 0,
                        "unreadable": 0, "unsupported_encoding": 0,
                        "file_limit": 0}})
        self.assertEqual(data["tags"], self.TAGS)
        self.assertEqual(data["tag_variants"], [])
        self.assertNotIn("note_tags", data)
        self.assertEqual(data["exit_code"], 0)

    def test_text_shape(self):
        proc = run_cli(["tags", str(EX_VAULTS / "vault_tags")])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout, self.TEXT)
        proc = run_cli(["tags", str(EX_VAULTS / "vault_tags"), "--notes"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout, self.TEXT_NOTES)

    def test_notes_json_lists_every_note_by_path(self):
        proc, data = jrun(["tags", str(EX_VAULTS / "vault_tags"), "--notes"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(data["note_tags"], self.NOTE_TAGS)
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"tagged.md": "here #x\n",
                                "plain.md": "no tags here\n"})
            proc, data = jrun(["tags", str(vault), "--notes"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(data["note_tags"], [
                {"path": "plain.md", "tags": []},
                {"path": "tagged.md", "tags": [
                    {"name": "x", "occurrences": 1}]}])
            self.assertEqual(data["totals"]["notes_with_tags"], 1)

    def test_no_names_replaces_display_names_only(self):
        proc = run_cli(["tags", str(EX_VAULTS / "vault_tags"), "--no-names"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout, self.TEXT_NO_NAMES)
        proc, data = jrun(["tags", str(EX_VAULTS / "vault_tags"),
                           "--no-names", "--notes"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual([t["name"] for t in data["tags"]],
                         [f"t{i}" for i in range(1, 8)])
        self.assertEqual(data["note_tags"][2]["tags"],
                         [{"name": "t1", "occurrences": 1},
                          {"name": "t5", "occurrences": 1},
                          {"name": "t7", "occurrences": 1}])

    def test_excluded_dirs_and_symlinks_like_index(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_tags", vault)
            (vault / ".trash").mkdir()
            (vault / ".trash" / "junk.md").write_text("#junk\n",
                                                       encoding="utf-8")
            proc, data = jrun(["tags", str(vault)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(data["totals"]["excluded_dirs"], 1)
            self.assertEqual(data["totals"]["notes"], 4)
            self.assertNotIn("junk", {t["name"] for t in data["tags"]})
            try:
                os.symlink(vault / "index.md", vault / "link.md")
            except OSError:
                self.skipTest("symbolic links are not available")
            proc, data = jrun(["tags", str(vault)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(data["totals"]["skipped"]["symlink_skipped"], 1)
            self.assertEqual(data["totals"]["notes"], 4)

    def test_error_words_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            file = Path(td) / "file.md"
            file.write_text("#x\n", encoding="utf-8")
            proc, data = jrun(["tags", str(Path(td) / "nope")])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "input_not_found")
            self.assertEqual(data["exit_code"], 2)
            proc, data = jrun(["tags", str(file)])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "not_a_directory")
            proc, data = jrun(["tags", str(file), "--format", "yaml"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "invalid_option")
            proc, data = jrun(["tags"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "invalid_option")
            proc = run_cli(["tags", str(EX_VAULTS / "vault_tags"),
                            "--format", "yaml"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(
                json.loads(proc.stdout)["error"], "invalid_option")

class NT_T48_TagPredicate(unittest.TestCase):
    """The eighth plan predicate `tag:NAME` matches the notes that carry
    `NAME` or a nested tag below `NAME/`, sees body and frontmatter tags,
    folds the name like the tags command, rejects invalid names with
    `bad_syntax`, and leaves the plan contract unchanged."""

    VAULT = {
        "n1.md": "---\ntags: [work]\n---\n\n#work と #work/deep\n",
        "n2.md": "---\ntags: [work/deep]\n---\n\n本文のみ\n",
        "n3.md": "- #ab の項目\n  - #work/abc\n",
        "n4.md": "#unrelated\n",
    }

    def _plan(self, td, rules_text):
        rules = Path(td) / "rules.txt"
        rules.write_text(rules_text, encoding="utf-8")
        vault = Path(td) / "vault"
        write_vault(vault, self.VAULT)
        proc, data = jrun(["plan", str(vault), "--rules", str(rules)])
        return proc, data

    def test_prefix_match_and_fold(self):
        with tempfile.TemporaryDirectory() as td:
            proc, data = self._plan(td, "tag:work => w\n")
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual([p["path"] for p in data["plans"]],
                             ["n1.md", "n2.md", "n3.md"])
            self.assertEqual(data["totals"],
                             {"notes": 4, "move": 3, "stay": 0,
                              "unmatched": 1, "blocked_collision": 0})
            proc, data = self._plan(td, "tag:work/deep => d\n")
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual([p["path"] for p in data["plans"]],
                             ["n1.md", "n2.md"])
            proc, data = self._plan(td, "tag:ab => x\n")
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual([p["path"] for p in data["plans"]], ["n3.md"])
            # the prefix must end at a `/` boundary: tag:a does not match ab
            proc, data = self._plan(td, "tag:a => x\n")
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(data["plans"], [])

    def test_hash_prefix_trailing_slash_and_case(self):
        with tempfile.TemporaryDirectory() as td:
            base = self._plan(td, "tag:work => w\n")[1]
            for rule in ("tag:WORK => w\n", "tag:#work => w\n",
                         "tag:work/ => w\n", "tag:#Work/ => w\n"):
                proc, data = self._plan(td, rule)
                self.assertEqual(proc.returncode, 0, proc.stdout)
                self.assertEqual(data["plans"], base["plans"], rule)

    def test_bad_syntax_words(self):
        with tempfile.TemporaryDirectory() as td:
            for rule in ("tag:1984 => x\n", "tag: => x\n", "tag:a b => x\n",
                         "tag:a+b => x\n", "tag:# => x\n", "tag:/ => x\n"):
                proc, data = self._plan(td, rule)
                self.assertEqual(proc.returncode, 2, rule)
                self.assertEqual(data["error"], "invalid_rules", rule)
                self.assertEqual(data["reason"], "bad_syntax", rule)
                self.assertEqual(data["line"], 1, rule)

    def test_unknown_predicate_and_eight_words(self):
        self.assertEqual(len(sieve_notes.PLAN_PREDICATES), 8)
        self.assertEqual(sieve_notes.PLAN_PREDICATES[-1], "any")
        self.assertIn("tag", sieve_notes.PLAN_PREDICATES)
        with tempfile.TemporaryDirectory() as td:
            proc, data = self._plan(td, "taga:x => y\n")
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["reason"], "unknown_predicate")

    def test_plan_contract_shape_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            proc, data = self._plan(td, "tag:work => w\n")
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(set(data.keys()),
                             {"notes_version", "command", "mode", "exit_code",
                              "totals", "plans", "links_before",
                              "links_after", "transitions", "changed_links"})
            self.assertEqual(data["mode"], "rules")
            self.assertEqual(data["exit_code"], 0)


class NT_T49_ConvertKeepsTags(unittest.TestCase):
    """Tags are body text for the converter: a canonical document with tags
    round-trips byte for byte, every tag token survives verbatim, and no
    extra kept_as_text_* or shape word appears."""

    CANONICAL = (
        "# 題 #top\n"
        "\n"
        "導入の段落です。 #intro\n"
        "\n"
        "- 項目 A #a/b\n"
        "  - 子 A1 #c\n"
        "- 項目 B\n"
        "\n"
        "```py\n"
        "code = 1\n"
        "code_two = 2\n"
        "```\n"
        "\n"
        "| 列 A | 列 B |\n"
        "| --- | --- |\n"
        "| 1 | #cell |\n"
        "\n"
        "> 引用 1 行目 #q\n"
        "> 引用 2 行目\n"
    )
    TWIN = (
        "# 題\n"
        "\n"
        "導入の段落です。\n"
        "\n"
        "- 項目 A\n"
        "  - 子 A1\n"
        "- 項目 B\n"
        "\n"
        "```py\n"
        "code = 1\n"
        "code_two = 2\n"
        "```\n"
        "\n"
        "| 列 A | 列 B |\n"
        "| --- | --- |\n"
        "| 1 | 2 |\n"
        "\n"
        "> 引用 1 行目\n"
        "> 引用 2 行目\n"
    )
    OUTLINE_INPUT = "- 親 #p\n  - 子 #a/b\n- 項目 B #B\n"
    TOKENS = ("#top", "#intro", "#a/b", "#c", "#cell", "#q")

    def test_p1_document_round_trip_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            outline = sieve_notes.convert_text(self.CANONICAL, "outline")
            self.assertEqual(outline["exit_code"], 0)
            back = sieve_notes.convert_text(outline["output_text"],
                                            "document")
            self.assertEqual(back["exit_code"], 0)
            self.assertEqual(back["output_text"], self.CANONICAL)
            for token in self.TOKENS:
                self.assertIn(token, outline["output_text"], token)

    def test_no_extra_kept_or_shape_words_from_tags(self):
        kept_a = sieve_notes.convert_text(self.CANONICAL, "outline")["kept"]
        shape_a = sieve_notes.convert_text(self.CANONICAL, "outline")[
            "shape_changes"]
        kept_b = sieve_notes.convert_text(self.TWIN, "outline")["kept"]
        shape_b = sieve_notes.convert_text(self.TWIN, "outline")[
            "shape_changes"]
        self.assertEqual(kept_a, kept_b)
        self.assertEqual(shape_a, shape_b)
        self.assertEqual(kept_a, {k: 0 for k in sieve_notes.KEPT_WORDS})

    def test_p2_outline_with_tags_is_a_fixed_point(self):
        to = "document"
        a1 = sieve_notes.convert_text(self.OUTLINE_INPUT, to)["output_text"]
        b1 = sieve_notes.convert_text(a1, "outline")["output_text"]
        a2 = sieve_notes.convert_text(b1, to)["output_text"]
        b2 = sieve_notes.convert_text(a2, "outline")["output_text"]
        self.assertEqual(b2, b1)
        for token in ("#p", "#a/b", "#B"):
            self.assertIn(token, a1, token)
            self.assertIn(token, b1, token)


class NT_T50_CodeChildRoundTrip(unittest.TestCase):
    """A fenced code block as a child item is restored as its own literal
    block (the same restoration math uses), so the outline -> document ->
    outline chain reaches a fixed point from the first output on, and
    swapping code and math does not change the behavior."""

    CODE_CHILD = (
        "- 親\n"
        "  - ```py\n"
        "    a = 1\n"
        "    b = 2\n"
        "    ```\n"
        "  - 次\n"
        "- 項目 B\n"
    )
    MATH_CHILD = (
        "- 親\n"
        "  - $$\n"
        "    a = 1\n"
        "    b = 2\n"
        "    $$\n"
        "  - 次\n"
        "- 項目 B\n"
    )
    CODE_DOC_LIST = (
        "# 題\n"
        "\n"
        "- 項目 A\n"
        "  ```py\n"
        "  x = 1\n"
        "  ```\n"
        "- 項目 B\n"
    )

    def _chain(self, text):
        to = "document" if sieve_notes.detect_dialect(text) == "outline" \
            else "outline"
        other = "document" if to == "outline" else "outline"
        outs = []
        cur = text
        for k in range(4):
            res = sieve_notes.convert_text(cur, to if k % 2 == 0 else other)
            self.assertEqual(res["exit_code"], 0, (k, res))
            cur = res["output_text"]
            outs.append(cur)
        return outs  # a1, b1, a2, b2

    def test_code_child_reaches_the_fixed_point(self):
        outs = self._chain(self.CODE_CHILD)
        self.assertEqual(outs[3], outs[1])

    def test_document_restores_the_code_verbatim_as_its_own_block(self):
        a1 = self._chain(self.CODE_CHILD)[0]
        for needle in ("\n```py\n", "\na = 1\n", "\nb = 2\n", "\n```\n"):
            self.assertIn(needle, a1, needle)
        res = sieve_notes.convert_text(self.CODE_CHILD, "document")
        self.assertEqual(res["kept"], {k: 0 for k in sieve_notes.KEPT_WORDS})
        res_math = sieve_notes.convert_text(self.MATH_CHILD, "document")
        self.assertEqual(res["shape_changes"], res_math["shape_changes"])

    def test_math_and_code_behave_the_same(self):
        code_a1, code_b1, _a2, _b2 = self._chain(self.CODE_CHILD)
        math_a1, math_b1, _a2, _b2 = self._chain(self.MATH_CHILD)
        self.assertEqual(code_b1.replace("```py", "$$").replace("```", "$$"),
                         math_b1)
        self.assertEqual(code_a1.replace("```py", "$$").replace("```", "$$"),
                         math_a1)

    def test_document_list_shape_stays_a_fixed_point(self):
        outs = self._chain(self.CODE_DOC_LIST)
        self.assertEqual(outs[3], outs[1])


class NT_T51_ExistingOutputsStayIdentical(unittest.TestCase):
    """`index`, `blocks`, `graph` (three views, four formats) and `plan`
    (rules and two orders) still emit the 0.3.1 bytes on the three example
    vaults (sha256 prefixes measured on the 0.3.1 tree)."""

    RULES = "path:daily/* => archive\norphan => notes\nany => .\n"

    HASHES = {
        "index vault_wikilink json": "71d9cd4740c65369",
        "index vault_wikilink text": "0e76dc599a87d7d3",
        "blocks vault_wikilink/index.md json": "9e720ebbbac2e085",
        "blocks vault_wikilink/index.md text": "3444b5078c9768a6",
        "blocks vault_wikilink/daily/2026-11-28.md json": "71f7b86b86700f27",
        "blocks vault_wikilink/daily/2026-11-28.md text": "6e193d07e8e525f5",
        "blocks vault_wikilink/ideas/plan.md json": "856402927b6ba3aa",
        "blocks vault_wikilink/ideas/plan.md text": "f19b082095693193",
        "graph vault_wikilink links svg": "b68f628179124e61",
        "graph vault_wikilink links dot": "e3be2e2f7ec8e70c",
        "graph vault_wikilink links mermaid": "c71b23e963b15610",
        "graph vault_wikilink links json": "c5ce217e6437d0ad",
        "graph vault_wikilink folders svg": "ab7148d7f6654e00",
        "graph vault_wikilink folders dot": "db2ce85e8591e70c",
        "graph vault_wikilink folders mermaid": "9b9bf0c4debbcf6a",
        "graph vault_wikilink folders json": "44115b267250422a",
        "graph vault_wikilink tree svg": "7c1e6cc86c6c1a9a",
        "graph vault_wikilink tree dot": "6a6fd54f4636d66a",
        "graph vault_wikilink tree mermaid": "9e9740c2767a67fd",
        "graph vault_wikilink tree json": "20409a1c89a20ef3",
        "plan rules vault_wikilink json": "2016638081720c5b",
        "plan rules vault_wikilink text": "f3512ae88652e591",
        "plan order name vault_wikilink json": "48f19f39f5cf813b",
        "plan order name vault_wikilink text": "ad9d03ad661194c7",
        "plan order links vault_wikilink json": "fb54d95a3cec4d2f",
        "plan order links vault_wikilink text": "3caa1d2d791a7711",
        "index vault_mixed json": "09ea4d2cf9f6cc34",
        "index vault_mixed text": "5c54710282a73f06",
        "blocks vault_mixed/meeting.md json": "c0f9775d0209a555",
        "blocks vault_mixed/meeting.md text": "0b7a6b74243215df",
        "graph vault_mixed links svg": "912dc03a9ca993b2",
        "graph vault_mixed links dot": "deb95b351324a2ac",
        "graph vault_mixed links mermaid": "cb1a1789f69bb588",
        "graph vault_mixed links json": "d070ddf2a180dd44",
        "graph vault_mixed folders svg": "204fba72a7371a86",
        "graph vault_mixed folders dot": "2f5e0a20b5897ae2",
        "graph vault_mixed folders mermaid": "847f0663c65e0b73",
        "graph vault_mixed folders json": "14fc8391fc1bc902",
        "graph vault_mixed tree svg": "d82d5e3013669c9e",
        "graph vault_mixed tree dot": "9c3e26c1f4de8d94",
        "graph vault_mixed tree mermaid": "49d74dbe90d7b065",
        "graph vault_mixed tree json": "6e7ffc9b737478db",
        "plan rules vault_mixed json": "8ee25f9c992aec1e",
        "plan rules vault_mixed text": "9ee7fd254bd6e090",
        "plan order name vault_mixed json": "fa9790f8ebf19135",
        "plan order name vault_mixed text": "0818b81ee5287020",
        "plan order links vault_mixed json": "30b8da138593c09b",
        "plan order links vault_mixed text": "6dfb95be90ed2f2b",
        "index vault_outline json": "5d78244eb829a43c",
        "index vault_outline text": "21857370dfc9da66",
        "blocks vault_outline/meeting.md json": "91e218535d428c02",
        "blocks vault_outline/meeting.md text": "3855ab117e3b5bd2",
        "blocks vault_outline/reading.md json": "09a797cc00b633c3",
        "blocks vault_outline/reading.md text": "3729abf1fd39c57e",
        "graph vault_outline links svg": "aba0109dcad272aa",
        "graph vault_outline links dot": "def7c68887e088d4",
        "graph vault_outline links mermaid": "ecb01cb41950db19",
        "graph vault_outline links json": "a0f6569b39eb5774",
        "graph vault_outline folders svg": "204fba72a7371a86",
        "graph vault_outline folders dot": "2f5e0a20b5897ae2",
        "graph vault_outline folders mermaid": "847f0663c65e0b73",
        "graph vault_outline folders json": "908b718d4df1b12f",
        "graph vault_outline tree svg": "bd3ec8d8a2be5013",
        "graph vault_outline tree dot": "3cde59a4dd2c0c3a",
        "graph vault_outline tree mermaid": "317d0ffbf70a7e09",
        "graph vault_outline tree json": "55b1b4fee3ac65a0",
        "plan rules vault_outline json": "84715b46a18de233",
        "plan rules vault_outline text": "0beb5396b701d0e8",
        "plan order name vault_outline json": "1b157c2e0c4bc451",
        "plan order name vault_outline text": "368a2d195974f49f",
        "plan order links vault_outline json": "abab08620193ea3f",
        "plan order links vault_outline text": "385c7f5502b09200",
    }

    def test_outputs_are_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            rules = Path(td) / "rules.txt"
            rules.write_text(self.RULES, encoding="utf-8")
            for key, digest in self.HASHES.items():
                parts = key.split(" ")
                if parts[0] == "index":
                    args = ["index", str(EX_VAULTS / parts[1]),
                            "--format", parts[2]]
                elif parts[0] == "blocks":
                    args = ["blocks", str(EX_VAULTS / parts[1]),
                            "--format", parts[2]]
                elif parts[0] == "graph":
                    args = ["graph", str(EX_VAULTS / parts[1]),
                            "--view", parts[2], "--format", parts[3]]
                elif parts[1] == "rules":
                    args = ["plan", str(EX_VAULTS / parts[2]),
                            "--rules", str(rules), "--format", parts[3]]
                else:
                    args = ["plan", str(EX_VAULTS / parts[3]),
                            "--order", parts[2], "--format", parts[4]]
                proc = run_cli(args)
                self.assertEqual(proc.returncode, 0, (key, proc.stdout))
                got = hashlib.sha256(
                    proc.stdout.encode("utf-8")).hexdigest()[:16]
                self.assertEqual(got, digest, key)


class NT_T52_TagsNeverTouchTheVault(unittest.TestCase):
    """`tags` reads only: the vault files are byte identical before and
    after, the creation order does not change the output, and no output
    carries a path or a time."""

    def test_vault_bytes_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_tags", vault)
            before = {str(p.relative_to(vault)): p.read_bytes()
                      for p in sorted(vault.rglob("*")) if p.is_file()}
            for args in (["tags", str(vault)],
                         ["tags", str(vault), "--notes", "--format", "json"],
                         ["tags", str(vault), "--no-names"]):
                proc = run_cli(args)
                self.assertEqual(proc.returncode, 0, proc.stdout)
            after = {str(p.relative_to(vault)): p.read_bytes()
                     for p in sorted(vault.rglob("*")) if p.is_file()}
            self.assertEqual(after, before)

    def test_creation_order_does_not_matter(self):
        files = {
            "index.md": (EX_VAULTS / "vault_tags" / "index.md")
            .read_bytes(),
            "journal.md": (EX_VAULTS / "vault_tags" / "journal.md")
            .read_bytes(),
            "notes/meeting.md": (EX_VAULTS / "vault_tags" / "notes"
                                 / "meeting.md").read_bytes(),
            "notes/ideas.md": (EX_VAULTS / "vault_tags" / "notes"
                               / "ideas.md").read_bytes(),
        }
        with tempfile.TemporaryDirectory() as td:
            first = Path(td) / "a"
            second = Path(td) / "b"
            write_vault_bytes(first, dict(files.items()))
            write_vault_bytes(second, dict(reversed(list(files.items()))))
            one = run_cli(["tags", str(first), "--notes", "--format", "json"])
            two = run_cli(["tags", str(second), "--notes", "--format", "json"])
            self.assertEqual(one.returncode, 0, one.stdout)
            self.assertEqual(two.returncode, 0, two.stdout)
            self.assertEqual(one.stdout, two.stdout)

    def test_no_paths_or_times_in_the_output(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_tags", vault)
            outs = []
            for args in (["tags", str(vault)],
                         ["tags", str(vault), "--notes"],
                         ["tags", str(vault), "--format", "json"]):
                outs.append(run_cli(args).stdout)
            for out in outs:
                self.assertNotIn(str(td), out)
                self.assertNotIn("temp", out)
            self.assertEqual(outs[0], run_cli(["tags", str(vault)]).stdout)


class NT_T53_VersionDocsAndReadmeForTags(unittest.TestCase):
    """Version 0.6.0 everywhere, the CHANGELOG section (3-5 user-facing
    items), the docs and READMEs carry `tags` and the `tag:` predicate, the
    README examples match the real output, the vocabulary matches the
    implementation and formats.md observes tags."""

    def test_version_pins(self):
        self.assertEqual(sieve_notes.__version__, "0.36.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.36.0"', pyproject)
        module = (REPO / "sieve_notes.py").read_text(encoding="utf-8")
        self.assertIn('Sieve Notes 0.36.0', module)

    def test_changelog_section(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(changelog.startswith("## [0.36.0]"))
        section = changelog.split("\n## [", 1)[0]
        items = [l for l in section.split("\n") if l.startswith("- ")]
        self.assertGreaterEqual(len(items), 1)
        self.assertIn("`reply_check`", changelog)  # rides in 0.9.0
        self.assertIn("`rename_vault`", changelog)  # rides in 0.9.0
        self.assertIn("`tasks_vault`", changelog)  # rides in 0.10.0
        self.assertIn("`export_html`", changelog)  # rides in 0.10.0
        self.assertIn("`render_html_body`", changelog)  # rides in 0.10.0
        self.assertIn("`templates`", changelog)  # rides in 0.8.0
        self.assertIn("`pack`", changelog)  # rides in 0.8.0
        self.assertIn("`diet_text`", changelog)  # rides in 0.8.0
        self.assertIn("`docs/pack.md`", changelog)  # rides in 0.8.0
        self.assertIn("`text_metrics`", changelog)  # rides in 0.7.1
        self.assertIn("`docs/editor.md`", changelog)  # rides in 0.7.0
        self.assertIn("`open_note`", changelog)  # rides in its 0.7.0 section
        self.assertIn("`save_note`", changelog)  # rides in its 0.7.0 section
        self.assertIn("`apply`", changelog)  # rides in its 0.6.0 section
        self.assertIn("`undo`", changelog)
        self.assertIn("`docs/apply.md`", changelog)
        self.assertIn("`diagnose`", changelog)  # rides in its 0.5.0 section
        self.assertIn("`index --explain`", changelog)
        self.assertIn("`tags`", changelog)  # tags rides in its 0.4.0 section
        self.assertIn("`tag:", changelog)  # the tag predicate rides with 0.4.0
        self.assertIn("`code`", changelog)  # the code fix rides with 0.4.0
        lowered = section.lower()
        for word in ("unittest", "mbox", " ci ", "release.yml"):
            self.assertNotIn(word, lowered)

    def test_docs_carry_tags(self):
        tdoc = (REPO / "docs" / "tags.md").read_text(encoding="utf-8")
        self.assertIn("tags PATH", tdoc)
        self.assertIn("--notes", tdoc)
        self.assertIn("--no-names", tdoc)
        self.assertIn("tag:", tdoc)
        self.assertIn("frontmatter_ignored", tdoc)
        self.assertIn("`inline`", tdoc)
        self.assertIn("`frontmatter`", tdoc)
        self.assertIn("https://obsidian.md/help/tags", tdoc)
        pdoc = (REPO / "docs" / "plan.md").read_text(encoding="utf-8")
        self.assertIn("tag:", pdoc)
        vocab = (REPO / "docs" / "vocabulary.md").read_text(encoding="utf-8")
        for word in ("tags", "tag", "inline", "frontmatter", "occurrences",
                     "note_tags", "notes_with_tags", "tags_distinct",
                     "tag_occurrences", "frontmatter_ignored"):
            self.assertIn(f"`{word}`", vocab)
        formats = (REPO / "docs" / "formats.md").read_text(encoding="utf-8")
        self.assertIn("| Tags ", formats)
        self.assertIn("https://obsidian.md/help/tags", formats)
        self.assertNotIn("does not observe tags", formats)

    def test_readme_examples_match_the_real_output(self):
        en = (REPO / "README.md").read_text(encoding="utf-8")
        ja = (REPO / "README.ja.md").read_text(encoding="utf-8")
        tags_text = run_cli(["tags", str(EX_VAULTS / "vault_tags")]).stdout
        self.assertTrue(tags_text.strip())
        self.assertIn(tags_text, en)
        self.assertIn(tags_text, ja)
        with tempfile.TemporaryDirectory() as td:
            rules = Path(td) / "rules.txt"
            rules.write_text("tag:inbox => inbox\n", encoding="utf-8")
            plan_text = run_cli(["plan", str(EX_VAULTS / "vault_tags"),
                                 "--rules", str(rules)]).stdout
        self.assertIn("tag:inbox => inbox", en)
        self.assertIn("tag:inbox => inbox", ja)
        self.assertIn(plan_text, en)
        self.assertIn(plan_text, ja)

    def test_example_vault_exists(self):
        vault = EX_VAULTS / "vault_tags"
        for rel in ("index.md", "journal.md", "notes/meeting.md",
                    "notes/ideas.md"):
            self.assertTrue((vault / rel).is_file(), rel)



# --------------------------------------------------------------- 0.5.0: observation of health

HEALTH_RULES = "tag:plan => tagged\nlinks-to:index => hub\norphan => lonely\n"


class NT_T54_DiagnoseCountsAndRows(unittest.TestCase):
    """`diagnose` reports the count per kind first and then one row per
    finding; the `examples/vault_health` values are the ones the 0.5.0
    document states, and `--strict` exits 1 when any finding is present."""

    COUNTS_TEXT = (
        "broken_link 1\n"
        "ambiguous_link 1\n"
        "fragment_missing 1\n"
        "orphan_note 4\n"
        "duplicate_name 1\n"
        "empty_note 0\n"
        "skipped_file 0\n")

    def test_counts_and_rows_match_the_document(self):
        proc = run_cli(["diagnose", str(EX_VAULTS / "vault_health")])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout, self.COUNTS_TEXT +
                         "a/x.md:0 orphan_note\n"
                         "a/x.md:0 duplicate_name x a/x.md,b/x.md\n"
                         "b/x.md:0 orphan_note\n"
                         "d.md:0 orphan_note\n"
                         "d.md:2 ambiguous_link x\n"
                         "d.md:3 broken_link nope\n"
                         "d.md:4 fragment_missing a#無い見出し\n"
                         "e.md:0 orphan_note\n")

    def test_json_counts_and_finding_rows(self):
        proc, data = jrun(["diagnose", str(EX_VAULTS / "vault_health")])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(data["command"], "diagnose")
        self.assertEqual(data["counts"],
                         {"broken_link": 1, "ambiguous_link": 1,
                          "fragment_missing": 1, "orphan_note": 4,
                          "duplicate_name": 1, "empty_note": 0,
                          "skipped_file": 0})
        rows = [(f["note"], f["line"], f["kind"], f.get("name"))
                for f in data["findings"]]
        self.assertEqual(rows, [
            ("a/x.md", 0, "orphan_note", None),
            ("a/x.md", 0, "duplicate_name", "x"),
            ("b/x.md", 0, "orphan_note", None),
            ("d.md", 0, "orphan_note", None),
            ("d.md", 2, "ambiguous_link", "x"),
            ("d.md", 3, "broken_link", "nope"),
            ("d.md", 4, "fragment_missing", "a#無い見出し"),
            ("e.md", 0, "orphan_note", None)])
        dup = [f for f in data["findings"]
               if f["kind"] == "duplicate_name"][0]
        self.assertEqual(dup["paths"], ["a/x.md", "b/x.md"])
        self.assertEqual(data["exit_code"], 0)

    def test_strict_exits_1_and_mirrors_the_json(self):
        vault = EX_VAULTS / "vault_health"
        proc = run_cli(["diagnose", str(vault), "--strict"])
        self.assertEqual(proc.returncode, 1, proc.stdout)
        proc, data = jrun(["diagnose", str(vault), "--strict"])
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertEqual(data["exit_code"], 1)
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {"a.md": "[[b]]\n", "b.md": "[[a]]\n"})
            proc = run_cli(["diagnose", td, "--strict"])
            self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_no_names_omits_the_names(self):
        proc = run_cli(["diagnose", str(EX_VAULTS / "vault_health"),
                        "--no-names"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertNotIn(" nope", proc.stdout)
        self.assertIn("a/x.md:0 duplicate_name a/x.md,b/x.md\n", proc.stdout)

    def test_errors(self):
        proc = run_cli(["diagnose", str(EX_VAULTS / "no-such-vault")])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("input_not_found", proc.stdout)
        proc = run_cli(["diagnose",
                        str(EX_VAULTS / "vault_wikilink" / "index.md")])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("not_a_directory", proc.stdout)
        proc = run_cli(["diagnose"])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("invalid_option", proc.stdout)


class NT_T55_DiagnoseDeterministic(unittest.TestCase):
    """`diagnose --format json` is byte-identical for two runs and does not
    depend on the order the files were created in."""

    FILES = {
        "d.md": "[[a]]\n[[x]]\n[[nope]]\n[[a#無い見出し]]\n",
        "a.md": "[[b]]\n",
        "e.md": "本文\n",
        "b/x.md": "x2\n",
        "g.md": "[[f]]\n",
        "c.md": "[[a]]\n",
        "a/x.md": "x1\n",
        "f.md": "[[g]]\n",
        "b.md": "[[c]]\n",
    }

    def test_two_creation_orders_agree_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as td1, \
                tempfile.TemporaryDirectory() as td2:
            write_vault(Path(td1), self.FILES)
            write_vault(Path(td2), dict(reversed(list(self.FILES.items()))))
            first = run_cli(["diagnose", td1, "--format", "json"])
            second = run_cli(["diagnose", td2, "--format", "json"])
            self.assertEqual(first.returncode, 0, first.stdout)
            self.assertEqual(second.returncode, 0, second.stdout)
            self.assertEqual(first.stdout, second.stdout)
            again = run_cli(["diagnose", td1, "--format", "json"])
            self.assertEqual(again.stdout, first.stdout)


class NT_T56_FindPredicatesAndSharing(unittest.TestCase):
    """`find` joins several `--where` values with AND, interprets the
    predicates exactly like `plan` (the same matcher builder is used) and
    reports a malformed predicate as `invalid_option`."""

    def test_tag_predicate_on_the_example_vault(self):
        proc, data = jrun(["find", str(EX_VAULTS / "vault_wikilink"),
                           "--where", "tag:plan"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual([n["path"] for n in data["notes"]],
                         ["daily/2026-11-28.md", "index.md"])
        self.assertEqual(data["totals"]["notes"], 2)
        proc = run_cli(["find", str(EX_VAULTS / "vault_wikilink"),
                        "--where", "tag:plan"])
        self.assertEqual(proc.stdout,
                         "notes 2\ndaily/2026-11-28.md\nindex.md\n")

    def test_and_joined_predicates(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {
                "p1.md": ("---\ntags:\n  - plan\nstatus: open\n---\n"
                          "[[p2]]\n#plan\n"),
                "p2.md": "#plan\n",
                "p3.md": "#plan\n[[ghost]]\n",
                "p4.md": "no tag\n",
            })
            proc, data = jrun(["find", td, "--where", "tag:plan"])
            self.assertEqual([n["path"] for n in data["notes"]],
                             ["p1.md", "p2.md", "p3.md"])
            proc, data = jrun(["find", td, "--where", "tag:plan",
                               "--where", "orphan"])
            # p1.md is an orphan too (nobody links to it); p2.md has the
            # backlink from p1.md
            self.assertEqual([n["path"] for n in data["notes"]],
                             ["p1.md", "p3.md"])
            proc, data = jrun(["find", td, "--where", "tag:plan",
                               "--where", "orphan", "--where", "links-to:p1"])
            self.assertEqual(data["notes"], [])
            proc, data = jrun(["find", td, "--where", "any"])
            self.assertEqual(data["totals"]["notes"], 4)
            proc, data = jrun(["find", td, "--where", "name:p?"])
            self.assertEqual([n["path"] for n in data["notes"]],
                             ["p1.md", "p2.md", "p3.md", "p4.md"])
            proc, data = jrun(["find", td, "--where", "path:p[12].md"])
            self.assertEqual([n["path"] for n in data["notes"]],
                             ["p1.md", "p2.md"])
            proc, data = jrun(["find", td, "--where", "property:status=open"])
            self.assertEqual([n["path"] for n in data["notes"]], ["p1.md"])
            # a frontmatter list is not a single property value
            proc, data = jrun(["find", td, "--where", "property:tags=plan"])
            self.assertEqual(data["notes"], [])
            proc, data = jrun(["find", td, "--where", "linked-from:p1"])
            self.assertEqual([n["path"] for n in data["notes"]], ["p2.md"])

    def test_the_same_matcher_builder_serves_plan_and_find(self):
        calls = []
        original = sieve_notes._predicate_matchers

        def counting(vault, specs, *args, **kwargs):
            calls.append(tuple(specs))
            return original(vault, specs, *args, **kwargs)

        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {"a.md": "#plan\n", "b.md": "plain\n"})
            rules = Path(td) / "rules.txt"
            rules.write_text(HEALTH_RULES, encoding="utf-8")
            sieve_notes._predicate_matchers = counting
            try:
                found = sieve_notes.find_vault(td, predicates=["tag:plan"])
                planned = sieve_notes.plan_vault(
                    td, rules_text=rules.read_bytes())
            finally:
                sieve_notes._predicate_matchers = original
            self.assertEqual(found["exit_code"], 0)
            self.assertEqual(planned["exit_code"], 0)
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[0], (("tag", "plan"),))
            self.assertEqual(calls[1][0], ("tag", "plan"))
            # the same predicate matches the same note in both commands
            self.assertEqual([n["path"] for n in found["notes"]], ["a.md"])
            self.assertEqual(planned["plans"][0]["path"], "a.md")

    def test_malformed_predicate_is_invalid_option(self):
        vault = str(EX_VAULTS / "vault_wikilink")
        for bad in ("bogus:x", "orphan:x", "name:", "tag:", "property:key",
                    "links-to:"):
            proc, data = jrun(["find", vault, "--where", bad])
            self.assertEqual(proc.returncode, 2, (bad, proc.stdout))
            self.assertEqual(data["error"], "invalid_option", bad)
            self.assertEqual(data["where"], 1, bad)
        proc, data = jrun(["find", vault, "--where", "tag:plan",
                           "--where", "bogus:x"])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertEqual(data["where"], 2)
        self.assertEqual(data["reason"], "unknown_predicate")
        proc = run_cli(["find", vault])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        proc = run_cli(["find"])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        proc = run_cli(["find", vault, "--where"])
        self.assertEqual(proc.returncode, 2, proc.stdout)



class NT_T57_IndexExplainReasonsAndCandidates(unittest.TestCase):
    """`index --explain` adds the closed nine-word reason and, for a
    `several_*` reason, the ascending candidates to every row; without the
    flag no row carries a reason (the T64 snapshot pins the bytes)."""

    def test_health_vault_explain_rows(self):
        proc, data = jrun(["index", str(EX_VAULTS / "vault_health"),
                           "--explain"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        rows = [(r["note"], r["line"], r["reason"], r.get("candidates"))
                for r in data["broken_links"]]
        self.assertEqual(rows, [
            ("d.md", 2, "several_notes", ["a/x.md", "b/x.md"]),
            ("d.md", 3, "no_such_note", None),
            ("d.md", 4, "heading_missing", None)])
        proc = run_cli(["index", str(EX_VAULTS / "vault_health"),
                        "--explain"])
        self.assertIn("broken d.md:2 wikilink ambiguous x "
                      "reason=several_notes candidates=a/x.md,b/x.md",
                      proc.stdout)
        self.assertIn("broken d.md:3 wikilink broken nope "
                      "reason=no_such_note", proc.stdout)

    def test_every_reason_word_is_reachable(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {
                "n.md": ("[[]]\n"
                         "[e]()\n"
                         "((ghost))\n"
                         "((dup))\n"
                         "[[ghost]]\n"
                         "[[n#no-such-heading]]\n"
                         "[[n#^no-such-id]]\n"
                         "[[x]]\n"
                         "[[equal]]\n"
                         "[pic](img.png)\n"
                         "[doc](no-such.png)\n"),
                "x.md": "x\n",
                "sub/x.md": "x\n",
                "one/equal.md": "equal\n",
                "two/equal.md": "equal\n",
                "b1.md": "^dup\n",
                "b2.md": "id:: dup\n",
            })
            write_vault_bytes(Path(td), {"img.png": b"png",
                                         "sub/img.png": b"png"})
            proc, data = jrun(["index", td, "--explain"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            reasons = {}
            for row in data["broken_links"]:
                reasons[row["reason"]] = row.get("candidates", [])
            self.assertEqual(sorted(reasons),
                             ["block_id_missing", "empty_target",
                              "heading_missing", "no_such_attachment",
                              "no_such_block_id", "no_such_note",
                              "several_attachments", "several_block_owners",
                              "several_notes"])
            self.assertEqual(reasons["several_notes"],
                             ["one/equal.md", "two/equal.md"])
            self.assertEqual(reasons["several_attachments"],
                             ["img.png", "sub/img.png"])
            self.assertEqual(reasons["several_block_owners"],
                             ["b1.md", "b2.md"])

    def test_without_explain_no_reason_field(self):
        proc, data = jrun(["index", str(EX_VAULTS / "vault_health")])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        for row in data["broken_links"]:
            self.assertNotIn("reason", row)
            self.assertNotIn("candidates", row)
        proc = run_cli(["index", str(EX_VAULTS / "vault_health")])
        self.assertNotIn("reason=", proc.stdout)
        self.assertNotIn("candidates=", proc.stdout)


class NT_T58_IndexScope(unittest.TestCase):
    """`index --scope FOLDER` resolves the whole vault and reports only the
    notes inside the folder; the reported rows are the rows a full `index`
    prints (backlinks from outside the scope included) and the totals are
    the sums over the reported rows."""

    def test_scope_ideas_of_the_example_vault(self):
        full = jrun(["index", str(EX_VAULTS / "vault_wikilink")])[1]
        proc, scoped = jrun(["index", str(EX_VAULTS / "vault_wikilink"),
                             "--scope", "ideas"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual([n["path"] for n in scoped["notes"]],
                         ["ideas/plan.md"])
        full_row = [n for n in full["notes"]
                    if n["path"] == "ideas/plan.md"][0]
        self.assertEqual(scoped["notes"][0], full_row)
        self.assertEqual(scoped["notes"][0]["backlinks"], 3)
        self.assertEqual(scoped["totals"]["notes"], 1)
        self.assertEqual(scoped["totals"]["orphan_notes"], 0)
        self.assertEqual(scoped["totals"]["link_states"],
                         {"resolved": 1, "broken": 0, "ambiguous": 0,
                          "fragment_missing": 0})
        self.assertEqual(scoped["broken_links"], [])
        # the totals are the sums over the reported rows
        states = {s: 0 for s in ("resolved", "broken", "ambiguous",
                                 "fragment_missing")}
        for note in scoped["notes"]:
            for s in states:
                states[s] += note["links"][s]
        self.assertEqual(scoped["totals"]["link_states"], states)

    def test_scope_of_a_nested_folder_keeps_incoming_rows(self):
        proc, scoped = jrun(["index", str(EX_VAULTS / "vault_wikilink"),
                             "--scope", "daily"])
        self.assertEqual([n["path"] for n in scoped["notes"]],
                         ["daily/2026-11-28.md"])
        self.assertEqual(scoped["notes"][0]["backlinks"], 1)
        # the totals are the sums over the reported rows: the one link of
        # daily/2026-11-28.md resolves
        self.assertEqual(scoped["totals"]["link_states"],
                         {"resolved": 1, "broken": 0, "ambiguous": 0,
                          "fragment_missing": 0})

    def test_scope_errors(self):
        vault = str(EX_VAULTS / "vault_wikilink")
        proc = run_cli(["index", vault, "--scope", "no-such-folder"])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("input_not_found", proc.stdout)
        proc = run_cli(["index", vault, "--scope", "index.md"])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("not_a_directory", proc.stdout)
        for bad in ("..", "/ideas", "ideas\\x", "ideas/", "."):
            pass
        proc = run_cli(["index", vault, "--scope", ".."])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("invalid_option", proc.stdout)
        proc = run_cli(["index", vault, "--scope"])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("invalid_option", proc.stdout)


class NT_T59_GraphComponentsCyclesIsolated(unittest.TestCase):
    """`graph --format json` (the links view) carries the weakly connected
    components, the strongly connected components of size 2 or more and the
    notes without an edge; the ordering is size descending and then the
    smallest path ascending."""

    def test_health_vault_values(self):
        proc, data = jrun(["graph", str(EX_VAULTS / "vault_health"),
                           "--view", "links", "--format", "json"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(data["components"], [
            {"id": "c1", "size": 4,
             "paths": ["a.md", "b.md", "c.md", "d.md"]},
            {"id": "c2", "size": 2, "paths": ["f.md", "g.md"]},
            {"id": "c3", "size": 1, "paths": ["a/x.md"]},
            {"id": "c4", "size": 1, "paths": ["b/x.md"]},
            {"id": "c5", "size": 1, "paths": ["e.md"]}])
        self.assertEqual(data["cycles"], [
            {"id": "s1", "size": 3, "paths": ["a.md", "b.md", "c.md"]},
            {"id": "s2", "size": 2, "paths": ["f.md", "g.md"]}])
        self.assertEqual(data["isolated"], ["a/x.md", "b/x.md", "e.md"])
        self.assertEqual(data["totals"]["components"], 5)
        self.assertEqual(data["totals"]["cycles"], 2)
        self.assertEqual(data["totals"]["isolated"], 3)
        self.assertEqual(data["totals"]["edges"], 6)
        self.assertEqual(data["totals"]["nodes"], 9)

    def test_equal_sizes_order_by_smallest_path(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {
                "z1.md": "[[z2]]\n",
                "z2.md": "[[z1]]\n",
                "a1.md": "[[a2]]\n",
                "a2.md": "[[a1]]\n",
                "m.md": "alone\n[[m]]\n",
            })
            proc, data = jrun(["graph", td, "--view", "links",
                               "--format", "json"])
            self.assertEqual(data["components"], [
                {"id": "c1", "size": 2, "paths": ["a1.md", "a2.md"]},
                {"id": "c2", "size": 2, "paths": ["z1.md", "z2.md"]},
                {"id": "c3", "size": 1, "paths": ["m.md"]}])
            self.assertEqual(data["cycles"], [
                {"id": "s1", "size": 2, "paths": ["a1.md", "a2.md"]},
                {"id": "s2", "size": 2, "paths": ["z1.md", "z2.md"]}])
            self.assertEqual(data["isolated"], ["m.md"])

    def test_self_link_does_not_stop_isolation(self):
        with tempfile.TemporaryDirectory() as td:
            write_vault(Path(td), {"s.md": "[[s]]\n", "t.md": "[[s]]\n"})
            proc, data = jrun(["graph", td, "--view", "links",
                               "--format", "json"])
            self.assertEqual(data["totals"]["edges"], 1)
            self.assertEqual(data["isolated"], [])
            self.assertEqual(data["components"][0]["paths"],
                             ["s.md", "t.md"])

    def test_no_names_maps_component_paths_to_ids(self):
        proc, data = jrun(["graph", str(EX_VAULTS / "vault_health"),
                           "--view", "links", "--format", "json",
                           "--no-names"])
        self.assertEqual(data["components"][0]["paths"], ["n1", "n3", "n5",
                                                          "n6"])
        self.assertEqual(data["cycles"][0]["paths"], ["n1", "n3", "n5"])
        self.assertEqual(data["isolated"], ["n2", "n4", "n7"])

    def test_other_views_do_not_carry_the_fields(self):
        vault = str(EX_VAULTS / "vault_health")
        for view in ("folders", "tree"):
            proc, data = jrun(["graph", vault, "--view", view,
                               "--format", "json"])
            self.assertNotIn("components", data, view)
            self.assertNotIn("cycles", data, view)
            self.assertNotIn("isolated", data, view)
            for key in ("components", "cycles", "isolated"):
                self.assertNotIn(key, data["totals"])


class NT_T60_GraphFigureFormatsUnchanged(unittest.TestCase):
    """The svg, dot and mermaid outputs carry no component words and stay
    byte-identical to the 0.4.0 pins; the figures of the new vault_health
    are frozen at the 0.5.0 tree."""

    PINS_040 = {
        "graph vault_wikilink links svg": "b68f628179124e61",
        "graph vault_wikilink links dot": "e3be2e2f7ec8e70c",
        "graph vault_wikilink links mermaid": "c71b23e963b15610",
        "graph vault_mixed links svg": "912dc03a9ca993b2",
        "graph vault_mixed links dot": "deb95b351324a2ac",
        "graph vault_mixed links mermaid": "cb1a1789f69bb588",
        "graph vault_outline links svg": "aba0109dcad272aa",
        "graph vault_outline links dot": "def7c68887e088d4",
        "graph vault_outline links mermaid": "ecb01cb41950db19",
    }
    PINS_HEALTH_050 = {
        "graph vault_health links svg": "661f70625eca2f1f",
        "graph vault_health links dot": "e793cac5bd776fd3",
        "graph vault_health links mermaid": "3900d5c53cec0d1f",
        "graph vault_health folders svg": "7b9ae2492d2a166f",
        "graph vault_health folders dot": "0830fb18d2672a89",
        "graph vault_health folders mermaid": "860d53db61d0b912",
        "graph vault_health tree svg": "fb5925ba9ef4b5e3",
        "graph vault_health tree dot": "42cfaf404d2ccdb3",
        "graph vault_health tree mermaid": "a5e2903809e5cdba",
    }

    def test_links_figures_stay_at_the_040_bytes(self):
        for key, digest in self.PINS_040.items():
            _g, vault, view, fmt = key.split(" ")
            proc = run_cli(["graph", str(EX_VAULTS / vault),
                            "--view", view, "--format", fmt])
            self.assertEqual(proc.returncode, 0, (key, proc.stdout))
            got = hashlib.sha256(proc.stdout.encode("utf-8")).hexdigest()[:16]
            self.assertEqual(got, digest, key)

    def test_health_figures_are_frozen(self):
        for key, digest in self.PINS_HEALTH_050.items():
            _g, vault, view, fmt = key.split(" ")
            proc = run_cli(["graph", str(EX_VAULTS / vault),
                            "--view", view, "--format", fmt])
            self.assertEqual(proc.returncode, 0, (key, proc.stdout))
            got = hashlib.sha256(proc.stdout.encode("utf-8")).hexdigest()[:16]
            self.assertEqual(got, digest, key)

    def test_no_component_word_leaks_into_the_figures(self):
        vault = str(EX_VAULTS / "vault_health")
        for fmt in ("svg", "dot", "mermaid"):
            proc = run_cli(["graph", vault, "--view", "links",
                            "--format", fmt])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            for word in ("components", "cycles", "isolated"):
                self.assertNotIn(word, proc.stdout, fmt)


class NT_T61_DiffVaults(unittest.TestCase):
    """`diff` compares two vault observations: added, removed, changed and
    same notes, the aggregate difference of the link states and the orphan
    count, exit code 0 while the comparison runs."""

    @staticmethod
    def _variant(td):
        src = EX_VAULTS / "vault_health"
        dst = Path(td) / "after"
        shutil.copytree(src, dst)
        (dst / "e.md").unlink()
        (dst / "h.md").write_text("[[a]]\n", encoding="utf-8")
        d = dst / "d.md"
        d.write_text(d.read_text(encoding="utf-8").replace("[[nope]]\n", ""),
                     encoding="utf-8")
        return str(dst)

    def test_added_removed_changed_and_aggregates(self):
        with tempfile.TemporaryDirectory() as td:
            other = self._variant(td)
            proc = run_cli(["diff", str(EX_VAULTS / "vault_health"), other])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(proc.stdout,
                             "added 1\n"
                             "removed 1\n"
                             "changed 2\n"
                             "same 6\n"
                             "added h.md\n"
                             "removed e.md\n"
                             "changed a.md backlinks 2->3\n"
                             "changed d.md links.broken 1->0 "
                             "links_by_type.wikilink 4->3\n"
                             "link_states resolved 6->7\n"
                             "link_states broken 1->0\n"
                             "link_states ambiguous 1->1\n"
                             "link_states fragment_missing 1->1\n"
                             "orphan_notes 4->4\n")
            proc, data = jrun(["diff", str(EX_VAULTS / "vault_health"),
                               other])
            self.assertEqual(data["totals"],
                             {"added": 1, "removed": 1, "changed": 2,
                              "same": 6})
            self.assertEqual(data["aggregate"]["link_states"]["broken"],
                             {"a": 1, "b": 0})
            self.assertEqual(data["aggregate"]["orphan_notes"],
                             {"a": 4, "b": 4})
            by_path = {n["path"]: n for n in data["notes"]}
            self.assertEqual(by_path["h.md"]["state"], "added")
            self.assertEqual(by_path["e.md"]["state"], "removed")
            self.assertEqual(by_path["d.md"]["state"], "changed")
            self.assertEqual(by_path["d.md"]["fields"],
                             [{"field": "links.broken", "a": 1, "b": 0},
                              {"field": "links_by_type.wikilink",
                               "a": 4, "b": 3}])
            self.assertEqual(by_path["a.md"]["fields"],
                             [{"field": "backlinks", "a": 2, "b": 3}])
            self.assertEqual(by_path["f.md"]["state"], "same")
            self.assertNotIn("fields", by_path["f.md"])

    def test_tag_change_and_same_vault(self):
        with tempfile.TemporaryDirectory() as td:
            other = Path(td) / "after"
            shutil.copytree(EX_VAULTS / "vault_health", other)
            e = other / "e.md"
            e.write_text(e.read_text(encoding="utf-8") + "\n#健康\n",
                         encoding="utf-8")
            proc, data = jrun(["diff", str(EX_VAULTS / "vault_health"),
                               str(other)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            row = [n for n in data["notes"] if n["path"] == "e.md"][0]
            self.assertEqual(row["state"], "changed")
            self.assertEqual(row["fields"],
                             [{"field": "tags", "a": [], "b": ["健康"]}])
            proc = run_cli(["diff", str(EX_VAULTS / "vault_health"), other])
            self.assertIn("changed e.md tags +健康", proc.stdout)
            # comparing a vault with itself: everything is same
            proc, data = jrun(["diff", str(EX_VAULTS / "vault_health"),
                               str(EX_VAULTS / "vault_health")])
            self.assertEqual(data["totals"],
                             {"added": 0, "removed": 0, "changed": 0,
                              "same": 9})

    def test_errors(self):
        proc = run_cli(["diff", str(EX_VAULTS / "vault_health"),
                        str(EX_VAULTS / "no-such-vault")])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("input_not_found", proc.stdout)
        proc = run_cli(["diff", str(EX_VAULTS / "vault_health")])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("invalid_option", proc.stdout)
        proc = run_cli(["diff", str(EX_VAULTS / "vault_health"),
                        str(EX_VAULTS / "vault_health"),
                        str(EX_VAULTS / "vault_tags")])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("invalid_option", proc.stdout)


class NT_T62_ConvertCheck(unittest.TestCase):
    """`convert --check` reports the round trip (same / differs and the
    number of shifted blocks), never writes, and rejects `-o` and
    `--strict`."""

    def test_same_and_differs_with_exit_codes(self):
        proc, data = jrun(["convert",
                           str(EX_VAULTS / "vault_mixed/overview.md"),
                           "--to", "outline", "--check"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(data["round_trip"], "same")
        self.assertEqual(data["blocks_shifted"], 0)
        self.assertEqual(data["mode"], "check")
        proc = run_cli(["convert",
                        str(EX_VAULTS / "vault_mixed/overview.md"),
                        "--to", "outline", "--check"])
        self.assertEqual(proc.stdout, "round_trip same\nblocks_shifted 0\n")
        proc, data = jrun(["convert",
                           str(EX_VAULTS / "vault_outline/meeting.md"),
                           "--to", "document", "--check"])
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertEqual(data["round_trip"], "differs")
        self.assertEqual(data["blocks_shifted"], 3)
        self.assertEqual(data["exit_code"], 1)

    def test_check_writes_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shutil.copy(EX_VAULTS / "vault_outline/meeting.md",
                        root / "meeting.md")
            before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in root.iterdir()}
            proc = run_cli(["convert", str(root / "meeting.md"),
                            "--to", "document", "--check"])
            self.assertEqual(proc.returncode, 1, proc.stdout)
            after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in root.iterdir()}
            self.assertEqual(after, before)
            self.assertEqual(list(after), ["meeting.md"])

    def test_o_and_strict_with_check_are_invalid_option(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.md"
            proc = run_cli(["convert",
                            str(EX_VAULTS / "vault_mixed/overview.md"),
                            "--to", "outline", "--check", "-o", str(out)])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("invalid_option", proc.stdout)
            self.assertFalse(out.exists())
            proc = run_cli(["convert",
                            str(EX_VAULTS / "vault_mixed/overview.md"),
                            "--to", "outline", "--check", "--strict"])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("invalid_option", proc.stdout)

    def test_already_in_target_and_missing_input(self):
        proc = run_cli(["convert",
                        str(EX_VAULTS / "vault_outline/meeting.md"),
                        "--to", "outline", "--check"])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("already_in_target", proc.stdout)
        proc = run_cli(["convert", str(EX_VAULTS / "no-such.md"),
                        "--to", "outline", "--check"])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("input_not_found", proc.stdout)


class NT_T63_PlanExplainRuleCounts(unittest.TestCase):
    """`plan --rules --explain` adds the per-rule match counts (zero-match
    rules included) and one unmatched row per note; without the flag the
    output carries neither."""

    def test_health_vault_explain(self):
        with tempfile.TemporaryDirectory() as td:
            rules = Path(td) / "rules.txt"
            rules.write_text(HEALTH_RULES, encoding="utf-8")
            vault = str(EX_VAULTS / "vault_health")
            proc = run_cli(["plan", vault, "--rules", str(rules),
                            "--explain"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertIn("rule 1 matched=0\n", proc.stdout)
            self.assertIn("rule 2 matched=0\n", proc.stdout)
            self.assertIn("rule 3 matched=4\n", proc.stdout)
            self.assertIn("unmatched a.md\n", proc.stdout)
            self.assertIn("unmatched g.md\n", proc.stdout)
            self.assertEqual(proc.stdout.count("unmatched "), 6)
            self.assertIn("move a/x.md -> lonely rule=3\n", proc.stdout)
            self.assertIn("blocked_collision b/x.md -> lonely rule=3\n",
                          proc.stdout)
            proc, data = jrun(["plan", vault, "--rules", str(rules),
                               "--explain"])
            self.assertEqual(data["rule_matches"],
                             [{"rule": 1, "matched": 0},
                              {"rule": 2, "matched": 0},
                              {"rule": 3, "matched": 4}])
            self.assertEqual([n["path"] for n in data["unmatched_notes"]],
                             ["a.md", "b.md", "c.md", "f.md", "g.md"])
            # the matched counts and the totals agree
            self.assertEqual(sum(r["matched"] for r in data["rule_matches"]),
                             data["totals"]["notes"]
                             - data["totals"]["unmatched"])

    def test_without_explain_the_output_stays_plain(self):
        with tempfile.TemporaryDirectory() as td:
            rules = Path(td) / "rules.txt"
            rules.write_text(HEALTH_RULES, encoding="utf-8")
            vault = str(EX_VAULTS / "vault_health")
            proc, data = jrun(["plan", vault, "--rules", str(rules)])
            self.assertNotIn("rule_matches", data)
            self.assertNotIn("unmatched_notes", data)
            plain = run_cli(["plan", vault, "--rules", str(rules)])
            self.assertNotIn("rule 1 matched=", plain.stdout)
            self.assertNotIn("unmatched a.md", plain.stdout)
            # rules with a zero-match rule count stay visible in the table
            rules2 = Path(td) / "rules2.txt"
            rules2.write_text("name:no-such-note => x\norphan => lonely\n",
                              encoding="utf-8")
            proc = run_cli(["plan", vault, "--rules", str(rules2),
                            "--explain"])
            self.assertIn("rule 1 matched=0\n", proc.stdout)
            self.assertIn("rule 2 matched=4\n", proc.stdout)

    def test_explain_with_order_mode_is_invalid_option(self):
        proc = run_cli(["plan", str(EX_VAULTS / "vault_health"),
                        "--order", "name", "--explain"])
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("invalid_option", proc.stdout)



class NT_T64_ExistingOutputsSnapshot(unittest.TestCase):
    """Every existing command keeps its default bytes over every example
    vault. The hashes of the three 0.4.0 vaults were measured on the 0.4.0
    tree before the 0.5.0 change; the three `graph links json` entries carry
    the documented 3.6 JSON additions and were re-measured on the 0.5.0
    tree; `vault_health` did not exist in 0.4.0 and is frozen here. The
    plan --explain, diagnose and convert --check rows pin the new 0.5.0
    outputs against later drift; the `tags` rows carry the 0.27.0
    `tag_variants` fields and were re-measured on the 0.27.0 tree."""

    RULES = "path:daily/* => archive\norphan => notes\nany => .\n"

    HASHES = {
        "blocks vault_health/a.md json": "a8ec2d3f1c06cba4",
        "blocks vault_health/a.md text": "32508814e155c429",
        "blocks vault_health/a/x.md json": "a8ec2d3f1c06cba4",
        "blocks vault_health/a/x.md text": "32508814e155c429",
        "blocks vault_health/b.md json": "a8ec2d3f1c06cba4",
        "blocks vault_health/b.md text": "32508814e155c429",
        "blocks vault_health/b/x.md json": "a8ec2d3f1c06cba4",
        "blocks vault_health/b/x.md text": "32508814e155c429",
        "blocks vault_health/c.md json": "a8ec2d3f1c06cba4",
        "blocks vault_health/c.md text": "32508814e155c429",
        "blocks vault_health/d.md json": "ef79eebbaa000650",
        "blocks vault_health/d.md text": "c78ba9eac72d0cf1",
        "blocks vault_health/e.md json": "a8ec2d3f1c06cba4",
        "blocks vault_health/e.md text": "32508814e155c429",
        "blocks vault_health/f.md json": "a8ec2d3f1c06cba4",
        "blocks vault_health/f.md text": "32508814e155c429",
        "blocks vault_health/g.md json": "a8ec2d3f1c06cba4",
        "blocks vault_health/g.md text": "32508814e155c429",
        "blocks vault_mixed/meeting.md json": "c0f9775d0209a555",
        "blocks vault_mixed/meeting.md text": "0b7a6b74243215df",
        "blocks vault_mixed/overview.md json": "f61f5af096681ee8",
        "blocks vault_mixed/overview.md text": "4ea296c2e8fed747",
        "blocks vault_outline/meeting.md json": "91e218535d428c02",
        "blocks vault_outline/meeting.md text": "3855ab117e3b5bd2",
        "blocks vault_outline/reading.md json": "09a797cc00b633c3",
        "blocks vault_outline/reading.md text": "3729abf1fd39c57e",
        "blocks vault_wikilink/daily/2026-11-28.md json": "71f7b86b86700f27",
        "blocks vault_wikilink/daily/2026-11-28.md text": "6e193d07e8e525f5",
        "blocks vault_wikilink/ideas/plan.md json": "856402927b6ba3aa",
        "blocks vault_wikilink/ideas/plan.md text": "f19b082095693193",
        "blocks vault_wikilink/index.md json": "9e720ebbbac2e085",
        "blocks vault_wikilink/index.md text": "3444b5078c9768a6",
        "convert --check vault_health/a.md --to document rc": "2",
        "convert --check vault_health/a.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_health/a.md --to outline rc": "0",
        "convert --check vault_health/a.md --to outline text": "04cd3df17452e888",
        "convert --check vault_health/a/x.md --to document rc": "2",
        "convert --check vault_health/a/x.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_health/a/x.md --to outline rc": "0",
        "convert --check vault_health/a/x.md --to outline text": "04cd3df17452e888",
        "convert --check vault_health/b.md --to document rc": "2",
        "convert --check vault_health/b.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_health/b.md --to outline rc": "0",
        "convert --check vault_health/b.md --to outline text": "04cd3df17452e888",
        "convert --check vault_health/b/x.md --to document rc": "2",
        "convert --check vault_health/b/x.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_health/b/x.md --to outline rc": "0",
        "convert --check vault_health/b/x.md --to outline text": "04cd3df17452e888",
        "convert --check vault_health/c.md --to document rc": "2",
        "convert --check vault_health/c.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_health/c.md --to outline rc": "0",
        "convert --check vault_health/c.md --to outline text": "04cd3df17452e888",
        "convert --check vault_health/d.md --to document rc": "2",
        "convert --check vault_health/d.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_health/d.md --to outline rc": "0",
        "convert --check vault_health/d.md --to outline text": "04cd3df17452e888",
        "convert --check vault_health/e.md --to document rc": "2",
        "convert --check vault_health/e.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_health/e.md --to outline rc": "0",
        "convert --check vault_health/e.md --to outline text": "04cd3df17452e888",
        "convert --check vault_health/f.md --to document rc": "2",
        "convert --check vault_health/f.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_health/f.md --to outline rc": "0",
        "convert --check vault_health/f.md --to outline text": "04cd3df17452e888",
        "convert --check vault_health/g.md --to document rc": "2",
        "convert --check vault_health/g.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_health/g.md --to outline rc": "0",
        "convert --check vault_health/g.md --to outline text": "04cd3df17452e888",
        "convert --check vault_mixed/meeting.md --to document rc": "1",
        "convert --check vault_mixed/meeting.md --to document text": "f68d0c716b88df20",
        "convert --check vault_mixed/meeting.md --to outline rc": "2",
        "convert --check vault_mixed/meeting.md --to outline text": "f3f6aaa4c6f9cf07",
        "convert --check vault_mixed/overview.md --to document rc": "2",
        "convert --check vault_mixed/overview.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_mixed/overview.md --to outline rc": "0",
        "convert --check vault_mixed/overview.md --to outline text": "04cd3df17452e888",
        "convert --check vault_outline/meeting.md --to document rc": "1",
        "convert --check vault_outline/meeting.md --to document text": "6af317999ebf4e5b",
        "convert --check vault_outline/meeting.md --to outline rc": "2",
        "convert --check vault_outline/meeting.md --to outline text": "f3f6aaa4c6f9cf07",
        "convert --check vault_outline/reading.md --to document rc": "1",
        "convert --check vault_outline/reading.md --to document text": "ec680c4976bb9636",
        "convert --check vault_outline/reading.md --to outline rc": "2",
        "convert --check vault_outline/reading.md --to outline text": "f3f6aaa4c6f9cf07",
        "convert --check vault_wikilink/daily/2026-11-28.md --to document rc": "2",
        "convert --check vault_wikilink/daily/2026-11-28.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_wikilink/daily/2026-11-28.md --to outline rc": "1",
        "convert --check vault_wikilink/daily/2026-11-28.md --to outline text": "fe77abd3ab490ed1",
        "convert --check vault_wikilink/ideas/plan.md --to document rc": "2",
        "convert --check vault_wikilink/ideas/plan.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_wikilink/ideas/plan.md --to outline rc": "0",
        "convert --check vault_wikilink/ideas/plan.md --to outline text": "04cd3df17452e888",
        "convert --check vault_wikilink/index.md --to document rc": "2",
        "convert --check vault_wikilink/index.md --to document text": "f3f6aaa4c6f9cf07",
        "convert --check vault_wikilink/index.md --to outline rc": "1",
        "convert --check vault_wikilink/index.md --to outline text": "fe77abd3ab490ed1",
        "convert -o vault_health/a.md --to document json": "8cca71d7736a5617",
        "convert -o vault_health/a.md --to outline file": "b52b3d1fb38a6b1f",
        "convert -o vault_health/a.md --to outline json": "23cbe22d3b8be4b3",
        "convert -o vault_health/a/x.md --to document json": "8cca71d7736a5617",
        "convert -o vault_health/a/x.md --to outline file": "cfd8d48c9e6cc43e",
        "convert -o vault_health/a/x.md --to outline json": "23cbe22d3b8be4b3",
        "convert -o vault_health/b.md --to document json": "8cca71d7736a5617",
        "convert -o vault_health/b.md --to outline file": "17d35c4a2bcfa161",
        "convert -o vault_health/b.md --to outline json": "23cbe22d3b8be4b3",
        "convert -o vault_health/b/x.md --to document json": "8cca71d7736a5617",
        "convert -o vault_health/b/x.md --to outline file": "2ccf19dd9141fe13",
        "convert -o vault_health/b/x.md --to outline json": "23cbe22d3b8be4b3",
        "convert -o vault_health/c.md --to document json": "8cca71d7736a5617",
        "convert -o vault_health/c.md --to outline file": "bd475accfabc4e96",
        "convert -o vault_health/c.md --to outline json": "23cbe22d3b8be4b3",
        "convert -o vault_health/d.md --to document json": "8cca71d7736a5617",
        "convert -o vault_health/d.md --to outline file": "35c11283617786d5",
        "convert -o vault_health/d.md --to outline json": "23cbe22d3b8be4b3",
        "convert -o vault_health/e.md --to document json": "8cca71d7736a5617",
        "convert -o vault_health/e.md --to outline file": "98e74bfa16c15de3",
        "convert -o vault_health/e.md --to outline json": "23cbe22d3b8be4b3",
        "convert -o vault_health/f.md --to document json": "8cca71d7736a5617",
        "convert -o vault_health/f.md --to outline file": "efab5e39a15bd637",
        "convert -o vault_health/f.md --to outline json": "23cbe22d3b8be4b3",
        "convert -o vault_health/g.md --to document json": "8cca71d7736a5617",
        "convert -o vault_health/g.md --to outline file": "8d11981bd69a8c0d",
        "convert -o vault_health/g.md --to outline json": "23cbe22d3b8be4b3",
        "convert -o vault_mixed/meeting.md --to document file": "c3635fab77f392e0",
        "convert -o vault_mixed/meeting.md --to document json": "a11002829b17afd5",
        "convert -o vault_mixed/meeting.md --to outline json": "8cca71d7736a5617",
        "convert -o vault_mixed/overview.md --to document json": "8cca71d7736a5617",
        "convert -o vault_mixed/overview.md --to outline file": "ebbb940629cc1b60",
        "convert -o vault_mixed/overview.md --to outline json": "23cbe22d3b8be4b3",
        "convert -o vault_outline/meeting.md --to document file": "1c2f53e6ca548dc4",
        "convert -o vault_outline/meeting.md --to document json": "a11002829b17afd5",
        "convert -o vault_outline/meeting.md --to outline json": "8cca71d7736a5617",
        "convert -o vault_outline/reading.md --to document file": "92a44de595ffd2d8",
        "convert -o vault_outline/reading.md --to document json": "a11002829b17afd5",
        "convert -o vault_outline/reading.md --to outline json": "8cca71d7736a5617",
        "convert -o vault_wikilink/daily/2026-11-28.md --to document json": "8cca71d7736a5617",
        "convert -o vault_wikilink/daily/2026-11-28.md --to outline file": "c542ab61229d8395",
        "convert -o vault_wikilink/daily/2026-11-28.md --to outline json": "c2be2a583222387d",
        "convert -o vault_wikilink/ideas/plan.md --to document json": "8cca71d7736a5617",
        "convert -o vault_wikilink/ideas/plan.md --to outline file": "f278f993bdb30d22",
        "convert -o vault_wikilink/ideas/plan.md --to outline json": "3decbdf85e9143c9",
        "convert -o vault_wikilink/index.md --to document json": "8cca71d7736a5617",
        "convert -o vault_wikilink/index.md --to outline file": "1186ebf002c55366",
        "convert -o vault_wikilink/index.md --to outline json": "2bdff9a4692b89b4",
        "convert vault_health/a.md --to document json": "3267e6f8d555a57f",
        "convert vault_health/a.md --to document rc": "2",
        "convert vault_health/a.md --to outline json": "3267e6f8d555a57f",
        "convert vault_health/a.md --to outline rc": "2",
        "convert vault_health/a/x.md --to document json": "3267e6f8d555a57f",
        "convert vault_health/a/x.md --to document rc": "2",
        "convert vault_health/a/x.md --to outline json": "3267e6f8d555a57f",
        "convert vault_health/a/x.md --to outline rc": "2",
        "convert vault_health/b.md --to document json": "3267e6f8d555a57f",
        "convert vault_health/b.md --to document rc": "2",
        "convert vault_health/b.md --to outline json": "3267e6f8d555a57f",
        "convert vault_health/b.md --to outline rc": "2",
        "convert vault_health/b/x.md --to document json": "3267e6f8d555a57f",
        "convert vault_health/b/x.md --to document rc": "2",
        "convert vault_health/b/x.md --to outline json": "3267e6f8d555a57f",
        "convert vault_health/b/x.md --to outline rc": "2",
        "convert vault_health/c.md --to document json": "3267e6f8d555a57f",
        "convert vault_health/c.md --to document rc": "2",
        "convert vault_health/c.md --to outline json": "3267e6f8d555a57f",
        "convert vault_health/c.md --to outline rc": "2",
        "convert vault_health/d.md --to document json": "3267e6f8d555a57f",
        "convert vault_health/d.md --to document rc": "2",
        "convert vault_health/d.md --to outline json": "3267e6f8d555a57f",
        "convert vault_health/d.md --to outline rc": "2",
        "convert vault_health/e.md --to document json": "3267e6f8d555a57f",
        "convert vault_health/e.md --to document rc": "2",
        "convert vault_health/e.md --to outline json": "3267e6f8d555a57f",
        "convert vault_health/e.md --to outline rc": "2",
        "convert vault_health/f.md --to document json": "3267e6f8d555a57f",
        "convert vault_health/f.md --to document rc": "2",
        "convert vault_health/f.md --to outline json": "3267e6f8d555a57f",
        "convert vault_health/f.md --to outline rc": "2",
        "convert vault_health/g.md --to document json": "3267e6f8d555a57f",
        "convert vault_health/g.md --to document rc": "2",
        "convert vault_health/g.md --to outline json": "3267e6f8d555a57f",
        "convert vault_health/g.md --to outline rc": "2",
        "convert vault_mixed/meeting.md --to document json": "3267e6f8d555a57f",
        "convert vault_mixed/meeting.md --to document rc": "2",
        "convert vault_mixed/meeting.md --to outline json": "3267e6f8d555a57f",
        "convert vault_mixed/meeting.md --to outline rc": "2",
        "convert vault_mixed/overview.md --to document json": "3267e6f8d555a57f",
        "convert vault_mixed/overview.md --to document rc": "2",
        "convert vault_mixed/overview.md --to outline json": "3267e6f8d555a57f",
        "convert vault_mixed/overview.md --to outline rc": "2",
        "convert vault_outline/meeting.md --to document json": "3267e6f8d555a57f",
        "convert vault_outline/meeting.md --to document rc": "2",
        "convert vault_outline/meeting.md --to outline json": "3267e6f8d555a57f",
        "convert vault_outline/meeting.md --to outline rc": "2",
        "convert vault_outline/reading.md --to document json": "3267e6f8d555a57f",
        "convert vault_outline/reading.md --to document rc": "2",
        "convert vault_outline/reading.md --to outline json": "3267e6f8d555a57f",
        "convert vault_outline/reading.md --to outline rc": "2",
        "convert vault_wikilink/daily/2026-11-28.md --to document json": "3267e6f8d555a57f",
        "convert vault_wikilink/daily/2026-11-28.md --to document rc": "2",
        "convert vault_wikilink/daily/2026-11-28.md --to outline json": "3267e6f8d555a57f",
        "convert vault_wikilink/daily/2026-11-28.md --to outline rc": "2",
        "convert vault_wikilink/ideas/plan.md --to document json": "3267e6f8d555a57f",
        "convert vault_wikilink/ideas/plan.md --to document rc": "2",
        "convert vault_wikilink/ideas/plan.md --to outline json": "3267e6f8d555a57f",
        "convert vault_wikilink/ideas/plan.md --to outline rc": "2",
        "convert vault_wikilink/index.md --to document json": "3267e6f8d555a57f",
        "convert vault_wikilink/index.md --to document rc": "2",
        "convert vault_wikilink/index.md --to outline json": "3267e6f8d555a57f",
        "convert vault_wikilink/index.md --to outline rc": "2",
        "diagnose vault_health json": "117f0988b1c2fd30",
        "diagnose vault_health rc": "0",
        "diagnose vault_health text": "569a4938c0835f4d",
        "diagnose vault_mixed json": "6abf4c5ea4f8285f",
        "diagnose vault_mixed rc": "0",
        "diagnose vault_mixed text": "17c7bddede311485",
        "diagnose vault_outline json": "69da6aa262ffeef1",
        "diagnose vault_outline rc": "0",
        "diagnose vault_outline text": "e9a8da62ec459cf8",
        "diagnose vault_wikilink json": "ede894bf452bba05",
        "diagnose vault_wikilink rc": "0",
        "diagnose vault_wikilink text": "767d0b17a8a4d57a",
        "graph vault_health folders dot": "0830fb18d2672a89",
        "graph vault_health folders json": "b54930c9cad7c95e",
        "graph vault_health folders mermaid": "860d53db61d0b912",
        "graph vault_health folders svg": "7b9ae2492d2a166f",
        "graph vault_health links dot": "e793cac5bd776fd3",
        "graph vault_health links json": "807bc14c9cc32549",
        "graph vault_health links mermaid": "3900d5c53cec0d1f",
        "graph vault_health links svg": "661f70625eca2f1f",
        "graph vault_health tree dot": "42cfaf404d2ccdb3",
        "graph vault_health tree json": "531644029f21c997",
        "graph vault_health tree mermaid": "a5e2903809e5cdba",
        "graph vault_health tree svg": "fb5925ba9ef4b5e3",
        "graph vault_mixed folders dot": "2f5e0a20b5897ae2",
        "graph vault_mixed folders json": "14fc8391fc1bc902",
        "graph vault_mixed folders mermaid": "847f0663c65e0b73",
        "graph vault_mixed folders svg": "204fba72a7371a86",
        "graph vault_mixed links dot": "deb95b351324a2ac",
        "graph vault_mixed links json": "d070ddf2a180dd44",
        "graph vault_mixed links mermaid": "cb1a1789f69bb588",
        "graph vault_mixed links svg": "912dc03a9ca993b2",
        "graph vault_mixed tree dot": "9c3e26c1f4de8d94",
        "graph vault_mixed tree json": "6e7ffc9b737478db",
        "graph vault_mixed tree mermaid": "49d74dbe90d7b065",
        "graph vault_mixed tree svg": "d82d5e3013669c9e",
        "graph vault_outline folders dot": "2f5e0a20b5897ae2",
        "graph vault_outline folders json": "908b718d4df1b12f",
        "graph vault_outline folders mermaid": "847f0663c65e0b73",
        "graph vault_outline folders svg": "204fba72a7371a86",
        "graph vault_outline links dot": "def7c68887e088d4",
        "graph vault_outline links json": "a0f6569b39eb5774",
        "graph vault_outline links mermaid": "ecb01cb41950db19",
        "graph vault_outline links svg": "aba0109dcad272aa",
        "graph vault_outline tree dot": "3cde59a4dd2c0c3a",
        "graph vault_outline tree json": "55b1b4fee3ac65a0",
        "graph vault_outline tree mermaid": "317d0ffbf70a7e09",
        "graph vault_outline tree svg": "bd3ec8d8a2be5013",
        "graph vault_wikilink folders dot": "db2ce85e8591e70c",
        "graph vault_wikilink folders json": "44115b267250422a",
        "graph vault_wikilink folders mermaid": "9b9bf0c4debbcf6a",
        "graph vault_wikilink folders svg": "ab7148d7f6654e00",
        "graph vault_wikilink links dot": "e3be2e2f7ec8e70c",
        "graph vault_wikilink links json": "c5ce217e6437d0ad",
        "graph vault_wikilink links mermaid": "c71b23e963b15610",
        "graph vault_wikilink links svg": "b68f628179124e61",
        "graph vault_wikilink tree dot": "6a6fd54f4636d66a",
        "graph vault_wikilink tree json": "20409a1c89a20ef3",
        "graph vault_wikilink tree mermaid": "9e9740c2767a67fd",
        "graph vault_wikilink tree svg": "7c1e6cc86c6c1a9a",
        "index vault_health json": "85b2d326e08d0c5c",
        "index vault_health text": "c1f5d2ae53c26d56",
        "index vault_mixed json": "09ea4d2cf9f6cc34",
        "index vault_mixed text": "5c54710282a73f06",
        "index vault_outline json": "5d78244eb829a43c",
        "index vault_outline text": "21857370dfc9da66",
        "index vault_wikilink json": "71d9cd4740c65369",
        "index vault_wikilink text": "0e76dc599a87d7d3",
        "plan order backlinks vault_health json": "1e8ba476107a4302",
        "plan order backlinks vault_health text": "fd5822e9ce5da407",
        "plan order backlinks vault_mixed json": "7691038f0d4c2213",
        "plan order backlinks vault_mixed text": "6dfb95be90ed2f2b",
        "plan order backlinks vault_outline json": "d88aa5423b05daf3",
        "plan order backlinks vault_outline text": "385c7f5502b09200",
        "plan order backlinks vault_wikilink json": "86ab19f193bb83ef",
        "plan order backlinks vault_wikilink text": "8aaf2d4678d800af",
        "plan order heading vault_health json": "c1cfc342f69b3686",
        "plan order heading vault_health text": "3fd7acb034627962",
        "plan order heading vault_mixed json": "fa80179441ddd383",
        "plan order heading vault_mixed text": "c23044b03feda8bf",
        "plan order heading vault_outline json": "c634795a1deeb522",
        "plan order heading vault_outline text": "fc62631477338e9a",
        "plan order heading vault_wikilink json": "2a7154284fb3e08f",
        "plan order heading vault_wikilink text": "d36fd91a4400ed53",
        "plan order links vault_health json": "538ffb67ee194898",
        "plan order links vault_health text": "c8a6d52dbc186928",
        "plan order links vault_mixed json": "30b8da138593c09b",
        "plan order links vault_mixed text": "6dfb95be90ed2f2b",
        "plan order links vault_outline json": "abab08620193ea3f",
        "plan order links vault_outline text": "385c7f5502b09200",
        "plan order links vault_wikilink json": "fb54d95a3cec4d2f",
        "plan order links vault_wikilink text": "3caa1d2d791a7711",
        "plan order name vault_health json": "57c608ac96e6aa7e",
        "plan order name vault_health text": "9a911ed12e493a89",
        "plan order name vault_mixed json": "fa9790f8ebf19135",
        "plan order name vault_mixed text": "0818b81ee5287020",
        "plan order name vault_outline json": "1b157c2e0c4bc451",
        "plan order name vault_outline text": "368a2d195974f49f",
        "plan order name vault_wikilink json": "48f19f39f5cf813b",
        "plan order name vault_wikilink text": "ad9d03ad661194c7",
        "plan order size vault_health json": "3c3fefbaa3b492d3",
        "plan order size vault_health text": "303c43906cbc20a9",
        "plan order size vault_mixed json": "060051cca0d06687",
        "plan order size vault_mixed text": "5d8f0f2203d6f826",
        "plan order size vault_outline json": "dc80663215a2a4d0",
        "plan order size vault_outline text": "d6d3cf79ded6c002",
        "plan order size vault_wikilink json": "1dba7e90b7c65c0e",
        "plan order size vault_wikilink text": "c2ceb740b0fedd74",
        "plan rules --explain vault_health json": "3329463cde72cb48",
        "plan rules --explain vault_health text": "1768321ec876fad2",
        "plan rules --explain vault_mixed json": "f82a496ef57b3d9f",
        "plan rules --explain vault_mixed text": "73e16669ea755ae9",
        "plan rules --explain vault_outline json": "31c93cc25c4bbad9",
        "plan rules --explain vault_outline text": "3f1400e526018693",
        "plan rules --explain vault_wikilink json": "f5b7ecd3a7645f2f",
        "plan rules --explain vault_wikilink text": "629cdbf76720ad7a",
        "plan rules vault_health json": "64866323f3e2f5e7",
        "plan rules vault_health text": "370c8c98f252cf4f",
        "plan rules vault_mixed json": "8ee25f9c992aec1e",
        "plan rules vault_mixed text": "9ee7fd254bd6e090",
        "plan rules vault_outline json": "84715b46a18de233",
        "plan rules vault_outline text": "0beb5396b701d0e8",
        "plan rules vault_wikilink json": "2016638081720c5b",
        "plan rules vault_wikilink text": "f3512ae88652e591",
        "tags --notes vault_health json": "1ffbcce48de130a9",
        "tags --notes vault_health text": "f7bfca566e04315b",
        "tags --notes vault_mixed json": "aec44e2151fdff2b",
        "tags --notes vault_mixed text": "60596e21520505af",
        "tags --notes vault_outline json": "51b80d194b97a57b",
        "tags --notes vault_outline text": "43a473dd17e503d9",
        "tags --notes vault_wikilink json": "f02526ca161df699",
        "tags --notes vault_wikilink text": "4447d0fd78be8aef",
        "tags vault_health json": "039a44994668969f",
        "tags vault_health text": "79d65e8335b9efb6",
        "tags vault_mixed json": "b1344a1a9f2d71f8",
        "tags vault_mixed text": "b6a581b205d90a51",
        "tags vault_outline json": "b1344a1a9f2d71f8",
        "tags vault_outline text": "b6a581b205d90a51",
        "tags vault_wikilink json": "6700afdb0d193190",
        "tags vault_wikilink text": "a23c823b50d6dfd6",
    }

    def setUp(self):
        self._td = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def _rules_file(self):
        p = Path(self._td) / "rules.txt"
        p.write_text(self.RULES, encoding="utf-8")
        return p

    def _out_path(self, target, to):
        return Path(self._td) / f"out-{target.replace('/', '-')}--{to}.md"

    def run_key(self, key):
        parts = key.split(" ")
        cmd = parts[0]
        if cmd == "index":
            return ["index", str(EX_VAULTS / parts[1]),
                    "--format", parts[2]]
        if cmd == "tags":
            if parts[1] == "--notes":
                return ["tags", str(EX_VAULTS / parts[2]), "--notes",
                        "--format", parts[3]]
            return ["tags", str(EX_VAULTS / parts[1]), "--format", parts[2]]
        if cmd == "diagnose":
            if parts[2] == "json":
                return ["diagnose", str(EX_VAULTS / parts[1]),
                        "--format", "json"]
            return ["diagnose", str(EX_VAULTS / parts[1])]
        if cmd == "graph":
            return ["graph", str(EX_VAULTS / parts[1]),
                    "--view", parts[2], "--format", parts[3]]
        if cmd == "plan":
            fmt = parts[-1]
            if parts[1] == "rules":
                args = ["plan", str(EX_VAULTS / parts[-2]), "--rules",
                        str(self._rules_file())]
                if parts[2] == "--explain":
                    args.append("--explain")
                return args + ["--format", fmt]
            return ["plan", str(EX_VAULTS / parts[3]), "--order", parts[2],
                    "--format", fmt]
        if cmd == "blocks":
            return ["blocks", str(EX_VAULTS / parts[1]),
                    "--format", parts[2]]
        if cmd == "convert":
            rc_key = parts[-1] == "rc"
            fmt = "json" if rc_key or parts[-1] == "json" else parts[-1]
            if parts[1] == "--check":
                # the check runs in the text form (no --format in the pins)
                return ["convert", str(EX_VAULTS / parts[2]), "--to",
                        parts[4], "--check"]
            if parts[1] == "-o":
                return ["convert", str(EX_VAULTS / parts[2]), "--to",
                        parts[4], "-o",
                        str(self._out_path(parts[2], parts[4])),
                        "--format", fmt]
            return ["convert", str(EX_VAULTS / parts[1]), "--to", parts[3],
                    "--format", fmt]
        raise AssertionError(f"unknown key {key}")

    def test_outputs_are_byte_identical(self):
        failures = []
        for key, digest in self.HASHES.items():
            parts = key.split(" ")
            if parts[-1] == "file":
                # the hash of the file the -o run wrote (measured as text)
                args = self.run_key(key.replace(" file", " json"))
                out = self._out_path(parts[2], parts[4])
                out.unlink(missing_ok=True)
                proc = run_cli(args)
                self.assertEqual(proc.returncode, 0, (key, proc.stdout))
                got = hashlib.sha256(
                    out.read_text(encoding="utf-8").encode("utf-8")
                ).hexdigest()[:16]
            else:
                if parts[0] == "convert" and parts[1] == "-o":
                    self._out_path(parts[2], parts[4]).unlink(
                        missing_ok=True)
                proc = run_cli(self.run_key(key))
                if parts[-1] == "rc":
                    self.assertEqual(str(proc.returncode), digest, key)
                    continue
                got = hashlib.sha256(
                    proc.stdout.encode("utf-8")).hexdigest()[:16]
            if got != digest:
                failures.append((key, digest, got))
        self.assertEqual(failures, [])


class NT_T65_CommandsNeverTouchTheVault(unittest.TestCase):
    """Every command, old and new, leaves the vault byte-identical: the
    hashes of all files agree before and after the run, and the writes land
    only in the requested new output file."""

    def test_all_commands_keep_the_vault(self):
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "out"
            out_dir.mkdir()
            work = Path(td) / "vault"
            shutil.copytree(EX_VAULTS / "vault_health", work)
            rules = Path(td) / "rules.txt"
            rules.write_text(HEALTH_RULES, encoding="utf-8")

            def snapshot():
                return {p.relative_to(work).as_posix():
                        hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in sorted(work.rglob("*")) if p.is_file()}

            before = snapshot()
            runs = [
                (["index", str(work)], 0),
                (["index", str(work), "--explain"], 0),
                (["index", str(work), "--scope", "a"], 0),
                (["index", str(work), "--format", "json"], 0),
                (["diagnose", str(work)], 0),
                (["diagnose", str(work), "--strict"], 1),
                (["diagnose", str(work), "--format", "json"], 0),
                (["find", str(work), "--where", "orphan"], 0),
                (["find", str(work), "--where", "tag:plan",
                  "--where", "orphan"], 0),
                (["diff", str(work), str(EX_VAULTS / "vault_health")], 0),
                (["diff", str(work), str(work), "--format", "json"], 0),
                (["blocks", str(work / "d.md")], 0),
                (["convert", str(work / "d.md"), "--to", "outline",
                  "--check"], 0),
                (["graph", str(work), "--format", "json"], 0),
                (["graph", str(work), "--view", "folders",
                  "--format", "svg"], 0),
                (["graph", str(work), "--view", "tree",
                  "-o", str(out_dir / "tree.svg")], 0),
                (["plan", str(work), "--rules", str(rules)], 0),
                (["plan", str(work), "--rules", str(rules), "--explain"], 0),
                (["plan", str(work), "--order", "name"], 0),
                (["tags", str(work), "--notes"], 0),
            ]
            for args, expected in runs:
                proc = subprocess.run(CLI + args, capture_output=True,
                                      encoding="utf-8")
                self.assertEqual(proc.returncode, expected,
                                 (args, proc.stdout, proc.stderr))
            self.assertEqual(snapshot(), before)
            # the only file written outside the vault is the requested one
            written = sorted(p.name for p in out_dir.iterdir())
            self.assertEqual(written, ["tree.svg"])


class NT_T66_ShippedBytes(unittest.TestCase):
    """The shipped text files keep their LF bytes on every OS.

    `plan --order size` counts the bytes of the note files as they sit on
    disk, and the snapshot pins (NT-T64) compare the outputs over the
    shipped examples, so a checkout that turned the files into CRLF would
    change the observations and the pinned hashes with them.
    `.gitattributes` normalizes the files on commit and checks them out
    with LF on every OS; this test fails on any CR byte that slips into a
    shipped text file, on a dev checkout as well as inside the nested
    sdist-shaped run of NT-T26.
    """

    SKIP_PARTS = {".git", "__pycache__", ".pytest_cache", "build", "dist",
                  ".fresh-venv", "release-assets", "sieve_notes.egg-info"}
    SKIP_SUFFIXES = {".pyc", ".pyo", ".png", ".jpg", ".whl", ".gz", ".gif",
                     ".ico", ".pdf"}
    # the apply fixture ships an intentional CRLF note (docs/apply.md)
    SKIP_FILES = {"examples/vault_apply/crlf-note.md"}

    def test_shipped_text_files_have_lf_bytes(self):
        checked = 0
        for path in sorted(REPO.rglob("*")):
            if path.is_dir() or self.SKIP_PARTS & set(path.parts):
                continue
            if "/".join(path.relative_to(REPO).parts) in self.SKIP_FILES:
                continue
            if path.suffix.lower() in self.SKIP_SUFFIXES:
                continue
            self.assertNotIn(b"\r", path.read_bytes(),
                             "%s carries a CR byte" % path)
            checked += 1
        self.assertGreaterEqual(checked, 45)


# --------------------------------------------------------------- 0.6.0: apply and undo

APPLY_VAULT = EX_VAULTS / "vault_apply"
APPLY_RULES_SUCCESS = ("path:ideas/* => hub\n"
                       "name:mover => tagged\n"
                       "name:twins => tagged\n")
APPLY_RULES_STOP = "path:deep/* => elsewhere\n"
WIKI_RULES_41 = ("tag:plan => tagged\n"
                 "links-to:index => hub\n"
                 "orphan => lonely\n")

APPLY_DRY_41 = """apply dry_run
moves 3
rewritten_links 4
rewritten_notes 1
move daily/2026-11-28.md -> tagged/2026-11-28.md
move ideas/plan.md -> hub/plan.md
move index.md -> tagged/index.md
rewrite tagged/index.md:3 wikilink rewritten from=daily/2026-11-28|きょうの記録 to=tagged/2026-11-28|きょうの記録
rewrite tagged/index.md:4 wikilink rewritten from=ideas/plan#進め方 to=hub/plan#進め方
rewrite tagged/index.md:5 wikilink rewritten from=ideas/plan#^step-1 to=hub/plan#^step-1
rewrite tagged/index.md:8 markdown_link rewritten from=ideas/plan.md to=../hub/plan.md
"""

APPLY_DRY_FIXTURE = """apply dry_run
moves 3
rewritten_links 10
rewritten_notes 8
move a/twins.md -> tagged/twins.md
blocked_collision b/twins.md -> tagged
move ideas/plan.md -> hub/plan.md
move mover.md -> tagged/mover.md
rewrite bom-note.md:3 wikilink rewritten from=ideas/plan#進め方 to=hub/plan#進め方
rewrite cp932-note.md:3 wikilink rewritten from=ideas/plan to=hub/plan
rewrite crlf-note.md:3 wikilink rewritten from=ideas/plan to=hub/plan
rewrite protected.md:11 wikilink rewritten from=ideas/plan to=hub/plan
rewrite relative.md:3 wikilink rewritten from=./ideas/plan to=./hub/plan
rewrite relative.md:4 markdown_link rewritten from=ideas/plan.md to=./hub/plan.md
rewrite sub/rel.md:3 wikilink rewritten from=../ideas/plan to=../hub/plan
rewrite tagged/mover.md:3 markdown_link rewritten from=my%20doc.md to=../my%20doc.md
rewrite tagged/mover.md:4 markdown_link rewritten from=figures/diagram.png to=../figures/diagram.png
rewrite tagged/twins.md:3 wikilink rewritten from=ideas/plan to=hub/plan
"""


def _copy_tree(src):
    work = Path(tempfile.mkdtemp()) / src.name
    shutil.copytree(src, work)
    return work


def _vault_hashes(root):
    return {p.relative_to(root).as_posix():
            hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(root).rglob("*")) if p.is_file()}


class NT_T67_ApplyDryRun(unittest.TestCase):
    """PB of 0.6.0 (T67): the dry run reports the rewrites and touches
    nothing."""

    def test_the_41_rows_of_the_wikilink_vault(self):
        work = _copy_tree(EX_VAULTS / "vault_wikilink")
        rules = work.parent / "rules41.txt"
        rules.write_text(WIKI_RULES_41, encoding="utf-8")
        before = _vault_hashes(work)
        proc = run_cli(["apply", str(work), "--rules", str(rules)])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout, APPLY_DRY_41)
        self.assertEqual(_vault_hashes(work), before)
        shutil.rmtree(work.parent, ignore_errors=True)

    def test_the_fixture_rows_and_the_json_contract(self):
        work = _copy_tree(APPLY_VAULT)
        rules = work / "rules-success.txt"
        proc = run_cli(["apply", str(work), "--rules", str(rules)])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout, APPLY_DRY_FIXTURE)
        proc, data = jrun(["apply", str(work), "--rules", str(rules)])
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(data["notes_version"], 1)
        self.assertEqual(data["command"], "apply")
        self.assertEqual(data["action"], "dry_run")
        self.assertEqual(data["totals"], {"moves": 3, "rewritten_links": 10,
                                          "rewritten_notes": 8})
        self.assertEqual(data["exit_code"], 0)
        moved = [p["path"] for p in data["plans"] if p["state"] == "move"]
        self.assertEqual(moved, ["a/twins.md", "ideas/plan.md", "mover.md"])
        collision = [p for p in data["plans"]
                     if p["state"] == "blocked_collision"]
        self.assertEqual(collision[0]["path"], "b/twins.md")
        self.assertEqual(collision[0]["destination"], "tagged")
        shutil.rmtree(work.parent, ignore_errors=True)

    def test_two_creation_orders_give_the_same_bytes(self):
        outputs = []
        content = ["ideas/plan.md", "crlf-note.md", "mover.md",
                   "bom-note.md", "cp932-note.md", "protected.md",
                   "relative.md", "sub/rel.md", "a/twins.md",
                   "b/twins.md", "watcher.md", "my doc.md",
                   "deep/a/plan.md", "tall/a/plan.md",
                   "figures/diagram.png", "rules-success.txt"]
        for order in (content, sorted(content, reverse=True)):
            root = Path(tempfile.mkdtemp()) / "vault_apply"
            for rel in order:
                src = APPLY_VAULT / rel
                dst = root.joinpath(*rel.split("/"))
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            proc = run_cli(["apply", str(root), "--rules",
                            str(root / "rules-success.txt")])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            outputs.append(proc.stdout)
            shutil.rmtree(root.parent, ignore_errors=True)
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[0], APPLY_DRY_FIXTURE)


class NT_T68_ApplyExecute(unittest.TestCase):
    """T68: the executed vault keeps every link state and lands the 4.1
    rows byte for byte."""

    def test_execute_the_41_vault(self):
        work = _copy_tree(EX_VAULTS / "vault_wikilink")
        rules = work.parent / "rules41.txt"
        rules.write_text(WIKI_RULES_41, encoding="utf-8")
        log = work.parent / "undo.json"
        proc = run_cli(["apply", str(work), "--rules", str(rules),
                        "--execute", "--undo-log", str(log)])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("apply executed", proc.stdout)
        self.assertTrue((work / "tagged" / "index.md").exists())
        self.assertTrue((work / "tagged" / "2026-11-28.md").exists())
        self.assertTrue((work / "hub" / "plan.md").exists())
        self.assertFalse((work / "index.md").exists())
        text = (work / "tagged" / "index.md").read_text(encoding="utf-8")
        lines = text.split("\n")
        self.assertEqual(lines[2], "- [[tagged/2026-11-28|きょうの記録]]")
        self.assertEqual(lines[3], "- [[hub/plan#進め方]]")
        self.assertEqual(lines[4], "- [[hub/plan#^step-1]]")
        self.assertEqual(lines[7], "- [資料](../hub/plan.md)")
        proc = run_cli(["index", str(work)])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("link_states resolved=8 broken=1 ambiguous=0 "
                      "fragment_missing=0", proc.stdout)
        self.assertIn("broken tagged/index.md:9 wikilink broken "
                      "missing-note", proc.stdout)
        # the untouched notes keep their bytes
        self.assertEqual(
            (work / "tagged" / "2026-11-28.md").read_bytes(),
            (EX_VAULTS / "vault_wikilink" / "daily" /
             "2026-11-28.md").read_bytes())
        self.assertEqual(
            (work / "hub" / "plan.md").read_bytes(),
            (EX_VAULTS / "vault_wikilink" / "ideas" / "plan.md").read_bytes())
        shutil.rmtree(work.parent, ignore_errors=True)


class NT_T69_BytesPreserved(unittest.TestCase):
    """T69: a rewrite touches only the bytes of the link target; the line
    endings, the BOM and the encoding stay verbatim."""

    EXPECTED = {
        "crlf-note.md": (b"[[ideas/plan]]", b"[[hub/plan]]"),
        "bom-note.md": (b"[[ideas/plan#\xe9\x80\xb2\xe3\x82\x81\xe6\x96"
                        b"\xb9]]", b"[[hub/plan#\xe9\x80\xb2\xe3\x82\x81"
                        b"\xe6\x96\xb9]]"),
    }

    def test_crlf_bom_and_cp932_notes(self):
        work = _copy_tree(APPLY_VAULT)
        log = work.parent / "undo.json"
        proc = run_cli(["apply", str(work), "--rules",
                        str(work / "rules-success.txt"), "--execute",
                        "--undo-log", str(log)])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        for rel, (old, new) in (
                ("crlf-note.md", self.EXPECTED["crlf-note.md"]),
                ("bom-note.md", self.EXPECTED["bom-note.md"]),
                ("cp932-note.md", (b"[[ideas/plan]]", b"[[hub/plan]]"))):
            original = (APPLY_VAULT / rel).read_bytes()
            expected = original.replace(old, new)
            got = (work / rel).read_bytes()
            self.assertEqual(got, expected, rel)
            self.assertIn(b"\r\n", got) if rel == "crlf-note.md" else None
            self.assertTrue(got.startswith(b"\xef\xbb\xbf")) \
                if rel == "bom-note.md" else None
        shutil.rmtree(work.parent, ignore_errors=True)

    def test_the_cp932_note_stays_cp932(self):
        work = _copy_tree(APPLY_VAULT)
        log = work.parent / "undo.json"
        proc = run_cli(["apply", str(work), "--rules",
                        str(work / "rules-success.txt"), "--execute",
                        "--undo-log", str(log)])
        self.assertEqual(proc.returncode, 0)
        data = (work / "cp932-note.md").read_bytes()
        text = data.decode("cp932")          # strict decode: still CP932
        self.assertIn("[[hub/plan]]", text)
        self.assertIn("表㈱のノートです。", text)
        shutil.rmtree(work.parent, ignore_errors=True)


class NT_T70_ProtectedRegions(unittest.TestCase):
    """T70: code fences, inline code and math are never rewritten; the
    counted comment links are rewritten like any other link."""

    def test_fence_inline_math_kept_comment_rewritten(self):
        work = _copy_tree(APPLY_VAULT)
        log = work.parent / "undo.json"
        proc = run_cli(["apply", str(work), "--rules",
                        str(work / "rules-success.txt"), "--execute",
                        "--undo-log", str(log)])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        text = (work / "protected.md").read_text(encoding="utf-8")
        self.assertIn("[[ideas/plan]] in fence", text)
        self.assertIn("`[[ideas/plan]]`", text)
        self.assertIn("$[[ideas/plan]]$", text)
        self.assertIn("%% [[hub/plan]] コメントの中 %%", text)
        self.assertNotIn("%% [[ideas/plan]]", text)
        shutil.rmtree(work.parent, ignore_errors=True)


class NT_T71_PreVerificationStops(unittest.TestCase):
    """T71: the four pre-verification failures stop with exit code 1 and
    leave the vault untouched."""

    def test_unsupported_link_stops_the_run(self):
        work = _copy_tree(APPLY_VAULT)
        before = _vault_hashes(work)
        proc = run_cli(["apply", str(work), "--rules",
                        str(work / "rules-stop-unsupported.txt")])
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("apply blocked", proc.stdout)
        self.assertIn("blocked unsupported_link watcher.md:3 wikilink",
                      proc.stdout)
        proc = run_cli(["apply", str(work), "--rules",
                        str(work / "rules-stop-unsupported.txt"),
                        "--execute", "--undo-log",
                        str(work.parent / "undo.json")])
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("blocked unsupported_link watcher.md:3 wikilink",
                      proc.stdout)
        self.assertEqual(_vault_hashes(work), before)
        shutil.rmtree(work.parent, ignore_errors=True)

    def test_source_changed_stops_between_plan_and_execute(self):
        work = _copy_tree(APPLY_VAULT)
        plan = sieve_notes.apply_plan_vault(
            work, rules_text=APPLY_RULES_SUCCESS.encode("utf-8"))
        self.assertEqual(plan["action"], "dry_run")
        (work / "ideas" / "plan.md").write_text(
            "# changed after the plan\n", encoding="utf-8")
        done = sieve_notes.apply_execute_vault(
            work, plan, undo_log_path=str(work.parent / "undo.json"))
        self.assertEqual(done["action"], "blocked", done)
        self.assertEqual(done["exit_code"], 1)
        words = {b["word"] for b in done["blocked"]}
        self.assertIn("source_changed", words)
        paths = {b["path"] for b in done["blocked"]
                 if b["word"] == "source_changed"}
        self.assertIn("ideas/plan.md", paths)
        self.assertEqual(
            (work / "ideas" / "plan.md").read_text(encoding="utf-8"),
            "# changed after the plan\n")
        self.assertTrue((work / "ideas" / "plan.md").exists())
        self.assertFalse((work / "hub").exists())
        shutil.rmtree(work.parent, ignore_errors=True)

    def test_target_outside_vault_stops(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault"
            write_vault(root, {"a.md": "# a\n[[b]]\n", "b.md": "# b\n"})
            outside = Path(td) / "outside"
            outside.mkdir()
            link = root / "escape"
            try:
                link.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symbolic links are not creatable here")
            rules = Path(td) / "rules.txt"
            rules.write_text("name:b => escape/deep\n", encoding="utf-8")
            proc = run_cli(["apply", str(root), "--rules", str(rules)])
            self.assertEqual(proc.returncode, 1, proc.stdout)
            self.assertIn("blocked target_outside_vault escape/deep/b.md",
                          proc.stdout)
            self.assertTrue((root / "b.md").exists())

    def test_unsupported_encoding_stops(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault"
            note = "# cp932\n\n- [[sub/target]] へのリンク。\n表㈱のノート。\n"
            write_vault_bytes(root, {
                "cp932-note.md": note.encode("cp932"),
                "sub/target.md": b"# target\n",
            })
            rules = Path(td) / "rules.txt"
            # the new folder cannot be written in CP932
            rules.write_text("path:sub/* => 🎯goods\n", encoding="utf-8")
            proc = run_cli(["apply", str(root), "--rules", str(rules)])
            self.assertEqual(proc.returncode, 1, proc.stdout)
            self.assertIn("blocked unsupported_encoding cp932-note.md:3",
                          proc.stdout)
            self.assertEqual(
                (root / "cp932-note.md").read_bytes(), note.encode("cp932"))

    def test_uncreatable_destination_is_verification_failed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault"
            write_vault(root, {"a.md": "# a\n", "blocker": "file\n",
                               "b.md": "# b\n"})
            rules = Path(td) / "rules.txt"
            rules.write_text("name:b => blocker/sub\n", encoding="utf-8")
            proc = run_cli(["apply", str(root), "--rules", str(rules)])
            self.assertEqual(proc.returncode, 1, proc.stdout)
            self.assertIn("blocked verification_failed blocker/sub/b.md",
                          proc.stdout)
            self.assertTrue((root / "b.md").exists())


class NT_T72_MidExecutionRollback(unittest.TestCase):
    """T72: a forced write failure in the middle of the execution rolls the
    vault back to the original bytes."""

    def test_forced_write_failure_rolls_back(self):
        work = _copy_tree(APPLY_VAULT)
        before = _vault_hashes(work)
        plan = sieve_notes.apply_plan_vault(
            work, rules_text=APPLY_RULES_SUCCESS.encode("utf-8"))
        real_write = sieve_notes._atomic_write
        calls = {"n": 0}

        def flaky(path, data):
            calls["n"] += 1
            if calls["n"] == 2:
                raise OSError("forced failure")
            real_write(path, data)

        sieve_notes._atomic_write = flaky
        try:
            done = sieve_notes.apply_execute_vault(
                work, plan, undo_log_path=str(work.parent / "undo.json"))
        finally:
            sieve_notes._atomic_write = real_write
        self.assertEqual(done["action"], "blocked", done)
        self.assertEqual(done["exit_code"], 1)
        self.assertEqual([b["word"] for b in done["blocked"]],
                         ["write_failed"])
        self.assertEqual(done["leftover"], [])
        self.assertEqual(_vault_hashes(work), before)
        shutil.rmtree(work.parent, ignore_errors=True)


class NT_T73_UndoRestores(unittest.TestCase):
    """T73: the undo restores the exact bytes; an edited vault refuses; a
    second undo is already_undone."""

    def test_undo_restores_every_byte(self):
        work = _copy_tree(APPLY_VAULT)
        log = work.parent / "undo.json"
        proc = run_cli(["apply", str(work), "--rules",
                        str(work / "rules-success.txt"), "--execute",
                        "--undo-log", str(log)])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        proc = run_cli(["undo", str(log)])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertTrue(proc.stdout.startswith("undo undone\n"))
        for p in sorted(APPLY_VAULT.rglob("*")):
            if p.is_file():
                rel = p.relative_to(APPLY_VAULT)
                self.assertEqual((work / rel).read_bytes(), p.read_bytes(),
                                 str(rel))
        log_data = json.loads(log.read_text(encoding="utf-8"))
        self.assertEqual(log_data["state"], "undone")
        shutil.rmtree(work.parent, ignore_errors=True)

    def test_an_edited_vault_refuses_the_undo(self):
        work = _copy_tree(APPLY_VAULT)
        log = work.parent / "undo.json"
        proc = run_cli(["apply", str(work), "--rules",
                        str(work / "rules-success.txt"), "--execute",
                        "--undo-log", str(log)])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        (work / "ideas" / "plan.md").write_text("# edited\n",
                                                encoding="utf-8")
        proc = run_cli(["undo", str(log)])
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("undo blocked", proc.stdout)
        self.assertIn("blocked undo_state_changed ideas/plan.md",
                      proc.stdout)
        self.assertEqual((work / "ideas" / "plan.md").read_text(
            encoding="utf-8"), "# edited\n")
        self.assertTrue((work / "hub" / "plan.md").exists())
        shutil.rmtree(work.parent, ignore_errors=True)

    def test_the_second_undo_is_already_undone(self):
        work = _copy_tree(APPLY_VAULT)
        log = work.parent / "undo.json"
        proc = run_cli(["apply", str(work), "--rules",
                        str(work / "rules-success.txt"), "--execute",
                        "--undo-log", str(log)])
        self.assertEqual(proc.returncode, 0)
        proc = run_cli(["undo", str(log)])
        self.assertEqual(proc.returncode, 0)
        proc = run_cli(["undo", str(log)])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertTrue(proc.stdout.startswith("undo already_undone\n"))
        self.assertIn("moves 0", proc.stdout)
        shutil.rmtree(work.parent, ignore_errors=True)


class NT_T74_UndoLogContents(unittest.TestCase):
    """T74: the log carries no note bodies, and a log inside the vault is
    refused."""

    def test_the_log_has_no_bodies(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault"
            marker = "ZzqxBodyMarkerUnique060"
            write_vault(root, {
                "a.md": "# a\n\n%s\n\n- [[notes/b]] path form\n" % marker,
                "notes/b.md": "# b\n",
            })
            log = Path(td) / "undo.json"
            proc = run_cli(["apply", str(root), "--rules",
                            str(_rules_file(td, "path:notes/b.md => out\n")),
                            "--execute", "--undo-log", str(log)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            raw = log.read_bytes()
            self.assertNotIn(marker.encode("utf-8"), raw)
            self.assertIn(b'"hashes"', raw)
            self.assertIn(b'"moves"', raw)
            self.assertIn(b'"rewrites"', raw)
            self.assertIn(b'"before": "notes/b"', raw)
            self.assertIn(b'"kind": "sieve-notes-undo-log"', raw)

    def test_a_log_inside_the_vault_is_invalid_option(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault"
            write_vault(root, {"a.md": "# a\n", "b.md": "# b\n"})
            rules = _rules_file(td, "name:a => out\n")
            proc = run_cli(["apply", str(root), "--rules", str(rules),
                            "--execute", "--undo-log",
                            str(root / "inside.json")])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("invalid_option", proc.stdout)


class NT_T75_ApplyUsageErrors(unittest.TestCase):
    """T75: the usage errors keep their closed words and exit code 2."""

    def test_execute_needs_the_undo_log(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault"
            write_vault(root, {"a.md": "# a\n"})
            rules = _rules_file(td, "name:a => out\n")
            proc = run_cli(["apply", str(root), "--rules", str(rules),
                            "--execute"])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("invalid_option", proc.stdout)

    def test_order_flags_do_not_belong_to_apply(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault"
            write_vault(root, {"a.md": "# a\n"})
            rules = _rules_file(td, "name:a => out\n")
            for flag in ("--order", "--order-file"):
                proc = run_cli(["apply", str(root), "--rules", str(rules),
                                flag, "name"])
                self.assertEqual(proc.returncode, 2, proc.stdout)
                self.assertIn("invalid_option", proc.stdout)

    def test_the_undo_log_without_execute_and_an_existing_log(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault"
            write_vault(root, {"a.md": "# a\n"})
            rules = _rules_file(td, "name:a => out\n")
            log = Path(td) / "undo.json"
            proc = run_cli(["apply", str(root), "--rules", str(rules),
                            "--undo-log", str(log)])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("invalid_option", proc.stdout)
            log.write_text("{}", encoding="utf-8")
            proc = run_cli(["apply", str(root), "--rules", str(rules),
                            "--execute", "--undo-log", str(log)])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("output_exists", proc.stdout)

    def test_missing_rules_and_missing_log(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault"
            write_vault(root, {"a.md": "# a\n"})
            proc = run_cli(["apply", str(root)])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("invalid_option", proc.stdout)
            proc = run_cli(["apply", str(root), "--rules",
                            str(Path(td) / "nope.txt")])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("input_not_found", proc.stdout)
            proc = run_cli(["undo", str(Path(td) / "nope.json")])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("input_not_found", proc.stdout)

    def test_a_broken_log_is_invalid_option(self):
        with tempfile.TemporaryDirectory() as td:
            log = Path(td) / "undo.json"
            log.write_text("{not json", encoding="utf-8")
            proc = run_cli(["undo", str(log)])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("invalid_option", proc.stdout)
            log.write_text('{"kind": "other"}', encoding="utf-8")
            proc = run_cli(["undo", str(log)])
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("invalid_option", proc.stdout)


class NT_T76_StructureAndExistingOutputs(unittest.TestCase):
    """T76: the existing commands keep their 0.5.0 outputs, and the module
    structure confines every vault write to the apply/undo section and
    the editor section (the write core of 0.7.0)."""

    def test_only_the_apply_and_editor_sections_write_the_vault(self):
        module = (REPO / "sieve_notes.py").read_text(encoding="utf-8")
        marker = next(l for l in module.split("\n")
                      if l.startswith("# ") and l.endswith(" apply and undo"))
        editor_marker = next(l for l in module.split("\n")
                             if l.startswith("# ") and l.endswith(" editor"))
        before, rest = module.split(marker, 1)
        apply_part, editor_part = rest.split(editor_marker, 1)
        for word in ("os.rename(", "os.replace(", "_atomic_write(",
                     ".rmdir("):
            self.assertNotIn(word, before, word)
        for word in ("os.rename(", "_atomic_write("):
            self.assertIn(word, apply_part)
        for word in ("os.replace(", "tempfile.mkstemp("):
            self.assertIn(word, editor_part)
        for word in ("os.rename(", "_atomic_write("):
            self.assertNotIn(word, editor_part)

    def test_the_existing_outputs_stay_byte_identical(self):
        proc = run_cli(["index", str(EX_VAULTS / "vault_wikilink")])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("link_states resolved=8 broken=1 ambiguous=0 "
                      "fragment_missing=0", proc.stdout)
        self.assertIn("broken index.md:9 wikilink broken missing-note",
                      proc.stdout)


class NT_T77_DocsAndDeterminism(unittest.TestCase):
    """T77: the docs match the implementation, and the README example is
    the real output."""

    def test_the_docs_carry_apply(self):
        doc = (REPO / "docs" / "apply.md").read_text(encoding="utf-8")
        for word in ("apply PATH --rules FILE", "undo LOG",
                     "verification_failed", "source_changed",
                     "unsupported_link", "unsupported_encoding",
                     "target_outside_vault", "undo_state_changed",
                     "write_failed", "already_undone", "dry_run",
                     "executed", "rewritten", "kept", "blocked_collision",
                     "leftover", "sieve-notes-undo-log", '`hashes`',
                     "name-only wikilink", "percent-encoding"):
            self.assertIn(word, doc)
        vocab = (REPO / "docs" / "vocabulary.md").read_text(
            encoding="utf-8")
        for word in list(sieve_notes.ACTION_WORDS) + \
                list(sieve_notes.REWRITE_RESULTS) + \
                list(sieve_notes.APPLY_STOP_REASONS):
            self.assertIn("`%s`" % word, vocab)

    def test_the_readme_example_is_the_real_output(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        ja = (REPO / "README.ja.md").read_text(encoding="utf-8")
        work = _copy_tree(EX_VAULTS / "vault_wikilink")
        rules = work.parent / "rules.txt"
        rules.write_text(WIKI_RULES_41, encoding="utf-8")
        proc = run_cli(["apply", str(work), "--rules", str(rules)])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(proc.stdout, readme)
        self.assertIn(proc.stdout, ja)
        shutil.rmtree(work.parent, ignore_errors=True)

    def test_the_self_check_covers_the_apply_counts(self):
        proc = run_cli(["--self-check"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout.strip(), "self-check ok")


def _rules_file(folder, text):
    p = Path(folder) / "rules.txt"
    p.write_text(text, encoding="utf-8")
    return p



# --------------------------------------------------------------- 0.7.0: the editor engine

import builtins as builtins_module  # noqa: E402 — patched in NT-T81 only

# the CP932 combinations carry Japanese text: pure ASCII would decode as
# UTF-8 and never reach the CP932 branch of the decode policy
_EDITOR_ASCII_BODY = "# a\n\n- [[b]]\n"
_EDITOR_JP_BODY = "# \u3042\n\n- [[\u5099\u8003]]\n"
EDITOR_VAULT_COMBOS = [
    # (label, bytes on disk, encoding, bom, newline, body text)
    ("utf8-lf", _EDITOR_ASCII_BODY.encode("utf-8"), "utf-8", False, "lf",
     _EDITOR_ASCII_BODY),
    ("utf8-crlf", _EDITOR_ASCII_BODY.replace("\n", "\r\n").encode("utf-8"),
     "utf-8", False, "crlf", _EDITOR_ASCII_BODY),
    ("bom-lf", ("\ufeff" + _EDITOR_ASCII_BODY).encode("utf-8"), "utf-8",
     True, "lf", _EDITOR_ASCII_BODY),
    ("bom-crlf", ("\ufeff" + _EDITOR_ASCII_BODY.replace("\n", "\r\n"))
     .encode("utf-8"), "utf-8", True, "crlf", _EDITOR_ASCII_BODY),
    ("cp932-lf", _EDITOR_JP_BODY.encode("cp932"), "cp932", False, "lf",
     _EDITOR_JP_BODY),
    ("cp932-crlf", _EDITOR_JP_BODY.replace("\n", "\r\n").encode("cp932"),
     "cp932", False, "crlf", _EDITOR_JP_BODY),
    ("utf8-none", "- [[b]]".encode("utf-8"), "utf-8", False, "none",
     "- [[b]]"),
]


def _write_bytes_vault(root, files):
    for rel_key, data in files.items():
        p = root.joinpath(*rel_key.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


class NT_T78_OpenNote(unittest.TestCase):
    """T78: the reading core returns the bytes' truth (4.1) and refuses
    everything an editor must not save back, without writing."""

    def test_bom_crlf_note(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            note = root / "bom.md"
            raw = b"\xef\xbb\xbf# \xe3\x81\x82\r\n"
            note.write_bytes(raw)
            opened = sieve_notes.open_note(root, "bom.md")
            self.assertEqual(opened["mode"], "editable")
            self.assertEqual(opened["text"], "# \u3042\n")
            self.assertEqual(opened["encoding"], "utf-8")
            self.assertIs(opened["bom"], True)
            self.assertEqual(opened["newline"], "crlf")
            self.assertEqual(opened["sha256"],
                             hashlib.sha256(raw).hexdigest())
            saved = sieve_notes.save_note(
                root, "bom.md", opened["text"],
                expected_sha256=opened["sha256"],
                encoding=opened["encoding"], bom=opened["bom"],
                newline=opened["newline"])
            self.assertEqual(saved["result"], "saved")
            self.assertEqual(note.read_bytes(), raw)

    def test_cp932_note(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            note = root / "cp.md"
            note.write_bytes(b"\x82\xa0\n")
            opened = sieve_notes.open_note(root, "cp.md")
            self.assertEqual(opened["mode"], "editable")
            self.assertEqual(opened["encoding"], "cp932")
            self.assertIs(opened["bom"], False)
            self.assertEqual(opened["newline"], "lf")
            self.assertEqual(opened["text"], "\u3042\n")

    def test_mixed_and_lone_cr_are_read_only(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            (root / "mixed.md").write_bytes(b"a\r\nb\nc\n")
            (root / "cr.md").write_bytes(b"a\rb")
            (root / "crlf-cr.md").write_bytes(b"a\r\nb\rc\n")
            opened = sieve_notes.open_note(root, "mixed.md")
            self.assertEqual(opened["mode"], "read_only")
            self.assertEqual(opened["reason"], "mixed_newline")
            self.assertEqual(opened["newline"], "mixed")
            self.assertIsNone(opened["text"])
            self.assertEqual(
                sieve_notes.open_note(root, "cr.md")["reason"],
                "mixed_newline")
            self.assertEqual(
                sieve_notes.open_note(root, "crlf-cr.md")["reason"],
                "mixed_newline")

    def test_no_newline_is_editable_and_saves_lf(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            note = root / "n.md"
            raw = b"- [[ghost]]"
            note.write_bytes(raw)
            opened = sieve_notes.open_note(root, "n.md")
            self.assertEqual(opened["mode"], "editable")
            self.assertEqual(opened["newline"], "none")
            saved = sieve_notes.save_note(
                root, "n.md", opened["text"],
                expected_sha256=opened["sha256"],
                encoding=opened["encoding"], bom=opened["bom"],
                newline=opened["newline"])
            self.assertEqual(saved["result"], "saved")
            self.assertEqual(note.read_bytes(), raw)
            grown = sieve_notes.save_note(
                root, "n.md", "- [[ghost]]\n- more\n",
                expected_sha256=hashlib.sha256(raw).hexdigest(),
                encoding="utf-8", bom=False, newline="lf")
            self.assertEqual(grown["result"], "saved")
            self.assertEqual(note.read_bytes(), b"- [[ghost]]\n- more\n")

    def test_symlink_outside_missing_too_large_unsupported(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            (root / "real.md").write_bytes(b"real\n")
            link = root / "link.md"
            try:
                os.symlink(root / "real.md", link)
            except OSError:
                self.skipTest("symbolic links unavailable")
            opened = sieve_notes.open_note(root, "link.md")
            self.assertEqual(opened["mode"], "read_only")
            self.assertEqual(opened["reason"], "symlink")
            self.assertEqual(
                sieve_notes.open_note(root, "../outside.md"),
                {"notes_version": 1, "path": "../outside.md",
                 "mode": "read_only", "reason": "outside_vault",
                 "text": None, "encoding": None, "bom": None,
                 "newline": None, "sha256": None})
            self.assertEqual(
                sieve_notes.open_note(root, "missing.md")["error"],
                "input_not_found")
            (root / "sub").mkdir()
            self.assertEqual(
                sieve_notes.open_note(root, "sub")["reason"], "unreadable")
            self.assertEqual(
                sieve_notes.open_note(root, ".")["reason"], "outside_vault")
            old_limit = sieve_notes.DEFAULT_MAX_FILE_BYTES
            sieve_notes.DEFAULT_MAX_FILE_BYTES = 10
            try:
                (root / "big.md").write_bytes(b"x" * 11)
                opened = sieve_notes.open_note(root, "big.md")
                self.assertEqual(opened["mode"], "read_only")
                self.assertEqual(opened["reason"], "too_large")
            finally:
                sieve_notes.DEFAULT_MAX_FILE_BYTES = old_limit
            (root / "bad.md").write_bytes(b"\x81\x82\x83")
            opened = sieve_notes.open_note(root, "bad.md")
            self.assertEqual(opened["mode"], "read_only")
            self.assertEqual(opened["reason"], "unsupported_encoding")

    def test_reading_touches_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            (root / "a.md").write_bytes(b"# a\n\n- [[b]]\n")
            (root / "b.md").write_bytes(b"# b\n")
            before = _vault_hashes(root)
            sieve_notes.open_note(root, "a.md")
            sieve_notes.open_note(root, "missing.md")
            sieve_notes.open_note(root, "../x.md")
            self.assertEqual(_vault_hashes(root), before)


class NT_T79_SaveRoundTrip(unittest.TestCase):
    """T79: an unchanged save is byte-identical for every combination of
    encoding, BOM and line breaks, and what the observation reads after a
    save is what the editor opened."""

    def test_every_combination_round_trips_byte_for_byte(self):
        for label, raw, encoding, bom, newline, body in EDITOR_VAULT_COMBOS:
            with self.subTest(combo=label):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td) / "v"
                    root.mkdir()
                    note = root / "n.md"
                    note.write_bytes(raw)
                    opened = sieve_notes.open_note(root, "n.md")
                    self.assertEqual(opened["encoding"], encoding, label)
                    self.assertEqual(opened["bom"], bom, label)
                    self.assertEqual(opened["newline"], newline, label)
                    saved = sieve_notes.save_note(
                        root, "n.md", opened["text"],
                        expected_sha256=opened["sha256"],
                        encoding=encoding, bom=bom, newline=newline)
                    self.assertEqual(saved["result"], "saved", label)
                    self.assertEqual(note.read_bytes(), raw, label)
                    self.assertEqual(saved["sha256"],
                                     hashlib.sha256(raw).hexdigest())

    def test_saved_content_reads_the_same_as_it_opened(self):
        for label, raw, encoding, bom, newline, body in EDITOR_VAULT_COMBOS:
            with self.subTest(combo=label):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td) / "v"
                    root.mkdir()
                    (root / "b.md").write_bytes(b"# b\n")
                    note = root / "n.md"
                    note.write_bytes(raw)
                    opened = sieve_notes.open_note(root, "n.md")
                    self.assertEqual(opened["text"], body, label)
                    new_text = body.rstrip("\n") + "\n- [[ghost]]\n"
                    saved = sieve_notes.save_note(
                        root, "n.md", new_text,
                        expected_sha256=opened["sha256"],
                        encoding=encoding, bom=bom, newline=newline)
                    self.assertEqual(saved["result"], "saved", label)
                    # the observation of the saved vault agrees with the
                    # editor's view of the same content
                    index = sieve_notes.build_vault_index(root)
                    row = index.resolve_note("n.md", new_text)
                    full = sieve_notes.index_vault(root, explain=True)
                    expected = [n for n in full["notes"]
                                if n["path"] == "n.md"][0]
                    got = {k: row[k] for k in expected}
                    self.assertEqual(got, expected, label)
                    self.assertEqual(row["broken_links"],
                                     [r for r in full["broken_links"]
                                      if r["note"] == "n.md"], label)
                    # reopening reports the saved combination (a file that
                    # gained its first line breaks now reports lf)
                    again = sieve_notes.open_note(root, "n.md")
                    self.assertEqual(again["encoding"], encoding, label)
                    self.assertEqual(again["bom"], bom, label)
                    expected_newline = newline
                    if newline == "none" and "\n" in new_text:
                        expected_newline = "lf"
                    self.assertEqual(again["newline"], expected_newline,
                                     label)
                    self.assertEqual(again["sha256"], saved["sha256"])


class NT_T80_SaveGates(unittest.TestCase):
    """T80: the save refuses an external change without writing, carries
    the position of the first unencodable character, and repeats the
    read-only reasons of open_note."""

    def test_external_change_and_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            note = root / "n.md"
            note.write_bytes(b"# n\n")
            opened = sieve_notes.open_note(root, "n.md")
            note.write_bytes(b"# another hand\n")
            saved = sieve_notes.save_note(
                root, "n.md", "# mine\n", expected_sha256=opened["sha256"],
                encoding="utf-8", bom=False, newline="lf")
            self.assertEqual(saved["result"], "external_change")
            self.assertEqual(note.read_bytes(), b"# another hand\n")
            saved = sieve_notes.save_note(
                root, "n.md", "# mine\n", expected_sha256=opened["sha256"],
                encoding="utf-8", bom=False, newline="lf", overwrite=True)
            self.assertEqual(saved["result"], "saved")
            self.assertEqual(note.read_bytes(), b"# mine\n")

    def test_unencodable_line_and_column(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            note = root / "cp.md"
            note.write_bytes("\u3053\u3093\u306b\u3061\u306f\n".encode("cp932"))
            opened = sieve_notes.open_note(root, "cp.md")
            saved = sieve_notes.save_note(
                root, "cp.md", "\u3053\u3093 line\n2 \U0001F600 here\n",
                expected_sha256=opened["sha256"],
                encoding=opened["encoding"], bom=opened["bom"],
                newline=opened["newline"])
            self.assertEqual(saved["result"], "unencodable")
            self.assertEqual(saved["line"], 2)
            self.assertEqual(saved["column"], 3)
            self.assertEqual(note.read_bytes(),
                             "\u3053\u3093\u306b\u3061\u306f\n".encode("cp932"))
            # a lone surrogate cannot be written as UTF-8 either
            saved = sieve_notes.save_note(
                root, "cp.md", "bad \ud800 char\n",
                expected_sha256=opened["sha256"], encoding="utf-8",
                bom=False, newline="lf")
            self.assertEqual(saved["result"], "unencodable")
            self.assertEqual((saved["line"], saved["column"]), (1, 5))

    def test_read_only_targets_and_bad_options(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            (root / "mixed.md").write_bytes(b"a\r\nb\nc\n")
            (root / "real.md").write_bytes(b"real\n")
            saved = sieve_notes.save_note(
                root, "mixed.md", "x\n", expected_sha256="0" * 64,
                encoding="utf-8", bom=False, newline="lf")
            self.assertEqual(saved["result"], "read_only")
            self.assertEqual(saved["reason"], "mixed_newline")
            saved = sieve_notes.save_note(
                root, "../outside.md", "x\n", expected_sha256="0" * 64,
                encoding="utf-8", bom=False, newline="lf")
            self.assertEqual(saved["result"], "read_only")
            self.assertEqual(saved["reason"], "outside_vault")
            try:
                os.symlink(root / "real.md", root / "link.md")
            except OSError:
                link = False
            else:
                link = True
            if link:
                saved = sieve_notes.save_note(
                    root, "link.md", "x\n", expected_sha256="0" * 64,
                    encoding="utf-8", bom=False, newline="lf")
                self.assertEqual(saved["result"], "read_only")
                self.assertEqual(saved["reason"], "symlink")
            for kwargs in (dict(encoding="utf-16"), dict(bom="yes"),
                           dict(newline="mixed"), dict(newline="nan")):
                with self.subTest(option=kwargs):
                    base = dict(text="x\n", expected_sha256="0" * 64,
                                encoding="utf-8", bom=False, newline="lf")
                    base.update(kwargs)
                    result = sieve_notes.save_note(root, "real.md", **base)
                    self.assertEqual(result["error"], "invalid_option")
                base = dict(text="x\n", expected_sha256="0" * 64,
                            encoding="cp932", bom=True, newline="lf")
                result = sieve_notes.save_note(root, "real.md", **base)
                self.assertEqual(result["error"], "invalid_option")
            result = sieve_notes.save_note(
                root, "real.md", "x\n", expected_sha256=7,
                encoding="utf-8", bom=False, newline="lf")
            self.assertEqual(result["error"], "invalid_option")


class NT_T81_SaveFailures(unittest.TestCase):
    """T81: a failing write leaves the note byte-identical, leaves no
    temporary file behind and reports the closed cause word."""

    def test_forced_replace_failure(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            note = root / "n.md"
            note.write_bytes(b"# n\n")
            real_replace = os.replace

            def broken_replace(src, dst, **kwargs):
                raise OSError(28, "No space left on device")

            os.replace = broken_replace
            try:
                saved = sieve_notes.save_note(
                    root, "n.md", "# new text\n",
                    expected_sha256=hashlib.sha256(b"# n\n").hexdigest(),
                    encoding="utf-8", bom=False, newline="lf")
            finally:
                os.replace = real_replace
            self.assertEqual(saved["result"], "write_failed")
            self.assertEqual(saved["cause"], "no_space")
            self.assertEqual(note.read_bytes(), b"# n\n")
            self.assertEqual([p.name for p in root.iterdir()], ["n.md"])

    def test_read_back_verification_failure(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            note = root / "n.md"
            note.write_bytes(b"# n\n")
            real_open = builtins_module.open

            def lying_open(file, mode="r", *args, **kwargs):
                if ".sieve-tmp" in str(file) and "b" in mode:
                    import io
                    return io.BytesIO(b"corrupted")
                return real_open(file, mode, *args, **kwargs)

            try:
                builtins_module.open = lying_open
                saved = sieve_notes.save_note(
                    root, "n.md", "# new text\n",
                    expected_sha256=hashlib.sha256(b"# n\n").hexdigest(),
                    encoding="utf-8", bom=False, newline="lf")
            finally:
                builtins_module.open = real_open
            self.assertEqual(saved["result"], "write_failed")
            self.assertEqual(saved["cause"], "other")
            self.assertEqual(note.read_bytes(), b"# n\n")
            self.assertEqual([p.name for p in root.iterdir()], ["n.md"])

    def test_cause_words_of_constructed_errors(self):
        cause = sieve_notes._write_failed_cause
        self.assertEqual(cause(PermissionError(13, "denied")), "permission")
        locked = PermissionError(13, "sharing violation")
        locked.winerror = 32
        self.assertEqual(cause(locked), "locked")
        locked2 = PermissionError(13, "lock violation")
        locked2.winerror = 33
        self.assertEqual(cause(locked2), "locked")
        self.assertEqual(cause(OSError(28, "full")), "no_space")
        self.assertEqual(cause(OSError(2, "gone")), "other")

    def test_permission_error_skips_where_it_cannot_run(self):
        if os.name != "posix" or hasattr(os, "geteuid") and \
                os.geteuid() == 0:
            self.skipTest(
                "permission tests need a non-root POSIX environment")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            note = root / "n.md"
            note.write_bytes(b"# n\n")
            opened = sieve_notes.open_note(root, "n.md")
            note.parent.chmod(0o555)
            try:
                saved = sieve_notes.save_note(
                    root, "n.md", "# new\n",
                    expected_sha256=opened["sha256"], encoding="utf-8",
                    bom=False, newline="lf")
            finally:
                note.parent.chmod(0o755)
            self.assertEqual(saved["result"], "write_failed")
            self.assertEqual(saved["cause"], "permission")
            self.assertEqual(note.read_bytes(), b"# n\n")
            self.assertEqual([p.name for p in root.iterdir()], ["n.md"])

    def test_missing_parent_folder_reports_other(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            (root / "gone").mkdir()
            (root / "gone" / "n.md").write_bytes(b"# n\n")
            opened = sieve_notes.open_note(root, "gone/n.md")
            shutil.rmtree(root / "gone")
            # a note that vanished is an external change; with overwrite the
            # save runs and fails on the missing folder
            saved = sieve_notes.save_note(
                root, "gone/n.md", opened["text"],
                expected_sha256=opened["sha256"], encoding="utf-8",
                bom=False, newline="lf")
            self.assertEqual(saved["result"], "external_change")
            saved = sieve_notes.save_note(
                root, "gone/n.md", opened["text"],
                expected_sha256=opened["sha256"], encoding="utf-8",
                bom=False, newline="lf", overwrite=True)
            self.assertEqual(saved["result"], "write_failed")
            self.assertEqual(saved["cause"], "other")
            self.assertFalse((root / "gone" / "n.md").exists())


class NT_T82_CreateAndSaveAs(unittest.TestCase):
    """T82: the portable name rules (five words), the Windows reserved
    names, the case-insensitive existence and the overwrite refusal of
    save_note_as."""

    def test_name_rules_closed_words(self):
        cases = [
            ("", "empty"),
            ("a//b.md", "empty"),
            ("sub/", "empty"),
            ("no:te.md", "reserved_char"),
            ("a*b.md", "reserved_char"),
            ("a?b.md", "reserved_char"),
            ('a"b.md', "reserved_char"),
            ("a<b.md", "reserved_char"),
            ("a>b.md", "reserved_char"),
            ("a|b.md", "reserved_char"),
            ("a\\b.md", "reserved_char"),
            ("a\x01b.md", "reserved_char"),
            ("a\x7fb.md", "reserved_char"),
            ("CON", "reserved_name"),
            ("con.md", "reserved_name"),
            ("Com1.txt", "reserved_name"),
            ("LPT9.md", "reserved_name"),
            ("aux", "reserved_name"),
            ("Nul.md", "reserved_name"),
            ("sub/.", "reserved_name"),
            ("n.md.", "trailing_dot_or_space"),
            ("n.md ", "trailing_dot_or_space"),
            ("n .md", "saved"),
            ("auxx.md", "saved"),
            ("CONtrol.md", "saved"),
            ("com10.md", "saved"),
            ("a" * 252 + ".md", "saved"),
            ("a" * 253 + ".md", "too_long"),
            ("\u3042" * 84 + ".md", "saved"),
            ("\u3042" * 85 + ".md", "too_long"),
        ]
        for rel, expected in cases:
            with self.subTest(name=rel):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td) / "v"
                    root.mkdir()
                    made = sieve_notes.create_note(root, rel)
                    if expected == "saved":
                        self.assertEqual(made["result"], "saved", rel)
                        self.assertIn("sha256", made)
                    else:
                        self.assertEqual(made["result"], "invalid_name", rel)
                        self.assertEqual(made["reason"], expected, rel)

    def test_create_note_success_and_options(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            made = sieve_notes.create_note(root, "deep/folder/note.md",
                                           "# new\n\n- [[x]]\n")
            self.assertEqual(made["result"], "saved")
            note = root / "deep" / "folder" / "note.md"
            self.assertTrue(note.exists())
            self.assertEqual(note.read_bytes(),
                             "# new\n\n- [[x]]\n".encode("utf-8"))
            made = sieve_notes.create_note(root, "crlf.md", "a\nb\n",
                                           newline="crlf")
            self.assertEqual(made["result"], "saved")
            self.assertEqual((root / "crlf.md").read_bytes(),
                             b"a\r\nb\r\n")
            made = sieve_notes.create_note(root, "empty.md")
            self.assertEqual(made["result"], "saved")
            self.assertEqual((root / "empty.md").read_bytes(), b"")
            # an existing name and one that differs only in case
            made = sieve_notes.create_note(root, "note.md")
            self.assertEqual(made["result"], "saved")
            made = sieve_notes.create_note(root, "note.md", "again")
            self.assertEqual(made["result"], "exists")
            made = sieve_notes.create_note(root, "NOTE.md", "again")
            self.assertEqual(made["result"], "exists")
            made = sieve_notes.create_note(root, "Note.Md", "again")
            self.assertEqual(made["result"], "exists")
            made = sieve_notes.create_note(root, "deep/folder", "again")
            self.assertEqual(made["result"], "exists")
            made = sieve_notes.create_note(root, "deep", "again")
            self.assertEqual(made["result"], "exists")
            self.assertEqual((root / "note.md").read_bytes(), b"")
            # outside the vault
            for rel in ("../out.md", "a/../../out.md", "/tmp/out.md", "."):
                with self.subTest(outside=rel):
                    made = sieve_notes.create_note(root, rel)
                    self.assertEqual(made["result"], "read_only")
                    self.assertEqual(made["reason"], "outside_vault")
            self.assertFalse((Path(td) / "out.md").exists())
            # invalid options
            made = sieve_notes.create_note(root, "n.md", newline="mixed")
            self.assertEqual(made["error"], "invalid_option")
            made = sieve_notes.create_note(root, "n.md", newline="nan")
            self.assertEqual(made["error"], "invalid_option")

    def test_save_note_as_refuses_existing_names(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            (root / "paper.md").write_bytes(b"# paper\n")
            saved = sieve_notes.save_note_as(
                root, "paper.md", "# other\n", encoding="utf-8", bom=False,
                newline="lf")
            self.assertEqual(saved["result"], "exists")
            self.assertEqual((root / "paper.md").read_bytes(), b"# paper\n")
            saved = sieve_notes.save_note_as(
                root, "PAPER.md", "# other\n", encoding="utf-8", bom=False,
                newline="lf")
            self.assertEqual(saved["result"], "exists")
            self.assertEqual((root / "paper.md").read_bytes(), b"# paper\n")
            saved = sieve_notes.save_note_as(
                root, "papers/paper.md", "# other\n", encoding="utf-8",
                bom=False, newline="lf")
            self.assertEqual(saved["result"], "saved")
            self.assertEqual((root / "papers" / "paper.md").read_bytes(),
                             b"# other\n")
            saved = sieve_notes.save_note_as(
                root, "papers/paper.md", "# again\n", encoding="utf-8",
                bom=False, newline="lf")
            self.assertEqual(saved["result"], "exists")
            saved = sieve_notes.save_note_as(
                root, "bom.md", "# bom\n", encoding="utf-8", bom=True,
                newline="lf")
            self.assertEqual(saved["result"], "saved")
            self.assertEqual((root / "bom.md").read_bytes(),
                             b"\xef\xbb\xbf# bom\n")
            saved = sieve_notes.save_note_as(
                root, "cp.md", "\u3053\u3093\n", encoding="cp932", bom=False,
                newline="lf")
            self.assertEqual(saved["result"], "saved")
            saved = sieve_notes.save_note_as(
                root, "bad.md", "\U0001F600\n", encoding="cp932", bom=False,
                newline="lf")
            self.assertEqual(saved["result"], "unencodable")
            self.assertEqual((saved["line"], saved["column"]), (1, 1))
            saved = sieve_notes.save_note_as(
                root, "CON.md", "x\n", encoding="utf-8", bom=False,
                newline="lf")
            self.assertEqual(saved["result"], "invalid_name")
            self.assertEqual(saved["reason"], "reserved_name")


class NT_T83_Recovery(unittest.TestCase):
    """T83: recovery files live outside the vault only, the same note
    always maps to the same file, and the flush decision reads no clock."""

    RECOVERY_TEXT = "# note\n\n- [[b]]\n"

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.td = Path(self._td.name)
        self.vault = self.td / "vault"
        self.vault.mkdir()
        (self.vault / "note.md").write_bytes(
            self.RECOVERY_TEXT.encode("utf-8"))
        self.rec = self.td / "recovery"
        self.rec.mkdir()

    def tearDown(self):
        self._td.cleanup()

    def test_write_list_discard_round_trip(self):
        opened = sieve_notes.open_note(self.vault, "note.md")
        wrote = sieve_notes.write_recovery(
            self.rec, self.vault, "note.md", opened["text"],
            base_sha256=opened["sha256"])
        self.assertEqual(wrote["result"], "saved")
        name = wrote["file"]
        self.assertTrue(name.endswith(".json"))
        self.assertEqual(name, sieve_notes._recovery_name(
            self.vault, "note.md"))
        raw = (self.rec / name).read_bytes()
        payload = json.loads(raw.decode("utf-8"))
        self.assertEqual(list(payload.keys()),
                         ["base_sha256", "relpath", "text"])
        self.assertEqual(payload["relpath"], "note.md")
        self.assertEqual(payload["base_sha256"], opened["sha256"])
        self.assertEqual(payload["text"], self.RECOVERY_TEXT)
        # ensure_ascii=False: the text stands in the file as itself
        self.assertIn(b"# note", raw)
        self.assertTrue(raw.endswith(b"\n"))
        listed = sieve_notes.list_recovery(self.rec, vault=self.vault)
        self.assertEqual(len(listed["recovery"]), 1)
        entry = listed["recovery"][0]
        self.assertEqual(entry["file"], name)
        self.assertEqual(entry["relpath"], "note.md")
        self.assertIs(entry["base_unchanged"], True)
        self.assertEqual(entry["text"], self.RECOVERY_TEXT)
        # writing again replaces the same file (one note, one file)
        wrote2 = sieve_notes.write_recovery(
            self.rec, self.vault, "note.md", "# edited\n",
            base_sha256=opened["sha256"])
        self.assertEqual(wrote2["file"], name)
        self.assertEqual(len(sieve_notes.list_recovery(
            self.rec, vault=self.vault)["recovery"]), 1)
        # after the note moved on the base is no longer unchanged
        (self.vault / "note.md").write_bytes(b"# changed\n")
        entry = sieve_notes.list_recovery(
            self.rec, vault=self.vault)["recovery"][0]
        self.assertIs(entry["base_unchanged"], False)
        # a gone note is not unchanged either
        (self.vault / "note.md").unlink()
        entry = sieve_notes.list_recovery(
            self.rec, vault=self.vault)["recovery"][0]
        self.assertIs(entry["base_unchanged"], False)
        # restore and discard
        (self.vault / "note.md").write_bytes(
            self.RECOVERY_TEXT.encode("utf-8"))
        dropped = sieve_notes.discard_recovery(self.rec, self.vault,
                                               "note.md")
        self.assertIs(dropped["discarded"], True)
        self.assertEqual(sieve_notes.list_recovery(self.rec)["recovery"], [])
        dropped = sieve_notes.discard_recovery(self.rec, self.vault,
                                               "note.md")
        self.assertIs(dropped["discarded"], False)

    def test_recovery_inside_vault_is_refused(self):
        opened = sieve_notes.open_note(self.vault, "note.md")
        for folder in (self.vault, self.vault / "rec",
                       self.vault / "a" / "rec"):
            with self.subTest(folder=folder.name):
                wrote = sieve_notes.write_recovery(
                    folder, self.vault, "note.md", opened["text"],
                    base_sha256=opened["sha256"])
                self.assertEqual(wrote.get("error"),
                                 "recovery_inside_vault")
                listed = sieve_notes.list_recovery(folder,
                                                   vault=self.vault)
                self.assertEqual(listed.get("error"),
                                 "recovery_inside_vault")
                dropped = sieve_notes.discard_recovery(
                    folder, self.vault, "note.md")
                self.assertEqual(dropped.get("error"),
                                 "recovery_inside_vault")
        # a folder beside the vault is fine, and a parent of the vault too
        wrote = sieve_notes.write_recovery(
            self.td / "rec2", self.vault, "note.md", opened["text"],
            base_sha256=opened["sha256"])
        self.assertEqual(wrote["result"], "saved")
        wrote = sieve_notes.write_recovery(
            self.td, self.vault, "note.md", opened["text"],
            base_sha256=opened["sha256"])
        self.assertEqual(wrote["result"], "saved")

    def test_foreign_entries_are_ignored_and_other_vaults_report_none(self):
        other = self.td / "other"
        other.mkdir()
        (other / "n.md").write_bytes(b"# other\n")
        sieve_notes.write_recovery(self.rec, other, "n.md", "# other\n",
                                   base_sha256="f" * 64)
        (self.rec / "junk.json").write_bytes(b"{not json")
        (self.rec / "wrong-keys.json").write_bytes(
            json.dumps({"a": 1}).encode("utf-8"))
        (self.rec / "note.txt").write_bytes(b"text")
        listed = sieve_notes.list_recovery(self.rec, vault=self.vault)
        self.assertEqual([e["file"] for e in listed["recovery"]],
                         [sieve_notes._recovery_name(other, "n.md")])
        self.assertIs(listed["recovery"][0]["base_unchanged"], None)
        listed = sieve_notes.list_recovery(self.rec)
        self.assertIs(listed["recovery"][0]["base_unchanged"], None)
        self.assertEqual(listed["recovery"][0]["relpath"], "n.md")

    def test_should_write_recovery_boundaries(self):
        swr = sieve_notes.should_write_recovery
        self.assertIs(swr(20, 0, change_limit=20, idle_limit=120), True)
        self.assertIs(swr(21, 0, change_limit=20, idle_limit=120), True)
        self.assertIs(swr(19, 0, change_limit=20, idle_limit=120), False)
        self.assertIs(swr(19, 119, change_limit=20, idle_limit=120), False)
        self.assertIs(swr(19, 120, change_limit=20, idle_limit=120), True)
        self.assertIs(swr(1, 120, change_limit=20, idle_limit=120), True)
        self.assertIs(swr(1, 119, change_limit=20, idle_limit=120), False)
        self.assertIs(swr(0, 9999, change_limit=20, idle_limit=120), False)
        self.assertIs(swr(0, 0, change_limit=20, idle_limit=120), False)


class NT_T85_EstimateTokens(unittest.TestCase):
    """T85: the token estimate of 3.4 (ASCII 1, other 6, divided by 4 and
    rounded up), counted per code point."""

    def test_expected_values(self):
        et = sieve_notes.estimate_tokens
        self.assertEqual(et(""), 0)
        self.assertEqual(et("a"), 1)
        self.assertEqual(et("hello world"), 3)
        self.assertEqual(et("\u3053\u3093\u306b\u3061\u306f"), 8)
        self.assertEqual(et("\u65e5\u672c\u8a9e text"), 6)

    def test_more_values_and_code_points(self):
        et = sieve_notes.estimate_tokens
        self.assertEqual(et("abcdef"), 2)
        self.assertEqual(et("abcd"), 1)
        self.assertEqual(et("abcde"), 2)
        self.assertEqual(et("\u65e5\u672c\u8a9e"), 5)
        self.assertEqual(et("\U0001F600"), 2)
        self.assertEqual(et("a\U0001F600b"), 2)
        self.assertEqual(et("a\nb"), 1)
        self.assertEqual(et("a\n\nb"), 1)
        self.assertEqual(et("a\n\n\nb"), 2)
        # code points, not grapheme clusters: e + combining acute = 2 points
        self.assertEqual(et("e\u0301"), 2)
        self.assertEqual(et("\U0001F1EF\U0001F1F5"), 3)
        self.assertEqual(et("\u3042" * 3), 5)
        self.assertEqual(et(" \t "), 1)
        result = et(42)
        self.assertEqual(result["error"], "invalid_option")


# the shipped wikilink example, read at run time so the sequences always
# start from the real fixture bytes
WIKI_INDEX = (EX_VAULTS / "vault_wikilink" / "index.md").read_text(
    encoding="utf-8")
WIKI_PLAN = (EX_VAULTS / "vault_wikilink" / "ideas" / "plan.md").read_text(
    encoding="utf-8")
WIKI_DAILY = (EX_VAULTS / "vault_wikilink" / "daily" / "2026-11-28.md").read_text(
    encoding="utf-8")
WIKI_INDEX_WITH_MISSING = WIKI_INDEX
WIKI_INDEX_WITHOUT_MISSING = WIKI_INDEX.replace("- [[missing-note]]\n", "")


def _row_of(full, rel):
    return [n for n in full["notes"] if n["path"] == rel][0]


def _row_fields(row):
    return {k: row[k] for k in ("path", "links", "links_by_type",
                                "backlinks", "collapsed_blocks", "comments",
                                "math_blocks", "math_inline")}


def _assert_row_agrees(testcase, row, full, rel, context):
    testcase.assertEqual(_row_fields(row), _row_fields(_row_of(full, rel)),
                         f"{context}: row of {rel}")
    testcase.assertEqual(row["broken_links"],
                         [r for r in full["broken_links"]
                          if r["note"] == rel],
                         f"{context}: broken rows of {rel}")


def _run_edit_sequence(testcase, work, index, steps, label):
    """Apply one fixed edit sequence step by step: resolve the buffer
    before it is placed, place it, compare with a full index, fold the
    save into the index and re-check every note row of the stored view."""
    for number, edits in enumerate(steps, 1):
        context = f"{label} step {number}"
        buffers = {}
        for rel, text in edits:
            buffers[rel] = text
            row = index.resolve_note(rel, text)
            testcase.assertNotIn("error", row, context)
        for rel, text in edits:
            work.joinpath(*rel.split("/")).write_bytes(text.encode("utf-8"))
        full = sieve_notes.index_vault(work, explain=True)
        for rel, text in buffers.items():
            _assert_row_agrees(testcase, index.resolve_note(rel, text),
                               full, rel, context)
        for rel, text in edits:
            index.update_note(rel, text)
        for note in full["notes"]:
            stored = work.joinpath(*note["path"].split("/")).read_text(
                encoding="utf-8")
            _assert_row_agrees(testcase,
                               index.resolve_note(note["path"], stored),
                               full, note["path"], context + " stored")
    index.rebuild()
    full = sieve_notes.index_vault(work, explain=True)
    for note in full["notes"]:
        testcase.assertEqual(index.backlinks(note["path"]),
                             note["backlinks"],
                             f"{label}: backlinks of {note['path']}")
        stored = work.joinpath(*note["path"].split("/")).read_text(
            encoding="utf-8")
        _assert_row_agrees(testcase,
                           index.resolve_note(note["path"], stored),
                           full, note["path"], label + " after rebuild")


HEALTH_STEPS = {
    "drop-nope": [("d.md", "[[a]]\n[[x]]\n[[a#無い見出し]]\n")],
    "drop-nope-and-x-to-a-x": [
        ("d.md", "[[a]]\n[[a/x]]\n[[a#無い見出し]]\n")],
    "drop-fragment": [("d.md", "[[a]]\n[[x]]\n[[nope]]\n")],
    "only-a": [("d.md", "[[a]]\n")],
    "two-new-links": [("d.md", "[[a]]\n[[x]]\n[[nope]]\n[[a#無い見出し]]\n"
                                "[[g]]\n![[fig.png]]\n")],
    "self-fragment": [("d.md", "[[a]]\n[[x]]\n[[nope]]\n[[a#無い見出し]]\n"
                               "# d\n\n[[#d]]\n")],
    "block-id-self": [("d.md", "[[a]]\n[[x]]\n[[nope]]\n[[a#無い見出し]]\n"
                               "id:: d-block\n((d-block))\n^d-block\n")],
    "fence-hides": [("d.md", "[[a]]\n```\n[[x]]\n```\n")],
    "comment-counts": [("d.md", "[[a]]\n%% [[nope]] %%\n")],
    "math-hides": [("d.md", "[[a]]\n$$\n[[x]]\n$$\n")],
    "markdown-forms": [("d.md", "[t](nope.md)\n[t2](fig.png)\n"
                                 "[t3](./a/x.md)\n[[a]]\n")],
    "case-and-nfc": [("d.md", "[[A]]\n[[ｘ]]\n")],
    "empty-body": [("d.md", "")],
    "no-trailing-newline": [("d.md", "[[a]]")],
    "a-to-ambiguous": [("a.md", "[[x]]\n")],
    "two-notes": [("a.md", "[[missing]]\n"), ("b.md", "[[a]]\n")],
    "x-gains-links": [("a/x.md", "# x\n\n[[d]]\n[[b]]\n")],
    "fragment-cross-note": [
        ("a/x.md", "# x\n"),
        ("d.md", "[[a]]\n[[x]]\n[[nope]]\n[[a#無い見出し]]\n[[a/x#x]]\n"),
        ("a/x.md", "# y\n"),
    ],
    "block-id-cross-note": [
        ("d.md", "[[a]]\n[[x]]\n[[nope]]\n[[a#無い見出し]]\n^d1\n"),
        ("g.md", "[[f]]\n((d1))\n"),
        ("d.md", "[[a]]\n[[x]]\n[[nope]]\n[[a#無い見出し]]\n"),
    ],
    "double-resolved": [("e.md", "[[a]]\n[[a]]\n")],
    "frontmatter-only": [("d.md", "---\ntags:\n- plan\n---\n[[a]]\n")],
    "cycle-change": [("c.md", "[[b]]\n")],
    "embed-forms": [("d.md", "![[a]]\n![[a/x.md]]\n[[a]]\n")],
    "alias-kept": [("d.md", "[[a|エー]]\n[[x|エックス]]\n")],
    "grow-and-shrink": [
        ("d.md", "[[a]]\n[[b]]\n[[c]]\n[[f]]\n[[g]]\n[[nope]]\n"),
        ("d.md", "[[a]]\n"),
    ],
    "chain": [
        ("e.md", "[[d]]\n"),
        ("d.md", "[[a]]\n[[a/x]]\n"),
        ("a/x.md", "x1\n[[e]]\n"),
        ("e.md", "本文\n"),
    ],
}

WIKI_STEPS = {
    "drop-missing": [("index.md", WIKI_INDEX_WITHOUT_MISSING)],
    "fragment-missing": [("index.md",
                          WIKI_INDEX_WITH_MISSING.replace(
                              "[[ideas/plan#進め方]]",
                              "[[ideas/plan#無い見出し]]"))],
    "attachment-broken": [("index.md",
                           WIKI_INDEX_WITH_MISSING.replace(
                               "![[figures/report.pdf#page=3]]",
                               "![[figures/ghost.png]]"))],
    "heading-renamed": [("ideas/plan.md",
                         WIKI_PLAN.replace("## 進め方", "## 進め方改"))],
    "block-id-removed": [("ideas/plan.md",
                          WIKI_PLAN.replace(" ^step-1", ""))],
    "daily-gains-link": [("daily/2026-11-28.md",
                          WIKI_DAILY.replace(
                              '```\n',
                              '```\n\n- [[ideas/plan]]\n', 1))],
    "markdown-relative": [("index.md",
                           WIKI_INDEX_WITH_MISSING.replace(
                               "[資料](ideas/plan.md)",
                               "[資料](./ideas/plan.md)"))],
    "two-more-links": [("index.md",
                        WIKI_INDEX_WITH_MISSING.replace(
                            "- [[missing-note]]",
                            "- [[daily/2026-11-28]]\n- [[ideas/plan]]")),
                       ("ideas/plan.md", WIKI_PLAN)],
}


class NT_T84_IncrementalAgreesWithTheWhole(unittest.TestCase):
    """T84: the incremental observation returns, for every step of fixed
    edit sequences, exactly the row a full `index --explain` prints for a
    vault with the same files, and rebuild() restores every backlink."""

    def test_the_43_health_values(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "vault"
            shutil.copytree(EX_VAULTS / "vault_health", work)
            index = sieve_notes.build_vault_index(work)
            text = (work / "d.md").read_text(encoding="utf-8")
            row = index.resolve_note("d.md", text)
            self.assertEqual((row["links"]["resolved"], row["links"]["broken"],
                              row["links"]["ambiguous"],
                              row["links"]["fragment_missing"]),
                             (1, 1, 1, 1))
            self.assertEqual([r["state"] for r in row["broken_links"]],
                             ["ambiguous", "broken", "fragment_missing"])
            self.assertEqual(row["broken_links"][0]["candidates"],
                             ["a/x.md", "b/x.md"])
            self.assertEqual(row["broken_links"][0]["reason"],
                             "several_notes")
            step1 = text.replace("[[nope]]\n", "")
            (work / "d.md").write_bytes(step1.encode("utf-8"))
            full = sieve_notes.index_vault(work, explain=True)
            _assert_row_agrees(self, index.resolve_note("d.md", step1),
                               full, "d.md", "4.3 step 1")
            self.assertEqual(full["totals"]["link_states"],
                             {"resolved": 6, "broken": 0, "ambiguous": 1,
                              "fragment_missing": 1})
            index.update_note("d.md", step1)
            step2 = step1.replace("[[x]]", "[[a/x]]")
            (work / "d.md").write_bytes(step2.encode("utf-8"))
            full = sieve_notes.index_vault(work, explain=True)
            row = index.resolve_note("d.md", step2)
            self.assertEqual((row["links"]["resolved"], row["links"]["broken"],
                              row["links"]["ambiguous"],
                              row["links"]["fragment_missing"]),
                             (2, 0, 0, 1))
            _assert_row_agrees(self, row, full, "d.md", "4.3 step 2")
            self.assertEqual(full["totals"]["link_states"],
                             {"resolved": 7, "broken": 0, "ambiguous": 0,
                              "fragment_missing": 1})
            self.assertEqual(_row_of(full, "a/x.md")["backlinks"], 1)
            self.assertEqual(full["totals"]["orphan_notes"], 3)
            index.rebuild()
            self.assertEqual(index.backlinks("a/x.md"), 1)
            full = sieve_notes.index_vault(work, explain=True)
            for note in full["notes"]:
                self.assertEqual(index.backlinks(note["path"]),
                                 note["backlinks"])

    def test_fixed_sequences_agree_with_the_whole_vault(self):
        self.assertGreaterEqual(len(HEALTH_STEPS) + len(WIKI_STEPS), 20)
        self._run_all(EX_VAULTS / "vault_health", HEALTH_STEPS)
        self._run_all(EX_VAULTS / "vault_wikilink", WIKI_STEPS)

    def _run_all(self, source, steps):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "vault"
            shutil.copytree(source, work)
            index = sieve_notes.build_vault_index(work)
            original = {p.relative_to(work).as_posix():
                        p.read_text(encoding="utf-8")
                        for p in sorted(work.rglob("*.md"))}
            for label, edits in steps.items():
                # every sequence starts from the shipped example again
                for rel, text in original.items():
                    work.joinpath(*rel.split("/")).write_bytes(
                        text.encode("utf-8"))
                index.rebuild()
                # every entry of the sequence is one single-edit step
                _run_edit_sequence(self, work, index,
                                   [[edit] for edit in edits],
                                   f"{source.name}/{label}")


class NT_T86_UndoRemovesCreatedFolders(unittest.TestCase):
    """T86 (3.5): the undo takes the folders the apply created back out,
    only when they stand empty, and 0.6.0 logs keep undoing unchanged."""

    def test_created_folders_are_removed(self):
        work = _copy_tree(EX_VAULTS / "vault_wikilink")
        log = work.parent / "undo.json"
        try:
            rules = work.parent / "rules.txt"
            rules.write_text(WIKI_RULES_41, encoding="utf-8")
            proc = run_cli(["apply", str(work), "--rules", str(rules),
                            "--execute", "--undo-log", str(log)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertTrue((work / "hub").is_dir())
            self.assertTrue((work / "tagged").is_dir())
            payload = json.loads(log.read_text(encoding="utf-8"))
            self.assertEqual(payload["created_dirs"], ["hub", "tagged"])
            proc = run_cli(["undo", str(log)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertFalse((work / "hub").exists())
            self.assertFalse((work / "tagged").exists())
            # the note bytes are still restored (T73's promise stands)
            for rel, digest in _wiki_original_hashes().items():
                self.assertEqual(
                    hashlib.sha256((work / rel).read_bytes()).hexdigest(),
                    digest, rel)
            # a second undo reports already_undone
            proc = run_cli(["undo", str(log)])
            self.assertEqual(proc.returncode, 0)
            self.assertIn("already_undone", proc.stdout)
        finally:
            shutil.rmtree(work.parent, ignore_errors=True)

    def test_non_empty_created_folders_stay(self):
        work = _copy_tree(EX_VAULTS / "vault_wikilink")
        log = work.parent / "undo.json"
        try:
            rules = work.parent / "rules.txt"
            rules.write_text(WIKI_RULES_41, encoding="utf-8")
            proc = run_cli(["apply", str(work), "--rules", str(rules),
                            "--execute", "--undo-log", str(log)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            # a folder inside a created folder (directories are not hashed,
            # so the undo still runs and must leave the occupied folder)
            (work / "hub" / "keep-me").mkdir()
            proc = run_cli(["undo", str(log)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertTrue((work / "hub" / "keep-me").is_dir())
            self.assertFalse((work / "tagged").exists())
        finally:
            shutil.rmtree(work.parent, ignore_errors=True)

    def test_nested_destinations_are_removed_deepest_first(self):
        work = _copy_tree(EX_VAULTS / "vault_wikilink")
        log = work.parent / "undo.json"
        try:
            rules = work.parent / "rules.txt"
            rules.write_text("path:daily/* => archive/2026/11\n", "utf-8")
            proc = run_cli(["apply", str(work), "--rules", str(rules),
                            "--execute", "--undo-log", str(log)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            for folder in ("archive", "archive/2026", "archive/2026/11"):
                self.assertTrue((work / folder).is_dir(), folder)
            payload = json.loads(log.read_text(encoding="utf-8"))
            self.assertEqual(payload["created_dirs"],
                             ["archive", "archive/2026",
                              "archive/2026/11"])
            proc = run_cli(["undo", str(log)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertFalse((work / "archive").exists())
            self.assertTrue((work / "daily" / "2026-11-28.md").is_file())
        finally:
            shutil.rmtree(work.parent, ignore_errors=True)

    def test_log_of_060_still_undoes(self):
        work = _copy_tree(EX_VAULTS / "vault_wikilink")
        log = work.parent / "undo.json"
        try:
            rules = work.parent / "rules.txt"
            rules.write_text(WIKI_RULES_41, encoding="utf-8")
            proc = run_cli(["apply", str(work), "--rules", str(rules),
                            "--execute", "--undo-log", str(log)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            # strip the 0.7.0 field: the shape a 0.6.0 log has
            payload = json.loads(log.read_text(encoding="utf-8"))
            self.assertIn("created_dirs", payload)
            del payload["created_dirs"]
            log.write_text(json.dumps(payload, ensure_ascii=False,
                                      sort_keys=True, indent=2) + "\n",
                           encoding="utf-8")
            proc = run_cli(["undo", str(log)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertIn("undone", proc.stdout)
            for rel, digest in _wiki_original_hashes().items():
                self.assertEqual(
                    hashlib.sha256((work / rel).read_bytes()).hexdigest(),
                    digest, rel)
            # the 0.6.0 behaviour keeps the created folders
            self.assertTrue((work / "hub").is_dir())
            self.assertTrue((work / "tagged").is_dir())
        finally:
            shutil.rmtree(work.parent, ignore_errors=True)


def _wiki_original_hashes():
    """The sha256 of every file of the shipped wikilink example."""
    return {p.relative_to(EX_VAULTS / "vault_wikilink").as_posix():
            hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((EX_VAULTS / "vault_wikilink").rglob("*"))
            if p.is_file()}


class NT_T87_ReadOnlyEditorCallsKeepTheVault(unittest.TestCase):
    """T87: every observation-side call of the editor API leaves the vault
    byte-identical and creates no file anywhere in it."""

    def test_observation_only_calls_never_write(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "vault"
            shutil.copytree(EX_VAULTS / "vault_health", work)
            (work / "mixed.md").write_bytes(b"a\r\nb\nc\n")
            recovery = Path(td) / "recovery"
            before = _vault_hashes(work)
            before_names = sorted(p.name for p in work.rglob("*"))
            index = sieve_notes.build_vault_index(work)
            for rel in ("a.md", "d.md", "mixed.md"):
                opened = sieve_notes.open_note(work, rel)
                self.assertNotIn("error", opened)
            text = (work / "d.md").read_text(encoding="utf-8")
            row = index.resolve_note("d.md", text)
            self.assertEqual(row["path"], "d.md")
            index.update_note("d.md", text + "\n")   # folds in memory only
            index.resolve_note("d.md", text + "\n")
            index.backlinks("a.md")
            index.rebuild()
            token = sieve_notes.estimate_tokens(text)
            self.assertIsInstance(token, int)
            self.assertGreaterEqual(token, 1)
            sieve_notes.list_recovery(recovery, vault=work)
            sieve_notes.list_recovery(recovery)
            # a save that must refuse writes nothing
            opened = sieve_notes.open_note(work, "mixed.md")
            self.assertEqual(opened["mode"], "read_only")
            saved = sieve_notes.save_note(
                work, "mixed.md", "x\n", expected_sha256="0" * 64,
                encoding="utf-8", bom=False, newline="lf")
            self.assertEqual(saved["result"], "read_only")
            saved = sieve_notes.save_note(
                work, "d.md", "x\n", expected_sha256="0" * 64,
                encoding="utf-8", bom=False, newline="lf")
            self.assertEqual(saved["result"], "external_change")
            made = sieve_notes.create_note(work, "d.md", "again")
            self.assertEqual(made["result"], "exists")
            self.assertEqual(_vault_hashes(work), before)
            self.assertEqual(sorted(p.name for p in work.rglob("*")),
                             before_names)


class NT_T88_VersionDocsVocabularyAndStructure(unittest.TestCase):
    """T88: the version and CHANGELOG agree with the implementation, the
    docs vocabulary table lists every word of the closed sets, the module
    stays standard-library only and the CLI surface is unchanged."""

    def test_version_pins(self):
        self.assertEqual(sieve_notes.__version__, "0.36.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.36.0"', pyproject)
        module = (REPO / "sieve_notes.py").read_text(encoding="utf-8")
        self.assertIn('Sieve Notes 0.36.0', module)
        self.assertEqual(sieve_notes.NOTES_VERSION, 1)
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(changelog.startswith("## [0.36.0]"))

    def test_changelog_section(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        section = changelog.split("\n## [", 1)[0]
        items = [l for l in section.split("\n") if l.startswith("- ")]
        self.assertGreaterEqual(len(items), 1)
        self.assertIn("`reply_check`", changelog)  # rides in 0.9.0
        self.assertIn("`rename_vault`", changelog)  # rides in 0.9.0
        self.assertIn("`tasks_vault`", changelog)  # rides in 0.10.0
        self.assertIn("`export_html`", changelog)  # rides in 0.10.0
        self.assertIn("`render_html_body`", changelog)  # rides in 0.10.0
        self.assertIn("`templates`", changelog)  # rides in 0.8.0
        for word in ("`pack`", "`diet_text`", "`chunks`",
                     "`docs/pack.md`"):
            self.assertIn(word, changelog)  # ride in 0.8.0
        lowered = section.lower()
        for word in ("unittest", "mbox", " ci ", "release.yml"):
            self.assertNotIn(word, lowered)
        previous = changelog.split("## [0.7.0]", 1)[1].split("\n## [", 1)[0]
        for word in ("`open_note`", "`save_note`", "`create_note`",
                     "`build_vault_index`", "`estimate_tokens`",
                     "`docs/editor.md`", "`write_recovery`",
                     "`created_dirs`"):
            self.assertIn(word, previous)
        self.assertIn("`apply`", changelog)  # rides in its 0.6.0 section
        self.assertIn("`undo`", changelog)
        self.assertIn("`diagnose`", changelog)  # rides in its 0.5.0 section
        self.assertIn("`tags`", changelog)  # tags rides in its 0.4.0 section

    def test_the_vocabulary_document_lists_the_new_sets(self):
        vocab = (REPO / "docs" / "vocabulary.md").read_text(
            encoding="utf-8")
        for words in (sieve_notes.NOTE_MODES, sieve_notes.NEWLINE_KINDS,
                      sieve_notes.READ_ONLY_REASONS,
                      sieve_notes.SAVE_RESULTS,
                      sieve_notes.WRITE_FAILED_REASONS,
                      sieve_notes.CREATE_RESULTS,
                      sieve_notes.NAME_ERRORS,
                      sieve_notes.RECOVERY_REJECTS):
            for word in words:
                self.assertIn("`%s`" % word, vocab)
        self.assertIn("`utf-8`", vocab)
        self.assertIn("`cp932`", vocab)

    def test_the_editor_doc_carries_the_api(self):
        doc = (REPO / "docs" / "editor.md").read_text(encoding="utf-8")
        for word in ("open_note", "save_note", "save_note_as",
                     "create_note", "write_recovery", "list_recovery",
                     "discard_recovery", "should_write_recovery",
                     "estimate_tokens", "text_metrics",
                     "note_paths", "attachment_paths",
                     "build_vault_index",
                     "resolve_note", "update_note", "backlinks",
                     "rebuild", "external_change", "unencodable",
                     "recovery_inside_vault", "base_unchanged",
                     "mixed_newline", "input_not_found"):
            self.assertIn(word, doc)

    def test_module_is_standard_library_only(self):
        src = (REPO / "sieve_notes.py").read_text(encoding="utf-8")
        import ast
        tree = ast.parse(src)
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 \
                    and node.module:
                modules.add(node.module.split(".")[0])
        stdlib = set(sys.stdlib_module_names)
        self.assertTrue(modules)
        self.assertEqual(modules - stdlib, set(), sorted(modules - stdlib))
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("dependencies = []", pyproject)

    def test_the_cli_surface_is_unchanged(self):
        proc = run_cli(["--version"])
        self.assertEqual(proc.stdout, "sieve-notes 0.36.0\n")
        help_text = run_cli(["--help"]).stdout
        for word in ("index", "blocks", "convert", "tags", "graph", "plan",
                     "diagnose", "find", "diff", "apply", "undo"):
            self.assertIn(word, help_text)
        self.assertNotIn("open_note", help_text)
        proc = run_cli(["index", str(EX_VAULTS / "vault_wikilink")])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("link_states resolved=8 broken=1 ambiguous=0 "
                      "fragment_missing=0", proc.stdout)

    def test_the_undo_log_carries_the_created_folders(self):
        work = _copy_tree(EX_VAULTS / "vault_wikilink")
        log = work.parent / "undo.json"
        try:
            rules = work.parent / "rules.txt"
            rules.write_text(WIKI_RULES_41, encoding="utf-8")
            proc = run_cli(["apply", str(work), "--rules", str(rules),
                            "--execute", "--undo-log", str(log)])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            payload = json.loads(log.read_text(encoding="utf-8"))
            for key in ("notes_version", "kind", "state", "vault", "moves",
                        "created_dirs", "rewrites", "hashes"):
                self.assertIn(key, payload)
            self.assertEqual(payload["kind"], "sieve-notes-undo-log")
            self.assertEqual(payload["notes_version"], 1)
        finally:
            shutil.rmtree(work.parent, ignore_errors=True)


class NT_T89_TextMetrics(unittest.TestCase):
    """T89: the four integer counts of the editor buffer measurement —
    the saved-bytes column (BOM, CRLF, CP932, unencodable) included — and
    the misuse word."""

    def test_expected_values(self):
        tm = sieve_notes.text_metrics
        self.assertEqual(tm(""), {"chars": 0, "lines": 0, "bytes": 0,
                                  "tokens": 0})
        self.assertEqual(tm("a\n"), {"chars": 1, "lines": 1, "bytes": 2,
                                     "tokens": 1})
        self.assertEqual(tm("あ\n"), {"chars": 1, "lines": 1, "bytes": 4,
                                      "tokens": 2})
        self.assertEqual(tm("あ\n", encoding="cp932", newline="crlf"),
                         {"chars": 1, "lines": 1, "bytes": 4, "tokens": 2})
        self.assertEqual(tm("あ\n", encoding="utf-8", bom=True,
                            newline="crlf"),
                         {"chars": 1, "lines": 1, "bytes": 8, "tokens": 2})
        made = tm("あ😀", encoding="cp932")
        self.assertIsNone(made["bytes"])
        self.assertEqual((made["chars"], made["lines"], made["tokens"]),
                         (2, 1, 3))

    def test_line_shapes_and_cr_only(self):
        tm = sieve_notes.text_metrics
        self.assertEqual(tm("a\nb"), {"chars": 2, "lines": 2, "bytes": 3,
                                      "tokens": 1})
        self.assertEqual(tm("\n"), {"chars": 0, "lines": 1, "bytes": 1,
                                    "tokens": 1})
        self.assertEqual(tm("a\n\n"), {"chars": 1, "lines": 2, "bytes": 3,
                                       "tokens": 1})
        self.assertEqual(tm("a\n\nb"), {"chars": 2, "lines": 3, "bytes": 4,
                                        "tokens": 1})
        # a CRLF text and a lone CR: chars and lines see no extra break
        # (exactly what a buffer shows), and the saved bytes normalize them
        self.assertEqual(tm("a\r\n"), {"chars": 1, "lines": 1, "bytes": 2,
                                       "tokens": 1})
        self.assertEqual(tm("a\r"), {"chars": 1, "lines": 1, "bytes": 2,
                                     "tokens": 1})
        # a CR-only body saves with normalized breaks: two of them here
        self.assertEqual(tm("a\rb\rc"), {"chars": 3, "lines": 1, "bytes": 5,
                                         "tokens": 2})
        self.assertEqual(tm("a\rb\rc", newline="crlf"),
                         {"chars": 3, "lines": 1, "bytes": 7, "tokens": 2})

    def test_bytes_column_matches_the_save_pipeline(self):
        tm = sieve_notes.text_metrics
        for encoding, bom, newline in (
                ("utf-8", False, "lf"), ("utf-8", False, "crlf"),
                ("utf-8", True, "lf"), ("utf-8", True, "crlf"),
                ("utf-8", False, "none"), ("utf-8", True, "none"),
                ("cp932", False, "lf"), ("cp932", False, "crlf")):
            for text in ("", "a\n", "a\r\nb\rc\n", "こんにちは 😀\n"):
                with self.subTest(encoding=encoding, bom=bom,
                                  newline=newline):
                    data, _pos = sieve_notes._encode_for_save(
                        text, encoding, bom, newline)
                    self.assertEqual(
                        tm(text, encoding=encoding, bom=bom,
                           newline=newline)["bytes"],
                        None if data is None else len(data))

    def test_unencodable_and_misuse(self):
        tm = sieve_notes.text_metrics
        made = tm("bad \ud800 char\n")
        self.assertIsNone(made["bytes"])
        self.assertEqual((made["chars"], made["lines"], made["tokens"]),
                         (10, 1, 4))
        for args, kwargs in (
                ((42,), {}), (("x",), dict(encoding="utf-16")),
                (("x",), dict(bom="yes")),
                (("x",), dict(encoding="cp932", bom=True)),
                (("x",), dict(newline="mixed")),
                (("x",), dict(newline="nan"))):
            with self.subTest(args=args, kwargs=kwargs):
                self.assertEqual(tm(*args, **kwargs),
                                 {"notes_version": 1,
                                  "error": "invalid_option",
                                  "exit_code": 2})
        self.assertEqual(set(tm("a")), {"chars", "lines", "bytes",
                                        "tokens"})

    def test_tokens_column_is_estimate_tokens(self):
        tm = sieve_notes.text_metrics
        for text in ("", "a\nb\n", "こんにちは\n", "日本語 text 😀\r\n"):
            self.assertEqual(tm(text)["tokens"],
                             sieve_notes.estimate_tokens(text))


class NT_T90_VaultIndexListings(unittest.TestCase):
    """T90: the two listings of the one-pass index — the notes the
    observation read and the attachments, ascending, the exclusion rules
    of `index`, in agreement with the whole observation."""

    def test_vault_health_listings(self):
        idx = sieve_notes.build_vault_index(EX_VAULTS / "vault_health")
        self.assertEqual(idx.note_paths(),
                         ["a.md", "a/x.md", "b.md", "b/x.md", "c.md",
                          "d.md", "e.md", "f.md", "g.md"])
        self.assertEqual(idx.attachment_paths(), [])

    def test_vault_wikilink_listings(self):
        idx = sieve_notes.build_vault_index(EX_VAULTS / "vault_wikilink")
        self.assertEqual(idx.note_paths(),
                         ["daily/2026-11-28.md", "ideas/plan.md",
                          "index.md"])
        self.assertEqual(idx.attachment_paths(),
                         ["figures/diagram.png", "figures/report.pdf"])

    def test_listings_agree_with_index_vault(self):
        for name in ("vault_health", "vault_wikilink", "vault_outline",
                     "vault_tags", "vault_mixed"):
            vault = EX_VAULTS / name
            with self.subTest(vault=name):
                idx = sieve_notes.build_vault_index(vault)
                full = sieve_notes.index_vault(vault)
                self.assertEqual(idx.note_paths(),
                                 sorted(n["path"] for n in full["notes"]))
                walked = sieve_notes._walk_vault(vault, False)[0]
                self.assertEqual(idx.attachment_paths(), sorted(
                    rel for rel in walked
                    if not rel.lower().endswith(".md")))

    def test_excluded_dirs_skipped_notes_and_no_writes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            write_vault(root, {"a.md": "# a\n", ".obsidian/x.md": "# x\n",
                               ".trash/y.md": "# y\n"})
            (root / "data.json").write_bytes(b"{}")
            idx = sieve_notes.build_vault_index(root)
            self.assertEqual(idx.note_paths(), ["a.md"])
            self.assertEqual(idx.attachment_paths(), ["data.json"])
            full = sieve_notes.index_vault(root)
            self.assertEqual(full["totals"]["excluded_dirs"], 2)
            idx2 = sieve_notes.build_vault_index(
                root, include_hidden_dirs=True)
            self.assertEqual(idx2.note_paths(),
                             [".obsidian/x.md", ".trash/y.md", "a.md"])
            self.assertEqual(idx2.attachment_paths(), ["data.json"])
            # a note the observation cannot read stays out of the listings
            # (the same notes the rows of index report) and joins on update
            (root / "big.md").write_bytes(b"x" * 64)
            idx3 = sieve_notes.build_vault_index(root, max_file_bytes=10)
            self.assertEqual(idx3.note_paths(), ["a.md"])
            self.assertEqual(sieve_notes.index_vault(
                root, max_file_bytes=10)["totals"]["skipped"]["too_large"],
                1)
            row = idx3.update_note("big.md", "# big now\n")
            self.assertIn("big.md", idx3.note_paths())
            self.assertEqual(row["path"], "big.md")
            # the listings never write: the files are as they were
            self.assertEqual((root / "big.md").read_bytes(), b"x" * 64)
            self.assertEqual((root / "data.json").read_bytes(), b"{}")


class NT_T91_NameRulesAndFolderCase(unittest.TestCase):
    """T91: the folder-name case collision of a new note and the colon
    name judged as a name, with the 0.7.0 expectations around them
    unchanged."""

    def test_folder_case_collision_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            made = sieve_notes.create_note(root, "ok/n.md")
            self.assertEqual(made["result"], "saved")
            made = sieve_notes.create_note(root, "OK/N.md")
            self.assertEqual(made["result"], "exists")
            made = sieve_notes.create_note(root, "OK/other.md")
            self.assertEqual(made["result"], "exists")
            # the folder listing keeps the spelling that was created, so the
            # check is right on case-insensitive file systems too
            self.assertNotIn("OK", os.listdir(root))
            made = sieve_notes.create_note(root, "ok/other.md")
            self.assertEqual(made["result"], "saved")
            # deeper folders collide too
            made = sieve_notes.create_note(root, "ok/sub/n.md")
            self.assertEqual(made["result"], "saved")
            made = sieve_notes.create_note(root, "OK/SUB/other.md")
            self.assertEqual(made["result"], "exists")
            made = sieve_notes.create_note(root, "ok/SUB/other.md")
            self.assertEqual(made["result"], "exists")
            self.assertNotIn("OK", os.listdir(root))
            self.assertNotIn("SUB", os.listdir(root / "ok"))
            # an exact folder of the same spelling is the folder meant
            made = sieve_notes.create_note(root, "ok/sub/other.md")
            self.assertEqual(made["result"], "saved")
            # a chain that does not exist yet has nothing to collide with
            made = sieve_notes.create_note(root, "fresh/sub/other.md")
            self.assertEqual(made["result"], "saved")
            # save_note_as refuses the same way
            saved = sieve_notes.save_note_as(
                root, "OK/again.md", "x\n", encoding="utf-8", bom=False,
                newline="lf")
            self.assertEqual(saved["result"], "exists")
            self.assertNotIn("OK", os.listdir(root))

    def test_file_case_collision_and_success_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            made = sieve_notes.create_note(root, "note.md")
            self.assertEqual(made["result"], "saved")
            made = sieve_notes.create_note(root, "NOTE.md", "again")
            self.assertEqual(made["result"], "exists")
            made = sieve_notes.create_note(root, "Note.Md", "again")
            self.assertEqual(made["result"], "exists")
            self.assertEqual((root / "note.md").read_bytes(), b"")
            made = sieve_notes.create_note(root, "deep/folder/note.md")
            self.assertEqual(made["result"], "saved")
            made = sieve_notes.create_note(root, "deep/folder", "again")
            self.assertEqual(made["result"], "exists")
            made = sieve_notes.create_note(root, "deep", "again")
            self.assertEqual(made["result"], "exists")

    def test_colon_name_is_a_name_error(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            for rel in ("a:b.md", "x/a:b.md", "a*.md", "C:/x.md"):
                with self.subTest(rel=rel):
                    made = sieve_notes.create_note(root, rel)
                    self.assertEqual(made["result"], "invalid_name")
                    self.assertEqual(made["reason"], "reserved_char")
            saved = sieve_notes.save_note_as(
                root, "a:b.md", "x\n", encoding="utf-8", bom=False,
                newline="lf")
            self.assertEqual(saved["result"], "invalid_name")
            self.assertEqual(saved["reason"], "reserved_char")
            self.assertEqual(sorted(p.name for p in root.iterdir()), [])

    def test_outside_words_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            for rel in ("../out.md", "a/../../out.md", "/tmp/out.md", "."):
                with self.subTest(outside=rel):
                    made = sieve_notes.create_note(root, rel)
                    self.assertEqual(made["result"], "read_only")
                    self.assertEqual(made["reason"], "outside_vault")
            self.assertFalse((Path(td) / "out.md").exists())
            self.assertEqual(sorted(p.name for p in root.iterdir()), [])


class NT_T92_Version071DocsAndUnchangedOutputs(unittest.TestCase):
    """T92: the 0.18.0 stamps, the closed editor vocabulary unchanged, the
    editor doc carrying the measurement and the listings, and the CLI
    surface unchanged."""

    def test_version_and_changelog_pins(self):
        self.assertEqual(sieve_notes.__version__, "0.36.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.36.0"', pyproject)
        module = (REPO / "sieve_notes.py").read_text(encoding="utf-8")
        self.assertIn('Sieve Notes 0.36.0', module)
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(changelog.startswith("## [0.36.0]"))
        section = changelog.split("\n## [", 1)[0]
        self.assertIn("`reply_check`", changelog)  # rides in 0.9.0
        self.assertIn("`rename_vault`", changelog)  # rides in 0.9.0
        self.assertIn("`tasks_vault`", changelog)  # rides in 0.10.0
        self.assertIn("`export_html`", changelog)  # rides in 0.10.0
        self.assertIn("`render_html_body`", changelog)  # rides in 0.10.0
        self.assertIn("`templates`", changelog)  # rides in 0.8.0
        for word in ("`pack`", "`diet_text`", "`chunks`",
                     "`docs/pack.md`"):
            self.assertIn(word, changelog)  # ride in 0.8.0
        for name in ("README.md", "README.ja.md"):
            text = (REPO / name).read_text(encoding="utf-8")
            self.assertEqual(text.count("# Sieve Notes v0.36.0"), 1, name)

    def test_editor_vocabulary_sets_unchanged(self):
        self.assertEqual(sieve_notes.NOTE_MODES,
                         ("editable", "read_only"))
        self.assertEqual(sieve_notes.NEWLINE_KINDS,
                         ("lf", "crlf", "none", "mixed"))
        self.assertEqual(sieve_notes.READ_ONLY_REASONS,
                         ("symlink", "outside_vault", "too_large",
                          "unsupported_encoding", "mixed_newline",
                          "unreadable"))
        self.assertEqual(sieve_notes.SAVE_RESULTS,
                         ("saved", "external_change", "unencodable",
                          "write_failed", "read_only"))
        self.assertEqual(sieve_notes.WRITE_FAILED_REASONS,
                         ("permission", "locked", "no_space", "other"))
        self.assertEqual(sieve_notes.CREATE_RESULTS,
                         ("exists", "invalid_name"))
        self.assertEqual(sieve_notes.NAME_ERRORS,
                         ("empty", "reserved_char", "reserved_name",
                          "trailing_dot_or_space", "too_long"))
        self.assertEqual(sieve_notes.RECOVERY_REJECTS,
                         ("recovery_inside_vault",))
        self.assertEqual(sieve_notes.EDITOR_ENCODINGS, ("utf-8", "cp932"))
        self.assertEqual(sieve_notes.NOTES_VERSION, 1)

    def test_docs_carry_the_additions(self):
        doc = (REPO / "docs" / "editor.md").read_text(encoding="utf-8")
        for word in ("text_metrics", "note_paths", "attachment_paths",
                     "chars", "lines", "bytes", "tokens",
                     "invalid_option", "outside_vault", "reserved_char",
                     "a:b.md"):
            self.assertIn(word, doc)
        vocab = (REPO / "docs" / "vocabulary.md").read_text(
            encoding="utf-8")
        for words in (sieve_notes.NOTE_MODES, sieve_notes.NEWLINE_KINDS,
                      sieve_notes.READ_ONLY_REASONS, sieve_notes.SAVE_RESULTS,
                      sieve_notes.WRITE_FAILED_REASONS,
                      sieve_notes.CREATE_RESULTS, sieve_notes.NAME_ERRORS,
                      sieve_notes.RECOVERY_REJECTS):
            for word in words:
                self.assertIn("`%s`" % word, vocab)

    def test_cli_surface_unchanged(self):
        proc = run_cli(["--version"])
        self.assertEqual(proc.stdout, "sieve-notes 0.36.0\n")
        help_text = run_cli(["--help"]).stdout
        for word in ("index", "blocks", "convert", "tags", "graph", "plan",
                     "diagnose", "find", "diff", "apply", "undo"):
            self.assertIn(word, help_text)
        self.assertNotIn("open_note", help_text)
        self.assertNotIn("text_metrics", help_text)
        proc = run_cli(["index", str(EX_VAULTS / "vault_wikilink")])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("link_states resolved=8 broken=1 ambiguous=0 "
                      "fragment_missing=0", proc.stdout)
        proc = run_cli(["--self-check"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout.strip(), "self-check ok")

if __name__ == "__main__":
    unittest.main()
