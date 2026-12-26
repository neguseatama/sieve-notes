"""Tests for Sieve Notes 0.26.2: the print margin on the HTML exports,
the book's cover page, publisher and rights, the four new highlight
languages, the byte stability of the notes without the new behavior,
and the release artifacts that ship them.

Conventions:
    - Expected paths are built with as_posix() (OS independent).
    - No test measures time and compares it.
"""

import hashlib
import html as html_lib
import json
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402
from sieve_notes import (export_epub, export_html, export_slides,  # noqa: E402
                         export_vault, index_vault, render_html_body)

# the fixture vault of the two notes (the same files the 0.22.0
# tree rendered for the golden hashes below; the cover image rides the
# vault but no output picks it up without an embed)
VA2 = {
    "ideas/plan.md": (
        "# 企画\n\n本文の行です。\n\n- 項目一\n- 項目二\n\n"
        "```python\nx = \"a\" # c\n```\n\n"
        "[[ch1]] と [文](https://example.com)\n"),
    "ch1.md": "# 章\n\n章の本文。\n",
}


def make_png():
    """A valid 1x1 RGBA PNG (68 bytes), built from the pieces so the
    bytes stay the same on every run of this suite."""
    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    idat = zlib.compress(b"\x00\x00\x00\x00\x00", 9)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


PNG_BYTES = make_png()

# the published 0.22.0 bytes of the fixture (measured on the pristine
# v0.22.0 tree before the 0.23.0 edit; the defaults keep them)
GOLDEN_VA2_HTML_SHA = \
    "1666237320a1a8c0531f465ffb8048c84c07e005d84d47c4617e01b3e2b2da05"
GOLDEN_VA2_HTML_PRINT_SHA = \
    "7081689419cae9f54577c992f8b280770da94e266eaf526655287b9f4031e43e"
GOLDEN_VA2_SITE_MANIFEST_SHA = \
    "92557220e9d6811390554c7e64fbe65bc15599b505af9cab66006c921da120a5"
GOLDEN_VA2_SITE_PRINT_MANIFEST_SHA = \
    "26335d4a67d464e77bb0257fd84af434db284971372b0cf7baced4e719d4b590"
GOLDEN_VA2_SLIDES_SHA = \
    "3bb76c0dd28ea1e305b591379ae7edf4f44c892f518a41fdf2f7a8e184d24597"
GOLDEN_VA2_EPUB_SHA = \
    "ed67e7703302602e0625fc413c21b3efb773aa298d5050572f98a8b78d667b00"
GOLDEN_VA2_EPUB_META_SHA = \
    "f2937ceaf5f3cc0cd3963891778468dc9555e6f9d20023a7b71f0345ef8b92b6"

# 3章: the design values of the token spans (the language word of the
# fence and the code text, then the expected <code> body)
DESIGN_VALUES = [
    ("rust", 'let x = "値"; // 注',
     '<span class="tok-k">let</span> x = '
     '<span class="tok-s">&quot;値&quot;</span>; '
     '<span class="tok-c">// 注</span>'),
    ("go", "func f() bool { return true } // 注",
     '<span class="tok-k">func</span> f() bool { '
     '<span class="tok-k">return</span> '
     '<span class="tok-k">true</span> } '
     '<span class="tok-c">// 注</span>'),
    ("java", "public class A { int n = 1; } // 注",
     '<span class="tok-k">public</span> '
     '<span class="tok-k">class</span> A { '
     '<span class="tok-k">int</span> n = <span class="tok-n">1</span>; } '
     '<span class="tok-c">// 注</span>'),
    ("c", "int main(void) { return 0; } /* 注 */",
     '<span class="tok-k">int</span> main('
     '<span class="tok-k">void</span>) { '
     '<span class="tok-k">return</span> '
     '<span class="tok-n">0</span>; } '
     '<span class="tok-c">/* 注 */</span>'),
]

# 3章: the roundtrip inputs (the symbols, the whitespace, the Japanese,
# the escape characters, the unterminated string and the end-of-line
# comment ride each language)
ROUNDTRIP_INPUTS = [
    ("rust",
     'fn main() { let s = "esc\\taped"; // 注釈\n'
     "let n: f64 = 1_000.5; /* ブロック\n"
     "コメント */\n"
     "struct 点 { x: i32, pub y: bool }\n"
     "let c = '未終了\n"
     "let t = 'a + &str;\n"
     "impl 点 { fn new() -> Self { Self { x: 0, y: true } } }\n"),
    ("go",
     "package 主\n\nimport \"fmt\"\n\n"
     "func main() {\n\ts := \"esc\\taped\" // 注釈\n"
     "\traw := `バック\n"
     "クォート` /* ブロック\n"
     "コメント */\n"
     "\tfor i := 0; i < 10; i++ {\n\t\tfmt.Println(s, raw, nil, true)\n\t}\n"
     "\tt := \"未終了\n"
     "}\n"),
    ("java",
     "package 主.app;\n\nimport java.util.List;\n\n"
     "public class 点 {\n\tprivate String s = \"esc\\taped\"; // 注釈\n"
     "\t/** ジャバドック\n\t * 行 */\n"
     "\tvoid m() { for (int i = 0; i < 10; i++) { List.of(null, true); } }\n"
     "\tString u = \"未終了\n"
     "\t/* 未終了\n"
     "}\n"),
    ("c",
     "#include <stdio.h>\n#include \"config.h\" // 注釈\n"
     "int main(void) {\n\tchar c = 'x';\n"
     "\tconst char *s = \"esc\\taped\";\n"
     "\t/* ブロック\n"
     "\t コメント */\n"
     "\tfor (int i = 0; i < 10; i++) { printf(\"%d\\n\", i); }\n"
     "\treturn 0; // 行末\n"
     "}\n"),
]

# 3章: the forms that stay unwrapped (the language word and the code
# text, then the check the <code> body must pass)
UNWRAPPED_VALUES = [
    # a lifetime ('a), a character literal ('x') and the attribute form
    # ride no string span
    ("rust", "let c = 'x'; let t = 'a + s; #[derive(Clone)]",
     "no-string-span"),
    # a preprocessor line rides no span at all
    ("c", "#include <stdio.h>\nint x;",
     "first-line-plain"),
]


def write_vault(root, files, binaries=None):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    for rel, data in (binaries or {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return root


def sha256_of(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def html_style(html):
    start = html.index("<style>") + len("<style>")
    return html[start:html.index("</style>")]


def page_rules(style):
    """Every `@page` rule of one style string, in order."""
    return re.findall(r"@page\{[^}]*\}", style)


def strip_tags(text):
    return re.sub(r"<[^>]+>", "", text)


def unescape_of(fragment):
    return html_lib.unescape(strip_tags(fragment))


def code_bodies(fragment):
    """The inner text of every <pre><code> block, in order."""
    return re.findall(r"<pre><code[^>]*>(.*?)</code></pre>",
                      fragment, re.DOTALL)


def epub_zip_names(book_path):
    with zipfile.ZipFile(book_path) as zf:
        return zf.namelist()


class TestPrintMargin(unittest.TestCase):
    """The print margin: one `@page{margin:Xmm}` rule at the very end of
    the page's style, behind the sheet rule; the print theme's own
    margin rule stays; the wrong words and the other exports are
    refused; the return value stays the same."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        td = Path(self.tmp.name)
        self.vault = write_vault(td / "va2", VA2,
                                 {"figures/c.png": PNG_BYTES})

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_design_values_of_the_margin_rule(self):
        out = Path(self.tmp.name) / "o"
        data = export_html(str(self.vault), "ideas/plan.md", str(out),
                           theme="print", paper="a4", margin="wide")
        self.assertEqual(data["exit_code"], 0)
        style = html_style((out / "ideas" / "plan.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style),
                         ["@page{margin:18mm}",
                          "@page{size:A4}",
                          "@page{margin:25mm}"])
        self.assertTrue(style.endswith("@page{margin:25mm}"))
        # the single-value forms (no theme, no sheet)
        for word, rule in (("narrow", "@page{margin:10mm}"),
                           ("normal", "@page{margin:18mm}"),
                           ("wide", "@page{margin:25mm}")):
            out2 = Path(self.tmp.name) / ("o-" + word)
            export_html(str(self.vault), "ideas/plan.md", str(out2),
                        margin=word)
            style = html_style((out2 / "ideas" / "plan.html").read_text(
                encoding="utf-8"))
            self.assertEqual(page_rules(style), [rule], word)
            self.assertTrue(style.endswith(rule), word)
        # the sheet and the direction ride first, the margin behind them
        out3 = Path(self.tmp.name) / "o3"
        export_html(str(self.vault), "ideas/plan.md", str(out3),
                    paper="letter", orientation="landscape", margin="narrow")
        style = html_style((out3 / "ideas" / "plan.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style),
                         ["@page{size:letter landscape}",
                          "@page{margin:10mm}"])
        # the print theme's own margin rule stays in its place
        out4 = Path(self.tmp.name) / "o4"
        export_html(str(self.vault), "ideas/plan.md", str(out4),
                    theme="print", margin="narrow")
        style = html_style((out4 / "ideas" / "plan.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style),
                         ["@page{margin:18mm}", "@page{margin:10mm}"])

    def test_the_rule_rides_every_page_of_the_site(self):
        site = Path(self.tmp.name) / "site"
        data = export_vault(str(self.vault), str(site), theme="print",
                            paper="a5", margin="wide")
        self.assertEqual(data["exit_code"], 0)
        for rel in ("ideas/plan.html", "ch1.html", "sitemap.html"):
            style = html_style((site / rel).read_text(encoding="utf-8"))
            self.assertEqual(page_rules(style),
                             ["@page{margin:18mm}",
                              "@page{size:A5}",
                              "@page{margin:25mm}"], rel)
            self.assertTrue(style.endswith("@page{margin:25mm}"), rel)
        tag_vault = Path(self.tmp.name) / "tagv"
        write_vault(tag_vault, {"a.md": "# a\n\n#tag1\n\n本文の行。\n"})
        site2 = Path(self.tmp.name) / "site2"
        data = export_vault(str(tag_vault), str(site2), tag_pages=True,
                            date_pages=True, margin="normal")
        self.assertEqual(data["exit_code"], 0)
        for rel in ("a.html", "sitemap.html", "tags/index.html",
                    "tags/tag1.html"):
            style = html_style((site2 / rel).read_text(encoding="utf-8"))
            self.assertTrue(style.endswith("@page{margin:18mm}"), rel)
            self.assertEqual(page_rules(style), ["@page{margin:18mm}"], rel)

    def test_the_return_value_stays_the_same(self):
        out = Path(self.tmp.name) / "o"
        base = export_html(str(self.vault), "ideas/plan.md", str(out))
        data = export_html(str(self.vault), "ideas/plan.md",
                           str(Path(self.tmp.name) / "o2"),
                           margin="wide")
        self.assertEqual(sorted(data), sorted(base))
        site_base = export_vault(str(self.vault),
                                 str(Path(self.tmp.name) / "s"))
        site = export_vault(str(self.vault),
                            str(Path(self.tmp.name) / "s2"),
                            margin="wide")
        self.assertEqual(sorted(site), sorted(site_base))

    def test_the_wrong_words_and_the_other_exports_are_refused(self):
        out = Path(self.tmp.name) / "o"
        self.assertEqual(
            export_html(str(self.vault), "ideas/plan.md", str(out),
                        margin="tight"),
            {"notes_version": 1, "command": "export-html",
             "error": "invalid_arguments", "exit_code": 2})
        self.assertEqual(
            export_vault(str(self.vault), str(out), margin="tight")["error"],
            "invalid_arguments")
        self.assertEqual(
            export_slides(str(self.vault), "ideas/plan.md", str(out),
                          margin="wide"),
            {"notes_version": 1, "command": "export-slides",
             "error": "invalid_arguments", "exit_code": 2})
        self.assertEqual(
            export_epub(str(self.vault), str(Path(self.tmp.name) / "b.epub"),
                        margin="wide"),
            {"notes_version": 1, "command": "export-epub",
             "error": "invalid_arguments", "exit_code": 2})
        proc = subprocess.run(
            [sys.executable, "-m", "sieve_notes", "export-html",
             str(self.vault), "ideas/plan.md", "--out", str(out),
             "--margin", "tight", "--format", "json"],
            capture_output=True, text=True, cwd=str(REPO))
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["error"],
                         "invalid_arguments")
        proc = subprocess.run(
            [sys.executable, "-m", "sieve_notes", "export-site",
             str(self.vault), str(out), "--margin", "tight", "--json"],
            capture_output=True, text=True, cwd=str(REPO))
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["error"],
                         "invalid_arguments")

    def test_the_cli_writes_the_rule(self):
        out = Path(self.tmp.name) / "o"
        proc = subprocess.run(
            [sys.executable, "-m", "sieve_notes", "export-html",
             str(self.vault), "ideas/plan.md", "--out", str(out),
             "--theme", "print", "--paper", "a4", "--margin", "wide",
             "--format", "json"],
            capture_output=True, text=True, cwd=str(REPO))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        style = html_style((out / "ideas" / "plan.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style),
                         ["@page{margin:18mm}",
                          "@page{size:A4}",
                          "@page{margin:25mm}"])
        out2 = Path(self.tmp.name) / "o2"
        proc = subprocess.run(
            [sys.executable, "-m", "sieve_notes", "export-site",
             str(self.vault), str(out2), "--margin", "narrow", "--json"],
            capture_output=True, text=True, cwd=str(REPO))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        style = html_style((out2 / "ch1.html").read_text(encoding="utf-8"))
        self.assertEqual(page_rules(style), ["@page{margin:10mm}"])


class TestBookCoverPageMetadata(unittest.TestCase):
    """The cover page, the publisher and the rights: the zip order, the
    spine head, the landmarks, the DC order, the refusals, and the
    determinism."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        td = Path(self.tmp.name)
        self.vault = write_vault(td / "va2", VA2,
                                 {"figures/c.png": PNG_BYTES})

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_cover_page_opens_the_book(self):
        book = Path(self.tmp.name) / "b.epub"
        data = export_epub(str(self.vault), str(book),
                           cover="figures/c.png", author="著者名")
        self.assertEqual(data["exit_code"], 0)
        self.assertEqual(data["cover"],
                         {"path": "figures/c.png", "bytes": 68,
                          "page": True})
        with zipfile.ZipFile(book) as zf:
            names = zf.namelist()
            opf = zf.read("OEBPS/content.opf").decode("utf-8")
            nav = zf.read("OEBPS/nav.xhtml").decode("utf-8")
            cover_page = zf.read("OEBPS/cover.xhtml").decode("utf-8")
        self.assertEqual(
            names,
            ["mimetype", "META-INF/container.xml",
             "OEBPS/content.opf", "OEBPS/cover.png",
             "OEBPS/cover.xhtml",
             "OEBPS/ch1.xhtml", "OEBPS/ideas/plan.xhtml",
             "OEBPS/nav.xhtml", "OEBPS/style.css"])
        spine = [line.strip() for line in opf.splitlines()
                 if "<itemref" in line]
        self.assertEqual(spine,
                         ['<itemref idref="cover-page"/>',
                          '<itemref idref="chap1"/>',
                          '<itemref idref="chap2"/>'])
        self.assertIn('    <item id="cover-image" href="cover.png" '
                      'media-type="image/png" '
                      'properties="cover-image"/>', opf)
        self.assertIn('    <item id="cover-page" href="cover.xhtml" '
                      'media-type="application/xhtml+xml"/>', opf)
        self.assertEqual(nav.index('<nav epub:type="landmarks">'),
                          nav.index("</nav>") + len("</nav>") + 1)
        self.assertIn('<li><a epub:type="cover" href="cover.xhtml">Cover'
                      '</a></li>', nav)
        self.assertIn("<title>Cover</title>", cover_page)
        self.assertIn('<img src="cover.png" alt="" '
                      'style="max-width:100%;max-height:100vh"/>',
                      cover_page)

    def test_the_publisher_and_the_rights_enter_the_metadata(self):
        book = Path(self.tmp.name) / "b.epub"
        data = export_epub(str(self.vault), str(book),
                           author=" 著者名 ", description=" 説明 ",
                           publisher=" 出版者 ", rights=" 権利 ")
        self.assertEqual(data["exit_code"], 0)
        self.assertNotIn("publisher", data)
        self.assertNotIn("rights", data)
        with zipfile.ZipFile(book) as zf:
            opf = zf.read("OEBPS/content.opf").decode("utf-8")
        metadata = opf[opf.index("<metadata"):opf.index("</metadata>")
                       + 11]
        self.assertIn("    <dc:creator>著者名</dc:creator>\n"
                      "    <dc:publisher>出版者</dc:publisher>\n"
                      "    <dc:description>説明</dc:description>\n"
                      "    <dc:rights>権利</dc:rights>\n"
                      "    <dc:language>ja</dc:language>",
                      metadata)
        tags = [line.strip().split(">")[0].split(" ")[0].lstrip("<")
                for line in metadata.splitlines()
                if line.strip().startswith("<dc:")]
        self.assertEqual(tags,
                         ["dc:identifier", "dc:title", "dc:creator",
                          "dc:publisher", "dc:description", "dc:rights",
                          "dc:language"])
        # the metadata text is XML escaped (the quote stays: the element
        # text form, like the author and the description)
        book2 = Path(self.tmp.name) / "b2.epub"
        export_epub(str(self.vault), str(book2),
                    publisher="A&B<C>", rights='R"X"')
        with zipfile.ZipFile(book2) as zf:
            opf2 = zf.read("OEBPS/content.opf").decode("utf-8")
        self.assertIn("<dc:publisher>A&amp;B&lt;C&gt;</dc:publisher>", opf2)
        self.assertIn("<dc:rights>R\"X\"</dc:rights>", opf2)

    def test_the_empty_texts_are_refused(self):
        out = Path(self.tmp.name)
        for kwargs in ({"publisher": ""},
                       {"publisher": "   "},
                       {"rights": ""},
                       {"rights": "   "},
                       {"publisher": "出版者", "rights": "  "}):
            data = export_epub(str(self.vault), str(out / "e.epub"),
                               **kwargs)
            self.assertEqual(data["error"], "invalid_arguments", kwargs)
            self.assertEqual(data["exit_code"], 2, kwargs)

    def test_the_same_book_twice_is_byte_identical(self):
        book_one = Path(self.tmp.name) / "one.epub"
        book_two = Path(self.tmp.name) / "two.epub"
        kwargs = dict(author="著者名", publisher="出版者", rights="権利",
                      cover="figures/c.png")
        first = export_epub(str(self.vault), str(book_one), **kwargs)
        second = export_epub(str(self.vault), str(book_two), **kwargs)
        self.assertEqual(first["sha256"], second["sha256"])
        self.assertEqual(book_one.read_bytes(), book_two.read_bytes())

    def test_the_cover_note_name_collides(self):
        vault = Path(self.tmp.name) / "v3"
        write_vault(vault, {"cover.md": "# 表紙\n\n本文の行。\n"},
                    {"figures/c.png": PNG_BYTES})
        book = Path(self.tmp.name) / "b.epub"
        data = export_epub(str(vault), str(book),
                           cover="figures/c.png")
        self.assertEqual(data["error"], "output_collision")
        self.assertEqual(data["exit_code"], 2)

    def test_the_books_pass_epubcheck(self):
        try:
            from epubcheck import EpubCheck
        except ImportError:
            self.skipTest("epubcheck is not available")
        book = Path(self.tmp.name) / "b.epub"
        data = export_epub(str(self.vault), str(book), author="著者名",
                           publisher="出版者", rights="権利",
                           cover="figures/c.png", highlight="syntax")
        self.assertEqual(data["exit_code"], 0)
        result = EpubCheck(str(book))
        self.assertTrue(result.valid, result.messages)
        book2 = Path(self.tmp.name) / "plain.epub"
        data = export_epub(str(self.vault), str(book2), author="著者名",
                           description="説明")
        self.assertEqual(data["exit_code"], 0)
        result = EpubCheck(str(book2))
        self.assertTrue(result.valid, result.messages)


class TestHighlightLanguages(unittest.TestCase):
    """The four new languages: the aliases, the design values, the
    unwrapped forms, the roundtrip property and the counts."""

    def test_the_alias_words_name_the_languages(self):
        for word, expected in (("rust", "rust"), ("RS", "rust"),
                               ("rs", "rust"), ("go", "go"),
                               ("GO", "go"), ("java", "java"),
                               ("c", "c"), ("C", "c"), ("h", "c"),
                               ("H", "c")):
            self.assertEqual(
                sieve_notes._highlight_fence_language("```%s\n" % word),
                expected, word)
        self.assertIsNone(
            sieve_notes._highlight_fence_language("```ruby\n"))

    def test_the_design_values_of_the_new_languages(self):
        for lang_word, code, expected in DESIGN_VALUES:
            stats = {"blocks": 0, "languages": {}, "plain": 0}
            body = render_html_body(
                "```%s\n%s\n```\n" % (lang_word, code),
                highlight="syntax", highlight_stats=stats)
            bodies = code_bodies(body)
            self.assertEqual(len(bodies), 1, (lang_word, code))
            self.assertEqual(bodies[0], expected + "\n", (lang_word, code))
            self.assertEqual(stats,
                             {"blocks": 1, "languages": {
                                 lang_word: 1},
                              "plain": 0})

    def test_the_unwrapped_forms_stay_plain(self):
        for lang_word, code, check in UNWRAPPED_VALUES:
            body = render_html_body(
                "```%s\n%s\n```\n" % (lang_word, code),
                highlight="syntax")
            bodies = code_bodies(body)
            self.assertEqual(len(bodies), 1, (lang_word, code))
            self.assertEqual(unescape_of(bodies[0]), code + "\n",
                             (lang_word, code))
            if check == "no-string-span":
                self.assertNotIn('<span class="tok-s">', bodies[0],
                                 (lang_word, code))
            elif check == "first-line-plain":
                self.assertEqual(bodies[0].split("\n")[0],
                                 "#include &lt;stdio.h&gt;",
                                 (lang_word, code))

    def test_the_new_languages_keep_the_code_back(self):
        for lang, code in ROUNDTRIP_INPUTS:
            body = render_html_body("```%s\n%s\n```\n" % (lang, code),
                                    highlight="syntax")
            bodies = code_bodies(body)
            self.assertEqual(len(bodies), 1, lang)
            self.assertEqual(unescape_of(bodies[0]), code + "\n", lang)

    def test_the_counts_ride_the_exports(self):
        hl_md = (
            "# 色分け\n"
            "\n"
            "```rust\nlet x = 1;\n```\n"
            "\n"
            "```rs\nfn main() {}\n```\n"
            "\n"
            "```go\nfunc f() {}\n```\n"
            "\n"
            "```java\nclass A {}\n```\n"
            "\n"
            "```h\nint x;\n```\n"
            "\n"
            "```ruby\nputs 1\n```\n")
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"hl.md": hl_md})
            out = Path(td) / "o"
            data = export_html(str(v), "hl.md", str(out),
                               highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["highlight"],
                             {"blocks": 5, "languages": {
                                 "c": 1, "go": 1, "java": 1, "rust": 2},
                              "plain": 1})
            site = Path(td) / "s"
            data = export_vault(str(v), str(site), highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["highlight"],
                             {"blocks": 5, "languages": {
                                 "c": 1, "go": 1, "java": 1, "rust": 2},
                              "plain": 1})


class TestByteStabilityAndObservation(unittest.TestCase):
    """The notes without the new values keep the published 0.22.0
    bytes, and the observation keeps its values."""

    def test_the_default_outputs_keep_the_0220_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "va2", VA2,
                            {"figures/c.png": PNG_BYTES})
            out = Path(td) / "o"
            data = export_html(str(v), "ideas/plan.md", str(out))
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(hashlib.sha256(
                (out / "ideas" / "plan.html").read_bytes()).hexdigest(),
                GOLDEN_VA2_HTML_SHA)
            out_p = Path(td) / "op"
            export_html(str(v), "ideas/plan.md", str(out_p),
                        theme="print")
            self.assertEqual(hashlib.sha256(
                (out_p / "ideas" / "plan.html").read_bytes()).hexdigest(),
                GOLDEN_VA2_HTML_PRINT_SHA)
            site = Path(td) / "s"
            data = export_vault(str(v), str(site))
            self.assertEqual(data["manifest_sha256"],
                             GOLDEN_VA2_SITE_MANIFEST_SHA)
            site_p = Path(td) / "sp"
            data = export_vault(str(v), str(site_p), theme="print")
            self.assertEqual(data["manifest_sha256"],
                             GOLDEN_VA2_SITE_PRINT_MANIFEST_SHA)
            slides = Path(td) / "sl"
            export_slides(str(v), "ideas/plan.md", str(slides))
            self.assertEqual(hashlib.sha256(
                (slides / "plan.slides.html").read_bytes()).hexdigest(),
                GOLDEN_VA2_SLIDES_SHA)
            book = Path(td) / "b.epub"
            data = export_epub(str(v), str(book))
            self.assertEqual(hashlib.sha256(book.read_bytes()).hexdigest(),
                GOLDEN_VA2_EPUB_SHA)
            book = Path(td) / "meta.epub"
            data = export_epub(str(v), str(book), author="著者名",
                               description="説明")
            self.assertEqual(data["exit_code"], 0)
            self.assertNotIn("cover", data)
            self.assertEqual(hashlib.sha256(book.read_bytes()).hexdigest(),
                GOLDEN_VA2_EPUB_META_SHA)

    def test_the_observation_keeps_the_values(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "va2", VA2,
                            {"figures/c.png": PNG_BYTES})
            data = index_vault(str(v))
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["totals"]["notes"], 2)
            self.assertEqual(data["totals"]["link_states"]["resolved"], 1)


class TestReleaseArtifacts(unittest.TestCase):
    """The wheel ships the 0.26.2 surface and the CHANGELOG names the
    documents the release carries."""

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
        probe = subprocess.run(
            [sys.executable, "-c", "import setuptools"],
            capture_output=True, text=True)
        if probe.returncode != 0:
            pip_run = subprocess.run(
                [sys.executable, "-m", "pip", "install", "-q",
                 "setuptools>=77"],
                capture_output=True, text=True)
            if pip_run.returncode != 0:
                raise unittest.SkipTest("the sdist build backend is not "
                                        "available")
        sdist_run = subprocess.run(
            [sys.executable, "-c",
             "from setuptools import build_meta;"
             "build_meta.build_sdist(r'%s')" % dist],
            cwd=str(REPO), capture_output=True, text=True)
        if sdist_run.returncode != 0:
            raise AssertionError("the sdist build failed: %s"
                                 % sdist_run.stderr[-400:])
        cls.sdist = list(dist.glob("*.tar.gz"))[0]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_wheel_ships_the_0230_surface(self):
        out = Path(self.tmp.name) / "unpack"
        out.mkdir(exist_ok=True)
        with zipfile.ZipFile(self.wheel) as zf:
            zf.extractall(out)
        dist_info = list(out.glob("sieve_notes-0.36.0.dist-info"))
        self.assertEqual(len(dist_info), 1)
        sys.path.insert(0, str(out))
        try:
            import importlib
            sys.modules.pop("sieve_notes", None)
            sys.modules.pop("sieve_notes_data", None)
            importlib.invalidate_caches()
            shipped = importlib.import_module("sieve_notes")
            self.assertEqual(shipped.__version__, "0.36.0")
            self.assertEqual(shipped.EXPORT_MARGIN,
                             ("narrow", "normal", "wide"))
            self.assertEqual(shipped._page_margin_rule("narrow"),
                             "@page{margin:10mm}")
            self.assertEqual(shipped._page_margin_rule("normal"),
                             "@page{margin:18mm}")
            self.assertEqual(shipped._page_margin_rule("wide"),
                             "@page{margin:25mm}")
            self.assertEqual(shipped._page_margin_rule(None), "")
            self.assertEqual(
                shipped.HIGHLIGHT_LANGUAGES,
                {"python": ("py",), "json": (), "javascript": ("js",),
                 "shell": ("sh", "bash", "zsh"), "yaml": ("yml",),
                 "css": (), "typescript": ("ts",), "sql": (),
                 "html": ("xml", "svg"), "toml": (),
                 "rust": ("rs",), "go": (), "java": (), "c": ("h",)})
            self.assertEqual(
                shipped._highlight_render('let x = "値"; // 注', "rust"),
                '<span class="tok-k">let</span> x = '
                '<span class="tok-s">&quot;値&quot;</span>; '
                '<span class="tok-c">// 注</span>\n')
            self.assertEqual(
                shipped.render_html_body('<a href="x">本文</a>'),
                '<p>&lt;a href="x"&gt;本文&lt;/a&gt;</p>\n')

            def in_wheel_cli(args):
                return subprocess.run(
                    [sys.executable, "-c",
                     "import sys; sys.path.insert(0, r'%s');"
                     " import sieve_notes; sys.exit(sieve_notes.main())"
                     % out] + list(args),
                    capture_output=True, text=True)

            with tempfile.TemporaryDirectory() as td:
                v = write_vault(Path(td) / "v", VA2,
                                {"figures/c.png": PNG_BYTES})
                book = Path(td) / "b.epub"
                proc = in_wheel_cli(
                    ["export-epub", str(v), "--out", str(book),
                     "--cover", "figures/c.png", "--publisher", "出版者",
                     "--rights", "権利", "--format", "json"])
                self.assertEqual(proc.returncode, 0, proc.stderr)
                data = json.loads(proc.stdout)
                self.assertEqual(data["cover"],
                                 {"path": "figures/c.png", "bytes": 68,
                                  "page": True})
                with zipfile.ZipFile(book) as zf:
                    names = zf.namelist()
                    opf = zf.read("OEBPS/content.opf").decode("utf-8")
                self.assertEqual(names.index("OEBPS/cover.xhtml"),
                                 names.index("OEBPS/cover.png") + 1)
                self.assertIn("<dc:publisher>出版者</dc:publisher>", opf)
                self.assertIn("<dc:rights>権利</dc:rights>", opf)
                out_dir = Path(td) / "o"
                proc = in_wheel_cli(
                    ["export-html", str(v), "ideas/plan.md", "--out",
                     str(out_dir), "--margin", "wide", "--format", "json"])
                self.assertEqual(proc.returncode, 0, proc.stderr)
                style = html_style((out_dir / "ideas" / "plan.html")
                                   .read_text(encoding="utf-8"))
                self.assertEqual(page_rules(style),
                                 ["@page{margin:25mm}"])
                proc = in_wheel_cli(
                    ["export-html", str(v), "ideas/plan.md", "--out",
                     str(Path(td) / "o2"), "--margin", "tight",
                     "--format", "json"])
                self.assertEqual(proc.returncode, 2, proc.stderr)
                self.assertEqual(json.loads(proc.stdout)["error"],
                                 "invalid_arguments")
        finally:
            sys.path.remove(str(out))
            sys.modules.pop("sieve_notes", None)
            sys.modules.pop("sieve_notes_data", None)

    def test_the_sdist_ships_the_documents_the_changelog_names(self):
        sdist_dir = Path(self.tmp.name) / "sdist-unpack"
        sdist_dir.mkdir(exist_ok=True)
        with tarfile.open(self.sdist) as tf:
            tf.extractall(sdist_dir)
        sdist_root = next(p for p in sdist_dir.iterdir() if p.is_dir())
        self.assertTrue((sdist_root / "docs" / "export-html.md").is_file())
        self.assertTrue((sdist_root / "docs" / "export-epub.md").is_file())
        self.assertTrue((sdist_root / "docs" / "highlight.md").is_file())
        self.assertTrue((sdist_root / "CHANGELOG.md").is_file())
        newest = (sdist_root / "CHANGELOG.md").read_text(
            encoding="utf-8").split("\n## ", 1)[0]
        tokens = set(re.findall(r"`([^`]+)`", newest))
        docs_text = "\n".join(
            p.read_text(encoding="utf-8")
            for p in (sdist_root / "docs").rglob("*.md"))
        engine = (sdist_root / "sieve_notes.py").read_text(
            encoding="utf-8")
        for token in sorted(tokens):
            found = token in docs_text or token in engine
            if not found:
                found = all(part in docs_text or part in engine
                            for part in token.split())
            self.assertTrue(found, token)


if __name__ == "__main__":
    unittest.main()
