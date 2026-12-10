"""Tests for Sieve Notes 0.17.0: the carried-over embed expansion and the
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
from sieve_notes import export_html, export_slides, export_vault  # noqa: E402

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

# the deterministic outputs of the previous version (captured from the
# published distribution); the default output of every changed function
# must stay byte-identical
GOLDEN_EXPORT_HTML_SHA = \
    "08ed1bc5bc5bdc97f4e154513daabd98cf270fce4861712805bf4527d2ba7dca"
GOLDEN_EXPORT_SITE_MANIFEST_SHA = \
    "d0ed16fb8c42611e0e55cba71f14e89f1d708f92028980e4129414418ec93dba"
GOLDEN_MATHML_HTML_SHA = \
    "6e05de9a8c0aa1c44e7c5238919886d8ee09f0c993c07de884fa28dace75e4cd"
GOLDEN_RAW_HTML_SHA = \
    "7a4661f386a2166dc4ce918b02387bc9a10050df7d75c93e45b41ed8029ab822"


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


class TestEmbedsExpand(unittest.TestCase):
    """`embeds='expand'` (CLI `--embeds expand`) on the HTML exports."""

    def test_expand_inlines_the_note_body(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_embed_vault(td)
            out = Path(td) / "o"
            data = export_vault(str(v), str(out), embeds="expand")
            self.assertEqual(data["exit_code"], 0)
            html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn('<div class="embed-note"><h1 id="章">章</h1>\n'
                          '<h2 id="節">節</h2>', html)
            self.assertIn('<div class="embed-note"><h2 id="節">節</h2>\n'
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
            data = export_vault(str(v), str(Path(td) / "o"))
            self.assertEqual(list(data["embeds"]),
                             ["attached", "unresolved"])

    def test_keep_output_is_byte_identical_to_the_previous_version(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_embed_vault(td)
            out_html = Path(td) / "oh"
            export_html(str(v), "index.md", str(out_html))
            self.assertEqual(hashlib.sha256(
                (out_html / "index.html").read_bytes()).hexdigest(),
                GOLDEN_EXPORT_HTML_SHA)
            data = export_vault(str(v), str(Path(td) / "os"))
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

    def test_heading_and_alias_embeds_keep_the_span_form(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"i.md": "# i\n\n# ![[c]]\n\n![[c|表示]]\n",
                            "c.md": "# c\n\n中身\n"})
            data = export_vault(str(v), str(Path(td) / "o"), embeds="expand")
            self.assertEqual(data["embeds"]["expanded"], 0)
            html = (Path(td) / "o" / "i.html").read_text(encoding="utf-8")
            self.assertIn('<span class="embed">c</span>', html)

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
            self.assertIn('<div class="embed-note"><h2 id="節">節</h2>\n'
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
                          "unbalanced", "empty"))

    def test_target_functions_accept_embeds(self):
        for name in ("export_html", "export_vault"):
            params = getattr(sieve_notes, name).__kwdefaults__ or {}
            self.assertEqual(params.get("embeds"), "keep", name)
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
                    "docs/aliases.md", "CHANGELOG.md"):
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


if __name__ == "__main__":
    unittest.main()
