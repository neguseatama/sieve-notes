"""Tests for Sieve Notes 0.26.1 and 0.26.2: the book keeps the
unresolved display for the links to the attachments (an image
included since 0.26.2), the embeds of the images keep displaying the
copied files, the single-note and the site exports keep the link
form, and the book of the repro vault passes epubcheck.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
"""
import shutil
import struct
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

import sieve_notes  # noqa: E402,F401
from sieve_notes import export_epub, export_html, export_vault  # noqa: E402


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


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files, attachments=None):
        root = Path(tempfile.mkdtemp(prefix="nt0261-"))
        for name, body in (files or {}).items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding="utf-8")
        for name, data in (attachments or {}).items():
            (root / name).write_bytes(data)
        return root


class TestBookAttachmentLinkStates(TempVaultTest):
    """The book renders a link to an attachment as the unresolved span
    (an image included), and the image itself still rides the book
    when a link or an embed references it."""

    def test_the_files_out_of_the_book_keep_the_span_form(self):
        vault = self.make_vault({
            "probe.md": "[[doc.pdf]] と [[a.png]] と [[tone.mp3]] と "
                        "[[clip.mp4]]\n",
        }, attachments={
            "doc.pdf": b"%PDF-1.4\n%%EOF\n",
            "a.png": make_png(),
            "tone.mp3": b"ID3",
            "clip.mp4": b"\x00\x00\x00\x18ftypmp42",
        })
        book = Path(tempfile.mkdtemp(prefix="nt0261-b-")) / "book.epub"
        r = export_epub(str(vault), str(book), on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0, r)
        chap = chapter_body(book, "probe")
        self.assertIn('<span class="wikilink" data-state="outside">'
                      'doc.pdf</span>', chap)
        self.assertIn('<span class="wikilink" data-state="outside">'
                      'tone.mp3</span>', chap)
        self.assertIn('<span class="wikilink" data-state="outside">'
                      'clip.mp4</span>', chap)
        self.assertNotIn('href="doc.pdf"', chap)
        self.assertNotIn('href="tone.mp3"', chap)
        self.assertNotIn('href="clip.mp4"', chap)
        self.assertIn('<span class="wikilink" data-state="outside">'
                      'a.png</span>', chap)
        self.assertNotIn('href="a.png"', chap)
        with zipfile.ZipFile(book) as zf:
            names = zf.namelist()
        self.assertIn("OEBPS/a.png", names)
        self.assertNotIn("OEBPS/doc.pdf", names)
        self.assertNotIn("OEBPS/tone.mp3", names)
        self.assertNotIn("OEBPS/clip.mp4", names)

    def test_the_image_link_keeps_the_span_form(self):
        vault = self.make_vault({
            "probe.md": "[[a.png]]\n",
        }, attachments={"a.png": make_png()})
        book = Path(tempfile.mkdtemp(prefix="nt0261-b2-")) / "book.epub"
        r = export_epub(str(vault), str(book), on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0, r)
        chap = chapter_body(book, "probe")
        self.assertIn('<span class="wikilink" data-state="outside">'
                      'a.png</span>', chap)
        self.assertNotIn('href="a.png"', chap)
        with zipfile.ZipFile(book) as zf:
            self.assertIn("OEBPS/a.png", zf.namelist())

    def test_the_image_embed_keeps_the_0260_form(self):
        vault = self.make_vault({
            "probe.md": "![[a.png]]\n",
        }, attachments={"a.png": make_png()})
        book = Path(tempfile.mkdtemp(prefix="nt0261-b3-")) / "book.epub"
        r = export_epub(str(vault), str(book), on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0, r)
        chap = chapter_body(book, "probe")
        self.assertIn('<img src="a.png" alt="a.png"/>', chap)
        with zipfile.ZipFile(book) as zf:
            self.assertIn("OEBPS/a.png", zf.namelist())


class TestOtherStylesKeepTheRide(TempVaultTest):
    """The single-note and the site exports keep the link form that
    rides the copied file (this release touches the book only)."""

    def test_the_single_note_export_rides_the_file(self):
        vault = self.make_vault({
            "probe.md": "[[doc.pdf]] と [[a.png]]\n",
        }, attachments={
            "doc.pdf": b"%PDF-1.4\n%%EOF\n",
            "a.png": make_png(),
        })
        out = Path(tempfile.mkdtemp(prefix="nt0261-h-"))
        r = export_html(str(vault), "probe.md", str(out),
                        on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0, r)
        body = body_of((out / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('<a class="wikilink" href="doc.pdf">doc.pdf</a>',
                      body)
        self.assertIn('<a class="wikilink" href="a.png">a.png</a>', body)

    def test_the_site_export_rides_the_copied_files(self):
        vault = self.make_vault({
            "probe.md": "[[doc.pdf]] と [[a.png]]\n",
        }, attachments={
            "doc.pdf": b"%PDF-1.4\n%%EOF\n",
            "a.png": make_png(),
        })
        site = Path(tempfile.mkdtemp(prefix="nt0261-s-"))
        r = export_vault(str(vault), str(site), on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0, r)
        body = body_of((site / "probe.html").read_text(encoding="utf-8"))
        self.assertIn('href="doc.pdf"', body)
        self.assertIn('href="a.png"', body)
        self.assertTrue((site / "doc.pdf").is_file())
        self.assertTrue((site / "a.png").is_file())


class TestBookPassesEpubcheck(TempVaultTest):
    """The repro book (the links to a PDF, an audio, a video and an
    image in one note) passes epubcheck with zero findings."""

    def test_the_repro_book_passes_epubcheck(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        if shutil.which("java") is None:
            self.skipTest("java not available")
        from epubcheck import EpubCheck
        vault = self.make_vault({
            "probe.md": "[[doc.pdf]] と [[tone.mp3]] と [[clip.mp4]] と "
                        "[[a.png]]\n",
        }, attachments={
            "doc.pdf": b"%PDF-1.4\n%%EOF\n",
            "tone.mp3": b"ID3",
            "clip.mp4": b"\x00\x00\x00\x18ftypmp42",
            "a.png": make_png(),
        })
        book = Path(tempfile.mkdtemp(prefix="nt0261-ec-")) / "book.epub"
        r = export_epub(str(vault), str(book), on_exists="overwrite")
        self.assertEqual(r["exit_code"], 0, r)
        check = EpubCheck(str(book))
        self.assertTrue(check.valid, check.messages)
        self.assertEqual(
            [m for m in check.messages if m.level == "ERROR"], [],
            check.messages)


if __name__ == "__main__":
    unittest.main()
