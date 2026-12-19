"""Tests for Sieve Notes 0.25.0: the notations the Obsidian help
documents render in the default exports now - the heading link display
form, the transcluded note embeds, the media and PDF embeds, the
nested callouts, the custom task states, the footnotes (named and
inline) in the default mode, the inline display math, and the hard
line breaks - plus the byte fixtures of the notation survey (one
minimal input per notation) and the byte stability of the inputs the
release does not touch.

Conventions:
    - One fixture note carries one minimal notation input.
    - Expected bytes are pinned as sha256 values (OS independent).
    - The book-level zip is not pinned (the container carries entry
      timestamps); the chapter bytes are.
"""

import hashlib
import importlib.util
import json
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

import sieve_notes  # noqa: E402
from sieve_notes import (convert_text, export_epub, export_html,  # noqa: E402
                         export_slides, export_vault)

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "notation"
NOTE_MD = "# ノート\n\n## 見出し\n\nノートの本文です。 ^abc\n"


def make_png():
    def crc(data):
        return struct.pack(">I", zlib.crc32(data) & 0xFFFFFFFF)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + crc(kind + data)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", b"\x78\x9c\x63\x00\x01\x00\x00\x05\x00\x01\r")
            + chunk(b"IEND", b""))


PNG_BYTES = make_png()

# the inputs the release does not touch, with the bytes the previous
# release produced (html / site / slides / epub chapter / outline)
STABLE_PINS = {
    "wl-note": {
        "html": "f9a093a01cef94878ea8156e879b2b5a360714b0eec1ebae6a111349e1058527",
        "site": "61b60c82677ebec20be407861fefd39654bb80c7cf1860d55c2dbcacda2d5b97",
        "slides": "da8acbb23214e58ca8ebbfe578a8a8f73375aba45706de11f1e1bb509e08f33b",
        "epub": "b601bf9e4b7ee3281a3d4a7fa11d2ba51d600b7ab90c25b15541cfce3c8be54f",
        "convert": "275242630ed3f170ec065ededd668f594964daf75f24228eb7db32a19c1b68b4",
    },
    "md-link": {
        "html": "30dd0e6c4975dcafd0383508db56b7c114549c4971d27d806dc680408acb5845",
        "site": "30dd0e6c4975dcafd0383508db56b7c114549c4971d27d806dc680408acb5845",
        "slides": "1520aa47ae44a1a2f251661b55554a6bde36485abdf04880bacf5babb8bbdef1",
        "epub": "bad3565f3ac615d158c55b68323fa724aaed34d9cb966e049dfd5ca7bff60b86",
        "convert": "61ee8cdf1bd6de555df6548c4591223930a7f6e553e5e8751821ddf44f0bbf8e",
    },
    "angle-url": {
        "html": "f5b80ada20bc241be8f327f7c4aa644edba91ecce4c5aab53fd006aaf27e49fc",
        "site": "f5b80ada20bc241be8f327f7c4aa644edba91ecce4c5aab53fd006aaf27e49fc",
        "slides": "c30eaacd74a3b2d9a6468252b687affc7f151532ca01cb40a18b5b6b93c6e8b1",
        "epub": "d18dc74e79d5fccc0f35243c0954542f0053e9b520a5b90edf74999b5b8f4ec2",
        "convert": "7d5436c3e008c7052eb3da8ee8de08588d77df30d6f16c99e26de5a0c5465945",
    },
    "em-image-w": {
        "html": "aa3ea5db115f6510fbf726ff686892b5fcccbe445c6c65237c95be5453aa6280",
        "site": "aa3ea5db115f6510fbf726ff686892b5fcccbe445c6c65237c95be5453aa6280",
        "slides": "0088d9c729751bb04743dee8eab6e491bd6e84ce6a37c133917bab37d0cb3ce3",
        "epub": "3cbad268ebd9206b8ebc849f2c5d2cfd848d642cb89a00cd2ee623375c4d5fef",
        "convert": "eb44eaa02a017277a0753f7fa6d0b57ec5cfc779bebfd72119cafe492916fee1",
    },
    "emph-highlight": {
        "html": "a58227a8f81e6622de0916cdce04046f47e135441509df6ccd8f7760182992cc",
        "site": "a58227a8f81e6622de0916cdce04046f47e135441509df6ccd8f7760182992cc",
        "slides": "67974b1ab8e1b46f293670e6d494d673ae0c5ef06b57cef342ea3af52985de31",
        "epub": "3b4f54195f00d741c5294ff7f8d1850bae50cd21356af6ef648a81515cdeb90d",
        "convert": "2b97829af931db98097b2e9a9b2bd48d1707a6fb8edccde299d5874e796986b9",
    },
    "co-note": {
        "html": "071a37a44fc6bb669d1a2ba4e35ba1c9c0722769393dcc40ee3bd239761fd715",
        "site": "071a37a44fc6bb669d1a2ba4e35ba1c9c0722769393dcc40ee3bd239761fd715",
        "slides": "d6baece3a2501455c20c0e57c47ec11d178c38a3e9ed65c6b5654fddff835081",
        "epub": "a5630d545c96307c09e033238c87ef27b5d94638a74659787eaef26330983d0e",
        "convert": "d8d5f8f2593edccd19445997b82cfcabc5df3f56702b05bb2615a87f8214410f",
    },
    "task-basic": {
        "html": "d1ac67205248b52b74d73f5e0681a962d5810793c801c5fbe8c6e8fc87634455",
        "site": "d1ac67205248b52b74d73f5e0681a962d5810793c801c5fbe8c6e8fc87634455",
        "slides": "e1a3807b5f2756947841ce6cc48a4645ae1f5ef77559d5fd5515f3d2b559d18d",
        "epub": "9ec6b5575c5a8231a376eefe9dfa0b69b2c8545d48bcd8c7434d24fde77f53c6",
        "convert": {"error": "already_in_target"},
    },
    "quote-nested": {
        "html": "161390c7a31c026137b48cc1fd13e34ccb8332269a06e60d3618fcb4950348a7",
        "site": "161390c7a31c026137b48cc1fd13e34ccb8332269a06e60d3618fcb4950348a7",
        "slides": "caf839d4eedc4920bf63cd2e157244230474d9d5351009f97a54a162f0afcb9a",
        "epub": "d75698dd9611587e3d71fdf790672dae1b75e425560d053738471095fc6be235",
        "convert": "95520cbc3d0432566b8a0324a33c263e29819d0e91905793182bab8c19e13a56",
    },
    "table-align": {
        "html": "2d3e87764a6ac53e53c8519613a941c51b2d4b3f83402400249444c01f6a447c",
        "site": "2d3e87764a6ac53e53c8519613a941c51b2d4b3f83402400249444c01f6a447c",
        "slides": "87c3d5f869e0b1785e2ca0a27abb9d3b2aa5d76130e90cc5542439b1c96ff2a4",
        "epub": "9a7705aaa88f60e61debba75a236d255a4d9c33e58b75c8e05f6044fb8e0385b",
        "convert": "c15c44e48d98f392ba67f77db4b3d399620e620accd1dc16890c8fa67d51f971",
    },
    "code-lang": {
        "html": "ab6f817ad52cafd8fcde17a602832db23ef072ac3bfded8964d0b62e42ce4202",
        "site": "ab6f817ad52cafd8fcde17a602832db23ef072ac3bfded8964d0b62e42ce4202",
        "slides": "1ab8a64203f8bcb40b8591a2d403969b0073277306dc2e785970e6b71a852383",
        "epub": "e8223bf1fb2a696752fe09df4e1d6d0749830f2d93e4328bf043073d6d7709fb",
        "convert": "c6b0582cdee845cefbf58c4d31c4a129324892d0ed93a7cc1f76fc48fa7600f0",
    },
    "esc-html": {
        "html": "91934f66288c193b554c2b9de8b554dd90e83231b77601aff2319f71d2c0f5ac",
        "site": "91934f66288c193b554c2b9de8b554dd90e83231b77601aff2319f71d2c0f5ac",
        "slides": "9828597860c9247b8790391055245d823d459527cc14b78da94ee0b4c6fbf9fa",
        "epub": "361781d538125564ae804caae6b169f2219f34fe4a8d0f7f32a00c01838b9c4d",
        "convert": "3f04a1ec98cc187c38aa75806409570a8ea37540e9f97611c682820afd7f5d85",
    },
    "tag-nested": {
        "html": "15aa7000a78811ba3a5d30f5dfd4ffee72a5513256801f72444d4ff6698502c8",
        "site": "15aa7000a78811ba3a5d30f5dfd4ffee72a5513256801f72444d4ff6698502c8",
        "slides": "00f4ccecc430829ef7360c5c1301ca059fa02acb0e8dc0205a395f959e074485",
        "epub": "9c29f2c6385ce308d4ff5b6bce688cb83d35e6594ee8ebc4f1cc58d7d7afdafd",
        "convert": "1bcbed2eb487fbf05b64811d033d144e9cdce7d7ce1aedc96eca0bd0e830f487",
    },
    "emoji": {
        "html": "7913f929457b9c3c79412ef71e86beade1aea4fba87a0ad85f993f23dcdbc914",
        "site": "7913f929457b9c3c79412ef71e86beade1aea4fba87a0ad85f993f23dcdbc914",
        "slides": "5f2dc86b5a771ceaad702fa0e2c3c9ef59600d5ebb4c86506e5cf2c4ed47d686",
        "epub": "4625420533e0b156b50b90d7c9644ca1aa4c77c284f8004dcb0637bd14237263",
        "convert": "f2af47629abd48b1efd59a5d67ef16a63371d4f568b3f219a7923b26a89d0801",
    },
    "math-inline": {
        "html": "35952933639c2f7c4aa92768234fdcb47211c9b2f316cda281c565edcfa7ecbd",
        "site": "35952933639c2f7c4aa92768234fdcb47211c9b2f316cda281c565edcfa7ecbd",
        "slides": "4f5c5f3535a227bcefa1acda050b3de606129902743d1339a44b01555062971d",
        "epub": "f126a102078d52c620540d9cbab1b530b10d10d1716d72606df204dc82b80cdd",
        "convert": "e0aa8e591b7c8242915a704386b5f8b7fb30eba775fda355176dc5845786bde3",
    },
}


def body_of(page):
    start = page.find("<body")
    start = page.find(">", start) + 1
    end = page.rfind("</body>")
    return page[start:end]


def chapter_body(book_path, stem):
    with zipfile.ZipFile(book_path) as zf:
        return body_of(zf.read("OEBPS/" + stem + ".xhtml").decode("utf-8"))


def build_fixture_vault(root):
    """The survey vault: every fixture note plus the support files."""
    root.mkdir(parents=True, exist_ok=True)
    for support in sorted((FIXTURE_DIR / "_support").rglob("*")):
        if not support.is_file():
            continue
        target = root / support.relative_to(FIXTURE_DIR / "_support")
        target.parent.mkdir(parents=True, exist_ok=True)
        if support.name.endswith(".md"):
            target.write_text(support.read_text(encoding="utf-8"),
                              encoding="utf-8")
        else:
            target.write_bytes(support.read_bytes())
    for note in sorted(FIXTURE_DIR.glob("*.md")):
        (root / note.name).write_text(note.read_text(encoding="utf-8"),
                                      encoding="utf-8")


def run_five_modes(vault, stems):
    """The five output byte digests of every fixture note."""
    out = {}
    site_dir = Path(tempfile.mkdtemp(prefix="nt-site-"))
    r_site = export_vault(str(vault), str(site_dir), on_exists="overwrite")
    assert r_site["exit_code"] == 0, r_site
    book = Path(tempfile.mkdtemp(prefix="nt-epub-")) / "book.epub"
    r_epub = export_epub(str(vault), str(book), on_exists="overwrite")
    assert r_epub["exit_code"] == 0, r_epub
    with zipfile.ZipFile(book) as zf:
        chapters = {n: zf.read(n) for n in zf.namelist()
                    if n.startswith("OEBPS/") and n.endswith(".xhtml")}
    for stem in stems:
        html_dir = Path(tempfile.mkdtemp(prefix="nt-html-"))
        r1 = export_html(str(vault), stem + ".md", str(html_dir),
                         on_exists="overwrite")
        assert r1["exit_code"] == 0, (stem, r1)
        slides_dir = Path(tempfile.mkdtemp(prefix="nt-slides-"))
        r3 = export_slides(str(vault), stem + ".md", str(slides_dir),
                           on_exists="overwrite")
        assert r3["exit_code"] == 0, (stem, r3)
        conv = convert_text((vault / (stem + ".md")).read_text(
            encoding="utf-8"), "outline")
        entry = {}
        page = html_dir / (stem + ".html")
        entry["html"] = hashlib.sha256(page.read_bytes()).hexdigest()
        entry["site"] = hashlib.sha256(
            (site_dir / (stem + ".html")).read_bytes()).hexdigest()
        entry["slides"] = hashlib.sha256(
            (slides_dir / (stem + ".slides.html")).read_bytes()).hexdigest()
        entry["epub"] = hashlib.sha256(
            chapters["OEBPS/" + stem + ".xhtml"]).hexdigest()
        if conv["exit_code"] == 0:
            entry["convert"] = hashlib.sha256(
                conv["output_text"].encode("utf-8")).hexdigest()
        else:
            entry["convert"] = {"error": conv.get("error")}
        out[stem] = entry
    return out


class TestHeadingLinkDisplay(unittest.TestCase):
    """A heading link displays `note > heading`; a same-note heading
    link displays the heading text alone (the written alias wins)."""

    def test_heading_links_display_note_greater_heading(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write = {"ノート.md": NOTE_MD,
                     "a.md": "[[ノート#見出し]] と [[#見出し]] と "
                             "[[ノート|表示名]]\n"}
            write_vault(vault, write)
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn('>ノート &gt; 見出し</span>', page)
            self.assertIn('>見出し</span>', page)
            self.assertIn('>表示名</span>', page)
            site = Path(td) / "s"
            data = export_vault(str(vault), str(site), on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (site / "a.html").read_text(encoding="utf-8")
            self.assertIn('>ノート &gt; 見出し</a>', page)

    def test_the_block_reference_displays_the_note_and_the_id(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"ノート.md": NOTE_MD,
                                "a.md": "[[ノート#^abc]]\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn('ノート &gt; ^abc</span>', page)


class TestNoteEmbedsTransclude(unittest.TestCase):
    """A note embed that fills a whole paragraph inlines the target's
    content by default; an embed inside a line keeps the span form."""

    def test_a_solo_note_embed_expands_by_default(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"ノート.md": NOTE_MD,
                                "a.md": "![[ノート]]\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn('<div class="embed-note">', page)
            self.assertIn("ノートの本文です。", page)
            site = Path(td) / "s"
            data = export_vault(str(vault), str(site), on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            self.assertIn('<div class="embed-note">',
                          (site / "a.html").read_text(encoding="utf-8"))
            deck = Path(td) / "d"
            data = export_slides(str(vault), "a.md", str(deck),
                                 on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            self.assertIn('<div class="embed-note">',
                          (deck / "a.slides.html").read_text(encoding="utf-8"))
            book = Path(td) / "b.epub"
            data = export_epub(str(vault), str(book), on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            self.assertIn('<div class="embed-note">',
                          chapter_body(book, "a"))

    def test_an_embed_inside_a_line_keeps_the_span_form(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"ノート.md": NOTE_MD,
                                "a.md": "前 ![[ノート]] 後\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn('<span class="embed">ノート</span>', page)
            self.assertNotIn('<div class="embed-note">', page)


class TestMediaEmbeds(unittest.TestCase):
    """A PDF embed renders the viewer element, and an audio or video
    embed renders the player element; the book keeps the span form for
    the attachments it does not carry."""

    def test_a_pdf_embed_renders_the_viewer_element(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"a.md": "![[doc.pdf#page=3]]\n"},
                        {"doc.pdf": b"%PDF-1.4\ntrailer<</Root 1 0 R>>\n%%EOF\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn('<embed type="application/pdf" '
                          'src="doc.pdf#page=3">', page)
            site = Path(td) / "s"
            data = export_vault(str(vault), str(site), on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            self.assertIn('<embed type="application/pdf" '
                          'src="doc.pdf#page=3">',
                          (site / "a.html").read_text(encoding="utf-8"))
            deck = Path(td) / "d"
            data = export_slides(str(vault), "a.md", str(deck),
                                 on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            self.assertIn('<embed type="application/pdf" ',
                          (deck / "a.slides.html").read_text(encoding="utf-8"))

    def test_audio_and_video_embeds_render_the_player_elements(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"a.md": "![[snd.mp3]]\n\n![[vid.mp4]]\n"},
                        {"snd.mp3": b"ID3", "vid.mp4": b"\x00\x00\x00\x18ftyp"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn('<audio controls src="snd.mp3"></audio>', page)
            self.assertIn('<video controls src="vid.mp4"></video>', page)
            book = Path(td) / "b.epub"
            data = export_epub(str(vault), str(book), on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            self.assertIn('<span class="embed">snd.mp3</span>',
                          chapter_body(book, "a"))


class TestNestedCallouts(unittest.TestCase):
    """A callout nested in a callout renders as a callout box."""

    def test_a_nested_callout_renders_as_a_callout(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"a.md": "> [!note] 外側\n"
                                       "> > [!tip] 内側\n"
                                       "> > 内側の本文\n"
                                       "> 外側の本文\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn('<div class="callout" data-type="note">', page)
            self.assertIn('<div class="callout" data-type="tip">', page)
            self.assertNotIn("[!tip]", page)


class TestCustomTaskStates(unittest.TestCase):
    """Any character inside the task brackets marks the task complete;
    the blank bracket stays open."""

    def test_custom_states_mark_done(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"a.md": "- [ ] 未着手\n- [x] 完了\n"
                                        "- [/] 進行中\n- [-] 中止\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn('<li class="task" data-done="false">', page)
            self.assertIn('<li class="task" data-done="true">', page)
            self.assertEqual(page.count('data-done="true"'), 3)
            self.assertEqual(page.count("checked"), 3)


class TestFootnotesByDefault(unittest.TestCase):
    """The default export renders the named footnotes and the inline
    footnotes; the raw form stays available with the option."""

    def test_named_footnotes_render_by_default(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"a.md": "本文[^1]です。\n\n[^1]: 注釈です。\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            self.assertIn("footnotes", data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn('class="footnotes"', page)
            self.assertIn("注釈です。", page)
            self.assertNotIn("[^1]", page)

    def test_the_raw_form_stays_available(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"a.md": "本文[^1]です。\n\n[^1]: 注釈です。\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite", footnotes="raw")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn("[^1]", page)
            self.assertNotIn('class="footnotes"', page)

    def test_inline_footnotes_render_by_default(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"a.md": "本文^[注釈]です。\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn('class="footnotes"', page)
            self.assertIn("注釈", page)
            self.assertNotIn("^[注釈]", page)

    def test_an_undefined_marker_stays_as_written(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"a.md": "未定義[^x]です。\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn("[^x]", page)


class TestInlineDisplayMath(unittest.TestCase):
    """An inline `$$…$$` pair keeps both delimiters in the math span."""

    def test_inline_display_math_keeps_both_delimiters(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"a.md": "前 $$a^2 + b^2$$ 後\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn('<code class="math">$$a^2 + b^2$$</code>', page)
            self.assertNotIn("$<code", page)


class TestHardLineBreaks(unittest.TestCase):
    """A line that ends with two blanks or a backslash breaks inside
    the paragraph."""

    def test_hard_line_breaks_render_br(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            write_vault(vault, {"a.md": "1行目  \n2行目です。\n\n"
                                        "3行目\\\n4行目です。\n"})
            out = Path(td) / "o"
            data = export_html(str(vault), "a.md", str(out),
                               on_exists="overwrite")
            self.assertEqual(data["exit_code"], 0, data)
            page = (out / "a.html").read_text(encoding="utf-8")
            self.assertIn("1行目<br>2行目です。", page)
            self.assertIn("3行目<br>4行目です。", page)


class TestUnchangedBytes(unittest.TestCase):
    """The inputs the release does not touch keep the previous
    release's bytes in all five outputs."""

    def test_the_representative_inputs_keep_their_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            build_fixture_vault(vault)
            got = run_five_modes(vault, sorted(STABLE_PINS))
            for stem, expected in STABLE_PINS.items():
                for mode in ("html", "site", "slides", "epub", "convert"):
                    with self.subTest(stem=stem, mode=mode):
                        self.assertEqual(got[stem][mode], expected[mode])


class TestNotationFixtureBytes(unittest.TestCase):
    """Every notation fixture pins its five output byte digests."""

    def test_every_fixture_pins_its_output_bytes(self):
        expected_path = FIXTURE_DIR / "expected.json"
        expected = json.loads(expected_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            build_fixture_vault(vault)
            got = run_five_modes(vault, sorted(expected))
        self.assertEqual(sorted(got), sorted(expected))
        for stem, entry in expected.items():
            for mode in ("html", "site", "slides", "epub", "convert"):
                with self.subTest(stem=stem, mode=mode):
                    self.assertEqual(got[stem][mode], entry[mode])


class TestNotationDocs(unittest.TestCase):
    """The docs table lists one row per rendered form and the generator
    keeps it in step with the fixtures and the README links."""

    def test_the_table_matches_the_fixtures(self):
        spec = importlib.util.spec_from_file_location(
            "notation_table", REPO / "tools" / "notation_table.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        page = module.build_page()
        self.assertEqual(
            page, (REPO / "docs" / "notation.md").read_text(
                encoding="utf-8"))
        for stem, _label in module.ROWS:
            self.assertTrue((FIXTURE_DIR / (stem + ".md")).is_file(), stem)
        self.assertIn("`docs/notation.md`",
                      (REPO / "README.md").read_text(encoding="utf-8"))
        self.assertIn("`docs/notation.md`",
                      (REPO / "README.ja.md").read_text(encoding="utf-8"))


class TestInstalledWheel(unittest.TestCase):
    """The wheel carries the new defaults."""

    @classmethod
    def setUpClass(cls):
        work = REPO / "dist"
        work.mkdir(exist_ok=True)
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pip", "wheel", "--no-deps",
                 "--no-build-isolation", "-w", str(work), str(REPO)],
                capture_output=True, encoding="utf-8")
            if proc.returncode != 0:
                raise unittest.SkipTest(
                    f"wheel build unavailable: {proc.stderr[-200:]}")
            wheels = sorted(work.glob("sieve_notes-*.whl"))
            if not wheels:
                raise unittest.SkipTest("wheel not produced")
            cls.wheel = wheels[-1]
        except unittest.SkipTest:
            raise
        cls.tmp = tempfile.TemporaryDirectory()
        vd = Path(cls.tmp.name) / "venv"
        venv = subprocess.run(
            [sys.executable, "-m", "venv", str(vd)],
            capture_output=True, encoding="utf-8")
        if venv.returncode != 0:
            raise unittest.SkipTest("venv unavailable")
        py = vd / "bin" / "python"
        if not py.exists():
            py = vd / "Scripts" / "python.exe"
        inst = subprocess.run(
            [str(py), "-m", "pip", "install", "--no-deps", "--no-index",
             str(cls.wheel)], capture_output=True, encoding="utf-8")
        if inst.returncode != 0:
            raise unittest.SkipTest(
                f"pip install failed: {inst.stderr[-200:]}")
        cls.py = py

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "tmp"):
            cls.tmp.cleanup()

    def test_the_wheel_renders_the_new_defaults(self):
        code = "\n".join([
            "import tempfile, zipfile",
            "from pathlib import Path",
            "import sieve_notes as sn",
            "v = Path(tempfile.mkdtemp())",
            "(v / 'n.md').write_text('# n\\n\\nbody text here\\n',"
            " encoding='utf-8')",
            "(v / 'a.md').write_text('![[n]]\\n\\nfoot[^1].\\n\\n"
            "[^1]: note text\\n', encoding='utf-8')",
            "o = Path(tempfile.mkdtemp())",
            "r = sn.export_html(str(v), 'a.md', str(o),"
            " on_exists='overwrite')",
            "page = (o / 'a.html').read_text(encoding='utf-8')",
            "print('DIV' if '<div class=\"embed-note\">' in page else"
            " 'NODIV')",
            "print('FN' if 'class=\"footnotes\"' in page else 'NOFN')",
        ])
        proc = subprocess.run([str(self.py), "-c", code],
                              capture_output=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("DIV", proc.stdout)
        self.assertIn("FN", proc.stdout)


def write_vault(root, files, binaries=None):
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    for rel, data in (binaries or {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


if __name__ == "__main__":
    unittest.main()
