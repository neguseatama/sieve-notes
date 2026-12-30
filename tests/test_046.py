"""Tests for Sieve Notes 0.46.0: the ` ```mermaid ` fence draws the XY
charts (`xychart-beta`). The `title` line, the `x-axis` label list and
the `y-axis` name and range carry the chart, and the `bar` and `line`
lines ride the values; a chart of one kind with no pinned range rides
the ` ```chart ` fence's own renderer, so the same data answers the
same bytes the ` ```chart ` fence answers, a pinned range fixes the
axis (the chart's own tick rule rides the span: the smallest 1, 2 or 5
times a power of ten that covers one fifth of it, the low end opens
the tick walk and the high end closes it when the step does not land
on it), and the bars and the lines draw over one axis with the fixed
eight colors and the six point shapes counting through the series
together. The legend of a chart with two series and past rides the
chart's own legend walk under the label row, so the plot edges stay
where the chart without the legend puts them. The tasks texts leave
the CLI's private walk: `tasks_kanban_text` and `tasks_sankey_text`
answer the exact strings the standard output carries. Every output
that does not take the new words keeps the bytes of the previous
release (the sha256 constants below pin the new drawings; the byte
manifests of the previous releases keep running over the tree).

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - No test reads the clock or the calendar.
"""
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import sieve_notes
from sieve_notes import (
    CHART_COLORS,
    CHART_ERROR_WORDS,
    CHART_POINT_SHAPES,
    MERMAID_DIAGRAM_TYPE_WORDS,
    XYCHART_ERROR_WORDS,
    XYCHART_LIMIT_VALUE,
    XYCHART_MAX_DECIMALS,
    XYCHART_NOTICE_WORDS,
    render_chart,
    render_mermaid,
    tasks_kanban_text,
    tasks_sankey_text,
)

REPO_ROOT = Path(sieve_notes.__file__).resolve().parent
REPO_DIST = REPO_ROOT / "dist"

# the design values (X1, X2 and X3 of the request)
X1_CODE = ('xychart-beta\n  title "売上"\n  x-axis [1月, 2月, 3月]\n'
           '  y-axis "件"\n  bar [3, 5, 2]\n')
X2_CODE = X1_CODE.replace('y-axis "件"\n', 'y-axis "件" 0 --> 10\n')
X3_CODE = X2_CODE.replace("  bar [3, 5, 2]\n",
                          "  bar [3, 5, 2]\n  line [1, 2, 4]\n")
X1_CHART = ("type: bar\ntitle: 売上\nunit: 件\n"
            "labels: [1月, 2月, 3月]\nvalues: [3, 5, 2]\n")

# the sha256 of the drawings the design values pin
X1_SVG_JA = ("e3d42b0426417442ebaefe74df67057ae2f3fb085fd01a0004d3be9a"
             "5c58d00a")
X2_SVG_JA = ("217726a732b9c1335b4dd77d651698ebc57145b144c9d55dcb0df7b"
             "97056b0a3")
X3_SVG_JA = ("be572fd95f979a2dcf10921b1c11dd2fc1ab7df64e4271b1acb8a37"
             "9233a2663")
X3_SVG_EN = ("3016e7de4937a80ca39e068b36908de40cfc821822cbed2194ba02c"
             "07e2dc505")

# the task vault the text functions ride (the seven task lines of the
# release notes and the note without tasks)
P_MD = ("# P\n"
        "- [ ] 設計 #todo 📅 2026-12-30\n"
        "- [x] 実装 ✅ 2026-12-20\n"
        "- [ ] 検収 due:: 2026-12-31\n"
        "- [-] 中止\n"
        "- [/] 進行中\n"
        "- [x] 提出 📅 2026-12-30\n"
        "- [ ] 無効 📅 2026-02-30\n")
Q_MD = "---\ndate: 2026-12-30\n---\n\n# Q\n"
TK3_BOARD = ("kanban\n"
             "  todo[未着手]\n"
             "    t1[設計 #todo 📅 2026-12-30]@{ ticket: 'p.md:2' }\n"
             "    t2[検収 due:: 2026-12-31]@{ ticket: 'p.md:4' }\n"
             "    t3[無効 📅 2026-02-30]@{ ticket: 'p.md:8' }\n"
             "  doing[進行中]\n"
             "    t4[進行中]@{ ticket: 'p.md:6' }\n"
             "  done[完了]\n"
             "    t5[実装 ✅ 2026-12-20]@{ ticket: 'p.md:3' }\n"
             "    t6[提出 📅 2026-12-30]@{ ticket: 'p.md:7' }\n"
             "  cancelled[中止]\n"
             "    t7[中止]@{ ticket: 'p.md:5' }\n")
TK3_FLOW = ("sankey-beta\np.md,未着手,3\np.md,完了,2\n"
            "p.md,その他,2\n")

XY_FENCE = "```mermaid\n" + X3_CODE + "```\n"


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
        root = Path(tempfile.mkdtemp(prefix="nt046-"))
        return make_vault(root, files)

    def tk3(self):
        return self.make_vault({"p.md": P_MD, "q.md": Q_MD})


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _rects(svg):
    """The bar rects of one XY chart SVG (the x, y, width, height
    quadruples in the drawn order)."""
    out = []
    for line in svg.splitlines():
        if 'class="chart-bar"' not in line:
            continue
        fields = dict(re.findall(r'(\w+)="([^"]+)"', line))
        out.append((fields["x"], fields["y"], fields["width"],
                    fields["height"]))
    return out


def _points(svg):
    """The point centers of one XY chart SVG in the drawn order (the
    square markers ride their center)."""
    out = []
    for line in svg.splitlines():
        if 'class="chart-point"' not in line:
            continue
        fields = dict(re.findall(r'(\w+)="([^"]+)"', line))
        if "cx" in fields:
            out.append((fields["cx"], fields["cy"]))
        else:
            out.append((str(float(fields["x"]) + 3.0),
                        str(float(fields["y"]) + 3.0)))
    return out


def _ticks(svg):
    """The tick texts of one XY chart SVG in the file order (the axis
    values walk from the low end)."""
    out = []
    for line in svg.splitlines():
        if 'class="chart-axis"' not in line or "<text" not in line:
            continue
        if 'text-anchor="end"' in line:
            out.append(line.split(">", 1)[1].split("<", 1)[0])
    return out


class XyDesignTest(TempVaultTest):
    """The design values: X1 rides the chart fence byte for byte, X2
    fixes the axis and X3 draws the bar and the line over one axis."""

    def test_the_bar_chart_rides_the_chart_fence(self):
        got = render_mermaid(X1_CODE, "ja")
        chart = render_chart(X1_CHART, "ja")
        self.assertEqual(got["errors"], [])
        self.assertEqual(got["notices"], [])
        self.assertEqual(got["labels"], 3)
        self.assertEqual(got["series"], 1)
        self.assertEqual(got["svg"], chart["svg"])
        self.assertEqual(_sha(got["svg"]), X1_SVG_JA)
        self.assertIn('viewBox="0.0 0.0 200.0 276.0"', got["svg"])
        self.assertIn('aria-label="棒グラフ 売上"', got["svg"])
        # the english ride rides the chart fence too
        self.assertEqual(render_mermaid(X1_CODE, "en")["svg"],
                         render_chart(X1_CHART, "en")["svg"])

    def test_the_pinned_range_carries_the_bars(self):
        got = render_mermaid(X2_CODE, "ja")
        self.assertEqual(got["errors"], [])
        self.assertEqual(got["notices"], [])
        self.assertEqual(_sha(got["svg"]), X2_SVG_JA)
        # the bar heights ride 200 ÷ 10 × v and the tops sit above the
        # plot bottom at 248 (the two-digit tick text grows the canvas
        # by 8, so every x rides +8 from the chart fence's own slots)
        self.assertEqual(_rects(got["svg"]),
                         [("43.2", "188.0", "33.6", "60.0"),
                          ("99.2", "148.0", "33.6", "100.0"),
                          ("155.2", "208.0", "33.6", "40.0")])
        # the ticks read 0, 2, 4, 6, 8, 10 (the width rule grows the
        # canvas by the two-digit tick text, so every x rides +8)
        self.assertEqual(_ticks(got["svg"]),
                         ["0", "2", "4", "6", "8", "10"])

    def test_the_overlap_carries_the_bar_and_the_line(self):
        got = render_mermaid(X3_CODE, "ja")
        en = render_mermaid(X3_CODE, "en")
        self.assertEqual(got["errors"], [])
        self.assertEqual(got["notices"], [])
        self.assertEqual(got["labels"], 3)
        self.assertEqual(got["series"], 2)
        self.assertEqual(_sha(got["svg"]), X3_SVG_JA)
        self.assertEqual(_sha(en["svg"]), X3_SVG_EN)
        # the bars ride X2's own slots and heights
        self.assertEqual(_rects(got["svg"]),
                         _rects(render_mermaid(X2_CODE, "ja")["svg"]))
        # the line points ride the bar centers and the value rows
        # (248 − 20v at the plot bottom 248)
        self.assertEqual(_points(got["svg"])[:3],
                         [("60.0", "228.0"), ("116.0", "208.0"),
                          ("172.0", "168.0")])
        # the colors and the point shapes count through the series:
        # the line rides the second color and the second shape (the
        # design value writes the circle and the second of
        # CHART_POINT_SHAPES together — the rule wins, so the second
        # shape is the square and the report carries the difference)
        self.assertEqual(en["svg"].count('fill="#0072B2"'), 4)
        self.assertIn('stroke="#E69F00"', en["svg"])
        self.assertEqual(en["svg"].count('<circle class="chart-point"'),
                         1)
        self.assertEqual(en["svg"].count('<rect class="chart-point"'),
                         4)
        # the legend rides the unnamed names under the label row
        self.assertIn(">系列 1</text>", got["svg"])
        self.assertIn(">系列 2</text>", got["svg"])
        self.assertIn(">Series 1</text>", en["svg"])
        self.assertIn(">Series 2</text>", en["svg"])
        # the plot edges stay where X2 puts them (the legend grows the
        # canvas under the labels instead)
        self.assertIn('viewBox="0.0 0.0 208.0 296.0"', got["svg"])
        self.assertIn('viewBox="0.0 0.0 208.0 276.0"',
                      render_mermaid(X2_CODE, "ja")["svg"])
        self.assertIn('y1="48.0"', got["svg"])
        self.assertIn('y1="248.0"', got["svg"])

    def test_the_same_input_answers_the_same_bytes(self):
        self.assertEqual(render_mermaid(X3_CODE, "ja")["svg"],
                         render_mermaid(X3_CODE, "ja")["svg"])
        self.assertEqual(render_mermaid(X2_CODE, "en")["svg"],
                         render_mermaid(X2_CODE, "en")["svg"])

    def test_the_fullwidth_labels_ride_the_width_table(self):
        got = render_mermaid("xychart-beta\n  x-axis [一, 二三四五六七八九十]"
                             "\n  bar [1, 2]\n", "ja")
        self.assertEqual(got["errors"], [])
        self.assertEqual(got["notices"], [])
        self.assertIn(">二三四五六七八九十</text>", got["svg"])
        # the quoted labels ride the same text (the list walk rides
        # the chart fence's own walk, so a quote rides the item start
        # the same way)
        got = render_mermaid('xychart-beta\n  x-axis ["1月","2月"]\n'
                             "  bar [1, 2]\n", "ja")
        self.assertEqual(got["errors"], [])
        self.assertIn(">1月</text>", got["svg"])


class XyTickRuleTest(TempVaultTest):
    """The tick rule of the pinned range: the chart's own step rule
    rides the span, the low end opens the walk and the high end closes
    it, and the bar base never leaves the plot."""

    def test_the_span_of_three_rides_the_step_one(self):
        got = render_mermaid("xychart-beta\n  x-axis [a, b]\n"
                             "  y-axis 1 --> 4\n  bar [2, 3]\n", "ja")
        self.assertEqual(got["errors"], [])
        self.assertEqual(_ticks(got["svg"]), ["1", "2", "3", "4"])

    def test_the_high_end_closes_the_walk(self):
        got = render_mermaid("xychart-beta\n  x-axis [a, b]\n"
                             "  y-axis 0 --> 1.3\n  bar [0.5, 1.2]\n",
                             "ja")
        self.assertEqual(got["errors"], [])
        self.assertEqual(_ticks(got["svg"]),
                         ["0.0", "0.5", "1.0", "1.3"])

    def test_the_bar_base_never_leaves_the_plot(self):
        got = render_mermaid("xychart-beta\n  x-axis [a, b]\n"
                             "  y-axis 1 --> 4\n  bar [2, 3]\n", "ja")
        # the range holds no zero: the bars grow from the low end 1
        rects = _rects(got["svg"])
        self.assertEqual([r[3] for r in rects], ["66.7", "133.3"])

    def test_the_negative_range_holds_the_base(self):
        got = render_mermaid("xychart-beta\n  x-axis [a, b]\n"
                             "  y-axis -4 --> -1\n  bar [-2, -3]\n", "ja")
        self.assertEqual(got["errors"], [])
        # the range holds no zero: the bars hang from the nearer end -1
        # (the axis top rides the plot top, the bars hang below it)
        rects = _rects(got["svg"])
        self.assertEqual([r[3] for r in rects], ["66.7", "133.3"])

    def test_the_decimals_carry_the_ends(self):
        got = render_mermaid("xychart-beta\n  x-axis [a, b]\n"
                             "  y-axis 0 --> 1.25\n  bar [0.5, 1.2]\n",
                             "ja")
        self.assertEqual(got["errors"], [])
        self.assertEqual(_ticks(got["svg"]),
                         ["0.00", "0.50", "1.00", "1.25"])


class XyErrorsTest(TempVaultTest):
    """The error words: the first fatal error stops the render, the
    exit code rides the 2, and the JSON carries the label and the
    series counts."""

    def test_the_error_words_of_the_design(self):
        cases = [
            ("xychart-beta\n  bar [1]\n", "missing_x_axis", 1),
            ("xychart-beta\n  x-axis [a]\n", "missing_series", 1),
            ("xychart-beta\n  x-axis [a, b, c]\n  bar [1, 2]\n",
             "length_mismatch", 3),
            ("xychart-beta\n  x-axis [a]\n  bar [x]\n", "bad_number", 3),
            ("xychart-beta\n  x-axis [a, b]\n  y-axis 5 --> 5\n"
             "  bar [1, 2]\n", "bad_range", 3),
            ("xychart-beta\n  x-axis [a, b]\n  y-axis 0 --> 4\n"
             "  bar [1, 5]\n", "value_out_of_range", 4),
        ]
        for code, word, line in cases:
            got = render_mermaid(code, "ja")
            self.assertEqual(got["svg"], None, code)
            self.assertEqual(got["errors"],
                             [{"word": word, "line": line}], code)

    def test_the_errors_ride_the_exit_code_two(self):
        root = self.make_vault({"x.md": X2_CODE})
        code, out = run_cli(["diagram", str(root / "x.md"), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["labels"], 3)
        self.assertEqual(data["series"], 1)
        root = self.make_vault({"bad.md": "```mermaid\nxychart-beta\n"
                                          "  bar [1]\n```\n"})
        code, out = run_cli(["diagram", str(root / "bad.md"), "--json"])
        self.assertEqual(code, 2)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["errors"], 1)
        self.assertEqual(data["labels"], 0)
        self.assertEqual(data["series"], 0)

    def test_the_limits_refuse(self):
        # 25 labels, 7 series, 61 characters, 4 decimals, past 10^9
        labels = "[" + ", ".join("a%d" % i for i in range(25)) + "]"
        got = render_mermaid("xychart-beta\n  x-axis %s\n  bar [1]\n"
                             % labels, "ja")
        self.assertEqual(got["errors"],
                         [{"word": "too_large", "line": 2}])
        got = render_mermaid("xychart-beta\n  x-axis [a, b]\n"
                             + "  bar [1, 2]\n" * 7, "ja")
        self.assertEqual(got["errors"],
                         [{"word": "too_large", "line": 9}])
        got = render_mermaid('xychart-beta\n  title "%s"\n  x-axis [a]\n'
                             "  bar [1]\n" % ("あ" * 61), "ja")
        self.assertEqual(got["errors"],
                         [{"word": "too_large", "line": 2}])
        got = render_mermaid("xychart-beta\n  x-axis [a, b]\n"
                             "  bar [1.2345, 1]\n", "ja")
        self.assertEqual(got["errors"],
                         [{"word": "bad_number", "line": 3}])
        got = render_mermaid("xychart-beta\n  x-axis [a, b]\n"
                             "  bar [1000000000, 1]\n", "ja")
        self.assertEqual(got["errors"], [])
        got = render_mermaid("xychart-beta\n  x-axis [a, b]\n"
                             "  bar [1000000001, 1]\n", "ja")
        self.assertEqual(got["errors"],
                         [{"word": "bad_number", "line": 3}])

    def test_the_shapes_outside_the_closed_forms_refuse(self):
        # the lists that do not close and the shapes the closed forms
        # cannot carry ride bad_line at their own line
        cases = [
            ("xychart-beta\n  x-axis [a, b\n  bar [1]\n", 2),
            ("xychart-beta\n  x-axis [a, b]\n  bar 1, 2\n", 3),
            ('xychart-beta\n  title 売上\n  x-axis [a]\n  bar [1]\n', 2),
            ("xychart-beta\n  x-axis [a]\n  y-axis 件\n  bar [1]\n", 3),
            ("xychart-beta\n  x-axis [a]\n  y-axis \"件\" 0 -> 10\n"
             "  bar [1]\n", 3),
        ]
        for code, line in cases:
            got = render_mermaid(code, "ja")
            self.assertEqual(got["svg"], None, code)
            self.assertEqual(got["errors"],
                             [{"word": "bad_line", "line": line}], code)


class XyNoticesTest(TempVaultTest):
    """The notice word: the lines outside the closed forms skip and
    the rest draws, and the exit code rides the 1."""

    def test_the_header_tail_and_the_directives(self):
        got = render_mermaid("xychart-beta horizontal\n  x-axis [a, b]\n"
                             "  bar [1, 2]\n", "ja")
        self.assertEqual(got["notices"],
                         [{"kind": "unsupported_syntax", "line": 1}])
        self.assertEqual(got["errors"], [])
        self.assertIsNotNone(got["svg"])
        got = render_mermaid('xychart-beta\n  %%{init: {"theme": "dark"}}\n'
                             "  x-axis [a, b]\n  bar [1, 2]\n", "ja")
        self.assertEqual(got["notices"],
                         [{"kind": "unsupported_syntax", "line": 2}])
        self.assertIsNotNone(got["svg"])

    def test_the_name_over_the_label_list_rides_out(self):
        got = render_mermaid('xychart-beta\n  x-axis "名前" [a, b]\n'
                             "  bar [1, 2]\n", "ja")
        self.assertEqual(got["notices"],
                         [{"kind": "unsupported_syntax", "line": 2}])
        self.assertEqual(got["errors"], [])
        self.assertIn(">a</text>", got["svg"])

    def test_the_numeric_x_axis_refuses_the_list(self):
        got = render_mermaid("xychart-beta\n  x-axis 0 --> 10\n"
                             "  bar [1, 2]\n", "ja")
        self.assertEqual(got["notices"],
                         [{"kind": "unsupported_syntax", "line": 2}])
        self.assertEqual(got["errors"],
                         [{"word": "missing_x_axis", "line": 1}])

    def test_the_unknown_lines_and_the_duplicates(self):
        got = render_mermaid("xychart-beta\n  note \"x\"\n"
                             "  x-axis [a, b]\n  bar [1, 2]\n", "ja")
        self.assertEqual(got["notices"],
                         [{"kind": "unsupported_syntax", "line": 2}])
        self.assertIsNotNone(got["svg"])
        got = render_mermaid('xychart-beta\n  title "一"\n  title "二"\n'
                             "  x-axis [a, b]\n  bar [1, 2]\n", "ja")
        self.assertEqual(got["notices"],
                         [{"kind": "unsupported_syntax", "line": 3}])
        self.assertEqual(got["errors"], [])
        self.assertIn(">二</text>", got["svg"])

    def test_the_notices_ride_the_exit_code_one(self):
        root = self.make_vault({"n.md": "```mermaid\nxychart-beta\n"
                                        "  x-axis [a, b]\n  bar [1, 2]\n"
                                        "  %%{init: {}}\n```\n"})
        code, out = run_cli(["diagram", str(root / "n.md"), "--json"])
        self.assertEqual(code, 1)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["notices"], 1)
        self.assertEqual(data["errors"], 0)


class XyWordsTest(unittest.TestCase):
    """The closed words: the vocabulary rides the module and the docs
    name it."""

    def test_the_closed_words(self):
        self.assertEqual(XYCHART_ERROR_WORDS,
                         ("missing_x_axis", "missing_series", "bad_line",
                          "bad_number", "length_mismatch", "bad_range",
                          "value_out_of_range", "too_large"))
        self.assertEqual(XYCHART_NOTICE_WORDS, ("unsupported_syntax",))
        self.assertEqual(XYCHART_LIMIT_VALUE, 1_000_000_000)
        self.assertEqual(XYCHART_MAX_DECIMALS, 3)
        # the bare word stays outside the drawn subsets; the drawn
        # header is xychart-beta
        self.assertIn("xychart", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("xychart-beta", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertEqual(len(MERMAID_DIAGRAM_TYPE_WORDS), 7)
        # the limits, the colors and the shapes ride the chart fence's
        # own tables
        self.assertEqual(CHART_COLORS[0], "#0072B2")
        self.assertEqual(CHART_COLORS[1], "#E69F00")
        self.assertEqual(CHART_POINT_SHAPES[1], "square")
        self.assertIn("length_mismatch", CHART_ERROR_WORDS)

    def test_the_vocabulary_page_carries_the_words(self):
        root = Path(sieve_notes.__file__).resolve().parent
        page = None
        for cand in (root, *root.parents):
            if (cand / "docs" / "vocabulary.md").is_file():
                page = (cand / "docs" / "vocabulary.md").read_text(
                    encoding="utf-8")
                break
        else:
            self.skipTest("the vocabulary page rides the repository")
        for word in XYCHART_ERROR_WORDS:
            self.assertIn("`%s`" % word, page, word)
        for word in XYCHART_NOTICE_WORDS:
            self.assertIn("`%s`" % word, page, word)
        self.assertIn("`XYCHART_ERROR_WORDS`", page)
        self.assertIn("`XYCHART_NOTICE_WORDS`", page)
        self.assertIn("`XYCHART_LIMIT_VALUE`", page)
        self.assertIn("`XYCHART_MAX_DECIMALS`", page)
        self.assertIn("`tasks_kanban_text`", page)
        self.assertIn("`tasks_sankey_text`", page)
        self.assertIn("`系列 %d`", page)
        self.assertIn("`Series %d`", page)

    def test_the_diagrams_page_carries_the_section(self):
        root = Path(sieve_notes.__file__).resolve().parent
        page = None
        for cand in (root, *root.parents):
            if (cand / "docs" / "diagrams.md").is_file():
                page = (cand / "docs" / "diagrams.md").read_text(
                    encoding="utf-8")
                break
        else:
            self.skipTest("the diagrams page rides the repository")
        self.assertIn("## The XY charts", page)
        self.assertIn("`xychart-beta`", page)
        self.assertIn("`missing_x_axis`", page)


class XyTasksTextTest(TempVaultTest):
    """The tasks text functions answer the exact strings the standard
    output carries."""

    def test_the_board_text_rides_the_cli_bytes(self):
        out = tasks_kanban_text(str(self.tk3()))
        self.assertIsNone(out.get("error"))
        self.assertEqual(out["truncated"], False)
        self.assertEqual(out["text"], TK3_BOARD)
        code, cli = run_cli(["tasks", str(self.tk3()),
                             "--format", "kanban"])
        self.assertEqual(code, 0)
        self.assertEqual(cli.decode("utf-8"), out["text"])
        out_en = tasks_kanban_text(str(self.tk3()), lang="en")
        self.assertIn("todo[To Do]", out_en["text"])
        self.assertEqual(out_en["text"], TK3_BOARD.replace(
            "todo[未着手]", "todo[To Do]").replace(
            "doing[進行中]", "doing[In Progress]").replace(
            "done[完了]", "done[Done]").replace(
            "cancelled[中止]", "cancelled[Cancelled]"))
        code, cli = run_cli(["tasks", str(self.tk3()),
                             "--format", "kanban", "--lang", "en"])
        self.assertEqual(cli.decode("utf-8"), out_en["text"])

    def test_the_flow_text_rides_the_cli_bytes(self):
        out = tasks_sankey_text(str(self.tk3()))
        self.assertIsNone(out.get("error"))
        self.assertEqual(out["truncated"], False)
        self.assertEqual(out["text"], TK3_FLOW)
        code, cli = run_cli(["tasks", str(self.tk3()),
                             "--format", "sankey"])
        self.assertEqual(code, 0)
        self.assertEqual(cli.decode("utf-8"), out["text"])
        out_en = tasks_sankey_text(str(self.tk3()), lang="en")
        self.assertEqual(out_en["text"],
                         "sankey-beta\np.md,To Do,3\np.md,Done,2\n"
                         "p.md,Other,2\n")
        code, cli = run_cli(["tasks", str(self.tk3()),
                             "--format", "sankey", "--lang", "en"])
        self.assertEqual(cli.decode("utf-8"), out_en["text"])

    def test_the_empty_vault_rides_the_rows_errors(self):
        root = self.make_vault({"q.md": Q_MD})
        out = tasks_kanban_text(str(root))
        self.assertEqual(out["error"], "kanban_none")
        self.assertEqual(out["exit_code"], 2)
        out = tasks_sankey_text(str(root))
        self.assertEqual(out["error"], "sankey_none")
        self.assertEqual(out["exit_code"], 2)

    def test_the_unknown_language_refuses(self):
        with self.assertRaises(ValueError):
            tasks_kanban_text(str(self.tk3()), lang="fr")
        with self.assertRaises(ValueError):
            tasks_sankey_text(str(self.tk3()), lang="fr")


class XyEngineTest(TempVaultTest):
    """The engine rides: the fence, the diagnose check and the three
    exports carry the chart."""

    def test_the_fence_rides_the_diagram_command(self):
        root = self.make_vault({"x.md": XY_FENCE})
        code, out = run_cli(["diagram", str(root / "x.md"), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["labels"], 3)
        self.assertEqual(data["series"], 2)
        # the bare code file reads as the chart
        root = self.make_vault({"bare.md": X3_CODE})
        code, out = run_cli(["diagram", str(root / "bare.md"), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["series"], 2)

    def test_the_diagnose_check_carries_the_chart(self):
        root = self.make_vault({"x.md": XY_FENCE})
        data = sieve_notes.diagnose_vault(str(root), checks=("mermaid",))
        self.assertEqual(data["counts"]["mermaid_syntax_error"], 0)
        self.assertEqual(data["counts"]["mermaid_unsupported"], 0)
        root = self.make_vault({
            "bad.md": "```mermaid\nxychart-beta\n  x-axis [a, b]\n"
                      "  y-axis 0 --> 4\n  bar [1, 5]\n```\n",
        })
        data = sieve_notes.diagnose_vault(str(root), checks=("mermaid",))
        self.assertEqual(data["counts"]["mermaid_syntax_error"], 1)
        row = [f for f in data["findings"]
               if f["kind"] == "mermaid_syntax_error"][0]
        self.assertEqual(row["name"], "value_out_of_range")
        self.assertEqual(row["line"], 5)

    def test_the_exports_carry_the_figure(self):
        out_dir = Path(tempfile.mkdtemp(prefix="nt046-out"))
        root = self.make_vault({"x.md": XY_FENCE})
        data = sieve_notes.export_html(str(root), "x.md",
                                       str(out_dir / "single"),
                                       diagrams=True)
        self.assertIsNone(data.get("error"))
        page = (out_dir / "single" / "x.html").read_text(encoding="utf-8")
        self.assertIn('<figure class="diagram">', page)
        self.assertIn('aria-label="棒と折れ線のグラフ 売上"', page)
        self.assertNotIn("```mermaid", page)
        root = self.make_vault({"bad.md": "```mermaid\nxychart-beta\n"
                                          "  bar [1]\n```\n"})
        data = sieve_notes.export_html(str(root), "bad.md",
                                       str(out_dir / "plain"),
                                       diagrams=True)
        page = (out_dir / "plain" / "bad.html").read_text(encoding="utf-8")
        self.assertNotIn('<figure class="diagram">', page)
        self.assertIn('class="language-mermaid"', page)

    def test_the_epubcheck_of_the_chart_book(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        root = self.make_vault({"x.md": XY_FENCE})
        out = Path(tempfile.mkdtemp(prefix="nt046-epub")) / "x.epub"
        data = sieve_notes.export_epub(str(root), str(out),
                                       on_exists="overwrite")
        self.assertIsNone(data.get("error"))
        from epubcheck import EpubCheck
        result = EpubCheck(str(out))
        self.assertTrue(result.valid, result.messages)


class XyWheelTest(TempVaultTest):
    """The installed wheel carries the chart (the fresh virtual
    environment, `python -I`)."""

    def test_the_wheel_answers_the_chart(self):
        work = REPO_DIST
        work.mkdir(exist_ok=True)
        try:
            env = dict(os.environ)
            env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
            # the children speak UTF-8 on every OS (a Windows pipe rides
            # the legacy codepage otherwise) and the reads never refuse
            # a byte: the outputs feed messages and skips. The isolated
            # probes ignore every PYTHON* variable, so their UTF-8 mode
            # rides the command line instead (-X utf8)
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"
            proc = subprocess.run(
                [sys.executable, "-m", "pip", "wheel", "--no-deps",
                 "--no-build-isolation", "-w", str(work), str(REPO_ROOT)],
                capture_output=True, encoding="utf-8", errors="replace",
                env=env)
            if proc.returncode != 0:
                self.skipTest("wheel build unavailable")
            wheels = sorted(work.glob("sieve_notes-*.whl"))
            if not wheels:
                self.skipTest("wheel not produced")
            wheel = wheels[0]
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
                vault = self.make_vault({"p.md": P_MD})
                probe = (
                    "import sieve_notes as sn\n"
                    "code = ('xychart-beta\\n  title \"売上\"\\n"
                    "  x-axis [1月, 2月, 3月]\\n  y-axis \"件\" 0 --> 10\\n"
                    "  bar [3, 5, 2]\\n  line [1, 2, 4]\\n')\n"
                    "r = sn.render_mermaid(code)\n"
                    "print(r['labels'], r['series'], r['errors'],\n"
                    "      r['svg'] is not None)\n"
                    "out = sn.tasks_sankey_text(%s)\n"
                    "print(out['text'])\n"
                    "out = sn.tasks_kanban_text(%s)\n"
                    "print(out['text'].splitlines()[0])\n"
                    % (repr(str(vault)), repr(str(vault))))
                run = subprocess.run(
                    [str(py), "-I", "-X", "utf8", "-c", probe],
                    capture_output=True, encoding="utf-8",
                    errors="replace", env=env)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(
                    run.stdout.strip().split("\n"),
                    ["3 2 [] True", "sankey-beta",
                     "p.md,未着手,3", "p.md,完了,2", "p.md,その他,2",
                     "", "kanban"])
                src = vault / "xy.md"
                src.write_text(XY_FENCE, encoding="utf-8")
                cli = subprocess.run(
                    [str(py), "-I", "-X", "utf8", "-m", "sieve_notes",
                     "diagram", str(src), "--json"],
                    capture_output=True, encoding="utf-8",
                    errors="replace", env=env)
                self.assertEqual(cli.returncode, 0, cli.stderr)
                data = json.loads(cli.stdout)
                self.assertEqual(data["labels"], 3)
                self.assertEqual(data["series"], 2)
        finally:
            if work.exists():
                for f in work.glob("sieve_notes-*.whl"):
                    f.unlink()


if __name__ == "__main__":
    unittest.main()
