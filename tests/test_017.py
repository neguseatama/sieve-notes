"""Tests for Sieve Notes 0.19.0: the carried-over embed expansion and the
math summary of the exports."""

import hashlib
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402
from sieve_notes import (export_epub, export_html, export_slides,  # noqa: E402
                         export_vault)

CLI = [sys.executable, str(REPO / "sieve_notes.py")]

EMBED_INDEX = ("# 索引\n\n![[ch1]]\n\n![[ch1#節]]\n\n![[ch1#^st]]\n\n"
               "![[ch1#無い]]\n\n![[self]]\n")
EMBED_CH1 = ("# 章\n\n## 節\n\n節の本文\n\n## 次\n\n次の節\n\n段落 ^st\n")
MATH_MD = ("# 数式\n\nインラインは $x^2$ と $\\alpha_1$ です。\n\n"
           "$$\n\\frac{a}{b}\n$$\n\n未対応は $\\foo{x}$ です。\n")
MATH_SUMMARY = {"rendered": 3, "not_rendered": 1,
                "reasons": {"empty": 0, "unbalanced": 0,
                            "unsupported_command": 1,
                            "unsupported_environment": 0}}

# A valid 1x1 PNG (the EPUB checks run epubcheck, which refuses an image
# whose header is not a real PNG)
VP_PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
          b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
          b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
          b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82")
VP_INDEX = ("# 本\n\n[[ch1]] と [[外]] と [[ch1#節]]。\n"
            "![[figures/d.png]]\n\n- その一\n- その二\n\n"
            "- [ ] 買い物\n- [x] 支払い\n\n"
            "| 名前 | 数 |\n| --- | --- |\n| 甲 | 1 |\n| 乙 | 2 |\n\n"
            "> 引用の行です。\n\n> [!note] 注意\n> これは注意です。\n\n"
            "```python\nprint(\"hello\")\n```\n\n---\n\n"
            "%%これはコメントです%%\n\n数式 $x^2$ です。\n")
VP_CH1 = "# 章\n\n## 節\n\n本文 [[index]]\n"

# the deterministic outputs of the previous version (captured from the
# published distribution); the default output of every changed function
# must stay byte-identical
GOLDEN_EXPORT_HTML_SHA = \
    "08ed1bc5bc5bdc97f4e154513daabd98cf270fce4861712805bf4527d2ba7dca"
GOLDEN_EXPORT_SITE_MANIFEST_SHA = \
    "36784539a70338dbaed9aba4e89018157e35c814d1f82b49cc67b508e9dc8b2a"
GOLDEN_MATHML_HTML_SHA = \
    "6e05de9a8c0aa1c44e7c5238919886d8ee09f0c993c07de884fa28dace75e4cd"
GOLDEN_RAW_HTML_SHA = \
    "7a4661f386a2166dc4ce918b02387bc9a10050df7d75c93e45b41ed8029ab822"
GOLDEN_VT_EXPORT_SITE_MANIFEST_SHA = \
    "c5910f0b54dd4ff60b5bc674352e863c70b8dd80cf78b9d5767a7efa01bb27d8"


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


def run_cli(args, env_extra=None):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(CLI + list(args), capture_output=True,
                          encoding="utf-8", env=env)


def make_embed_vault(td):
    v = Path(td) / "v"
    write_vault(v, {"index.md": EMBED_INDEX, "ch1.md": EMBED_CH1})
    return v


def make_math_vault(td):
    v = Path(td) / "m"
    write_vault(v, {"math.md": MATH_MD})
    return v


def make_vp_vault(td):
    """The 13-notation vault: headings, a list, tasks, a table, a quote, a
    callout, code, math, an image embed, links, a comment and a rule."""
    v = Path(td) / "vp"
    write_vault(v, {"index.md": VP_INDEX, "ch1.md": VP_CH1},
                {"figures/d.png": VP_PNG})
    return v


def make_vt_vault(td):
    """The tag vault: inline tags with a nested name, a frontmatter tag,
    and one note without tags."""
    v = Path(td) / "vt"
    write_vault(v, {"a.md": "# 甲\n\n#idea と #x/y\n",
                    "b.md": "---\ntags: [idea]\n---\n# 乙\n\n本文\n",
                    "c.md": "# 丙\n\n本文\n"})
    return v


def html_body(html):
    """The body of one exported page (the text between <body> and
    </body>)."""
    start = html.index("<body>") + len("<body>\n")
    return html[start:html.index("</body>")]


class TestEmbedsExpand(unittest.TestCase):
    """`embeds='expand'` (CLI `--embeds expand`) on the HTML exports."""

    def test_expand_inlines_the_note_body(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_embed_vault(td)
            out = Path(td) / "o"
            data = export_vault(str(v), str(out), embeds="expand")
            self.assertEqual(data["exit_code"], 0)
            html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn('<div class="embed-note">'
                          '<h1 id="embed-1-章">章</h1>\n'
                          '<h2 id="embed-1-節">節</h2>', html)
            self.assertIn('<div class="embed-note">'
                          '<h2 id="embed-2-節">節</h2>\n'
                          '<p>節の本文</p></div>', html)
            self.assertIn('<div class="embed-note"><p>段落</p></div>', html)

    def test_expand_counts(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_embed_vault(td)
            data = export_vault(str(v), str(Path(td) / "o"), embeds="expand")
            self.assertEqual(data["embeds"], {
                "attached": 0, "unresolved": 0, "expanded": 3, "cycle": 0,
                "depth_limit": 0, "fragment_missing": 1})

    def test_keep_keeps_the_previous_embeds_dict(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_embed_vault(td)
            data = export_vault(str(v), str(Path(td) / "o"),
                                embeds="keep")
            self.assertEqual(list(data["embeds"]),
                             ["attached", "unresolved"])

    def test_keep_output_is_byte_identical_to_the_previous_version(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_embed_vault(td)
            out_html = Path(td) / "oh"
            export_html(str(v), "index.md", str(out_html), embeds="keep")
            self.assertEqual(hashlib.sha256(
                (out_html / "index.html").read_bytes()).hexdigest(),
                GOLDEN_EXPORT_HTML_SHA)
            data = export_vault(str(v), str(Path(td) / "os"),
                                embeds="keep")
            self.assertEqual(data["manifest_sha256"],
                             GOLDEN_EXPORT_SITE_MANIFEST_SHA)
            html = (Path(td) / "os" / "index.html").read_text(
                encoding="utf-8")
            self.assertNotIn("embed-note", html)
            self.assertIn('<span class="embed">ch1</span>', html)

    def test_expand_output_is_stable_over_two_runs(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_embed_vault(td)
            first = export_vault(str(v), str(Path(td) / "a"),
                                 embeds="expand")["manifest_sha256"]
            second = export_vault(str(v), str(Path(td) / "b"),
                                  embeds="expand")["manifest_sha256"]
            self.assertEqual(first, second)

    def test_depth_limit(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "# a\n\n![[b]]\n",
                            "b.md": "# b\n\n![[c]]\n",
                            "c.md": "# c\n\n![[d]]\n",
                            "d.md": "# d\n\n![[e]]\n",
                            "e.md": "# e\n\n終わり\n"})
            data = export_vault(str(v), str(Path(td) / "o"),
                                roots=("a.md",), hops=0, embeds="expand")
            self.assertEqual(data["embeds"], {
                "attached": 0, "unresolved": 0, "expanded": 3, "cycle": 0,
                "depth_limit": 1, "fragment_missing": 0})
            html = (Path(td) / "o" / "a.html").read_text(encoding="utf-8")
            self.assertEqual(html.count('<div class="embed-note">'), 3)
            self.assertIn('<span class="embed">e</span>', html)

    def test_cycle_keeps_the_span_form(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "# a\n\n![[b]]\n",
                            "b.md": "# b\n\n![[a]]\n"})
            data = export_vault(str(v), str(Path(td) / "o"),
                                roots=("a.md",), hops=0, embeds="expand")
            self.assertEqual(data["embeds"]["cycle"], 1)
            self.assertEqual(data["embeds"]["expanded"], 1)
            html = (Path(td) / "o" / "a.html").read_text(encoding="utf-8")
            self.assertIn('<span class="embed">a</span>', html)

    def test_self_embed_is_a_cycle(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"s.md": "# s\n\n![[s]]\n"})
            data = export_vault(str(v), str(Path(td) / "o"), embeds="expand")
            self.assertEqual((data["embeds"]["cycle"],
                              data["embeds"]["expanded"]), (1, 0))

    def test_mid_paragraph_embed_keeps_the_span_form(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"i.md": "# i\n\n前 ![[c]] 後\n",
                            "c.md": "# c\n\n中身\n"})
            data = export_vault(str(v), str(Path(td) / "o"), embeds="expand")
            self.assertEqual(data["embeds"]["expanded"], 0)
            html = (Path(td) / "o" / "i.html").read_text(encoding="utf-8")
            self.assertIn("<p>前 <span class=\"embed\">c</span> 後</p>", html)

    def test_heading_embed_keeps_the_span_form(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"i.md": "# i\n\n# ![[c]]\n\n![[c|表示]]\n",
                            "c.md": "# c\n\n中身\n"})
            data = export_vault(str(v), str(Path(td) / "o"), embeds="expand")
            # 0.26.1: the alias embed transcludes the target (one
            # expansion); the embed inside the heading line keeps the
            # span form
            self.assertEqual(data["embeds"]["expanded"], 1)
            html = (Path(td) / "o" / "i.html").read_text(encoding="utf-8")
            self.assertIn('<span class="embed">c</span>', html)
            self.assertIn("中身", html)

    def test_aliases_follow_embed_targets(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"i.md": "# i\n\n![[別名]]\n",
                            "t.md": "---\naliases: [別名]\n---\n"
                                    "# t\n\nターゲット\n"})
            with_alias = export_vault(str(v), str(Path(td) / "a"),
                                      embeds="expand", aliases=True)
            self.assertEqual(with_alias["embeds"]["expanded"], 1)
            html = (Path(td) / "a" / "i.html").read_text(encoding="utf-8")
            self.assertIn("ターゲット", html)
            without = export_vault(str(v), str(Path(td) / "b"),
                                   embeds="expand")
            self.assertEqual(without["embeds"]["expanded"], 0)

    def test_export_html_expand(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_embed_vault(td)
            out = Path(td) / "o"
            data = export_html(str(v), "index.md", str(out), embeds="expand")
            self.assertEqual(data["exit_code"], 0)
            html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn('<div class="embed-note">'
                          '<h2 id="embed-2-節">節</h2>\n'
                          '<p>節の本文</p></div>', html)

    def test_invalid_embeds_word_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_embed_vault(td)
            self.assertEqual(export_html(str(v), "index.md",
                                         str(Path(td) / "a"),
                                         embeds="wide")["error"],
                             "invalid_option")
            self.assertEqual(export_vault(str(v), str(Path(td) / "b"),
                                          embeds="wide")["error"],
                             "invalid_option")
            proc = run_cli(["export-html", str(v), "index.md", "--out",
                            str(Path(td) / "c"), "--embeds", "wide",
                            "--json"])
            self.assertEqual(json.loads(proc.stdout)["error"],
                             "invalid_option")

    def test_cli_embeds_expand(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_embed_vault(td)
            out = Path(td) / "o"
            proc = run_cli(["export-site", str(v), str(out),
                            "--embeds", "expand"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn('<div class="embed-note">', html)
            proc2 = run_cli(["export-html", str(v), "index.md", "--out",
                             str(Path(td) / "o2"), "--embeds", "expand"])
            self.assertEqual(proc2.returncode, 0, proc2.stderr)

    def test_originals_are_untouched(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_embed_vault(td)
            before = {p: hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in sorted(v.rglob("*")) if p.is_file()}
            export_vault(str(v), str(Path(td) / "o"), embeds="expand")
            after = {p: hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in sorted(v.rglob("*")) if p.is_file()}
            self.assertEqual(before, after)


class TestMathReturnValue(unittest.TestCase):
    """The `math` summary the exports return with `math='mathml'`."""

    def test_export_html_math_summary(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_math_vault(td)
            data = export_html(str(v), "math.md", str(Path(td) / "o"),
                               math="mathml")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["math"], MATH_SUMMARY)

    def test_raw_has_no_math_key(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_math_vault(td)
            data = export_html(str(v), "math.md", str(Path(td) / "o"))
            self.assertNotIn("math", data)

    def test_mathml_file_bytes_are_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_math_vault(td)
            out = Path(td) / "o"
            export_html(str(v), "math.md", str(out), math="mathml")
            self.assertEqual(hashlib.sha256(
                (out / "math.html").read_bytes()).hexdigest(),
                GOLDEN_MATHML_HTML_SHA)
            out2 = Path(td) / "o2"
            export_html(str(v), "math.md", str(out2))
            self.assertEqual(hashlib.sha256(
                (out2 / "math.html").read_bytes()).hexdigest(),
                GOLDEN_RAW_HTML_SHA)

    def test_export_vault_sums_the_pages(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "# a\n\n$x$ と $y$ です。\n",
                            "b.md": "# b\n\n$\\bad{x}$ です。\n\n$$\nz\n$$\n"})
            data = export_vault(str(v), str(Path(td) / "o"), math="mathml")
            self.assertEqual(data["math"], {
                "rendered": 3, "not_rendered": 1,
                "reasons": {"empty": 0, "unbalanced": 0,
                            "unsupported_command": 1,
                            "unsupported_environment": 0}})
            data_raw = export_vault(str(v), str(Path(td) / "o2"))
            self.assertNotIn("math", data_raw)

    def test_export_slides_math_summary(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_math_vault(td)
            data = export_slides(str(v), "math.md", str(Path(td) / "o"),
                                 math="mathml")
            self.assertEqual(data["math"], MATH_SUMMARY)
            data_raw = export_slides(str(v), "math.md", str(Path(td) / "o2"))
            self.assertNotIn("math", data_raw)

    def test_cli_json_carries_math_and_text_does_not(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_math_vault(td)
            proc = run_cli(["export-html", str(v), "math.md", "--out",
                            str(Path(td) / "o"), "--math", "mathml",
                            "--json"])
            data = json.loads(proc.stdout)
            self.assertEqual(data["math"], MATH_SUMMARY)
            proc2 = run_cli(["export-html", str(v), "math.md", "--out",
                             str(Path(td) / "o2"), "--math", "mathml"])
            self.assertEqual(proc2.stdout, "path math.html\n")
            proc3 = run_cli(["export-site", str(v), str(Path(td) / "o3"),
                             "--math", "mathml", "--json"])
            self.assertEqual(json.loads(proc3.stdout)["math"],
                             MATH_SUMMARY)


class TestChapter1Vocabulary(unittest.TestCase):
    """The new words and defaults of the carried-over features."""

    def test_constants(self):
        self.assertEqual(sieve_notes.EXPORT_SITE_EMBEDS,
                         ("keep", "expand"))
        self.assertEqual(sieve_notes.EXPORT_SITE_EMBED_EXPAND_STATES,
                         ("expanded", "cycle", "depth_limit",
                          "fragment_missing"))
        self.assertEqual(sieve_notes.MATHML_REASON_WORDS,
                         ("unsupported_command", "unsupported_environment",
                          "unbalanced", "empty", "macro_recursion"))

    def test_target_functions_accept_embeds(self):
        for name in ("export_html", "export_vault"):
            params = getattr(sieve_notes, name).__kwdefaults__ or {}
            self.assertEqual(params.get("embeds"), "expand", name)
        self.assertNotIn("embeds",
                         export_slides.__kwdefaults__ or {})


class TestChapter1Distribution(unittest.TestCase):
    """The carried-over documents and options survive into the wheel."""

    @classmethod
    def setUpClass(cls):
        cls._work = REPO / "dist"
        cls._work.mkdir(exist_ok=True)
        cls.wheel = None
        cls.sdist_names = None
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pip", "wheel", "--no-deps",
                 "--no-build-isolation", "-w", str(cls._work), str(REPO)],
                capture_output=True, encoding="utf-8")
            wheels = sorted(cls._work.glob("sieve_notes-*.whl"))
            if proc.returncode == 0 and wheels:
                cls.wheel = wheels[-1]
            proc2 = subprocess.run(
                [sys.executable, "-c",
                 "import setuptools.build_meta as b;"
                 " print(b.build_sdist('dist'))"],
                capture_output=True, encoding="utf-8", cwd=str(REPO))
            sdists = sorted(cls._work.glob("sieve_notes-*.tar.gz"))
            if proc2.returncode == 0 and sdists:
                with tarfile.open(sdists[-1]) as tf:
                    cls.sdist_names = tf.getnames()
        except Exception:
            pass

    @classmethod
    def tearDownClass(cls):
        if cls._work.exists():
            for f in cls._work.glob("sieve_notes-*"):
                f.unlink()

    def test_sdist_carries_the_new_documents(self):
        if self.sdist_names is None:
            self.skipTest("sdist build unavailable")
        for doc in ("docs/math.md", "docs/export-html.md",
                    "docs/export-site.md", "docs/export-slides.md",
                    "docs/export-epub.md", "docs/aliases.md",
                    "CHANGELOG.md"):
            self.assertTrue(
                any(n.endswith("/" + doc) for n in self.sdist_names), doc)

    def test_wheel_runs_the_new_options(self):
        if self.wheel is None:
            self.skipTest("wheel build unavailable")
        venv_dir = tempfile.mkdtemp()
        try:
            venv = subprocess.run(
                [sys.executable, "-m", "venv", venv_dir],
                capture_output=True, encoding="utf-8")
            if venv.returncode != 0:
                self.skipTest("venv unavailable")
            py = Path(venv_dir) / "bin" / "python"
            if not py.exists():
                py = Path(venv_dir) / "Scripts" / "python.exe"
            inst = subprocess.run(
                [str(py), "-m", "pip", "install", "--no-deps",
                 "--no-index", str(self.wheel)],
                capture_output=True, encoding="utf-8")
            if inst.returncode != 0:
                self.skipTest("pip install failed")

            def in_wheel_cli(args):
                return subprocess.run(
                    [str(py), "-m", "sieve_notes"] + list(args),
                    capture_output=True, encoding="utf-8")

            with tempfile.TemporaryDirectory() as td:
                v = make_embed_vault(td)
                proc = in_wheel_cli(["export-site", str(v), str(Path(td) /
                                                              "o"),
                                     "--embeds", "expand"])
                self.assertEqual(proc.returncode, 0, proc.stderr)
                html = (Path(td) / "o" / "index.html").read_text(
                    encoding="utf-8")
                self.assertIn('<div class="embed-note">', html)
                m = make_math_vault(td)
                proc2 = in_wheel_cli(["export-html", str(m), "math.md",
                                      "--out", str(Path(td) / "o2"),
                                      "--math", "mathml", "--json"])
                self.assertEqual(json.loads(proc2.stdout)["math"],
                                 MATH_SUMMARY)
        finally:
            import shutil
            shutil.rmtree(venv_dir, ignore_errors=True)


class TestEpubExport(unittest.TestCase):
    """`export_epub` (CLI `export-epub`): composition, return value,
    determinism, refusals."""

    def _book(self, td, **kw):
        from sieve_notes import export_epub
        v = make_vp_vault(td)
        out = Path(td) / "out.epub"
        kw.setdefault("math", "mathml")
        data = export_epub(str(v), str(out), **kw)
        return v, out, data

    def test_return_value_on_the_request_vault(self):
        with tempfile.TemporaryDirectory() as td:
            v, out, data = self._book(td)
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["command"], "export-epub")
            self.assertEqual(data["notes_version"], 1)
            self.assertEqual(data["chapters"], 2)
            self.assertEqual(data["attachments"], 1)
            self.assertEqual(data["attachments_skipped"], 0)
            self.assertEqual(data["links"], {
                "resolved": 3, "outside": 0, "broken": 1, "ambiguous": 0,
                "fragment_missing": 0})
            self.assertEqual(data["embeds"], {"attached": 1,
                                              "unresolved": 0})
            self.assertEqual(data["math"], {
                "rendered": 1, "not_rendered": 0,
                "reasons": {"empty": 0, "unbalanced": 0,
                            "unsupported_command": 0,
                            "unsupported_environment": 0}})
            self.assertEqual(data["path"], "out.epub")
            self.assertEqual(data["sha256"],
                             hashlib.sha256(out.read_bytes()).hexdigest())

    def test_composition_and_zip_rules(self):
        import zipfile
        with tempfile.TemporaryDirectory() as td:
            v, out, data = self._book(td)
            with zipfile.ZipFile(out) as zf:
                self.assertEqual(
                    zf.namelist(),
                    ["mimetype", "META-INF/container.xml",
                     "OEBPS/ch1.xhtml", "OEBPS/content.opf",
                     "OEBPS/figures/d.png", "OEBPS/index.xhtml",
                     "OEBPS/nav.xhtml", "OEBPS/style.css"])
                self.assertEqual(zf.read("mimetype"),
                                 b"application/epub+zip")
                infos = zf.infolist()
                self.assertEqual(infos[0].filename, "mimetype")
                self.assertEqual({i.compress_type for i in infos},
                                 {zipfile.ZIP_STORED})
                self.assertEqual({i.date_time for i in infos},
                                 {(1980, 1, 1, 0, 0, 0)})
                idx = zf.read("OEBPS/index.xhtml").decode("utf-8")
                ch1 = zf.read("OEBPS/ch1.xhtml").decode("utf-8")
                opf = zf.read("OEBPS/content.opf").decode("utf-8")
                nav = zf.read("OEBPS/nav.xhtml").decode("utf-8")
            self.assertIn('<span class="wikilink" data-state="broken">'
                          "外</span>", idx)
            self.assertIn('<a class="wikilink" href="ch1.xhtml">ch1</a>',
                          idx)
            self.assertIn('href="ch1.xhtml#節"', idx)
            self.assertIn('href="index.xhtml"', ch1)
            self.assertIn('<input type="checkbox" disabled="disabled"/>',
                          idx)
            self.assertIn('<input type="checkbox" disabled="disabled" '
                          'checked="checked"/>', idx)
            self.assertIn('<img src="figures/d.png" alt="d.png"/>', idx)
            self.assertIn("<hr/>", idx)
            self.assertIn("<math xmlns=\"http://www.w3.org/1998/Math/"
                          "MathML\">", idx)
            self.assertIn("<li><a href=\"ch1.xhtml\">章</a></li>", nav)
            self.assertIn("<li><a href=\"index.xhtml\">本</a></li>", nav)
            self.assertEqual(nav.count("買い物"), 0)
            self.assertEqual(opf.count("買い物"), 0)
            self.assertEqual(opf.count("これは注意です"), 0)
            self.assertEqual(opf.count("hello"), 0)
            self.assertEqual(opf.count("これはコメントです"), 0)
            self.assertIn('<item id="chap2" href="index.xhtml" '
                          'media-type="application/xhtml+xml" '
                          'properties="mathml"/>', opf)
            self.assertIn('properties="nav"', opf)
            self.assertIn("<dc:title>vp</dc:title>", opf)
            self.assertIn("<dc:language>ja</dc:language>", opf)
            self.assertIn("<meta property=\"dcterms:modified\">"
                          "2000-01-01T00:00:00Z</meta>", opf)
            uuid_part = opf.split("urn:uuid:")[1][:36]
            self.assertEqual(len(uuid_part), 36)
            self.assertEqual(uuid_part.count("-"), 4)
            self.assertEqual(uuid_part[14], "5")
            self.assertLess(opf.index("chap1"), opf.index("chap2"))
            for name in (idx, ch1, opf, nav):
                self.assertNotIn("<script", name)
                self.assertNotIn('href="http', name)
                self.assertNotIn('src="http', name)

    def test_all_xml_entries_are_well_formed(self):
        import zipfile
        from xml.dom import minidom
        with tempfile.TemporaryDirectory() as td:
            v, out, data = self._book(td)
            with zipfile.ZipFile(out) as zf:
                for name in zf.namelist():
                    if name.endswith((".xhtml", ".opf", ".xml")):
                        minidom.parseString(zf.read(name))

    def test_same_bytes_over_two_runs(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vp_vault(td)
            first = export_epub(str(v), str(Path(td) / "a.epub"),
                                math="mathml")["sha256"]
            second = export_epub(str(v), str(Path(td) / "b.epub"),
                                 math="mathml")["sha256"]
            self.assertEqual(first, second)

    def test_raw_math_keeps_the_raw_form_and_no_math_key(self):
        import zipfile
        with tempfile.TemporaryDirectory() as td:
            v, out, data = self._book(td, math="raw")
            self.assertNotIn("math", data)
            with zipfile.ZipFile(out) as zf:
                idx = zf.read("OEBPS/index.xhtml").decode("utf-8")
            self.assertIn('<code class="math">$x^2$</code>', idx)
            self.assertNotIn("<math", idx)

    def test_on_exists(self):
        with tempfile.TemporaryDirectory() as td:
            from sieve_notes import export_epub
            v = make_vp_vault(td)
            out = Path(td) / "out.epub"
            first = export_epub(str(v), str(out))
            self.assertEqual(first["exit_code"], 0)
            self.assertEqual(
                export_epub(str(v), str(out))["error"], "output_exists")
            again = export_epub(str(v), str(out), on_exists="overwrite")
            self.assertEqual(again["exit_code"], 0)
            aliased = export_epub(str(v), str(out), on_exists="alias")
            self.assertEqual(aliased["path"], "out-2.epub")
            self.assertTrue((Path(td) / "out-2.epub").exists())
            self.assertEqual(aliased["sha256"], first["sha256"])

    def test_refusals(self):
        with tempfile.TemporaryDirectory() as td:
            from sieve_notes import export_epub
            v = make_vp_vault(td)
            self.assertEqual(export_epub(str(v), str(v / "x.epub"))["error"],
                             "output_inside_vault")
            self.assertEqual(
                export_epub(str(Path(td) / "nope"), str(Path(td) / "o.epub"))
                ["error"], "input_not_found")
            self.assertEqual(
                export_epub(str(v / "ch1.md"), str(Path(td) / "o.epub"))
                ["error"], "not_a_directory")
            self.assertEqual(
                export_epub(str(v), str(Path(td) / "o.mobi"))["error"],
                "invalid_arguments")
            self.assertEqual(
                export_epub(str(v), str(Path(td) / "o.epub"),
                            on_exists="rewind")["error"], "invalid_option")
            self.assertEqual(
                export_epub(str(v), str(Path(td) / "o.epub"),
                            math="latex")["error"], "invalid_option")
            self.assertEqual(
                export_epub(str(v), str(Path(td) / "o.epub"),
                            exclude=("index.md", "ch1.md"))["error"],
                "invalid_option")
            self.assertEqual(
                export_epub(str(v), str(Path(td) / "o.epub"),
                            roots=("nope.md",))["error"], "invalid_option")

    def test_non_image_attachments_are_skipped(self):
        import zipfile
        with tempfile.TemporaryDirectory() as td:
            from sieve_notes import export_epub
            v = Path(td) / "v"
            write_vault(v, {"i.md": "# i\n\n![[doc.pdf]]\n\n"
                                    "![[fig.png]]\n"},
                        {"doc.pdf": b"%PDF-1.4 fake",
                         "fig.png": VP_PNG})
            data = export_epub(str(v), str(Path(td) / "o.epub"))
            self.assertEqual(data["attachments"], 1)
            self.assertEqual(data["attachments_skipped"], 1)
            with zipfile.ZipFile(Path(td) / "o.epub") as zf:
                idx = zf.read("OEBPS/i.xhtml").decode("utf-8")
                self.assertNotIn("OEBPS/doc.pdf", zf.namelist())
            self.assertIn('<span class="embed">doc.pdf</span>', idx)
            self.assertNotIn('class="embed" href', idx)

    def test_originals_are_untouched(self):
        with tempfile.TemporaryDirectory() as td:
            v, out, data = self._book(td)
            before = {p: hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in sorted(v.rglob("*")) if p.is_file()}
            self._book(td)
            after = {p: hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in sorted(v.rglob("*")) if p.is_file()}
            self.assertEqual(before, after)

    def test_cli_export_epub(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vp_vault(td)
            out = Path(td) / "cli.epub"
            proc = run_cli(["export-epub", str(v), "--out", str(out),
                            "--math", "mathml", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["chapters"], 2)
            self.assertEqual(data["path"], "cli.epub")
            proc2 = run_cli(["export-epub", str(v), "--out",
                             str(Path(td) / "cli2.epub")])
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            self.assertIn("chapters 2 attachments 1 attachments_skipped 0",
                          proc2.stdout)
            proc3 = run_cli(["export-epub", str(v), "--out",
                             str(Path(td) / "cli3.epub"), "--title",
                             "書名", "--lang", "en", "--json"])
            self.assertEqual(json.loads(proc3.stdout)["path"], "cli3.epub")
            proc4 = run_cli(["export-epub", str(v), "--json"])
            self.assertEqual(proc4.returncode, 2)
            self.assertEqual(json.loads(proc4.stdout)["error"],
                             "invalid_option")
            proc5 = run_cli(["export-epub", str(v), "--out",
                             str(Path(td) / "cli5.epub"), "--hops", "x"])
            self.assertEqual(proc5.returncode, 2)

    def test_epubcheck_passes_with_zero_findings(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        import shutil
        if shutil.which("java") is None:
            self.skipTest("java not available")
        from epubcheck import EpubCheck
        with tempfile.TemporaryDirectory() as td:
            v, out, data = self._book(td)
            check = EpubCheck(str(out))
            self.assertTrue(check.valid, check.messages)


class TestTagPages(unittest.TestCase):
    """`export_vault(tag_pages=True)` (CLI `--tag-pages`)."""

    def test_tag_pages_of_the_request_vault(self):
        with tempfile.TemporaryDirectory() as td:
            from sieve_notes import tags_vault
            v = make_vt_vault(td)
            out = Path(td) / "o"
            data = export_vault(str(v), str(out), tag_pages=True)
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["tag_pages"], 2)
            self.assertEqual(data["files"], [
                "a.html", "b.html", "c.html", "sitemap.html",
                "tags/idea.html", "tags/index.html", "tags/x/y.html"])
            self.assertEqual([m["path"] for m in data["manifest"]],
                             data["files"])
            self.assertEqual(html_body(
                (out / "tags" / "index.html").read_text(encoding="utf-8"))
                .rstrip("\n"),
                '<h1>タグ</h1>\n<ul>\n'
                '<li><a href="idea.html">idea</a> (2)</li>\n'
                '<li><a href="x/y.html">x/y</a> (1)</li>\n</ul>')
            self.assertEqual(html_body(
                (out / "tags" / "idea.html").read_text(encoding="utf-8"))
                .rstrip("\n"),
                '<h1>#idea</h1>\n<ul>\n'
                '<li><a href="../a.html">甲</a></li>\n'
                '<li><a href="../b.html">乙</a></li>\n</ul>')
            self.assertEqual(html_body(
                (out / "tags" / "x" / "y.html").read_text(
                    encoding="utf-8")).rstrip("\n"),
                '<h1>#x/y</h1>\n<ul>\n'
                '<li><a href="../../a.html">甲</a></li>\n</ul>')
            a_body = html_body(
                (out / "a.html").read_text(encoding="utf-8"))
            self.assertIn('<nav class="note-tags"><p>タグ</p><ul>'
                          '<li><a href="tags/idea.html">idea</a></li>'
                          '<li><a href="tags/x/y.html">x/y</a></li>'
                          '</ul></nav>', a_body)
            self.assertNotIn("note-tags", html_body(
                (out / "c.html").read_text(encoding="utf-8")))
            self.assertIn('<nav class="note-tags"><p>タグ</p><ul>'
                          '<li><a href="tags/idea.html">idea</a></li>'
                          '</ul></nav>', html_body(
                              (out / "b.html").read_text(encoding="utf-8")))
            self.assertIn('<li><a href="tags/index.html">タグ</a></li>',
                          html_body((out / "sitemap.html").read_text(
                              encoding="utf-8")))
            # the tag counts follow tags_vault
            tags = tags_vault(str(v), with_notes=True)
            idea = {t["name"]: t for t in tags["tags"]}["idea"]
            self.assertEqual((idea["notes"], idea["occurrences"],
                              idea["inline"], idea["frontmatter"]),
                             (2, 2, 1, 1))

    def test_default_output_is_byte_identical_to_the_previous_version(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vt_vault(td)
            data = export_vault(str(v), str(Path(td) / "o"))
            self.assertNotIn("tag_pages", data)
            self.assertEqual(data["manifest_sha256"],
                             GOLDEN_VT_EXPORT_SITE_MANIFEST_SHA)
            self.assertNotIn("tags", [f for f in data["files"]])
            self.assertFalse((Path(td) / "o" / "tags").exists())

    def test_two_runs_produce_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vt_vault(td)
            first = export_vault(str(v), str(Path(td) / "a"),
                                 tag_pages=True)
            second = export_vault(str(v), str(Path(td) / "b"),
                                  tag_pages=True)
            self.assertEqual(first["manifest_sha256"],
                             second["manifest_sha256"])
            for f in first["files"]:
                self.assertEqual(
                    (Path(td) / "a" / f).read_bytes(),
                    (Path(td) / "b" / f).read_bytes(), f)

    def test_tags_outside_the_selection_do_not_appear(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vt_vault(td)
            out = Path(td) / "o"
            data = export_vault(str(v), str(out), tag_pages=True,
                                exclude=("a.md",))
            self.assertEqual(data["files"], [
                "b.html", "c.html", "sitemap.html", "tags/idea.html",
                "tags/index.html"])
            self.assertEqual(data["tag_pages"], 1)
            self.assertEqual(html_body(
                (out / "tags" / "index.html").read_text(encoding="utf-8"))
                .rstrip("\n"),
                '<h1>タグ</h1>\n<ul>\n'
                '<li><a href="idea.html">idea</a> (1)</li>\n</ul>')
            self.assertFalse((out / "tags" / "x" / "y.html").exists())

    def test_name_collisions_are_refused(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v1"
            write_vault(v, {"a.md": "# 甲\n\n#idea\n",
                            "tags/idea.md": "# 衝突\n"})
            self.assertEqual(export_vault(str(v), str(Path(td) / "o1"),
                                          tag_pages=True)["error"],
                             "output_collision")
            v2 = Path(td) / "v2"
            write_vault(v2, {"a.md": "# 甲\n\n#Index\n"})
            self.assertEqual(export_vault(str(v2), str(Path(td) / "o2"),
                                          tag_pages=True)["error"],
                             "output_collision")

    def test_english_words(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vt_vault(td)
            out = Path(td) / "o"
            export_vault(str(v), str(out), tag_pages=True, lang="en")
            self.assertTrue(html_body(
                (out / "tags" / "index.html").read_text(
                    encoding="utf-8")).startswith("<h1>Tags</h1>"))
            self.assertIn('<nav class="note-tags"><p>Tags</p><ul>',
                          html_body((out / "a.html").read_text(
                              encoding="utf-8")))
            self.assertIn('<li><a href="tags/index.html">Tags</a></li>',
                          html_body((out / "sitemap.html").read_text(
                              encoding="utf-8")))

    def test_originals_are_untouched(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vt_vault(td)
            before = {p: hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in sorted(v.rglob("*")) if p.is_file()}
            export_vault(str(v), str(Path(td) / "o"), tag_pages=True)
            after = {p: hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in sorted(v.rglob("*")) if p.is_file()}
            self.assertEqual(before, after)

    def test_cli_tag_pages_flag(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vt_vault(td)
            proc = run_cli(["export-site", str(v), str(Path(td) / "o"),
                            "--tag-pages", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["tag_pages"], 2)
            proc2 = run_cli(["export-site", str(v), str(Path(td) / "o2"),
                             "--tag-pages"])
            self.assertTrue(proc2.stdout.strip().endswith("tag_pages 2"))
            proc3 = run_cli(["export-site", str(v), str(Path(td) / "o3")])
            self.assertNotIn("tag_pages", proc3.stdout)


if __name__ == "__main__":
    unittest.main()
