"""Tests for Sieve Notes 0.20.0: latex_to_mathml, math export, slides CSS."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from sieve_notes import latex_to_mathml, render_html_body  # noqa: E402


class TestLatexToMathml(unittest.TestCase):
    """the 16 expectations from the request."""

    def _inner(self, latex, display=False):
        r = latex_to_mathml(latex, display=display)
        self.assertEqual(r["state"], "rendered", f"{latex}: {r}")
        m = r["mathml"]
        s = m.index("<semantics>") + len("<semantics>")
        e = m.index("<annotation")
        return m[s:e]

    def test_x_caret_2(self):
        self.assertEqual(self._inner("x^2"),
                         "<msup><mi>x</mi><mn>2</mn></msup>")

    def test_frac_a_plus_b_2(self):
        self.assertEqual(self._inner("\\frac{a+b}{2}"),
                         "<mfrac><mrow><mi>a</mi><mo>+</mo><mi>b</mi></mrow>"
                         "<mn>2</mn></mfrac>")

    def test_sum_formula(self):
        self.assertEqual(self._inner("\\sum_{i=1}^{n} i = \\frac{n(n+1)}{2}"),
                         "<mrow><munderover><mo>\u2211</mo><mrow><mi>i</mi>"
                         "<mo>=</mo><mn>1</mn></mrow><mi>n</mi>"
                         "</munderover><mi>i</mi><mo>=</mo><mfrac><mrow>"
                         "<mi>n</mi><mo fence=\"true\" stretchy=\"false\">(</mo>"
                         "<mi>n</mi><mo>+</mo><mn>1</mn>"
                         "<mo fence=\"true\" stretchy=\"false\">)</mo></mrow>"
                         "<mn>2</mn></mfrac></mrow>")

    def test_sqrt_n(self):
        self.assertEqual(self._inner("\\sqrt[3]{x}"),
                         "<mroot><mi>x</mi><mn>3</mn></mroot>")

    def test_pmatrix(self):
        self.assertEqual(self._inner("\\begin{pmatrix}1&2\\\\3&4\\end{pmatrix}"),
                         "<mrow><mo fence=\"true\" stretchy=\"true\">(</mo>"
                         "<mtable><mtr><mtd><mn>1</mn></mtd><mtd><mn>2</mn>"
                         "</mtd></mtr><mtr><mtd><mn>3</mn></mtd><mtd><mn>4</mn>"
                         "</mtd></mtr></mtable>"
                         "<mo fence=\"true\" stretchy=\"true\">)</mo></mrow>")

    def test_mathbb_R(self):
        self.assertEqual(self._inner("\\mathbb{R}"), "<mi>\u211d</mi>")

    def test_integral(self):
        self.assertEqual(self._inner("\\int_0^1 f(x)\\,dx"),
                         "<mrow><msubsup><mo>\u222b</mo><mn>0</mn><mn>1</mn>"
                         "</msubsup><mi>f</mi>"
                         "<mo fence=\"true\" stretchy=\"false\">(</mo>"
                         "<mi>x</mi><mo fence=\"true\" stretchy=\"false\">)</mo>"
                         "<mspace width=\"0.1667em\"></mspace>"
                         "<mi>d</mi><mi>x</mi></mrow>")

    def test_left_right(self):
        self.assertEqual(self._inner("\\left( \\frac12 \\right)"),
                         "<mrow><mo fence=\"true\" stretchy=\"true\">(</mo>"
                         "<mfrac><mn>1</mn><mn>2</mn></mfrac>"
                         "<mo fence=\"true\" stretchy=\"true\">)</mo></mrow>")

    def test_le(self):
        self.assertEqual(self._inner("a \\le b"),
                         "<mrow><mi>a</mi><mo>\u2264</mo><mi>b</mi></mrow>")

    def test_alpha_1(self):
        self.assertEqual(self._inner("\\alpha_1"),
                         "<msub><mi>\u03b1</mi><mn>1</mn></msub>")

    def test_x_i_caret_2(self):
        self.assertEqual(self._inner("x_i^2"),
                         "<msubsup><mi>x</mi><mi>i</mi><mn>2</mn>"
                         "</msubsup>")

    def test_text(self):
        self.assertEqual(self._inner("\\text{if } x"),
                         "<mrow><mtext>if </mtext><mi>x</mi></mrow>")

    def test_display_attr(self):
        r = latex_to_mathml("x^2", display=True)
        self.assertIn('display="block"', r["mathml"])

    def test_not_rendered_unsupported_command(self):
        r = latex_to_mathml("\\foo{x}")
        self.assertEqual(r["state"], "not_rendered")
        self.assertEqual(r["reason"], "unsupported_command")

    def test_not_rendered_unsupported_env(self):
        r = latex_to_mathml("\\begin{CD}\\A\\longrightarrow\\B\\end{CD}")
        self.assertEqual(r["state"], "not_rendered")
        self.assertEqual(r["reason"], "unsupported_environment")
        self.assertEqual(r["command"], "CD")

    def test_not_rendered_unbalanced(self):
        r = latex_to_mathml("\\frac{a}{b")
        self.assertEqual(r["state"], "not_rendered")
        self.assertEqual(r["reason"], "unbalanced")

    def test_not_rendered_empty(self):
        r = latex_to_mathml("   ")
        self.assertEqual(r["state"], "not_rendered")
        self.assertEqual(r["reason"], "empty")

    def test_xml_well_formed(self):
        for latex in ["x^2", "\\frac{a+b}{2}", "\\sum_{i=1}^{n} i",
                       "\\sqrt[3]{x}", "\\mathbb{R}", "\\int_0^1 f(x)\\,dx",
                       "a \\le b", "\\alpha_1", "x_i^2", "\\text{if } x",
                       "\\begin{pmatrix}1&2\\\\3&4\\end{pmatrix}",
                       "\\left( \\frac12 \\right)"]:
            r = latex_to_mathml(latex)
            if r["state"] == "rendered":
                ET.fromstring(r["mathml"])

    def test_determinism(self):
        r1 = latex_to_mathml("\\frac{a}{b}")
        r2 = latex_to_mathml("\\frac{a}{b}")
        self.assertEqual(r1["mathml"], r2["mathml"])


class TestRenderHtmlBodyMath(unittest.TestCase):
    """math='raw' is unchanged; math='mathml' converts."""

    NOTE = ("# 数式\n\n"
            "インラインは $x^2$ と $\\alpha_1$ です。\n\n"
            "$$\n\\frac{a}{b}\n$$\n\n"
            "未対応は $\\foo{x}$ です。\n")

    def test_raw_is_unchanged(self):
        body = render_html_body(self.NOTE)
        self.assertIn('<code class="math">$x^2$</code>', body)
        self.assertIn('<pre class="math">', body)

    def test_mathml_converts_inline(self):
        body = render_html_body(self.NOTE, math="mathml")
        self.assertIn("<math xmlns=", body)
        self.assertIn("<msup><mi>x</mi><mn>2</mn></msup>", body)
        self.assertIn("<msub><mi>\u03b1</mi><mn>1</mn></msub>", body)

    def test_mathml_converts_block(self):
        body = render_html_body(self.NOTE, math="mathml")
        self.assertIn('<div class="math-block">', body)
        self.assertIn('display="block"', body)
        self.assertIn("<mfrac><mi>a</mi><mi>b</mi></mfrac>", body)

    def test_mathml_keeps_unrendered_raw(self):
        body = render_html_body(self.NOTE, math="mathml")
        self.assertIn('<code class="math">$\\foo{x}$</code>', body)

    def test_no_script(self):
        body = render_html_body(self.NOTE, math="mathml")
        self.assertNotIn("<script", body)


class TestSlidesCssFix(unittest.TestCase):
    """the CSS fix from the request."""

    def test_position_relative(self):
        from sieve_notes import _SLIDES_STYLE
        self.assertIn("position:relative", _SLIDES_STYLE)
        self.assertNotIn("position:fixed", _SLIDES_STYLE)

    def test_scroll_snap_on_html(self):
        from sieve_notes import _SLIDES_STYLE
        self.assertIn("html{scroll-snap-type", _SLIDES_STYLE)

    def test_last_slide_no_break(self):
        from sieve_notes import _SLIDES_STYLE
        self.assertIn("break-after:auto", _SLIDES_STYLE)


class TestVersion(unittest.TestCase):
    def test_version(self):
        import sieve_notes
        self.assertEqual(sieve_notes.__version__, "0.35.0")


if __name__ == "__main__":
    unittest.main()
