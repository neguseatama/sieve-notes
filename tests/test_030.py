"""Tests for Sieve Notes 0.36.0: the ` ```chart ` fence draws the bar,
the line and the pie charts through the fixed width table (the 1-2-5
ticks, the fixed eight colors, the legend), the mermaid fence draws the
state diagrams through the same layered placement (the start and the
end circles, the flattened composites) and the pie charts through the
chart pie renderer, the `diagram` command counts both fence words in
note order, the exports turn both into `<figure class="diagram">` with
`--diagrams`, and `diagnose --checks chart` observes the closed chart
words.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - The random invariants run on fixed seeds, so every run is the
      same byte for byte.
"""
import io
import json
import math
import random
import re
import sys
import tempfile
import unittest
from pathlib import Path

import sieve_notes
from sieve_notes import (
    CHART_COLORS,
    CHART_ERROR_WORDS,
    CHART_FINDING_KINDS,
    CHART_LANGS,
    CHART_LIMIT_LABELS,
    CHART_LIMIT_SERIES,
    CHART_LIMIT_SLICES,
    CHART_LIMIT_TEXT,
    CHART_NOTICE_WORDS,
    CHART_POINT_SHAPES,
    CHART_TYPES,
    DIAGNOSE_CHECKS,
    MERMAID_DIAGRAM_TYPE_WORDS,
    MERMAID_ERROR_WORDS,
    MERMAID_NOTICE_WORDS,
    find_chart_blocks,
    find_mermaid_blocks,
    render_chart,
    render_mermaid,
)


def _find_repo_root():
    """The root that carries `tests/fixtures` (the repository in the
    checkout, the copied tree of the wheel feature check)."""
    here = Path(__file__).resolve().parent
    for cand in (here, here.parent):
        if (cand / "tests" / "fixtures" / "mermaid_029.json").is_file():
            return cand
    return here.parent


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
        root = Path(tempfile.mkdtemp(prefix="nt030-"))
        return make_vault(root, files)

    def note_file(self, body):
        root = Path(tempfile.mkdtemp(prefix="nt030-"))
        p = root / "n.md"
        if isinstance(body, bytes):
            p.write_bytes(body)
        else:
            p.write_bytes(body.encode("utf-8"))
        return p


BAR_DESIGN = "type: bar\nlabels: [1月, 2月, 3月]\nvalues: [12, 18, 9]\n"
LINE_DESIGN = ("type: line\nlabels: [1月, 2月, 3月]\nseries:\n"
               "  - 東京: [10, 20, 15]\n  - 大阪: [5, 10, 30]\n")
PIE_DESIGN = "type: pie\nlabels: [a, b]\nvalues: [3, 1]\n"
STATE_DESIGN = ("stateDiagram-v2\n[*] --> Idle\n"
                "Idle --> Running : start\nRunning --> Idle : stop\n"
                "Running --> [*]\n")


def svg_rects(svg, cls):
    """The rect elements of one class as the (x, y, w, h) floats."""
    out = []
    for body in svg.split('class="%s"' % cls)[1:]:
        head = body.split("/>")[0]
        m = re.search(r' x="([\d.-]+)" y="([\d.-]+)" width="([\d.-]+)" '
                      r'height="([\d.-]+)"', head)
        if m:
            out.append(tuple(map(float, m.groups())))
    return out


def svg_texts(svg, cls):
    """The text bodies of the text elements of one class."""
    return re.findall(r'<text class="%s"[^>]*>([^<]*)</text>' % cls, svg)


def svg_grid(svg):
    """The (top, bottom, left, right) of the plot area of one chart SVG
    (the horizontal grid lines carry the plot box)."""
    ys = []
    x1 = x2 = None
    for body in svg.split('class="chart-grid"')[1:]:
        head = body.split("/>")[0]
        m = re.search(r' x1="([\d.-]+)" y1="([\d.-]+)" x2="([\d.-]+)" '
                      r'y2="([\d.-]+)"', head)
        ys.append(float(m.group(2)))
        x1 = float(m.group(1))
        x2 = float(m.group(3))
    return min(ys), max(ys), x1, x2


def pie_angles(svg):
    """The clockwise angle of every arc endpoint of one pie SVG (the
    degrees run from the twelve o'clock), with the pie center."""
    m = re.search(r'viewBox="0\.0 0\.0 ([\d.]+) ([\d.]+)"', svg)
    slices = []
    cx = cy = None
    for body in svg.split('class="chart-slice"')[1:]:
        head = body.split("/>")[0]
        pm = re.search(r' d="M([\d.]+) ([\d.]+) L([\d.]+) ([\d.]+) '
                       r'A[\d.]+ [\d.]+ 0\.0 [01] 1 ([\d.]+) ([\d.]+) Z"',
                       head)
        if pm is None:
            continue
        cx = float(pm.group(1))
        cy = float(pm.group(2))
        x1, y1 = float(pm.group(3)), float(pm.group(4))
        x2, y2 = float(pm.group(5)), float(pm.group(6))
        slices.append((math.degrees(math.atan2(x1 - cx, cy - y1)) % 360.0,
                       math.degrees(math.atan2(x2 - cx, cy - y2)) % 360.0))
    return slices, cx, cy


class T30_01_ChartNotation(TempVaultTest):
    """The closed notation of the ` ```chart ` fence."""

    def test_the_bar_design_draws(self):
        result = render_chart(BAR_DESIGN)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["series"], 1)
        self.assertEqual(result["points"], 3)
        self.assertIsNotNone(result["svg"])

    def test_the_quoted_labels_carry_the_commas(self):
        result = render_chart('type: bar\nlabels: ["a, b", c]\n'
                              "values: [1, 2]\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(svg_texts(result["svg"], "chart-label"),
                         ["a, b", "c"])

    def test_the_comments_and_the_blank_lines_ride_out(self):
        result = render_chart("# the chart\ntype: bar\n\n"
                              "labels: [a]\nvalues: [1]\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])

    def test_a_tilde_fence_counts_like_a_backtick_fence(self):
        note = "# page\n\n~~~chart\ntype: pie\nlabels: [a]\nvalues: [1]\n~~~\n"
        blocks = find_chart_blocks(note)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0]["start"], 3)
        result = render_chart(blocks[0]["body"])
        self.assertEqual(result["errors"], [])

    def test_a_duplicate_key_lets_the_later_line_win(self):
        result = render_chart("type: bar\ntype: line\nlabels: [a, b]\n"
                              "values: [1, 2]\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("duplicate_key", 2)])
        self.assertIn("chart-line", result["svg"])

    def test_an_unsupported_key_is_noticed_and_ignored(self):
        result = render_chart("type: bar\ncolor: red\nlabels: [a]\n"
                              "values: [1]\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_key", 2)])
        self.assertIsNotNone(result["svg"])

    def test_the_error_words_stop_the_render(self):
        cases = [
            ("", "missing_type", 1),
            ("type: area\nlabels: [a]\nvalues: [1]\n", "bad_type", 1),
            ("type: bar\nvalues: [1]\n", "missing_labels", 1),
            ("type: bar\nlabels: [a]\n", "missing_values", 1),
            ("type: bar\nlabels: [a, b]\nvalues: [1]\n",
             "length_mismatch", 3),
            ("type: bar\nlabels: [a]\nvalues: [1, x]\n", "bad_number", 3),
            ("type: pie\nlabels: [a]\nvalues: [-1]\n", "bad_value", 3),
            ("type: pie\nlabels: [a, b]\nvalues: [0, 0]\n", "bad_value", 3),
            ("not a chart\n", "bad_line", 1),
            ("type: bar\nlabels: [a, b\n", "unclosed_list", 2),
            ("type: bar\nlabels: [a]\nvalues: [1]\nseries:\n  - x: [1]\n",
             "mixed_values_and_series", 5),
            ("type: bar\nlabels: [" + ", ".join("a" for _ in
                                                range(CHART_LIMIT_LABELS + 1))
             + "]\nvalues: []\n", "too_large", 2),
            ("type: line\nlabels: [a]\nseries:\n" + "".join(
                "  - s%d: [1]\n" % i for i in range(CHART_LIMIT_SERIES + 1)),
             "too_large", 10),
            ("type: pie\nlabels: [" + ", ".join("a" for _ in
                                                range(CHART_LIMIT_SLICES + 1))
             + "]\nvalues: []\n", "too_large", 2),
            ("type: bar\nlabels: [%s]\nvalues: [1]\n"
             % ("あ" * (CHART_LIMIT_TEXT + 1)), "too_large", 2),
            ("type: bar\nlabels: [a]\nvalues: []\n", "length_mismatch", 3),
        ]
        for code, word, line in cases:
            with self.subTest(word=word):
                result = render_chart(code)
                self.assertEqual(result["svg"], None, word)
                self.assertEqual(result["errors"],
                                 [{"word": word, "line": line}])
                self.assertEqual(result["series"], 0)
                self.assertEqual(result["points"], 0)

    def test_the_error_text_carries_no_line_body(self):
        path = self.note_file("# page\n\n```chart\ntype: bar\n"
                              "labels: [a, b]\nvalues: [1]\n```\n")
        code, out = run_cli(["diagram", str(path)])
        self.assertEqual(code, 1)
        self.assertIn("error length_mismatch line 3", out)
        self.assertNotIn("labels:", out)

    def test_the_series_block_of_a_pie_asks_for_values(self):
        result = render_chart("type: pie\nlabels: [a]\nseries:\n"
                              "  - x: [1]\n")
        self.assertEqual(result["svg"], None)
        self.assertEqual(result["errors"][0]["word"], "missing_values")

    def test_the_pie_skips_the_zero_elements_in_the_drawing(self):
        result = render_chart("type: pie\nlabels: [a, b, c]\n"
                              "values: [2, 0, 2]\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["svg"].count('class="chart-slice"'), 2)
        self.assertEqual(len(svg_texts(result["svg"], "chart-legend")), 3)
        self.assertIn("b  0 (0.0%)", result["svg"])

    def test_a_full_pie_is_one_circle(self):
        result = render_chart("type: pie\nlabels: [a]\nvalues: [5]\n")
        self.assertEqual(result["errors"], [])
        self.assertIn("<circle class=\"chart-slice\"", result["svg"])
        self.assertNotIn("<path", result["svg"])

    def test_the_block_finder_skips_the_other_fences(self):
        note = ("# page\n\n```chart\ntype: bar\nlabels: [a]\nvalues: [1]\n"
                "```\n\n```mermaid\nflowchart TD\nA --> B\n```\n\n"
                "```python\nprint(1)\n```\n")
        blocks = find_chart_blocks(note)
        self.assertEqual([b["index"] for b in blocks], [1])
        self.assertEqual(blocks[0]["start"], 3)
        mer = find_mermaid_blocks(note)
        self.assertEqual([b["start"] for b in mer], [9])


class T30_02_ChartDesignValues(TempVaultTest):
    """The design values of the three chart kinds."""

    def test_the_bar_design_values(self):
        svg = render_chart(BAR_DESIGN)["svg"]
        # the ticks 0, 5, 10, 15, 20 ride the five grid lines and the
        # axis texts
        self.assertEqual(svg.count('class="chart-grid"'), 5)
        self.assertEqual(svg_texts(svg, "chart-axis"),
                         ["0", "5", "10", "15", "20"])
        bars = svg_rects(svg, "chart-bar")
        self.assertEqual(len(bars), 3)
        self.assertEqual([round(b[3], 1) for b in bars], [120.0, 180.0, 90.0])
        self.assertEqual([round(b[2], 1) for b in bars], [33.6, 33.6, 33.6])
        items = sorted(round(b[0], 1) for b in bars)
        self.assertEqual(items[1] - items[0], 56.0)
        self.assertEqual(svg_texts(svg, "chart-value"), ["12", "18", "9"])
        self.assertEqual(svg_texts(svg, "chart-label"),
                         ["1月", "2月", "3月"])
        self.assertIn('aria-label="棒グラフ"', svg)

    def test_the_bar_design_with_title_and_unit(self):
        svg = render_chart("type: bar\ntitle: 月別の件数\nunit: 件\n"
                           "labels: [1月]\nvalues: [12]\n")["svg"]
        self.assertIn('aria-label="棒グラフ 月別の件数"', svg)
        self.assertEqual(svg_texts(svg, "chart-title"), ["月別の件数"])
        self.assertIn(">件</text>", svg)

    def test_the_line_design_values(self):
        result = render_chart(LINE_DESIGN)
        self.assertEqual(result["series"], 2)
        self.assertEqual(result["points"], 6)
        svg = result["svg"]
        top, _bottom, _x1, _x2 = svg_grid(svg)
        self.assertEqual(svg.count('class="chart-grid"'), 4)
        polylines = re.findall(
            r'<polyline class="chart-line" fill="none" stroke="([#0-9A-Za-z]+)'
            r'" points="([^"]*)"', svg)
        self.assertEqual(len(polylines), 2)
        tokyo = [tuple(map(float, p.split(",")))
                 for p in polylines[0][1].split(" ")]
        osaka = [tuple(map(float, p.split(",")))
                 for p in polylines[1][1].split(" ")]
        self.assertEqual([round(y - top, 1) for _x, y in tokyo],
                         [133.3, 66.7, 100.0])
        self.assertEqual([round(y - top, 1) for _x, y in osaka],
                         [166.7, 133.3, 0.0])
        # the legend carries the shapes, the colors and the names and
        # the value texts stay out
        self.assertIn("chart-legend", svg)
        self.assertIn(">東京</text>", svg)
        self.assertIn(">大阪</text>", svg)
        self.assertNotIn('class="chart-value"', svg)
        # the first series draws the circles, the second the squares
        self.assertEqual(svg.count('<circle class="chart-point"'), 4)
        self.assertEqual(svg.count('<rect class="chart-point"'), 4)
        self.assertIn('aria-label="折れ線グラフ"', svg)

    def test_the_single_series_line_carries_the_values(self):
        svg = render_chart("type: line\nlabels: [a, b]\n"
                           "values: [5, 10]\n")["svg"]
        self.assertEqual(svg.count('class="chart-point"'), 2)
        self.assertEqual(svg_texts(svg, "chart-value"), ["5", "10"])
        self.assertNotIn("chart-legend", svg)

    def test_the_pie_design_values(self):
        svg = render_chart(PIE_DESIGN)["svg"]
        self.assertIn("a  3 (75.0%)", svg)
        self.assertIn("b  1 (25.0%)", svg)
        slices, _cx, _cy = pie_angles(svg)
        self.assertEqual(len(slices), 2)
        first_start = round(slices[0][0], 1)
        first_end = round(slices[0][1], 1)
        self.assertEqual(first_start, 0.0)
        self.assertEqual((first_end - first_start) % 360.0, 270.0)
        self.assertIn('aria-label="円グラフ"', svg)

    def test_the_english_words(self):
        self.assertIn('aria-label="bar chart"',
                      render_chart(BAR_DESIGN, lang="en")["svg"])
        self.assertIn('aria-label="pie chart total"',
                      render_chart("type: pie\ntitle: total\n"
                                   "labels: [a]\nvalues: [1]\n",
                                   lang="en")["svg"])

    def test_the_svg_carries_no_script_and_no_id(self):
        for code in (BAR_DESIGN, LINE_DESIGN, PIE_DESIGN):
            svg = render_chart(code)["svg"]
            self.assertNotIn("<script", svg)
            self.assertNotIn("foreignObject", svg)
            self.assertNotIn("<defs", svg)
            self.assertNotIn('id="', svg)
            self.assertNotIn("href", svg)
            self.assertNotIn("http", svg.replace(
                'xmlns="http://www.w3.org/2000/svg"', ""))

    def test_the_same_input_draws_the_same_bytes(self):
        for code in (BAR_DESIGN, LINE_DESIGN, PIE_DESIGN):
            self.assertEqual(render_chart(code)["svg"],
                             render_chart(code)["svg"])

    def test_the_ninth_slice_rides_the_first_color_again(self):
        labels = ", ".join("s%d" % i for i in range(9))
        values = ", ".join("1" for _ in range(9))
        svg = render_chart("type: pie\nlabels: [%s]\nvalues: [%s]\n"
                           % (labels, values))["svg"]
        # the ninth element rides the first color again
        self.assertEqual(svg.count(CHART_COLORS[0]), 2)
        self.assertEqual(svg.count(CHART_COLORS[1]), 1)

    def test_the_negative_values_hang_under_the_zero_line(self):
        svg = render_chart("type: bar\nlabels: [a, b]\n"
                           "values: [-2, 4]\n")["svg"]
        bars = svg_rects(svg, "chart-bar")
        self.assertEqual(len(bars), 2)
        top, bottom, _x1, _x2 = svg_grid(svg)
        zero = top + 200.0 * 4.0 / 6.0
        self.assertAlmostEqual(min(b[1] + b[3] for b in bars), zero,
                               delta=0.1)
        self.assertGreater(max(b[1] + b[3] for b in bars), zero)


class T30_03_StateDiagrams(TempVaultTest):
    """The closed state diagram subset through the shared placement."""

    def test_the_state_design_values(self):
        result = render_mermaid(STATE_DESIGN)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["nodes"], 4)
        self.assertEqual(result["edges"], 4)
        svg = result["svg"]
        self.assertEqual(svg.count('class="state-start"'), 1)
        self.assertEqual(svg.count('class="state-end"'), 1)
        self.assertEqual(svg.count('class="edge-label"'), 2)
        self.assertEqual(svg.count('class="node"'), 2)
        self.assertEqual(svg_texts(svg, "edge-label"), ["start", "stop"])
        self.assertEqual(svg, render_mermaid(STATE_DESIGN)["svg"])
        self.assertIn('aria-label="ノード 4、線 4 の図"', svg)
        # the English label rides the same diagram
        english = render_mermaid(STATE_DESIGN, lang="en")["svg"]
        self.assertIn('aria-label="diagram with 4 nodes and 4 edges"',
                      english)

    def test_the_layers_and_the_box_widths(self):
        state_st = sieve_notes._state_parse(STATE_DESIGN)
        self.assertEqual(sieve_notes._mermaid_back_edges(state_st), {2})
        layer = sieve_notes._mermaid_layers(
            state_st, sieve_notes._mermaid_back_edges(state_st))
        self.assertEqual([layer[nid] for nid in state_st.node_order],
                         [0, 1, 2, 3])
        boxes = sieve_notes._mermaid_layout(state_st, False)[0]
        self.assertEqual(boxes["Idle"][2], 64.0)
        self.assertEqual(boxes["Running"][2], 88.0)
        self.assertEqual(boxes[sieve_notes._STATE_START_ID][2], 16.0)
        self.assertEqual(boxes[sieve_notes._STATE_END_ID][2], 20.0)

    def test_the_same_structure_matches_the_flowchart_layers(self):
        flow_st = sieve_notes._mermaid_parse(
            "flowchart TD\nS --> I\nI -->|start| R\nR -->|stop| I\n"
            "R --> E\n")
        state_st = sieve_notes._state_parse(STATE_DESIGN)
        flow_layer = sieve_notes._mermaid_layers(
            flow_st, sieve_notes._mermaid_back_edges(flow_st))
        state_layer = sieve_notes._mermaid_layers(
            state_st, sieve_notes._mermaid_back_edges(state_st))
        self.assertEqual([flow_layer[nid] for nid in flow_st.node_order],
                         [state_layer[nid] for nid in state_st.node_order])
        flow_rows = sieve_notes._mermaid_order(
            flow_st, sieve_notes._mermaid_back_edges(flow_st), flow_layer,
            max(flow_layer.values()))
        state_rows = sieve_notes._mermaid_order(
            state_st, sieve_notes._mermaid_back_edges(state_st),
            state_layer, max(state_layer.values()))
        self.assertEqual([len(row) for row in flow_rows],
                         [len(row) for row in state_rows])
        # the state box keeps the width its own text needs
        boxes = sieve_notes._mermaid_layout(state_st, False)[0]
        self.assertEqual(boxes["Idle"][2], 64.0)

    def test_direction_lr_swaps_the_axes(self):
        td = render_mermaid("stateDiagram-v2\nA --> B\nB --> C\n")["svg"]
        lr = render_mermaid("stateDiagram-v2\ndirection LR\n"
                            "A --> B\nB --> C\n")["svg"]

        def box_positions(svg):
            """The (label, x, y) of the state boxes in note order."""
            out = []
            for m in re.finditer(r'<rect class="node" x="([\d.-]+)" '
                                 r'y="([\d.-]+)"', svg):
                tail = svg[m.end():]
                label = re.search(r">([^<]+)</text>", tail)
                out.append((label.group(1), float(m.group(1)),
                            float(m.group(2))))
            return out

        td_boxes = {label: (x, y) for label, x, y in box_positions(td)}
        lr_boxes = {label: (x, y) for label, x, y in box_positions(lr)}
        # the layers ride y in the TD and x in the LR, in the same order
        self.assertLess(td_boxes["A"][1], td_boxes["B"][1])
        self.assertLess(td_boxes["B"][1], td_boxes["C"][1])
        self.assertLess(lr_boxes["A"][0], lr_boxes["B"][0])
        self.assertLess(lr_boxes["B"][0], lr_boxes["C"][0])
        self.assertNotEqual(td, lr)

    def test_the_composites_and_the_notes_flatten_with_notices(self):
        result = render_mermaid("stateDiagram-v2\nstate X {\nA --> B\n}\n"
                                "note right of A : hi\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_subgraph", 2),
                          ("unsupported_directive", 5)])
        self.assertEqual(result["nodes"], 2)
        self.assertEqual(result["edges"], 1)
        self.assertIsNotNone(result["svg"])

    def test_the_directive_and_style_lines_carry_their_words(self):
        code = ("stateDiagram-v2\n"
                "classDef good fill:#0f0\n"
                "class A good\n"
                "style B fill:#f00\n"
                "C:::good\n"
                "hide empty description\n"
                "click A call f()\n"
                "--\n"
                "A --> B\n")
        result = render_mermaid(code)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["nodes"], 3)
        kinds = [n["kind"] for n in result["notices"]]
        self.assertEqual(kinds, ["unsupported_style"] * 4 +
                         ["unsupported_directive", "unsupported_click",
                          "unsupported_directive"])

    def test_the_shapes_draw_as_the_plain_state(self):
        result = render_mermaid("stateDiagram-v2\nstate c <<choice>>\n"
                                "A --> c\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_shape", 2)])
        self.assertEqual(result["nodes"], 2)
        self.assertIn('rx="8.0"', result["svg"])

    def test_the_state_words_and_the_descriptions(self):
        code = ('stateDiagram-v2\n'
                'state "はじめ" as S\n'
                'S : 説明 1\n'
                'S : 説明 2\n'
                'S --> [*]\n')
        result = render_mermaid(code)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["nodes"], 2)
        svg = result["svg"]
        self.assertIn("はじめ", svg)
        self.assertIn("説明 1", svg)
        self.assertIn("説明 2", svg)

    def test_the_self_loop_is_noticed(self):
        result = render_mermaid("stateDiagram-v2\nA --> A\nA --> B\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("self_loop_skipped", 2)])
        self.assertEqual(result["nodes"], 2)
        self.assertEqual(result["edges"], 1)

    def test_the_error_words_stop_the_render(self):
        cases = [
            ("A --> B\n", "missing_header", 1),
            ("stateDiagram-v2\ndirection XY\nA --> B\n", "bad_direction", 2),
            ("stateDiagram-v2\nA -> B\n", "bad_edge", 2),
            ("stateDiagram-v2\n--> B\n", "bad_edge", 2),
            ("stateDiagram-v2\nA -->\n", "bad_edge", 2),
            ('stateDiagram-v2\nstate "unclosed\n', "unclosed_label", 2),
            ("stateDiagram-v2\nstate A B C\n", "bad_node", 2),
            ("stateDiagram-v2\n!!\n", "bad_node", 2),
        ]
        for code, word, line in cases:
            with self.subTest(word=word):
                result = render_mermaid(code)
                self.assertEqual(result["svg"], None, word)
                self.assertEqual(result["errors"],
                                 [{"word": word, "line": line}])

    def test_the_type_words_ride_as_the_state_ids(self):
        # inside the body a bare line is a state id; the diagram type
        # words only answer the header line
        result = render_mermaid("stateDiagram-v2\nsequenceDiagram\n"
                                "A --> B\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["nodes"], 3)
        self.assertEqual(result["edges"], 1)

    def test_a_wrong_header_word_asks_for_the_header(self):
        result = render_mermaid("stateDia\nA --> B\n")
        self.assertEqual(result["svg"], None)
        self.assertEqual(result["errors"],
                         [{"word": "missing_header", "line": 1}])

    def test_one_start_and_one_end_collect_every_star(self):
        result = render_mermaid("stateDiagram-v2\n[*] --> A\n[*] --> B\n"
                                "A --> [*]\nB --> [*]\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["nodes"], 4)  # A, B and the two circles
        self.assertEqual(result["edges"], 4)
        svg = result["svg"]
        self.assertEqual(svg.count('class="state-start"'), 1)
        self.assertEqual(svg.count('class="state-end"'), 1)


class T30_04_MermaidPies(TempVaultTest):
    """The mermaid pie rides the chart pie renderer."""

    def test_the_pie_is_the_chart_pie_with_the_title(self):
        mermaid = render_mermaid('pie title X\n"a" : 3\n"b" : 1\n')
        chart = render_chart("type: pie\ntitle: X\nlabels: [a, b]\n"
                             "values: [3, 1]\n")
        self.assertEqual(mermaid["errors"], [])
        self.assertEqual(mermaid["svg"], chart["svg"])
        self.assertEqual(mermaid["series"], 1)
        self.assertEqual(mermaid["points"], 2)

    def test_show_data_changes_nothing(self):
        plain = render_mermaid('pie\n"a" : 1\n"b" : 2\n')
        shown = render_mermaid('pie showData\n"a" : 1\n"b" : 2\n')
        self.assertEqual(plain["svg"], shown["svg"])
        self.assertIn("a  1 (33.3%)", plain["svg"])
        self.assertIn("b  2 (66.7%)", plain["svg"])

    def test_the_title_line_ride_too(self):
        result = render_mermaid('pie\n"b" : 1\ntitle 後から\n"a" : 1\n')
        self.assertEqual(result["errors"], [])
        self.assertIn('aria-label="円グラフ 後から"', result["svg"])

    def test_the_error_words(self):
        cases = [
            ("pie bogus\n\"a\" : 1\n", "missing_header", 1),
            ('pie\n"a" one\n', "bad_slice", 2),
            ('pie\na : 1\n', "bad_slice", 2),
            ('pie\n"a" : -1\n', "bad_value", 2),
            ('pie\n"a" : 0\n', "bad_value", 2),
            ("pie\n" + "".join('"s%d" : 1\n' % i
                               for i in range(13)), "too_large", 14),
        ]
        for code, word, line in cases:
            with self.subTest(word=word):
                result = render_mermaid(code)
                self.assertEqual(result["svg"], None, word)
                self.assertEqual(result["errors"],
                                 [{"word": word, "line": line}])
                self.assertEqual(result["series"], 0)
                self.assertEqual(result["points"], 0)


class T30_05_DiagramCommand(TempVaultTest):
    """The command counts both fence words and answers both shapes."""

    def test_the_count_runs_over_both_fence_words(self):
        note = ("# page\n\n```mermaid\nflowchart TD\nA --> B\n```\n\n"
                "```chart\ntype: bar\nlabels: [a]\nvalues: [1]\n```\n\n"
                "```mermaid\nstateDiagram-v2\n[*] --> A\n```\n")
        path = self.note_file(note)
        code, out = run_cli(["diagram", str(path), "--block", "2",
                             "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["series"], 1)
        self.assertEqual(data["points"], 1)
        code, out = run_cli(["diagram", str(path), "--block", "3",
                             "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["nodes"], 2)
        self.assertEqual(data["edges"], 1)

    def test_a_note_without_chart_fences_keeps_the_old_count(self):
        note = ("# page\n\n```mermaid\nflowchart TD\nA --> B\n```\n\n"
                "```mermaid\nflowchart LR\nC --> D\n```\n")
        path = self.note_file(note)
        code, out = run_cli(["diagram", str(path), "--block", "2"])
        self.assertEqual(code, 0)
        self.assertIn("viewBox", out)

    def test_the_chart_block_alone_is_found_now(self):
        path = self.note_file("# page\n\n```chart\ntype: pie\nlabels: [a]\n"
                              "values: [1]\n```\n")
        code, out = run_cli(["diagram", str(path)])
        self.assertEqual(code, 0)
        self.assertIn("chart-slice", out)

    def test_the_bare_chart_text_sniffs_the_type_line(self):
        path = self.note_file("type: bar\nlabels: [a]\nvalues: [1]\n")
        code, out = run_cli(["diagram", str(path)])
        self.assertEqual(code, 0)
        self.assertIn("chart-bar", out)
        path = self.note_file("flowchart TD\nA --> B\n")
        code, out = run_cli(["diagram", str(path)])
        self.assertEqual(code, 0)
        self.assertIn('class="node"', out)

    def test_the_json_shapes_of_the_three_kinds(self):
        for code, keys in (
                ("flowchart TD\nA --> B\n", ("nodes", "edges")),
                ("stateDiagram-v2\n[*] --> A\n", ("nodes", "edges")),
                ("type: pie\nlabels: [a, b]\nvalues: [3, 1]\n",
                 ("series", "points"))):
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "x.txt"
                p.write_text(code, encoding="utf-8")
                code_out, out = run_cli(["diagram", str(p), "--json"])
                self.assertEqual(code_out, 0)
                data = json.loads(out)
                for key in keys:
                    self.assertIn(key, data)

    def test_the_json_and_the_output_file_ride_together(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "c.txt"
            src.write_text(BAR_DESIGN, encoding="utf-8")
            out_svg = Path(td) / "out.svg"
            code, out = run_cli(["diagram", str(src), "--json",
                                 "-o", str(out_svg)])
            self.assertEqual(code, 0)
            self.assertIn('"points": 3', out)
            self.assertTrue(out_svg.exists())
            self.assertEqual(out_svg.read_bytes(),
                             render_chart(BAR_DESIGN)["svg"].encode("utf-8"))

    def test_the_errors_and_the_exit_codes(self):
        path = self.note_file("# page\n\n```chart\ntype: bar\n"
                              "labels: [a, b]\nvalues: [1]\n```\n")
        code, out = run_cli(["diagram", str(path), "--json"])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertFalse(data["ok"])
        self.assertEqual(data["errors"], 1)
        self.assertEqual(data["series"], 0)
        self.assertEqual(data["points"], 0)
        # the block numbering runs past the last fence
        path = self.note_file("# page\n\n```chart\ntype: bar\n"
                              "labels: [a]\nvalues: [1]\n```\n")
        code, out = run_cli(["diagram", str(path), "--block", "2"])
        self.assertEqual(code, 2)
        self.assertIn("block_not_found", out)


class T30_06_ExportsAndRegression(TempVaultTest):
    """The exports turn both fences into figures; the old bytes stay."""

    def test_the_chart_note_exports_the_figure(self):
        note = "# page\n\n```chart\n" + BAR_DESIGN + "```\n"
        root = self.make_vault({"a.md": note})
        with tempfile.TemporaryDirectory() as td:
            sieve_notes.export_html(str(root), "a.md", td, diagrams=True)
            page = (Path(td) / "a.html").read_text(encoding="utf-8")
            self.assertEqual(page.count('<figure class="diagram">'), 1)
            self.assertEqual(page.count("<svg"), 1)
            self.assertIn("chart-bar", page)
            self.assertNotIn("language-chart", page)

    def test_without_the_flag_the_chart_fence_stays(self):
        note = "# page\n\n```chart\n" + BAR_DESIGN + "```\n"
        root = self.make_vault({"a.md": note})
        with tempfile.TemporaryDirectory() as td:
            sieve_notes.export_html(str(root), "a.md", td)
            page = (Path(td) / "a.html").read_text(encoding="utf-8")
            self.assertIn('<pre><code class="language-chart">', page)
            self.assertNotIn('<figure class="diagram">', page)

    def test_a_chart_error_note_stays_byte_identical_with_the_flag(self):
        note = "# err\n\n```chart\ntype: bar\nlabels: [a, b]\nvalues: [1]\n```\n"
        root = self.make_vault({"b.md": note})
        with tempfile.TemporaryDirectory() as td1, \
                tempfile.TemporaryDirectory() as td2:
            sieve_notes.export_html(str(root), "b.md", td1, diagrams=True)
            sieve_notes.export_html(str(root), "b.md", td2)
            self.assertEqual((Path(td1) / "b.html").read_bytes(),
                             (Path(td2) / "b.html").read_bytes())
            page = (Path(td1) / "b.html").read_text(encoding="utf-8")
            self.assertIn("language-chart", page)

    def test_the_chart_notice_line_rides_the_figure(self):
        note = ("# page\n\n```chart\ntype: bar\ncolor: red\nlabels: [a]\n"
                "values: [1]\n```\n")
        root = self.make_vault({"c.md": note})
        with tempfile.TemporaryDirectory() as td:
            sieve_notes.export_html(str(root), "c.md", td, diagrams=True)
            page = (Path(td) / "c.html").read_text(encoding="utf-8")
            self.assertIn('<p class="diagram-note">1 行は描いていません'
                          "</p>", page)

    def test_a_note_without_fences_exports_byte_identically(self):
        note = "# plain\n\nbody text\n"
        root = self.make_vault({"a.md": note})
        with tempfile.TemporaryDirectory() as td1, \
                tempfile.TemporaryDirectory() as td2:
            sieve_notes.export_html(str(root), "a.md", td1, diagrams=True)
            sieve_notes.export_html(str(root), "a.md", td2)
            self.assertEqual((Path(td1) / "a.html").read_bytes(),
                             (Path(td2) / "a.html").read_bytes())

    def test_the_site_and_the_book_carry_the_chart_figure(self):
        root = self.make_vault({
            "a.md": "# one\n\n```chart\n" + BAR_DESIGN + "```\n",
            "b.md": "# two\n\n```chart\ntype: bar\nlabels: [a, b]\n"
                    "values: [1]\n```\n",
        })
        with tempfile.TemporaryDirectory() as td:
            data = sieve_notes.export_vault(str(root), td, diagrams=True)
            self.assertEqual(data.get("error"), None)
            page = (Path(td) / "a.html").read_text(encoding="utf-8")
            self.assertIn('<figure class="diagram">', page)
            broken = (Path(td) / "b.html").read_text(encoding="utf-8")
            self.assertIn("language-chart", broken)
            self.assertNotIn('<figure class="diagram">', broken)

    def test_the_book_passes_epubcheck_with_three_figures(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        root = self.make_vault({
            "a.md": ("# one\n\n```mermaid\nflowchart TD\nA --> B\n```\n\n"
                     "```mermaid\n" + STATE_DESIGN + "```\n"),
            "b.md": "# two\n\n```chart\n" + BAR_DESIGN + "```\n",
        })
        book = Path(tempfile.mkdtemp(prefix="nt030-epub-")) / "b.epub"
        data = sieve_notes.export_epub(str(root), str(book), diagrams=True)
        self.assertEqual(data.get("error"), None)
        check = EpubCheck(str(book))
        self.assertTrue(check.valid, check.messages)

    def test_the_flowchart_svgs_of_029_stay_byte_identical(self):
        fixture = REPO / "tests" / "fixtures" / "mermaid_029.json"
        cases = json.loads(fixture.read_text(encoding="utf-8"))
        for name, case in cases.items():
            with self.subTest(name=name):
                result = render_mermaid(case["code"])
                self.assertEqual(result["svg"], case["svg"])
                self.assertEqual(result["nodes"], case["nodes"])
                self.assertEqual(result["edges"], case["edges"])

    def test_the_type_words_of_the_removed_diagrams_draw(self):
        self.assertNotIn("stateDiagram", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("stateDiagram-v2", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("pie", MERMAID_DIAGRAM_TYPE_WORDS)
        # 0.34.0: the sequence diagrams, the mind maps and the
        # timelines ride their own subsets too
        self.assertNotIn("sequenceDiagram", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("mindmap", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("timeline", MERMAID_DIAGRAM_TYPE_WORDS)
        # 0.36.0: the class diagram rides its own subset too
        self.assertNotIn("classDiagram", MERMAID_DIAGRAM_TYPE_WORDS)


class T30_07_DiagnoseChecks(TempVaultTest):
    """The diagnose checks observe the chart words and the new mermaid
    words."""

    def test_the_chart_check_reports_the_words(self):
        root = self.make_vault({
            "a.md": ("# page\n\n```chart\ntype: bar\nlabels: [a, b]\n"
                     "values: [1]\n```\n"),
            "b.md": ("# page\n\n```chart\ntype: bar\ncolor: red\n"
                     "labels: [a]\nvalues: [1]\n```\n"),
        })
        data = sieve_notes.diagnose_vault(str(root),
                                          checks=("chart",))
        self.assertEqual(data["exit_code"], 0)
        self.assertEqual(data["counts"]["chart_syntax_error"], 1)
        self.assertEqual(data["counts"]["chart_unsupported"], 1)
        rows = [(f["note"], f["line"], f["kind"], f["name"])
                for f in data["findings"]
                if f["kind"].startswith("chart")]
        self.assertIn(("a.md", 6, "chart_syntax_error", "length_mismatch"),
                      rows)
        self.assertIn(("b.md", 5, "chart_unsupported", "unsupported_key"),
                      rows)

    def test_the_chart_kinds_ride_the_report_only_when_the_check_runs(self):
        root = self.make_vault({
            "a.md": "# page\n\n```chart\ntype: bar\nlabels: [a, b]\n"
                    "values: [1]\n```\n",
        })
        plain = sieve_notes.diagnose_vault(str(root))
        self.assertNotIn("chart_syntax_error", plain["counts"])
        self.assertEqual([f for f in plain["findings"]
                          if f["kind"].startswith("chart")], [])

    def test_the_mermaid_check_rides_the_new_subsets(self):
        root = self.make_vault({
            "a.md": ("# page\n\n```mermaid\nstateDiagram-v2\nA -> B\n"
                     "```\n\n```mermaid\npie\n\"a\" one\n```\n"),
        })
        data = sieve_notes.diagnose_vault(str(root),
                                          checks=("mermaid",))
        rows = [(f["line"], f["kind"], f["name"])
                for f in data["findings"]
                if f["kind"].startswith("mermaid")]
        self.assertIn((5, "mermaid_syntax_error", "bad_edge"), rows)
        self.assertIn((10, "mermaid_syntax_error", "bad_slice"), rows)

    def test_the_check_word_list_carries_the_chart(self):
        self.assertIn("chart", DIAGNOSE_CHECKS)
        # 0.35.0: the canvas check rides the diagnose checks
        self.assertEqual(
            sorted(DIAGNOSE_CHECKS),
            ["attachments", "canvas", "chart", "duplicates", "markdown",
             "math", "mermaid"])
        self.assertEqual(CHART_FINDING_KINDS,
                         ("chart_syntax_error", "chart_unsupported"))


class T30_08_PropertyTests(unittest.TestCase):
    """The fixed-seed invariants: no exception, the same bytes, the
    geometry inside the plot, the pie angles and the monotone layers."""

    def test_the_random_charts_draw_deterministically(self):
        rng = random.Random(3001)
        for round_no in range(120):
            labels = []
            for _ in range(rng.randint(1, 12)):
                pick = rng.randint(0, 3)
                if pick == 0:
                    labels.append("あいうえお"[:rng.randint(1, 5)])
                elif pick == 1:
                    labels.append("L" * rng.randint(1, 50))
                elif pick == 2:
                    labels.append("a, b")
                else:
                    labels.append("x")
            values = []
            for _ in range(len(labels)):
                pick = rng.randint(0, 4)
                if pick == 0:
                    values.append("-12.5")
                elif pick == 1:
                    values.append("0")
                elif pick == 2:
                    values.append(str(rng.randint(1, 10 ** 6)))
                elif pick == 3:
                    values.append("0.05")
                else:
                    values.append(str(rng.randint(-100, 100)))
            kind = rng.choice(("bar", "line", "pie"))
            series = ""
            if kind != "pie" and rng.random() < 0.5:
                names = []
                for i in range(rng.randint(1, 6)):
                    names.append("  - 系列%d: [%s]\n"
                                 % (i, ", ".join(values)))
                series = "series:\n" + "".join(names)
                chart = ("type: %s\nlabels: [%s]\n%s"
                         % (kind, ", ".join(labels), series))
            else:
                chart = ("type: %s\nlabels: [%s]\nvalues: [%s]\n"
                         % (kind, ", ".join(labels), ", ".join(values)))
            try:
                result = render_chart(chart)
            except Exception as exc:  # noqa: BLE001
                self.fail("raised %r on %r" % (exc, chart))
            if result["svg"] is not None:
                self.assertEqual(result["svg"], render_chart(chart)["svg"],
                                 "round %d" % round_no)
            if kind == "pie" and result["svg"] is not None:
                slices, _cx, _cy = pie_angles(result["svg"])
                total = sum(float(v) for v in values if float(v) != 0)
                sweeps = [float(v) / total * 360.0 for v in values
                          if float(v) != 0]
                if sweeps and min(sweeps) >= 1.0:
                    # the one-decimal coordinates cannot carry a finer
                    # angle than about 0.04 degrees
                    covered = 0.0
                    for start, end in slices:
                        sweep = (end - start) % 360.0
                        if sweep == 0.0:
                            sweep = 360.0
                        covered += sweep
                    self.assertAlmostEqual(covered, 360.0, delta=0.2)

    def test_the_bar_heights_keep_the_value_ratios(self):
        rng = random.Random(3002)
        for _round in range(60):
            count = rng.randint(1, 8)
            values = [rng.randint(-50, 100) for _ in range(count)]
            if all(v == 0 for v in values) or all(v <= 0 for v in values):
                continue
            chart = ("type: bar\nlabels: [%s]\nvalues: [%s]\n"
                     % (", ".join("a%d" % i for i in range(count)),
                        ", ".join(str(v) for v in values)))
            result = render_chart(chart)
            self.assertIsNotNone(result["svg"])
            bars = svg_rects(result["svg"], "chart-bar")
            self.assertEqual(len(bars), count)
            floats = [float(v) for v in values]
            biggest = max(abs(v) for v in floats)
            heights = [bar[3] for bar in bars]
            tallest = max(heights)
            for bar, v in zip(bars, floats):
                self.assertAlmostEqual(bar[3],
                                       tallest * abs(v) / biggest,
                                       delta=0.1)

    def test_the_marks_stay_inside_the_plot(self):
        rng = random.Random(3003)
        for _round in range(60):
            count = rng.randint(1, 8)
            values = [rng.randint(-40, 90) for _ in range(count)]
            if all(v == 0 for v in values):
                continue
            kind = rng.choice(("bar", "line"))
            chart = ("type: %s\nlabels: [%s]\nvalues: [%s]\n"
                     % (kind, ", ".join("あ%d" % i for i in range(count)),
                        ", ".join(str(v) for v in values)))
            result = render_chart(chart)
            self.assertIsNotNone(result["svg"])
            svg = result["svg"]
            top, bottom, left, right = svg_grid(svg)
            for body in svg.split('class="chart-bar"')[1:]:
                m = re.search(r' x="([\d.-]+)" y="([\d.-]+)" '
                              r'width="([\d.-]+)" height="([\d.-]+)"',
                              body.split("/>")[0])
                x, y, w, h = map(float, m.groups())
                self.assertGreaterEqual(x, left - 0.05)
                self.assertLessEqual(x + w, right + 0.05)
                self.assertGreaterEqual(y, top - 0.05)
                self.assertLessEqual(y + h, bottom + 0.05)
            for body in svg.split('class="chart-point"')[1:]:
                m = re.search(r' cx="([\d.-]+)" cy="([\d.-]+)"',
                              body.split("/>")[0])
                if m is None:
                    continue
                cx, cy = map(float, m.groups())
                if cy < top - 4.5 or cy > bottom + 4.5:
                    # the legend markers ride above the plot
                    self.assertIn("chart-legend", svg)
                else:
                    self.assertGreaterEqual(cx, left - 0.05)
                    self.assertLessEqual(cx, right + 0.05)
                    self.assertGreaterEqual(cy, top - 0.05)
                    self.assertLessEqual(cy, bottom + 0.05)

    def test_the_state_layers_run_monotone(self):
        rng = random.Random(3004)
        for _round in range(60):
            count = rng.randint(2, 10)
            ids = ["s%d" % i for i in range(count)]
            edges = []
            for _ in range(rng.randint(1, 18)):
                a = rng.choice(ids + ["[*]"])
                b = rng.choice(ids + ["[*]"])
                if a == b:
                    continue
                edges.append((a, b, rng.choice(("", " : ラベル"))))
            body = "stateDiagram-v2\n"
            for a, b, label in edges:
                body += "%s --> %s%s\n" % (a, b, label)
            result = render_mermaid(body)
            self.assertEqual(result["errors"], [])
            st = sieve_notes._state_parse(body)
            back = sieve_notes._mermaid_back_edges(st)
            layer = sieve_notes._mermaid_layers(st, back)
            for i, edge in enumerate(st.edges):
                if i not in back:
                    self.assertGreater(layer[edge["dst"]],
                                       layer[edge["src"]],
                                       "round %d edge %s" % (_round, edge))

    def test_the_arbitrary_text_never_raises(self):
        rng = random.Random(3005)
        alphabet = "abc012 []:-#\"'\n\t~`\\|{}<>=,.月"
        for _round in range(200):
            text = "".join(rng.choice(alphabet)
                           for _ in range(rng.randint(0, 80)))
            for render in (render_chart, render_mermaid):
                try:
                    first = render(text)
                except Exception as exc:  # noqa: BLE001
                    self.fail("raised %r on %r" % (exc, text))
                self.assertEqual(first, render(text))

    def test_the_empty_diagrams_draw(self):
        # 0.28.0 raised on a diagram without any node; the empty canvas
        # draws since 0.30.0
        for code in ("flowchart TD\n", "stateDiagram-v2\n", "pie\n"):
            result = render_mermaid(code)
            if code == "pie\n":
                self.assertEqual(result["errors"],
                                 [{"word": "bad_value", "line": 1}])
            else:
                self.assertEqual(result["errors"], [], code)
                self.assertIsNotNone(result["svg"], code)
                self.assertEqual(result["nodes"], 0)


class T30_09_Surface(unittest.TestCase):
    """The closed vocabularies and the machine guards of the surface."""

    def test_the_vocabularies_stay_closed(self):
        for words, expected in (
                (CHART_TYPES, 3),
                (CHART_ERROR_WORDS, 11),
                (CHART_NOTICE_WORDS, 2),
                (CHART_FINDING_KINDS, 2),
                (CHART_COLORS, 8),
                (CHART_POINT_SHAPES, 6),
                (CHART_LANGS, 2),
                (MERMAID_ERROR_WORDS, 9),
                (MERMAID_NOTICE_WORDS, 8),
                (MERMAID_DIAGRAM_TYPE_WORDS, 11),
                # 0.35.0: the canvas check rides the diagnose checks
                (DIAGNOSE_CHECKS, 7)):
            self.assertEqual(len(words), expected, words[0])
            self.assertEqual(len(set(words)), expected, words[0])

    def test_the_chart_words_carry_both_languages(self):
        for key, words in sieve_notes.CHART_WORDS.items():
            self.assertEqual(sorted(words), ["en", "ja"], key)
            self.assertTrue(all(words.values()), key)
        self.assertEqual(sieve_notes.CHART_WORDS["aria-bar"]["ja"],
                         "棒グラフ")
        self.assertEqual(sieve_notes.CHART_WORDS["aria-line"]["en"],
                         "line chart")
        self.assertEqual(sieve_notes.CHART_WORDS["aria-pie"]["ja"],
                         "円グラフ")

    def test_the_self_check_covers_the_new_surface(self):
        code, message = sieve_notes._self_check()
        self.assertEqual(code, 0, message)
        self.assertEqual(message, "self-check ok")

    def test_the_public_text_guard_stays_quiet(self):
        tool = Path(sieve_notes.__file__).resolve().parent / "tools" / \
            "check_public_text.py"
        if not tool.exists():
            self.skipTest("the repository layout carries the tool")
        import subprocess
        proc = subprocess.run([sys.executable, str(tool)],
                              capture_output=True)
        self.assertEqual(proc.returncode, 0,
                         proc.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
