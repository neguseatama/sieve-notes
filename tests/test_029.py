"""Tests for Sieve Notes 0.35.0: the math conversion covers the wider
closed command set (the fixed Unicode tables, the structures, the
environments, the equation tag and the macro definitions), a failed
conversion names its command, `diagnose --checks math` observes the
vault, `latex_to_unicode` converts the simple expressions, and the
diagram exports carry the per-document marker ids (`arrow-1`,
`arrow-2`, ...) while the standalone SVG keeps `arrow`.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - The random-string invariants run on fixed seeds, so every run is
      the same byte for byte.
"""
import importlib.util
import io
import json
import random
import re
import sys
import tempfile
import unittest
from pathlib import Path

import sieve_notes
from sieve_notes import (
    DIAGNOSE_CHECKS,
    MATH_ACCENT_COMMANDS,
    MATH_EQUATION_ENVS,
    MATH_EXTRA_ENVS,
    MATH_FINDING_KINDS,
    MATH_FENCE_COMMANDS,
    MATH_FONT_COMMANDS,
    MATH_REFUSED_COMMANDS,
    MATH_REFUSED_ENVS,
    MATH_STRUCTURE_COMMANDS,
    MATH_SYMBOL_COMMANDS,
    MATHML_REASON_WORDS,
    latex_to_mathml,
    latex_to_unicode,
    render_mermaid,
)

def _find_repo_root():
    """The root that carries `tests/fixtures` (the repository in the
    checkout, the copied tree of the wheel feature check)."""
    here = Path(__file__).resolve().parent
    for cand in (here, here.parent):
        if (cand / "tests" / "fixtures" / "mathml_027.json").is_file():
            return cand
    return here.parent


REPO = _find_repo_root()


class _Stdout:
    """A stdout stand-in that captures the bytes the CLI writes."""

    def __init__(self):
        self.buffer = io.BytesIO()


def run_cli(args):
    """Run one CLI call in process; returns (exit code, output text)."""
    out = _Stdout()
    old = sys.stdout
    sys.stdout = out
    try:
        code = sieve_notes.main(list(args))
    finally:
        sys.stdout = old
    return code, out.buffer.getvalue().decode("utf-8")


def make_vault(root, files):
    for name, body in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(body, bytes):
            target.write_bytes(body)
        else:
            # write_bytes, not write_text: the Windows text mode would
            # turn the \n of the body into \r\n, and the byte rules of
            # these tests compare read_bytes with the text above
            target.write_bytes(body.encode("utf-8"))
    return root


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files):
        root = Path(tempfile.mkdtemp(prefix="nt029-"))
        return make_vault(root, files)


def inner(mathml):
    """The element run of one rendered MathML (the wrapper goes away)."""
    m = re.search(r"<semantics>(.*)<annotation", mathml, re.S)
    return m.group(1)


class T29_01_FontsSymbolsFences(unittest.TestCase):
    """The fonts ride the fixed tables; the symbols and the fences draw."""

    def test_the_font_design_values(self):
        cases = [
            ("\\boldsymbol{\\alpha}", "\U0001D736"),
            ("\\mathcal{L}", "\u2112"),
            ("\\mathcal{A}", "\U0001D49C"),
            ("\\mathfrak{g}", "\U0001D524"),
            ("\\mathit{x}", "\U0001D465"),
            ("\\mathsf{A}", "\U0001D5A0"),
            ("\\mathtt{x}", "\U0001D6A1"),
        ]
        for latex, want in cases:
            r = latex_to_mathml(latex)
            self.assertEqual(r["state"], "rendered", latex)
            self.assertEqual(r["command"], None, latex)
            self.assertIn("<mi>%s</mi>" % want, r["mathml"], latex)

    def test_the_font_tables_and_the_exceptions(self):
        tables = sieve_notes.MATH_ALNUM_TABLES
        self.assertEqual(tables["script"]["B"], "\u212C")
        self.assertEqual(tables["script"]["e"], "\u212F")
        self.assertEqual(tables["fraktur"]["C"], "\u212D")
        self.assertEqual(tables["fraktur"]["Z"], "\u2128")
        self.assertEqual(tables["mathit"]["h"], "\u210E")
        self.assertEqual(tables["mathit"]["\u03b1"], "\U0001D6FC")
        self.assertEqual(tables["boldsymbol"]["\u03d1"], "\U0001D751")
        # every value maps onto a distinct character
        for style, table in tables.items():
            self.assertEqual(len(set(table.values())), len(table), style)

    def test_the_fonts_reject_what_the_tables_do_not_carry(self):
        for latex, cmd in (("\\mathcal{\\alpha}", "mathcal"),
                           ("\\mathfrak{\\alpha}", "mathfrak"),
                           ("\\mathsf{\\alpha}", "mathsf"),
                           ("\\mathtt{\\alpha}", "mathtt"),
                           ("\\mathit{x^2}", "mathit"),
                           ("\\mathbb{a}", "mathbb")):
            r = latex_to_mathml(latex)
            self.assertEqual(r["state"], "not_rendered", latex)
            self.assertEqual(r["reason"], "unsupported_command", latex)
            self.assertEqual(r["command"], cmd, latex)

    def test_the_multi_letter_double_struck_group(self):
        r = latex_to_mathml("\\mathbb{NQZ}")
        self.assertEqual(r["state"], "rendered")
        self.assertIn("\u2115\u211a\u2124", r["mathml"])

    def test_the_symbols_and_the_letter_names(self):
        pairs = [
            ("\\circ", "\u2218"), ("\\ell", "\u2113"), ("\\hbar", "\u210f"),
            ("\\aleph", "\u2135"), ("\\mapsto", "\u21a6"),
            ("\\perp", "\u22a5"), ("\\parallel", "\u2225"),
            ("\\angle", "\u2220"), ("\\ll", "\u226a"), ("\\gg", "\u226b"),
            ("\\simeq", "\u2243"), ("\\cong", "\u2245"),
            ("\\propto", "\u221d"), ("\\therefore", "\u2234"),
            ("\\because", "\u2235"), ("\\Re", "\u211c"), ("\\Im", "\u2111"),
            ("\\vdots", "\u22ee"), ("\\ddots", "\u22f1"),
            ("\\imath", "\u0131"), ("\\jmath", "\u0237"),
        ]
        for latex, want in pairs:
            r = latex_to_mathml(latex)
            self.assertEqual(r["state"], "rendered", latex)
            self.assertIn(want, r["mathml"], latex)

    def test_the_fence_commands_and_the_left_fences(self):
        pairs = [
            ("\\langle x \\rangle", "\u27e8", "\u27e9"),
            ("\\lfloor x \\rfloor", "\u230a", "\u230b"),
            ("\\lceil x \\rceil", "\u2308", "\u2309"),
            ("\\lVert v \\rVert", "\u2016", "\u2016"),
            ("\\| v \\|", "\u2016", "\u2016"),
        ]
        for latex, first, second in pairs:
            r = latex_to_mathml(latex)
            self.assertEqual(r["state"], "rendered", latex)
            self.assertIn(first, r["mathml"], latex)
            self.assertIn(second, r["mathml"], latex)
        for latex, fence in (("\\left\\| v \\right\\|", "\u2016"),
                             ("\\left\\lfloor x \\right\\rfloor", "\u230a"),
                             ("\\left\\lceil x \\right\\rceil", "\u2308"),
                             ("\\left\\lVert v \\right\\rVert", "\u2016"),
                             ("\\left\\{ x \\right\\}", "{"),
                             ("\\left. x \\right)", "x")):
            r = latex_to_mathml(latex)
            self.assertEqual(r["state"], "rendered", latex)
            self.assertIn(fence, r["mathml"], latex)

    def test_the_negation_overlay(self):
        self.assertIn("<mo>\u2260</mo>",
                      inner(latex_to_mathml("\\not=")["mathml"]))
        self.assertIn("<mo>\u2209</mo>",
                      inner(latex_to_mathml("\\not\\in")["mathml"]))
        r = latex_to_mathml("\\not\\equiv")
        self.assertIn("\u2261\u0338", r["mathml"])
        r = latex_to_mathml("a \\not< b")
        self.assertIn("&lt;\u0338", r["mathml"])
        for latex in ("\\not\\foobar", "\\not x"):
            r = latex_to_mathml(latex)
            self.assertEqual(r["state"], "not_rendered", latex)
            self.assertEqual(r["command"], "not", latex)

    def test_the_accents_and_the_lines(self):
        cases = [
            ("\\dot{a}", "\u02d9"), ("\\ddot{a}", "\u00a8"),
            ("\\widehat{ab}", "^"), ("\\widetilde{ab}", "~"),
            ("\\overrightarrow{v}", "\u2192"),
            ("\\overleftarrow{v}", "\u2190"),
            ("\\underline{x}", "_"),
        ]
        for latex, want in cases:
            r = latex_to_mathml(latex)
            self.assertEqual(r["state"], "rendered", latex)
            self.assertIn(want, r["mathml"], latex)
        r = latex_to_mathml("\\hat{\\imath}")
        self.assertEqual(r["state"], "rendered")
        self.assertIn("\u0131", r["mathml"])
        self.assertIn("^", r["mathml"])


class T29_02_Structures(unittest.TestCase):
    """The structures draw the forms the design pins (the shapes stay
    the ones the request carries)."""

    def test_the_binomial_and_the_style_fractions(self):
        r = inner(latex_to_mathml("\\binom{n}{k}")["mathml"])
        self.assertIn('<mfrac linethickness="0">', r)
        self.assertIn('<mo fence="true" stretchy="true">(</mo>', r)
        r = inner(latex_to_mathml("\\dfrac{a}{b}")["mathml"])
        self.assertIn('<mstyle displaystyle="true"><mfrac>', r)
        r = inner(latex_to_mathml("\\tfrac{a}{b}")["mathml"])
        self.assertIn('<mstyle displaystyle="false"><mfrac>', r)
        r = inner(latex_to_mathml("\\dbinom{n}{k}")["mathml"])
        self.assertIn('<mstyle displaystyle="true">', r)
        r = inner(latex_to_mathml("\\tbinom{n}{k}")["mathml"])
        self.assertIn('<mstyle displaystyle="false">', r)

    def test_the_infix_fractions(self):
        r = inner(latex_to_mathml("{n \\choose k}")["mathml"])
        self.assertIn('<mfrac linethickness="0">', r)
        r = inner(latex_to_mathml("a \\over b")["mathml"])
        self.assertIn("<mfrac>", r)
        r = inner(latex_to_mathml("a \\atop b")["mathml"])
        self.assertIn('<mfrac linethickness="0">', r)
        r = inner(latex_to_mathml("\\left(a \\over b\\right)")["mathml"])
        self.assertIn("<mfrac>", r)

    def test_the_brace_groups_carry_their_labels(self):
        r = inner(latex_to_mathml("\\underbrace{a+b}_{c}")["mathml"])
        self.assertEqual(
            r,
            "<munder><munder><mrow><mi>a</mi><mo>+</mo>"
            "<mi>b</mi></mrow><mo>\u23df</mo></munder>"
            "<mi>c</mi></munder>")
        r = inner(latex_to_mathml("\\overbrace{x}^{n}")["mathml"])
        self.assertIn("\u23de", r)
        self.assertIn("<mover><mover>", r)

    def test_the_over_and_under_sets(self):
        r = inner(latex_to_mathml("A \\xrightarrow{f} B")["mathml"])
        self.assertIn('<mo stretchy="true">\u2192</mo>', r)
        self.assertIn("<mover>", r)
        r = inner(latex_to_mathml("A \\xrightarrow[b]{f} B")["mathml"])
        self.assertIn("<munderover>", r)
        self.assertIn("<mi>b</mi>", r)
        r = inner(latex_to_mathml("A \\xleftarrow{f} B")["mathml"])
        self.assertIn('<mo stretchy="true">\u2190</mo>', r)
        r = inner(latex_to_mathml("\\overset{f}{\\to}")["mathml"])
        self.assertEqual(r, "<mover><mo>\u2192</mo><mi>f</mi></mover>")
        r = inner(latex_to_mathml("\\underset{a}{x}")["mathml"])
        self.assertEqual(r, "<munder><mi>x</mi><mi>a</mi></munder>")
        r = inner(latex_to_mathml("\\stackrel{\\text{def}}{=}")["mathml"])
        self.assertIn("<mover>", r)

    def test_the_substack_the_limits_and_the_styles(self):
        r = inner(latex_to_mathml("\\sum_{\\substack{i \\\\ j}}")["mathml"])
        self.assertIn('<mtable columnalign="center">', r)
        self.assertIn("<mtr><mtd><mi>i</mi></mtd></mtr>", r)
        r = inner(latex_to_mathml("\\sum\\limits_{i}")["mathml"])
        self.assertIn("<munder><mo>\u2211</mo>", r)
        r = inner(latex_to_mathml("\\int\\nolimits_0^1")["mathml"])
        self.assertIn("<msubsup><mo>\u222b</mo>", r)
        r = inner(latex_to_mathml("\\displaystyle x^2")["mathml"])
        self.assertIn('<mstyle displaystyle="true">', r)
        r = inner(latex_to_mathml("\\textstyle \\frac{a}{b}")["mathml"])
        self.assertIn('<mstyle displaystyle="false">', r)

    def test_the_spaces_the_phantom_and_the_mods(self):
        r = inner(latex_to_mathml("\\phantom{x}")["mathml"])
        self.assertEqual(r, "<mphantom><mi>x</mi></mphantom>")
        r = inner(latex_to_mathml("a \\! b")["mathml"])
        self.assertIn('<mspace width="-0.1667em"></mspace>', r)
        r = inner(latex_to_mathml("a \\hspace{1.5em} b")["mathml"])
        self.assertIn('<mspace width="1.5em"></mspace>', r)
        self.assertEqual(latex_to_mathml("a \\hspace{\\fill} b")["command"],
                         "hspace")
        r = inner(latex_to_mathml("a \\bmod 3")["mathml"])
        self.assertIn("<mo>mod</mo>", r)
        r = inner(latex_to_mathml("x \\pmod{n}")["mathml"])
        self.assertIn("(</mo><mo>mod</mo>", r)
        r = inner(latex_to_mathml("x \\pod{n}")["mathml"])
        self.assertIn("(</mo><mi>n</mi>", r)

    def test_the_equation_tag(self):
        r = inner(latex_to_mathml("x=1 \\tag{1}")["mathml"])
        self.assertEqual(
            r,
            "<mtable><mtr><mtd><mrow><mi>x</mi><mo>=</mo>"
            "<mn>1</mn></mrow></mtd><mtd><mtext>(1)</mtext></mtd>"
            "</mtr></mtable>")
        r = latex_to_mathml("x \\tag")
        self.assertEqual(r["reason"], "unbalanced")
        self.assertEqual(r["command"], None)


class T29_03_Environments(unittest.TestCase):
    """The wider environments: the column spec, the alignments and the
    curly braces; the refused environment names its name."""

    def test_the_array_carries_the_column_spec(self):
        r = inner(latex_to_mathml(
            "\\begin{array}{cc}a&b\\\\c&d\\end{array}")["mathml"])
        self.assertIn('<mtable columnalign="center center">', r)
        r = inner(latex_to_mathml(
            "\\begin{array}{lr}a&b\\\\c&d\\end{array}")["mathml"])
        self.assertIn('<mtable columnalign="left right">', r)
        r = inner(latex_to_mathml(
            "\\begin{array}{|c|}a\\\\b\\end{array}")["mathml"])
        self.assertIn('<mtable columnalign="center">', r)
        r = latex_to_mathml("\\begin{array}{x}a\\end{array}")
        self.assertEqual(r["reason"], "unsupported_environment")
        self.assertEqual(r["command"], "array")

    def test_the_split_gather_and_bmatrix(self):
        r = inner(latex_to_mathml(
            "\\begin{split} a &= b \\\\ c &= d \\end{split}")["mathml"])
        self.assertIn('<mtable columnalign="right left">', r)
        r = inner(latex_to_mathml(
            "\\begin{gather} a \\\\ b \\end{gather}")["mathml"])
        self.assertIn('<mtable columnalign="center">', r)
        r = inner(latex_to_mathml(
            "\\begin{gathered} a \\\\ b \\end{gathered}")["mathml"])
        self.assertIn('<mtable columnalign="center">', r)
        r = inner(latex_to_mathml(
            "\\begin{Bmatrix} 1 \\\\ 2 \\end{Bmatrix}")["mathml"])
        self.assertIn('<mo fence="true" stretchy="true">{</mo>', r)
        self.assertIn('<mo fence="true" stretchy="true">}</mo>', r)

    def test_the_refused_environment_names_itself(self):
        r = latex_to_mathml("\\begin{CD}\\A\\longrightarrow\\B\\end{CD}")
        self.assertEqual(r["state"], "not_rendered")
        self.assertEqual(r["reason"], "unsupported_environment")
        self.assertEqual(r["command"], "CD")


class T29_04_MacroDefinitions(unittest.TestCase):
    """The `\\newcommand` definitions ride one formula, carry 0 to 9
    arguments and refuse their own recursion."""

    def test_the_zero_argument_definition(self):
        r = latex_to_mathml("\\newcommand{\\R}{\\mathbb{R}} \\R")
        self.assertEqual(r["state"], "rendered")
        self.assertIn("\u211d", r["mathml"])
        r = latex_to_mathml("\\renewcommand{\\R}{\\mathbb{Q}} \\R")
        self.assertEqual(r["state"], "rendered")
        self.assertIn("\u211a", r["mathml"])

    def test_the_one_argument_definition(self):
        r = latex_to_mathml("\\newcommand{\\f}[1]{#1^2} \\f{x}")
        self.assertEqual(r["state"], "rendered")
        self.assertEqual(
            inner(r["mathml"]), "<msup><mi>x</mi><mn>2</mn></msup>")
        r = latex_to_mathml("\\newcommand{\\f}[1]{#1^2} \\f{y+1}")
        self.assertEqual(r["state"], "rendered")
        # the argument rides the body text, so the square binds to the
        # last token (the same reading the macro definition carries)
        self.assertIn("<msup><mn>1</mn><mn>2</mn></msup>", r["mathml"])
        r = latex_to_mathml("\\newcommand{\\g}[2]{#1 \\times #2} \\g{a}{b}")
        self.assertEqual(r["state"], "rendered")
        self.assertIn("<mo>\u00d7</mo>", r["mathml"])
        r = latex_to_mathml("\\newcommand\\h{\\ell} \\h")
        self.assertEqual(r["state"], "rendered")
        self.assertIn("\u2113", r["mathml"])

    def test_the_definition_scopes_one_formula(self):
        first = latex_to_mathml("\\newcommand{\\R}{\\mathbb{R}} \\R")
        second = latex_to_mathml("\\R")
        self.assertEqual(first["state"], "rendered")
        self.assertEqual(second["reason"], "unsupported_command")
        self.assertEqual(second["command"], "R")

    def test_the_recursion_stops(self):
        r = latex_to_mathml("\\newcommand{\\a}{\\a} \\a")
        self.assertEqual(r["state"], "not_rendered")
        self.assertEqual(r["reason"], "macro_recursion")
        self.assertEqual(r["command"], None)
        r = latex_to_mathml("\\newcommand{\\a}{\\b} \\newcommand{\\b}{\\a} \\a")
        self.assertEqual(r["reason"], "macro_recursion")
        # a definition inside an environment body stays visible (the
        # same formula)
        r = latex_to_mathml(
            "\\newcommand{\\R}{\\mathbb{R}} "
            "\\begin{pmatrix}\\R&0\\\\0&\\R\\end{pmatrix}")
        self.assertEqual(r["state"], "rendered")
        self.assertEqual(r["mathml"].count("\u211d"), 2)

    def test_the_bad_definitions_refuse(self):
        for latex, cmd in (
                ("\\newcommand{\\1}{x} \\1", "newcommand"),
                ("\\newcommand{\\R}[0]{\\mathbb{R}} \\R", "newcommand"),
                ("\\newcommand{\\R}[12]{x} \\R", "newcommand"),
                ("\\newcommand{\\R}[1][q]{x} \\R", "newcommand")):
            r = latex_to_mathml(latex)
            self.assertEqual(r["state"], "not_rendered", latex)
            self.assertEqual(r["command"], cmd, latex)


class T29_05_ReasonAndCommand(unittest.TestCase):
    """The result carries `command` (the first name that stops the
    render; the other reasons keep `null`) and the refused list."""

    def test_the_command_key(self):
        r = latex_to_mathml("\\foobar{x}")
        self.assertEqual(r["reason"], "unsupported_command")
        self.assertEqual(r["command"], "foobar")
        r = latex_to_mathml("\\color{red}{x}")
        self.assertEqual(r["command"], "color")
        r = latex_to_mathml("{x")
        self.assertEqual(r["reason"], "unbalanced")
        self.assertEqual(r["command"], None)
        r = latex_to_mathml("   ")
        self.assertEqual(r["reason"], "empty")
        self.assertEqual(r["command"], None)
        # 0.34.0: gather* draws now, so the command name rides the
        # alignat that still stays outside the drawn set
        r = latex_to_mathml("\\begin{alignat} a \\end{alignat}")
        self.assertEqual(r["command"], "alignat")
        self.assertEqual(list(r.keys()),
                         ["command", "mathml", "reason", "state"])

    def test_the_refused_closed_list(self):
        for cmd in MATH_REFUSED_COMMANDS:
            r = latex_to_mathml("\\%s{x}" % cmd)
            self.assertEqual(r["state"], "not_rendered", cmd)
            self.assertEqual(r["reason"], "unsupported_command", cmd)
            self.assertEqual(r["command"], cmd, cmd)
        r = latex_to_mathml("\\htmlStyle{color: red}{x}")
        self.assertEqual(r["command"], "htmlStyle")
        r = latex_to_mathml("\\verb|x|")
        self.assertEqual(r["command"], "verb")
        for env in MATH_REFUSED_ENVS:
            r = latex_to_mathml(
                "\\begin{%s} a \\end{%s}" % (env, env))
            self.assertEqual(r["reason"], "unsupported_environment", env)
            self.assertEqual(r["command"], env, env)

    def test_the_closed_vocabularies(self):
        self.assertEqual(
            MATHML_REASON_WORDS,
            ("unsupported_command", "unsupported_environment",
             "unbalanced", "empty", "macro_recursion"))
        self.assertEqual(MATH_FINDING_KINDS, ("math_not_rendered",))
        # 0.35.0: the canvas check rides the diagnose checks
        self.assertEqual(DIAGNOSE_CHECKS,
                         ("markdown", "attachments", "duplicates",
                          "mermaid", "math", "chart", "canvas"))
        self.assertEqual(len(MATH_FONT_COMMANDS), 7)
        self.assertEqual(len(MATH_ACCENT_COMMANDS), 7)
        self.assertEqual(len(MATH_STRUCTURE_COMMANDS), 30)
        self.assertEqual(len(MATH_SYMBOL_COMMANDS), 21)
        self.assertEqual(len(MATH_FENCE_COMMANDS), 8)
        self.assertEqual(len(MATH_REFUSED_COMMANDS), 13)
        self.assertEqual(
            MATH_REFUSED_ENVS,
            ("CD", "alignat", "alignat*", "subequations",
             "displaymath", "math"))
        self.assertEqual(
            MATH_EQUATION_ENVS,
            ("align", "align*", "flalign", "flalign*", "eqnarray",
             "eqnarray*", "equation", "equation*", "multline",
             "multline*", "gather*", "Vmatrix", "smallmatrix"))
        self.assertEqual(MATH_EXTRA_ENVS,
                         ("array", "split", "gather", "gathered",
                          "Bmatrix"))


class T29_06_Regression027(unittest.TestCase):
    """Every expression 0.27.0 rendered renders to the same MathML."""

    def test_the_saved_mathml_stays_byte_identical(self):
        fixture = json.loads(
            (REPO / "tests" / "fixtures" / "mathml_027.json")
            .read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fixture), 150)
        bad = []
        for row in fixture:
            r = latex_to_mathml(row["latex"])
            if r["mathml"] != row["mathml"]:
                bad.append(row["latex"])
        self.assertEqual(bad, [])

    def test_the_display_form_stays_the_same(self):
        r = latex_to_mathml("\\frac{1}{2}", display=True)
        self.assertIn(' display="block"', r["mathml"])


class T29_07_UnicodeFallback(unittest.TestCase):
    """`latex_to_unicode` converts the simple expressions as a whole."""

    def test_the_design_values(self):
        cases = [
            ("\\alpha+\\beta", "\u03b1+\u03b2"),
            ("x^2", "x\u00b2"),
            ("a_i", "a\u1d62"),
            ("\\sqrt{2}", "\u221a(2)"),
            ("\\frac{1}{2}", "1/2"),
        ]
        for latex, want in cases:
            self.assertEqual(latex_to_unicode(latex),
                             {"text": want, "state": "converted"}, latex)

    def test_the_all_or_nothing_rule(self):
        for latex in ("\\frac{a+b}{c}", "\\begin{pmatrix}a&b\\\\c&d"
                      "\\end{pmatrix}", "\\sum_{i=1}^n", "\\foobar{x}",
                      "{", "a & b", "\\vec{", ""):
            self.assertEqual(latex_to_unicode(latex),
                             {"text": "", "state": "not_converted"}, latex)

    def test_the_other_conversions(self):
        cases = [
            ("x^{10}", "x\u00b9\u2070"),
            ("x_i^2", "x\u1d62\u00b2"),
            ("\\pm\\times\\cdot", "\u00b1\u00d7\u22c5"),
            ("\\theta \\to \\infty", "\u03b8\u2192\u221e"),
            ("\\dfrac{a}{b}", "a/b"),
            ("\\sqrt{x+1}", "\u221a(x+1)"),
            ("f(x) = y", "f(x)=y"),
            ("\\nabla \\cdot \\ell", "\u2207\u22c5\u2113"),
        ]
        for latex, want in cases:
            r = latex_to_unicode(latex)
            self.assertEqual(r["state"], "converted", latex)
            self.assertEqual(r["text"], want, latex)

    def test_the_arbitrary_texts_never_raise_and_stay_deterministic(self):
        rng = random.Random(20291)
        alphabet = list("abc^_{}\\+-=<>()[]|.,!*':;? \n") + \
            ["\u03b1", "\u00d7"]
        for seed in range(150):
            text = "".join(rng.choice(alphabet)
                           for _ in range(rng.randint(0, 80)))
            first = latex_to_unicode(text)
            second = latex_to_unicode(text)
            self.assertEqual(first, second, seed)
            self.assertIn(first["state"],
                          ("converted", "not_converted"), seed)
            if first["state"] == "converted":
                self.assertTrue(first["text"], seed)


class T29_08_RandomNoRaise(unittest.TestCase):
    """Out-of-scope formulas raise nothing and stay deterministic."""

    def test_the_arbitrary_texts_never_raise_and_stay_deterministic(self):
        rng = random.Random(20290)
        alphabet = list("abc^_{}\\+-=<>()[]|.,!*':;#$%&~ \n") + \
            ["\u03b1", "\u00b2", "0"]
        for seed in range(200):
            text = "".join(rng.choice(alphabet)
                           for _ in range(rng.randint(0, 120)))
            first = latex_to_mathml(text)
            second = latex_to_mathml(text)
            self.assertEqual(first, second, seed)
            self.assertIn(first["state"], ("rendered", "not_rendered"),
                          seed)
            self.assertEqual(list(first.keys()),
                             ["command", "mathml", "reason", "state"],
                             seed)
            if first["state"] == "rendered":
                self.assertTrue(first["mathml"].startswith(
                    '<math xmlns="http://www.w3.org/1998/Math/MathML">'),
                    seed)

    def test_the_display_and_inline_math_of_the_parser_never_raise(self):
        rng = random.Random(20292)
        alphabet = list("abc^_{}\\$ \n") + ["\u03b1"]
        for seed in range(60):
            text = "".join(rng.choice(alphabet)
                           for _ in range(rng.randint(0, 60)))
            note = {"rel": "r.md", "lines": text.split("\n")}
            findings = sieve_notes._math_check_findings(note)
            self.assertTrue(isinstance(findings, list), seed)


class T29_09_DiagnoseMath(TempVaultTest):
    """The `math` check: the note, the line, the reason, the command;
    the body stays out; the other outputs stay untouched."""

    def test_the_findings_carry_the_note_line_reason_command(self):
        note = ("# math\n"
                "\n"
                "$$\\foobar{x}$$\n"
                "\n"
                "inline $\\color{red}1$ text\n"
                "\n"
                "fine $a+b$ ok\n"
                "\n"
                "```python\n"
                "$\\bad{cmd}$\n"
                "```\n"
                "\n"
                "$$\\frac{1}{2}$$\n"
                "\n"
                "%% $\\hidden{x}$ %%\n"
                "\n"
                "money $5 and $10 stay\n")
        root = self.make_vault({"n.md": note})
        data = sieve_notes.diagnose_vault(str(root), checks=("math",))
        kinds = [f for f in data["findings"]
                 if f["kind"] == "math_not_rendered"]
        self.assertEqual(len(kinds), 2)
        self.assertEqual(kinds[0], {"note": "n.md", "line": 3,
                                    "kind": "math_not_rendered",
                                    "reason": "unsupported_command",
                                    "command": "foobar"})
        self.assertEqual(kinds[1], {"note": "n.md", "line": 5,
                                    "kind": "math_not_rendered",
                                    "reason": "unsupported_command",
                                    "command": "color"})
        self.assertEqual(data["counts"]["math_not_rendered"], 2)
        self.assertEqual(list(data["counts"])[-1], "math_not_rendered")
        text = sieve_notes._diagnose_text(data)
        self.assertIn("n.md:3 math_not_rendered unsupported_command "
                      "foobar", text)
        self.assertNotIn("\\foobar", text)
        self.assertNotIn("math-block", text)

    def test_the_report_without_the_check_stays_the_same(self):
        note = "$$\\foobar{x}$$\n"
        root = self.make_vault({"n.md": note})
        plain = sieve_notes.diagnose_vault(str(root))
        self.assertNotIn("math_not_rendered", plain["counts"])
        self.assertEqual([f for f in plain["findings"]
                          if f["kind"] == "math_not_rendered"], [])
        other = sieve_notes.diagnose_vault(str(root),
                                           checks=("markdown",))
        self.assertNotIn("math_not_rendered", other["counts"])

    def test_the_macro_recursion_rides_the_findings(self):
        root = self.make_vault({
            "n.md": "$\\newcommand{\\a}{\\a} \\a$\n",
        })
        data = sieve_notes.diagnose_vault(str(root), checks=("math",))
        math_rows = [f for f in data["findings"]
                     if f["kind"] == "math_not_rendered"]
        self.assertEqual(len(math_rows), 1)
        self.assertEqual(math_rows[0]["reason"], "macro_recursion")
        self.assertEqual(math_rows[0]["command"], None)

    def test_the_cli_accepts_the_math_check(self):
        root = self.make_vault({"n.md": "$\\foobar{x}$\n"})
        code, text = run_cli(["diagnose", str(root), "--checks", "math"])
        self.assertEqual(code, 0)
        self.assertIn("math_not_rendered 1", text)
        self.assertIn("n.md:1 math_not_rendered unsupported_command "
                      "foobar", text)
        code, text = run_cli(["diagnose", str(root),
                              "--checks", "math", "--format", "json"])
        self.assertEqual(code, 0)
        data = json.loads(text)
        math_rows = [f for f in data["findings"]
                     if f["kind"] == "math_not_rendered"]
        self.assertEqual(math_rows[0]["command"], "foobar")
        code, text = run_cli(["diagnose", str(root),
                              "--checks", "bogus"])
        self.assertEqual(code, 2)


class T29_10_ExportsMath(TempVaultTest):
    """The exports keep the `math` summary shape and ride the wider
    set; the book passes the EPUB validation."""

    def test_the_summary_stays_the_shape(self):
        root = self.make_vault({
            "m.md": ("# m\n\n$$\\dfrac{a}{b} + \\binom{n}{k}$$\n\n"
                     "inline $\\mathcal{L} = \\ell$ and $x^2$.\n\n"
                     "bad $\\foobar{x}$.\n"),
        })
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "o"
            r = sieve_notes.export_html(str(root), "m.md", str(out),
                                        math="mathml")
            self.assertEqual(r.get("error"), None)
            stats = r["math"]
            self.assertEqual(stats["rendered"], 3)
            self.assertEqual(stats["not_rendered"], 1)
            self.assertEqual(stats["reasons"]["unsupported_command"], 1)
            self.assertEqual(stats["reasons"]["empty"], 0)
            self.assertEqual(stats["reasons"]["unbalanced"], 0)
            self.assertEqual(stats["reasons"]["unsupported_environment"],
                             0)
            page = (out / "m.html").read_text(encoding="utf-8")
            self.assertIn("displaystyle", page)
            self.assertIn('linethickness="0"', page)
            self.assertIn("\u2112", page)

    def test_the_macro_recursion_rides_the_summary(self):
        root = self.make_vault({
            "m.md": "$\\newcommand{\\a}{\\a} \\a$\n",
        })
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "o"
            r = sieve_notes.export_html(str(root), "m.md", str(out),
                                        math="mathml")
            self.assertEqual(r["math"]["reasons"]["macro_recursion"], 1)
            self.assertEqual(r["math"]["not_rendered"], 1)

    def test_the_book_passes_epubcheck_with_math(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        root = self.make_vault({
            "m.md": ("# math\n\n$$\\dfrac{a}{b} + \\binom{n}{k} + "
                     "\\underbrace{x}_{c}$$\n\nbad $$\\foobar{x}$$ "
                     "stays raw\n"),
        })
        book = Path(tempfile.mkdtemp(prefix="nt029-epub-")) / "b.epub"
        data = sieve_notes.export_epub(str(root), str(book),
                                       math="mathml")
        self.assertEqual(data.get("error"), None)
        check = EpubCheck(str(book))
        self.assertTrue(check.valid, check.messages)
        chapter = __import__("zipfile").ZipFile(str(book)).read(
            "OEBPS/m.xhtml").decode("utf-8")
        self.assertIn('<mfrac linethickness="0">', chapter)
        self.assertIn("\\foobar{x}", chapter)


class T29_11_DiagramMarkerIds(TempVaultTest):
    """The figure SVGs of one document carry `arrow-1`, `arrow-2`, ...
    and the standalone SVG keeps `arrow`."""

    FIG1 = "flowchart TD\nA --> B\n"
    FIG2 = "flowchart LR\nC --> D\n"

    def test_the_standalone_svg_keeps_the_plain_arrow(self):
        svg = render_mermaid(self.FIG1)["svg"]
        self.assertEqual(svg.count('id="arrow"'), 1)
        self.assertIn('marker-end="url(#arrow)"', svg)
        named = render_mermaid(self.FIG1, marker_id="arrow-2")["svg"]
        self.assertEqual(named.count('id="arrow-2"'), 1)
        self.assertIn('url(#arrow-2)', named)
        self.assertNotIn('id="arrow"', named)
        # the same bytes with the default id
        self.assertEqual(named.replace("arrow-2", "arrow"), svg)

    def test_the_export_numbers_the_figures_per_document(self):
        root = self.make_vault({
            "two.md": ("# two\n\n```mermaid\n" + self.FIG1 + "```\n\n"
                       "text\n\n```mermaid\n" + self.FIG2 + "```\n"),
            "one.md": "# one\n\n```mermaid\n" + self.FIG1 + "```\n",
        })
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "o"
            r = sieve_notes.export_html(str(root), "two.md", str(out),
                                        diagrams=True)
            self.assertEqual(r.get("error"), None)
            page = (out / "two.html").read_text(encoding="utf-8")
            self.assertEqual(page.count('id="arrow-1"'), 1)
            self.assertEqual(page.count('id="arrow-2"'), 1)
            self.assertEqual(page.count("url(#arrow-1)"), 1)
            self.assertEqual(page.count("url(#arrow-2)"), 1)
            self.assertNotIn("url(#arrow)", page)
            # the first figure of the single-diagram note is arrow-1
            out2 = Path(td) / "o2"
            r2 = sieve_notes.export_html(str(root), "one.md", str(out2),
                                         diagrams=True)
            self.assertEqual(r2.get("error"), None)
            page2 = (out2 / "one.html").read_text(encoding="utf-8")
            self.assertEqual(page2.count('id="arrow-1"'), 1)
            self.assertNotIn('id="arrow"', page2)
            # one figure draws the same bytes as the standalone SVG
            # with the numbered id
            standalone = render_mermaid(self.FIG1)["svg"].rstrip("\n")
            self.assertIn(standalone.replace('id="arrow"',
                                             'id="arrow-1"')
                          .replace('url(#arrow)', 'url(#arrow-1)'),
                          page2)

    def test_the_two_diagram_book_passes_epubcheck(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        root = self.make_vault({
            "a.md": "# one\n\n```mermaid\n" + self.FIG1 + "```\n",
            "b.md": "# two\n\n```mermaid\n" + self.FIG2 + "```\n",
        })
        book = Path(tempfile.mkdtemp(prefix="nt029-epub-")) / "b.epub"
        data = sieve_notes.export_epub(str(root), str(book),
                                       diagrams=True)
        self.assertEqual(data.get("error"), None)
        check = EpubCheck(str(book))
        self.assertTrue(check.valid, check.messages)

    def test_the_diagram_json_output_writes_the_svg(self):
        root = self.make_vault({"n.md": "```mermaid\n" + self.FIG1 +
                                "```\n"})
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "out.svg"
            code, text = run_cli(["diagram", str(root / "n.md"),
                                  "--json", "-o", str(target)])
            self.assertEqual(code, 0)
            data = json.loads(text)
            self.assertEqual(data["command"], "diagram")
            self.assertEqual(data["nodes"], 2)
            self.assertEqual(data["edges"], 1)
            written = target.read_text(encoding="utf-8")
            self.assertEqual(written,
                             render_mermaid(self.FIG1)["svg"])
            self.assertIn('id="arrow"', written)
            # the same call without --json writes the same file
            target2 = Path(td) / "out2.svg"
            code2, text2 = run_cli(["diagram", str(root / "n.md"),
                                    "-o", str(target2)])
            self.assertEqual(code2, 0)
            self.assertEqual(text2, "")
            self.assertEqual(target2.read_text(encoding="utf-8"),
                             written)
            # an existing destination refuses with exit code 2
            code3, text3 = run_cli(["diagram", str(root / "n.md"),
                                    "--json", "-o", str(target)])
            self.assertEqual(code3, 2)
            self.assertIn("output_exists", text3)


class T29_12_Surface(unittest.TestCase):
    """The self-check, the wheel names and the docs stay in sync."""

    def test_the_self_check_runs(self):
        code, text = run_cli(["--self-check"])
        self.assertEqual(code, 0, text)
        self.assertIn("self-check ok", text)

    def test_the_public_names_exist(self):
        for name in ("latex_to_mathml", "latex_to_unicode",
                     "MATHML_REASON_WORDS", "MATH_FINDING_KINDS",
                     "MATH_FONT_COMMANDS", "MATH_STRUCTURE_COMMANDS",
                     "MATH_SYMBOL_COMMANDS", "MATH_REFUSED_COMMANDS",
                     "MATH_REFUSED_ENVS", "MATH_EXTRA_ENVS",
                     "MATH_ALNUM_TABLES"):
            self.assertTrue(hasattr(sieve_notes, name), name)

    def test_the_docs_page_stays_generated(self):
        spec = importlib.util.spec_from_file_location(
            "math_tables", REPO / "tools" / "math_tables.py")
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        self.assertEqual(tool.build(),
                         (REPO / "docs" / "math.md")
                         .read_text(encoding="utf-8"))

    def test_the_doc_names_every_supported_command(self):
        page = (REPO / "docs" / "math.md").read_text(encoding="utf-8")
        sn = sieve_notes
        names = set(sn._LATEX_GREEK) | set(sn._LATEX_SYMBOLS) | \
            set(sn._LATEX_MI_SYMBOLS) | set(sn._LATEX_MI_MORE) | \
            set(sn._LATEX_FUNCS) | set(sn._LATEX_BIGOPS) | \
            set(sn._LATEX_ACCENTS) | set(sn._LATEX_BRACE_CMDS) | \
            set(sn.MATH_FENCE_COMMANDS) | set(sn.MATH_FONT_COMMANDS) | \
            set(sn.MATH_STRUCTURE_COMMANDS) | set(sn.MATH_FORM_COMMANDS)
        for name in sorted(names):
            self.assertIn("`\\%s`" % name, page, name)
        for env in sorted(sn._LATEX_ENVS):
            self.assertIn("`%s`" % env, page, env)


if __name__ == "__main__":
    unittest.main()
