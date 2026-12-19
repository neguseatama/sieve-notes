"""Tests for Sieve Notes 0.26.0: the notation forms the extended
fixture set carries - the block reference display form (the export
styles and the untouched outline conversion), the shortest-path name
resolution, the attachment links, the nested heading anchor, the
alias highlight, the note embed alias, the list continuation block,
the callout default title with its inner list and code, the currency
dollars, the cell break tag, the footnote paragraphs, and the
transclusion depth limit.

Conventions:
    - The output bytes of the fixture set ride expected.json.
    - The depth limit rides the fixed constant (no timing).
"""
import importlib.util
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from sieve_notes import (convert_text, export_epub, export_html,  # noqa: E402
                         export_slides, export_vault)


def make_png():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data \
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", b"\x78\x9c\x63\x00\x01\x00\x00\x05\x00\x01\r")
            + chunk(b"IEND", b""))


def body_of(page):
    start = page.find("<body")
    start = page.find(">", start) + 1
    end = page.rfind("</body>")
    return page[start:end]


def chapter_body(book_path, stem):
    with zipfile.ZipFile(book_path) as zf:
        return body_of(zf.read("OEBPS/" + stem + ".xhtml").decode("utf-8"))


def slides_body(deck_path):
    page = deck_path.read_text(encoding="utf-8")
    start = page.find('<main class="slides">')
    end = page.rfind("</main>") + len("</main>")
    return page[start:end]


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files, attachments=None):
        root = Path(tempfile.mkdtemp(prefix="nt026-"))
        for name, body in (files or {}).items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding="utf-8")
        for name, data in (attachments or {"a.png": make_png(),
                                           "doc.pdf": b"%PDF-1.4\n%%EOF\n"}).items():
            (root / name).write_bytes(data)
        return root


class TestBlockReferenceDisplay(TempVaultTest):
    """A block reference displays `note > ^id` (a same-note one
    displays `^id`); the outline conversion keeps the written form."""

    def test_the_display_form_rides_every_style(self):
        vault = self.make_vault({
            "ノート.md": "# ノート\n\nノートの本文です。 ^abc\n",
            "probe.md": "[[ノート#^abc]] と [[#^def]]\n\n"
                        "自分の塊です。 ^def\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-h-"))
        r1 = export_html(str(vault), "probe.md", str(out),
                         on_exists="overwrite")
        self.assertEqual(r1["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn("ノート &gt; ^abc", body)
        self.assertIn("&gt; ^abc</span>", body)
        self.assertNotIn("#^abc</span>", body)

        site = Path(tempfile.mkdtemp(prefix="nt026-s-"))
        r2 = export_vault(str(vault), str(site), on_exists="overwrite")
        self.assertEqual(r2["exit_code"], 0)
        site_body = body_of(
            (site / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('href="ノート.html#blk-abc"', site_body)
        self.assertIn("ノート &gt; ^abc", site_body)
        self.assertIn('href="#blk-def"', site_body)
        self.assertIn("^def</a>", site_body)

        deck = Path(tempfile.mkdtemp(prefix="nt026-d-"))
        r3 = export_slides(str(vault), "probe.md", str(deck),
                           on_exists="overwrite")
        self.assertEqual(r3["exit_code"], 0)
        deck_body = slides_body(deck / "probe.slides.html")
        self.assertIn("ノート &gt; ^abc", deck_body)

        book = Path(tempfile.mkdtemp(prefix="nt026-e-")) / "book.epub"
        r4 = export_epub(str(vault), str(book), on_exists="overwrite")
        self.assertEqual(r4["exit_code"], 0)
        chap = chapter_body(book, "probe")
        self.assertIn("ノート &gt; ^abc", chap)

    def test_the_outline_conversion_keeps_the_written_form(self):
        out = convert_text("[[ノート#^abc]] と [[#^def]]\n", "outline")
        self.assertEqual(out["exit_code"], 0)
        self.assertIn("[[ノート#^abc]]", out["output_text"])
        self.assertIn("[[#^def]]", out["output_text"])
        self.assertNotIn("ノート &gt;", out["output_text"])


class TestShortestPathResolution(TempVaultTest):
    """A name-only link with several file hits resolves the note of
    the shortest vault path (a depth tie stays ambiguous)."""

    def test_a_name_only_link_picks_the_shortest_path(self):
        vault = self.make_vault({
            "灰色.md": "# 灰色\n\n直下の本文です。\n",
            "サブ/灰色.md": "# 灰色\n\nサブの本文です。\n",
            "probe.md": "[[灰色]]\n",
        })
        site = Path(tempfile.mkdtemp(prefix="nt026-sp-"))
        r = export_vault(str(vault), str(site), on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((site / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('href="灰色.html"', body)
        self.assertNotIn("ambiguous", body)

    def test_a_depth_tie_stays_ambiguous(self):
        vault = self.make_vault({
            "ゾ下/同色.md": "# 同色\n\n一つ目です。\n",
            "ゾ下2/同色.md": "# 同色\n\n二つ目です。\n",
            "probe.md": "[[同色]]\n",
        })
        site = Path(tempfile.mkdtemp(prefix="nt026-sp2-"))
        r = export_vault(str(vault), str(site), on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((site / "probe.html").read_text(encoding="utf-8"))
        self.assertIn("ambiguous", body)


class TestAttachmentLinks(TempVaultTest):
    """A link to an attachment rides the copied file (site), and the
    single-note export keeps its outside form."""

    def test_the_site_link_points_at_the_copied_file(self):
        vault = self.make_vault({
            "probe.md": "[[doc.pdf]] と [[a.png]]\n",
        })
        site = Path(tempfile.mkdtemp(prefix="nt026-att-"))
        r = export_vault(str(vault), str(site), on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((site / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('href="doc.pdf"', body)
        self.assertIn('href="a.png"', body)
        self.assertTrue((site / "doc.pdf").is_file())
        self.assertTrue((site / "a.png").is_file())

    def test_the_single_note_export_rides_the_file(self):
        vault = self.make_vault({
            "probe.md": "[[doc.pdf]]\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-att2-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('<a class="wikilink" href="doc.pdf">', body)


class TestNestedHeadingAnchor(TempVaultTest):
    """A nested heading fragment anchors the last heading of the
    chain."""

    def test_the_anchor_names_the_last_heading(self):
        vault = self.make_vault({
            "構造.md": "# 構造\n\n## 大見出し\n\n構造の本文です。\n\n"
                       "### 小見出し\n\n小見出しの本文です。\n",
            "probe.md": "[[構造#大見出し#小見出し]]\n",
        })
        site = Path(tempfile.mkdtemp(prefix="nt026-ha-"))
        r = export_vault(str(vault), str(site), on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((site / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('href="構造.html#小見出し"', body)
        self.assertIn("構造 &gt; 大見出し &gt; 小見出し", body)


class TestAliasHighlight(TempVaultTest):
    """A written alias carries its `==…==` pairs as `<mark>`."""

    def test_the_alias_highlight_renders(self):
        vault = self.make_vault({
            "ノート.md": "# ノート\n\nノートの本文です。\n",
            "probe.md": "[[ノート|==ハイライト==の表示名]]\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-ah-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn("<mark>ハイライト</mark>の表示名", body)


class TestNoteEmbedAlias(TempVaultTest):
    """A note embed with an alias transcludes the target (the alias
    rides away)."""

    def test_the_embed_with_an_alias_transcludes(self):
        vault = self.make_vault({
            "ノート.md": "# ノート\n\nノートの本文です。 ^abc\n",
            "probe.md": "![[ノート|別名です]]\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-ea-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('<div class="embed-note">', body)
        self.assertIn("ノートの本文です。", body)
        self.assertNotIn("別名です", body)


class TestListContinuationBlock(TempVaultTest):
    """The indented block after a blank line rides its list item (a
    paragraph, a fenced code block, or a quote)."""

    def test_a_paragraph_rides_the_item(self):
        vault = self.make_vault({"probe.md": "- 外側です。\n\n  続きの段落です。\n"})
        out = Path(tempfile.mkdtemp(prefix="nt026-lc-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn("<li>外側です。\n<p>続きの段落です。</p>\n</li>", body)
        self.assertNotIn("</ul>\n<p>続きの段落です。</p>", body)

    def test_a_code_block_rides_the_item(self):
        vault = self.make_vault(
            {"probe.md": "- 項目です。\n\n  ```\n  項目の中のコードです。\n  ```\n"})
        out = Path(tempfile.mkdtemp(prefix="nt026-lc2-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn("<li>項目です。\n<pre><code>項目の中のコードです。\n"
                      "</code></pre>\n</li>", body)

    def test_a_quote_rides_the_item(self):
        vault = self.make_vault(
            {"probe.md": "- 項目です。\n\n  > 項目の中の引用です。\n"})
        out = Path(tempfile.mkdtemp(prefix="nt026-lc3-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn("<li>項目です。\n<blockquote>\n<p>項目の中の引用です。"
                      "</p>\n</blockquote>\n</li>", body)


class TestCalloutDefaults(TempVaultTest):
    """A callout without a written title names its type; the aliases
    of a type name the same title."""

    def test_the_default_title_is_the_type_name(self):
        vault = self.make_vault({
            "probe.md": "> [!note]\n> タイトルのない本文です。\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-cd-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('<div class="callout" data-type="note">', body)
        self.assertIn('<p class="callout-title">Note</p>', body)

    def test_an_alias_names_the_same_title(self):
        vault = self.make_vault({
            "probe.md": "> [!tldr]\n> 要点の本文です。\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-cd2-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('<p class="callout-title">Abstract</p>', body)

    def test_a_list_rides_the_callout(self):
        vault = self.make_vault({
            "probe.md": "> [!note] リストを含む\n> - 一つ目\n> - 二つ目\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-cl-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn("<ul>\n<li>一つ目</li>\n<li>二つ目</li>\n</ul>", body)
        self.assertNotIn("<p>- 一つ目</p>", body)

    def test_a_code_block_rides_the_callout(self):
        vault = self.make_vault({
            "probe.md": "> [!note] コードを含む\n> ```\n> コードの行です。\n"
                        "> ```\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-cc-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn("<pre><code>コードの行です。\n</code></pre>", body)


class TestCurrencyNotMath(TempVaultTest):
    """Currency dollar amounts keep the dollars as text."""

    def test_dollar_amounts_stay_text(self):
        vault = self.make_vault({
            "probe.md": "価格は $5 と $10 です。\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-cm-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn("<p>価格は $5 と $10 です。</p>", body)
        self.assertNotIn('class="math"', body)

    def test_the_inline_math_form_still_renders(self):
        vault = self.make_vault({
            "probe.md": "$E = mc^2$ です。\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-cm2-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('<code class="math">$E = mc^2$</code>', body)


class TestCellBreakTag(TempVaultTest):
    """A `<br>` inside a table cell breaks the cell text."""

    def test_the_break_tag_rides_through(self):
        vault = self.make_vault({
            "probe.md": "| 名前 | 値 |\n| --- | --- |\n| 改行 | 一行目<br>二行目 |\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-br-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn("<td>一行目<br>二行目</td>", body)
        self.assertNotIn("&lt;br&gt;", body)


class TestFootnoteParagraphs(TempVaultTest):
    """An indented block after a footnote definition rides the same
    footnote as its own paragraph."""

    def test_the_paragraphs_gather_into_the_footnote(self):
        vault = self.make_vault({
            "probe.md": "本文[^1]です。\n\n[^1]: 一段目です。\n\n"
                        "    二段目です。\n",
        })
        out = Path(tempfile.mkdtemp(prefix="nt026-fn-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('<li id="fn-1"><p>一段目です。</p><p>二段目です。</p>',
                      body)
        self.assertNotIn("<pre><code>二段目です。", body)


class TestEmbedDepthLimit(TempVaultTest):
    """An embed chain deeper than the fixed limit keeps the span
    form; the chain itself stops."""

    def test_the_chain_stops_at_the_limit(self):
        depth = __import__("sieve_notes")._EMBED_EXPAND_DEPTH
        self.assertGreaterEqual(depth, 1)
        files = {}
        note_bodies = []
        for i in range(1, depth + 3):
            files["深さ%d.md" % i] = "# 深さ%d\n\n%d 段目です。\n\n![[深さ%d]]\n" % (
                i, i, i + 1)
        files["probe.md"] = "![[深さ1]]\n"
        vault = self.make_vault(files)
        out = Path(tempfile.mkdtemp(prefix="nt026-dl-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        # depth 1..limit expand, the next one keeps the span form
        self.assertEqual(body.count('<div class="embed-note">'), depth)
        self.assertIn('<span class="embed">深さ%d' % (depth + 1), body)

    def test_the_documentation_names_the_constant(self):
        spec = importlib.util.spec_from_file_location(
            "sieve_notes_src", REPO / "sieve_notes.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertIsInstance(module._EMBED_EXPAND_DEPTH, int)
        self.assertEqual(module._EMBED_EXPAND_DEPTH, 3)


if __name__ == "__main__":
    unittest.main()
