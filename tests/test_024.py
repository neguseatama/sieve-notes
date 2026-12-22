"""Tests for Sieve Notes 0.26.2: the nine rendering fixes (the link and
image title, the list splitting and the start attribute, the Setext
headings, the closing `#` of a heading, the nested blockquotes, the
escaped pipe of a table cell, the backslash escapes, the size of an
image embed, the indented code blocks), the byte stability of the notes
without the new syntax, and the release artifacts that ship them.

Conventions:
    - Expected paths are built with as_posix() (OS independent).
    - No test measures time and compares it.
"""

import hashlib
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
                         export_vault, render_html_body)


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

# the byte-stability fixture: none of the nine syntaxes rides it (the
# same files the v0.23.0 tree rendered for the golden hashes below)
VA3 = {
    "notes/main.md": (
        "# 企画\n"
        "\n"
        "本文の行です。\n"
        "\n"
        "- 項目一\n"
        "- 項目二\n"
        "  - 入れ子\n"
        "\n"
        "段落の行。\n"
        "\n"
        "1. 一番\n"
        "2. 二番\n"
        "\n"
        "> 引用の行\n"
        "\n"
        "> [!note] 呼び名\n"
        "> 中身の行\n"
        "\n"
        "| 列甲 | 列乙 |\n"
        "| --- | :---: |\n"
        "| 値一 | 値二 |\n"
        "\n"
        "```python\n"
        "x = \"a\"  # c\n"
        "```\n"
        "\n"
        "数式 $x^2$ とブロック:\n"
        "\n"
        "$$\ny = x + 1\n$$\n"
        "\n"
        "[[ch1]] と [文](https://example.com) と ![絵](figures/c.png)\n"
        "\n"
        "![[figures/c.png]]\n"
    ),
    "ch1.md": "# 章\n\n章の本文。\n",
    "figures/c.png": PNG_BYTES,
}

# the published 0.23.0 bytes of the fixture (measured on the pristine
# v0.23.0 tree before the 0.24.0 edit; the notes without the nine
# syntaxes keep them)
GOLDEN_VA3_HTML_SHA = \
    "3ea1763dcb104e3f662b5117f01093f1ed6c11ca1db0df94c2c8b0a37f5f0e99"
GOLDEN_VA3_SITE_PAGE_SHA = \
    "ac179adea4af28d7f6a6c8b0667a9f75cca606a9f4a91f42541b6d54cb63cf7f"
GOLDEN_VA3_SLIDES_SHA = \
    "aabda0709ea05021de58bc58fc010466ed19db50c69f0c3f2b093110abddad60"
GOLDEN_VA3_EPUB_CHAPTER_SHA = \
    "8c51328181cf74adad52f2b9ee2f01dbc07243ae34f565d82debbfc312d50d16"
GOLDEN_VA3_EPUB_OPF_SHA = \
    "9465b0224accb88c2849368839eb6e21915ac76f0dcb562b3f94dfaef88a6ddf"


def write_vault(root, files):
    """Write the fixture vault (`figures/c.png` rides as binary)."""
    root.mkdir(parents=True, exist_ok=True)
    for rel, data in files.items():
        p = root.joinpath(*rel.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            p.write_bytes(data)
        else:
            p.write_text(data, encoding="utf-8")
    return root


class TestLinkAndImageTitle(unittest.TestCase):
    """1: the title of a markdown link and image rides the `title`
    attribute; the `<...>` form of the destination keeps the target
    without the angle brackets (0.24.1 takes the URL form)."""

    def test_link_title_forms(self):
        cases = [
            ('[link](https://example.org "ti tle")',
             '<p><a href="https://example.org" title="ti tle">link</a></p>'),
            ("[l](https://example.org 'ti tle')",
             '<p><a href="https://example.org" title="ti tle">l</a></p>'),
            ("[l](https://example.org (ti tle))",
             '<p><a href="https://example.org" title="ti tle">l</a></p>'),
            ('[l](https://example.org "")',
             '<p><a href="https://example.org" title="">l</a></p>'),
        ]
        for src, want in cases:
            self.assertEqual(render_html_body(src), want + "\n", src)

    def test_link_destination_angle_form(self):
        self.assertEqual(
            render_html_body("[x](<a b.md>)"),
            '<p><a href="a%20b.md">x</a></p>\n')
        self.assertEqual(
            render_html_body('[x](<a b.md> "t")'),
            '<p><a href="a%20b.md" title="t">x</a></p>\n')

    def test_link_without_title_keeps_the_written_target(self):
        self.assertEqual(
            render_html_body("[x](https://example.org/a(b))"),
            '<p><a href="https://example.org/a(b)">x</a></p>\n')
        self.assertEqual(
            render_html_body("[x](a b \"t\")"),
            '<p><a href="a%20b%20%22t%22">x</a></p>\n')

    def test_image_title(self):
        self.assertEqual(
            render_html_body('![alt](figures/c.png "title")'),
            '<p><img src="figures/c.png" alt="alt" title="title"></p>\n')

    def test_image_title_after_the_sizes(self):
        self.assertEqual(
            render_html_body('![alt|300](figures/c.png "title")'),
            '<p><img src="figures/c.png" alt="alt" width="300" '
            'title="title"></p>\n')

    def test_refused_destination_keeps_the_text(self):
        self.assertEqual(
            render_html_body('[x](javascript:alert(1) "t")'),
            "<p>x</p>\n")


class TestListSplitAndStart(unittest.TestCase):
    """2: a change of the marker kind opens a new list, the first
    number rides `start` (no attribute at 1), and `*` / `+` are bullet
    markers."""

    def test_the_request_input_splits_into_three_lists(self):
        src = ("1) one\n2) two\n\n3. start three\n4. four\n\n"
               "- a\n  - nested\n- b")
        self.assertEqual(render_html_body(src), (
            "<ol>\n<li>one</li>\n<li>two</li>\n</ol>\n"
            '<ol start="3">\n<li>start three</li>\n<li>four</li>\n</ol>\n'
            "<ul>\n<li>a\n<ul>\n<li>nested</li>\n</ul>\n</li>\n"
            "<li>b</li>\n</ul>\n"))

    def test_start_one_takes_no_attribute(self):
        self.assertEqual(render_html_body("1. one\n2. two"),
                         "<ol>\n<li>one</li>\n<li>two</li>\n</ol>\n")

    def test_star_and_plus_are_bullets(self):
        self.assertEqual(render_html_body("* a\n* b"),
                         "<ul>\n<li>a</li>\n<li>b</li>\n</ul>\n")
        self.assertEqual(render_html_body("+ a\n+ b"),
                         "<ul>\n<li>a</li>\n<li>b</li>\n</ul>\n")

    def test_emphasis_at_line_start_is_no_bullet(self):
        self.assertEqual(render_html_body("*em* text"),
                         "<p><em>em</em> text</p>\n")
        self.assertEqual(render_html_body("**bold** text"),
                         "<p><strong>bold</strong> text</p>\n")

    def test_kind_change_without_blank_splits(self):
        self.assertEqual(render_html_body("- a\n1. b"),
                         "<ul>\n<li>a</li>\n</ul>\n"
                         "<ol>\n<li>b</li>\n</ol>\n")

    def test_nested_kind_change_stays_inside_the_parent_item(self):
        self.assertEqual(
            render_html_body("- a\n  1. n1\n  * b"),
            "<ul>\n<li>a\n<ol>\n<li>n1</li>\n</ol>\n"
            "<ul>\n<li>b</li>\n</ul>\n</li>\n</ul>\n")

    def test_task_items_keep_their_form(self):
        self.assertEqual(
            render_html_body("* [ ] todo\n* [x] done"),
            '<ul>\n<li class="task" data-done="false">'
            '<input type="checkbox" disabled> todo</li>\n'
            '<li class="task" data-done="true">'
            '<input type="checkbox" disabled checked> done</li>\n</ul>\n')


class TestSetextHeadings(unittest.TestCase):
    """3: the underline of the paragraph right above turns the whole
    paragraph into the heading; a `---` after a blank stays a rule."""

    def test_level_one_and_two(self):
        self.assertEqual(render_html_body("Setext\n======"),
                         '<h1 id="Setext">Setext</h1>\n')
        self.assertEqual(render_html_body("text\n-----"),
                         '<h2 id="text">text</h2>\n')

    def test_multi_line_paragraph_joins_with_one_blank(self):
        self.assertEqual(
            render_html_body("line one\nline two\n====="),
            '<h1 id="line-one-line-two">line one line two</h1>\n')

    def test_rule_after_blank_stays_a_rule(self):
        self.assertEqual(render_html_body("text\n\n---"),
                         "<p>text</p>\n<hr>\n")
        self.assertEqual(render_html_body("text\n\n====="),
                         "<p>text</p>\n<p><mark></mark>=</p>\n")

    def test_frontmatter_stays_frontmatter(self):
        self.assertEqual(
            render_html_body("---\ntitle: x\n---\n\nSetext\n======"),
            '<h1 id="Setext">Setext</h1>\n')

    def test_setext_heading_of_a_marked_paragraph(self):
        self.assertEqual(
            render_html_body("見出し **太字**\n======"),
            '<h1 id="見出し-太字">見出し <strong>太字</strong></h1>\n')

    def test_the_star_rule_stays_a_rule(self):
        self.assertEqual(render_html_body("text\n***"),
                         "<p>text</p>\n<hr>\n")


class TestHeadingTailHash(unittest.TestCase):
    """4: the closing `#` run of a heading goes away when a blank sits
    right before it; `## C#` keeps its `C#`."""

    def test_closing_run_goes_away(self):
        self.assertEqual(render_html_body("## Trailing ##"),
                         '<h2 id="Trailing">Trailing</h2>\n')
        self.assertEqual(render_html_body("## Trailing ####"),
                         '<h2 id="Trailing">Trailing</h2>\n')

    def test_hash_without_a_blank_stays(self):
        self.assertEqual(render_html_body("## C#"),
                         '<h2 id="C#">C#</h2>\n')
        self.assertEqual(render_html_body("## Trailing#"),
                         '<h2 id="Trailing#">Trailing#</h2>\n')

    def test_the_fragment_matches_the_display_text(self):
        data = export_vault(str(_vault_of({
            "a.md": "## Trailing ##\n\n中身。\n",
            "b.md": "から [[a#Trailing]] へ\n",
        })), str(Path(_TMP) / "site"), on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (Path(_TMP) / "site" / "b.html").read_text(encoding="utf-8")
        self.assertIn('href="a.html#Trailing"', page)


class TestNestedQuotes(unittest.TestCase):
    """5: a run of `>` lines that carry a second `>` renders as a
    nested blockquote, inside quotes and inside callouts alike."""

    def test_the_request_input_nests(self):
        self.assertEqual(
            render_html_body("> q1\n> > q2"),
            "<blockquote>\n<p>q1</p>\n<blockquote>\n<p>q2</p>\n"
            "</blockquote>\n</blockquote>\n")

    def test_deep_nesting(self):
        self.assertEqual(
            render_html_body("> a\n> > b\n> > > c"),
            "<blockquote>\n<p>a</p>\n<blockquote>\n<p>b</p>\n"
            "<blockquote>\n<p>c</p>\n</blockquote>\n</blockquote>\n"
            "</blockquote>\n")

    def test_flat_lines_around_the_nested_run(self):
        self.assertEqual(
            render_html_body("> > a\n> mid\n> > b"),
            "<blockquote>\n<blockquote>\n<p>a</p>\n</blockquote>\n"
            "<p>mid</p>\n<blockquote>\n<p>b</p>\n</blockquote>\n"
            "</blockquote>\n")

    def test_nested_quote_inside_a_callout(self):
        self.assertEqual(
            render_html_body("> [!note] Title\n> body\n> > inner"),
            '<div class="callout" data-type="note">\n'
            '<p class="callout-title">Title</p>\n<p>body</p>\n'
            "<blockquote>\n<p>inner</p>\n</blockquote>\n</div>\n")

    def test_plain_quotes_keep_the_bytes(self):
        self.assertEqual(
            render_html_body("> line one\n> line two"),
            "<blockquote>\n<p>line one</p>\n<p>line two</p>\n"
            "</blockquote>\n")


class TestTableEscapedPipe(unittest.TestCase):
    """6: a `\\|` does not split the cell and renders as a single `|`
    (also inside a code span); the plain pipes of a code span keep
    splitting the row."""

    def test_the_request_input_keeps_two_columns(self):
        src = "| a \\| b | c |\n| --- | --- |\n| x \\| y | z |"
        self.assertEqual(render_html_body(src), (
            "<table>\n<thead>\n<tr>\n<th>a | b</th>\n<th>c</th>\n</tr>\n"
            "</thead>\n<tbody>\n<tr>\n<td>x | y</td>\n<td>z</td>\n</tr>\n"
            "</tbody>\n</table>\n"))

    def test_escaped_pipe_inside_a_code_span(self):
        src = "| `x\\|y` | c |\n| --- | --- |\n| 1 | 2 |"
        self.assertEqual(render_html_body(src), (
            "<table>\n<thead>\n<tr>\n<th><code>x|y</code></th>\n"
            "<th>c</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>1</td>\n"
            "<td>2</td>\n</tr>\n</tbody>\n</table>\n"))

    def test_plain_pipe_inside_a_code_span_still_splits(self):
        src = "| `a|b` | c |\n| --- | --- |\n| 1 | 2 |"
        self.assertEqual(render_html_body(src), (
            "<table>\n<thead>\n<tr>\n<th>`a</th>\n<th>b`</th>\n"
            "<th>c</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>1</td>\n"
            "<td>2</td>\n</tr>\n</tbody>\n</table>\n"))

    def test_double_backslash_still_splits(self):
        src = "| a \\\\| b | c |\n| --- | --- |\n| 1 | 2 |"
        self.assertEqual(render_html_body(src), (
            "<table>\n<thead>\n<tr>\n<th>a \\</th>\n<th>b</th>\n"
            "<th>c</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td>1</td>\n"
            "<td>2</td>\n</tr>\n</tbody>\n</table>\n"))

    def test_rows_without_escaped_pipe_keep_the_bytes(self):
        src = "| a | b |\n| :--- | ---: |\n| 1 | 2 |"
        self.assertEqual(render_html_body(src), (
            "<table>\n<thead>\n<tr>\n"
            '<th align="left">a</th>\n<th align="right">b</th>\n'
            "</tr>\n</thead>\n<tbody>\n<tr>\n"
            '<td align="left">1</td>\n<td align="right">2</td>\n'
            "</tr>\n</tbody>\n</table>\n"))


class TestBackslashEscapes(unittest.TestCase):
    """7: a backslash before an ASCII punctuation mark keeps only the
    punctuation; before any other character it stays."""

    def test_the_request_input(self):
        self.assertEqual(render_html_body("Escape \\*no\\* \\# x"),
                         "<p>Escape *no* # x</p>\n")

    def test_every_punctuation_mark(self):
        marks = "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"
        for ch in marks:
            with self.subTest(tag="escape"):
                got = render_html_body("a \\%s b" % ch)
                self.assertEqual(got,
                                 "<p>a %s b</p>\n" % _escape_char(ch))

    def test_before_other_characters_the_backslash_stays(self):
        self.assertEqual(render_html_body("C:\\path\\file"),
                         "<p>C:\\path\\file</p>\n")
        self.assertEqual(render_html_body("a \\n b"),
                         "<p>a \\n b</p>\n")

    def test_code_span_and_math_keep_the_backslash(self):
        self.assertEqual(render_html_body("`\\*not\\*`"),
                         "<p><code>\\*not\\*</code></p>\n")
        self.assertEqual(render_html_body("$\\alpha$"),
                         '<p><code class="math">$\\alpha$</code></p>\n')

    def test_fence_body_keeps_the_backslash(self):
        self.assertEqual(
            render_html_body("```\n\\*x\n```"),
            "<pre><code>\\*x\n</code></pre>\n")

    def test_escape_blocks_the_construct_it_escaped(self):
        self.assertEqual(render_html_body("\\[x](y)"),
                         "<p>[x](y)</p>\n")
        self.assertEqual(render_html_body("\\#tag"),
                         "<p>#tag</p>\n")
        self.assertEqual(render_html_body("\\*em\\*"),
                         "<p>*em*</p>\n")

    def test_escape_inside_a_table_cell_and_a_list(self):
        self.assertEqual(
            render_html_body("| a\\*b | c |\n| --- | --- |\n| 1 | 2 |"),
            "<table>\n<thead>\n<tr>\n<th>a*b</th>\n<th>c</th>\n</tr>\n"
            "</thead>\n<tbody>\n<tr>\n<td>1</td>\n<td>2</td>\n</tr>\n"
            "</tbody>\n</table>\n")
        self.assertEqual(render_html_body("- a \\* b"),
                         "<ul>\n<li>a * b</li>\n</ul>\n")


class TestImageEmbedSize(unittest.TestCase):
    """8: a `|digits` / `|digitsxdigits` suffix of an image embed is a
    size; the path before the `|` resolves."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.vault = write_vault(
            Path(cls.tmp.name) / "v",
            {"notes/main.md": (
                "![[figures/c.png|200]]\n\n"
                "![[figures/c.png|200x100]]\n\n"
                "![[figures/c.png]]\n\n"
                "![[figures/c.png|alias]]\n\n"
                "![[missing/c.png|200]]\n"),
             "ch1.md": "# 章\n\n章の本文。\n",
             "figures/c.png": PNG_BYTES})

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _page(self):
        out = Path(self.tmp.name) / "o"
        data = export_html(str(self.vault), "notes/main.md", str(out),
                           on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        return ((out / "notes" / "main.html")
                .read_text(encoding="utf-8"))

    def test_width_and_height_ride_the_image(self):
        page = self._page()
        self.assertIn('<p><img src="../figures/c.png" alt="c.png" '
                      'width="200"></p>', page)
        self.assertIn('<p><img src="../figures/c.png" alt="c.png" '
                      'width="200" height="100"></p>', page)

    def test_without_a_size_the_bytes_stay(self):
        page = self._page()
        self.assertIn('<p><img src="../figures/c.png" alt="c.png"></p>',
                      page)

    def test_an_alias_suffix_keeps_the_0230_form(self):
        page = self._page()
        self.assertIn('<p><img src="../figures/c.png" alt="alias"></p>',
                      page)

    def test_an_unresolvable_path_stays_unresolved(self):
        page = self._page()
        self.assertIn('<span class="embed" data-state="unresolved">'
                      'missing/c.png|200</span>', page)

    def test_the_return_value_counts_stay(self):
        out = Path(self.tmp.name) / "o2"
        data = export_html(str(self.vault), "notes/main.md", str(out),
                           on_exists="overwrite")
        self.assertEqual(data["embeds"],
                         {"attached": 4, "unresolved": 1, "expanded": 0,
                          "cycle": 0, "depth_limit": 0,
                          "fragment_missing": 0})

    def test_the_site_and_the_book_take_the_same_attachments(self):
        data = export_vault(str(self.vault),
                            str(Path(self.tmp.name) / "site"),
                            on_exists="overwrite")
        self.assertEqual(data["attachments"], 1)
        book = str(Path(self.tmp.name) / "b.epub")
        data = export_epub(str(self.vault), book)
        self.assertEqual(data["exit_code"], 0, data)
        with zipfile.ZipFile(book) as zf:
            self.assertIn("OEBPS/figures/c.png", zf.namelist())


class TestIndentedCode(unittest.TestCase):
    """9: a run of lines indented with four spaces or a tab after a
    blank (or at the top) becomes `<pre><code>`; a list continuation
    keeps the old paragraph form."""

    def test_the_request_input(self):
        self.assertEqual(
            render_html_body("text\n\n    indented code"),
            "<p>text</p>\n<pre><code>indented code\n</code></pre>\n")

    def test_the_run_at_the_top_of_the_document(self):
        self.assertEqual(
            render_html_body("    indented code\n    line two"),
            "<pre><code>indented code\nline two\n</code></pre>\n")

    def test_internal_blanks_join_the_run(self):
        self.assertEqual(
            render_html_body("    line one\n\n    line two"),
            "<pre><code>line one\n\nline two\n</code></pre>\n")

    def test_tab_indented(self):
        self.assertEqual(
            render_html_body("\tindented tab"),
            "<pre><code>indented tab\n</code></pre>\n")

    def test_extra_indent_stays(self):
        self.assertEqual(
            render_html_body("\n      deep line"),
            "<pre><code>  deep line\n</code></pre>\n")

    def test_a_paragraph_continuation_stays_a_paragraph(self):
        self.assertEqual(
            render_html_body("text\n    continued"),
            "<p>text continued</p>\n")

    def test_trailing_blanks_do_not_join(self):
        self.assertEqual(
            render_html_body("    code\n\n    more\n\nnext para"),
            "<pre><code>code\n\nmore\n</code></pre>\n"
            "<p>next para</p>\n")

    def test_a_list_continuation_stays_the_old_form(self):
        self.assertEqual(
            render_html_body("- a\n\n      deep indented"),
            "<ul>\n<li>a</li>\n</ul>\n<p>deep indented</p>\n")
        self.assertEqual(
            render_html_body("- a\n\n    four spaces"),
            "<ul>\n<li>a</li>\n</ul>\n<p>four spaces</p>\n")

    def test_a_list_marker_after_the_indent_stays_a_list(self):
        self.assertEqual(
            render_html_body("\n    - item"),
            "<ul>\n<li>item</li>\n</ul>\n")

    def test_the_run_stops_at_a_plain_line(self):
        self.assertEqual(
            render_html_body("    code\nplain"),
            "<pre><code>code\n</code></pre>\n<p>plain</p>\n")

    def test_indented_code_and_the_highlight_counts(self):
        stats = {"blocks": 0, "languages": {}, "plain": 0}
        body = render_html_body("```\nfenced\n```\n\n    indented",
                                highlight="syntax",
                                highlight_stats=stats)
        self.assertIn("<pre><code>fenced\n</code></pre>", body)
        self.assertIn("<pre><code>indented\n</code></pre>", body)
        self.assertEqual(stats, {"blocks": 0, "languages": {},
                                 "plain": 2})


class TestCombinations(unittest.TestCase):
    """The nine fixes together, and with the render modes that already
    exist (highlight, footnotes, math, callouts, block anchors)."""

    def test_one_note_with_several_of_the_nine(self):
        src = ("Start\n=====\n\n"
               "- a\n1. b\n\n"
               "[link](https://example.org \"t\") と `x\\|y` と "
               "\\*強調\\*\n\n"
               "    code line\n")
        body = render_html_body(src)
        self.assertEqual(body, (
            '<h1 id="Start">Start</h1>\n'
            "<ul>\n<li>a</li>\n</ul>\n"
            "<ol>\n<li>b</li>\n</ol>\n"
            '<p><a href="https://example.org" title="t">link</a> と '
            "<code>x\\|y</code> と *強調*</p>\n"
            "<pre><code>code line\n</code></pre>\n"))

    def test_setext_and_footnotes_and_math(self):
        src = ("見出し\n=====\n\n本文[^1] と $x^2$。\n\n"
               "[^1]: 注の行。\n")
        data = export_html(str(_vault_of({"a.md": src})),
                           "a.md", str(Path(_TMP) / "fn"),
                           on_exists="overwrite", footnotes="render",
                           math="mathml")
        self.assertEqual(data["exit_code"], 0, data)
        page = (Path(_TMP) / "fn" / "a.html").read_text(encoding="utf-8")
        self.assertIn('<h1 id="見出し">見出し</h1>', page)
        self.assertIn("<sup", page)
        self.assertIn("section", page)

    def test_highlight_and_the_new_code_and_escapes(self):
        stats = {"blocks": 0, "languages": {}, "plain": 0}
        body = render_html_body(
            "```python\nx = \"a\"  # c\n```\n\n    indented code\n\n"
            "\\`raw\\`", highlight="syntax", highlight_stats=stats)
        self.assertIn('<pre><code class="language-python">', body)
        self.assertIn("<pre><code>indented code\n</code></pre>", body)
        self.assertEqual(stats["blocks"], 1)
        self.assertEqual(stats["plain"], 1)

    def test_nested_quote_and_block_anchor(self):
        src = "> > 子の行 ^anc\n"
        data = export_html(str(_vault_of({"a.md": src})),
                           "a.md", str(Path(_TMP) / "anc"),
                           on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (Path(_TMP) / "anc" / "a.html").read_text(encoding="utf-8")
        self.assertIn('<blockquote id="blk-anc">', page)
        self.assertIn("<blockquote>\n<p>子の行</p>\n</blockquote>", page)

    def test_the_fences_and_the_frontmatter_stay(self):
        src = ("---\ntitle: t\n---\n\n```\n# not a heading\n| a | b |\n"
               "\\* x\n```\n\n---\n\n***\n")
        body = render_html_body(src)
        self.assertIn("<pre><code># not a heading\n| a | b |\n\\* x\n"
                      "</code></pre>", body)
        self.assertEqual(body.count("<hr>"), 2)
        self.assertNotIn("<h1", body)
        self.assertNotIn("<h2", body)

    def test_determinism_of_the_new_forms(self):
        src = ("Setext\n------\n\n- a\n1. b\n\n[t](u \"t\")\n\n"
               "    code\n")
        first = render_html_body(src)
        second = render_html_body(src)
        self.assertEqual(first, second)


class TestByteStability(unittest.TestCase):
    """The notes without the nine syntaxes keep the 0.23.0 bytes."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.vault = write_vault(Path(cls.tmp.name) / "v", VA3)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_export_html_keeps_the_0230_bytes(self):
        out = Path(self.tmp.name) / "o"
        data = export_html(str(self.vault), "notes/main.md", str(out),
                           on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (out / "notes" / "main.html").read_bytes()
        self.assertEqual(hashlib.sha256(page).hexdigest(),
                         GOLDEN_VA3_HTML_SHA)

    def test_the_site_page_keeps_the_0230_bytes(self):
        out = Path(self.tmp.name) / "site"
        data = export_vault(str(self.vault), str(out),
                            on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (out / "notes" / "main.html").read_bytes()
        self.assertEqual(hashlib.sha256(page).hexdigest(),
                         GOLDEN_VA3_SITE_PAGE_SHA)

    def test_the_slides_keep_the_0230_bytes(self):
        out = Path(self.tmp.name) / "slides"
        data = export_slides(str(self.vault), "notes/main.md", str(out),
                             on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        deck = (out / "main.slides.html").read_bytes()
        self.assertEqual(hashlib.sha256(deck).hexdigest(),
                         GOLDEN_VA3_SLIDES_SHA)

    def test_the_book_chapter_keeps_the_0230_bytes(self):
        book = str(Path(self.tmp.name) / "b.epub")
        data = export_epub(str(self.vault), book)
        self.assertEqual(data["exit_code"], 0, data)
        with zipfile.ZipFile(book) as zf:
            chapter = zf.read("OEBPS/notes/main.xhtml")
            opf = zf.read("OEBPS/content.opf")
        self.assertEqual(hashlib.sha256(chapter).hexdigest(),
                         GOLDEN_VA3_EPUB_CHAPTER_SHA)
        self.assertEqual(hashlib.sha256(opf).hexdigest(),
                         GOLDEN_VA3_EPUB_OPF_SHA)

    def test_epubcheck_passes_with_the_new_forms(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        import shutil
        if shutil.which("java") is None:
            self.skipTest("java not available")
        from epubcheck import EpubCheck
        vault = write_vault(
            Path(self.tmp.name) / "v2",
            {"a.md": ("題\n====\n\n- 項目\n1. 番号\n\n"
                      "[文](https://example.org \"題\")\n\n"
                      "    手順\n")})
        book = str(Path(self.tmp.name) / "new.epub")
        data = export_epub(str(vault), book)
        self.assertEqual(data["exit_code"], 0, data)
        check = EpubCheck(book)
        self.assertTrue(check.valid, check.messages)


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

    def test_the_wheel_ships_the_0240_surface(self):
        out = Path(self.tmp.name) / "unpack"
        out.mkdir(exist_ok=True)
        with zipfile.ZipFile(self.wheel) as zf:
            zf.extractall(out)
        dist_info = list(out.glob("sieve_notes-0.27.0.dist-info"))
        self.assertEqual(len(dist_info), 1)
        sys.path.insert(0, str(out))
        try:
            import importlib
            sys.modules.pop("sieve_notes", None)
            sys.modules.pop("sieve_notes_data", None)
            importlib.invalidate_caches()
            shipped = importlib.import_module("sieve_notes")
            self.assertEqual(shipped.__version__, "0.27.0")
            self.assertEqual(shipped._split_link_target(
                'https://example.org "ti tle"'),
                ("https://example.org", "ti tle"))
            self.assertEqual(shipped._split_link_target("<a b.md>"),
                             ("a b.md", None))
            self.assertEqual(shipped._split_table_row("a \\| b|c"),
                             ["a | b", "c"])
            self.assertEqual(shipped._setext_level("======"), 1)
            self.assertEqual(shipped._setext_level("-----"), 2)
            self.assertEqual(shipped._setext_level("***"), None)
            self.assertEqual(shipped._strip_heading_tail_hash("C#"),
                             "C#")
            self.assertEqual(
                shipped._strip_heading_tail_hash("Trailing ##"),
                "Trailing")

            def in_wheel_cli(args):
                return subprocess.run(
                    [sys.executable, "-c",
                     "import sys; sys.path.insert(0, r'%s');"
                     " import sieve_notes; sys.exit(sieve_notes.main())"
                     % out] + list(args),
                    capture_output=True, text=True)

            with tempfile.TemporaryDirectory() as td:
                v = write_vault(
                    Path(td) / "v",
                    {"notes/main.md": (
                        "題\n====\n\n1) 一\n2) 二\n\n3. 三\n\n"
                        "[文](https://example.org \"題\")\n\n"
                        "![[figures/c.png|200]]\n\n"
                        "    手順の行\n"),
                     "figures/c.png": PNG_BYTES})
                out_dir = Path(td) / "o"
                proc = in_wheel_cli(
                    ["export-html", str(v), "notes/main.md", "--out",
                     str(out_dir), "--on-exists", "overwrite",
                     "--format", "json"])
                self.assertEqual(proc.returncode, 0, proc.stderr)
                page = (out_dir / "notes" / "main.html").read_text(
                    encoding="utf-8")
                self.assertIn('<h1 id="題">題</h1>', page)
                self.assertIn("<ol>\n<li>一</li>\n<li>二</li>\n</ol>", page)
                self.assertIn('<ol start="3">', page)
                self.assertIn('title="題"', page)
                self.assertIn('width="200"', page)
                self.assertIn("<pre><code>手順の行\n</code></pre>", page)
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
        self.assertTrue((sdist_root / "docs" / "formats.md").is_file())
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


_TMP = tempfile.mkdtemp(prefix="notes0240-")


def _vault_of(files):
    """Write a small fixture vault outside the repo and return its path."""
    root = Path(_TMP) / ("v%d" % len(_MADE))
    _MADE.append(root)
    return str(write_vault(root, files))


_MADE = []


def _escape_char(ch):
    """The rendered form of one escaped punctuation mark (the `"` keeps
    its bare form in the body text, like every other quote)."""
    return {"&": "&amp;", "<": "&lt;", ">": "&gt;"}.get(ch, ch)


if __name__ == "__main__":
    unittest.main()
