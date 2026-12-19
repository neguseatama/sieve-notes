"""Tests for Sieve Notes 0.26.0: the block markers, the automatic
links and the foldable callouts on the four exports, the byte
stability of the notes without the notations, the unchanged
observation, and the release artifacts that ship them.

Conventions:
    - Expected paths are built with as_posix() (OS independent).
    - No test measures time and compares it.
"""

import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402
from sieve_notes import (diagnose_vault, export_epub, export_html,  # noqa: E402
                         export_slides, export_vault, index_vault)

# the request vault (5章): the plan note carries the block marker the
# links point at, a.md carries the two paragraphs and the list item
PLAN_MD = ("# 計画\n\n本文A\n\n## 進め方\n\n手順1\n\n段落 ^blk1\n")
A_MD = ("# a\n\n"
        "[[ideas/plan#^blk1]] と [[ideas/plan#^nope]] と [[ideas/plan#進め方]]\n"
        "\n段落一 ^blk2\n\n- 項目 ^blk3\n\n[[a#^blk2]]\n")

# the request autolink inputs and the fold callout inputs
AUTOLINK_MD = ("<https://example.org>\n\nhttps://example.net/a?b=1。\n\n"
               "[文](https://example.com)\n\n`https://code.example`\n\n"
               "<javascript:alert(1)>\n\nhttps://bare.example/path\n")
CALLOUT_MD = ("> [!warning]- 折りたたみ\n> 内容\n\n> [!tip]+ 開く\n> 中身\n\n"
              "> [!note] 普通\n> 本文\n")

# the protection fixture: the markers and the URLs inside the verbatim
# ranges and the mid-line carets stay as written
PROTECT_MD = ("本文\n\n```text\n[^a]: 甲 ^code\n```\n\n$$\n^math\n$$\n\n"
              "行の途中の ^ はそのまま。 `<https://in-code.example>`\n\n"
              "`https://in-span.example`\n")

# the plain fixture: none of the 0.20.0 notations (the bytes stay the
# published 0.19.1 ones)
PLAIN_INDEX = ("# 索引\n\n本文の行です。\n\n"
               "- 項目一\n- 項目二\n\n> 引用の行\n\n"
               "> [!note] ふつうのコールアウト\n> 本文の行\n\n"
               "| a | b |\n| - | - |\n| 1 | 2 |\n\n"
               "```text\nコードの行\n```\n\n"
               "$$\nx^2\n$$\n\n[[ch1]] と [文](https://example.com)\n")
PLAIN_CH1 = "# 章\n\n章の本文。\n\n## 節\n\n節の本文。\n"

# the notation fixture for the observation side (index_vault and
# diagnose_vault read the markers, the URLs and the fold marks exactly
# as 0.19.1 did)
NOTE_INDEX = ("# 親\n\n[[ch1#^st]] と <https://example.org> と\n"
              "https://example.net/a?b=1。 と [[#^st]]\n\n"
              "段落一 ^st\n\n- 項目 ^it\n\n> 引用 ^q\n\n"
              "> [!warning]- 折りたたみ\n> 内容\n\n"
              "> [!tip]+ 開く\n> 中身\n\n"
              "```text\n[^a]: 甲 ^code\n```\n\n"
              "$$\n^math\n$$\n\n行の途中の ^ はそのまま。\n")
NOTE_CH1 = "# 章\n\n章の本文 ^st\n"

# the published 0.19.1 bytes (measured on the pristine v0.19.1 tree
# before the edit)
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


def write_vault(root, files):
    root = Path(root)
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    return root


def html_body(html):
    start = html.index("<body>") + len("<body>\n")
    return html[start:html.index("</body>")].rstrip("\n")


def sha256_of(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def json_sha(value):
    return sha256_of(json.dumps(value, ensure_ascii=False, sort_keys=True))


class TestBlockMarkers(unittest.TestCase):
    """The `^ID` markers carry away and name their elements; the
    resolved block refs point at the anchors the pages carry."""

    def test_the_request_vault_answers_the_design_values(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"g2/a.md": A_MD,
                                             "ideas/plan.md": PLAN_MD})
            out = Path(td) / "o"
            data = export_vault(str(v), str(out))
            self.assertEqual(data["exit_code"], 0)
            a = html_body((out / "g2" / "a.html").read_text(
                encoding="utf-8"))
            self.assertEqual(a.split("\n"), [
                "<h1 id=\"a\">a</h1>",
                "<p><a class=\"wikilink\" "
                "href=\"../ideas/plan.html#blk-blk1\">ideas/plan &gt; ^blk1</a> と "
                "<span class=\"wikilink\" data-state=\"fragment_missing\">"
                "ideas/plan &gt; ^nope</span> と <a class=\"wikilink\" "
                "href=\"../ideas/plan.html#進め方\">ideas/plan &gt; 進め方</a></p>",
                "<p id=\"blk-blk2\">段落一</p>",
                "<ul>",
                "<li id=\"blk-blk3\">項目</li>",
                "</ul>",
                "<p><a class=\"wikilink\" href=\"a.html#blk-blk2\">"
                "a &gt; ^blk2</a></p>",
            ])
            plan = html_body((out / "ideas" / "plan.html").read_text(
                encoding="utf-8"))
            self.assertIn('<p id="blk-blk1">段落</p>', plan)
            self.assertNotIn("^blk", plan)

    def test_the_markers_render_on_every_surface(self):
        deck = ("# 枚一\n\n一の段落 ^p1\n\n- 項目 ^i1\n\n"
                "[[deck#^p1]] と [[#^i1]]\n\n---\n\n## 枚二\n\n別の枚。\n")
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"deck.md": deck})
            out = Path(td) / "o"
            data = export_html(str(v), "deck.md", str(out))
            body = html_body((out / "deck.html").read_text(
                encoding="utf-8"))
            self.assertIn('<p id="blk-p1">一の段落</p>', body)
            self.assertIn('<li id="blk-i1">項目</li>', body)
            self.assertIn('href="deck.html#blk-p1">deck &gt; ^p1</a>', body)
            self.assertIn('href="#blk-i1">^i1</a>', body)
            slides = Path(td) / "s"
            data = export_slides(str(v), "deck.md", str(slides))
            html = (slides / "deck.slides.html").read_text(
                encoding="utf-8")
            self.assertIn('<p id="blk-p1">一の段落</p>', html)
            self.assertIn('<li id="blk-i1">項目</li>', html)
            self.assertIn('href="deck.html#blk-p1"', html)
            self.assertIn('href="#blk-i1"', html)
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"deck.md": deck})
            book = Path(td) / "b.epub"
            data = export_epub(str(v), str(book))
            with zipfile.ZipFile(book) as zf:
                chap = zf.read("OEBPS/deck.xhtml").decode("utf-8")
            self.assertIn('<p id="blk-p1">一の段落</p>', chap)
            self.assertIn('<li id="blk-i1">項目</li>', chap)
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"deck.md": deck})
            site = Path(td) / "site"
            data = export_vault(str(v), str(site))
            page = html_body((site / "deck.html").read_text(
                encoding="utf-8"))
            self.assertIn('<p id="blk-p1">一の段落</p>', page)
            self.assertIn('<li id="blk-i1">項目</li>', page)

    def test_the_verbatim_ranges_and_the_mid_line_carets_stay(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"p.md": PROTECT_MD})
            out = Path(td) / "o"
            data = export_html(str(v), "p.md", str(out))
            body = html_body((out / "p.html").read_text(
                encoding="utf-8"))
            self.assertIn("[^a]: 甲 ^code", body)
            self.assertIn("^math", body)
            self.assertIn("行の途中の ^ はそのまま。", body)
            self.assertIn("<code>&lt;https://in-code.example&gt;</code>",
                          body)
            self.assertIn("<code>https://in-span.example</code>", body)
            self.assertNotIn("blk-", body)

    def test_the_duplicate_id_names_the_first(self):
        note = "# 題\n\n一つ目 ^dup\n\n二つ目 ^dup\n"
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"d.md": note})
            out = Path(td) / "o"
            data = export_html(str(v), "d.md", str(out))
            body = html_body((out / "d.html").read_text(
                encoding="utf-8"))
            self.assertIn('<p id="blk-dup">一つ目</p>', body)
            self.assertIn("<p>二つ目</p>", body)
            self.assertEqual(body.count('id="blk-dup"'), 1)

    def test_the_heading_marker_keeps_the_heading_id(self):
        note = ("# 題\n\n[[d#^sec]] へ\n\n## 見出し ^sec\n\n本文\n")
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"d.md": note})
            out = Path(td) / "o"
            data = export_html(str(v), "d.md", str(out))
            body = html_body((out / "d.html").read_text(
                encoding="utf-8"))
            self.assertIn('<h2 id="見出し">見出し</h2>', body)
            self.assertNotIn("blk-sec", body)
            self.assertNotIn("見出し ^sec", body)
            # the heading carries no blk- anchor: the link keeps the
            # 0.19.1 form (the page, no fragment) and the display text
            # stays as written
            self.assertIn('<a class="wikilink" href="d.html">d &gt; ^sec</a>',
                          body)

    def test_the_quote_marker_names_the_quote(self):
        note = "# 題\n\n> 引用の行 ^q1\n\n[[d#^q1]] へ\n"
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"d.md": note})
            out = Path(td) / "o"
            data = export_html(str(v), "d.md", str(out))
            body = html_body((out / "d.html").read_text(
                encoding="utf-8"))
            self.assertIn('<blockquote id="blk-q1">', body)
            self.assertIn('href="d.html#blk-q1"', body)
            self.assertNotIn("^q1\n", body)

    def test_the_embed_fragment_loses_its_markers(self):
        index = ("# 親\n\n![[ch1]]\n\n![[ch1#^st]]\n")
        ch1 = "# 章\n\n段落 ^st\n"
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"index.md": index,
                                             "ch1.md": ch1})
            out = Path(td) / "o"
            data = export_html(str(v), "index.md", str(out),
                               embeds="expand")
            body = html_body((out / "index.html").read_text(
                encoding="utf-8"))
            # the whole note embed loses the marker and the anchor
            # rides the embed prefix; the block fragment embed keeps
            # its 0.19.1 form (the marker was already stripped there)
            self.assertIn('<p id="embed-1-blk-st">段落</p>', body)
            self.assertIn('<div class="embed-note"><p>段落</p></div>',
                          body)
            self.assertNotIn("^st", body)


class TestAutomaticLinks(unittest.TestCase):
    """The angle and the bare URLs become links; the other schemes and
    the code and the markdown links stay as written."""

    def test_the_request_inputs_answer_the_design_values(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"g2/a.md": AUTOLINK_MD})
            out = Path(td) / "o"
            data = export_html(str(v), "g2/a.md", str(out))
            self.assertEqual(data["exit_code"], 0)
            body = html_body((out / "g2" / "a.html").read_text(
                encoding="utf-8"))
            self.assertEqual(body.split("\n"), [
                '<p><a href="https://example.org">https://example.org</a></p>',
                "<p><a href=\"https://example.net/a?b=1\">"
                "https://example.net/a?b=1</a>。</p>",
                '<p><a href="https://example.com">文</a></p>',
                "<p><code>https://code.example</code></p>",
                "<p>&lt;javascript:alert(1)&gt;</p>",
                '<p><a href="https://bare.example/path">'
                "https://bare.example/path</a></p>",
            ])

    def test_the_bare_url_leaves_the_closing_punctuation_out(self):
        note = "参考 https://a.example/x, と https://b.example/y) です。\n"
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"a.md": note})
            out = Path(td) / "o"
            data = export_html(str(v), "a.md", str(out))
            body = html_body((out / "a.html").read_text(
                encoding="utf-8"))
            self.assertIn('<a href="https://a.example/x">'
                          "https://a.example/x</a>,", body)
            self.assertIn('<a href="https://b.example/y">'
                          "https://b.example/y</a>)", body)

    def test_the_mailto_angle_and_the_escaped_href(self):
        note = "<mailto:a@b.example> と https://esc.example/?a=1&b=2\n"
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"a.md": note})
            out = Path(td) / "o"
            data = export_html(str(v), "a.md", str(out))
            body = html_body((out / "a.html").read_text(
                encoding="utf-8"))
            self.assertIn('<a href="mailto:a@b.example">'
                          "mailto:a@b.example</a>", body)
            self.assertIn('href="https://esc.example/?a=1&amp;b=2"', body)

    def test_no_link_inside_a_link_or_code(self):
        note = ("[https://in.example](https://out.example) と "
                "[壊れる](javascript:x) の中は触らない\n")
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"a.md": note})
            out = Path(td) / "o"
            data = export_html(str(v), "a.md", str(out))
            body = html_body((out / "a.html").read_text(
                encoding="utf-8"))
            self.assertEqual(body.count("<a "), 1)
            self.assertIn('<a href="https://out.example">https://in.example'
                          "</a>", body)
            self.assertIn("壊れる", body)
            self.assertNotIn('href="javascript:', body)


class TestFoldableCallouts(unittest.TestCase):
    """The fold mark turns the callout into a details element; the
    plain callouts keep the div form; the CSS rides only the fold
    notes."""

    def test_the_request_inputs_answer_the_design_values(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"g2/b.md": CALLOUT_MD})
            out = Path(td) / "o"
            data = export_html(str(v), "g2/b.md", str(out))
            self.assertEqual(data["exit_code"], 0)
            body = html_body((out / "g2" / "b.html").read_text(
                encoding="utf-8"))
            self.assertEqual(body.split("\n"), [
                '<details class="callout" data-type="warning">',
                '<summary class="callout-title">折りたたみ</summary>',
                "<p>内容</p>",
                "</details>",
                '<details class="callout" data-type="tip" open>',
                '<summary class="callout-title">開く</summary>',
                "<p>中身</p>",
                "</details>",
                '<div class="callout" data-type="note">',
                '<p class="callout-title">普通</p>',
                "<p>本文</p>",
                "</div>",
            ])

    def test_the_fold_css_rides_only_the_fold_notes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"fold.md": CALLOUT_MD,
                                             "plain.md": PLAIN_INDEX,
                                             "ch1.md": PLAIN_CH1})
            out = Path(td) / "o"
            data = export_vault(str(v), str(out))
            fold_style = (out / "fold.html").read_text(
                encoding="utf-8")
            self.assertIn("details.callout", fold_style)
            plain_style = (out / "plain.html").read_text(
                encoding="utf-8")
            self.assertNotIn("details.callout", plain_style)
            # the sitemap (no note body) carries no fold CSS either
            site = (out / "sitemap.html").read_text(encoding="utf-8")
            self.assertNotIn("details.callout", site)

    def test_the_fold_callouts_render_on_every_surface(self):
        deck = ("# 枚一\n\n> [!warning]- 折りたたみ\n> 内容\n\n"
                "---\n\n## 枚二\n\n> [!tip]+ 開く\n> 中身\n")
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"deck.md": deck})
            slides = Path(td) / "s"
            data = export_slides(str(v), "deck.md", str(slides))
            html = (slides / "deck.slides.html").read_text(
                encoding="utf-8")
            self.assertIn('<details class="callout" data-type="warning">',
                          html)
            self.assertIn('<summary class="callout-title">折りたたみ'
                          "</summary>", html)
            self.assertIn('<details class="callout" data-type="tip" open>',
                          html)
            self.assertIn("details.callout", html)
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"n.md": CALLOUT_MD})
            book = Path(td) / "b.epub"
            data = export_epub(str(v), str(book))
            with zipfile.ZipFile(book) as zf:
                css = zf.read("OEBPS/style.css").decode("utf-8")
                chap = zf.read("OEBPS/n.xhtml").decode("utf-8")
            self.assertIn("details.callout", css)
            self.assertIn('<details class="callout" data-type="warning">',
                          chap)
            self.assertIn('<details class="callout" data-type="tip"'
                          ' open="open">', chap)
            # the chapter stays well-formed XML
            ET.fromstring(chap)

    def test_the_themes_keep_the_fold_css(self):
        for theme in ("dark", "print"):
            with tempfile.TemporaryDirectory() as td:
                v = write_vault(Path(td) / "v", {"n.md": CALLOUT_MD})
                out = Path(td) / ("o-" + theme)
                data = export_html(str(v), "n.md", str(out),
                                   theme=theme)
                html = (out / "n.html").read_text(encoding="utf-8")
                self.assertIn("details.callout", html, theme)
                self.assertIn('<details class="callout" '
                              'data-type="warning">', html, theme)


class TestByteStabilityAndObservation(unittest.TestCase):
    """The notes without the notations keep the published 0.19.1
    bytes, the observation keeps its values, and the exports stay
    deterministic."""

    def test_the_plain_outputs_keep_the_0191_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"index.md": PLAIN_INDEX,
                                             "ch1.md": PLAIN_CH1})
            out = Path(td) / "o"
            data = export_html(str(v), "index.md", str(out))
            self.assertEqual(data["exit_code"], 0)
            html = (out / "index.html").read_bytes()
            self.assertEqual(hashlib.sha256(html).hexdigest(),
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

    def test_the_observation_side_keeps_the_0191_values(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"index.md": NOTE_INDEX,
                                             "ch1.md": NOTE_CH1})
            self.assertEqual(json_sha(index_vault(str(v))),
                             GOLDEN_OBS_INDEX_SHA)
            self.assertEqual(json_sha(diagnose_vault(str(v))),
                             GOLDEN_OBS_DIAGNOSE_SHA)

    def test_the_exports_answer_the_same_bytes_twice(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"index.md": NOTE_INDEX,
                                             "ch1.md": NOTE_CH1})
            first = Path(td) / "one"
            second = Path(td) / "two"
            export_html(str(v), "index.md", str(first))
            export_html(str(v), "index.md", str(second))
            self.assertEqual(
                (first / "index.html").read_bytes(),
                (second / "index.html").read_bytes())
            site_one = Path(td) / "s1"
            site_two = Path(td) / "s2"
            one = export_vault(str(v), str(site_one))["manifest_sha256"]
            two = export_vault(str(v), str(site_two))["manifest_sha256"]
            self.assertEqual(one, two)


class TestReleaseArtifacts(unittest.TestCase):
    """The wheel ships the 0.26.0 surface and the CHANGELOG names the
    documents and the words the release carries."""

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
        # the sdist leg needs the declared build backend importable;
        # the 3.12 environments no longer preinstall it, so the test
        # installs it the way CI installs its tooling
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

    def test_the_wheel_ships_the_0200_surface(self):
        out = Path(self.tmp.name) / "unpack"
        out.mkdir(exist_ok=True)
        with zipfile.ZipFile(self.wheel) as zf:
            zf.extractall(out)
        dist_info = list(out.glob("sieve_notes-0.26.0.dist-info"))
        self.assertEqual(len(dist_info), 1)
        sys.path.insert(0, str(out))
        try:
            import importlib
            sys.modules.pop("sieve_notes", None)
            sys.modules.pop("sieve_notes_data", None)
            importlib.invalidate_caches()
            shipped = importlib.import_module("sieve_notes")
            self.assertEqual(shipped.__version__, "0.26.0")
            self.assertEqual(shipped.EXPORT_FOOTNOTES, ("raw", "render"))
            # the block marker pass and the anchors
            text, markers, anchors = shipped._block_marker_strip(
                "段落一 ^blk2\n\n- 項目 ^blk3\n")
            self.assertEqual(text, "段落一\n\n- 項目")
            self.assertEqual(markers, {1: "blk2", 3: "blk3"})
            self.assertEqual(anchors, {"blk2": True, "blk3": True})
            # the automatic links
            self.assertEqual(
                shipped._html_inline("<https://example.org>"),
                '<a href="https://example.org">https://example.org</a>')
            self.assertEqual(
                shipped._html_inline("<javascript:alert(1)>"),
                "&lt;javascript:alert(1)&gt;")
            # the foldable callout
            rendered = shipped._html_render_callout(
                {"lines": ["> [!warning]- 折りたたみ", "> 内容"],
                 "type": "callout", "folded": True}, set())
            self.assertEqual(rendered[0],
                             '<details class="callout" '
                             'data-type="warning">')
            self.assertEqual(rendered[1],
                             '<summary class="callout-title">折りたたみ'
                             "</summary>")
            self.assertEqual(shipped._CALLOUT_FOLD_CSS.startswith(
                "details.callout"), True)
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
        self.assertTrue((sdist_root / "docs" / "resolution.md").is_file())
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
