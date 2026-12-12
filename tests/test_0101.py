"""Tests for Sieve Notes 0.19.0: the HTML export fixes."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from sieve_notes import render_html_body, export_html  # noqa: E402


class TestLinkParensAndSchemes(unittest.TestCase):
    """the table: the four rows of the expectation table."""

    def _body(self, text):
        return render_html_body(text).strip()

    def test_javascript_with_parens_emits_text_only(self):
        self.assertEqual(self._body("[x](javascript:alert(1))"), "<p>x</p>")

    def test_javascript_without_parens_emits_text_only(self):
        self.assertEqual(self._body("[x](javascript:alert)"), "<p>x</p>")

    def test_nested_parens_in_url(self):
        self.assertEqual(self._body("[x](a(b)c)"),
                         '<p><a href="a(b)c">x</a></p>')

    def test_relative_link_unchanged(self):
        self.assertEqual(self._body("[x](./rel.md)"),
                         '<p><a href="./rel.md">x</a></p>')


class TestFrontmatterExport(unittest.TestCase):
    """the table: include_frontmatter=True prepends <pre class="frontmatter">."""

    NOTE = "---\ntitle: テスト\n---\n# 見出し\n"

    def test_include_frontmatter_true(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            vault.mkdir()
            (vault / "test.md").write_text(self.NOTE, encoding="utf-8")
            out_dir = Path(td) / "out"
            r = export_html(str(vault), "test.md", str(out_dir),
                            include_frontmatter=True)
            self.assertEqual(r["exit_code"], 0)
            html = (out_dir / "test.html").read_text(encoding="utf-8")
            self.assertIn(
                '<pre class="frontmatter">---\ntitle: テスト\n---</pre>',
                html)
            self.assertIn('<h1 id="見出し">見出し</h1>', html)

    def test_include_frontmatter_false(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            vault.mkdir()
            (vault / "test.md").write_text(self.NOTE, encoding="utf-8")
            out_dir = Path(td) / "out"
            r = export_html(str(vault), "test.md", str(out_dir),
                            include_frontmatter=False)
            self.assertEqual(r["exit_code"], 0)
            html = (out_dir / "test.html").read_text(encoding="utf-8")
            self.assertNotIn('<pre class="frontmatter">', html)
            self.assertIn('<h1 id="見出し">見出し</h1>', html)


class TestVersionBump(unittest.TestCase):
    def test_version_is_0110(self):
        import sieve_notes
        self.assertEqual(sieve_notes.__version__, "0.19.0")


if __name__ == "__main__":
    unittest.main()
