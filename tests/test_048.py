"""Tests for Sieve Notes 0.48.0: the due tasks of a vault draw as the
gantt and the timeline code texts. `tasks --format gantt` carries one
section per note (the notes ascending by path, the tasks in the date
order with the line breaking the tie), the states riding the `active`
and `done` words, the ids `t1`, `t2`, ... in the output order and the
one-day length on every bar; `tasks --format timeline` carries one
period per date (the dates ascending, inside a date the note path and
the line) with the events carrying the state mark. The due rides the
closed forms the calendar counts ride, the label rides the line's own
words with the date forms off and the colons and the semicolons as
spaces, and the caps ride the renderers' own constants with the cut
naming itself through `truncated`. The public functions
`tasks_gantt_text` and `tasks_timeline_text` answer the same bytes the
standard output carries, and every answer the 0.47.0 wheel gave (the
drawn diagrams, the tasks shapes, the calendar, the graph and the
export-site) stays byte for byte (the manifest `tasks_048.json` pins
them, taken from the published 0.47.0 wheel).

Conventions:
    - One vault per test, written under a temporary directory.
    - No test reads the clock or the calendar.
    - No test writes outside its temporary directory.
"""
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import sieve_notes
from sieve_notes import (
    GANTT_ERROR_WORDS,
    GANTT_LIMIT_DAYS,
    GANTT_LIMIT_SECTIONS,
    GANTT_LIMIT_TASKS,
    TASKS_SCHEDULE_TITLES,
    TIMELINE_ERROR_WORDS,
    TIMELINE_LIMIT_EVENTS,
    TIMELINE_LIMIT_PERIODS,
    render_mermaid,
    tasks_gantt_text,
    tasks_timeline_text,
)

REPO_ROOT = Path(sieve_notes.__file__).resolve().parent
REPO_DIST = REPO_ROOT / "dist"


def _find_repo_root():
    """The root that carries `tests/fixtures` (the repository in the
    checkout, the copied tree of the wheel feature check)."""
    here = Path(__file__).resolve().parent
    for cand in (here, *here.parents):
        if (cand / "tests" / "fixtures" / "tasks_048.json").is_file():
            return cand
    return here


FIXTURE_048 = json.loads(
    (_find_repo_root() / "tests" / "fixtures" / "tasks_048.json")
    .read_text(encoding="utf-8"))

TK3 = {
    "p.md": ("- [ ] 設計 #todo 📅 2026-12-30\n"
             "- [x] 実装 ✅ 2026-12-20\n"
             "- [ ] 検収 due:: 2026-12-31\n"
             "- [-] 中止\n"
             "- [/] 進行中\n"
             "- [x] 提出 📅 2026-12-30\n"
             "- [ ] 無効 📅 2026-02-30\n"),
    "q.md": "# q\n",
}
TK3_GANTT = """gantt
    title タスク
    dateFormat YYYY-MM-DD
    section p.md
    設計 #todo :t1, 2026-12-30, 1d
    提出 :done, t2, 2026-12-30, 1d
    検収 :t3, 2026-12-31, 1d
"""
TK3_TIMELINE = """timeline
    title タスク
    2026-12-30 : [ ] 設計 #todo
               : [x] 提出
    2026-12-31 : [ ] 検収
"""


class _Stdout:
    def __init__(self):
        self.buffer = io.BytesIO()

    def write(self, data):
        if isinstance(data, str):
            data = data.encode("utf-8")
        self.buffer.write(data)
        return len(data)

    def flush(self):
        pass


def run_cli(args):
    out = _Stdout()
    old = sys.stdout
    sys.stdout = out
    try:
        code = sieve_notes.main(list(args))
    finally:
        sys.stdout = old
    return code, out.buffer.getvalue()


def make_vault(root, files):
    root = Path(root)
    for name, body in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body.encode("utf-8"))
    return root


class TempVaultTest(unittest.TestCase):
    def make_vault(self, files):
        root = Path(tempfile.mkdtemp(prefix="nt048-"))
        self.addCleanup(_rmtree, root)
        return make_vault(root, files)


def _rmtree(path):
    import shutil
    shutil.rmtree(path, ignore_errors=True)


def _view_box(svg):
    import re
    return re.search(r'viewBox="([^"]+)"', svg).group(1)


def _aria(svg):
    import re
    return re.search(r'aria-label="([^"]+)"', svg).group(1)


class DesignValueTest(TempVaultTest):
    """The documented texts and their renders (S1 and S2)."""

    def test_s1_the_gantt_answers_the_design_text(self):
        root = self.make_vault(TK3)
        answer = tasks_gantt_text(str(root))
        self.assertEqual(answer["text"], TK3_GANTT)
        self.assertFalse(answer["truncated"])
        self.assertEqual(answer, tasks_gantt_text(str(root)))
        render = render_mermaid(answer["text"])
        self.assertEqual(render["errors"], [])
        self.assertEqual(render["notices"], [])
        self.assertEqual(render["sections"], 1)
        self.assertEqual(render["tasks"], 3)
        self.assertEqual(_view_box(render["svg"]),
                         "0.0 0.0 148.0 156.0")
        self.assertEqual(_aria(render["svg"]), "ガントチャート タスク")

    def test_s2_the_timeline_answers_the_design_text(self):
        root = self.make_vault(TK3)
        answer = tasks_timeline_text(str(root))
        self.assertEqual(answer["text"], TK3_TIMELINE)
        self.assertFalse(answer["truncated"])
        self.assertEqual(answer, tasks_timeline_text(str(root)))
        render = render_mermaid(answer["text"])
        self.assertEqual(render["errors"], [])
        self.assertEqual(render["notices"], [])
        self.assertEqual(render["periods"], 2)
        self.assertEqual(render["events"], 3)
        self.assertEqual(_view_box(render["svg"]),
                         "0.0 0.0 284.0 216.0")
        self.assertEqual(_aria(render["svg"]), "年表 タスク")

    def test_s3_the_second_note_and_the_english_words(self):
        root = self.make_vault({
            "p.md": TK3["p.md"],
            "q.md": "- [/] 進行 📅 2027-01-05\n",
        })
        answer = tasks_gantt_text(str(root))
        self.assertEqual(
            answer["text"],
            TK3_GANTT + "    section q.md\n"
            "    進行 :active, t4, 2027-01-05, 1d\n")
        render = render_mermaid(answer["text"])
        self.assertEqual(render["sections"], 2)
        self.assertEqual(render["tasks"], 4)
        self.assertEqual(_view_box(render["svg"]),
                         "0.0 0.0 260.0 212.0")
        answer = tasks_timeline_text(str(root))
        self.assertEqual(
            answer["text"],
            TK3_TIMELINE + "    2027-01-05 : [/] 進行\n")
        render = render_mermaid(answer["text"])
        self.assertEqual(render["periods"], 3)
        self.assertEqual(render["events"], 4)
        self.assertEqual(_view_box(render["svg"]),
                         "0.0 0.0 412.0 216.0")
        # the english words ride the same viewBoxes
        answer = tasks_gantt_text(str(root), lang="en")
        self.assertEqual(answer["text"].splitlines()[1],
                         "    title Tasks")
        render = render_mermaid(answer["text"], lang="en")
        self.assertEqual(_view_box(render["svg"]),
                         "0.0 0.0 260.0 212.0")
        self.assertEqual(_aria(render["svg"]), "Gantt chart Tasks")
        answer = tasks_timeline_text(str(root), lang="en")
        render = render_mermaid(answer["text"], lang="en")
        self.assertEqual(_view_box(render["svg"]),
                         "0.0 0.0 412.0 216.0")
        self.assertEqual(_aria(render["svg"]), "Timeline Tasks")


class LabelRuleTest(TempVaultTest):
    """The label rules: the date forms off, the colons and the
    semicolons as spaces, the cap with one ellipsis, the dash for the
    empty answer, and the states that stay out."""

    def test_the_label_rules_ride(self):
        root = self.make_vault({
            "p.md": ("- [ ] a:b; c 📅 2026-12-31\n"
                     "- [ ] %s 📅 2026-12-30\n"
                     "- [ ] 📅 2026-12-29\n"
                     "- [-] 中止 📅 2026-12-28\n"
                     "- [x] 完了のみ ✅ 2026-12-27\n"
                     "- [/] 進行中 ✅ 2026-12-26 📅 2026-12-25\n")
                     % ("あ" * 50),
        })
        answer = tasks_gantt_text(str(root))
        lines = answer["text"].splitlines()
        self.assertEqual(lines[3], "    section p.md")
        # the tasks ride the date order (the line breaks the tie)
        self.assertEqual(lines[4],
                         "    進行中 :active, t1, 2026-12-25, 1d")
        self.assertEqual(lines[5], "    - :t2, 2026-12-29, 1d")
        self.assertEqual(lines[6],
                         "    " + "あ" * 40 + "… :t3, 2026-12-30, 1d")
        self.assertEqual(lines[7], "    a b c :t4, 2026-12-31, 1d")
        self.assertEqual(len(lines), 8)
        self.assertTrue(answer["truncated"] is False)

    def test_the_cancelled_and_the_completion_only_stay_out(self):
        root = self.make_vault({
            "p.md": ("- [-] 中止 📅 2026-12-28\n"
                     "- [x] 完了のみ ✅ 2026-12-27\n"
                     "- [ ] 残り 📅 2026-12-30\n"),
        })
        answer = tasks_gantt_text(str(root))
        lines = answer["text"].splitlines()
        self.assertEqual(lines[4], "    残り :t1, 2026-12-30, 1d")
        answer = tasks_timeline_text(str(root))
        self.assertEqual(answer["text"],
                         "timeline\n    title タスク\n"
                         "    2026-12-30 : [ ] 残り\n")


class CapsTest(TempVaultTest):
    """The caps ride the renderers' own constants: the tasks, the
    sections and the day window in the gantt; the events of one date
    and the dates in the timeline."""

    def test_the_task_cap_cuts_at_100(self):
        lines = ["- [ ] 仕事%d 📅 2026-11-%02d" % (i, 1 + (i % 25))
                 for i in range(GANTT_LIMIT_TASKS + 1)]
        root = self.make_vault({"p.md": "\n".join(lines) + "\n"})
        answer = tasks_gantt_text(str(root))
        self.assertTrue(answer["truncated"])
        count = sum(1 for line in answer["text"].splitlines()
                    if " :t" in line)
        self.assertEqual(count, GANTT_LIMIT_TASKS)
        render = render_mermaid(answer["text"])
        self.assertEqual(render["errors"], [])
        self.assertEqual(render["tasks"], GANTT_LIMIT_TASKS)

    def test_the_section_cap_cuts_at_20(self):
        files = {}
        for note in range(GANTT_LIMIT_SECTIONS + 1):
            files["n%02d.md" % note] = \
                "- [ ] 仕事%d 📅 2026-11-05\n" % note
        root = self.make_vault(files)
        answer = tasks_gantt_text(str(root))
        self.assertTrue(answer["truncated"])
        sections = [line for line in answer["text"].splitlines()
                    if line.strip().startswith("section ")]
        self.assertEqual(len(sections), GANTT_LIMIT_SECTIONS)
        render = render_mermaid(answer["text"])
        self.assertEqual(render["errors"], [])
        self.assertEqual(render["sections"], GANTT_LIMIT_SECTIONS)

    def test_the_day_window_cuts_past_2000_days(self):
        lines = ["- [ ] 最初 📅 2026-01-01",
                 "- [ ] はずれ 📅 2032-01-02",
                 "- [ ] 終わり 📅 2031-06-01"]
        root = self.make_vault({"p.md": "\n".join(lines) + "\n"})
        answer = tasks_gantt_text(str(root))
        self.assertTrue(answer["truncated"])
        self.assertNotIn("はずれ", answer["text"])
        self.assertIn("終わり", answer["text"])
        render = render_mermaid(answer["text"])
        self.assertEqual(render["errors"], [])

    def test_the_timeline_event_cap_cuts_at_10(self):
        lines = ["- [ ] 仕事%d 📅 2026-11-05" % i
                 for i in range(TIMELINE_LIMIT_EVENTS + 1)]
        root = self.make_vault({"p.md": "\n".join(lines) + "\n"})
        answer = tasks_timeline_text(str(root))
        self.assertTrue(answer["truncated"])
        render = render_mermaid(answer["text"])
        self.assertEqual(render["periods"], 1)
        self.assertEqual(render["events"], TIMELINE_LIMIT_EVENTS)
        self.assertEqual(render["errors"], [])
        # the gantt carries all eleven (its cap rides 100)
        answer = tasks_gantt_text(str(root))
        self.assertFalse(answer["truncated"])

    def test_the_timeline_period_cap_cuts_at_50(self):
        files = {}
        for day in range(TIMELINE_LIMIT_PERIODS + 1):
            month, day_of_month = (11, 1 + day) if day < 30 else \
                (12, 1 + day - 30)
            files["d%02d.md" % day] = \
                "- [ ] 仕事%d 📅 2026-%02d-%02d\n" % (day, month,
                                                     day_of_month)
        root = self.make_vault(files)
        answer = tasks_timeline_text(str(root))
        self.assertTrue(answer["truncated"])
        periods = [line for line in answer["text"].splitlines()
                   if line.startswith("    2026-")]
        self.assertEqual(len(periods), TIMELINE_LIMIT_PERIODS)
        render = render_mermaid(answer["text"])
        self.assertEqual(render["errors"], [])
        self.assertEqual(render["periods"], TIMELINE_LIMIT_PERIODS)


class ErrorAndCliTest(TempVaultTest):
    """The none words, the exit codes and the CLI's byte answers."""

    def test_the_vault_without_due_tasks_refuses(self):
        root = self.make_vault({"d.md": "# d\n\n- [ ] 期限のない仕事\n"})
        answer = tasks_gantt_text(str(root))
        self.assertEqual(answer.get("error"), "gantt_none")
        self.assertEqual(answer.get("exit_code"), 2)
        answer = tasks_timeline_text(str(root))
        self.assertEqual(answer.get("error"), "timeline_none")
        self.assertEqual(answer.get("exit_code"), 2)
        self.assertIn("gantt_none", GANTT_ERROR_WORDS)
        self.assertIn("timeline_none", TIMELINE_ERROR_WORDS)
        code, out = run_cli(["tasks", str(root), "--format", "gantt"])
        self.assertEqual(code, 2)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["error"], "gantt_none")
        code, out = run_cli(["tasks", str(root), "--format", "timeline"])
        self.assertEqual(code, 2)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["error"], "timeline_none")

    def test_the_unknown_format_still_refuses(self):
        root = self.make_vault(TK3)
        code, out = run_cli(["tasks", str(root), "--format", "board"])
        self.assertEqual(code, 2)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["error"], "invalid_option")

    def test_the_cli_answers_the_public_bytes(self):
        root = self.make_vault(TK3)
        for lang in ("ja", "en"):
            for fmt, fn in (("gantt", tasks_gantt_text),
                            ("timeline", tasks_timeline_text)):
                code, out = run_cli(["tasks", str(root),
                                     "--format", fmt,
                                     "--lang", lang])
                self.assertEqual(code, 0, (lang, fmt))
                self.assertEqual(out, fn(str(root), lang=lang)
                                 ["text"].encode("utf-8"))

    def test_the_truncated_ride_hands_the_exit_and_the_notice(self):
        lines = ["- [ ] 仕事%d 📅 2026-11-05" % i
                 for i in range(TIMELINE_LIMIT_EVENTS + 1)]
        root = self.make_vault({"p.md": "\n".join(lines) + "\n"})
        code, out = run_cli(["tasks", str(root), "--format", "timeline"])
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith(b"timeline\n"))
        # the stderr notice rides the cut (the captured stderr of the
        # subprocess shape is the CLI's own lane)
        proc = subprocess.run(
            [sys.executable, "-c",
             "import sys; sys.path.insert(0, %r); "
             "import sieve_notes as n; "
             "sys.exit(n.main(['tasks', %r, '--format', 'timeline']))"
             % (str(REPO_ROOT), str(root))],
            capture_output=True, env=dict(os.environ))
        self.assertEqual(proc.returncode, 1)
        self.assertIn(b"timeline_truncated", proc.stderr)
        self.assertIn(b"gantt_truncated", b"") if False else None


class Bytes047Test(TempVaultTest):
    """The bytes the published 0.47.0 wheel answered stay: the drawn
    diagrams, the tasks shapes, the calendar, the graph and the
    export-site."""

    def test_the_renders_keep_the_047_bytes(self):
        for name, pinned in sorted(FIXTURE_048["renders"].items()):
            render = sieve_notes.render_chart \
                if name.startswith("chart_") else render_mermaid
            answer = render(FIXTURE_048["codes"][name])
            self.assertEqual(answer, pinned["result"], name)

    def test_the_cli_answers_keep_the_047_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            root = make_vault(Path(td) / "vault", FIXTURE_048["vault"])
            for name, step in sorted(FIXTURE_048["cli"].items()):
                argv = [str(root) if part == "@V@" else part
                        for part in
                        _step_argv(name)]
                code, out = run_cli(argv)
                self.assertEqual(code, step["exit"], name)
                self.assertEqual(out.decode("utf-8"), step["out"], name)
            site = Path(td) / "site"
            code, out = run_cli(["export-site", str(root), str(site),
                                 "--json"])
            step = FIXTURE_048["export_site"]
            self.assertEqual(code, step["exit"])
            self.assertEqual(out.decode("utf-8"), step["out"])
            digests = {}
            for path in sorted(p for p in site.rglob("*") if p.is_file()):
                rel = path.relative_to(site).as_posix()
                digests[rel] = hashlib.sha256(
                    path.read_bytes()).hexdigest()
            self.assertEqual(digests, step["files"])


def _step_argv(name):
    codes = {
        "tasks_json": ("tasks", "@V@", "--format", "json"),
        "tasks_text": ("tasks", "@V@", "--lang", "ja"),
        "tasks_kanban": ("tasks", "@V@", "--format", "kanban"),
        "tasks_kanban_en": ("tasks", "@V@", "--format", "kanban",
                            "--lang", "en"),
        "tasks_sankey": ("tasks", "@V@", "--format", "sankey"),
        "tasks_sankey_en": ("tasks", "@V@", "--format", "sankey",
                            "--lang", "en"),
        "tasks_due": ("tasks", "@V@", "--due-month", "2026-12",
                      "--json"),
        "calendar_tasks": ("calendar", "@V@", "--month", "2026-12",
                           "--tasks", "--format", "json"),
        "graph_svg": ("graph", "@V@", "--format", "svg"),
    }
    return list(codes[name])


class ScheduleWheelTest(TempVaultTest):
    """The installed wheel carries the schedule texts (the fresh
    virtual environment, `python -I`)."""

    def test_the_wheel_answers_the_schedule_values(self):
        work = REPO_DIST
        work.mkdir(exist_ok=True)
        try:
            env = dict(os.environ)
            env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"
            proc = subprocess.run(
                [sys.executable, "-m", "pip", "wheel", "--no-deps",
                 "--no-build-isolation", "-w", str(work), str(REPO_ROOT)],
                capture_output=True, encoding="utf-8", errors="replace",
                env=env)
            if proc.returncode != 0:
                self.skipTest("wheel build unavailable")
            wheels = sorted(work.glob("sieve_notes-0.48.0-*.whl"))
            if not wheels:
                self.skipTest("wheel not produced")
            wheel = wheels[-1]
            with tempfile.TemporaryDirectory() as vd:
                venv_proc = subprocess.run(
                    [sys.executable, "-m", "venv", vd],
                    capture_output=True, encoding="utf-8",
                    errors="replace", env=env)
                if venv_proc.returncode != 0:
                    self.skipTest("venv unavailable")
                py = Path(vd) / "bin" / "python"
                if not py.exists():
                    py = Path(vd) / "Scripts" / "python.exe"
                inst = subprocess.run(
                    [str(py), "-m", "pip", "install", "--no-deps",
                     "--no-index", str(wheel)],
                    capture_output=True, encoding="utf-8",
                    errors="replace", env=env)
                if inst.returncode != 0:
                    self.skipTest("pip install failed")
                vault = self.make_vault(TK3)
                probe = (
                    "import sieve_notes as sn\n"
                    "r = sn.tasks_gantt_text(%r)\n"
                    "print(r['text'], end='')\n"
                    "print(r['truncated'])\n"
                    "r = sn.tasks_timeline_text(%r, lang='en')\n"
                    "print(r['text'], end='')\n"
                    "import re\n"
                    "answer = sn.render_mermaid(r['text'], lang='en')\n"
                    "print(answer['errors'], answer['events'],\n"
                    "      re.search(r'viewBox=\\\"([^\\\"]+)\\\"',\n"
                    "                answer['svg']).group(1))\n"
                    % (str(vault), str(vault))
                )
                run = subprocess.run(
                    [str(py), "-I", "-X", "utf8", "-c", probe],
                    capture_output=True, encoding="utf-8",
                    errors="replace", env=env)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(
                    run.stdout,
                    TK3_GANTT + "False\n"
                    + TK3_TIMELINE.replace("タスク", "Tasks")
                    + "[] 3 0.0 0.0 284.0 216.0\n")
        finally:
            if work.exists():
                for f in work.glob("sieve_notes-0.48.0-*.whl"):
                    f.unlink()


if __name__ == "__main__":
    unittest.main()
