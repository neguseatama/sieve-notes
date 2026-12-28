"""Tests for Sieve Notes 0.41.0: the due dates of the task lines ride
the monthly calendar. `tasks --due-month YYYY-MM` counts the tasks
whose due falls in the month (the first `📅 YYYY-MM-DD` or
`due:: YYYY-MM-DD` of the task line wins; the completion `✅` and the
other emoji marks ride unread; a date text that is not a real calendar
day rides `bad_due`, no error). `calendar --tasks` overlays the due
tasks of the month beside the dated notes (the counts stay separate:
the json carries `tasks`/`tasks_open`/`tasks_done`/`tasks_other` and
`tasks_total`, the svg draws one small square of `#D55E00` and the
count at the bottom left, the md appends ` [T:M]`, and the html lists
the notes with due tasks after the dated notes). `export-site
--calendar-tasks` (with `--date-pages --calendar`) adds the same marks
and links to the month pages and builds the months that carry due
tasks without dated notes. Every output that does not take the new
words keeps the bytes of the previous release (the sha256 constants
below). The task text and the date text ride no output.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - No test reads the clock or the calendar.
"""
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import sieve_notes
from sieve_notes import (
    CALENDAR_TASKS_COLOR,
    calendar_month,
    export_vault,
    tasks_vault,
)

# tk2: the `# P` heading and the five task lines of the release notes
P_MD = ("# P\n"
        "- [ ] 設計 #todo 📅 2026-12-30\n"
        "- [x] 実装 ✅ 2026-12-20\n"
        "- [ ] 検収 due:: 2026-12-31\n"
        "- [-] 中止\n"
        "- [/] 進行中\n")
# tk3: the same five lines plus the `提出` (due 12-30) and the `無効`
# line (a date text that is not a real calendar day)
P_MD_7 = ("# P\n"
          "- [ ] 設計 #todo 📅 2026-12-30\n"
          "- [x] 実装 ✅ 2026-12-20\n"
          "- [ ] 検収 due:: 2026-12-31\n"
          "- [-] 中止\n"
          "- [/] 進行中\n"
          "- [x] 提出 📅 2026-12-30\n"
          "- [ ] 無効 📅 2026-02-30\n")
Q_MD = "---\ndate: 2026-12-30\n---\n\n# Q\n"

# the sha256 of the same outputs drawn by the previous release
TASKS_JSON_040 = ("b0aa28fa7812ddd77e62a0f085aa320cb82c43ace41701031d6e"
                  "fd988b7e667d")
TASKS_TEXT_040 = ("75b3e945b07d91997d2b229b183c73503720d1fd3196a920f68"
                  "c20695c25ab88")
CAL_SVG_040 = ("ca5d9c9ad96676de05ed9b56038a677b3739b3319074f74eda6041"
               "14c96d580f")
CAL_SVG_SUN_040 = ("130b8bbac0ea25a1d9c86e3dc875e4c78c02bc170ef259c486"
                   "81b2f32f5bc898")
CAL_MD_040 = ("e51e3dd304ee1021ec3e871e1ff7349079bd53c4326fe5a9c842d83"
              "f14ac6133")
CAL_HTML_040 = ("e0430c885feed625e11ddedf3da60040ce5ca58ed30789d7d20bb"
                "96f559234a7")
CAL_JSON_040 = ("cef75a2c2337a25e0d08ae385ba37a580a347821a18fa11d9de34"
                "e47917319d3")
CAL_JSON_NOV_040 = ("1f4a242f4f851707fa725eb30cfe12ea1f3df4bc0961e69c5"
                    "cdc077e4349153d")
# the dates index carries the year grids now (0.43.0); the month page
# and the other files keep the 0.40.0 bytes
SITE_MANIFEST_040 = ("ac810a614688bb740ad99b4d716abc9618f1fad124b9775bc"
                     "99db16bcb3f2320")
SITE_FILES_040 = {
    "dates/2026-12.html": ("9814cf037b01155d7586230e9edcc5ae5be5f1b9a9"
                           "13060960be01a9762d0360"),
    "dates/index.html": ("d75ef31f99ea741cd52138f60488a8667167367c58"
                         "cded15cabe09119c15dac9"),
    "p.html": ("41568673238876ed03973875dd139133688e1b9846d470907b8bb8"
               "faa573a8ba"),
    "q.html": ("05449106d0e4ab9c1461662a75488c01d7c2bddd187610fe402302"
               "14b79e7b01"),
    "sitemap.html": ("1d1c2d998696d395bd5fa6f1a6538116ad9a7c9f6e8b7cfb"
                     "d219e99caa49dcdc"),
}


class _Stdout:
    """The stdout capture the in-process CLI calls ride."""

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
    """Run one CLI call in process; returns (exit code, output bytes)."""
    out = _Stdout()
    old = sys.stdout
    sys.stdout = out
    try:
        code = sieve_notes.main(list(args))
    finally:
        sys.stdout = old
    return code, out.buffer.getvalue()


def make_vault(root, files):
    for name, body in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(body, bytes):
            target.write_bytes(body)
        else:
            # write_bytes, not write_text: the Windows text mode would
            # turn the \n of the body into \r\n, and the byte rules of
            # these tests compare read_bytes with the text above
            target.write_bytes(body.encode("utf-8"))
    return root


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files):
        root = Path(tempfile.mkdtemp(prefix="nt041-"))
        return make_vault(root, files)

    def tk2(self):
        return self.make_vault({"p.md": P_MD})

    def tk3(self):
        return self.make_vault({"p.md": P_MD_7, "q.md": Q_MD})


def _sha(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


class TasksDueMonthTest(TempVaultTest):
    """The `tasks --due-month` counts of the request values."""

    def test_the_month_counts_ride_the_totals(self):
        root = self.tk3()
        data = tasks_vault(str(root), due_month="2026-12")
        t = data["totals"]
        self.assertEqual(t["due"], 3)
        self.assertEqual(t["due_open"], 2)
        self.assertEqual(t["due_done"], 1)
        self.assertEqual(t["due_other"], 0)
        self.assertEqual(t["bad_due"], 1)
        self.assertEqual(t["open"], 3)
        self.assertEqual(t["done"], 2)
        self.assertEqual(t["other"], 2)
        self.assertEqual(t["notes"], 2)
        self.assertEqual(t["notes_with_tasks"], 1)

    def test_the_note_carries_its_month_count(self):
        root = self.tk3()
        data = tasks_vault(str(root), due_month="2026-12")
        self.assertEqual(data["notes"][0]["due"], 3)
        data = tasks_vault(str(root), due_month="2026-11")
        self.assertEqual(data["totals"]["due"], 0)
        for note in data["notes"]:
            self.assertNotIn("due", note)

    def test_the_due_reads_the_first_form_of_the_line(self):
        root = self.make_vault({
            "a.md": "# A\n"
                    "- [ ] 一 📅 2026-12-05 ✅ 2026-12-01\n"
                    "- [ ] 二 ✅ 2026-12-01 📅 2026-12-06\n"
                    "- [ ] 三 📅 2026-12-07 due:: 2026-12-08\n"
                    "- [ ] 四 due::2026-12-09\n"
                    "- [ ] 五 📅2026-12-10\n"
                    "- [ ] 六\n"})
        data = tasks_vault(str(root), due_month="2026-12")
        # ✅ rides unread; the first 📅/due:: form of the line wins
        self.assertEqual(data["totals"]["due"], 5)
        self.assertEqual(data["totals"]["bad_due"], 0)

    def test_the_field_mark_needs_the_blank_boundary(self):
        root = self.make_vault({
            "a.md": "# A\n"
                    "- [ ] 一 overdue:: 2026-12-05\n"
                    "- [ ] 二 xdue:: 2026-12-05\n"
                    "- [ ] 三 due::  2026-12-05\n"
                    "- [ ] 四 due::\n"})
        data = tasks_vault(str(root), due_month="2026-12")
        # none of the four lines carries the closed form
        self.assertEqual(data["totals"]["due"], 0)
        self.assertEqual(data["totals"]["bad_due"], 0)

    def test_the_bad_dates_ride_bad_due_only(self):
        root = self.make_vault({
            "a.md": "# A\n"
                    "- [ ] 一 📅 2026-02-30\n"
                    "- [ ] 二 📅 2026-13-01\n"
                    "- [ ] 三 📅 2026-11-08\n"})
        data = tasks_vault(str(root), due_month="2026-12")
        self.assertEqual(data["totals"]["bad_due"], 2)
        self.assertEqual(data["totals"]["due"], 0)
        # the bad dates ride whatever the month is
        data = tasks_vault(str(root), due_month="2026-11")
        self.assertEqual(data["totals"]["bad_due"], 2)
        self.assertEqual(data["totals"]["due"], 1)

    def test_the_cli_json_and_text_forms(self):
        root = self.tk3()
        code, out = run_cli(["tasks", str(root), "--due-month", "2026-12",
                             "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["totals"]["due"], 3)
        self.assertEqual(data["totals"]["bad_due"], 1)
        # the task text and the date text ride nowhere
        text = out.decode("utf-8")
        for word in ("設計", "検収", "提出", "無効", "実装", "中止",
                     "進行中", "2026-12-30", "2026-02-30"):
            self.assertNotIn(word, text, word)
        code, out = run_cli(["tasks", str(root), "--due-month", "2026-12"])
        self.assertEqual(code, 0)
        self.assertTrue(out.decode("utf-8").startswith("notes 2\n"))
        self.assertIn("due 3\n", out.decode("utf-8"))
        self.assertIn("bad_due 1\n", out.decode("utf-8"))

    def test_the_wrong_months_refuse(self):
        root = self.tk3()
        for month in ("2026-13", "2026-1", "abc"):
            code, out = run_cli(["tasks", str(root), "--due-month",
                                 month])
            self.assertEqual(code, 2, month)
            data = json.loads(out.decode("utf-8"))
            self.assertEqual(data["error"], "bad_month", month)
        code, out = run_cli(["tasks", str(root), "--due-month"])
        self.assertEqual(code, 2)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["error"], "invalid_option")


class CalendarTasksTest(TempVaultTest):
    """The `calendar --tasks` overlays of the request values."""

    def test_the_json_overlays_the_days(self):
        root = self.tk3()
        cal = calendar_month(str(root), "2026-12", fmt="json", tasks=True)
        self.assertIsNone(cal.get("error"))
        self.assertEqual(cal["days"], [
            {"day": 30, "count": 1, "tasks": 2, "tasks_open": 1,
             "tasks_done": 1, "tasks_other": 0},
            {"day": 31, "tasks": 1, "tasks_open": 1, "tasks_done": 0,
             "tasks_other": 0}])
        self.assertEqual(cal["total"], 1)
        self.assertEqual(cal["tasks_total"], 3)

    def test_the_bad_dates_ride_no_day(self):
        root = self.tk3()
        cal = calendar_month(str(root), "2026-12", fmt="json", tasks=True)
        # 無効 (2026-02-30) rides no day; the ✅ completion rides unread
        self.assertEqual(cal["tasks_total"], 3)

    def test_the_md_cells_carry_the_task_counts(self):
        root = self.tk3()
        md = calendar_month(str(root), "2026-12", fmt="md",
                            tasks=True)["output_text"]
        self.assertIn("30 (1) [T:2]", md)
        self.assertIn("31 [T:1]", md)

    def test_the_svg_marks_the_days(self):
        root = self.tk3()
        svg = calendar_month(str(root), "2026-12", fmt="svg",
                             tasks=True)["output_text"]
        self.assertEqual(svg.count('class="calendar-tasks"'), 2)
        self.assertEqual(svg.count('fill="#D55E00"'), 2)
        self.assertEqual(CALENDAR_TASKS_COLOR, "#D55E00")
        # the note marks stay the 0.40.0 ones (day 30 rides col 2 of
        # the fifth week row: x = 88.0, y = 228.0)
        self.assertIn('<text class="calendar-count" x="124.0" y="264.0" '
                      'text-anchor="end" fill="currentColor" '
                      'font-size="10">1</text>', svg)
        # the task marks ride the bottom left of the day cells
        self.assertIn('<rect class="calendar-task-mark" x="93.0" '
                      'y="257.0" width="6.0" height="6.0" '
                      'fill="#D55E00"/>', svg)
        self.assertIn('<text class="calendar-tasks" x="102.0" y="264.0" '
                      'text-anchor="start" fill="currentColor" '
                      'font-size="10">2</text>', svg)

    def test_the_html_links_the_due_notes_after_the_dated_ones(self):
        root = self.tk3()
        html = calendar_month(str(root), "2026-12", fmt="html",
                              tasks=True)["output_text"]
        self.assertEqual(
            [m for m in (
                '<a href="q.html">Q</a>', '<a href="p.html">P</a>')
             if m in html],
            ['<a href="q.html">Q</a>', '<a href="p.html">P</a>'])
        # day 30: q (dated) first, p (due) second; day 31: p alone
        self.assertIn('<span class="calendar-no">30</span>'
                      '<span class="calendar-count">1</span>'
                      '<ul><li><a href="q.html">Q</a></li>'
                      '<li><a href="p.html">P</a></li></ul>', html)
        self.assertIn('<span class="calendar-no">31</span>'
                      '<ul><li><a href="p.html">P</a></li></ul>', html)
        # the task text rides nowhere
        for word in ("設計", "検収", "提出", "無効", "実装"):
            self.assertNotIn(word, html, word)

    def test_the_dedup_keeps_one_link_per_note(self):
        root = self.make_vault({
            "p.md": "---\ndate: 2026-12-05\n---\n\n# P\n\n"
                    "- [ ] 一 📅 2026-12-05\n"
                    "- [ ] 二 📅 2026-12-06\n",
            "q.md": "# Q\n\n- [ ] 三 📅 2026-12-05\n"})
        html = calendar_month(str(root), "2026-12", fmt="html",
                              tasks=True)["output_text"]
        # p.md rides the day 5 list once (dated and due)
        day5 = html.split('<span class="calendar-no">5</span>')[1].split(
            '<span class="calendar-no">6</span>')[0]
        day6 = html.split('<span class="calendar-no">6</span>')[1].split(
            '<span class="calendar-no">12</span>')[0]
        self.assertEqual(day5.count('href="p.html"'), 1)
        self.assertEqual(day5.count('href="q.html"'), 1)
        self.assertIn('href="p.html"', day6)
        self.assertNotIn('href="q.html"', day6)

    def test_the_twice_run_is_byte_identical(self):
        root = self.tk3()
        for args in (("svg", {}), ("md", {}), ("html", {}), ("json", {}),
                     ("svg", {"week_start": "sun"}),
                     ("json", {"lang": "en"})):
            fmt, opts = args
            first = calendar_month(str(root), "2026-12", fmt=fmt,
                                   tasks=True, **opts)["output_text"]
            second = calendar_month(str(root), "2026-12", fmt=fmt,
                                    tasks=True, **opts)["output_text"]
            self.assertEqual(first, second, (fmt, opts))

    def test_the_flagless_outputs_keep_the_previous_bytes(self):
        root = self.tk3()
        self.assertEqual(
            _sha(calendar_month(str(root), "2026-12",
                                fmt="svg")["output_text"]),
            CAL_SVG_040)
        self.assertEqual(
            _sha(calendar_month(str(root), "2026-12", week_start="sun",
                                fmt="svg")["output_text"]),
            CAL_SVG_SUN_040)
        self.assertEqual(
            _sha(calendar_month(str(root), "2026-12",
                                fmt="md")["output_text"]), CAL_MD_040)
        self.assertEqual(
            _sha(calendar_month(str(root), "2026-12",
                                fmt="html")["output_text"]),
            CAL_HTML_040)
        self.assertEqual(
            _sha(calendar_month(str(root), "2026-12",
                                fmt="json")["output_text"]), CAL_JSON_040)
        self.assertEqual(
            _sha(calendar_month(str(root), "2026-11",
                                fmt="json")["output_text"]),
            CAL_JSON_NOV_040)


class ByteIdentityTest(TempVaultTest):
    """The outputs without the new words keep the previous bytes."""

    def test_the_tasks_outputs_keep_the_bytes(self):
        root = self.tk3()
        code, out = run_cli(["tasks", str(root), "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(_sha(out), TASKS_JSON_040)
        code, out = run_cli(["tasks", str(root)])
        self.assertEqual(code, 0)
        self.assertEqual(_sha(out), TASKS_TEXT_040)
        # the unknown flags ride over exactly as before
        code, out = run_cli(["tasks", str(root), "--bogus"])
        self.assertEqual(code, 0)
        self.assertEqual(_sha(out), TASKS_TEXT_040)

    def test_the_calendar_outputs_keep_the_bytes(self):
        root = self.tk3()
        for fmt, expected in (("svg", CAL_SVG_040), ("md", CAL_MD_040),
                              ("html", CAL_HTML_040),
                              ("json", CAL_JSON_040)):
            code, out = run_cli(["calendar", str(root), "--month",
                                 "2026-12", "--format", fmt])
            self.assertEqual(code, 0, fmt)
            self.assertEqual(_sha(out), expected, fmt)

    def test_the_site_outputs_keep_the_bytes(self):
        root = self.tk3()
        with tempfile.TemporaryDirectory(prefix="nt041-") as tmp:
            out = Path(tmp) / "site"
            ev = export_vault(str(root), str(out), date_pages=True,
                              calendar=True)
            self.assertIsNone(ev.get("error"))
            self.assertEqual(ev["manifest_sha256"], SITE_MANIFEST_040)
            for rel, sha in SITE_FILES_040.items():
                self.assertEqual(_sha((out / rel).read_bytes()), sha, rel)


class ExportSiteCalendarTasksTest(TempVaultTest):
    """The month pages carry the due-task marks and the due links."""

    def test_the_marks_and_links_ride_the_month_page(self):
        root = self.tk3()
        with tempfile.TemporaryDirectory(prefix="nt041-") as tmp:
            out = Path(tmp) / "site"
            ev = export_vault(str(root), str(out), date_pages=True,
                              calendar=True, calendar_tasks=True)
            self.assertIsNone(ev.get("error"))
            self.assertEqual(ev["date_pages"], 1)
            dec = (out / "dates" / "2026-12.html").read_text(
                encoding="utf-8")
            self.assertEqual(dec.count('class="calendar-tasks"'), 2)
            self.assertEqual(dec.count('fill="#D55E00"'), 2)
            # the day sections: 30 carries q and p, 31 carries p alone
            self.assertIn('<h2 id="2026-12-31"><a id="d-31"></a>'
                          '2026-12-31</h2>', dec)
            self.assertIn('<li><a href="../p.html">P</a></li>', dec)
            self.assertEqual(dec.count('<li><a href="../p.html">P</a>'
                                       '</li>'), 2)
            # the cell of the due-only day stays unlinked (the 0.40.0
            # rule rides)
            self.assertNotIn('href="#d-31"', dec)
            # the index count rides the page entries
            index = (out / "dates" / "index.html").read_text(
                encoding="utf-8")
            self.assertIn('<li><a href="2026-12.html">2026-12</a> (3)'
                          '</li>', index)
            for word in ("設計", "検収", "提出", "無効"):
                self.assertNotIn(word, dec, word)
                self.assertNotIn(word, index, word)

    def test_the_due_only_month_gains_its_page(self):
        root = self.make_vault({
            "p.md": "# P\n\n- [ ] 一 📅 2026-12-15\n"
                    "- [ ] 二 due:: 2026-12-20\n",
            "q.md": "---\ndate: 2026-11-05\n---\n\n# Q\n"})
        with tempfile.TemporaryDirectory(prefix="nt041-") as tmp:
            out = Path(tmp) / "site"
            ev = export_vault(str(root), str(out), date_pages=True,
                              calendar=True, calendar_tasks=True)
            self.assertIsNone(ev.get("error"))
            self.assertEqual(ev["date_pages"], 2)
            self.assertIn("dates/2026-12.html", ev["files"])
            index = (out / "dates" / "index.html").read_text(
                encoding="utf-8")
            self.assertIn('<li><a href="2026-11.html">2026-11</a> (1)'
                          '</li>', index)
            self.assertIn('<li><a href="2026-12.html">2026-12</a> (2)'
                          '</li>', index)
            dec = (out / "dates" / "2026-12.html").read_text(
                encoding="utf-8")
            self.assertEqual(dec.count('class="calendar-tasks"'), 2)
            self.assertIn('<li><a href="../p.html">P</a></li>', dec)

    def test_the_flag_alone_refuses(self):
        root = self.tk3()
        with tempfile.TemporaryDirectory(prefix="nt041-") as tmp:
            out = Path(tmp) / "site"
            ev = export_vault(str(root), str(out), calendar_tasks=True)
            self.assertEqual(ev["error"], "invalid_option")
            self.assertEqual(ev["exit_code"], 2)
            self.assertFalse(out.exists())
            ev = export_vault(str(root), str(out), date_pages=True,
                              calendar_tasks=True)
            self.assertEqual(ev["error"], "invalid_option")
            self.assertFalse(out.exists())
            code, out_bytes = run_cli(["export-site", str(root),
                                       str(out), "--date-pages",
                                       "--calendar-tasks"])
            self.assertEqual(code, 2)
            self.assertIn(b"invalid_option", out_bytes)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
