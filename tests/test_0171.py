"""Tests for Sieve Notes 0.20.0: the two fixes of the embed expansion
(the heading id prefix and the keep form of unexpanded embeds)."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402
from sieve_notes import export_html, export_vault  # noqa: E402

CLI = [sys.executable, str(REPO / "sieve_notes.py")]

# A valid 1x1 PNG (the counts are unaffected by the image bytes).
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
       b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
       b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82")

VE_PLAN = "# 計画\n\n本文A\n\n## 進め方\n\n手順1\n\n段落 ^blk1\n"
VE_INDEX = ("# 親\n\n![[ideas/plan]]\n\n![[ideas/plan#進め方]]\n\n"
            "![[ideas/plan#^blk1]]\n\n![[figures/d.png|300]]\n\n"
            "![[figures/d.png|300x200]]\n\n![[figures/d.png|代替文]]\n\n"
            "![[missing]]\n")
VC_A = "# A\n\n![[B]]\n\n![[A]]\n\n![[B#無い]]\n\n![[B#^zz]]\n"
VC_B = "# B\n\n![[C]]\n\n本文B\n"
VC_C = "# C\n\n![[D]]\n\n本文C\n"
VC_D = "# D\n\n![[E]]\n\n本文D\n"
VC_E = "# E\n\n本文E ![[A]]\n"

# The deterministic outputs of 0.17.0 (captured from the published
# distribution); the keep output must stay byte-identical.
GOLDEN_VE_KEEP_SHA = \
    "89a71309dd701c7953c602850cbcdc5017f21c00c1e5fbd7dcfc3738971f8f76"
GOLDEN_VC_KEEP_SHA = \
    "6387045abdb88b0b0639da17615f26f137cdf08f9e44fecf96ae47b3069a96ce"
GOLDEN_VC_KEEP_MANIFEST = \
    "d3a21d65a1c897dd620260c83acaf8de2e669d69ee9fd15494c2cf345f6c8ac8"
GOLDEN_VE_KEEP_MANIFEST = \
    "1f6ac3bb0a5af14a06a3df4b20cee1cadbc34137c45e1e86da11c7c1ac36b474"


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


def run_cli(args):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    return subprocess.run(CLI + list(args), capture_output=True,
                          encoding="utf-8", env=env)


def make_ve(td):
    v = Path(td) / "ve"
    write_vault(v, {"index.md": VE_INDEX, "ideas/plan.md": VE_PLAN},
                {"figures/d.png": PNG})
    return v


def make_vc(td):
    v = Path(td) / "vc"
    write_vault(v, {"A.md": VC_A, "B.md": VC_B, "C.md": VC_C,
                    "D.md": VC_D, "E.md": VC_E})
    return v


def html_body(html):
    start = html.index("<body>") + len("<body>\n")
    return html[start:html.index("</body>")]


def without_embed_divs(lines):
    """The lines that stay when every `<div class="embed-note">...</div>`
    block (nested ones included) is removed."""
    out = []
    depth = 0
    for line in lines:
        opens = line.count('<div class="embed-note">')
        closes = line.count("</div>")
        if depth == 0:
            if opens:
                depth += opens - closes
                continue
            out.append(line)
        else:
            depth += opens - closes
            if depth < 0:
                depth = 0
    return out


class TestExpandedHeadingIds(unittest.TestCase):
    """The `embed-N-` prefix of the heading ids inside an expanded body."""

    def test_the_request_vault_expected_output(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_ve(td)
            out = Path(td) / "o"
            export_html(str(v), "index.md", str(out), embeds="expand")
            b = html_body((out / "index.html").read_text(
                encoding="utf-8"))
            self.assertIn(
                '<div class="embed-note"><h1 id="embed-1-計画">計画</h1>\n'
                '<p>本文A</p>\n<h2 id="embed-1-進め方">進め方</h2>\n'
                '<p>手順1</p>\n<p id="embed-1-blk-blk1">段落</p></div>', b)
            self.assertIn(
                '<div class="embed-note">'
                '<h2 id="embed-2-進め方">進め方</h2>\n<p>手順1</p>\n'
                '<p id="embed-2-blk-blk1">段落</p></div>', b)
            self.assertIn('<div class="embed-note"><p>段落</p></div>', b)
            self.assertIn('<h1 id="親">親</h1>', b)

    def test_no_duplicate_ids_on_the_expanded_page(self):
        with tempfile.TemporaryDirectory() as td:
            for maker in (make_ve, make_vc):
                v = maker(td)
                out = Path(td) / ("o-" + v.name)
                export_html(str(v), "index.md" if v.name == "ve" else "A.md",
                            str(out), embeds="expand")
                html = (out / ("index.html" if v.name == "ve" else "A.html")
                        ).read_text(encoding="utf-8")
                ids = re.findall(r'id="([^"]*)"', html)
                self.assertEqual(len(ids), len(set(ids)), sorted(ids))

    def test_the_nested_chain_numbers_parent_first(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vc(td)
            out = Path(td) / "o"
            export_html(str(v), "A.md", str(out), embeds="expand")
            b = html_body((out / "A.html").read_text(encoding="utf-8"))
            self.assertIn('<div class="embed-note">'
                          '<h1 id="embed-1-B">B</h1>', b)
            self.assertIn('<div class="embed-note">'
                          '<h1 id="embed-2-C">C</h1>', b)
            self.assertIn('<div class="embed-note">'
                          '<h1 id="embed-3-D">D</h1>', b)
            self.assertNotIn('id="embed-4-', b)

    def test_keep_page_heading_ids_are_untouched(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_ve(td)
            out = Path(td) / "o"
            export_html(str(v), "index.md", str(out), embeds="expand")
            html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn('<h1 id="親">親</h1>', html)
            self.assertNotIn('id="embed-', html.split("</h1>\n")[0])


class TestUnexpandedEmbedsKeepForm(unittest.TestCase):
    """An embed that does not expand carries the same `<p>` form as
    `keep`; only expanded embeds become `<div class="embed-note">`."""

    def test_images_and_missing_target_in_the_request_vault(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_ve(td)
            out = Path(td) / "o"
            export_html(str(v), "index.md", str(out), embeds="expand")
            b = html_body((out / "index.html").read_text(
                encoding="utf-8"))
            self.assertIn(
                '<p><img src="figures/d.png" alt="d.png" width="300"></p>',
                b)
            self.assertIn('<p><img src="figures/d.png" alt="d.png" '
                          'width="300" height="200"></p>', b)
            self.assertIn('<p><img src="figures/d.png" alt="代替文"></p>', b)
            self.assertIn('<p><span class="embed">missing</span></p>', b)

    def test_the_request_vault_non_div_lines_equal_keep(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_ve(td)
            out_keep = Path(td) / "keep"
            out_exp = Path(td) / "exp"
            export_html(str(v), "index.md", str(out_keep), embeds="keep")
            export_html(str(v), "index.md", str(out_exp), embeds="expand")
            keep_lines = html_body((out_keep / "index.html").read_text(
                encoding="utf-8")).split("\n")
            exp_lines = html_body((out_exp / "index.html").read_text(
                encoding="utf-8")).split("\n")
            # the keep lines of the embeds that expanded
            expanded_keep = {line for line in keep_lines
                             if line.startswith('<p><span class="embed">'
                                                'ideas/plan')}
            self.assertEqual(len(expanded_keep), 3)
            self.assertEqual(without_embed_divs(exp_lines),
                             [line for line in keep_lines
                              if line not in expanded_keep])

    def test_the_chain_vault_non_div_lines_equal_keep(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vc(td)
            out_keep = Path(td) / "keep"
            out_exp = Path(td) / "exp"
            export_html(str(v), "A.md", str(out_keep), embeds="keep")
            export_html(str(v), "A.md", str(out_exp), embeds="expand")
            keep_lines = html_body((out_keep / "A.html").read_text(
                encoding="utf-8")).split("\n")
            exp_lines = html_body((out_exp / "A.html").read_text(
                encoding="utf-8")).split("\n")
            expanded_keep = {'<p><span class="embed">B</span></p>'}
            self.assertEqual(without_embed_divs(exp_lines),
                             [line for line in keep_lines
                              if line not in expanded_keep])

    def test_cycle_depth_and_fragments_in_the_chain_vault(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vc(td)
            out = Path(td) / "o"
            export_html(str(v), "A.md", str(out), embeds="expand")
            b = html_body((out / "A.html").read_text(encoding="utf-8"))
            self.assertIn('<p><span class="embed">E</span></p>', b)
            self.assertIn('<p><span class="embed">A</span></p>', b)
            self.assertIn('<p><span class="embed">B#無い</span></p>', b)
            self.assertIn('<p><span class="embed">B#^zz</span></p>', b)
            # the source line of the expansion stays absent
            self.assertNotIn("embed-src", b)

    def test_the_embeds_counts_of_the_chain_vault_are_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vc(td)
            data = export_vault(str(v), str(Path(td) / "o"),
                                embeds="expand")
            self.assertEqual(data["embeds"], {
                "attached": 0, "unresolved": 0, "expanded": 9, "cycle": 1,
                "depth_limit": 1, "fragment_missing": 2})


class TestKeepStaysByteIdentical(unittest.TestCase):
    """The `keep` output of every touched function stays the 0.17.0
    bytes (two runs)."""

    def test_keep_export_html_sha(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_ve(td)
            out = Path(td) / "o"
            export_html(str(v), "index.md", str(out), embeds="keep")
            self.assertEqual(hashlib.sha256(
                (out / "index.html").read_bytes()).hexdigest(),
                GOLDEN_VE_KEEP_SHA)
            v2 = make_vc(td)
            out2 = Path(td) / "o2"
            export_html(str(v2), "A.md", str(out2), embeds="keep")
            self.assertEqual(hashlib.sha256(
                (out2 / "A.html").read_bytes()).hexdigest(),
                GOLDEN_VC_KEEP_SHA)

    def test_keep_export_vault_manifests(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_ve(td)
            data = export_vault(str(v), str(Path(td) / "o"),
                                embeds="keep")
            self.assertEqual(data["manifest_sha256"],
                             GOLDEN_VE_KEEP_MANIFEST)
            v2 = make_vc(td)
            data2 = export_vault(str(v2), str(Path(td) / "o2"),
                                 embeds="keep")
            self.assertEqual(data2["manifest_sha256"],
                             GOLDEN_VC_KEEP_MANIFEST)

    def test_expand_output_is_stable_over_two_runs(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_ve(td)
            first = export_vault(str(v), str(Path(td) / "a"),
                                 embeds="expand")["manifest_sha256"]
            second = export_vault(str(v), str(Path(td) / "b"),
                                  embeds="expand")["manifest_sha256"]
            self.assertEqual(first, second)

    def test_cli_expand(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_ve(td)
            out = Path(td) / "o"
            proc = run_cli(["export-html", str(v), "index.md", "--out",
                            str(out), "--embeds", "expand"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn('id="embed-1-計画"', html)
            self.assertIn('<p><span class="embed">missing</span></p>',
                          html)


class TestVersion(unittest.TestCase):
    def test_version(self):
        self.assertEqual(sieve_notes.__version__, "0.27.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.27.0"', pyproject)
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(changelog.startswith("## [0.27.0]"))
        proc = run_cli(["--version"])
        self.assertEqual(proc.stdout, "sieve-notes 0.27.0\n")


if __name__ == "__main__":
    unittest.main()
