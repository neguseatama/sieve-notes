"""Sieve Notes 0.9.0 — acceptance tests for the rename feature.

The rename helpers are standard-library, deterministic, and reproducible.
These tests pin the rewrite counts, the alias/heading/block/page-spec
preservation, the code-fence and comment exclusion, the byte-identical
undo, the plan-only safety, and the closed-vocabulary rejections against
the wikilink example vault.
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
WIKILINK = EX_VAULTS / "vault_wikilink"


def run_cli(args, env_extra=None, cwd=None):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(CLI + list(args), capture_output=True,
                          encoding="utf-8", env=env, cwd=cwd)


def jrun(args, env_extra=None):
    proc = run_cli(list(args) + ["--format", "json"], env_extra=env_extra)
    parsed = json.loads(proc.stdout) if proc.stdout else None
    return proc, parsed


def _make_vault(td):
    """Copy the wikilink example vault into a temp directory."""
    vault = Path(td) / "vault"
    shutil.copytree(str(WIKILINK), str(vault))
    return vault


def _vault_hashes(vault):
    out = {}
    for p in sorted(vault.rglob("*")):
        if p.is_file():
            rel = p.relative_to(vault).as_posix()
            out[rel] = p.read_bytes()
    return out


class TestRenamePlanCounts(unittest.TestCase):
    """The dry-run rewrite counts of the canonical renames."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_ideas_plan_to_schedule(self):
        r = sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                     "schedule.md")
        self.assertNotIn("error", r)
        self.assertEqual(r["action"], "dry_run")
        self.assertEqual(r["new_path"], "ideas/schedule.md")
        self.assertEqual(r["rewrite_count"], 3)
        self.assertEqual(r["ambiguous_count"], 0)
        lines = [(rw["path"], rw["line"]) for rw in r["rewrites"]]
        self.assertEqual(lines, [("index.md", 4), ("index.md", 5),
                                 ("index.md", 8)])

    def test_index_to_home(self):
        r = sieve_notes.rename_vault(str(self.vault), "index.md", "home.md")
        self.assertNotIn("error", r)
        self.assertEqual(r["rewrite_count"], 2)
        lines = sorted((rw["path"], rw["line"]) for rw in r["rewrites"])
        self.assertEqual(lines, [("daily/2026-11-28.md", 8),
                                 ("ideas/plan.md", 5)])

    def test_daily_to_next_day(self):
        r = sieve_notes.rename_vault(str(self.vault),
                                     "daily/2026-11-28.md", "2026-11-29.md")
        self.assertNotIn("error", r)
        self.assertEqual(r["rewrite_count"], 1)
        self.assertEqual(r["rewrites"], [{"path": "index.md", "line": 3}])

    def test_diagram_to_chart(self):
        r = sieve_notes.rename_vault(str(self.vault),
                                     "figures/diagram.png", "chart.png")
        self.assertNotIn("error", r)
        self.assertEqual(r["rewrite_count"], 1)
        self.assertEqual(r["rewrites"], [{"path": "index.md", "line": 6}])

    def test_report_to_summary(self):
        r = sieve_notes.rename_vault(str(self.vault),
                                     "figures/report.pdf", "summary.pdf")
        self.assertNotIn("error", r)
        self.assertEqual(r["rewrite_count"], 1)
        self.assertEqual(r["rewrites"], [{"path": "index.md", "line": 7}])


class TestRenamePreservation(unittest.TestCase):
    """Alias, heading, block, page spec and link form are preserved."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_alias_preserved(self):
        log = str(Path(self._td.name) / "undo.json")
        r = sieve_notes.rename_vault(str(self.vault),
                                     "daily/2026-11-28.md", "2026-11-29.md",
                                     execute=True, undo_log_path=log)
        self.assertNotIn("error", r)
        text = (self.vault / "index.md").read_text(encoding="utf-8")
        self.assertIn("[[daily/2026-11-29|きょうの記録]]", text)

    def test_heading_fragment_preserved(self):
        log = str(Path(self._td.name) / "undo.json")
        sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                 "schedule.md", execute=True,
                                 undo_log_path=log)
        text = (self.vault / "index.md").read_text(encoding="utf-8")
        self.assertIn("[[ideas/schedule#進め方]]", text)

    def test_block_id_fragment_preserved(self):
        log = str(Path(self._td.name) / "undo.json")
        sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                 "schedule.md", execute=True,
                                 undo_log_path=log)
        text = (self.vault / "index.md").read_text(encoding="utf-8")
        self.assertIn("[[ideas/schedule#^step-1]]", text)

    def test_page_spec_preserved(self):
        log = str(Path(self._td.name) / "undo.json")
        sieve_notes.rename_vault(str(self.vault), "figures/report.pdf",
                                 "summary.pdf", execute=True,
                                 undo_log_path=log)
        text = (self.vault / "index.md").read_text(encoding="utf-8")
        self.assertIn("![[figures/summary.pdf#page=3]]", text)

    def test_markdown_link_suffix_preserved(self):
        log = str(Path(self._td.name) / "undo.json")
        sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                 "schedule.md", execute=True,
                                 undo_log_path=log)
        text = (self.vault / "index.md").read_text(encoding="utf-8")
        self.assertIn("[資料](ideas/schedule.md)", text)

    def test_name_only_form_preserved(self):
        log = str(Path(self._td.name) / "undo.json")
        sieve_notes.rename_vault(str(self.vault), "index.md", "home.md",
                                 execute=True, undo_log_path=log)
        plan_text = (self.vault / "ideas" / "plan.md").read_text(
            encoding="utf-8")
        self.assertIn("[[home]]", plan_text)
        self.assertNotIn("[[home.md]]", plan_text)
        self.assertNotIn("[[index]]", plan_text)

    def test_code_fence_link_unchanged(self):
        log = str(Path(self._td.name) / "undo.json")
        sieve_notes.rename_vault(str(self.vault), "index.md", "home.md",
                                 execute=True, undo_log_path=log)
        daily_text = (self.vault / "daily" / "2026-11-28.md").read_text(
            encoding="utf-8")
        self.assertIn("[[ghost]]", daily_text)


class TestRenameCommentExclusion(unittest.TestCase):
    """Links inside `%%...%%` comments are not rewritten."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_block_comment_link_not_in_plan(self):
        index = self.vault / "index.md"
        text = index.read_text(encoding="utf-8")
        text += "\n%%\n[[ideas/plan]] inside a block comment\n%%\n"
        index.write_text(text, encoding="utf-8")
        r = sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                     "schedule.md")
        self.assertNotIn("error", r)
        comment_line = len(text.split("\n")) - 2
        for rw in r["rewrites"]:
            self.assertNotEqual(rw["line"], comment_line)

    def test_inline_comment_link_not_in_plan(self):
        index = self.vault / "index.md"
        text = index.read_text(encoding="utf-8")
        text += "text %% [[ideas/plan]] inline %% more\n"
        index.write_text(text, encoding="utf-8")
        r = sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                     "schedule.md")
        self.assertNotIn("error", r)
        last_line = len(text.split("\n"))
        for rw in r["rewrites"]:
            self.assertNotEqual(rw["line"], last_line)

    def test_block_comment_link_preserved_after_execute(self):
        index = self.vault / "index.md"
        text = index.read_text(encoding="utf-8")
        text += "\n%%\n[[ideas/plan]] inside a block comment\n%%\n"
        index.write_text(text, encoding="utf-8")
        log = str(Path(self._td.name) / "undo.json")
        sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                 "schedule.md", execute=True,
                                 undo_log_path=log)
        after = index.read_text(encoding="utf-8")
        self.assertIn("[[ideas/plan]] inside a block comment", after)
        self.assertNotIn("[[ideas/schedule]] inside a block comment", after)

    def test_inline_comment_link_preserved_after_execute(self):
        index = self.vault / "index.md"
        text = index.read_text(encoding="utf-8")
        text += "text %% [[ideas/plan]] inline %% more\n"
        index.write_text(text, encoding="utf-8")
        log = str(Path(self._td.name) / "undo.json")
        sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                 "schedule.md", execute=True,
                                 undo_log_path=log)
        after = index.read_text(encoding="utf-8")
        self.assertIn("%% [[ideas/plan]] inline %%", after)
        self.assertNotIn("%% [[ideas/schedule]] inline %%", after)


class TestRenameExecuteAndUndo(unittest.TestCase):
    """Execute writes and renames; undo restores byte-identical."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def _execute(self, rel, new_name):
        log = str(Path(self._td.name) / "undo.json")
        r = sieve_notes.rename_vault(str(self.vault), rel, new_name,
                                     execute=True, undo_log_path=log)
        self.assertNotIn("error", r)
        self.assertTrue(r.get("executed"))
        return log

    def test_execute_renames_file(self):
        self._execute("ideas/plan.md", "schedule.md")
        self.assertFalse((self.vault / "ideas" / "plan.md").exists())
        self.assertTrue((self.vault / "ideas" / "schedule.md").exists())

    def test_undo_restores_bytes(self):
        before = _vault_hashes(self.vault)
        log = self._execute("ideas/plan.md", "schedule.md")
        undo = sieve_notes.undo_apply_log(log)
        self.assertEqual(undo["action"], "undone")
        after = _vault_hashes(self.vault)
        self.assertEqual(set(before), set(after))
        for rel, data in before.items():
            self.assertEqual(after[rel], data, rel)

    def test_second_undo_already_undone(self):
        log = self._execute("ideas/plan.md", "schedule.md")
        sieve_notes.undo_apply_log(log)
        second = sieve_notes.undo_apply_log(log)
        self.assertEqual(second["action"], "already_undone")

    def test_undo_each_canonical_rename(self):
        cases = [
            ("ideas/plan.md", "schedule.md"),
            ("index.md", "home.md"),
            ("daily/2026-11-28.md", "2026-11-29.md"),
            ("figures/diagram.png", "chart.png"),
            ("figures/report.pdf", "summary.pdf"),
        ]
        for rel, new_name in cases:
            before = _vault_hashes(self.vault)
            log = str(Path(self._td.name) / "undo.json")
            if Path(log).exists():
                Path(log).unlink()
            r = sieve_notes.rename_vault(str(self.vault), rel, new_name,
                                         execute=True, undo_log_path=log)
            self.assertNotIn("error", r, (rel, new_name, r))
            undo = sieve_notes.undo_apply_log(log)
            self.assertEqual(undo["action"], "undone",
                             (rel, new_name, undo))
            after = _vault_hashes(self.vault)
            self.assertEqual(set(before), set(after),
                             (rel, new_name, "file set differs"))
            for k, v in before.items():
                self.assertEqual(after[k], v,
                                 (rel, new_name, k))


class TestRenameResolutionCounts(unittest.TestCase):
    """After a rename, the resolved and broken counts are unchanged."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_states_unchanged_after_rename(self):
        before = sieve_notes.index_vault(str(self.vault))
        before_states = before["totals"]["link_states"]
        log = str(Path(self._td.name) / "undo.json")
        sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                 "schedule.md", execute=True,
                                 undo_log_path=log)
        after = sieve_notes.index_vault(str(self.vault))
        after_states = after["totals"]["link_states"]
        self.assertEqual(before_states, after_states)
        self.assertEqual(after_states["resolved"], 8)
        self.assertEqual(after_states["broken"], 1)


class TestRenamePlanOnly(unittest.TestCase):
    """A dry run writes nothing."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_plan_only_changes_nothing(self):
        before = _vault_hashes(self.vault)
        r = sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                     "schedule.md")
        self.assertEqual(r["action"], "dry_run")
        after = _vault_hashes(self.vault)
        self.assertEqual(before, after)


class TestRenameRejections(unittest.TestCase):
    """The closed-vocabulary rejections."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_case_only_rejected(self):
        r = sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                     "PLAN.md")
        self.assertEqual(r["error"], "case_only")

    def test_invalid_name_rejected(self):
        r = sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                     "a:b.md")
        self.assertEqual(r["error"], "invalid_name")
        self.assertEqual(r["reason"], "reserved_char")

    def test_target_exists_rejected(self):
        # Add a second file in ideas/ to collide with.
        (self.vault / "ideas" / "schedule.md").write_text("# schedule\n",
                                                          encoding="utf-8")
        r = sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                     "schedule.md")
        self.assertEqual(r["error"], "target_exists")

    def test_target_exists_case_insensitive(self):
        (self.vault / "ideas" / "Schedule.md").write_text("# schedule\n",
                                                          encoding="utf-8")
        r = sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                     "schedule.md")
        self.assertEqual(r["error"], "target_exists")

    def test_not_found_rejected(self):
        r = sieve_notes.rename_vault(str(self.vault), "ideas/missing.md",
                                     "new.md")
        self.assertEqual(r["error"], "not_found")

    def test_name_with_slash_rejected(self):
        r = sieve_notes.rename_vault(str(self.vault), "ideas/plan.md",
                                     "sub/file.md")
        self.assertEqual(r["error"], "invalid_option")


class TestRenameCli(unittest.TestCase):
    """The rename CLI command."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.vault = _make_vault(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_text_output_counts_and_paths(self):
        proc = run_cli(["rename", str(self.vault), "ideas/plan.md",
                        "schedule.md"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = proc.stdout.splitlines()
        self.assertEqual(lines[0], "rename dry_run")
        self.assertIn("move ideas/plan.md -> ideas/schedule.md", lines)
        self.assertIn("rewrites 3", lines)
        self.assertIn("rewrite index.md:4", lines)
        self.assertIn("rewrite index.md:5", lines)
        self.assertIn("rewrite index.md:8", lines)

    def test_json_output_shape(self):
        proc, data = jrun(["rename", str(self.vault), "ideas/plan.md",
                           "schedule.md"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(data["command"], "rename")
        self.assertEqual(data["action"], "dry_run")
        self.assertEqual(data["rewrite_count"], 3)
        self.assertEqual(data["ambiguous_count"], 0)
        self.assertEqual(data["path"], "ideas/plan.md")
        self.assertEqual(data["new_name"], "schedule.md")
        self.assertEqual(data["new_path"], "ideas/schedule.md")

    def test_execute_writes_and_undo_restores(self):
        log = str(Path(self._td.name) / "undo.json")
        before = _vault_hashes(self.vault)
        proc = run_cli(["rename", str(self.vault), "ideas/plan.md",
                        "schedule.md", "--execute", "--undo-log", log])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("rename executed", proc.stdout)
        self.assertIn("undo_log", proc.stdout)
        self.assertFalse((self.vault / "ideas" / "plan.md").exists())
        self.assertTrue((self.vault / "ideas" / "schedule.md").exists())
        proc = run_cli(["undo", log])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("undo undone", proc.stdout)
        after = _vault_hashes(self.vault)
        self.assertEqual(before, after)

    def test_execute_requires_undo_log(self):
        proc, data = jrun(["rename", str(self.vault), "ideas/plan.md",
                           "schedule.md", "--execute"])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(data["error"], "invalid_option")

    def test_dry_run_with_undo_log_rejected(self):
        proc, data = jrun(["rename", str(self.vault), "ideas/plan.md",
                           "schedule.md", "--undo-log",
                           str(Path(self._td.name) / "undo.json")])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(data["error"], "invalid_option")

    def test_missing_args_rejected(self):
        proc, data = jrun(["rename", str(self.vault), "ideas/plan.md"])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(data["error"], "invalid_option")

    def test_case_only_cli(self):
        proc, data = jrun(["rename", str(self.vault), "ideas/plan.md",
                           "PLAN.md"])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(data["error"], "case_only")

    def test_invalid_name_cli(self):
        proc, data = jrun(["rename", str(self.vault), "ideas/plan.md",
                           "a:b.md"])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(data["error"], "invalid_name")
        self.assertEqual(data["reason"], "reserved_char")

    def test_undo_log_inside_vault_rejected(self):
        log = str(self.vault / "undo.json")
        proc, data = jrun(["rename", str(self.vault), "ideas/plan.md",
                           "schedule.md", "--execute", "--undo-log", log])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(data["error"], "invalid_option")


class TestRenameDeterministic(unittest.TestCase):
    """The same inputs produce the same outputs."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()

    def tearDown(self):
        self._td.cleanup()

    def test_same_plan_twice(self):
        v1 = _make_vault(self._td.name + "_1")
        v2 = _make_vault(self._td.name + "_2")
        r1 = sieve_notes.rename_vault(str(v1), "ideas/plan.md",
                                      "schedule.md")
        r2 = sieve_notes.rename_vault(str(v2), "ideas/plan.md",
                                      "schedule.md")
        self.assertEqual(
            json.dumps(r1, sort_keys=True, ensure_ascii=False),
            json.dumps(r2, sort_keys=True, ensure_ascii=False))
        shutil.rmtree(str(v1), ignore_errors=True)
        shutil.rmtree(str(v2), ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
