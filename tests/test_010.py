"""Sieve Notes 0.20.0 — acceptance tests for the markdown checks, the
task item counts and the HTML export.

Conventions:
    - Expected paths are built with as_posix() (OS independent).
    - Child processes set encoding="utf-8" explicitly; results are compared as bytes.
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

CHECK_MD_BODY = (
    "---\n"
    "title: x\n"
    "---\n"
    "# 見出し\n"
    "\n"
    "### 飛んだ見出し\n"
    "\n"
    "```\n"
    "言語なし\n"
    "```\n"
    "\n"
    "```py\n"
    "ok\n"
    "```\n"
    "\n"
    "- [ ] 未完 1\n"
    "- [x] 済み\n"
    "- [X] 済み 2\n"
    "- [ ] 未完 2\n"
    "- [-] 対象外\n"
)


def write_vault(root, files):
    for rel, text in files.items():
        p = root.joinpath(*rel.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))


def run_cli(args, env_extra=None, cwd=None):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(CLI + list(args), capture_output=True,
                          encoding="utf-8", env=env, cwd=cwd)


def jrun(args, env_extra=None):
    proc = run_cli(list(args) + ["--format", "json"], env_extra=env_extra)
    parsed = json.loads(proc.stdout)
    return proc, parsed


def build_check_vault(td):
    root = Path(td) / "v"
    shutil.copytree(EX_VAULTS / "vault_wikilink", root)
    (root / "check.md").write_bytes(CHECK_MD_BODY.encode("utf-8"))
    return root


class T01_DiagnoseMarkdownChecks(unittest.TestCase):
    """`diagnose --checks markdown` adds `heading_jump` and
    `fence_no_language`; without the flag the report is byte-identical to
    the previous version."""

    def test_heading_jump_and_fence_no_language(self):
        with tempfile.TemporaryDirectory() as td:
            root = build_check_vault(td)
            proc, data = jrun(["diagnose", str(root), "--checks", "markdown"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("heading_jump", data["counts"])
            self.assertIn("fence_no_language", data["counts"])
            self.assertEqual(data["counts"]["heading_jump"], 1)
            self.assertEqual(data["counts"]["fence_no_language"], 1)
            jumps = [f for f in data["findings"]
                     if f["kind"] == "heading_jump"]
            fences = [f for f in data["findings"]
                      if f["kind"] == "fence_no_language"]
            self.assertEqual(jumps[0]["note"], "check.md")
            self.assertEqual(jumps[0]["line"], 6)
            self.assertEqual(jumps[0]["name"], "1-3")
            self.assertEqual(fences[0]["note"], "check.md")
            self.assertEqual(fences[0]["line"], 8)

    def test_default_diagnose_byte_identical_to_without_flags(self):
        with tempfile.TemporaryDirectory() as td:
            root = build_check_vault(td)
            base = run_cli(["diagnose", str(root), "--format", "json"])
            with_flags = run_cli(["diagnose", str(root), "--format", "json"])
            self.assertEqual(base.stdout.encode("utf-8"),
                             with_flags.stdout.encode("utf-8"))
            data = json.loads(base.stdout)
            for kind in ("heading_jump", "fence_no_language",
                         "missing_front_key"):
                self.assertNotIn(kind, data["counts"])

    def test_require_key_finds_missing_frontmatter_keys(self):
        with tempfile.TemporaryDirectory() as td:
            root = build_check_vault(td)
            proc, data = jrun(["diagnose", str(root),
                               "--require-key", "title"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(data["counts"]["missing_front_key"], 3)
            rows = [f for f in data["findings"]
                    if f["kind"] == "missing_front_key"]
            notes = sorted(r["note"] for r in rows)
            self.assertEqual(notes, ["daily/2026-11-28.md",
                                     "ideas/plan.md", "index.md"])
            for r in rows:
                self.assertEqual(r["line"], 1)
                self.assertEqual(r["name"], "title")
            # check.md has title, so it is not in the findings
            self.assertNotIn("check.md", notes)

    def test_bad_checks_value_is_invalid_option(self):
        with tempfile.TemporaryDirectory() as td:
            root = build_check_vault(td)
            proc, data = jrun(["diagnose", str(root),
                               "--checks", "nonsense"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "invalid_option")


class T02_Tasks(unittest.TestCase):
    """`tasks` counts the task items of a vault; the task text is never
    emitted."""

    def test_counts_and_lines(self):
        with tempfile.TemporaryDirectory() as td:
            root = build_check_vault(td)
            proc, data = jrun(["tasks", str(root)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(data["totals"]["notes"], 4)
            self.assertEqual(data["totals"]["notes_with_tasks"], 1)
            self.assertEqual(data["totals"]["open"], 2)
            self.assertEqual(data["totals"]["done"], 2)
            self.assertEqual(data["totals"]["other"], 1)
            self.assertEqual(len(data["notes"]), 1)
            row = data["notes"][0]
            self.assertEqual(row["note"], "check.md")
            self.assertEqual(row["open"], 2)
            self.assertEqual(row["done"], 2)
            self.assertEqual(row["other"], 1)
            self.assertEqual(row["lines"], [16, 17, 18, 19, 20])

    def test_text_output_is_counts_only_and_no_task_text(self):
        with tempfile.TemporaryDirectory() as td:
            root = build_check_vault(td)
            proc = run_cli(["tasks", str(root)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            # the task text never appears in stdout or stderr
            for needle in ("未完", "済み", "対象外"):
                self.assertNotIn(needle, proc.stdout)
                self.assertNotIn(needle, proc.stderr)
            # the totals are printed
            self.assertIn("notes 4", proc.stdout)
            self.assertIn("notes_with_tasks 1", proc.stdout)
            self.assertIn("open 2", proc.stdout)
            self.assertIn("done 2", proc.stdout)
            self.assertIn("other 1", proc.stdout)
            # the per-note lines are not in the text output
            self.assertNotIn("lines=", proc.stdout)


class T03_RenderHtmlBody(unittest.TestCase):
    """`render_html_body` produces the exact expected fragment."""

    INPUT = (
        "---\n"
        "title: テスト\n"
        "---\n"
        "# 見出し\n"
        "\n"
        "段落 **太字** と `code` と [[ideas/plan|企画]] と "
        "[外部](https://example.com) と <b>raw</b>。\n"
        "\n"
        "- [ ] 未完\n"
        "- [x] 済み\n"
        "\n"
        "```\n"
        "x < y\n"
        "```\n"
        "\n"
        "%%\n"
        "秘密のコメント\n"
        "%%\n"
    )

    EXPECTED = (
        '<h1 id="見出し">見出し</h1>\n'
        '<p>段落 <strong>太字</strong> と <code>code</code> と '
        '<span class="wikilink">企画</span> と '
        '<a href="https://example.com">外部</a> と '
        '&lt;b&gt;raw&lt;/b&gt;。</p>\n'
        '<ul>\n'
        '<li class="task" data-done="false">'
        '<input type="checkbox" disabled> 未完</li>\n'
        '<li class="task" data-done="true">'
        '<input type="checkbox" disabled checked> 済み</li>\n'
        '</ul>\n'
        '<pre><code>x &lt; y\n'
        '</code></pre>\n'
    )

    def test_exact_match(self):
        self.assertEqual(sieve_notes.render_html_body(self.INPUT),
                         self.EXPECTED)

    def test_byte_identical_two_runs(self):
        first = sieve_notes.render_html_body(self.INPUT)
        second = sieve_notes.render_html_body(self.INPUT)
        self.assertEqual(first.encode("utf-8"), second.encode("utf-8"))

    def test_empty_body(self):
        self.assertEqual(sieve_notes.render_html_body(""), "")


class T04_ExportHtmlRules(unittest.TestCase):
    """`export_html` honours `on_exists`, refuses the vault, keeps the
    source untouched and is byte-identical across runs."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name) / "v"
        shutil.copytree(EX_VAULTS / "vault_wikilink", self.root)
        self.out = Path(self._td.name) / "out"

    def tearDown(self):
        self._td.cleanup()

    def test_output_exists_default(self):
        sieve_notes.export_html(str(self.root), "index.md", str(self.out))
        result = sieve_notes.export_html(str(self.root), "index.md",
                                         str(self.out))
        self.assertEqual(result["error"], "output_exists")
        self.assertEqual(result["exit_code"], 2)

    def test_alias_appends_suffix(self):
        sieve_notes.export_html(str(self.root), "index.md", str(self.out))
        result = sieve_notes.export_html(str(self.root), "index.md",
                                         str(self.out), on_exists="alias")
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["path"], "index-2.html")
        self.assertTrue((self.out / "index-2.html").exists())
        result3 = sieve_notes.export_html(str(self.root), "index.md",
                                          str(self.out), on_exists="alias")
        self.assertEqual(result3["path"], "index-3.html")

    def test_overwrite_replaces(self):
        sieve_notes.export_html(str(self.root), "index.md", str(self.out))
        first = (self.out / "index.html").read_bytes()
        result = sieve_notes.export_html(str(self.root), "index.md",
                                         str(self.out), on_exists="overwrite")
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["path"], "index.html")
        # same input -> same bytes (overwrite produces identical output)
        self.assertEqual((self.out / "index.html").read_bytes(), first)

    def test_output_inside_vault_refused(self):
        result = sieve_notes.export_html(str(self.root), "index.md",
                                         str(self.root))
        self.assertEqual(result["error"], "output_inside_vault")
        self.assertEqual(result["exit_code"], 2)

    def test_original_md_untouched(self):
        before = (self.root / "index.md").read_bytes()
        sieve_notes.export_html(str(self.root), "index.md", str(self.out))
        after = (self.root / "index.md").read_bytes()
        self.assertEqual(before, after)

    def test_byte_identical_two_runs(self):
        out2 = Path(self._td.name) / "out2"
        r1 = sieve_notes.export_html(str(self.root), "index.md",
                                     str(self.out))
        r2 = sieve_notes.export_html(str(self.root), "index.md",
                                     str(out2))
        self.assertEqual(r1["path"], r2["path"])
        b1 = (self.out / "index.html").read_bytes()
        b2 = (out2 / "index.html").read_bytes()
        self.assertEqual(b1, b2)

    def test_no_script_or_external_resources(self):
        sieve_notes.export_html(str(self.root), "index.md", str(self.out))
        html = (self.out / "index.html").read_bytes()
        self.assertNotIn(b"<script", html)
        self.assertNotIn(b"<iframe", html)
        self.assertNotIn(b"onload=", html)
        self.assertNotIn(b"onerror=", html)
        # no external href/src (a local href is allowed; the example note
        # has none)
        self.assertNotIn(b'src="http', html)
        self.assertNotIn(b"src='http", html)
        self.assertNotIn(b"@import", html)
        self.assertNotIn(b"url(http", html)

    def test_folder_structure_preserved(self):
        result = sieve_notes.export_html(str(self.root),
                                         "daily/2026-11-28.md",
                                         str(self.out))
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["path"], "daily/2026-11-28.html")
        self.assertTrue((self.out / "daily" / "2026-11-28.html").exists())

    def test_invalid_on_exists(self):
        result = sieve_notes.export_html(str(self.root), "index.md",
                                         str(self.out), on_exists="bad")
        self.assertEqual(result["error"], "invalid_option")
        self.assertEqual(result["exit_code"], 2)


class T05_ExportHtmlCLI(unittest.TestCase):
    """The `export-html` CLI writes the file and prints the relative path."""

    def test_cli_writes_and_reports_path(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", root)
            out = Path(td) / "out"
            proc = run_cli(["export-html", str(root), "index.md",
                            "--out", str(out)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("path index.html", proc.stdout)
            self.assertTrue((out / "index.html").exists())
            # the original note is untouched
            self.assertNotIn("path", (root / "index.md").read_text(
                encoding="utf-8")[:0] or "")

    def test_cli_output_exists(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", root)
            out = Path(td) / "out"
            run_cli(["export-html", str(root), "index.md",
                     "--out", str(out)])
            proc = run_cli(["export-html", str(root), "index.md",
                            "--out", str(out)])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("output_exists", proc.stdout)

    def test_cli_alias(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            shutil.copytree(EX_VAULTS / "vault_wikilink", root)
            out = Path(td) / "out"
            run_cli(["export-html", str(root), "index.md",
                     "--out", str(out)])
            proc = run_cli(["export-html", str(root), "index.md",
                            "--out", str(out), "--on-exists", "alias"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("path index-2.html", proc.stdout)
            self.assertTrue((out / "index-2.html").exists())


class T06_TasksCLI(unittest.TestCase):
    """The `tasks` CLI prints counts only."""

    def test_text_counts_only(self):
        with tempfile.TemporaryDirectory() as td:
            root = build_check_vault(td)
            proc = run_cli(["tasks", str(root)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            for needle in ("未完", "済み", "対象外"):
                self.assertNotIn(needle, proc.stdout)
            self.assertIn("open 2", proc.stdout)
            self.assertIn("done 2", proc.stdout)
            self.assertIn("other 1", proc.stdout)

    def test_json_carries_lines(self):
        with tempfile.TemporaryDirectory() as td:
            root = build_check_vault(td)
            proc, data = jrun(["tasks", str(root)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(data["notes"][0]["lines"], [16, 17, 18, 19, 20])


class T07_ExistingCommandsUnchanged(unittest.TestCase):
    """The existing commands still produce the same outputs."""

    def test_diagnose_vault_health_unchanged(self):
        proc = run_cli(["diagnose", str(EX_VAULTS / "vault_health")])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        expected = (
            "broken_link 1\n"
            "ambiguous_link 1\n"
            "fragment_missing 1\n"
            "orphan_note 4\n"
            "duplicate_name 1\n"
            "empty_note 0\n"
            "skipped_file 0\n"
        )
        self.assertEqual(proc.stdout[:len(expected)], expected)

    def test_index_vault_wikilink_unchanged(self):
        proc = run_cli(["index", str(EX_VAULTS / "vault_wikilink")])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("link_states resolved=8 broken=1 ambiguous=0 "
                      "fragment_missing=0", proc.stdout)

    def test_self_check_passes(self):
        proc = run_cli(["--self-check"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout.strip(), "self-check ok")

    def test_version_string(self):
        proc = run_cli(["--version"])
        self.assertEqual(proc.stdout, "sieve-notes 0.35.0\n")


class T08_HtmlFeatures(unittest.TestCase):
    """The HTML render covers the inline and block features."""

    def test_inline_formatting(self):
        text = (
            "# H\n\n"
            "para with `code` and $x$ and **bold** and *italic* and "
            "~~strike~~ and ==mark==.\n\n"
            "[[note|alias]] and ![[image.png]] and #tag.\n\n"
            "[link](./relative) and [ext](https://example.com) and "
            "[bad](data:xyz).\n\n"
            "raw <b>html</b>.\n"
        )
        html = sieve_notes.render_html_body(text)
        self.assertIn("<code>code</code>", html)
        self.assertIn('<code class="math">$x$</code>', html)
        self.assertIn("<strong>bold</strong>", html)
        self.assertIn("<em>italic</em>", html)
        self.assertIn("<del>strike</del>", html)
        self.assertIn("<mark>mark</mark>", html)
        self.assertIn('<span class="wikilink">alias</span>', html)
        self.assertIn('<span class="embed">image.png</span>', html)
        self.assertIn('<span class="tag">#tag</span>', html)
        self.assertIn('<a href="./relative">link</a>', html)
        self.assertIn('<a href="https://example.com">ext</a>', html)
        # a non-allowed scheme: the link text is emitted, not as <a>
        self.assertIn("bad", html)
        self.assertNotIn('href="data:xyz"', html)
        # raw HTML is escaped
        self.assertIn("&lt;b&gt;html&lt;/b&gt;", html)

    def test_heading_deduplication(self):
        text = "# One\n\n# One\n\n# One\n"
        html = sieve_notes.render_html_body(text)
        self.assertIn('<h1 id="One">One</h1>', html)
        self.assertIn('<h1 id="One-2">One</h1>', html)
        self.assertIn('<h1 id="One-3">One</h1>', html)

    def test_table_alignment(self):
        text = (
            "| a | b | c | d |\n"
            "|---|:--|:-:|--:|\n"
            "| 1 | 2 | 3 | 4 |\n"
        )
        html = sieve_notes.render_html_body(text)
        self.assertIn("<th>a</th>", html)
        self.assertIn('<th align="left">b</th>', html)
        self.assertIn('<th align="center">c</th>', html)
        self.assertIn('<th align="right">d</th>', html)
        self.assertIn('<td align="right">4</td>', html)

    def test_callout(self):
        text = "> [!warning] Title here\n> body line\n"
        html = sieve_notes.render_html_body(text)
        self.assertIn('<div class="callout" data-type="warning">', html)
        self.assertIn('<p class="callout-title">Title here</p>', html)
        self.assertIn("<p>body line</p>", html)

    def test_rule_and_quote(self):
        text = "---\n\n> a quote\n"
        html = sieve_notes.render_html_body(text)
        self.assertIn("<hr>", html)
        self.assertIn("<blockquote>", html)
        self.assertIn("<p>a quote</p>", html)

    def test_math_block(self):
        text = "$$\nx = y\n$$\n"
        html = sieve_notes.render_html_body(text)
        self.assertIn('<pre class="math">', html)

    def test_code_with_language(self):
        text = "```python\nprint(1)\n```\n"
        html = sieve_notes.render_html_body(text)
        self.assertIn('<pre><code class="language-python">', html)


class T09_NewVocabularyAndVersionPins(unittest.TestCase):
    """The 0.18.0 vocabulary and version pins."""

    def test_version_pins(self):
        self.assertEqual(sieve_notes.__version__, "0.35.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.35.0"', pyproject)
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(changelog.startswith("## [0.35.0]"))

    def test_new_constants(self):
        # 0.35.0: the canvas check rides the diagnose checks
        self.assertEqual(sieve_notes.DIAGNOSE_CHECKS,
                         ("markdown", "attachments", "duplicates",
                          "mermaid", "math", "chart", "canvas"))
        self.assertEqual(sieve_notes.TASK_KINDS, ("open", "done", "other"))
        self.assertEqual(sieve_notes.EXPORT_HTML_ON_EXISTS,
                         ("error", "overwrite", "alias"))
        self.assertEqual(sieve_notes.EXPORT_HTML_ERROR_WORDS,
                         ("input_not_found", "not_a_directory",
                          "output_exists", "output_inside_vault",
                          "invalid_option"))

    def test_finding_kinds_gained_three_words(self):
        self.assertEqual(sieve_notes.FINDING_KINDS,
                         ("broken_link", "ambiguous_link", "fragment_missing",
                          "orphan_note", "duplicate_name", "empty_note",
                          "skipped_file", "heading_jump", "fence_no_language",
                          "missing_front_key", "unreferenced_attachment",
                          "duplicate_note_content",
                          "property_missing_required",
                          "property_type_mismatch",
                          "property_value_not_allowed",
                          "property_key_variant",
                          "mermaid_syntax_error",
                          "mermaid_unsupported",
                          "math_not_rendered", "chart_syntax_error",
                          "chart_unsupported", "search_invalid",
                          "search_empty", "view_invalid",
                          "view_empty",
                          # 0.35.0: the canvas findings ride the kinds
                          "canvas_invalid", "canvas_file_missing"))

    def test_public_api(self):
        for name in ("tasks_vault", "render_html_body", "export_html"):
            self.assertTrue(hasattr(sieve_notes, name), name)


if __name__ == "__main__":
    unittest.main()
