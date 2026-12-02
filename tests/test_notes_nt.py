"""Sieve Notes 0.2.0 — acceptance tests for observation, block trees and conversion.

Conventions:
    - Expected paths are built with as_posix() (OS independent).
    - Child processes set encoding="utf-8" explicitly; results are compared as bytes.
    - No test measures time and compares it.
    - Tests that depend on the disk (symbolic links, ...) skip when they cannot be created.
"""

import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402

CLI = [sys.executable, str(REPO / "sieve_notes.py")]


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
            self.assertIn("Version: 0.2.0", meta)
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
        self.assertEqual(sieve_notes.__version__, "0.2.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.2.0"', pyproject)
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(changelog.startswith("## [0.2.0]"))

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
            (assets / "sieve_notes-0.2.0-py3-none-any.whl").write_bytes(b"w")
            (assets / "sieve_notes-0.2.0.tar.gz").write_bytes(b"s")
            (assets / "SHA256SUMS.txt").write_bytes(b"sums\n")
            proc = subprocess.run(
                [sys.executable, str(tool),
                 "--assets-dir", str(assets)],
                capture_output=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            (assets / "sieve_notes-0.2.0-py3-none-any.whl").unlink()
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
            (assets / "sieve_notes-0.2.0.tar.gz").write_bytes(b"s")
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
            assets = [{"name": "sieve_notes-0.2.0-py3-none-any.whl"},
                      {"name": "sieve_notes-0.2.0.tar.gz"},
                      {"name": "SHA256SUMS.txt"}]
            listing.write_text(json.dumps(
                [{"tag_name": "v0.2.0", "draft": True,
                  "assets": assets}]), encoding="utf-8")
            proc = run_check(listing, "v0.2.0")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            listing.write_text(json.dumps(
                [{"tag_name": "v0.2.0", "draft": True,
                  "assets": assets[1:]}]), encoding="utf-8")
            self.assertEqual(run_check(listing, "v0.2.0").returncode, 1)
            listing.write_text(json.dumps(
                [{"tag_name": "v0.2.0", "draft": False,
                  "assets": assets}]), encoding="utf-8")
            self.assertEqual(run_check(listing, "v0.2.0").returncode, 1)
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
    """Version 0.2.0 and the CHANGELOG section (3-5 user-facing items).
    The README and docs descriptions of math are pinned in the docs commit
    (the tests ride with the files they describe)."""

    def test_version_pins_agree(self):
        self.assertEqual(sieve_notes.__version__, "0.2.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.2.0"', pyproject)

    def test_changelog_newest_section_has_three_to_five_items(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        section = changelog.split("\n## [", 1)[0]
        items = [l for l in section.split("\n") if l.startswith("- ")]
        self.assertGreaterEqual(len(items), 3)
        self.assertLessEqual(len(items), 5)
        self.assertIn("math_blocks", section)

    def test_readmes_describe_math_and_drop_tags(self):
        en = (REPO / "README.md").read_text(encoding="utf-8")
        ja = (REPO / "README.ja.md").read_text(encoding="utf-8")
        self.assertIn("- Math (inline `$…$`, display `$$…$$`)", en)
        self.assertNotIn("- Tags\n", en)
        self.assertIn("- 数式（インライン `$…$`、表示 `$$…$$`）", ja)
        self.assertNotIn("- タグ\n", ja)
        self.assertEqual(en.count("# Sieve Notes v0.2.0"), 1)
        self.assertEqual(ja.count("# Sieve Notes v0.2.0"), 1)

    def test_docs_describe_math_and_drop_tags(self):
        formats = (REPO / "docs" / "formats.md").read_text(encoding="utf-8")
        self.assertIn("Math (inline `$…$`, display `$$…$$`)", formats)
        self.assertNotIn("| Tags ", formats)
        self.assertNotIn("https://obsidian.md/help/tags", formats)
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


if __name__ == "__main__":
    unittest.main()
