"""Tests for Sieve Notes 0.26.2: the paragraphs that begin with `<`,
the code highlighting on the four exports, the byte stability of the
notes without the new behavior, the unchanged observation, and the
release artifacts that ship them.

Conventions:
    - Expected paths are built with as_posix() (OS independent).
    - No test measures time and compares it.
"""

import hashlib
import html as html_lib
import json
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
from sieve_notes import (diagnose_vault, export_epub, export_html,  # noqa: E402
                         export_slides, export_vault, index_vault,
                         render_html_body)

# 1章: the five inputs and the expected paragraph lines (the design
# values of the fix; one paragraph per input)
LT_PARAGRAPHS = [
    ("<https://example.org> 先頭の山括弧 **太** `c`",
     '<p><a href="https://example.org">https://example.org</a> '
     "先頭の山括弧 <strong>太</strong> <code>c</code></p>"),
    ("<div>生</div>",
     "<p>&lt;div&gt;生&lt;/div&gt;</p>"),
    ("<javascript:alert(1)> 経由",
     "<p>&lt;javascript:alert(1)&gt; 経由</p>"),
    ("<https://example.org> と\n続きの行 **太**",
     '<p><a href="https://example.org">https://example.org</a> と '
     "続きの行 <strong>太</strong></p>"),
    ("<https://example.org> と [文](https://example.com) と `c`",
     '<p><a href="https://example.org">https://example.org</a> と '
     '<a href="https://example.com">文</a> と <code>c</code></p>'),
]
LT_MD = "# 山括弧\n\n" + "\n\n".join(src for src, _ in LT_PARAGRAPHS) + "\n"

# 2章: the highlight fixture (one block per language, one block of a
# language outside the list, one block without a language) and the
# theme-chain fixture (the foldable callout, the footnote and the code
# block ride one page)
HL_MD = (
    "# ハイライト\n"
    "\n"
    "```python\n"
    "x = \"a\" # c\n"
    "if x: pass\n"
    "n = 3.5\n"
    "```\n"
    "\n"
    "```json\n"
    "{\"a\": 1, \"b\": [true, null]}\n"
    "```\n"
    "\n"
    "```js\n"
    "const f = (a) => a + 1; // 注\n"
    "```\n"
    "\n"
    "```sh\n"
    "echo \"x\" # c\n"
    "```\n"
    "\n"
    "```yaml\n"
    "a: \"b\" # c\n"
    "```\n"
    "\n"
    "```css\n"
    "a { color: red; } /* c */\n"
    "```\n"
    "\n"
    "```rust\n"
    "fn main() { let x = 1; }\n"
    "```\n"
    "\n"
    "```\n"
    "コードの行\n"
    "```\n"
)
CHAIN_MD = (
    "# 連鎖\n"
    "\n"
    "> [!warning]- 折りたたみ\n"
    "> 内容\n"
    "\n"
    "本文[^a]の行。\n"
    "\n"
    "[^a]: 脚注の本文\n"
    "\n"
    "```text\n"
    "コードの行\n"
    "```\n"
)

# the plain fixture: none of the new behaviors (the bytes stay the
# published 0.19.1 ones, which the 0.20.0 exports also kept)
PLAIN_INDEX = ("# 索引\n\n本文の行です。\n\n"
               "- 項目一\n- 項目二\n\n> 引用の行\n\n"
               "> [!note] ふつうのコールアウト\n> 本文の行\n\n"
               "| a | b |\n| - | - |\n| 1 | 2 |\n\n"
               "```text\nコードの行\n```\n\n"
               "$$\nx^2\n$$\n\n[[ch1]] と [文](https://example.com)\n")
PLAIN_CH1 = "# 章\n\n章の本文。\n\n## 節\n\n節の本文。\n"

# the observation fixture (index_vault and diagnose_vault read the
# markers, the URLs and the fold marks exactly as 0.20.0 did)
NOTE_INDEX = ("# 親\n\n[[ch1#^st]] と <https://example.org> と\n"
              "https://example.net/a?b=1。 と [[#^st]]\n\n"
              "段落一 ^st\n\n- 項目 ^it\n\n> 引用 ^q\n\n"
              "> [!warning]- 折りたたみ\n> 内容\n\n"
              "> [!tip]+ 開く\n> 中身\n\n"
              "```text\n[^a]: 甲 ^code\n```\n\n"
              "$$\n^math\n$$\n\n行の途中の ^ はそのまま。\n")
NOTE_CH1 = "# 章\n\n章の本文 ^st\n"

# the published bytes (measured on the pristine v0.19.1 tree before the
# 0.20.0 edit; the plain notes kept them through 0.20.0)
GOLDEN_PLAIN_HTML_SHA = \
    "834097ff93ce8d5df0b51730938ba818acf52b03b93de3cf001c621f150a7920"
GOLDEN_PLAIN_SITE_MANIFEST_SHA = \
    "46c0deb193e390be553e24e38c2dccff061d9aa9e69c301966e945fe76497998"
GOLDEN_PLAIN_SLIDES_SHA = \
    "0e792489cccf3feca063e28e4c2fdfa411baba996163bf3b44a8208eb3d6603d"
GOLDEN_PLAIN_EPUB_SHA = \
    "ba888b7de7f3479788d3d546fb5b41827b6a663fb3d2143131bb0c89d174ac95"
GOLDEN_OBS_INDEX_SHA = \
    "aced45a0375a632349ce043924a17e9773a8198f3c12dc2ca0c7d19e0cb293c8"
GOLDEN_OBS_DIAGNOSE_SHA = \
    "bfb01cc6d8635874f6ee2bd3ab5363e730e8de0d8b5cc568a46be21c7b66e00b"

# the page bytes of the highlight and the chain fixtures (the none
# mode keeps them; the manifest and the book carry the embed states
# the release reports)
GOLDEN_HL_NONE_HTML_SHA = \
    "840d7f63dd34eaaae3f39843ba9055fd59193d717e2f51b8be48b6da69161a3b"
GOLDEN_HL_NONE_SITE_MANIFEST_SHA = \
    "8567535dfde850871cd8af3e3f95d98956b7d1ef3aac29e040f160c208a7b91c"
GOLDEN_HL_NONE_SLIDES_SHA = \
    "0f9f625403e7bf95e50dc016b8c2d4ec4b6386854a28565e12e3fefcc6c78fb9"
GOLDEN_HL_NONE_EPUB_SHA = \
    "d2d1cd13308bf9e985b97cebdf2686aa82d219169397472c3e7bc814d1b97820"
GOLDEN_CHAIN_DARK_HTML_SHA = \
    "565b7484db7f8dcdd53c41e04bd1173fc160518b48ff9c3013f30e9e19bf5d49"
GOLDEN_CHAIN_PRINT_SLIDES_SHA = \
    "9846900236a128ec991d6b992471f0a6c756ef6c9534bb7afd1130df5f530340"

# 2章: the design values of the token spans (the language word of the
# fence and the code text, then the expected <code> body)
DESIGN_VALUES = [
    ("python", 'x = "a" # c',
     'x = <span class="tok-s">&quot;a&quot;</span> '
     '<span class="tok-c"># c</span>'),
    ("python", "if x: pass",
     '<span class="tok-k">if</span> x: <span class="tok-k">pass</span>'),
    ("python", "n = 3.5",
     'n = <span class="tok-n">3.5</span>'),
    ("json", '{"a": 1, "b": [true, null]}',
     '{<span class="tok-s">&quot;a&quot;</span>: '
     '<span class="tok-n">1</span>, '
     '<span class="tok-s">&quot;b&quot;</span>: '
     '[<span class="tok-k">true</span>, <span class="tok-k">null</span>]}'),
    ("js", "const f = (a) => a + 1; // 注",
     '<span class="tok-k">const</span> f = (a) =&gt; a + '
     '<span class="tok-n">1</span>; <span class="tok-c">// 注</span>'),
    ("sh", 'echo "x" # c',
     'echo <span class="tok-s">&quot;x&quot;</span> '
     '<span class="tok-c"># c</span>'),
    ("yaml", 'a: "b" # c',
     'a: <span class="tok-s">&quot;b&quot;</span> '
     '<span class="tok-c"># c</span>'),
    ("css", "a { color: red; } /* c */",
     'a { color: red; } <span class="tok-c">/* c */</span>'),
]

# 2章: the roundtrip inputs (the symbols, the whitespace, the Japanese,
# the escape characters, the unterminated string and the end-of-line
# comment ride each language)
ROUNDTRIP_INPUTS = [
    ("python",
     'x = "a\\"b" # コメント\n'
     "y = '未終了\n"
     "z = [1, 2.5, 0x1f, 1e-3]\n"
     "if x and not y: pass"),
    ("json",
     '{"数": -1.5e3, "b": [true, false, null], "s": "esc\\"aped", '
     '"u": "op\n}\n'),
    ("javascript",
     'const f = (a) => a + 1; // 注釈\n'
     'let s = "esc\\taped"; /* ブロック\n'
     "コメント */\n"
     "let t = `a${b}c`;\n"
     "let u = '未終了"),
    ("shell",
     'echo "x y" # コメント\n'
     "if [ -f 'a b' ]; then echo a#b\n"
     "echo '未終了\n"
     "fi"),
    ("yaml",
     'a: "b" # コメント\n'
     "b: '未終了\n"
     "c: a#b\n"
     "d: true\n"
     "e: -1.5"),
    ("css",
     "a { color: red; } /* コメント\n"
     "続き */\n"
     'b[p="x"] { margin: 12px; }\n'
     "/* 未終了"),
]


def write_vault(root, files):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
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


def strip_tags(text):
    return re.sub(r"<[^>]+>", "", text)


def code_bodies(fragment):
    """The inner text of every <pre><code> block, in order."""
    return [m.group(1) for m in re.finditer(
        r"<pre><code[^>]*>(.*?)</code></pre>", fragment, re.DOTALL)]


def hl_code_body(lang_word, code):
    """The <code> body of one fenced block rendered in the syntax mode."""
    stats = {"blocks": 0, "languages": {}, "plain": 0}
    body = render_html_body("```%s\n%s\n```\n" % (lang_word, code),
                            highlight="syntax", highlight_stats=stats)
    bodies = code_bodies(body)
    assert len(bodies) == 1
    return bodies[0]


def epub_chapter_texts(book_path):
    """The text of every OEBPS chapter of one book, in name order."""
    out = {}
    with zipfile.ZipFile(book_path) as zf:
        for name in zf.namelist():
            if name.startswith("OEBPS/") and name.endswith(".xhtml") \
                    and "nav" not in name:
                out[name] = zf.read(name).decode("utf-8")
    return out


class TestLtParagraphs(unittest.TestCase):
    """The paragraph that begins with `<` renders like every other
    paragraph; the parser and the observation keep their values."""

    def test_the_design_values_on_the_body(self):
        for src, expected in LT_PARAGRAPHS:
            self.assertEqual(render_html_body(src),
                             expected + "\n", src)

    def test_the_five_paragraphs_on_every_surface(self):
        expected = [line for _, line in LT_PARAGRAPHS]
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"lt.md": LT_MD})
            out = Path(td) / "o"
            data = export_html(str(v), "lt.md", str(out))
            self.assertEqual(data["exit_code"], 0)
            body = html_body((out / "lt.html").read_text(encoding="utf-8"))
            for line in expected:
                self.assertIn(line, body)
            site = Path(td) / "s"
            data = export_vault(str(v), str(site))
            self.assertEqual(data["exit_code"], 0)
            body = html_body((site / "lt.html").read_text(encoding="utf-8"))
            for line in expected:
                self.assertIn(line, body)
            slides = Path(td) / "sl"
            data = export_slides(str(v), "lt.md", str(slides))
            self.assertEqual(data["exit_code"], 0)
            doc = (slides / "lt.slides.html").read_text(encoding="utf-8")
            for line in expected:
                self.assertIn(line, doc)
            book = Path(td) / "b.epub"
            data = export_epub(str(v), str(book))
            self.assertEqual(data["exit_code"], 0)
            chapters = epub_chapter_texts(book)
            self.assertEqual(list(chapters), ["OEBPS/lt.xhtml"])
            for line in expected:
                self.assertIn(line, chapters["OEBPS/lt.xhtml"])

    def test_the_parser_and_the_observation_keep_the_html_type(self):
        self.assertEqual(
            sieve_notes.parse_blocks("<https://example.org> 先頭",
                                     "document"),
            [("html", 0, 1, 1)])
        self.assertEqual(
            sieve_notes.parse_blocks("<div>生</div>", "document"),
            [("html", 0, 1, 1)])


class TestHighlightDesignValues(unittest.TestCase):
    """The token spans answer the design values on the listed
    languages; the others stay plain; the counts ride the exports."""

    def test_the_request_design_values(self):
        for lang_word, code, expected in DESIGN_VALUES:
            self.assertEqual(hl_code_body(lang_word, code),
                             expected + "\n", (lang_word, code))

    def test_the_unlisted_and_the_unnamed_stay_plain(self):
        stats = {"blocks": 0, "languages": {}, "plain": 0}
        body = render_html_body(
            "```ruby\nputs 1\n```\n\n"
            "```\nコードの行\n```\n",
            highlight="syntax", highlight_stats=stats)
        for fragment in code_bodies(body):
            self.assertNotIn("<span", fragment)
        self.assertEqual(stats, {"blocks": 0, "languages": {}, "plain": 2})
        plain = [unescape_of(f) for f in code_bodies(body)]
        self.assertEqual(plain,
                         ["puts 1\n", "コードの行\n"])

    def test_the_alias_and_the_case_of_the_language_word(self):
        stats = {"blocks": 0, "languages": {}, "plain": 0}
        render_html_body("```Py\nx = 1\n```\n\n```JS\nlet a;\n```\n\n"
                         "```BASH\necho hi\n```\n\n```YML\na: 1\n```\n",
                         highlight="syntax", highlight_stats=stats)
        self.assertEqual(stats["blocks"], 4)
        self.assertEqual(stats["languages"],
                         {"javascript": 1, "python": 1, "shell": 1,
                          "yaml": 1})
        self.assertEqual(stats["plain"], 0)

    def test_the_counts_of_the_four_exports(self):
        hl_counts = {"blocks": 7,
                     "languages": {"css": 1, "javascript": 1, "json": 1,
                                   "python": 1, "rust": 1, "shell": 1,
                                   "yaml": 1},
                     "plain": 1}
        site_counts = dict(hl_counts, plain=2)
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"hl.md": HL_MD,
                                             "chain.md": CHAIN_MD})
            out = Path(td) / "o"
            data = export_html(str(v), "hl.md", str(out),
                               highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["highlight"], hl_counts)
            site = Path(td) / "s"
            data = export_vault(str(v), str(site), highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["highlight"], site_counts)
            slides = Path(td) / "sl"
            data = export_slides(str(v), "hl.md", str(slides),
                                 highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["highlight"], hl_counts)
            book = Path(td) / "b.epub"
            data = export_epub(str(v), str(book), highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["highlight"], site_counts)

    def test_the_none_mode_carries_no_key(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"hl.md": HL_MD})
            out = Path(td) / "o"
            for data in (export_html(str(v), "hl.md", str(out)),
                         export_vault(str(v), str(Path(td) / "s")),
                         export_slides(str(v), "hl.md", str(Path(td) / "sl")),
                         export_epub(str(v), str(Path(td) / "b.epub"))):
                self.assertEqual(data["exit_code"], 0)
                self.assertNotIn("highlight", data)

    def test_the_embed_expansion_rides_the_totals(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {
                "code.md": '# コード\n\n```python\nx = "a" # c\n```\n',
                "main.md": "# 主\n\n![[code]]\n"})
            out = Path(td) / "o"
            data = export_html(str(v), "main.md", str(out),
                               embeds="expand", highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["highlight"],
                             {"blocks": 1, "languages": {"python": 1},
                              "plain": 0})
            body = html_body((out / "main.html").read_text(encoding="utf-8"))
            self.assertIn('<span class="tok-s">&quot;a&quot;</span>', body)
            self.assertIn('<div class="embed-note">', body)


def unescape_of(fragment):
    return html_lib.unescape(strip_tags(fragment))


def unescape_equals(fragment, expected):
    return html_lib.unescape(strip_tags(fragment)) == expected


class TestHighlightRoundtrip(unittest.TestCase):
    """Every highlighted block gives the original code back when the
    tags are stripped and the entities are decoded; the none mode keeps
    the same text; the scan pieces join back to the code exactly."""

    def test_the_roundtrip_on_every_language(self):
        for lang_word, code in ROUNDTRIP_INPUTS:
            canonical = sieve_notes._HIGHLIGHT_CANONICAL[lang_word]
            fence = "```%s\n%s\n```\n" % (lang_word, code)
            none_body = render_html_body(fence)
            stats = {"blocks": 0, "languages": {}, "plain": 0}
            syn_body = render_html_body(fence, highlight="syntax",
                                        highlight_stats=stats)
            self.assertEqual(stats["blocks"], 1, lang_word)
            none_codes = code_bodies(none_body)
            syn_codes = code_bodies(syn_body)
            self.assertEqual(len(none_codes), 1, lang_word)
            self.assertEqual(len(syn_codes), 1, lang_word)
            # the same text under the spans (the byte identity)
            self.assertEqual(strip_tags(syn_codes[0]),
                             strip_tags(none_codes[0]), lang_word)
            # the decoded text is the original code (the trailing
            # newline rides the same convention as the plain body)
            self.assertEqual(unescape_of(syn_codes[0]), code + "\n",
                             lang_word)
            # the scan pieces join back to the code exactly
            pieces = sieve_notes._highlight_tokenize(code, canonical)
            self.assertEqual("".join(p for _, p in pieces), code)
            # every wrapped token carries one of the fixed classes
            for kind, _piece in pieces:
                if kind is not None:
                    self.assertIn(kind, ("k", "s", "c", "n"))

    def test_the_pieces_carry_the_expected_kinds(self):
        # one span per design value (the classes the request names)
        for lang_word, code, _expected in DESIGN_VALUES:
            canonical = sieve_notes._HIGHLIGHT_CANONICAL[lang_word]
            pieces = sieve_notes._highlight_tokenize(code, canonical)
            wrapped = [(kind, piece) for kind, piece in pieces
                       if kind is not None]
            self.assertTrue(wrapped, (lang_word, code))

    def test_the_none_mode_keeps_the_page_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"hl.md": HL_MD,
                                             "chain.md": CHAIN_MD})
            out = Path(td) / "o"
            data = export_html(str(v), "hl.md", str(out))
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(hashlib.sha256(
                (out / "hl.html").read_bytes()).hexdigest(),
                GOLDEN_HL_NONE_HTML_SHA)
            site = Path(td) / "s"
            data = export_vault(str(v), str(site))
            self.assertEqual(data["manifest_sha256"],
                             GOLDEN_HL_NONE_SITE_MANIFEST_SHA)
            slides = Path(td) / "sl"
            data = export_slides(str(v), "hl.md", str(slides))
            self.assertEqual(hashlib.sha256(
                (slides / "hl.slides.html").read_bytes()).hexdigest(),
                GOLDEN_HL_NONE_SLIDES_SHA)
            book = Path(td) / "b.epub"
            data = export_epub(str(v), str(book))
            self.assertEqual(hashlib.sha256(book.read_bytes()).hexdigest(),
                GOLDEN_HL_NONE_EPUB_SHA)
            # the theme chain (the override, the footnote rule and the
            # fold rule ride the same bytes as 0.20.0 in the none mode)
            out2 = Path(td) / "o2"
            data = export_html(str(v), "chain.md", str(out2), theme="dark",
                               footnotes="render")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(hashlib.sha256(
                (out2 / "chain.html").read_bytes()).hexdigest(),
                GOLDEN_CHAIN_DARK_HTML_SHA)
            slides2 = Path(td) / "sl2"
            data = export_slides(str(v), "chain.md", str(slides2),
                                 theme="print", footnotes="render")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(hashlib.sha256(
                (slides2 / "chain.slides.html").read_bytes()).hexdigest(),
                GOLDEN_CHAIN_PRINT_SLIDES_SHA)

    def test_the_style_strings_ride_the_themes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"hl.md": HL_MD})
            for theme in ("default", "dark", "print"):
                out = Path(td) / ("o-" + theme)
                data = export_html(str(v), "hl.md", str(out), theme=theme,
                                   highlight="syntax")
                self.assertEqual(data["exit_code"], 0)
                style = html_style(
                    (out / "hl.html").read_text(encoding="utf-8"))
                self.assertEqual(style, sieve_notes._HTML_STYLE
                                 + sieve_notes._THEME_OVERRIDES[theme]
                                 + sieve_notes._HIGHLIGHT_CSS[theme])
            # the slides carry the colors between the override and the
            # slide rules
            slides = Path(td) / "sl"
            data = export_slides(str(v), "hl.md", str(slides),
                                 theme="print", highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            style = html_style(
                (slides / "hl.slides.html").read_text(encoding="utf-8"))
            self.assertEqual(
                style, sieve_notes._HTML_STYLE
                + sieve_notes._THEME_OVERRIDES_SLIDES["print"]
                + sieve_notes._HIGHLIGHT_CSS["print"]
                + sieve_notes._SLIDES_EXTRA)
            # the book stylesheet carries the default colors
            book = Path(td) / "b.epub"
            data = export_epub(str(v), str(book), highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            with zipfile.ZipFile(book) as zf:
                css = zf.read("OEBPS/style.css").decode("utf-8")
            self.assertEqual(css, sieve_notes._HTML_STYLE
                             + sieve_notes._HIGHLIGHT_CSS["default"])

    def test_the_invalid_value_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"hl.md": HL_MD})
            self.assertEqual(
                export_html(str(v), "hl.md", str(Path(td) / "o"),
                            highlight="bogus"),
                {"notes_version": 1, "command": "export-html",
                 "error": "invalid_arguments", "exit_code": 2})
            self.assertEqual(
                export_vault(str(v), str(Path(td) / "s"),
                             highlight="bogus"),
                {"notes_version": 1, "command": "export-site",
                 "error": "invalid_arguments", "exit_code": 2})
            self.assertEqual(
                export_epub(str(v), str(Path(td) / "b.epub"),
                            highlight="bogus"),
                {"notes_version": 1, "command": "export-epub",
                 "error": "invalid_arguments", "exit_code": 2})
            self.assertEqual(
                export_slides(str(v), "hl.md", str(Path(td) / "sl"),
                              highlight="bogus"),
                {"notes_version": 1, "command": "export-slides",
                 "error": "invalid_arguments", "exit_code": 2})
            proc = subprocess.run(
                [sys.executable, "-m", "sieve_notes", "export-html",
                 str(v), "hl.md", "--out", str(Path(td) / "o2"),
                 "--highlight", "bogus", "--format", "json"],
                capture_output=True, text=True, cwd=str(REPO))
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["error"],
                             "invalid_arguments")

    def test_the_exports_answer_the_same_bytes_twice(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"hl.md": HL_MD})
            one = Path(td) / "one"
            two = Path(td) / "two"
            first = export_vault(str(v), str(one), highlight="syntax")
            second = export_vault(str(v), str(two), highlight="syntax")
            self.assertEqual(first["manifest_sha256"],
                             second["manifest_sha256"])
            for rel in first["files"]:
                self.assertEqual((one / rel).read_bytes(),
                                 (two / rel).read_bytes())
            book_one = Path(td) / "one.epub"
            book_two = Path(td) / "two.epub"
            data = export_epub(str(v), str(book_one), highlight="syntax")
            first_sha = data["sha256"]
            data = export_epub(str(v), str(book_two), highlight="syntax")
            self.assertEqual(first_sha, data["sha256"])

    def test_the_book_passes_epubcheck(self):
        try:
            from epubcheck import EpubCheck
        except ImportError:
            self.skipTest("epubcheck is not available")
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {
                "a.md": ("# 章\n\n本文 **太** `c`。\n\n```python\n"
                         'x = "a" # c\n```\n')})
            book = Path(td) / "b.epub"
            data = export_epub(str(v), str(book), highlight="syntax")
            self.assertEqual(data["exit_code"], 0)
            result = EpubCheck(str(book))
            self.assertTrue(result.valid, result.messages)


class TestByteStabilityAndObservation(unittest.TestCase):
    """The notes without the new behavior keep the published bytes and
    the observation keeps its values."""

    def test_the_plain_outputs_keep_the_published_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"index.md": PLAIN_INDEX,
                                             "ch1.md": PLAIN_CH1})
            out = Path(td) / "o"
            data = export_html(str(v), "index.md", str(out))
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(hashlib.sha256(
                (out / "index.html").read_bytes()).hexdigest(),
                GOLDEN_PLAIN_HTML_SHA)
            site = Path(td) / "s"
            data = export_vault(str(v), str(site))
            self.assertEqual(data["manifest_sha256"],
                             GOLDEN_PLAIN_SITE_MANIFEST_SHA)
            slides = Path(td) / "sl"
            data = export_slides(str(v), "index.md", str(slides))
            self.assertEqual(hashlib.sha256(
                (slides / "index.slides.html").read_bytes()).hexdigest(),
                GOLDEN_PLAIN_SLIDES_SHA)
            book = Path(td) / "b.epub"
            data = export_epub(str(v), str(book))
            self.assertEqual(hashlib.sha256(book.read_bytes()).hexdigest(),
                GOLDEN_PLAIN_EPUB_SHA)

    def test_the_observation_side_keeps_the_values(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"index.md": NOTE_INDEX,
                                             "ch1.md": NOTE_CH1})
            self.assertEqual(json_sha(index_vault(str(v))),
                             GOLDEN_OBS_INDEX_SHA)
            self.assertEqual(json_sha(diagnose_vault(str(v))),
                             GOLDEN_OBS_DIAGNOSE_SHA)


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

    def test_the_wheel_ships_the_0210_surface(self):
        out = Path(self.tmp.name) / "unpack"
        out.mkdir(exist_ok=True)
        with zipfile.ZipFile(self.wheel) as zf:
            zf.extractall(out)
        dist_info = list(out.glob("sieve_notes-0.33.0.dist-info"))
        self.assertEqual(len(dist_info), 1)
        sys.path.insert(0, str(out))
        try:
            import importlib
            sys.modules.pop("sieve_notes", None)
            sys.modules.pop("sieve_notes_data", None)
            importlib.invalidate_caches()
            shipped = importlib.import_module("sieve_notes")
            self.assertEqual(shipped.__version__, "0.33.0")
            self.assertEqual(shipped.EXPORT_HIGHLIGHT, ("none", "syntax"))
            self.assertEqual(
                shipped.HIGHLIGHT_LANGUAGES,
                {"python": ("py",), "json": (), "javascript": ("js",),
                 "shell": ("sh", "bash", "zsh"), "yaml": ("yml",),
                 "css": (), "typescript": ("ts",), "sql": (),
                 "html": ("xml", "svg"), "toml": (),
                 "rust": ("rs",), "go": (), "java": (), "c": ("h",)})
            # the fence language reads the first word, case-insensitive
            self.assertEqual(
                shipped._highlight_fence_language("```Python\n"),
                "python")
            self.assertEqual(
                shipped._highlight_fence_language("```js title=x\n"),
                "javascript")
            self.assertIsNone(
                shipped._highlight_fence_language("```ruby\n"))
            self.assertIsNone(shipped._highlight_fence_language("```\n"))
            # the design values on the shipped module
            self.assertEqual(
                shipped._highlight_render('x = "a" # c', "python"),
                'x = <span class="tok-s">&quot;a&quot;</span> '
                '<span class="tok-c"># c</span>\n')
            self.assertEqual(
                shipped.render_html_body(
                    "<https://example.org> 先頭の山括弧 **太** `c`"),
                '<p><a href="https://example.org">https://example.org</a>'
                " 先頭の山括弧 <strong>太</strong> <code>c</code></p>\n")
            self.assertEqual(
                shipped.render_html_body("<div>生</div>"),
                "<p>&lt;div&gt;生&lt;/div&gt;</p>\n")
            # the CLI rides the option
            def in_wheel_cli(args):
                return subprocess.run(
                    [sys.executable, "-c",
                     "import sys; sys.path.insert(0, r'%s');"
                     " import sieve_notes; sys.exit(sieve_notes.main())"
                     % out] + list(args),
                    capture_output=True, text=True)

            with tempfile.TemporaryDirectory() as td:
                v = write_vault(Path(td) / "v", {"hl.md": HL_MD})
                proc = in_wheel_cli(
                    ["export-html", str(v), "hl.md", "--out",
                     str(Path(td) / "o"), "--highlight", "syntax",
                     "--format", "json"])
                self.assertEqual(proc.returncode, 0, proc.stderr)
                data = json.loads(proc.stdout)
                self.assertEqual(data["highlight"]["blocks"], 7)
                self.assertEqual(data["highlight"]["plain"], 1)
                doc = (Path(td) / "o" / "hl.html").read_text(
                    encoding="utf-8")
                self.assertIn(".tok-k{color:#cf222e}", doc)
                proc = in_wheel_cli(
                    ["export-html", str(v), "hl.md", "--out",
                     str(Path(td) / "o2"), "--highlight", "bogus",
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
