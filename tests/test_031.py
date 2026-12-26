"""Tests for Sieve Notes 0.36.0: the ` ```mermaid ` fence draws the gantt
charts and the ER diagrams as deterministic inline SVGs (the fixed day
widths and ticks, the section colors of the bars, the layered entity
boxes and the crow's foot ends), the `diagram` command answers the
`sections`/`tasks` and the `entities`/`relations` counts, the exports
carry both figures, and `diagnose --checks mermaid` observes the new
closed words.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - The random invariants run on fixed seeds, so every run is the
      same byte for byte.
"""
import io
import json
import random
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import sieve_notes
from sieve_notes import (
    CHART_COLORS,
    DIAGNOSE_CHECKS,
    ER_DIRECTIONS,
    ER_ERROR_WORDS,
    ER_KEY_WORDS,
    ER_NOTICE_WORDS,
    GANTT_DIRECTIVE_HEADS,
    GANTT_ERROR_WORDS,
    GANTT_NOTICE_WORDS,
    GANTT_TAGS,
    GANTT_UNSUPPORTED_TAGS,
    MERMAID_DIAGRAM_TYPE_WORDS,
    MERMAID_ERROR_WORDS,
    MERMAID_NOTICE_WORDS,
    MERMAID_WORDS,
    find_mermaid_blocks,
    render_mermaid,
)


def _find_repo_root():
    """The root that carries `tests/fixtures` (the repository in the
    checkout, the copied tree of the wheel feature check)."""
    here = Path(__file__).resolve().parent
    for cand in (here, *here.parents):
        if (cand / "tests" / "fixtures" / "mermaid_030.json").is_file():
            return cand
    return here


REPO = _find_repo_root()


class _Stdout:
    """A stdout stand-in that captures the bytes the CLI writes."""

    def __init__(self):
        self.buffer = io.BytesIO()


def run_cli(args):
    """Run one CLI call in process; returns (exit code, output text)."""
    out = _Stdout()
    old = sys.stdout
    sys.stdout = out
    try:
        code = sieve_notes.main(list(args))
    finally:
        sys.stdout = old
    return code, out.buffer.getvalue().decode("utf-8")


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
        root = Path(tempfile.mkdtemp(prefix="nt031-"))
        return make_vault(root, files)

    def note_file(self, body):
        root = Path(tempfile.mkdtemp(prefix="nt031-"))
        p = root / "n.md"
        if isinstance(body, bytes):
            p.write_bytes(body)
        else:
            p.write_bytes(body.encode("utf-8"))
        return p


GANTT_DESIGN = ("gantt\n"
                "title Plan\n"
                "dateFormat YYYY-MM-DD\n"
                "section A\n"
                "Design :a1, 2026-01-05, 5d\n"
                "Build :after a1, 7d\n"
                "section B\n"
                "Test :crit, 2026-01-20, 3d\n")
ER_DESIGN = ("erDiagram\n"
             "CUSTOMER ||--o{ ORDER : places\n"
             "ORDER ||--|{ ITEM : contains\n"
             "CUSTOMER {\n"
             "string name\n"
             "int id PK\n"
             "}\n")


def self_note():
    """The note with the four fences of the command and export checks."""
    return ("# plan\n\n```mermaid\n" + GANTT_DESIGN + "```\n\n"
            "text\n\n```mermaid\n" + ER_DESIGN + "```\n\n"
            "```mermaid\nflowchart LR\nA --> B\n```\n\n"
            "```chart\ntype: bar\nlabels: [a, b]\nvalues: [1, 2]\n```\n")


def gantt_day_width(span):
    """The day width of one whole period (the fixed step)."""
    if span <= 60:
        return 16.0
    if span <= 120:
        return 8.0
    if span <= 240:
        return 4.0
    return 2.0


def svg_rects(svg, cls):
    """The rect elements whose class carries the words of `cls`, as the
    (x, y, w, h) floats."""
    want = set(cls.split())
    out = []
    for head in re.findall(r"<rect\b[^>]*>", svg):
        m = re.search(r'class="([^"]+)"', head)
        if m is None or not want.issubset(m.group(1).split()):
            continue
        g = re.search(r' x="([\d.-]+)" y="([\d.-]+)" width="([\d.-]+)" '
                      r'height="([\d.-]+)"', head)
        if g:
            out.append(tuple(map(float, g.groups())))
    return out


def svg_fills(svg, cls):
    """The fill colors of the rect elements that carry the words of
    `cls`."""
    want = set(cls.split())
    out = []
    for head in re.findall(r"<rect\b[^>]*>", svg):
        m = re.search(r'class="([^"]+)"', head)
        if m is None or not want.issubset(m.group(1).split()):
            continue
        g = re.search(r' fill="([^"]+)"', head)
        out.append(g.group(1) if g else None)
    return out


def svg_attrs(svg, cls, attr):
    """One attribute of the first element whose class carries `cls`."""
    for head in re.findall(r"<(?:rect|line|circle)\b[^>]*>", svg):
        m = re.search(r'class="([^"]+)"', head)
        if m is None or cls not in m.group(1).split():
            continue
        g = re.search(r' %s="([^"]+)"' % attr, head)
        return g.group(1) if g else None
    return None


def svg_texts(svg, cls):
    """The text bodies of the text elements of one class."""
    return re.findall(r'<text class="%s"[^>]*>([^<]*)</text>' % cls, svg)


def svg_lines(svg, cls):
    """The line elements of one class as the (x1, y1, x2, y2) floats."""
    out = []
    for body in svg.split('<line class="%s"' % cls)[1:]:
        head = body.split("/>")[0]
        m = re.search(r' x1="([\d.-]+)" y1="([\d.-]+)" x2="([\d.-]+)" '
                      r'y2="([\d.-]+)"', head)
        out.append(tuple(map(float, m.groups())))
    return out


def svg_circles(svg, cls):
    """The circle elements of one class as the (cx, cy, r) floats."""
    out = []
    for body in svg.split('<circle class="%s"' % cls)[1:]:
        head = body.split("/>")[0]
        m = re.search(r' cx="([\d.-]+)" cy="([\d.-]+)" r="([\d.-]+)"', head)
        out.append(tuple(map(float, m.groups())))
    return out


def svg_fill(svg, cls):
    """The fill color of the first rect that carries `cls`."""
    fills = svg_fills(svg, cls)
    return fills[0] if fills else None


def gantt_plot_left(svg):
    """The left edge of the drawing area (the first grid vertical)."""
    return svg_lines(svg, "gantt-grid")[0][0]


def er_box(svg, name):
    """The (x, y, w, h) of the entity box that carries `name`."""
    for body in svg.split("<g")[1:]:
        if ">%s<" % name not in body:
            continue
        m = re.search(r'<rect x="([\d.-]+)" y="([\d.-]+)" width="([\d.-]+)" '
                      r'height="([\d.-]+)"', body)
        return tuple(map(float, m.groups()))
    return None


class T31_01_GanttNotation(TempVaultTest):
    """The closed notation of the gantt subset."""

    def test_the_design_notation_reads(self):
        st = sieve_notes._gantt_parse(GANTT_DESIGN)
        self.assertEqual(st.errors, [])
        self.assertEqual(st.notices, [])
        self.assertEqual(st.title, "Plan")
        self.assertEqual(st.sections, ["A", "B"])
        self.assertEqual([k for k, _r in st.rows],
                         ["section", "task", "task", "section", "task"])
        self.assertEqual([t["name"] for t in st.tasks],
                         ["Design", "Build", "Test"])
        self.assertEqual([t["id"] for t in st.tasks], ["a1", None, None])
        self.assertEqual([t["section"] for t in st.tasks], [0, 0, 1])
        self.assertEqual([t["start"].isoformat() for t in st.tasks],
                         ["2026-01-05", "2026-01-10", "2026-01-20"])
        # the end is exclusive: five days run 01-05 to 01-09
        self.assertEqual([t["end"].isoformat() for t in st.tasks],
                         ["2026-01-10", "2026-01-17", "2026-01-23"])

    def test_the_item_order_is_fixed(self):
        st = sieve_notes._gantt_parse(
            "gantt\nBuild :done, active, b1, 2026-01-05, 2d\n")
        self.assertEqual(st.errors, [])
        self.assertEqual(st.tasks[0]["tags"], ["done", "active"])
        self.assertEqual(st.tasks[0]["id"], "b1")
        # a tag after the id does not read
        self.assertEqual(
            sieve_notes._gantt_parse(
                "gantt\nA :a1, done, 2026-01-05, 2d\n").errors[0]["word"],
            "bad_task")
        # two ids do not read
        self.assertEqual(
            sieve_notes._gantt_parse(
                "gantt\nA :a1, b1, 2026-01-05, 2d\n").errors[0]["word"],
            "bad_task")

    def test_the_start_omits_to_the_previous_end(self):
        st = sieve_notes._gantt_parse(
            "gantt\nDesign :a1, 2026-01-05, 5d\nBuild :7d\n")
        self.assertEqual(st.tasks[1]["start"].isoformat(), "2026-01-10")
        self.assertEqual(st.tasks[1]["end"].isoformat(), "2026-01-17")
        # the single end date omits the start too (the first date is the
        # start only when an end form follows it)
        st = sieve_notes._gantt_parse(
            "gantt\nDesign :a1, 2026-01-05, 5d\nBuild :2026-01-20\n")
        self.assertEqual(st.tasks[1]["start"].isoformat(), "2026-01-10")
        self.assertEqual(st.tasks[1]["end"].isoformat(), "2026-01-20")
        st = sieve_notes._gantt_parse(
            "gantt\nA :2026-01-05, 2026-01-10\nB :b1, 2026-01-14\n")
        self.assertEqual(st.tasks[1]["start"].isoformat(), "2026-01-10")
        self.assertEqual(st.tasks[1]["end"].isoformat(), "2026-01-14")
        self.assertEqual(st.tasks[1]["id"], "b1")
        # the first task cannot omit the start
        self.assertEqual(
            sieve_notes._gantt_parse("gantt\nBuild :7d\n")
            .errors[0]["word"], "bad_task")
        self.assertEqual(
            sieve_notes._gantt_parse("gantt\nBuild :2026-01-10\n")
            .errors[0]["word"], "bad_task")

    def test_after_rides_the_named_end(self):
        st = sieve_notes._gantt_parse(
            "gantt\nA :a1, 2026-01-05, 2d\nB :after a1, 3d\n")
        self.assertEqual(st.tasks[1]["start"].isoformat(), "2026-01-07")
        # an id that no earlier task defined
        self.assertEqual(
            sieve_notes._gantt_parse(
                "gantt\nA :a1, 2026-01-05, 2d\nB :after zz, 3d\n")
            .errors[0]["word"], "unknown_id")
        # the id of the line itself is not defined yet
        self.assertEqual(
            sieve_notes._gantt_parse(
                "gantt\nA :2026-01-05, 2d\nB :x1, after x1, 3d\n")
            .errors[0]["word"], "unknown_id")
        # two ids after `after` do not read
        self.assertEqual(
            sieve_notes._gantt_parse(
                "gantt\nA :a1, 2026-01-05, 2d\nB :b1, 3d\n"
                "C :after a1 b1, 1d\n").errors[0]["word"], "bad_task")

    def test_the_end_date_is_exclusive(self):
        result = render_mermaid(
            "gantt\nA :2026-01-05, 2026-01-10\n")
        self.assertEqual(result["errors"], [])
        st = sieve_notes._gantt_parse("gantt\nA :2026-01-05, 2026-01-10\n")
        self.assertEqual((st.tasks[0]["end"] - st.tasks[0]["start"]).days, 5)
        bars = svg_rects(result["svg"], "task")
        self.assertEqual(bars[0][2], 80.0)
        # an end at or before the start does not read
        self.assertEqual(
            sieve_notes._gantt_parse(
                "gantt\nA :2026-01-10, 2026-01-05\n").errors[0]["word"],
            "bad_task")
        self.assertEqual(
            sieve_notes._gantt_parse(
                "gantt\nA :2026-01-05, 2026-01-05\n").errors[0]["word"],
            "bad_task")

    def test_the_week_length_rides_seven_days(self):
        st = sieve_notes._gantt_parse("gantt\nA :2026-01-05, 2w\n")
        self.assertEqual((st.tasks[0]["end"] - st.tasks[0]["start"]).days, 14)

    def test_a_task_before_any_section_draws(self):
        st = sieve_notes._gantt_parse(
            "gantt\nPre : 2026-01-05, 2d\nsection A\nIn : 2026-01-07, 2d\n")
        self.assertEqual([k for k, _r in st.rows], ["task", "section", "task"])
        self.assertEqual([t["section"] for t in st.tasks], [None, 0])
        result = render_mermaid(
            "gantt\nPre : 2026-01-05, 2d\nsection A\nIn : 2026-01-07, 2d\n")
        # both bars draw with the first color (the tasks before the
        # first section ride it)
        self.assertEqual(result["svg"].count('class="task"'), 2)
        self.assertEqual(
            re.findall(r'<rect class="task" [^>]*fill="([^"]+)"',
                       result["svg"]),
            [CHART_COLORS[0], CHART_COLORS[0]])

    def test_the_comments_and_the_blank_lines_ride_out(self):
        result = render_mermaid(
            "gantt\n%% a comment\n\nA : 2026-01-05, 2d\n%% tail\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["tasks"], 1)

    def test_the_error_words_stop_the_render(self):
        cases = [
            ("plan\nA : 2026-01-05, 1d\n", "missing_header"),
            ("gantt\ndateFormat DD/MM/YYYY\nA : 2026-01-05, 1d\n",
             "unsupported_date_format"),
            ("gantt\ndateFormat\nA : 2026-01-05, 1d\n",
             "unsupported_date_format"),
            ("gantt\nA 2026-01-05, 1d\n", "bad_task"),
            ("gantt\nA :\n", "bad_task"),
            ("gantt\nA : a, 2026-01-05\n", "bad_task"),
            ("gantt\nA : a, 2026-02-30, 1d\n", "bad_date"),
            ("gantt\nA : a, 2026-13-01, 1d\n", "bad_date"),
            ("gantt\nA : a, 2026-01-05, 3h\n", "bad_duration"),
            ("gantt\nA : a, 2026-01-05, 0d\n", "bad_duration"),
            ("gantt\nA : a1, 2026-01-05, 1d\nB :a1, 2d\n", "duplicate_id"),
            ("gantt\nA : 2026-01-05, 1d\nB :after zz, 1d\n", "unknown_id"),
            ("gantt\n", "no_tasks"),
            ("gantt\n%% nothing but comments\n", "no_tasks"),
        ]
        for code, word in cases:
            with self.subTest(word=word):
                result = render_mermaid(code)
                self.assertIsNone(result["svg"], code)
                self.assertEqual(result["errors"][0]["word"], word, code)
        # the words carry the 1-based line inside the code
        self.assertEqual(
            render_mermaid("gantt\ndateFormat DD/MM/YYYY\nA : 2026-01-05, 1d\n")
            ["errors"][0]["line"], 2)
        self.assertEqual(
            render_mermaid("gantt\nA : a, 2026-02-30, 1d\n")
            ["errors"][0]["line"], 2)
        self.assertEqual(
            render_mermaid("gantt\nA : 2026-01-05, 1d\nB :after zz, 1d\n")
            ["errors"][0]["line"], 3)

    def test_the_error_text_carries_no_line_body(self):
        note = self.note_file("```mermaid\ngantt\nA : a, 2026-02-30, 1d\n```\n")
        code, text = run_cli(["diagram", str(note)])
        self.assertEqual(code, 1)
        self.assertEqual(text, "error bad_date line 2\n")
        self.assertNotIn("2026-02-30", text)

    def test_the_notice_words_ride(self):
        # the unsupported tag draws as the plain task
        result = render_mermaid(
            "gantt\nX :milestone, 2026-01-05, 1d\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_tag", 2)])
        self.assertEqual(result["svg"].count('class="task"'), 1)
        self.assertNotIn("task-crit", result["svg"])
        result = render_mermaid(
            "gantt\nX :done, vert, 2026-01-05, 1d\n")
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_tag", 2)])
        self.assertIn('class="task task-done"', result["svg"])
        # the directive heads and the click lines ride out
        for line in ("axisFormat %m/%d", "tickInterval 1day",
                     "excludes weekends", "includes 2026-01-05",
                     "todayMarker off", "weekday mon", "weekend",
                     "inclusiveEndDates", "topAxis", "%%{ init: {} }%%"):
            result = render_mermaid(
                "gantt\n%s\nA : 2026-01-05, 1d\n" % line)
            self.assertEqual([(n["kind"], n["line"])
                              for n in result["notices"]],
                             [("unsupported_directive", 2)], line)
            self.assertIsNotNone(result["svg"], line)
        result = render_mermaid(
            "gantt\nclick A call hi()\nA : 2026-01-05, 1d\n")
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_click", 2)])
        self.assertIsNotNone(result["svg"])
        # a line outside the forms asks for the task word
        self.assertEqual(
            render_mermaid("gantt\nwhatever text\n")["errors"][0]["word"],
            "bad_task")
        self.assertEqual(
            render_mermaid("gantt\nsection\nA : 2026-01-05, 1d\n")
            ["errors"][0]["word"], "bad_task")

    def test_the_limits(self):
        self.assertEqual(
            render_mermaid("gantt\n" + "".join(
                "T%d : 2026-01-05, 1d\n" % i for i in range(101)))
            ["errors"][0]["word"], "too_large")
        self.assertEqual(
            render_mermaid("gantt\n" + "".join(
                "section s%d\nT%d : 2026-01-05, 1d\n" % (i, i)
                for i in range(21)))["errors"][0]["word"], "too_large")
        self.assertEqual(
            render_mermaid("gantt\nA : 2026-01-01, 2001d\n")
            ["errors"][0]["word"], "too_large")
        self.assertEqual(
            render_mermaid("gantt\nA : 2026-01-01, 2000d\n")["errors"], [])
        self.assertEqual(
            render_mermaid("gantt\n%s : 2026-01-05, 1d\n" % ("名" * 61))
            ["errors"][0]["word"], "too_large")
        self.assertEqual(
            render_mermaid("gantt\n%s : 2026-01-05, 1d\n" % ("名" * 60))
            ["errors"], [])
        self.assertEqual(
            render_mermaid("gantt\ntitle %s\nA : 2026-01-05, 1d\n"
                           % ("題" * 61))["errors"][0]["word"], "too_large")


class T31_02_GanttDesignValues(TempVaultTest):
    """The design values of the gantt drawing."""

    def test_the_design_values(self):
        result = render_mermaid(GANTT_DESIGN)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["sections"], 2)
        self.assertEqual(result["tasks"], 3)
        svg = result["svg"]
        left = gantt_plot_left(svg)
        bars = dict(zip(("Design", "Build", "Test"),
                        svg_rects(svg, "task")))
        self.assertEqual(bars["Design"][0], left)
        self.assertEqual(bars["Design"][2], 80.0)
        self.assertEqual(bars["Build"][0], left + 80.0)
        self.assertEqual(bars["Build"][2], 112.0)
        self.assertEqual(bars["Test"][0], left + 240.0)
        self.assertEqual(bars["Test"][2], 48.0)
        for bar in bars.values():
            self.assertEqual(bar[3], 16.0)
        ticks = svg_lines(svg, "gantt-grid")
        self.assertEqual([t[0] for t in ticks],
                         [left, left + 112.0, left + 224.0])
        self.assertEqual(svg_texts(svg, "gantt-grid"),
                         ["2026-01-05", "2026-01-12", "2026-01-19"])
        self.assertEqual(svg_texts(svg, "gantt-section"), ["A", "B"])
        self.assertEqual(svg_texts(svg, "gantt-label"),
                         ["Design", "Build", "Test"])
        self.assertEqual(svg.count('class="task task-crit"'), 1)
        self.assertEqual(svg.count('class="task task-done"'), 0)
        self.assertEqual(svg.count('class="task task-active"'), 0)
        self.assertIn('aria-label="ガントチャート Plan"', svg)

    def test_the_day_widths_and_the_tick_steps(self):
        for days, width, step in ((60, 16.0, 7), (61, 8.0, 14),
                                  (120, 8.0, 14), (121, 4.0, 28),
                                  (240, 4.0, 28), (241, 2.0, 56)):
            with self.subTest(days=days):
                result = render_mermaid(
                    "gantt\nOne : 2026-01-01, %dd\nTiny : 2026-01-01, 1d\n"
                    % days)
                svg = result["svg"]
                # the one-day bar carries the day width
                bars = svg_rects(svg, "task")
                self.assertEqual(bars[1][2], width)
                # the ticks sit about 112 apart
                lefts = [line[0] for line in svg_lines(svg, "gantt-grid")]
                self.assertEqual(lefts[1] - lefts[0], width * step)

    def test_the_section_colors_ride_in_order(self):
        code = ("gantt\nPre : 2026-01-05, 1d\nsection A\nA1 : 2026-01-06, 1d\n"
                "section B\nB1 : 2026-01-07, 1d\n")
        result = render_mermaid(code)
        self.assertEqual(result["errors"], [])
        # the tasks before the first section ride the first color
        self.assertEqual(svg_fill(result["svg"], "task"),
                         CHART_COLORS[0])
        fills = re.findall(r'<rect class="task" [^>]*fill="([^"]+)"',
                           result["svg"])
        self.assertEqual(fills, [CHART_COLORS[0], CHART_COLORS[0],
                                 CHART_COLORS[1]])
        # the ninth section rides the first color again
        sections = "".join("section s%d\nT%d : 2026-01-05, 1d\n" % (i, i)
                           for i in range(9))
        result = render_mermaid("gantt\n" + sections)
        fills = re.findall(r'<rect class="task" [^>]*fill="([^"]+)"',
                           result["svg"])
        self.assertEqual(fills[-1], CHART_COLORS[0])
        self.assertEqual(fills[-2], CHART_COLORS[7])

    def test_the_tags_stack_the_classes(self):
        result = render_mermaid(
            "gantt\nA :done, 2026-01-05, 2d\nB :active, 2026-01-05, 2d\n"
            "C :crit, 2026-01-05, 2d\n"
            "D :done, active, crit, 2026-01-05, 2d\n")
        self.assertEqual(result["errors"], [])
        svg = result["svg"]
        self.assertIn('class="task task-done"', svg)
        self.assertIn('class="task task-active"', svg)
        self.assertIn('class="task task-crit"', svg)
        self.assertIn('class="task task-done task-active task-crit"', svg)
        done = [body.split("/>")[0]
                for body in svg.split('class="task task-done"')[1:]]
        self.assertIn(' fill-opacity="0.4"', done[0])
        active = svg.split('class="task task-active"')[1].split("/>")[0]
        self.assertIn(' stroke-width="2"', active)
        self.assertEqual(svg_fill(svg, "task task-crit"), "#D55E00")

    def test_the_fullwidth_names_widen_the_label_column(self):
        wide = render_mermaid("gantt\n設計と実装 : 2026-01-05, 5d\n")
        narrow = render_mermaid("gantt\nDesign : 2026-01-05, 5d\n")
        # 五文字の全角は 70、六文字の半角は 48: the column follows the
        # wider name and the bars shift with it
        self.assertEqual(gantt_plot_left(wide["svg"]),
                         gantt_plot_left(narrow["svg"]) + 22.0)
        bars = svg_rects(wide["svg"], "task")
        self.assertEqual(bars[0][2], 80.0)

    def test_the_svg_keeps_the_surface_rules(self):
        svg = render_mermaid(GANTT_DESIGN)["svg"]
        self.assertNotIn("<script", svg)
        self.assertNotIn("foreignObject", svg)
        self.assertNotIn("id=", svg)
        self.assertNotIn("href", svg)
        self.assertIn('role="img"', svg)
        # the coordinates carry one decimal (the font size may stay an
        # integer)
        for number in re.findall(r'(?:x1|x2|y1|y2|x|y|width|height|cx|cy|r)='
                                 r'"([\d.-]+)"', svg):
            self.assertRegex(number, r"^-?\d+\.\d$", number)

    def test_the_leap_day_rides(self):
        # the leap day carries a tick (the seventh day of the period)
        result = render_mermaid("gantt\nA :2028-02-22, 8d\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(svg_texts(result["svg"], "gantt-grid"),
                         ["2028-02-22", "2028-02-29"])
        # the bars cross the leap day (two days from 02-28 end at 03-01)
        result = render_mermaid("gantt\nA :2028-02-28, 2d\n")
        self.assertEqual(result["errors"], [])
        st = sieve_notes._gantt_parse("gantt\nA :2028-02-28, 2d\n")
        self.assertEqual(st.tasks[0]["end"].isoformat(), "2028-03-01")
        self.assertEqual(svg_rects(result["svg"], "task")[0][2], 32.0)

    def test_the_english_words(self):
        result = render_mermaid(GANTT_DESIGN, lang="en")
        self.assertIn('aria-label="Gantt chart Plan"', result["svg"])
        plain = render_mermaid("gantt\nA : 2026-01-05, 1d\n", lang="en")
        self.assertIn('aria-label="Gantt chart"', plain["svg"])

    def test_the_same_input_draws_the_same_bytes(self):
        first = render_mermaid(GANTT_DESIGN)
        second = render_mermaid(GANTT_DESIGN)
        self.assertEqual(first["svg"], second["svg"])


class T31_03_ERNotation(TempVaultTest):
    """The closed notation of the ER subset."""

    def test_the_design_notation_reads(self):
        st = sieve_notes._er_parse(ER_DESIGN)
        self.assertEqual(st.errors, [])
        self.assertEqual(st.notices, [])
        self.assertEqual(st.node_order, ["CUSTOMER", "ORDER", "ITEM"])
        self.assertEqual(st.direction, "lr")
        self.assertEqual([(e["src"], e["dst"], e["style"])
                          for e in st.edges],
                         [("CUSTOMER", "ORDER", "solid"),
                          ("ORDER", "ITEM", "solid")])
        self.assertEqual([e["end_src"] for e in st.edges],
                         ["one", "one"])
        self.assertEqual([e["end_dst"] for e in st.edges],
                         ["zero_many", "one_many"])
        self.assertEqual(st.attrs["CUSTOMER"],
                         [{"type": "string", "name": "name", "keys": []},
                          {"type": "int", "name": "id", "keys": ["PK"]}])

    def test_the_cardinalities_carry_the_four_marks(self):
        for left, right in (("||", "||"), ("|o", "o|"), ("}o", "o{"),
                            ("}|", "|{")):
            with self.subTest(left=left, right=right):
                code = "erDiagram\nA %s--%s B : uses\n" % (left, right)
                result = render_mermaid(code)
                self.assertEqual(result["errors"], [], code)
                self.assertEqual(result["relations"], 1, code)
        # the mark kinds of the parse
        st = sieve_notes._er_parse("erDiagram\nA ||--|| B : a\nA |o--o| B : b\n"
                                   "A }o--o{ B : c\nA }|--|{ B : d\n")
        self.assertEqual([(e["end_src"], e["end_dst"]) for e in st.edges],
                         [("one", "one"), ("zero_one", "zero_one"),
                          ("zero_many", "zero_many"),
                          ("one_many", "one_many")])

    def test_the_dotted_line_carries_the_dasharray(self):
        st = sieve_notes._er_parse("erDiagram\nA ..B : x\n")
        self.assertEqual(st.errors[0]["word"], "bad_relation")
        result = render_mermaid("erDiagram\nA }o..|| B : x\n")
        self.assertEqual(result["errors"], [])
        self.assertIn('stroke-dasharray="4 3"', result["svg"])
        self.assertEqual(
            sieve_notes._er_parse("erDiagram\nA }o..|| B : x\n").edges[0]
            ["style"], "dotted")

    def test_the_labels(self):
        result = render_mermaid(
            'erDiagram\nA ||--o{ B : places\n'
            'A ||--o{ B : "has many orders"\n')
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["relations"], 2)
        self.assertEqual(result["svg"].count('class="edge-label"'), 2)
        # the label is required
        self.assertEqual(
            render_mermaid("erDiagram\nA ||--o{ B\n")
            ["errors"][0]["word"], "bad_relation")
        self.assertEqual(
            render_mermaid("erDiagram\nA ||--o{ B : two words\n")
            ["errors"][0]["word"], "bad_relation")
        self.assertEqual(
            render_mermaid('erDiagram\nA ||--o{ B : "unclosed\n')
            ["errors"][0]["word"], "bad_relation")

    def test_the_entity_names(self):
        result = render_mermaid(
            'erDiagram\n"My Customer" ||--o{ ORDER : places\n')
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["entities"], 2)
        self.assertIn(">My Customer<", result["svg"])
        # an invalid name asks for the entity word
        self.assertEqual(
            render_mermaid("erDiagram\n9x ||--o{ B : x\n")
            ["errors"][0]["word"], "bad_entity")
        self.assertEqual(
            render_mermaid('erDiagram\n"" ||--o{ B : x\n')
            ["errors"][0]["word"], "bad_entity")
        self.assertEqual(
            render_mermaid('erDiagram\n"unclosed ||--o{ B : x\n')
            ["errors"][0]["word"], "bad_entity")
        # a bare entity line defines the entity alone
        result = render_mermaid(
            "erDiagram\nCUSTOMER\nORDER\nCUSTOMER ||--o{ ORDER : places\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["entities"], 2)
        self.assertEqual(result["relations"], 1)

    def test_the_attributes(self):
        result = render_mermaid(
            "erDiagram\nA {\nint id PK\nstring name\n"
            "int ref FK, UK \"refers the order\"\n}\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_attribute_comment", 5)])
        st = sieve_notes._er_parse(
            "erDiagram\nA {\nint id PK\nstring name\n"
            "int ref FK, UK \"refers the order\"\n}\n")
        self.assertEqual(st.attrs["A"],
                         [{"type": "int", "name": "id", "keys": ["PK"]},
                          {"type": "string", "name": "name", "keys": []},
                          {"type": "int", "name": "ref",
                           "keys": ["FK", "UK"]}])
        svg = result["svg"]
        self.assertNotIn("refers the order", svg)
        self.assertEqual(svg.count('class="entity-attr"'), 8)
        # a lowercase key and a bare extra word do not read
        self.assertEqual(
            render_mermaid("erDiagram\nA {\nint id pk\n}\n")
            ["errors"][0]["word"], "bad_attribute")
        self.assertEqual(
            render_mermaid("erDiagram\nA {\nint id extra\n}\n")
            ["errors"][0]["word"], "bad_attribute")
        self.assertEqual(
            render_mermaid("erDiagram\nA {\nint id PK,\n}\n")
            ["errors"][0]["word"], "bad_attribute")
        self.assertEqual(
            render_mermaid("erDiagram\nA {\nint\n}\n")
            ["errors"][0]["word"], "bad_attribute")
        self.assertEqual(
            render_mermaid("erDiagram\nA {\nint id PK \"unclosed\n}\n")
            ["errors"][0]["word"], "bad_attribute")

    def test_the_direction_lines(self):
        self.assertEqual(sieve_notes._er_parse(
            "erDiagram\ndirection TB\nA ||--o{ B : x\n").direction, "td")
        for word, expect in (("TD", "td"), ("LR", "lr"), ("RL", "rl"),
                             ("BT", "bt"), ("tb", "td"), ("lr", "lr")):
            self.assertEqual(sieve_notes._er_parse(
                "erDiagram\ndirection %s\nA ||--o{ B : x\n"
                % word).direction, expect, word)
        self.assertEqual(
            render_mermaid("erDiagram\ndirection XX\nA ||--o{ B : x\n")
            ["errors"][0]["word"], "bad_direction")
        self.assertEqual(
            render_mermaid("erDiagram\ndirection\n")
            ["errors"][0]["word"], "bad_direction")

    def test_the_error_words_stop_the_render(self):
        cases = [
            ("erDiagram", None),
            ("plan\nA ||--o{ B : x\n", "missing_header"),
            ("erDiagram\nA ||--o{ B\n", "bad_relation"),
            ("erDiagram\nA ||==o{ B : x\n", "bad_relation"),
            ("erDiagram\nA ||--o{ B : x extra\n", "bad_relation"),
            ("erDiagram\nA |x--o{ B : x\n", "bad_cardinality"),
            ("erDiagram\nA ||--|x B : x\n", "bad_cardinality"),
            ("erDiagram\nA ||--}o B : x\n", "bad_cardinality"),
            ("erDiagram\nA ||--x{ B : x\n", "bad_relation"),
            ("erDiagram\nA ||-- B : x\n", "bad_relation"),
            ("erDiagram\nA {\nint id\n", "unclosed_block"),
            ("erDiagram\nA ||--o{ B : x\n}\n", "bad_attribute"),
            ("erDiagram\n9x ||--o{ B : x\n", "bad_entity"),
            ("erDiagram\nA {\nint id extra\n}\n", "bad_attribute"),
            ("erDiagram\nA {\nint id pk\n}\n", "bad_attribute"),
        ]
        for code, word in cases:
            with self.subTest(word=word):
                result = render_mermaid(code)
                if word is None:
                    self.assertEqual(result["errors"], [], code)
                    self.assertIsNotNone(result["svg"], code)
                    self.assertEqual(result["entities"], 0, code)
                else:
                    self.assertIsNone(result["svg"], code)
                    self.assertEqual(result["errors"][0]["word"], word, code)

    def test_the_notice_words_ride(self):
        code = ("erDiagram\nstyle A fill:#f00\nA ||--o{ B : x\n"
                "classDef good fill:#0f0\nclick A call hi()\n"
                "CUSTOMER[the client] ||--o{ D : buys\n"
                "%%{ init: {} }%%\n")
        result = render_mermaid(code)
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_style", 2),
                          ("unsupported_style", 4),
                          ("unsupported_click", 5),
                          ("unsupported_directive", 6),
                          ("unsupported_directive", 7)])
        self.assertIsNotNone(result["svg"])
        self.assertEqual(result["entities"], 4)
        # the alias draws nothing: the id stays
        self.assertNotIn("the client", result["svg"])
        self.assertIn(">CUSTOMER<", result["svg"])
        # the self loop rides out with the notice
        result = render_mermaid("erDiagram\nA ||--o{ A : self\n"
                                "A ||--o{ B : x\n")
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("self_loop_skipped", 2)])
        self.assertEqual(result["relations"], 1)
        self.assertEqual(result["entities"], 2)

    def test_the_limits(self):
        self.assertEqual(
            render_mermaid("erDiagram\n" + "".join(
                "E%d ||--o{ E%d : r\n" % (i, i + 1) for i in range(100)))
            ["errors"][0]["word"], "too_large")
        self.assertEqual(
            render_mermaid("erDiagram\n" + "".join(
                "A ||--o{ B : r%d\n" % i for i in range(201)))
            ["errors"][0]["word"], "too_large")
        self.assertEqual(
            render_mermaid("erDiagram\nA {\n" + "".join(
                "int f%d\n" % i for i in range(51)) + "}\n")
            ["errors"][0]["word"], "too_large")
        self.assertEqual(
            render_mermaid("erDiagram\n%s ||--o{ B : x\n" % ("N" * 61))
            ["errors"][0]["word"], "too_large")
        self.assertEqual(
            render_mermaid("erDiagram\nA ||--o{ B : %s\n" % ("ラ" * 61))
            ["errors"][0]["word"], "too_large")
        self.assertEqual(
            render_mermaid("erDiagram\nA {\n%s f\n}\n" % ("T" * 61))
            ["errors"][0]["word"], "too_large")

    def test_two_blocks_of_one_entity_merge(self):
        st = sieve_notes._er_parse(
            "erDiagram\nA {\nint id\n}\nB ||--o{ A : x\nA {\nstring name\n}\n")
        self.assertEqual(st.errors, [])
        self.assertEqual(len(st.attrs["A"]), 2)


class T31_04_ERDesignValues(TempVaultTest):
    """The design values of the ER drawing."""

    def test_the_design_values(self):
        result = render_mermaid(ER_DESIGN)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["entities"], 3)
        self.assertEqual(result["relations"], 2)
        svg = result["svg"]
        # the layers ride the appearance order
        st = sieve_notes._er_parse(ER_DESIGN)
        layer = sieve_notes._mermaid_layers(st,
                                            sieve_notes._mermaid_back_edges(
                                                st))
        self.assertEqual([layer[nid] for nid in st.node_order],
                         [0, 1, 2])
        # the boxes
        customer = er_box(svg, "CUSTOMER")
        order = er_box(svg, "ORDER")
        item = er_box(svg, "ITEM")
        self.assertEqual(customer, (8.0, 8.0, 160.0, 72.0))
        self.assertEqual(order[2:], (72.0, 32.0))
        self.assertEqual(item[2:], (64.0, 32.0))
        # the columns sit at the padding, the type column and the name
        # column
        self.assertEqual(
            re.findall(r'<text class="entity-attr" x="([\d.]+)"', svg),
            ["24.0", "88.0", "24.0", "88.0", "136.0"])
        # the end marks: two ticks at 4 and 8 from the CUSTOMER box, the
        # foot and the circle at the ORDER box of the first line, two
        # ticks at the ORDER box of the second line, the foot and one
        # tick at the ITEM box
        marks = svg_lines(svg, "edge")
        customer_marks = [m for m in marks if abs(m[0] - 172.0) < 0.05
                          or abs(m[0] - 176.0) < 0.05]
        self.assertEqual(len(customer_marks), 2)
        foots = [m for m in marks if abs(m[0] - 230.0) < 0.05
                 or abs(m[0] - 374.0) < 0.05]
        self.assertEqual(len(foots), 6)
        circles = svg_circles(svg, "edge")
        self.assertEqual(circles, [(224.0, 24.0, 3.0)])
        item_tick = [m for m in marks if abs(m[0] - 370.0) < 0.05]
        self.assertEqual(len(item_tick), 1)
        # the lines carry no dasharray and no marker
        self.assertNotIn("stroke-dasharray", svg)
        self.assertNotIn("marker", svg)
        self.assertNotIn("id=", svg)
        # the labels ride the middle of the lines
        self.assertEqual(svg_texts(svg, "edge-label"), ["places", "contains"])
        self.assertIn('aria-label="ER図"', svg)

    def test_the_parallel_relations_draw_separate_lines(self):
        result = render_mermaid(
            "erDiagram\nA ||--o{ B : first\nA }|--|| B : second\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["relations"], 2)
        self.assertEqual(result["svg"].count('<path class="edge"'), 2)

    def test_the_direction_tb_swaps_the_axes(self):
        result = render_mermaid(
            "erDiagram\ndirection TB\n" + ER_DESIGN[10:])
        self.assertEqual(result["errors"], [])
        svg = result["svg"]
        customer = er_box(svg, "CUSTOMER")
        order = er_box(svg, "ORDER")
        item = er_box(svg, "ITEM")
        # the layer axis rides y now: the boxes stack downwards
        self.assertLess(customer[1], order[1])
        self.assertLess(order[1], item[1])
        self.assertEqual(customer[2], 160.0)
        self.assertEqual(order[2], 72.0)

    def test_the_other_directions_draw(self):
        for word in ("TD", "LR", "RL", "BT", "tb"):
            result = render_mermaid(
                "erDiagram\ndirection %s\n" % word + ER_DESIGN[10:])
            self.assertEqual(result["errors"], [], word)
            self.assertEqual(result["relations"], 2, word)

    def test_the_english_words(self):
        result = render_mermaid(ER_DESIGN, lang="en")
        self.assertIn('aria-label="ER diagram"', result["svg"])

    def test_the_same_input_draws_the_same_bytes(self):
        first = render_mermaid(ER_DESIGN)
        second = render_mermaid(ER_DESIGN)
        self.assertEqual(first["svg"], second["svg"])

    def test_the_svg_keeps_the_surface_rules(self):
        svg = render_mermaid(ER_DESIGN)["svg"]
        self.assertNotIn("<script", svg)
        self.assertNotIn("foreignObject", svg)
        self.assertNotIn("href", svg)
        self.assertIn('role="img"', svg)
        for number in re.findall(r'(?:x1|x2|y1|y2|x|y|width|height|cx|cy|r)='
                                 r'"([\d.-]+)"', svg):
            self.assertRegex(number, r"^-?\d+\.\d$", number)


class T31_05_DiagramCommand(TempVaultTest):
    """The `diagram` command counts the two new subsets."""

    NOTE = ("# plan\n\n```mermaid\n" + GANTT_DESIGN + "```\n\n"
            "text\n\n```mermaid\n" + ER_DESIGN + "```\n\n"
            "```mermaid\nflowchart LR\nA --> B\n```\n\n"
            "```chart\ntype: bar\nlabels: [a, b]\nvalues: [1, 2]\n```\n")

    def test_the_json_counts_of_the_two_diagrams(self):
        note = self.note_file(self.NOTE)
        code, text = run_cli(["diagram", str(note), "--block", "1",
                              "--json"])
        self.assertEqual(code, 0)
        data = json.loads(text)
        self.assertEqual(data["ok"], True)
        self.assertEqual((data["notices"], data["errors"]), (0, 0))
        self.assertEqual((data["sections"], data["tasks"]), (2, 3))
        self.assertNotIn("nodes", data)
        code, text = run_cli(["diagram", str(note), "--block", "2",
                              "--json"])
        self.assertEqual(code, 0)
        data = json.loads(text)
        self.assertEqual((data["entities"], data["relations"]), (3, 2))
        self.assertNotIn("sections", data)
        # the older shapes stay
        code, text = run_cli(["diagram", str(note), "--block", "3",
                              "--json"])
        data = json.loads(text)
        self.assertEqual((data["nodes"], data["edges"]), (2, 1))
        code, text = run_cli(["diagram", str(note), "--block", "4",
                              "--json"])
        data = json.loads(text)
        self.assertEqual((data["series"], data["points"]), (1, 2))

    def test_the_svg_and_the_lang_ride_the_output(self):
        note = self.note_file(self.NOTE)
        code, text = run_cli(["diagram", str(note), "--block", "1"])
        self.assertEqual(code, 0)
        self.assertIn('class="gantt-grid"', text)
        code, text = run_cli(["diagram", str(note), "--block", "2"])
        self.assertIn('class="entity-name"', text)
        code, text = run_cli(["diagram", str(note), "--block", "1",
                              "--lang", "en"])
        self.assertIn('aria-label="Gantt chart Plan"', text)
        code, text = run_cli(["diagram", str(note), "--block", "2",
                              "--lang", "en"])
        self.assertIn('aria-label="ER diagram"', text)

    def test_the_errors_and_the_exit_codes(self):
        bad = self.note_file(
            "# bad\n\n```mermaid\ngantt\nA : a, 2026-02-30, 1d\n```\n")
        code, text = run_cli(["diagram", str(bad)])
        self.assertEqual(code, 1)
        self.assertEqual(text, "error bad_date line 2\n")
        noticed = self.note_file(
            "# noticed\n\n```mermaid\ngantt\naxisFormat %m\n"
            "A : 2026-01-05, 1d\n```\n")
        code, text = run_cli(["diagram", str(noticed)])
        self.assertEqual(code, 1)
        self.assertIn("<svg", text)
        self.assertIn("notice unsupported_directive line 2", text)
        # the counts of an errored render stay the partial ones
        code, text = run_cli(["diagram", str(bad), "--json"])
        data = json.loads(text)
        self.assertEqual(data["ok"], False)
        self.assertEqual((data["errors"], data["sections"], data["tasks"]),
                         (1, 0, 0))

    def test_the_output_file_rides_with_the_json(self):
        note = self.note_file(self.NOTE)
        root = note.parent
        code, text = run_cli(["diagram", str(note), "--block", "1",
                              "-o", str(root / "out.svg"), "--json"])
        self.assertEqual(code, 0)
        self.assertIn('"sections"', text)
        self.assertIn("gantt-grid", (root / "out.svg").read_text(
            encoding="utf-8"))

    def test_the_bare_text_rides_the_mermaid_path(self):
        bare = self.note_file(GANTT_DESIGN)
        code, text = run_cli(["diagram", str(bare)])
        self.assertEqual(code, 0)
        self.assertIn('class="gantt-grid"', text)
        bare_er = self.note_file(ER_DESIGN)
        code, text = run_cli(["diagram", str(bare_er)])
        self.assertEqual(code, 0)
        self.assertIn('class="entity-name"', text)

    def test_the_block_count_runs_in_note_order(self):
        note = self.note_file(self.NOTE)
        blocks = find_mermaid_blocks(self.NOTE)
        self.assertEqual(len(blocks), 3)
        self.assertEqual([b["start"] for b in blocks], [3, 16, 26])


class T31_06_ExportsAndRegression(TempVaultTest):
    """The exports carry the two figures; the old bytes stay."""

    def test_the_four_figures_export(self):
        root = self.make_vault({"a.md": self_note()})
        with tempfile.TemporaryDirectory() as td:
            sieve_notes.export_html(str(root), "a.md", td, diagrams=True)
            page = (Path(td) / "a.html").read_text(encoding="utf-8")
            self.assertEqual(page.count('<figure class="diagram">'), 4)
            self.assertEqual(page.count("<svg"), 4)
            self.assertIn("gantt-grid", page)
            self.assertIn("entity-name", page)
            self.assertIn("chart-bar", page)
            # the figure number rides every fence; only the flowchart
            # carries a marker, so the page keeps arrow-3 alone
            self.assertIn('id="arrow-3"', page)
            self.assertEqual(page.count("url(#arrow-"), 1)

    def test_without_the_flag_the_fences_stay(self):
        root = self.make_vault({"a.md": self_note()})
        with tempfile.TemporaryDirectory() as td1, \
                tempfile.TemporaryDirectory() as td2:
            sieve_notes.export_html(str(root), "a.md", td1)
            sieve_notes.export_html(str(root), "a.md", td2)
            self.assertEqual((Path(td1) / "a.html").read_bytes(),
                             (Path(td2) / "a.html").read_bytes())
            page = (Path(td1) / "a.html").read_text(encoding="utf-8")
            self.assertNotIn('<figure class="diagram">', page)
            self.assertEqual(page.count("language-mermaid"), 3)

    def test_the_notice_line_rides_the_new_figures(self):
        root = self.make_vault({
            "a.md": ("# n\n\n```mermaid\ngantt\naxisFormat %m\n"
                     "A : 2026-01-05, 1d\n```\n\n"
                     "```mermaid\nerDiagram\n"
                     'A {\nint id "the key"\n}\nB ||--o{ A : x\n```\n'),
        })
        with tempfile.TemporaryDirectory() as td:
            sieve_notes.export_html(str(root), "a.md", td, diagrams=True)
            page = (Path(td) / "a.html").read_text(encoding="utf-8")
            self.assertEqual(
                page.count('<p class="diagram-note">1 行は描いていません'
                           "</p>"), 2)

    def test_an_error_block_stays_the_code_form_with_the_flag(self):
        root = self.make_vault({
            "b.md": "# b\n\n```mermaid\ngantt\nA : a, 2026-02-30, 1d\n```\n",
        })
        with tempfile.TemporaryDirectory() as td:
            sieve_notes.export_html(str(root), "b.md", td, diagrams=True)
            page = (Path(td) / "b.html").read_text(encoding="utf-8")
            self.assertIn("language-mermaid", page)
            self.assertNotIn('<figure class="diagram">', page)

    def test_the_site_and_the_book_carry_the_new_figures(self):
        root = self.make_vault({"a.md": self_note()})
        with tempfile.TemporaryDirectory() as td:
            data = sieve_notes.export_vault(str(root), td, diagrams=True)
            self.assertEqual(data.get("error"), None)
            page = (Path(td) / "a.html").read_text(encoding="utf-8")
            self.assertEqual(page.count("<svg"), 4)

    def test_the_book_passes_epubcheck_with_the_new_figures(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        root = self.make_vault({"a.md": self_note()})
        book = Path(tempfile.mkdtemp(prefix="nt031-epub-")) / "b.epub"
        data = sieve_notes.export_epub(str(root), str(book), diagrams=True)
        self.assertEqual(data.get("error"), None)
        check = EpubCheck(str(book))
        self.assertTrue(check.valid, check.messages)

    def test_the_svgs_of_030_stay_byte_identical(self):
        fixture = REPO / "tests" / "fixtures" / "mermaid_030.json"
        cases = json.loads(fixture.read_text(encoding="utf-8"))
        for name, case in cases.items():
            with self.subTest(name=name):
                result = render_mermaid(case["code"])
                self.assertEqual(result["svg"], case["svg"])
                for key, value in case.items():
                    if key in ("nodes", "edges", "series", "points"):
                        self.assertEqual(result[key], value)

    def test_the_type_words_of_the_removed_diagrams_draw(self):
        self.assertNotIn("gantt", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("erDiagram", MERMAID_DIAGRAM_TYPE_WORDS)
        # 0.34.0: the sequence diagrams, the mind maps and the
        # timelines ride their own subsets too
        self.assertNotIn("sequenceDiagram", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("mindmap", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("timeline", MERMAID_DIAGRAM_TYPE_WORDS)
        # 0.36.0: the class diagram rides its own subset too
        self.assertNotIn("classDiagram", MERMAID_DIAGRAM_TYPE_WORDS)


class T31_07_DiagnoseChecks(TempVaultTest):
    """`diagnose --checks mermaid` observes the new closed words."""

    def test_the_check_picks_the_new_words(self):
        root = self.make_vault({
            "a.md": ("# a\n\n```mermaid\ngantt\nA : a, 2026-02-30, 1d\n"
                     "```\n\n```mermaid\ngantt\naxisFormat %m\n"
                     "A : 2026-01-05, 1d\n```\n\n"
                     "```mermaid\nerDiagram\nA ||--o{ B\n```\n\n"
                     "```mermaid\nerDiagram\nA {\nint id \"the key\"\n}\n"
                     "```\n"),
        })
        data = sieve_notes.diagnose_vault(str(root),
                                          checks=("mermaid",))
        self.assertEqual(data["counts"]["mermaid_syntax_error"], 2)
        self.assertEqual(data["counts"]["mermaid_unsupported"], 2)
        rows = [(f["note"], f["line"], f["kind"], f["name"])
                for f in data["findings"]
                if f["kind"].startswith("mermaid")]
        # the finding line is the note line of the code line
        self.assertEqual(rows, [
            ("a.md", 5, "mermaid_syntax_error", "bad_date"),
            ("a.md", 10, "mermaid_unsupported", "unsupported_directive"),
            ("a.md", 16, "mermaid_syntax_error", "bad_relation"),
            ("a.md", 22, "mermaid_unsupported",
             "unsupported_attribute_comment"),
        ])

    def test_the_kinds_ride_the_report_only_when_the_check_runs(self):
        root = self.make_vault({
            "a.md": "# a\n\n```mermaid\ngantt\nA : a, 2026-02-30, 1d\n```\n",
        })
        data = sieve_notes.diagnose_vault(str(root))
        self.assertNotIn("mermaid_syntax_error", data["counts"])
        data = sieve_notes.diagnose_vault(str(root), checks=("mermaid",))
        self.assertEqual(data["counts"]["mermaid_syntax_error"], 1)

    def test_the_word_list_stays_closed(self):
        # 0.35.0: the canvas check rides the diagnose checks
        self.assertEqual(len(DIAGNOSE_CHECKS), 7)
        self.assertIn("mermaid", DIAGNOSE_CHECKS)


class T31_08_PropertyTests(unittest.TestCase):
    """The fixed-seed invariants: no exception, the same bytes, the bars
    inside the drawing area, the after bars ride the named ends and the
    layers run monotone."""

    def test_the_random_plans_draw_deterministically(self):
        rng = random.Random(3101)
        for round_no in range(80):
            tasks = []
            ends = {}
            day = date(2026, 1, 1) + timedelta(days=rng.randint(0, 400))
            lines = []
            sections = 0
            if rng.random() < 0.5:
                lines.append("title 計画 %d" % round_no)
            for i in range(rng.randint(1, 30)):
                if rng.random() < 0.25:
                    lines.append("section 工程%d" % sections)
                    sections += 1
                name = rng.choice(
                    ("設計", "実装", "Test%d" % i, "review %d" % i,
                     "_COMPILE", "a" * rng.randint(1, 20)))
                items = []
                if rng.random() < 0.6:
                    items += rng.sample(GANTT_TAGS,
                                        rng.randint(1, len(GANTT_TAGS)))
                if rng.random() < 0.2:
                    items.append("milestone")
                task_id = None
                if rng.random() < 0.5:
                    task_id = "t%d_%d" % (round_no, i)
                    items.append(task_id)
                start_choice = rng.random()
                if start_choice < 0.4 and ends:
                    ref = rng.choice(sorted(ends))
                    items.append("after %s" % ref)
                    start = ends[ref]
                elif start_choice < 0.6 and tasks:
                    # the omitted start rides the previous end
                    start = tasks[-1][2]
                else:
                    start = day + timedelta(days=rng.randint(0, 40)
                                            + 3 * i)
                    items.append(start.isoformat())
                if rng.random() < 0.6:
                    length = rng.randint(1, 20)
                    items.append("%dd" % length)
                    end = start + timedelta(days=length)
                else:
                    end = start + timedelta(days=rng.randint(1, 20))
                    items.append(end.isoformat())
                lines.append("%s : %s" % (name, ", ".join(items)))
                tasks.append((task_id, start, end, name))
                if task_id is not None:
                    ends[task_id] = end
            code = "gantt\n" + "\n".join(lines) + "\n"
            try:
                result = render_mermaid(code)
            except Exception as exc:  # noqa: BLE001
                self.fail("raised %r on %r" % (exc, code))
            self.assertEqual(result["errors"], [], code)
            self.assertEqual(result["sections"], sections, code)
            self.assertEqual(result["tasks"], len(tasks), code)
            self.assertEqual(result["svg"], render_mermaid(code)["svg"],
                             "round %d" % round_no)
            # the exact geometry: every bar sits at its day offsets and
            # stays inside the drawing area
            svg = result["svg"]
            left = gantt_plot_left(svg)
            first = min(t[1] for t in tasks)
            span = (max(t[2] for t in tasks) - first).days
            width = gantt_day_width(span)
            bars = svg_rects(svg, "task")
            self.assertEqual(len(bars), len(tasks), code)
            for (_tid, start, end, _name), bar in zip(tasks, bars):
                self.assertEqual(bar[0],
                                 left + (start - first).days * width)
                self.assertEqual(bar[2], (end - start).days * width)
                self.assertGreaterEqual(bar[0], left - 0.05)
                self.assertLessEqual(bar[0] + bar[2],
                                     left + span * width + 0.05)

    def test_the_after_bars_start_at_the_named_right_edge(self):
        rng = random.Random(3102)
        for _round in range(40):
            lines = []
            ends = {}
            day = date(2027, 3, 1)
            ids = []
            for i in range(rng.randint(2, 12)):
                task_id = "s%d" % i
                ids.append(task_id)
                if i == 0 or rng.random() < 0.5:
                    start_text = (day + timedelta(
                        days=rng.randint(0, 60))).isoformat()
                else:
                    start_text = "after %s" % rng.choice(ids[:-1])
                lines.append("T%d :%s, %s, %dd"
                             % (i, task_id, start_text,
                                rng.randint(1, 10)))
            code = "gantt\n" + "\n".join(lines) + "\n"
            result = render_mermaid(code)
            self.assertEqual(result["errors"], [], code)
            svg = result["svg"]
            left = gantt_plot_left(svg)
            bars = svg_rects(svg, "task")
            spans = {}
            for i, bar in enumerate(bars):
                spans["s%d" % i] = (bar[0], bar[0] + bar[2])
            for i, line in enumerate(lines):
                if " after " in line:
                    ref = line.split(" after ")[1].split(",")[0]
                    self.assertEqual(bars[i][0], spans[ref][1], line)

    def test_the_random_er_diagrams_draw_monotone(self):
        rng = random.Random(3103)
        for round_no in range(60):
            count = rng.randint(2, 12)
            names = []
            for i in range(count):
                pick = rng.randint(0, 3)
                if pick == 0:
                    names.append("TABLE_%d" % i)
                elif pick == 1:
                    names.append('"注文 %d"' % i)
                elif pick == 2:
                    names.append("e-%d" % i)
                else:
                    names.append("x%d" % i)
            lines = []
            relations = []
            for _ in range(rng.randint(1, 20)):
                a = rng.choice(names)
                b = rng.choice(names)
                if a == b:
                    continue
                left = rng.choice(("||", "|o", "}o", "}|"))
                right = rng.choice(("||", "o|", "o{", "|{"))
                link = rng.choice(("--", ".."))
                label = rng.choice(("rel", '"関係 %d"' % len(relations)))
                line = "%s %s%s%s %s : %s" % (a, left, link, right, b,
                                              label)
                lines.append(line)
                relations.append((a, b, link))
            for name in rng.sample(names, rng.randint(0, len(names))):
                if name.startswith('"'):
                    continue
                attrs = []
                for j in range(rng.randint(0, 4)):
                    keys = rng.choice(("", " PK", " FK", " PK, FK",
                                       " UK"))
                    comment = rng.choice(("", ' "備考"'))
                    attrs.append("int f%d%s%s" % (j, keys, comment))
                if attrs:
                    lines.append("%s {" % name)
                    lines.extend(attrs)
                    lines.append("}")
            code = "erDiagram\n" + "\n".join(lines) + "\n"
            try:
                result = render_mermaid(code)
            except Exception as exc:  # noqa: BLE001
                self.fail("raised %r on %r" % (exc, code))
            self.assertEqual(result["errors"], [], code)
            self.assertEqual(result["svg"], render_mermaid(code)["svg"],
                             "round %d" % round_no)
            # the non-back-edge relations run the layering forward
            st = sieve_notes._er_parse(code)
            back = sieve_notes._mermaid_back_edges(st)
            layer = sieve_notes._mermaid_layers(st, back)
            for i, edge in enumerate(st.edges):
                if i not in back:
                    self.assertGreater(layer[edge["dst"]],
                                       layer[edge["src"]],
                                       "round %d edge %s" % (round_no, edge))
            # the boxes stay inside the canvas
            m = re.search(r'viewBox="0\.0 0\.0 ([\d.]+) ([\d.]+)"',
                          result["svg"])
            w, h = float(m.group(1)), float(m.group(2))
            for body in result["svg"].split("<g")[1:]:
                rm = re.search(r'<rect x="([\d.-]+)" y="([\d.-]+)" '
                               r'width="([\d.-]+)" height="([\d.-]+)"',
                               body.split("</g>")[0])
                if rm is None:
                    continue
                x, y, bw, bh = map(float, rm.groups())
                self.assertGreaterEqual(x, 0.0)
                self.assertGreaterEqual(y, 0.0)
                self.assertLessEqual(x + bw, w + 0.05)
                self.assertLessEqual(y + bh, h + 0.05)

    def test_the_arbitrary_text_never_raises(self):
        rng = random.Random(3104)
        alphabet = "abc012 []:-#\"'\n\t~`\\|{}<>=,.月 |o}{+:gantt erDiagram"
        for _round in range(200):
            text = "".join(rng.choice(alphabet)
                           for _ in range(rng.randint(0, 80)))
            prefixes = ("", "gantt\n", "erDiagram\n", "erDiagram\n",
                        "gantt\ntitle 題\n")
            text = rng.choice(prefixes) + text
            try:
                first = render_mermaid(text)
            except Exception as exc:  # noqa: BLE001
                self.fail("raised %r on %r" % (exc, text))
            self.assertEqual(first, render_mermaid(text))

    def test_the_empty_diagrams_draw(self):
        result = render_mermaid("erDiagram\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["entities"], 0)
        self.assertEqual(result["relations"], 0)
        self.assertIsNotNone(result["svg"])
        self.assertEqual(result["svg"], render_mermaid("erDiagram\n")["svg"])


class T31_09_Surface(unittest.TestCase):
    """The closed vocabularies and the machine guards of the surface."""

    def test_the_vocabularies_stay_closed(self):
        for words, expected in (
                (GANTT_TAGS, 3),
                (GANTT_UNSUPPORTED_TAGS, 2),
                (GANTT_DIRECTIVE_HEADS, 9),
                (GANTT_ERROR_WORDS, 9),
                (GANTT_NOTICE_WORDS, 3),
                (ER_DIRECTIONS, 5),
                (ER_KEY_WORDS, 3),
                (ER_ERROR_WORDS, 8),
                (ER_NOTICE_WORDS, 5),
                (MERMAID_ERROR_WORDS, 9),
                (MERMAID_NOTICE_WORDS, 8),
                (MERMAID_DIAGRAM_TYPE_WORDS, 11),
                # 0.35.0: the canvas check rides the diagnose checks
                (DIAGNOSE_CHECKS, 7)):
            self.assertEqual(len(words), expected, words[0])
            self.assertEqual(len(set(words)), expected, words[0])

    def test_the_new_words_carry_both_languages(self):
        for key, words in MERMAID_WORDS.items():
            self.assertEqual(sorted(words), ["en", "ja"], key)
            self.assertTrue(all(words.values()), key)
        self.assertEqual(MERMAID_WORDS["aria-gantt"]["ja"], "ガントチャート")
        self.assertEqual(MERMAID_WORDS["aria-gantt"]["en"], "Gantt chart")
        self.assertEqual(MERMAID_WORDS["aria-er"]["ja"], "ER図")
        self.assertEqual(MERMAID_WORDS["aria-er"]["en"], "ER diagram")

    def test_the_self_check_covers_the_new_surface(self):
        code, message = sieve_notes._self_check()
        self.assertEqual(code, 0, message)
        self.assertEqual(message, "self-check ok")

    def test_the_public_text_guard_stays_quiet(self):
        tool = Path(sieve_notes.__file__).resolve().parent / "tools" / \
            "check_public_text.py"
        if not tool.exists():
            self.skipTest("the repository layout carries the tool")
        proc = subprocess.run([sys.executable, str(tool)],
                              capture_output=True)
        self.assertEqual(proc.returncode, 0,
                         proc.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
