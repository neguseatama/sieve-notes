"""Tests for Sieve Notes 0.17.1: export math/toc args and slides CSS."""

import inspect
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
from sieve_notes import export_html, export_vault, export_slides  # noqa: E402

VAULT_SRC = str(REPO / "examples" / "vault_wikilink")

DECK_MD = (
    "---\ntitle: 発表\n---\n"
    "# 発表\n\n導入の文。\n\n---\n\n"
    "## 背景\n\n- 一\n- 二\n\n---\n\n"
    "## まとめ\n\n結論\n"
)

MATH_NOTE = (
    "# 数式\n\n"
    "インラインは $x^2$ です。\n\n"
    "$$\n\\frac{a}{b}\n$$\n"
)


def _prep_vault(td, content=None, name="deck.md"):
    v = os.path.join(td, "v")
    shutil.copytree(VAULT_SRC, v)
    if content is not None:
        with open(os.path.join(v, name), "w", encoding="utf-8",
                  newline="\n") as f:
            f.write(content)
    return v


class TestExportHtmlMathArg(unittest.TestCase):
    """export_html accepts math='mathml'."""

    def test_math_arg_exists(self):
        sig = inspect.signature(export_html)
        self.assertIn("math", sig.parameters)
        self.assertEqual(sig.parameters["math"].default, "raw")

    def test_math_mathml_produces_math_tag(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td, MATH_NOTE, "math.md")
            out = os.path.join(td, "out")
            r = export_html(v, "math.md", out, math="mathml")
            self.assertEqual(r["exit_code"], 0)
            html = Path(out, "math.html").read_text("utf-8")
            self.assertIn("<math ", html)
            self.assertIn("<msup>", html)
            self.assertIn('display="block"', html)

    def test_math_raw_has_no_math_tag(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td, MATH_NOTE, "math.md")
            out = os.path.join(td, "out")
            r = export_html(v, "math.md", out, math="raw")
            self.assertEqual(r["exit_code"], 0)
            html = Path(out, "math.html").read_text("utf-8")
            self.assertNotIn("<math ", html)
            self.assertIn('<code class="math">', html)


class TestExportHtmlToc(unittest.TestCase):
    """export_html accepts toc=True."""

    def test_toc_arg_exists(self):
        sig = inspect.signature(export_html)
        self.assertIn("toc", sig.parameters)
        self.assertEqual(sig.parameters["toc"].default, False)

    def test_toc_true_inserts_nav(self):
        note = "# 使い方\n\n## 保存と復旧\n\n内容。\n\n## 戻る\n\n戻る。\n"
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td, note, "note.md")
            out = os.path.join(td, "out")
            r = export_html(v, "note.md", out, toc=True)
            self.assertEqual(r["exit_code"], 0)
            html = Path(out, "note.html").read_text("utf-8")
            self.assertIn('<nav class="toc">', html)
            self.assertIn("目次", html)
            self.assertIn("#保存と復旧", html)
            self.assertIn("#戻る", html)

    def test_toc_false_no_nav(self):
        note = "# 使い方\n\n## 保存と復旧\n\n内容。\n\n## 戻る\n\n戻る。\n"
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td, note, "note.md")
            out = os.path.join(td, "out")
            r = export_html(v, "note.md", out, toc=False)
            self.assertEqual(r["exit_code"], 0)
            html = Path(out, "note.html").read_text("utf-8")
            self.assertNotIn('<nav class="toc">', html)

    def test_toc_single_item_no_nav(self):
        note = "# 題\n\n## 一\n\n内容。\n"
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td, note, "note.md")
            out = os.path.join(td, "out")
            r = export_html(v, "note.md", out, toc=True)
            html = Path(out, "note.html").read_text("utf-8")
            self.assertNotIn('<nav class="toc">', html)


class TestExportVaultMathToc(unittest.TestCase):
    """export_vault accepts math and toc."""

    def test_args_exist(self):
        sig = inspect.signature(export_vault)
        self.assertIn("math", sig.parameters)
        self.assertIn("toc", sig.parameters)

    def test_math_mathml(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td, MATH_NOTE, "math.md")
            out = os.path.join(td, "out")
            r = export_vault(v, out, math="mathml")
            self.assertEqual(r["exit_code"], 0)
            html = Path(out, "math.html").read_text("utf-8")
            self.assertIn("<math ", html)


class TestExportSlidesMathToc(unittest.TestCase):
    """export_slides accepts math, refuses toc."""

    def test_math_arg_exists(self):
        sig = inspect.signature(export_slides)
        self.assertIn("math", sig.parameters)

    def test_toc_refused(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td, DECK_MD)
            out = os.path.join(td, "out")
            r = export_slides(v, "deck.md", out, toc=True)
            self.assertEqual(r.get("error"), "invalid_arguments")

    def test_math_mathml_in_slides(self):
        slide = "# T\n\n$x^2$\n"
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td, slide, "s.md")
            out = os.path.join(td, "out")
            r = export_slides(v, "s.md", out, math="mathml")
            self.assertEqual(r["exit_code"], 0)
            html = Path(out, "s.slides.html").read_text("utf-8")
            self.assertIn("<math ", html)


class TestSlidesCssBodyMargin(unittest.TestCase):
    """body margin is zeroed for slides."""

    def test_body_zeroed(self):
        from sieve_notes import _SLIDES_STYLE
        self.assertIn("body{max-width:none;margin:0;padding:0}",
                      _SLIDES_STYLE)

    def test_print_body_zeroed(self):
        from sieve_notes import _SLIDES_STYLE
        self.assertIn("@media print{body{margin:0;padding:0}",
                      _SLIDES_STYLE)


class TestCliMathFlag(unittest.TestCase):
    """CLI --math mathml produces <math> in output."""

    def test_cli_export_html_math(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td, MATH_NOTE, "math.md")
            out = os.path.join(td, "out")
            proc = subprocess.run(
                [sys.executable, "-m", "sieve_notes", "export-html",
                 v, "math.md", "--out", out, "--math", "mathml"],
                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            html = Path(out, "math.html").read_text("utf-8")
            self.assertIn("<math ", html)

    def test_cli_export_html_toc(self):
        note = "# T\n\n## A\n\nx\n\n## B\n\ny\n"
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td, note, "n.md")
            out = os.path.join(td, "out")
            proc = subprocess.run(
                [sys.executable, "-m", "sieve_notes", "export-html",
                 v, "n.md", "--out", out, "--toc"],
                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            html = Path(out, "n.html").read_text("utf-8")
            self.assertIn('<nav class="toc">', html)


class TestVersion(unittest.TestCase):
    def test_version(self):
        self.assertEqual(sieve_notes.__version__, "0.17.1")


if __name__ == "__main__":
    unittest.main()
