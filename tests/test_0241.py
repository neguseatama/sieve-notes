"""Tests for Sieve Notes 0.26.0: the URL form of the internal links,
images and attachments (the percent-encoding of the characters a URL
cannot carry, per path segment) in the site, the slides, the single
note and the book, the byte stability of the names without those
characters, and the release artifacts that ship them.

Conventions:
    - Expected paths are built with as_posix() (OS independent).
    - No test measures time and compares it.
"""

import hashlib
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
    """A valid 1x1 RGBA PNG, built from the pieces so the bytes stay the
    same on every run of this suite."""
    import zlib

    def crc(data):
        return struct.pack(">I", zlib.crc32(data) & 0xFFFFFFFF)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + crc(kind + data)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", b"\x78\x9c\x63\x00\x01\x00\x00\x05\x00\x01\r")
            + chunk(b"IEND", b""))


PNG_BYTES = make_png()

# the two-file vault of the request letter
BUG = {
    "a.md": "# A\n\n[[my note]] [m](my%20note.md) [n](<my note.md>) "
            "[o](my note.md)\n",
    "my note.md": "# my note\n",
}

# the wide vault: attachments, the names with `%` and `#`, Japanese,
# the fragment forms
WIDE = {
    "b.md": ("# B\n\n"
             "![pic](figures/my pic.png)\n\n"
             "![[figures/my pic.png]]\n\n"
             "![[figures/my pic.png|200]]\n\n"
             "[pdf](docs/my doc.pdf)\n\n"
             "[[C%23]] [c](C%23.md) [[C#]] [c2](C#.md)\n\n"
             "[[100%]] [p](100%.md)\n\n"
             "[[ノート]] [jp](ノート.md)\n\n"
             "[[my note#A B]] [frag](my note.md#A B)\n"),
    "my note.md": "# my note\n\n## A B\n\ntext\n",
    "C#.md": "# C\n",
    "100%.md": "# P\n",
    "ノート.md": "# N\n",
    "figures/my pic.png": PNG_BYTES,
    "docs/my doc.pdf": b"%PDF-1.4\n",
}

# the names without the URL-unusable characters keep the 0.24.0 bytes
STABLE = {
    "notes/main.md": (
        "# 題\n\n前段 [[notes/other]] と [相対](notes/other.md) と "
        "[無い](notes/missing.md) と ![図](figures/c.png)。\n\n"
        "![[figures/c.png]]\n\n"
        "[外部](https://example.org/a(b) \"題\") と "
        "<https://example.org> と [節](notes/main.md#題)。\n\n"
        "`[x](<a b.md>)` のコード。\n\n```python\ns = \"a b|c\"\n```\n"),
    "notes/other.md": "# 他\n\n[[notes/main]] へ。\n",
    "figures/c.png": PNG_BYTES,
}

GOLDEN_STABLE_HTML_SHA = \
    "e4edb01323145451e386c60eb4fcbf679864166345bf4d05a22c9ee99e43b904"
GOLDEN_STABLE_SITE_PAGE_SHA = \
    "bd002533c5e68793ea7628ad4b98c0a462ac1040851d8202dffedc251d46a5fa"
GOLDEN_STABLE_SITEMAP_SHA = \
    "65c1d2cb78c1af308d0fec7223c37d1c07f5c566e64433d88cc0745e7559ab44"
GOLDEN_STABLE_SLIDES_SHA = \
    "2126a1b2aa6b50d9bec4ec162e1916835e0fd06ad9dcff295507cd54522269b3"
GOLDEN_STABLE_EPUB_CHAPTER_SHA = \
    "0f2e1d2f49de6fc987cec649b0aa82b8603467885ae131dc4a15e90299b9c529"
GOLDEN_STABLE_EPUB_OPF_SHA = \
    "c1429492a4f93c02cf9c6c51f750c6b37f4c3d890fcaf3ad6792d096cb027021"


def write_vault(root, files):
    """Write the fixture vault (binary values ride as bytes)."""
    root.mkdir(parents=True, exist_ok=True)
    for rel, data in files.items():
        p = root.joinpath(*rel.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            p.write_bytes(data)
        else:
            p.write_text(data, encoding="utf-8")
    return root


_HREF_RE = re.compile(r'(?:href|src)="([^"]*)"')


def hrefs(text):
    """Every href and src attribute value of one page, in order."""
    return _HREF_RE.findall(text)


_TMP = tempfile.mkdtemp(prefix="notes0241-")
_MADE = []


def _vault_of(files):
    """Write a small fixture vault outside the repo and return its path."""
    root = Path(_TMP) / ("v%d" % len(_MADE))
    _MADE.append(root)
    return str(write_vault(root, files))


class TestSiteLinkUrls(unittest.TestCase):
    """The four link forms of the request vault all write the URL form,
    the wikilink keeps its class, and the output file names keep the
    blanks (the names are not URLs)."""

    @classmethod
    def setUpClass(cls):
        cls.vault = _vault_of(BUG)

    def test_the_four_links_take_the_url_form(self):
        out = Path(_TMP) / "site-bug"
        data = export_vault(self.vault, str(out), on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (out / "a.html").read_text(encoding="utf-8")
        self.assertEqual(hrefs(page), ["my%20note.html"] * 4)
        self.assertIn('<a class="wikilink" href="my%20note.html">', page)

    def test_the_sitemap_link_takes_the_url_form(self):
        out = Path(_TMP) / "site-bug-sm"
        export_vault(self.vault, str(out), on_exists="overwrite")
        page = (out / "sitemap.html").read_text(encoding="utf-8")
        self.assertIn('href="my%20note.html"', page)
        self.assertNotIn('href="my note.html"', page)

    def test_the_output_file_names_keep_the_blanks(self):
        out = Path(_TMP) / "site-bug-files"
        export_vault(self.vault, str(out), on_exists="overwrite")
        self.assertTrue((out / "my note.html").is_file())
        self.assertFalse((out / "my%20note.html").is_file())


class TestSingleNoteAndSlides(unittest.TestCase):
    """The single-note export and the slides keep the raw `.md` targets
    of the other notes and take the URL form; the wikilink to a note
    outside the single-note selection stays a span."""

    @classmethod
    def setUpClass(cls):
        cls.vault = _vault_of(BUG)

    def test_the_single_note_targets_take_the_url_form(self):
        out = Path(_TMP) / "single"
        data = export_html(self.vault, "a.md", str(out),
                           on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (out / "a.html").read_text(encoding="utf-8")
        self.assertEqual(hrefs(page), ["my%20note.md"] * 3)
        self.assertIn('data-state="outside"', page)

    def test_the_slides_targets_take_the_url_form(self):
        out = Path(_TMP) / "slides-bug"
        data = export_slides(self.vault, "a.md", str(out),
                             on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        deck = (out / "a.slides.html").read_text(encoding="utf-8")
        self.assertEqual(hrefs(deck), ["my%20note.md"] * 3)


class TestAngleAndUnresolved(unittest.TestCase):
    """`[x](<a b.md>)` writes `a%20b.html` when the note exists and
    `a%20b.md` when it does not; a target that is not a title form
    keeps the whole written string as the path."""

    def test_resolved_target(self):
        vault = _vault_of({"a.md": "[x](<a b.md>) [y](a b.md)\n",
                           "a b.md": "# AB\n"})
        out = Path(_TMP) / "angle-resolved"
        data = export_vault(vault, str(out), on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (out / "a.html").read_text(encoding="utf-8")
        self.assertEqual(hrefs(page), ["a%20b.html"] * 2)

    def test_unresolved_target(self):
        vault = _vault_of({"a.md": "[x](<a b.md>) [y](a b.md)\n"})
        out = Path(_TMP) / "angle-unresolved"
        data = export_vault(vault, str(out), on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (out / "a.html").read_text(encoding="utf-8")
        self.assertEqual(hrefs(page), ["a%20b.md"] * 2)

    def test_the_body_renderer_takes_the_url_form(self):
        self.assertEqual(
            render_html_body("[x](<a b.md>)"),
            '<p><a href="a%20b.md">x</a></p>\n')
        self.assertEqual(
            render_html_body('[x](<a b.md> "t")'),
            '<p><a href="a%20b.md" title="t">x</a></p>\n')
        self.assertEqual(
            render_html_body('[x](a b "t")'),
            '<p><a href="a%20b%20%22t%22">x</a></p>\n')


class TestEncodedNames(unittest.TestCase):
    """`C#.md` and `100%.md` take the encoded form through the target
    that names them, the written `%20` escape is kept, and the
    non-ASCII names stay as written."""

    @classmethod
    def setUpClass(cls):
        cls.vault = _vault_of(WIDE)

    def test_the_site_hrefs_of_the_encoded_names(self):
        out = Path(_TMP) / "site-wide"
        data = export_vault(self.vault, str(out), on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (out / "b.html").read_text(encoding="utf-8")
        values = hrefs(page)
        self.assertEqual(values.count("C%23.html"), 2)
        self.assertEqual(values.count("100%25.html"), 2)
        self.assertEqual(values.count("ノート.html"), 2)
        self.assertNotIn("C#.html", values)
        self.assertNotIn("100%.html", values)
        # `[[C#]]` stays a broken span (no href), `[c2](C#.md)` keeps the
        # raw `#` as the fragment separator of the written target
        self.assertIn('<span class="wikilink" data-state="broken">',
                      page)
        self.assertIn('href="C#.md"', page)
        self.assertNotIn('href="C%23.md"', page)

    def test_the_book_hrefs_of_the_encoded_names(self):
        book = str(Path(_TMP) / "wide.epub")
        data = export_epub(self.vault, book, on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        with zipfile.ZipFile(book) as zf:
            self.assertIn("OEBPS/C#.xhtml", zf.namelist())
            self.assertIn("OEBPS/100%.xhtml", zf.namelist())
            self.assertIn("OEBPS/ノート.xhtml", zf.namelist())
            opf = zf.read("OEBPS/content.opf").decode("utf-8")
            chapter = zf.read("OEBPS/b.xhtml").decode("utf-8")
            nav = zf.read("OEBPS/nav.xhtml").decode("utf-8")
        self.assertIn('href="C%23.xhtml"', opf)
        self.assertIn('href="100%25.xhtml"', opf)
        self.assertIn('href="ノート.xhtml"', opf)
        self.assertNotIn('href="C#.xhtml"', opf)
        self.assertIn('href="C%23.xhtml"', nav)
        self.assertEqual(chapter.count('href="C%23.xhtml"'), 2)
        self.assertEqual(chapter.count('href="100%25.xhtml"'), 2)
        self.assertEqual(chapter.count('href="ノート.xhtml"'), 2)

    def test_the_sitemap_hrefs_of_the_encoded_names(self):
        out = Path(_TMP) / "site-wide-sm"
        export_vault(self.vault, str(out), on_exists="overwrite")
        page = (out / "sitemap.html").read_text(encoding="utf-8")
        self.assertIn('href="C%23.html"', page)
        self.assertIn('href="100%25.html"', page)
        self.assertIn('href="ノート.html"', page)
        self.assertNotIn('href="100%.html"', page)


class TestImagesAndAttachments(unittest.TestCase):
    """The `src` of the markdown images and the embeds and the `href`
    of the attachment links take the URL form; the copied files keep
    the written names."""

    @classmethod
    def setUpClass(cls):
        cls.vault = _vault_of(WIDE)

    def test_the_site_src_values_take_the_url_form(self):
        out = Path(_TMP) / "site-wide-img"
        data = export_vault(self.vault, str(out), on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (out / "b.html").read_text(encoding="utf-8")
        values = hrefs(page)
        self.assertEqual(values.count("figures/my%20pic.png"), 3)
        self.assertIn('src="figures/my%20pic.png" alt="my pic.png" '
                      'width="200"', page)
        self.assertIn('href="docs/my%20doc.pdf"', page)
        self.assertNotIn('href="docs/my doc.pdf"', page)
        self.assertTrue((out / "figures" / "my pic.png").is_file())

    def test_the_book_src_and_manifest_take_the_url_form(self):
        book = str(Path(_TMP) / "wide-img.epub")
        data = export_epub(self.vault, book, on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        with zipfile.ZipFile(book) as zf:
            self.assertIn("OEBPS/figures/my pic.png", zf.namelist())
            opf = zf.read("OEBPS/content.opf").decode("utf-8")
            chapter = zf.read("OEBPS/b.xhtml").decode("utf-8")
        self.assertIn('href="figures/my%20pic.png"', opf)
        self.assertNotIn('href="figures/my pic.png"', opf)
        self.assertEqual(chapter.count('src="figures/my%20pic.png"'), 3)
        self.assertIn('href="docs/my%20doc.pdf"', chapter)


class TestFragmentsStayRaw(unittest.TestCase):
    """The fragment after the first `#` stays as written (out of the
    scope of this version); the path part takes the URL form."""

    @classmethod
    def setUpClass(cls):
        cls.vault = _vault_of(WIDE)

    def test_the_wikilink_fragment_keeps_the_heading_id(self):
        out = Path(_TMP) / "frag-site"
        export_vault(self.vault, str(out), on_exists="overwrite")
        page = (out / "b.html").read_text(encoding="utf-8")
        self.assertIn('href="my%20note.html#A-B"', page)

    def test_the_markdown_fragment_keeps_the_written_form(self):
        out = Path(_TMP) / "frag-site-md"
        export_vault(self.vault, str(out), on_exists="overwrite")
        page = (out / "b.html").read_text(encoding="utf-8")
        self.assertIn('href="my%20note.html#A B"', page)

    def test_a_bare_fragment_and_an_external_url_stay_as_written(self):
        self.assertEqual(
            render_html_body("[x](#sec)"),
            '<p><a href="#sec">x</a></p>\n')
        self.assertEqual(
            render_html_body("[e](https://example.org/a b)"),
            '<p><a href="https://example.org/a b">e</a></p>\n')


class TestCodeUntouched(unittest.TestCase):
    """Code spans and code fences keep their characters (the URL form
    never reaches them)."""

    def test_the_code_span_keeps_the_target(self):
        self.assertEqual(
            render_html_body("`[x](<a b.md>)`"),
            '<p><code>[x](&lt;a b.md&gt;)</code></p>\n')

    def test_the_code_fence_keeps_the_target(self):
        self.assertEqual(
            render_html_body("```\n[x](<a b.md>)\n```"),
            '<pre><code>[x](&lt;a b.md&gt;)\n</code></pre>\n')


class TestEpubDesignVault(unittest.TestCase):
    """The two-file vault of the request letter: every href in the
    chapter, the manifest and the nav takes the URL form, the entry
    names keep the blanks, and the book passes epubcheck."""

    @classmethod
    def setUpClass(cls):
        cls.vault = _vault_of(BUG)
        cls.book = str(Path(_TMP) / "bug.epub")
        data = export_epub(cls.vault, cls.book, on_exists="overwrite")
        assert data["exit_code"] == 0, data
        with zipfile.ZipFile(cls.book) as zf:
            cls.names = zf.namelist()
            cls.opf = zf.read("OEBPS/content.opf").decode("utf-8")
            cls.nav = zf.read("OEBPS/nav.xhtml").decode("utf-8")
            cls.chapter = zf.read("OEBPS/a.xhtml").decode("utf-8")

    def test_the_chapter_hrefs_take_the_url_form(self):
        values = hrefs(self.chapter)
        self.assertEqual(values,
                         ["style.css"] + ["my%20note.xhtml"] * 4)

    def test_the_manifest_and_nav_take_the_url_form(self):
        self.assertIn('href="my%20note.xhtml"', self.opf)
        self.assertNotIn('href="my note.xhtml"', self.opf)
        self.assertIn('href="my%20note.xhtml"', self.nav)
        self.assertNotIn('href="my note.xhtml"', self.nav)

    def test_the_entry_names_keep_the_blanks(self):
        self.assertIn("OEBPS/my note.xhtml", self.names)
        self.assertNotIn("OEBPS/my%20note.xhtml", self.names)

    def test_the_book_passes_epubcheck(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        import shutil
        if shutil.which("java") is None:
            self.skipTest("java not available")
        from epubcheck import EpubCheck
        check = EpubCheck(self.book)
        self.assertTrue(check.valid, check.messages)


class TestByteStability(unittest.TestCase):
    """The names without the URL-unusable characters keep the 0.24.0
    bytes (the goldens are measured on the published 0.24.0 wheel)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.vault = write_vault(Path(cls.tmp.name) / "v", STABLE)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_export_html_keeps_the_0240_bytes(self):
        out = Path(self.tmp.name) / "o"
        data = export_html(str(self.vault), "notes/main.md", str(out),
                           on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (out / "notes" / "main.html").read_bytes()
        self.assertEqual(hashlib.sha256(page).hexdigest(),
                         GOLDEN_STABLE_HTML_SHA)

    def test_the_site_page_and_sitemap_keep_the_0240_bytes(self):
        out = Path(self.tmp.name) / "site"
        data = export_vault(str(self.vault), str(out),
                            on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        page = (out / "notes" / "main.html").read_bytes()
        self.assertEqual(hashlib.sha256(page).hexdigest(),
                         GOLDEN_STABLE_SITE_PAGE_SHA)
        sm = (out / "sitemap.html").read_bytes()
        self.assertEqual(hashlib.sha256(sm).hexdigest(),
                         GOLDEN_STABLE_SITEMAP_SHA)

    def test_the_slides_keep_the_0240_bytes(self):
        out = Path(self.tmp.name) / "slides"
        data = export_slides(str(self.vault), "notes/main.md", str(out),
                             on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        deck = (out / "main.slides.html").read_bytes()
        self.assertEqual(hashlib.sha256(deck).hexdigest(),
                         GOLDEN_STABLE_SLIDES_SHA)

    def test_the_book_chapter_and_opf_keep_the_0240_bytes(self):
        book = str(Path(self.tmp.name) / "b.epub")
        data = export_epub(str(self.vault), book)
        self.assertEqual(data["exit_code"], 0, data)
        with zipfile.ZipFile(book) as zf:
            chapter = zf.read("OEBPS/notes/main.xhtml")
            opf = zf.read("OEBPS/content.opf")
        self.assertEqual(hashlib.sha256(chapter).hexdigest(),
                         GOLDEN_STABLE_EPUB_CHAPTER_SHA)
        self.assertEqual(hashlib.sha256(opf).hexdigest(),
                         GOLDEN_STABLE_EPUB_OPF_SHA)


class TestDeterminism(unittest.TestCase):
    """The exports of the vaults with the new URL form are
    deterministic (two runs carry the same bytes)."""

    def test_the_site_export_is_deterministic(self):
        vault = _vault_of(WIDE)
        first = Path(_TMP) / "det-site-1"
        second = Path(_TMP) / "det-site-2"
        data = export_vault(vault, str(first), on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        export_vault(vault, str(second), on_exists="overwrite")
        for page in sorted(first.rglob("*")):
            if page.is_file():
                rel = page.relative_to(first)
                self.assertEqual(page.read_bytes(),
                                 (second / rel).read_bytes(), str(rel))

    def test_the_book_export_is_deterministic(self):
        vault = _vault_of(WIDE)
        one = str(Path(_TMP) / "det-1.epub")
        two = str(Path(_TMP) / "det-2.epub")
        data = export_epub(vault, one, on_exists="overwrite")
        self.assertEqual(data["exit_code"], 0, data)
        export_epub(vault, two, on_exists="overwrite")
        with zipfile.ZipFile(one) as a, zipfile.ZipFile(two) as b:
            self.assertEqual(a.namelist(), b.namelist())
            for name in a.namelist():
                self.assertEqual(a.read(name), b.read(name), name)


class TestReleaseArtifacts(unittest.TestCase):
    """The wheel ships the 0.26.0 surface and the CHANGELOG names the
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

    def test_the_wheel_ships_the_0241_surface(self):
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
            self.assertEqual(shipped._url_encode_path("my note.xhtml"),
                             "my%20note.xhtml")
            self.assertEqual(shipped._url_encode_path("my%20note.xhtml"),
                             "my%20note.xhtml")
            self.assertEqual(shipped._url_encode_path("100%.xhtml"),
                             "100%25.xhtml")
            self.assertEqual(shipped._url_encode_path("ノート.xhtml"),
                             "ノート.xhtml")
            self.assertEqual(shipped._url_encode_path("a/b.xhtml"),
                             "a/b.xhtml")
            self.assertEqual(
                shipped._url_encode_href("my note.md#A B"),
                "my%20note.md#A B")
            self.assertEqual(
                shipped._url_encode_href("https://example.org/a b"),
                "https://example.org/a b")
            self.assertEqual(
                shipped._url_encode_href("#sec"), "#sec")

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
                    {"a.md": "# A\n\n[[my note]] [n](<my note.md>)\n",
                     "my note.md": "# my note\n",
                     "figures/my pic.png": PNG_BYTES})
                out_dir = Path(td) / "o"
                proc = in_wheel_cli(
                    ["export-html", str(v), "a.md", "--out", str(out_dir),
                     "--on-exists", "overwrite", "--format", "json"])
                self.assertEqual(proc.returncode, 0, proc.stderr)
                page = (out_dir / "a.html").read_text(encoding="utf-8")
                self.assertIn('href="my%20note.md"', page)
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
        self.assertTrue((sdist_root / "docs" / "export-site.md").is_file())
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
