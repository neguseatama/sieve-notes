"""Tests for Sieve Notes 0.19.1: the adjacent footnote definitions,
the brace notation in math (`\\{`, `\\}`, `\\lbrace`, `\\rbrace`) and
the release artifacts that ship them."""

import hashlib
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402
from sieve_notes import (export_epub, export_html, export_slides,  # noqa: E402
                         export_vault, latex_to_mathml)

# the adjacent and the continuation fixtures of the request, and the
# blank-separated form of the same note (the reference shape the
# adjacent one must match)
NOTE_ADJ = "一[^a] 二[^b]\n\n[^a]: 甲\n[^b]: 乙\n"
NOTE_CONT = ("一[^a] 二[^b]\n\n[^a]: 甲\n    続き\n[^b]: 乙\n"
             "[^y]: 使われない\n")
NOTE_BLANK = "一[^a] 二[^b]\n\n[^a]: 甲\n\n[^b]: 乙\n"
NOTE_FENCE = "本文\n\n```text\n[^a]: 甲\n[^b]: 乙\n```\n"
NOTE_MATH = "本文\n\n$$\n[^a]: 甲\n$$\n"

# the 0.19.0 bytes: the raw mode and the protected lines reproduce them
GOLDEN_ADJ_RAW_HTML_SHA = ("f0a77c0a78fe75cef936dcc9a569b312943907e9cd5530"
                           "adbf21baa76e7b53d4")
GOLDEN_CONT_RAW_HTML_SHA = ("6d55c96394fa2d2841ceeeb88e4a780511c4421fc2db"
                            "738c0bad954f4defe43b")
GOLDEN_BLANK_RAW_HTML_SHA = ("635df827c9acb591e6454dae9ee1ce437ca3a8e033a"
                             "766837ca598059d5b60a3")
GOLDEN_FENCE_RAW_HTML_SHA = ("52476462e4123923666747d959022e8063e0eb5007e"
                             "a745e8dcf8945cdfa8e9e")
GOLDEN_MATH_RAW_HTML_SHA = ("c9f1192eb0b42f2360cb68814e145984b9960990fa96"
                            "41bb7f146721538eb9ed")
GOLDEN_FENCE_RENDER_HTML_SHA = ("7d384b72931b41c46b0922bfb62e485297744135"
                                "a57e461935055cbc9ebdd7a9")
GOLDEN_MATH_RENDER_HTML_SHA = ("03a4fb1a7bf30db62e5036d2bb562d01d96259229"
                               "9ae6ee0d6d084eccdcc1746")

# the 13 display blocks of the attached logic template (the set
# comprehension is the eleventh; 0.19.0 renders twelve of them)
LOGIC_TEMPLATE_BLOCKS = [
    "P \\land Q",
    "P \\lor Q",
    "\\neg P \\implies Q",
    "P \\iff Q",
    "\\forall x \\in A,\\ P(x)",
    "\\exists x \\in A,\\ P(x)",
    "A \\cup B",
    "A \\cap B",
    "A \\setminus B",
    "A \\subseteq B",
    "A = \\{x \\in \\mathbb{R} \\mid x > 0\\}",
    "\\neg(P \\land Q) \\iff \\neg P \\lor \\neg Q",
    "\\neg(P \\lor Q) \\iff \\neg P \\land \\neg Q",
]


def write_vault(root, files, binaries=None):
    root = Path(root)
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    for rel, data in (binaries or {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return root


def html_body(html):
    start = html.index("<body>") + len("<body>\n")
    return html[start:html.index("</body>")].rstrip("\n")


def sha256_of(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class TestAdjacentDefinitions(unittest.TestCase):
    """A `[^id]:` line that follows a definition starts a new one; the
    indented lines keep riding the previous footnote; the raw mode and
    the protected lines keep the 0.19.0 bytes."""

    def test_the_adjacent_definitions_render_two_footnotes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"n.md": NOTE_ADJ})
            out = Path(td) / "o"
            data = export_html(str(v), "n.md", str(out),
                               footnotes="render")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["footnotes"],
                             {"rendered": 2, "undefined": 0, "unused": 0})
            body = html_body((out / "n.html").read_text(
                encoding="utf-8"))
            self.assertEqual(body.split("\n"), [
                "<p>一<sup class=\"fnref\">"
                "<a id=\"fnref-a\" href=\"#fn-a\">1</a></sup> "
                "二<sup class=\"fnref\">"
                "<a id=\"fnref-b\" href=\"#fn-b\">2</a></sup></p>",
                "<section class=\"footnotes\"><ol>"
                "<li id=\"fn-a\">甲 <a href=\"#fnref-a\">↩</a></li>"
                "<li id=\"fn-b\">乙 <a href=\"#fnref-b\">↩</a></li>"
                "</ol></section>",
            ])

    def test_the_adjacent_form_matches_the_blank_separated_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"a.md": NOTE_ADJ,
                                             "b.md": NOTE_BLANK})
            one = Path(td) / "o1"
            two = Path(td) / "o2"
            export_html(str(v), "a.md", str(one), footnotes="render")
            export_html(str(v), "b.md", str(two), footnotes="render")
            self.assertEqual(
                html_body((one / "a.html").read_text(encoding="utf-8")),
                html_body((two / "b.html").read_text(encoding="utf-8")))

    def test_the_continuation_rides_and_the_next_line_opens(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"n.md": NOTE_CONT})
            out = Path(td) / "o"
            data = export_html(str(v), "n.md", str(out),
                               footnotes="render")
            self.assertEqual(data["footnotes"],
                             {"rendered": 2, "undefined": 0, "unused": 1})
            body = html_body((out / "n.html").read_text(
                encoding="utf-8"))
            self.assertEqual(body.split("\n"), [
                "<p>一<sup class=\"fnref\">"
                "<a id=\"fnref-a\" href=\"#fn-a\">1</a></sup> "
                "二<sup class=\"fnref\">"
                "<a id=\"fnref-b\" href=\"#fn-b\">2</a></sup></p>",
                "<section class=\"footnotes\"><ol>"
                "<li id=\"fn-a\">甲 続き <a href=\"#fnref-a\">↩</a></li>"
                "<li id=\"fn-b\">乙 <a href=\"#fnref-b\">↩</a></li>"
                "</ol></section>",
            ])
            self.assertNotIn("使われない", body)
            self.assertNotIn("[^y]", body)

    def test_the_adjacent_definitions_render_on_every_surface(self):
        deck = ("# 枚一\n\n一の注[^1] 二の注[^2]。\n\n"
                "[^1]: 一の本文\n[^2]: 二の本文\n\n---\n\n"
                "## 枚二\n\n別の枚。\n")
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"deck.md": deck})
            slides = Path(td) / "s"
            data = export_slides(str(v), "deck.md", str(slides),
                                 footnotes="render")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["footnotes"],
                             {"rendered": 2, "undefined": 0, "unused": 0})
            html = (slides / "deck.slides.html").read_text(
                encoding="utf-8")
            self.assertIn('<section class="footnotes"><ol>'
                          '<li id="fn-1">一の本文 '
                          '<a href="#fnref-1">↩</a></li>'
                          '<li id="fn-2">二の本文 '
                          '<a href="#fnref-2">↩</a></li>',
                          html)
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"n.md": NOTE_ADJ})
            book = Path(td) / "book.epub"
            data = export_epub(str(v), str(book), footnotes="render")
            self.assertEqual(data["footnotes"],
                             {"rendered": 2, "undefined": 0, "unused": 0})
            with zipfile.ZipFile(book) as zf:
                chap = zf.read("OEBPS/n.xhtml").decode("utf-8")
            self.assertIn('<li id="fn-a">甲 <a href="#fnref-a">↩</a></li>'
                          '<li id="fn-b">乙 <a href="#fnref-b">↩</a></li>',
                          chap)
            site = Path(td) / "site"
            data = export_vault(str(v), str(site), footnotes="render")
            self.assertEqual(data["footnotes"],
                             {"rendered": 2, "undefined": 0, "unused": 0})
            page = html_body((site / "n.html").read_text(
                encoding="utf-8"))
            self.assertIn('<li id="fn-a">甲 <a href="#fnref-a">↩</a></li>'
                          '<li id="fn-b">乙 <a href="#fnref-b">↩</a></li>',
                          page)

    def test_the_raw_mode_keeps_the_0190_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {
                "adj.md": NOTE_ADJ, "cont.md": NOTE_CONT,
                "blank.md": NOTE_BLANK, "fence.md": NOTE_FENCE,
                "math.md": NOTE_MATH,
            })
            out = Path(td) / "o"
            expected = {
                "adj": GOLDEN_ADJ_RAW_HTML_SHA,
                "cont": GOLDEN_CONT_RAW_HTML_SHA,
                "blank": GOLDEN_BLANK_RAW_HTML_SHA,
                "fence": GOLDEN_FENCE_RAW_HTML_SHA,
                "math": GOLDEN_MATH_RAW_HTML_SHA,
            }
            for name, golden in expected.items():
                export_html(str(v), "%s.md" % name, str(out),
                            footnotes="raw")
                html = (out / ("%s.html" % name)).read_text(
                    encoding="utf-8")
                self.assertEqual(sha256_of(html), golden, name)

    def test_the_fenced_and_math_lines_stay_protected(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"fence.md": NOTE_FENCE,
                                             "math.md": NOTE_MATH})
            out = Path(td) / "o"
            data = export_html(str(v), "fence.md", str(out),
                               footnotes="render")
            self.assertEqual(data["footnotes"],
                             {"rendered": 0, "undefined": 0, "unused": 0})
            html = (out / "fence.html").read_text(encoding="utf-8")
            self.assertEqual(sha256_of(html),
                             GOLDEN_FENCE_RENDER_HTML_SHA)
            self.assertIn('<pre><code class="language-text">'
                          "[^a]: 甲\n[^b]: 乙\n</code></pre>",
                          html_body(html))
            out2 = Path(td) / "o2"
            data = export_html(str(v), "math.md", str(out2),
                               footnotes="render")
            self.assertEqual(data["footnotes"],
                             {"rendered": 0, "undefined": 1, "unused": 0})
            html = (out2 / "math.html").read_text(encoding="utf-8")
            self.assertEqual(sha256_of(html),
                             GOLDEN_MATH_RENDER_HTML_SHA)


class TestBraceNotation(unittest.TestCase):
    """`\\{`, `\\}`, `\\lbrace` and `\\rbrace` render as `<mo>`; the
    older expressions keep their MathML bytes."""

    def test_the_brace_commands_render_as_mo(self):
        for cmd, char in (("\\{", "{"), ("\\rbrace", "}"),
                          ("\\}", "}"), ("\\lbrace", "{")):
            r = latex_to_mathml(cmd)
            self.assertEqual(r["state"], "rendered", cmd)
            self.assertEqual(
                r["mathml"],
                '<math xmlns="http://www.w3.org/1998/Math/MathML">'
                "<semantics>"
                '<mo fence="true" stretchy="false">%s</mo>'
                '<annotation encoding="application/x-tex">%s</annotation>'
                "</semantics></math>" % (char, cmd), cmd)

    def test_the_set_comprehension_renders(self):
        r = latex_to_mathml("\\{x \\in \\mathbb{R} \\mid x > 0\\}")
        self.assertEqual(r["state"], "rendered")
        self.assertIn('<mo fence="true" stretchy="false">{</mo>',
                      r["mathml"])
        self.assertIn('<mo fence="true" stretchy="false">}</mo>',
                      r["mathml"])
        self.assertIn("<mi>\u211d</mi>", r["mathml"])
        self.assertIn("<mo>∣</mo>", r["mathml"])

    def test_the_older_expressions_keep_their_bytes(self):
        r = latex_to_mathml("\\left( p \\right)")
        self.assertEqual(r["state"], "rendered")
        self.assertEqual(
            r["mathml"],
            '<math xmlns="http://www.w3.org/1998/Math/MathML">'
            "<semantics><mrow>"
            '<mo fence="true" stretchy="true">(</mo><mi>p</mi>'
            '<mo fence="true" stretchy="true">)</mo></mrow>'
            '<annotation encoding="application/x-tex">\\left( p \\right)'
            "</annotation></semantics></math>")
        r = latex_to_mathml("\\frac{a}{b} + \\sqrt{x}")
        self.assertEqual(r["state"], "rendered")
        self.assertIn("<mfrac>", r["mathml"])
        r = latex_to_mathml("\\unknowncmd")
        self.assertEqual(r["reason"], "unsupported_command")

    def test_the_template_answers_the_measured_counts(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {
                "logic.md":
                    "".join("$$\n%s\n$$\n\n" % f
                            for f in LOGIC_TEMPLATE_BLOCKS),
            })
            out = Path(td) / "o"
            data = export_html(str(v), "logic.md", str(out),
                               math="mathml")
            self.assertEqual(data["math"]["rendered"], 13)
            self.assertEqual(data["math"]["not_rendered"], 0)
            self.assertEqual(data["math"]["reasons"], {
                "empty": 0, "unbalanced": 0, "unsupported_command": 0,
                "unsupported_environment": 0})


class TestReleaseArtifacts(unittest.TestCase):
    """The wheel ships the 0.19.1 notation surface."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        dist = Path(cls.tmp.name) / "dist"
        dist.mkdir()
        wheel_run = subprocess.run(
            [sys.executable, "-m", "pip", "wheel", "--no-deps",
             "-w", str(dist), str(REPO), "-q"],
            capture_output=True, text=True)
        if wheel_run.returncode != 0:
            raise AssertionError("the wheel build failed: %s"
                                 % wheel_run.stderr[-400:])
        cls.wheel = list(dist.glob("*.whl"))[0]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_wheel_ships_the_new_notation(self):
        out = Path(self.tmp.name) / "unpack"
        out.mkdir(exist_ok=True)
        with zipfile.ZipFile(self.wheel) as zf:
            zf.extractall(out)
        dist_info = list(out.glob("sieve_notes-0.19.1.dist-info"))
        self.assertEqual(len(dist_info), 1)
        sys.path.insert(0, str(out))
        try:
            import importlib
            sys.modules.pop("sieve_notes", None)
            sys.modules.pop("sieve_notes_data", None)
            importlib.invalidate_caches()
            shipped = importlib.import_module("sieve_notes")
            self.assertEqual(shipped.EXPORT_FOOTNOTES, ("raw", "render"))
            for cmd in ("\\{", "\\}", "\\lbrace", "\\rbrace"):
                self.assertEqual(shipped.latex_to_mathml(cmd)["state"],
                                 "rendered", cmd)
            self.assertEqual(
                shipped.latex_to_mathml(
                    "\\{x \\in \\mathbb{R} \\mid x > 0\\}")["state"],
                "rendered")
        finally:
            sys.path.remove(str(out))
            sys.modules.pop("sieve_notes", None)
            sys.modules.pop("sieve_notes_data", None)


if __name__ == "__main__":
    unittest.main()
