"""Tests for Sieve Notes 0.25.0: the print paper and the orientation on
the HTML exports, the book's author, description and cover on the EPUB
export, the four new highlight languages, the byte stability of the
notes without the new behavior, and the release artifacts that ship
them.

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

# the fixture vault of the two notes (the same files the 0.21.0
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

# the published 0.21.0 bytes of the fixture (measured on the pristine
# v0.21.0 tree before the 0.22.0 edit; the defaults keep them)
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

# 3章: the design values of the token spans (the language word of the
# fence and the code text, then the expected <code> body)
DESIGN_VALUES = [
    ("typescript", "const f = (a: number): string => a + 1; // 注",
     '<span class="tok-k">const</span> f = (a: number): string =&gt; '
     'a + <span class="tok-n">1</span>; '
     '<span class="tok-c">// 注</span>'),
    ("sql", "SELECT id FROM t -- 注",
     '<span class="tok-k">SELECT</span> id '
     '<span class="tok-k">FROM</span> t '
     '<span class="tok-c">-- 注</span>'),
    ("html", '<a href="x">本文</a> <!-- 注 -->',
     '&lt;a href=<span class="tok-s">&quot;x&quot;</span>&gt;本文&lt;/a'
     '&gt; <span class="tok-c">&lt;!-- 注 --&gt;</span>'),
    ("toml", 'title = "値" # 注',
     'title = <span class="tok-s">&quot;値&quot;</span> '
     '<span class="tok-c"># 注</span>'),
]

# 3章: the roundtrip inputs (the symbols, the whitespace, the Japanese,
# the escape characters, the unterminated string and the end-of-line
# comment ride each language)
ROUNDTRIP_INPUTS = [
    ("typescript",
     'const f = (a: number): string => a + 1; // 注釈\n'
     'let s: string = "esc\\taped"; /* ブロック\n'
     "コメント */\n"
     "interface 点 { x: number; readonly y?: string }\n"
     "let t = '未終了\n"
     "enum 色 { 赤, 緑 }\n"
     "type A = { as?: keyof B } satisfies C;\n"),
    ("sql",
     "SELECT 名前, 点数 FROM 成績 -- 行末のコメント\n"
     "WHERE 点数 >= 60 AND 名前 LIKE '田中%'\n"
     "/* ブロック\n"
     "コメント */\n"
     "UPDATE 成績 SET 点数 = 100 WHERE id = 1 OR id = 2;\n"
     "INSERT INTO 記録 ('未終了\n"
     "CREATE TABLE t (a INT, b TEXT);\n"),
    ("html",
     "<!-- コメント\n"
     "複数行 -->\n"
     "<!DOCTYPE html>\n"
     '<html lang="ja">\n'
     "<body class='main'>\n"
     '<p title="未終了\n'
     "text & <tags> 'quoted' \"outside\">\n"
     "<!-- 未終了\n"),
    ("toml",
     "# コメント\n"
     'title = "設定 # 見出し"\n'
     "count = 42\n"
     "enabled = true\n"
     "rate = 3.5\n"
     "name = '未終了\n"
     "[table]\n"
     'key = "value"\n'),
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


def json_sha(value):
    return sha256_of(json.dumps(value, ensure_ascii=False, sort_keys=True))


def html_body(html):
    start = html.index("<body>") + len("<body>\n")
    return html[start:html.index("</body>")].rstrip("\n")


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


class TestPaperAndOrientation(unittest.TestCase):
    """The print sheet: one `@page` rule at the very end of the page's
    style; the print margins stay; the wrong words and the other
    exports are refused; the return value stays the same."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        td = Path(self.tmp.name)
        self.vault = write_vault(td / "va2", VA2,
                                 {"figures/c.png": PNG_BYTES})

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_design_values_of_the_page_rule(self):
        out = Path(self.tmp.name) / "o"
        data = export_html(str(self.vault), "ideas/plan.md", str(out),
                           theme="print", paper="a4",
                           orientation="landscape")
        self.assertEqual(data["exit_code"], 0)
        style = html_style((out / "ideas" / "plan.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style),
                         ["@page{margin:18mm}",
                          "@page{size:A4 landscape}"])
        self.assertTrue(style.endswith("@page{size:A4 landscape}"))
        # the sheet word mapping and the single-value forms
        out2 = Path(self.tmp.name) / "o2"
        export_html(str(self.vault), "ideas/plan.md", str(out2),
                    paper="letter")
        style = html_style((out2 / "ideas" / "plan.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style), ["@page{size:letter}"])
        self.assertTrue(style.endswith("@page{size:letter}"))
        out3 = Path(self.tmp.name) / "o3"
        export_html(str(self.vault), "ideas/plan.md", str(out3),
                    orientation="portrait")
        style = html_style((out3 / "ideas" / "plan.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style), ["@page{size:portrait}"])
        out4 = Path(self.tmp.name) / "o4"
        export_html(str(self.vault), "ideas/plan.md", str(out4),
                    paper="a5")
        style = html_style((out4 / "ideas" / "plan.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style), ["@page{size:A5}"])
        out5 = Path(self.tmp.name) / "o5"
        export_html(str(self.vault), "ideas/plan.md", str(out5),
                    paper="b5")
        style = html_style((out5 / "ideas" / "plan.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style), ["@page{size:B5}"])
        out6 = Path(self.tmp.name) / "o6"
        export_html(str(self.vault), "ideas/plan.md", str(out6),
                    orientation="landscape")
        style = html_style((out6 / "ideas" / "plan.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style), ["@page{size:landscape}"])

    def test_the_rule_rides_every_page_of_the_site(self):
        site = Path(self.tmp.name) / "site"
        data = export_vault(str(self.vault), str(site), theme="print",
                            paper="a5", orientation="portrait")
        self.assertEqual(data["exit_code"], 0)
        for rel in ("ideas/plan.html", "ch1.html", "sitemap.html"):
            style = html_style((site / rel).read_text(encoding="utf-8"))
            self.assertEqual(page_rules(style),
                             ["@page{margin:18mm}",
                              "@page{size:A5 portrait}"], rel)
        tag_vault = Path(self.tmp.name) / "tagv"
        write_vault(tag_vault, {"a.md": "# a\n\n#tag1\n\n本文の行。\n"})
        site2 = Path(self.tmp.name) / "site2"
        data = export_vault(str(tag_vault), str(site2), tag_pages=True,
                            paper="b5")
        self.assertEqual(data["exit_code"], 0)
        for rel in ("a.html", "sitemap.html", "tags/index.html",
                    "tags/tag1.html"):
            style = html_style((site2 / rel).read_text(encoding="utf-8"))
            self.assertTrue(style.endswith("@page{size:B5}"), rel)
            self.assertEqual(page_rules(style), ["@page{size:B5}"], rel)

    def test_the_return_value_stays_the_same(self):
        out = Path(self.tmp.name) / "o"
        base = export_html(str(self.vault), "ideas/plan.md", str(out))
        data = export_html(str(self.vault), "ideas/plan.md",
                           str(Path(self.tmp.name) / "o2"),
                           paper="a4", orientation="landscape")
        self.assertEqual(sorted(data), sorted(base))
        site_base = export_vault(str(self.vault),
                                 str(Path(self.tmp.name) / "s"))
        site = export_vault(str(self.vault),
                            str(Path(self.tmp.name) / "s2"),
                            paper="a4")
        self.assertEqual(sorted(site), sorted(site_base))

    def test_the_wrong_words_and_the_other_exports_are_refused(self):
        out = Path(self.tmp.name) / "o"
        self.assertEqual(
            export_html(str(self.vault), "ideas/plan.md", str(out),
                        paper="a3"),
            {"notes_version": 1, "command": "export-html",
             "error": "invalid_arguments", "exit_code": 2})
        self.assertEqual(
            export_html(str(self.vault), "ideas/plan.md", str(out),
                        orientation="diagonal")["error"],
            "invalid_arguments")
        self.assertEqual(
            export_vault(str(self.vault), str(out), paper="a3")["error"],
            "invalid_arguments")
        self.assertEqual(
            export_vault(str(self.vault), str(out),
                         orientation="diagonal")["error"],
            "invalid_arguments")
        self.assertEqual(
            export_slides(str(self.vault), "ideas/plan.md", str(out),
                          paper="a4"),
            {"notes_version": 1, "command": "export-slides",
             "error": "invalid_arguments", "exit_code": 2})
        self.assertEqual(
            export_slides(str(self.vault), "ideas/plan.md", str(out),
                          orientation="landscape")["error"],
            "invalid_arguments")
        self.assertEqual(
            export_epub(str(self.vault), str(Path(self.tmp.name) / "b.epub"),
                        paper="a4"),
            {"notes_version": 1, "command": "export-epub",
             "error": "invalid_arguments", "exit_code": 2})
        self.assertEqual(
            export_epub(str(self.vault), str(Path(self.tmp.name) / "b.epub"),
                        orientation="landscape")["error"],
            "invalid_arguments")
        proc = subprocess.run(
            [sys.executable, "-m", "sieve_notes", "export-html",
             str(self.vault), "ideas/plan.md", "--out", str(out),
             "--paper", "a3", "--format", "json"],
            capture_output=True, text=True, cwd=str(REPO))
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["error"],
                         "invalid_arguments")
        proc = subprocess.run(
            [sys.executable, "-m", "sieve_notes", "export-site",
             str(self.vault), str(out), "--orientation", "diagonal",
             "--json"],
            capture_output=True, text=True, cwd=str(REPO))
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["error"],
                         "invalid_arguments")

    def test_the_cli_writes_the_rule(self):
        out = Path(self.tmp.name) / "o"
        proc = subprocess.run(
            [sys.executable, "-m", "sieve_notes", "export-html",
             str(self.vault), "ideas/plan.md", "--out", str(out),
             "--theme", "print", "--paper", "a4",
             "--orientation", "landscape", "--format", "json"],
            capture_output=True, text=True, cwd=str(REPO))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        style = html_style((out / "ideas" / "plan.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style),
                         ["@page{margin:18mm}",
                          "@page{size:A4 landscape}"])
        out2 = Path(self.tmp.name) / "o2"
        proc = subprocess.run(
            [sys.executable, "-m", "sieve_notes", "export-site",
             str(self.vault), str(out2), "--paper", "letter", "--json"],
            capture_output=True, text=True, cwd=str(REPO))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        style = html_style((out2 / "ch1.html").read_text(
            encoding="utf-8"))
        self.assertEqual(page_rules(style), ["@page{size:letter}"])


class TestBookAuthorDescriptionCover(unittest.TestCase):
    """The book metadata and the cover: the DC order, the cover entry,
    the byte-identical image, the refusals, and the determinism."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        td = Path(self.tmp.name)
        self.vault = write_vault(td / "va2", VA2,
                                 {"figures/c.png": PNG_BYTES})

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_metadata_and_the_cover_enter_the_book(self):
        book = Path(self.tmp.name) / "b.epub"
        data = export_epub(str(self.vault), str(book),
                           author=" 著者名 ", description="説明",
                           cover="figures/c.png")
        self.assertEqual(data["exit_code"], 0)
        self.assertEqual(data["cover"],
                         {"path": "figures/c.png", "bytes": 68,
                          "page": True})
        self.assertNotIn("author", data)
        self.assertNotIn("description", data)
        with zipfile.ZipFile(book) as zf:
            opf = zf.read("OEBPS/content.opf").decode("utf-8")
            cover_bytes = zf.read("OEBPS/cover.png")
        metadata = opf[opf.index("<metadata"):opf.index("</metadata>")
                       + 11]
        self.assertIn("    <dc:creator>著者名</dc:creator>\n"
                      "    <dc:description>説明</dc:description>\n"
                      "    <dc:language>ja</dc:language>",
                      metadata)
        self.assertIn('    <item id="cover-image" href="cover.png" '
                      'media-type="image/png" '
                      'properties="cover-image"/>', opf)
        self.assertIn('    <meta name="cover" content="cover-image"/>',
                      opf)
        self.assertEqual(cover_bytes, PNG_BYTES)
        names = epub_zip_names(book)
        self.assertEqual(names,
                         ["mimetype", "META-INF/container.xml",
                          "OEBPS/content.opf", "OEBPS/cover.png",
                          "OEBPS/cover.xhtml",
                          "OEBPS/ch1.xhtml", "OEBPS/ideas/plan.xhtml",
                          "OEBPS/nav.xhtml", "OEBPS/style.css"])

    def test_the_book_passes_epubcheck(self):
        try:
            from epubcheck import EpubCheck
        except ImportError:
            self.skipTest("epubcheck is not available")
        book = Path(self.tmp.name) / "b.epub"
        data = export_epub(str(self.vault), str(book), author="著者名",
                           description="説明", cover="figures/c.png",
                           highlight="syntax")
        self.assertEqual(data["exit_code"], 0)
        result = EpubCheck(str(book))
        self.assertTrue(result.valid, result.messages)

    def test_the_same_book_twice_is_byte_identical(self):
        book_one = Path(self.tmp.name) / "one.epub"
        book_two = Path(self.tmp.name) / "two.epub"
        first = export_epub(str(self.vault), str(book_one),
                            author="著者名", description="説明",
                            cover="figures/c.png")
        second = export_epub(str(self.vault), str(book_two),
                             author="著者名", description="説明",
                             cover="figures/c.png")
        self.assertEqual(first["sha256"], second["sha256"])
        self.assertEqual(book_one.read_bytes(), book_two.read_bytes())

    def test_the_embedded_copy_and_the_cover_are_separate(self):
        vault = Path(self.tmp.name) / "v3"
        write_vault(vault, {"index.md": "# 表紙\n\n"
                                     "![[figures/c.png]] の行\n"},
                    {"figures/c.png": PNG_BYTES})
        book = Path(self.tmp.name) / "b.epub"
        data = export_epub(str(vault), str(book), author="著者名",
                           cover="figures/c.png")
        self.assertEqual(data["exit_code"], 0)
        self.assertEqual(data["attachments"], 1)
        names = epub_zip_names(book)
        self.assertEqual(names,
                         ["mimetype", "META-INF/container.xml",
                          "OEBPS/content.opf", "OEBPS/cover.png",
                          "OEBPS/cover.xhtml",
                          "OEBPS/figures/c.png", "OEBPS/index.xhtml",
                          "OEBPS/nav.xhtml", "OEBPS/style.css"])
        with zipfile.ZipFile(book) as zf:
            self.assertEqual(zf.read("OEBPS/cover.png"), PNG_BYTES)
            self.assertEqual(zf.read("OEBPS/figures/c.png"), PNG_BYTES)

    def test_the_wrong_covers_and_the_empty_author_are_refused(self):
        (self.vault / "figures" / "u.png").write_bytes(b"x")
        (self.vault / "x.txt").write_text("本文", encoding="utf-8")
        out = Path(self.tmp.name)
        for kwargs in ({"cover": "figures/u.png"},
                       {"cover": "x.txt"},
                       {"cover": "../outside.png"},
                       {"cover": "/etc/hostname"},
                       {"cover": "figures/nope.png"},
                       {"cover": "figures/c.png", "author": ""},
                       {"cover": "figures/c.png", "author": "   "},
                       {"cover": "figures/c.png", "description": ""},
                       {"author": "", "description": "説明"},
                       {"author": "著者名", "paper": "a4"}):
            data = export_epub(str(self.vault), str(out / "e.epub"),
                               **kwargs)
            self.assertEqual(data["error"], "invalid_arguments", kwargs)
            self.assertEqual(data["exit_code"], 2, kwargs)
        proc = subprocess.run(
            [sys.executable, "-m", "sieve_notes", "export-epub",
             str(self.vault), "--out", str(out / "cli.epub"),
             "--cover", "figures/u.png", "--json"],
            capture_output=True, text=True, cwd=str(REPO))
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["error"],
                         "invalid_arguments")

    def test_the_cli_rides_the_new_options(self):
        book = Path(self.tmp.name) / "cli.epub"
        proc = subprocess.run(
            [sys.executable, "-m", "sieve_notes", "export-epub",
             str(self.vault), "--out", str(book),
             "--author", "著者名", "--description", "説明",
             "--cover", "figures/c.png", "--json"],
            capture_output=True, text=True, cwd=str(REPO))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["cover"],
                         {"path": "figures/c.png", "bytes": 68,
                          "page": True})
        self.assertEqual(data["exit_code"], 0)


class TestHighlightLanguages(unittest.TestCase):
    """The four new languages: the constant, the design values, the
    roundtrip property and the counts."""

    def test_the_constant_lists_fourteen_languages(self):
        self.assertEqual(
            sieve_notes.HIGHLIGHT_LANGUAGES,
            {"python": ("py",), "json": (), "javascript": ("js",),
             "shell": ("sh", "bash", "zsh"), "yaml": ("yml",),
             "css": (), "typescript": ("ts",), "sql": (),
             "html": ("xml", "svg"), "toml": (),
             "rust": ("rs",), "go": (), "java": (), "c": ("h",)})
        self.assertEqual(len(sieve_notes.HIGHLIGHT_LANGUAGES), 14)
        self.assertEqual(sieve_notes.EXPORT_HIGHLIGHT, ("none", "syntax"))
        for word, expected in (("TS", "typescript"), ("ts", "typescript"),
                               ("SQL", "sql"), ("HTML", "html"),
                               ("xml", "html"), ("svg", "html"),
                               ("SVG", "html"), ("TOML", "toml")):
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

    def test_the_new_languages_keep_the_code_back(self):
        for lang, code in ROUNDTRIP_INPUTS:
            body = render_html_body("```%s\n%s\n```\n" % (lang, code),
                                    highlight="syntax")
            bodies = code_bodies(body)
            self.assertEqual(len(bodies), 1, lang)
            self.assertEqual(unescape_of(bodies[0]), code + "\n", lang)

    def test_the_unlisted_and_the_unnamed_stay_plain(self):
        stats = {"blocks": 0, "languages": {}, "plain": 0}
        body = render_html_body(
            "```ruby\nputs \"hi\" # 注\n```\n\n"
            "```\nコードの行\n```\n",
            highlight="syntax", highlight_stats=stats)
        for fragment in code_bodies(body):
            self.assertNotIn("<span", fragment)
        self.assertEqual(stats, {"blocks": 0, "languages": {},
                                 "plain": 2})

    def test_the_counts_ride_the_exports(self):
        hl_md = (
            "# 色分け\n"
            "\n"
            "```ts\nconst a = 1;\n```\n"
            "\n"
            "```sql\nSELECT 1;\n```\n"
            "\n"
            "```html\n<p>x</p>\n```\n"
            "\n"
            "```toml\na = 1\n```\n"
            "\n"
            "```python\nx = 1\n```\n"
            "\n"
            "```rust\nfn main() {}\n```\n")
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"hl.md": hl_md})
            out = Path(td) / "o"
            data = export_html(str(v), "hl.md", str(out),
                               highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["highlight"],
                             {"blocks": 6, "languages": {
                                 "html": 1, "python": 1, "rust": 1,
                                 "sql": 1, "toml": 1,
                                 "typescript": 1},
                              "plain": 0})
            site = Path(td) / "s"
            data = export_vault(str(v), str(site), highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["highlight"],
                             {"blocks": 6, "languages": {
                                 "html": 1, "python": 1, "rust": 1,
                                 "sql": 1, "toml": 1,
                                 "typescript": 1},
                              "plain": 0})


class TestByteStabilityAndObservation(unittest.TestCase):
    """The notes without the new values keep the published 0.21.0
    bytes, and the observation keeps its values."""

    def test_the_default_outputs_keep_the_0210_bytes(self):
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

    def test_the_observation_keeps_the_values(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "va2", VA2,
                            {"figures/c.png": PNG_BYTES})
            data = index_vault(str(v))
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["totals"]["notes"], 2)
            self.assertEqual(data["totals"]["link_states"]["resolved"], 1)


class TestReleaseArtifacts(unittest.TestCase):
    """The wheel ships the 0.25.0 surface and the CHANGELOG names the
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

    def test_the_wheel_ships_the_0220_surface(self):
        out = Path(self.tmp.name) / "unpack"
        out.mkdir(exist_ok=True)
        with zipfile.ZipFile(self.wheel) as zf:
            zf.extractall(out)
        dist_info = list(out.glob("sieve_notes-0.25.0.dist-info"))
        self.assertEqual(len(dist_info), 1)
        sys.path.insert(0, str(out))
        try:
            import importlib
            sys.modules.pop("sieve_notes", None)
            sys.modules.pop("sieve_notes_data", None)
            importlib.invalidate_caches()
            shipped = importlib.import_module("sieve_notes")
            self.assertEqual(shipped.__version__, "0.25.0")
            self.assertEqual(shipped.EXPORT_PAPER,
                             ("a4", "a5", "b5", "letter"))
            self.assertEqual(shipped.EXPORT_ORIENTATION,
                             ("portrait", "landscape"))
            self.assertEqual(shipped._page_size_rule("a4", "landscape"),
                             "@page{size:A4 landscape}")
            self.assertEqual(shipped._page_size_rule("letter", None),
                             "@page{size:letter}")
            self.assertEqual(shipped._page_size_rule(None, "portrait"),
                             "@page{size:portrait}")
            self.assertEqual(shipped._page_size_rule(None, None), "")
            self.assertEqual(
                shipped.HIGHLIGHT_LANGUAGES,
                {"python": ("py",), "json": (), "javascript": ("js",),
                 "shell": ("sh", "bash", "zsh"), "yaml": ("yml",),
                 "css": (), "typescript": ("ts",), "sql": (),
                 "html": ("xml", "svg"), "toml": (),
                 "rust": ("rs",), "go": (), "java": (), "c": ("h",)})
            self.assertEqual(
                shipped._highlight_render("SELECT id FROM t -- 注",
                                          "sql"),
                '<span class="tok-k">SELECT</span> id '
                '<span class="tok-k">FROM</span> t '
                '<span class="tok-c">-- 注</span>\n')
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
                     "--author", "著者名", "--cover", "figures/c.png",
                     "--format", "json"])
                self.assertEqual(proc.returncode, 0, proc.stderr)
                data = json.loads(proc.stdout)
                self.assertEqual(data["cover"]["bytes"], 68)
                with zipfile.ZipFile(book) as zf:
                    self.assertEqual(zf.read("OEBPS/cover.png"),
                                     PNG_BYTES)
                out_dir = Path(td) / "o"
                proc = in_wheel_cli(
                    ["export-html", str(v), "ideas/plan.md", "--out",
                     str(out_dir), "--paper", "a4", "--format", "json"])
                self.assertEqual(proc.returncode, 0, proc.stderr)
                style = html_style((out_dir / "ideas" / "plan.html")
                                   .read_text(encoding="utf-8"))
                self.assertEqual(page_rules(style), ["@page{size:A4}"])
                proc = in_wheel_cli(
                    ["export-html", str(v), "ideas/plan.md", "--out",
                     str(Path(td) / "o2"), "--paper", "a3",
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
        self.assertTrue((sdist_root / "docs" / "highlight.md").is_file())
        self.assertTrue((sdist_root / "docs" / "export-epub.md").is_file())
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
