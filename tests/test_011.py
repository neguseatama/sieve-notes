"""Tests for Sieve Notes 0.20.0: the vault export and the image fix.

Conventions:
    - Expected paths are built with as_posix() (OS independent).
    - No test measures time and compares it.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402

CLI = [sys.executable, str(REPO / "sieve_notes.py")]
EX_VAULTS = REPO / "examples"
VAULT = str(EX_VAULTS / "vault_wikilink")


def run_cli(args, env_extra=None):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(CLI + list(args), capture_output=True,
                          encoding="utf-8", env=env)


def jrun(args, env_extra=None):
    proc = run_cli(list(args) + ["--json"], env_extra=env_extra)
    parsed = json.loads(proc.stdout)
    return proc, parsed


class T05_ImageFix(unittest.TestCase):
    """The image fix in render_html_body (test E)."""

    def test_allowed_relative_path(self):
        self.assertEqual(
            sieve_notes.render_html_body("![alt](figures/a.png)"),
            '<p><img src="figures/a.png" alt="alt"></p>\n')

    def test_https_scheme_disallowed(self):
        self.assertEqual(
            sieve_notes.render_html_body("![alt](https://example.com/a.png)"),
            "<p>alt</p>\n")

    def test_dotdot_disallowed(self):
        self.assertEqual(
            sieve_notes.render_html_body("![alt](../a.png)"),
            "<p>alt</p>\n")

    def test_absolute_path_disallowed(self):
        self.assertEqual(
            sieve_notes.render_html_body("![alt](/a.png)"),
            "<p>alt</p>\n")

    def test_javascript_disallowed(self):
        self.assertEqual(
            sieve_notes.render_html_body("![alt](javascript:alert(1))"),
            "<p>alt</p>\n")

    def test_export_html_unchanged_except_image(self):
        """export_html still produces byte-identical output (no stray !)."""
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", vault)
            (vault / "img.md").write_text(
                "![alt](figures/diagram.png)\n", encoding="utf-8")
            out = Path(td) / "out"
            r = sieve_notes.export_html(str(vault), "img.md", str(out))
            self.assertEqual(r["exit_code"], 0)
            html = (out / "img.html").read_text(encoding="utf-8")
            self.assertIn('<img src="figures/diagram.png" alt="alt">', html)
            self.assertNotIn("!<a", html)


class T06_FullExport(unittest.TestCase):
    """The full vault export (test A)."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.out = Path(self._td.name) / "out"

    def tearDown(self):
        self._td.cleanup()

    def test_files_and_counts(self):
        r = sieve_notes.export_vault(VAULT, str(self.out))
        self.assertEqual(r["exit_code"], 0)
        self.assertEqual(r["pages"], 3)
        self.assertEqual(r["attachments"], 2)
        self.assertEqual(r["files"], [
            "daily/2026-11-28.html",
            "figures/diagram.png",
            "figures/report.pdf",
            "ideas/plan.html",
            "index.html",
            "sitemap.html",
        ])
        self.assertEqual(r["links"], {
            "resolved": 6, "outside": 0, "broken": 1,
            "ambiguous": 0, "fragment_missing": 0,
        })
        self.assertEqual(r["embeds"], {"attached": 2, "unresolved": 0,
                                        "expanded": 0, "cycle": 0,
                                        "depth_limit": 0,
                                        "fragment_missing": 0})

    def test_index_links(self):
        r = sieve_notes.export_vault(VAULT, str(self.out))
        self.assertEqual(r["exit_code"], 0)
        html = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn(
            '<li><a class="wikilink" href="daily/2026-11-28.html">'
            'きょうの記録</a></li>', html)
        self.assertIn(
            '<li><a class="wikilink" href="ideas/plan.html#進め方">'
            'ideas/plan &gt; 進め方</a></li>', html)
        self.assertIn(
            '<li><a class="wikilink" href="ideas/plan.html#blk-step-1">'
            'ideas/plan &gt; ^step-1</a></li>', html)
        self.assertIn(
            '<li><img src="figures/diagram.png" '
            'alt="diagram.png"></li>', html)
        self.assertIn(
            '<li><embed type="application/pdf" '
            'src="figures/report.pdf#page=3"></li>', html)
        self.assertIn(
            '<li><a href="ideas/plan.html">資料</a></li>', html)
        self.assertIn(
            '<li><span class="wikilink" data-state="broken">'
            'missing-note</span></li>', html)

    def test_relative_links_from_subfolder(self):
        r = sieve_notes.export_vault(VAULT, str(self.out))
        self.assertEqual(r["exit_code"], 0)
        for f in ("ideas/plan.html", "daily/2026-11-28.html"):
            html = (self.out / f).read_text(encoding="utf-8")
            self.assertIn('href="../index.html"', html)

    def test_backlinks(self):
        r = sieve_notes.export_vault(VAULT, str(self.out))
        self.assertEqual(r["exit_code"], 0)
        index_html = (self.out / "index.html").read_text(encoding="utf-8")
        # index has daily + plan
        self.assertIn(
            '<nav class="backlinks"><p>リンク元</p><ul>', index_html)
        self.assertIn(
            '<li><a href="daily/2026-11-28.html">きょう</a></li>',
            index_html)
        self.assertIn(
            '<li><a href="ideas/plan.html">企画</a></li>', index_html)
        # plan has index
        plan_html = (self.out / "ideas" / "plan.html").read_text(
            encoding="utf-8")
        self.assertIn(
            '<li><a href="../index.html">索引</a></li>', plan_html)
        # daily has index
        daily_html = (self.out / "daily" / "2026-11-28.html").read_text(
            encoding="utf-8")
        self.assertIn(
            '<li><a href="../index.html">索引</a></li>', daily_html)

    def test_sitemap(self):
        r = sieve_notes.export_vault(VAULT, str(self.out))
        self.assertEqual(r["exit_code"], 0)
        html = (self.out / "sitemap.html").read_text(encoding="utf-8")
        items = []
        import re
        for m in re.finditer(r'<li><a href="([^"]+)">([^<]+)</a></li>', html):
            items.append((m.group(1), m.group(2)))
        self.assertEqual([href for href, _ in items], [
            "daily/2026-11-28.html",
            "ideas/plan.html",
            "index.html",
        ])

    def test_attachments_copied_byte_identical(self):
        r = sieve_notes.export_vault(VAULT, str(self.out))
        self.assertEqual(r["exit_code"], 0)
        for att in ("figures/diagram.png", "figures/report.pdf"):
            src = EX_VAULTS / "vault_wikilink" / att
            dst = self.out / att
            self.assertEqual(dst.read_bytes(), src.read_bytes())

    def test_manifest_stable(self):
        r1 = sieve_notes.export_vault(VAULT, str(self.out))
        sha1 = r1["manifest_sha256"]
        out2 = Path(self._td.name) / "out2"
        r2 = sieve_notes.export_vault(VAULT, str(out2))
        self.assertEqual(r2["manifest_sha256"], sha1)
        # manifest entries match the file list
        self.assertEqual([m["path"] for m in r1["manifest"]], r1["files"])
        self.assertEqual(len(r1["manifest"]), len(r1["files"]))


class T07_Selection(unittest.TestCase):
    """The selection (test B)."""

    def test_roots_hops_out(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            r = sieve_notes.export_vault(
                VAULT, str(out),
                roots=["ideas/plan.md"], hops=1, direction="out")
            self.assertEqual(r["exit_code"], 0)
            self.assertEqual(r["pages"], 2)
            self.assertEqual(r["files"], [
                "figures/diagram.png",
                "figures/report.pdf",
                "ideas/plan.html",
                "index.html",
                "sitemap.html",
            ])
            self.assertEqual(r["links"], {
                "resolved": 4, "outside": 1, "broken": 1,
                "ambiguous": 0, "fragment_missing": 0,
            })

    def test_outside_state(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            r = sieve_notes.export_vault(
                VAULT, str(out),
                roots=["ideas/plan.md"], hops=1, direction="out")
            self.assertEqual(r["exit_code"], 0)
            html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn(
                '<span class="wikilink" data-state="outside">'
                'きょうの記録</span>', html)


class T08_StateWords(unittest.TestCase):
    """The link state words (test C)."""

    def test_fragment_missing(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", vault)
            idx = (vault / "index.md").read_text(encoding="utf-8")
            idx = idx.replace("[[missing-note]]",
                              "[[ideas/plan#存在しない見出し]]")
            (vault / "index.md").write_text(idx, encoding="utf-8")
            out = Path(td) / "out"
            r = sieve_notes.export_vault(str(vault), str(out))
            self.assertEqual(r["exit_code"], 0)
            self.assertEqual(r["links"]["fragment_missing"], 1)
            html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn(
                '<span class="wikilink" data-state="fragment_missing">'
                'ideas/plan &gt; 存在しない見出し</span>', html)

    def test_ambiguous(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", vault)
            (vault / "a").mkdir()
            (vault / "b").mkdir()
            (vault / "a" / "dup.md").write_text("# dup a\n", encoding="utf-8")
            (vault / "b" / "dup.md").write_text("# dup b\n", encoding="utf-8")
            idx = (vault / "index.md").read_text(encoding="utf-8")
            idx = idx.replace("[[missing-note]]", "[[dup]]")
            (vault / "index.md").write_text(idx, encoding="utf-8")
            out = Path(td) / "out"
            r = sieve_notes.export_vault(str(vault), str(out))
            self.assertEqual(r["exit_code"], 0)
            self.assertEqual(r["links"]["ambiguous"], 1)
            html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn(
                '<span class="wikilink" data-state="ambiguous">dup</span>',
                html)


class T09_CollisionAndExisting(unittest.TestCase):
    """The collision and existing-file checks (test D)."""

    def test_sitemap_md_collision(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", vault)
            (vault / "sitemap.md").write_text("# sitemap\n", encoding="utf-8")
            out = Path(td) / "out"
            r = sieve_notes.export_vault(str(vault), str(out))
            self.assertEqual(r["error"], "output_collision")
            self.assertEqual(r["exit_code"], 2)
            self.assertFalse(out.exists())

    def test_sitemap_html_collision(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", vault)
            (vault / "sitemap.html").write_bytes(b"x")
            out = Path(td) / "out"
            r = sieve_notes.export_vault(str(vault), str(out))
            self.assertEqual(r["error"], "output_collision")
            self.assertEqual(r["exit_code"], 2)

    def test_output_exists(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", vault)
            out = Path(td) / "out"
            out.mkdir()
            (out / "index.html").write_text("existing", encoding="utf-8")
            r = sieve_notes.export_vault(str(vault), str(out))
            self.assertEqual(r["error"], "output_exists")
            self.assertEqual(r["exit_code"], 2)
            # the existing file is untouched
            self.assertEqual(
                (out / "index.html").read_text(encoding="utf-8"),
                "existing")

    def test_output_inside_vault(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", vault)
            r = sieve_notes.export_vault(str(vault), str(vault / "out"))
            self.assertEqual(r["error"], "output_inside_vault")
            self.assertEqual(r["exit_code"], 2)

    def test_alias_refused(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", vault)
            out = Path(td) / "out"
            r = sieve_notes.export_vault(str(vault), str(out),
                                         on_exists="alias")
            self.assertEqual(r["error"], "invalid_arguments")
            self.assertEqual(r["exit_code"], 2)

    def test_overwrite_mode(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", vault)
            out = Path(td) / "out"
            r1 = sieve_notes.export_vault(str(vault), str(out))
            self.assertEqual(r1["exit_code"], 0)
            r2 = sieve_notes.export_vault(str(vault), str(out),
                                          on_exists="overwrite")
            self.assertEqual(r2["exit_code"], 0)
            # re-run with error should now fail
            r3 = sieve_notes.export_vault(str(vault), str(out))
            self.assertEqual(r3["error"], "output_exists")


class T10_NoAttachments(unittest.TestCase):
    """The --no-attachments / copy_attachments=False option."""

    def test_no_attachments(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            r = sieve_notes.export_vault(VAULT, str(out),
                                         copy_attachments=False)
            self.assertEqual(r["exit_code"], 0)
            self.assertEqual(r["attachments"], 0)
            self.assertNotIn("figures/diagram.png", r["files"])
            self.assertFalse((out / "figures" / "diagram.png").exists())
            # the embed src still points at the relative path
            html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn('src="figures/diagram.png"', html)


class T11_CLI(unittest.TestCase):
    """The export-site CLI."""

    def test_text_summary(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            proc = run_cli(["export-site", VAULT, str(out)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("pages 3", proc.stdout)
            self.assertIn("attachments 2", proc.stdout)
            self.assertIn("resolved=6", proc.stdout)
            self.assertTrue((out / "index.html").exists())

    def test_json_output(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            proc = run_cli(["export-site", VAULT, str(out), "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["command"], "export-site")
            self.assertEqual(data["pages"], 3)
            self.assertIn("manifest_sha256", data)

    def test_cli_collision(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", vault)
            (vault / "sitemap.md").write_text("# x\n", encoding="utf-8")
            out = Path(td) / "out"
            proc = run_cli(["export-site", str(vault), str(out)])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("output_collision", proc.stdout)

    def test_cli_selection(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            proc = run_cli([
                "export-site", VAULT, str(out),
                "--root", "ideas/plan.md",
                "--hops", "1",
                "--direction", "out",
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("pages 2", proc.stdout)


class T12_VersionAndVocabulary(unittest.TestCase):
    """The 0.18.0 version and vocabulary pins."""

    def test_version(self):
        self.assertEqual(sieve_notes.__version__, "0.30.0")
        proc = run_cli(["--version"])
        self.assertEqual(proc.stdout, "sieve-notes 0.30.0\n")

    def test_vocabulary(self):
        self.assertEqual(sieve_notes.EXPORT_SITE_ON_EXISTS,
                         ("error", "overwrite"))
        self.assertEqual(sieve_notes.EXPORT_SITE_LINK_STATES,
                         ("resolved", "outside", "broken", "ambiguous",
                          "fragment_missing"))
        self.assertEqual(sieve_notes.EXPORT_SITE_EMBED_STATES,
                         ("attached", "unresolved"))
        self.assertEqual(sieve_notes.EXPORT_SITE_ERROR_WORDS,
                         ("input_not_found", "not_a_directory",
                          "output_exists", "output_inside_vault",
                          "output_collision", "invalid_arguments",
                          "invalid_option"))
        self.assertEqual(sieve_notes.EXPORT_SITE_IMAGE_EXTS,
                         frozenset(("png", "jpg", "jpeg", "gif", "svg",
                                    "webp")))

    def test_public_api(self):
        self.assertTrue(hasattr(sieve_notes, "export_vault"))

    def test_self_check_passes(self):
        proc = run_cli(["--self-check"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout.strip(), "self-check ok")


if __name__ == "__main__":
    unittest.main()
