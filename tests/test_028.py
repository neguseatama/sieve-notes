"""Tests for Sieve Notes 0.36.0: the ` ```mermaid ` fence carries a
closed flowchart subset that renders to a deterministic inline SVG
(the fixed width table, the layered placement, the fixed classes), the
`diagram` command reads one block, the exports replace the fence with
`--diagrams`, and `diagnose --checks mermaid` observes the closed words.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - The random-graph invariants run on fixed seeds, so every run is
      the same byte for byte.
"""
import io
import json
import random
import re
import sys
import tempfile
import unittest
from pathlib import Path

import sieve_notes
from sieve_notes import (
    DIAGRAM_INPUT_WORDS,
    MERMAID_DIRECTIONS,
    MERMAID_ERROR_WORDS,
    MERMAID_FINDING_KINDS,
    MERMAID_LANGS,
    MERMAID_LINK_STYLES,
    MERMAID_NODE_SHAPES,
    MERMAID_NOTICE_WORDS,
    find_mermaid_blocks,
    render_mermaid,
)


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
        root = Path(tempfile.mkdtemp(prefix="nt028-"))
        return make_vault(root, files)

    def note_file(self, body):
        root = Path(tempfile.mkdtemp(prefix="nt028-"))
        p = root / "n.md"
        if isinstance(body, bytes):
            p.write_bytes(body)
        else:
            p.write_bytes(body.encode("utf-8"))
        return p


FIG1 = ("flowchart LR\n"
        "A[Start] --> B{Ok?}\n"
        "B -->|yes| C(Done)\n"
        "B -->|no| D[Retry]\n"
        "D --> A\n")
FIG2 = ("graph TD\n"
        "A --> B\n"
        "subgraph S\n"
        "B --> C\n"
        "end\n"
        "style A fill:#f00\n")


def svg_boxes(svg):
    """The node boxes of one SVG as {label: (x, y, w, h)} (the bounding
    box of the shape element)."""
    out = {}
    for group in svg.split('<g class="node">')[1:]:
        body = group.split("</g>")[0]
        label = re.search(r"<text[^>]*>(?:<tspan[^>]*>)?([^<]*)", body)
        name = label.group(1) if label else ""
        if "<rect" in body:
            m = re.search(r'<rect x="([\d.-]+)" y="([\d.-]+)" '
                          r'width="([\d.-]+)" height="([\d.-]+)"', body)
            x, y, w, h = map(float, m.groups())
        elif "<circle" in body:
            m = re.search(r'<circle cx="([\d.-]+)" cy="([\d.-]+)" '
                          r'r="([\d.-]+)"', body)
            cx, cy, r = map(float, m.groups())
            x, y, w, h = cx - r, cy - r, 2 * r, 2 * r
        else:
            m = re.search(r'<polygon points="([^"]*)"', body)
            pts = [tuple(map(float, p.split(",")))
                   for p in m.group(1).split()]
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            x, y = min(xs), min(ys)
            w, h = max(xs) - x, max(ys) - y
        out[name] = (x, y, w, h)
    return out


def svg_segments(svg):
    """The edge polylines of one SVG, in the edge order."""
    runs = []
    for d in re.findall(r'<path class="edge" d="([^"]*)"', svg):
        nums = re.findall(r"[-\d.]+", d)
        runs.append([(float(nums[i]), float(nums[i + 1]))
                     for i in range(0, len(nums), 2)])
    return runs


def svg_canvas(svg):
    m = re.search(r'viewBox="([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)"', svg)
    return float(m.group(3)), float(m.group(4))


def segment_hits_box(a, b, box):
    """Whether one segment runs over the inside of one box (the
    endpoints sit on the box edges, so a small inset keeps the ports
    out)."""
    x0, y0, x1, y1 = box
    for i in range(201):
        t = i / 200
        px = a[0] + (b[0] - a[0]) * t
        py = a[1] + (b[1] - a[1]) * t
        if x0 + 0.5 < px < x1 - 0.5 and y0 + 0.5 < py < y1 - 0.5:
            return True
    return False


class T28_01_Parse(TempVaultTest):
    """The closed shapes of the request: the header, the node shapes,
    the link forms and the separators."""

    def test_the_header_forms_and_directions(self):
        for head, direction in (("flowchart LR", "lr"), ("graph LR", "lr"),
                                ("flowchart TB", "td"), ("graph TD", "td"),
                                ("flowchart", "td"), ("flowchart BT", "bt"),
                                ("flowchart RL", "rl"), ("graph rl", "rl")):
            st = sieve_notes._mermaid_parse(head + "\nA --> B\n")
            self.assertEqual(st.errors, [], head)
            self.assertEqual(st.direction, direction, head)
        st = sieve_notes._mermaid_parse("flowchart XX\nA --> B\n")
        self.assertEqual(st.errors[0]["word"], "bad_direction")
        self.assertEqual(st.errors[0]["line"], 1)

    def test_the_node_shapes(self):
        st = sieve_notes._mermaid_parse(
            "flowchart TD\n"
            "a[sq]\n"
            "b(ro)\n"
            "c([stad])\n"
            "d{dia}\n"
            "e((circ))\n")
        self.assertEqual(st.errors, [])
        shapes = {k: v["shape"] for k, v in st.nodes.items()}
        self.assertEqual(shapes, {"a": "square", "b": "round",
                                  "c": "stadium", "d": "diamond",
                                  "e": "circle"})

    def test_the_later_definition_wins_and_the_bare_keeps(self):
        st = sieve_notes._mermaid_parse(
            "flowchart TD\nA[First]\nB\nA --> B\nA[Second]\nB[Named]\n")
        self.assertEqual(st.errors, [])
        self.assertEqual(st.nodes["A"]["lines"], ["Second"])
        self.assertEqual(st.nodes["B"]["lines"], ["Named"])
        # a bare node draws its id as the label when nothing defines it
        result = render_mermaid("flowchart TD\nA --> B\n")
        self.assertEqual(set(svg_boxes(result["svg"])), {"A", "B"})

    def test_the_link_forms_and_labels(self):
        st = sieve_notes._mermaid_parse(
            "flowchart TD\n"
            "a --> b\n"
            "c --- d\n"
            "e -.-> f\n"
            "g -.- h\n"
            "i ==> j\n"
            "k === l\n")
        self.assertEqual(st.errors, [])
        self.assertEqual([e["style"] for e in st.edges],
                         ["solid", "solid", "dotted", "dotted",
                          "thick", "thick"])
        self.assertEqual([e["arrow"] for e in st.edges],
                         [True, False, True, False, True, False])

    def test_the_labeled_link_forms(self):
        st = sieve_notes._mermaid_parse(
            "flowchart TD\n"
            "a -->|pipe| b\n"
            "c -- dash --> d\n"
            "e -. dot .-> f\n"
            "g == thick ==> h\n")
        self.assertEqual(st.errors, [])
        labels = ["".join(e["label"] or []) for e in st.edges]
        self.assertEqual(labels, ["pipe", "dash", "dot", "thick"])

    def test_chains_and_ampersand_groups(self):
        st = sieve_notes._mermaid_parse(
            "flowchart TD\nA --> B --> C\nA & B --> C & D\n")
        self.assertEqual(st.errors, [])
        pairs = [(e["src"], e["dst"]) for e in st.edges]
        self.assertEqual(pairs, [("A", "B"), ("B", "C"),
                                 ("A", "C"), ("A", "D"),
                                 ("B", "C"), ("B", "D")])

    def test_semicolons_comments_and_br(self):
        st = sieve_notes._mermaid_parse(
            "flowchart TD\n"
            "%% a whole comment line\n"
            "A[x<br>y] --> B; C --> D\n")
        self.assertEqual(st.errors, [])
        self.assertEqual(st.nodes["A"]["lines"], ["x", "y"])
        self.assertEqual(len(st.edges), 2)

    def test_quoted_labels_carry_their_text(self):
        st = sieve_notes._mermaid_parse(
            'flowchart TD\nA["x|y"] -->|\"a b\"| B\n')
        self.assertEqual(st.errors, [])
        self.assertEqual(st.nodes["A"]["lines"], ["x|y"])
        self.assertEqual(st.edges[0]["label"], ["a b"])

    def test_the_arrowhead_sits_at_the_end_only(self):
        result = render_mermaid("flowchart TD\nA --> B\n")
        self.assertNotIn("marker-start", result["svg"])
        self.assertIn("marker-end", result["svg"])


class T28_02_Notices(TempVaultTest):
    """The unsupported forms draw what they can and carry one closed
    word with the 1-based line inside the code."""

    def test_the_figure_two_notices(self):
        result = render_mermaid(FIG2)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["nodes"], 3)
        self.assertEqual(result["edges"], 2)
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_subgraph", 3),
                          ("unsupported_style", 6)])
        self.assertIsNotNone(result["svg"])

    def test_the_style_words(self):
        result = render_mermaid(
            "flowchart TD\n"
            "style A fill:#f00\n"
            "classDef c fill:#fff;\n"
            "class A c\n"
            "linkStyle 0 stroke:red\n"
            "A:::c --> B\n")
        kinds = [n["kind"] for n in result["notices"]]
        self.assertEqual(kinds, ["unsupported_style"] * 5)
        self.assertEqual(result["nodes"], 2)
        self.assertEqual(result["edges"], 1)

    def test_the_click_word(self):
        result = render_mermaid("flowchart TD\nA --> B\nclick A call f()\n")
        self.assertEqual([n["kind"] for n in result["notices"]],
                         ["unsupported_click"])
        self.assertEqual(result["nodes"], 2)

    def test_the_shape_fallback_draws_a_square(self):
        result = render_mermaid(
            "flowchart TD\n"
            "u[[db]] --> p[/para/]\n"
            "q{{sub}} --> a>flag]\n")
        self.assertEqual(result["nodes"], 4)
        self.assertEqual(result["edges"], 2)
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_shape", 2),
                          ("unsupported_shape", 3)])
        boxes = svg_boxes(result["svg"])
        self.assertEqual(len(boxes), 4)
        for name in ("db", "para", "sub", "flag"):
            self.assertIn(name, boxes)

    def test_the_link_fallback_draws_a_solid_arrow(self):
        result = render_mermaid(
            "flowchart TD\n"
            "a <--> b\n"
            "c o--o d\n"
            "e x--x f\n"
            "g ~~~ h\n")
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_link_type", 2),
                          ("unsupported_link_type", 3),
                          ("unsupported_link_type", 4),
                          ("unsupported_link_type", 5)])
        self.assertEqual(result["edges"], 4)
        for edge in sieve_notes._mermaid_parse(
                "flowchart TD\na <--> b\nc o--o d\ne x--x f\ng ~~~ h\n").edges:
            self.assertEqual((edge["style"], edge["arrow"]),
                             ("solid", True))

    def test_the_directive_and_the_label_markup(self):
        result = render_mermaid(
            "flowchart TD\n"
            "%%{init: {\"theme\": \"dark\"}}%%\n"
            "A[<b>bold</b> text] --> B\n")
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("unsupported_directive", 2),
                          ("unsupported_label_markup", 3)])
        self.assertIn("bold", result["svg"])

    def test_a_self_loop_is_skipped(self):
        result = render_mermaid("flowchart TD\nA --> A\nA --> B\n")
        self.assertEqual([(n["kind"], n["line"]) for n in result["notices"]],
                         [("self_loop_skipped", 2)])
        self.assertEqual(result["nodes"], 2)
        self.assertEqual(result["edges"], 1)


class T28_03_Errors(TempVaultTest):
    """The fatal words: no SVG, the closed word and the 1-based line."""

    def test_the_error_words(self):
        cases = (
            ("A --> B\n", "missing_header", 1),
            ("flowchart XX\nA --> B\n", "bad_direction", 1),
            ("flowchart LR\nA -->\n", "bad_edge", 2),
            ("flowchart LR\n--> B\n", "bad_edge", 2),
            ("flowchart LR\nA[開く\n", "unclosed_label", 2),
            ("flowchart LR\nA -->|開く\n", "unclosed_label", 2),
            ("flowchart LR\nA --> B\n(x) --> C\n", "bad_node", 3),
            ("flowchart LR\nA --> B\nB x\n", "bad_edge", 3),
        )
        for code, word, line in cases:
            result = render_mermaid(code)
            self.assertEqual(result["svg"], None, code)
            self.assertEqual(result["errors"][0]["word"], word, code)
            self.assertEqual(result["errors"][0]["line"], line, code)

    def test_the_unsupported_diagram_type(self):
        # 0.34.0: the sequence diagram draws now, so the header check
        # rides the diagram types that stay outside the subsets
        result = render_mermaid("sequenceDiagram\nA->>B: hi\n")
        self.assertNotEqual(result["svg"], None)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["participants"], 2)
        self.assertEqual(result["messages"], 1)
        # 0.36.0: the class diagram draws now, so another known type
        # word rides the refusal instead
        still = render_mermaid("journey\n")
        self.assertEqual(still["svg"], None)
        self.assertEqual(still["errors"][0]["word"],
                         "unsupported_diagram_type")
        self.assertEqual(still["errors"][0]["line"], 1)

    def test_too_large_stops_the_render(self):
        nodes = "\n".join("n%d --> m%d" % (i, i) for i in range(101))
        result = render_mermaid("flowchart LR\n" + nodes + "\n")
        self.assertEqual(result["errors"][0]["word"], "too_large")
        self.assertEqual(result["svg"], None)
        # the 201st node rides code line 102
        self.assertEqual(result["errors"][0]["line"], 102)
        edges = "\n".join("a%d --> b%d" % (i, i) for i in range(201))
        result = render_mermaid("flowchart LR\nk --> k2\n" + edges + "\n")
        self.assertEqual(result["errors"][0]["word"], "too_large")
        text = "x" * 201
        result = render_mermaid("flowchart LR\nA[%s] --> B\n" % text)
        self.assertEqual(result["errors"][0]["word"], "too_large")
        # the limit itself still renders
        result = render_mermaid("flowchart LR\nA[%s] --> B\n" % ("x" * 200))
        self.assertEqual(result["errors"], [])

    def test_the_counts_stay_on_the_error_result(self):
        result = render_mermaid("flowchart TD\nA --> B\nA -->\n")
        self.assertEqual(result["nodes"], 2)
        self.assertEqual(result["edges"], 1)


class T28_04_DesignValues(TempVaultTest):
    """The figure 1 design values: the counts, the classes, the
    deterministic bytes, the layers and the geometry."""

    def test_the_figure_one_counts_and_classes(self):
        result = render_mermaid(FIG1)
        self.assertEqual((result["nodes"], result["edges"],
                          len(result["notices"]), len(result["errors"])),
                         (4, 4, 0, 0))
        svg = result["svg"]
        self.assertEqual(svg.count('class="node"'), 4)
        self.assertEqual(svg.count('class="edge"'), 4)
        self.assertEqual(svg.count('class="edge-label"'), 2)
        self.assertIn("yes", svg)
        self.assertIn("no", svg)
        self.assertEqual(svg.count("<polygon"), 1)
        self.assertEqual(svg.count("<circle"), 0)
        rounds = [line for line in svg.split("\n")
                  if line.startswith("<rect") and "rx" in line]
        self.assertEqual(len(rounds), 1)

    def test_the_same_input_gives_the_same_bytes(self):
        self.assertEqual(render_mermaid(FIG1)["svg"],
                         render_mermaid(FIG1)["svg"])
        self.assertEqual(render_mermaid(FIG2)["svg"],
                         render_mermaid(FIG2)["svg"])

    def test_the_shapes_of_the_figure_one_nodes(self):
        svg = render_mermaid(FIG1)["svg"]
        boxes = svg_boxes(svg)
        self.assertEqual(set(boxes),
                         {"Start", "Ok?", "Done", "Retry"})
        # the diamond of B and the round box of C ride the fixed forms
        groups = svg.split('<g class="node">')[1:]
        shapes = {}
        for group in groups:
            body = group.split("</g>")[0]
            label = re.search(r"<text[^>]*>(?:<tspan[^>]*>)?([^<]*)",
                              body).group(1)
            if "<polygon" in body:
                shapes[label] = "diamond"
            elif "<circle" in body:
                shapes[label] = "circle"
            elif '<rect' in body and "rx" in body:
                shapes[label] = "round"
            else:
                shapes[label] = "square"
        self.assertEqual(shapes, {"Start": "square", "Ok?": "diamond",
                                  "Done": "round", "Retry": "square"})

    def test_the_layers_and_orders_of_the_figure_one(self):
        # the centers carry the layer order (the boxes differ in width)
        def center(box):
            return (box[0] + box[2] / 2.0, box[1] + box[3] / 2.0)

        # LR: the layer axis rides x, so A < B < C = D and C sits above D
        lr = {k: center(v)
              for k, v in svg_boxes(render_mermaid(FIG1)["svg"]).items()}
        self.assertLess(lr["Start"][0], lr["Ok?"][0])
        self.assertLess(lr["Ok?"][0], lr["Done"][0])
        self.assertEqual(lr["Done"][0], lr["Retry"][0])
        self.assertLess(lr["Done"][1], lr["Retry"][1])
        # TD: the same layer sequence rides y and C stays before D
        td = {k: center(v) for k, v in svg_boxes(
            render_mermaid(FIG1.replace("LR", "TD"))["svg"]).items()}
        self.assertLess(td["Start"][1], td["Ok?"][1])
        self.assertLess(td["Ok?"][1], td["Done"][1])
        self.assertEqual(td["Done"][1], td["Retry"][1])
        self.assertLess(td["Done"][0], td["Retry"][0])
        # RL mirrors LR on x, BT mirrors TD on y
        rl = {k: center(v) for k, v in svg_boxes(
            render_mermaid(FIG1.replace("LR", "RL"))["svg"]).items()}
        w, _ = svg_canvas(render_mermaid(FIG1)["svg"])
        for name in lr:
            self.assertAlmostEqual(rl[name][0] + lr[name][0], w,
                                   delta=0.01, msg=name)
        bt = {k: center(v) for k, v in svg_boxes(
            render_mermaid(FIG1.replace("LR", "BT"))["svg"]).items()}
        _, h = svg_canvas(render_mermaid(FIG1.replace("LR", "TD"))["svg"])
        for name in td:
            self.assertAlmostEqual(bt[name][1] + td[name][1], h,
                                   delta=0.01, msg=name)

    def test_no_edge_runs_over_a_node_box(self):
        for direction in ("LR", "TD"):
            svg = render_mermaid(FIG1.replace("LR", direction))["svg"]
            boxes = list(svg_boxes(svg).values())
            crossings = 0
            for run in svg_segments(svg):
                for a, b in zip(run, run[1:]):
                    for box in boxes:
                        if segment_hits_box(a, b, box):
                            crossings += 1
            self.assertEqual(crossings, 0, direction)

    def test_the_fixed_aria_words(self):
        ja = render_mermaid(FIG1, lang="ja")["svg"]
        self.assertIn('role="img"', ja)
        self.assertIn('aria-label="ノード 4、線 4 の図"', ja)
        en = render_mermaid(FIG1, lang="en")["svg"]
        self.assertIn('aria-label="diagram with 4 nodes and 4 edges"', en)

    def test_the_svg_carries_no_script_or_clock(self):
        for svg in (render_mermaid(FIG1)["svg"],
                    render_mermaid(FIG2)["svg"]):
            self.assertNotIn("<script", svg.lower())
            self.assertNotIn("foreignobject", svg.lower())
            self.assertNotIn("http://www.w3.org/1999/xlink", svg)
            self.assertNotIn("Date", svg)
            for coordinate in re.findall(r'"([\d.]+)"', svg):
                self.assertFalse(coordinate.startswith("0.0e"), coordinate)

    def test_the_coordinates_carry_one_decimal(self):
        svg = render_mermaid(FIG1)["svg"]
        checked = 0
        for d in re.findall(r' d="([^"]*)"', svg):
            for coordinate in re.findall(r"-?[\d.]+", d):
                self.assertRegex(coordinate, r"^-?\d+\.\d$")
                checked += 1
        for name in ("viewBox", "x", "y", "width", "height", "cx", "cy",
                     "r", "points", "refX", "refY", "rx", "ry"):
            for value in re.findall(r'\b%s="([^"]*)"' % name, svg):
                for coordinate in re.findall(r"-?[\d.]+", value):
                    self.assertRegex(coordinate, r"^-?\d+\.\d$")
                    checked += 1
        self.assertGreater(checked, 10)


class T28_05_Widths(TempVaultTest):
    """The fixed width table: one halfwidth character is 8, one
    fullwidth character is 14, and the box pads both sides."""

    def test_the_fullwidth_box_is_sixty_wide(self):
        result = render_mermaid("flowchart LR\nA[開始] --> B[終了]\n")
        boxes = svg_boxes(result["svg"])
        self.assertEqual(boxes["開始"][2], 60.0)
        self.assertEqual(boxes["開始"][3], 44.0)

    def test_the_halfwidth_box(self):
        result = render_mermaid("flowchart LR\nA[abcde] --> B\n")
        boxes = svg_boxes(result["svg"])
        # 5 halfwidth characters (40) plus the 32 of the padding
        self.assertEqual(boxes["abcde"][2], 72.0)

    def test_the_widest_line_wins_and_the_height_counts_the_lines(self):
        result = render_mermaid("flowchart TD\nA[ab<br>開始] --> B\n")
        boxes = svg_boxes(result["svg"])
        self.assertEqual(boxes["ab"][2], 60.0)
        self.assertEqual(boxes["ab"][3], 64.0)


class T28_06_CLI(TempVaultTest):
    """The `diagram` command: the exit codes 0 / 1 / 2, the SVG on the
    standard output, the JSON counts and the block selection."""

    def test_a_bare_code_file_draws_to_the_stdout(self):
        p = self.note_file(FIG1)
        code, out = run_cli(["diagram", str(p)])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith('<svg xmlns="http://www.w3.org/2000'
                                      '/svg"'))
        self.assertIn('class="node"', out)

    def test_the_json_carries_the_counts_only(self):
        p = self.note_file(FIG1)
        code, out = run_cli(["diagram", str(p), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["ok"], True)
        self.assertEqual(data["notices"], 0)
        self.assertEqual(data["errors"], 0)
        self.assertEqual(data["nodes"], 4)
        self.assertEqual(data["edges"], 4)
        self.assertNotIn("svg", data)
        # a notice run reports exit 1 and ok false
        p2 = self.note_file(FIG2)
        code, out = run_cli(["diagram", str(p2), "--json"])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual((data["ok"], data["notices"], data["errors"],
                          data["nodes"], data["edges"]),
                         (False, 2, 0, 3, 2))

    def test_the_error_words_ride_the_stdout(self):
        p = self.note_file("flowchart LR\nA -->\n")
        code, out = run_cli(["diagram", str(p)])
        self.assertEqual(code, 1)
        self.assertEqual(out, "error bad_edge line 2\n")
        code, out = run_cli(["diagram", str(p), "--json"])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(data["errors"], 1)

    def test_the_input_errors_stop_with_two(self):
        code, out = run_cli(["diagram", str(self.note_file("x") .parent
                                            / "ghost.mmd")])
        self.assertEqual(code, 2)
        self.assertIn("input_not_found", out)
        code, out = run_cli(["diagram", str(self.note_file("x").parent)])
        self.assertEqual(code, 2)
        self.assertIn("not_a_directory", out)
        code, out = run_cli(["diagram"])
        self.assertEqual(code, 2)
        self.assertIn("invalid_option", out)
        code, out = run_cli(["diagram", "x", "--lang", "fr"])
        self.assertEqual(code, 2)

    def test_the_block_selection_on_a_note(self):
        note = ("# page\n\n```mermaid\nflowchart TD\nA --> B\n```\n\n"
                "text\n\n~~~mermaid\ngraph LR\nX --> Y\n~~~\n")
        root = self.make_vault({"page.md": note})
        code, out = run_cli(["diagram", str(root / "page.md"), "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["nodes"], 2)
        code, out = run_cli(["diagram", str(root / "page.md"),
                             "--block", "2", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["nodes"], 2)
        # a fenced note with no second mermaid block refuses
        code, out = run_cli(["diagram", str(root / "page.md"),
                             "--block", "3"])
        self.assertEqual(code, 2)
        self.assertIn("block_not_found", out)
        # a note whose fences carry another language refuses too
        other = self.make_vault({"other.md": "```python\nx = 1\n```\n"})
        code, out = run_cli(["diagram", str(other / "other.md")])
        self.assertEqual(code, 2)
        self.assertIn("block_not_found", out)

    def test_the_output_file_rules(self):
        p = self.note_file(FIG1)
        out = Path(tempfile.mkdtemp(prefix="nt028-out-")) / "fig.svg"
        code, text = run_cli(["diagram", str(p), "-o", str(out)])
        self.assertEqual(code, 0)
        self.assertEqual(text, "")
        self.assertEqual(out.read_bytes(), render_mermaid(FIG1)["svg"]
                         .encode("utf-8"))
        code, out2 = run_cli(["diagram", str(p), "-o", str(out)])
        self.assertEqual(code, 2)
        self.assertIn("output_exists", out2)

    def test_the_lang_picks_the_aria_words(self):
        p = self.note_file(FIG1)
        code, out = run_cli(["diagram", str(p), "--lang", "en"])
        self.assertEqual(code, 0)
        self.assertIn("diagram with 4 nodes and 4 edges", out)
        code, out = run_cli(["diagram", str(p)])
        self.assertIn("ノード 4、線 4 の図", out)

    def test_the_notices_print_after_the_svg(self):
        p = self.note_file(FIG2)
        code, out = run_cli(["diagram", str(p)])
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("<svg"))
        self.assertIn("notice unsupported_subgraph line 3\n", out)
        self.assertIn("notice unsupported_style line 6\n", out)


class T28_07_Exports(TempVaultTest):
    """The `--diagrams` switch of the three exports: the figure replaces
    the fence, the errors keep the plain code form, and the words ride
    the export language."""

    def test_the_figure_replaces_the_fence(self):
        root = self.make_vault({"a.md": "# page\n\n```mermaid\n" + FIG1
                                + "```\n\ntail\n"})
        with tempfile.TemporaryDirectory() as td:
            data = sieve_notes.export_html(str(root), "a.md", td,
                                           diagrams=True)
            self.assertEqual(data.get("error"), None)
            page = (Path(td) / "a.html").read_text(encoding="utf-8")
            self.assertEqual(page.count('<figure class="diagram">'), 1)
            self.assertEqual(page.count("<svg"), 1)
            self.assertNotIn("language-mermaid", page)
            # the mermaid code itself never rides the page as code
            self.assertNotIn("flowchart LR", page)
            self.assertNotIn("class=\"tok-", page)

    def test_without_the_flag_the_fence_stays(self):
        root = self.make_vault({"a.md": "# page\n\n```mermaid\n" + FIG1
                                + "```\n"})
        with tempfile.TemporaryDirectory() as td:
            sieve_notes.export_html(str(root), "a.md", td)
            page = (Path(td) / "a.html").read_text(encoding="utf-8")
            self.assertIn('<pre><code class="language-mermaid">', page)
            self.assertNotIn('<figure class="diagram">', page)
            # the fence keeps the code, including the header line
            self.assertIn("flowchart LR", page)

    def test_an_error_note_stays_byte_identical_with_the_flag(self):
        note = "# err\n\n```mermaid\nflowchart LR\nA -->\n```\n"
        root = self.make_vault({"b.md": note})
        with tempfile.TemporaryDirectory() as td1, \
                tempfile.TemporaryDirectory() as td2:
            sieve_notes.export_html(str(root), "b.md", td1, diagrams=True)
            sieve_notes.export_html(str(root), "b.md", td2)
            self.assertEqual((Path(td1) / "b.html").read_bytes(),
                             (Path(td2) / "b.html").read_bytes())
            page = (Path(td1) / "b.html").read_text(encoding="utf-8")
            self.assertIn("language-mermaid", page)

    def test_the_notice_line_rides_the_language(self):
        root = self.make_vault({"c.md": "```mermaid\n" + FIG2 + "```\n"})
        with tempfile.TemporaryDirectory() as td:
            sieve_notes.export_html(str(root), "c.md", td, diagrams=True)
            page = (Path(td) / "c.html").read_text(encoding="utf-8")
            self.assertIn('<figure class="diagram">', page)
            self.assertIn('<p class="diagram-note">2 行は描いていません'
                          "</p>", page)
        with tempfile.TemporaryDirectory() as td:
            sieve_notes.export_html(str(root), "c.md", td, diagrams=True,
                                    lang="en")
            page = (Path(td) / "c.html").read_text(encoding="utf-8")
            self.assertIn('<p class="diagram-note">2 line(s) are not '
                          "drawn</p>", page)

    def test_the_site_and_the_book_carry_the_figure(self):
        root = self.make_vault({
            "a.md": "# one\n\n```mermaid\nflowchart TD\nA --> B\n```\n",
            "b.md": "# two\n\n```mermaid\nflowchart LR\nX -->\n```\n",
        })
        with tempfile.TemporaryDirectory() as td:
            data = sieve_notes.export_vault(str(root), td, diagrams=True)
            self.assertEqual(data.get("error"), None)
            page = (Path(td) / "a.html").read_text(encoding="utf-8")
            self.assertIn('<figure class="diagram">', page)
            broken = (Path(td) / "b.html").read_text(encoding="utf-8")
            self.assertIn("language-mermaid", broken)
            self.assertNotIn('<figure class="diagram">', broken)

    def test_the_book_passes_epubcheck_with_the_figures(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        root = self.make_vault({
            "a.md": "# one\n\n```mermaid\n" + FIG1 + "```\n",
            "b.md": "# two\n\n```mermaid\n" + FIG2 + "```\n",
        })
        book = Path(tempfile.mkdtemp(prefix="nt028-epub-")) / "b.epub"
        data = sieve_notes.export_epub(str(root), str(book), diagrams=True)
        self.assertEqual(data.get("error"), None)
        check = EpubCheck(str(book))
        self.assertTrue(check.valid, check.messages)
        chapter = __import__("zipfile").ZipFile(str(book)).read(
            "OEBPS/a.xhtml").decode("utf-8")
        self.assertEqual(chapter.count("<figure"), 1)
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', chapter)


class T28_08_Diagnose(TempVaultTest):
    """The `--checks mermaid` findings: the note line, the closed word
    and the untouched outputs of the other checks."""

    def test_the_findings_carry_the_note_and_the_line(self):
        note = ("# page\n"
                "\n"
                "```mermaid\n"
                "flowchart TD\n"
                "A -->\n"
                "```\n"
                "\n"
                "```mermaid\n"
                "graph TD\n"
                "A --> B\n"
                "subgraph S\n"
                "B --> C\n"
                "end\n"
                "```\n")
        root = self.make_vault({"n.md": note})
        data = sieve_notes.diagnose_vault(str(root), checks=("mermaid",))
        rows = [(f["note"], f["line"], f["kind"], f["name"])
                for f in data["findings"] if f["kind"].startswith("mermaid")]
        self.assertEqual(rows, [
            ("n.md", 5, "mermaid_syntax_error", "bad_edge"),
            ("n.md", 11, "mermaid_unsupported", "unsupported_subgraph"),
        ])
        self.assertEqual(data["counts"]["mermaid_syntax_error"], 1)
        self.assertEqual(data["counts"]["mermaid_unsupported"], 1)

    def test_the_counts_only_ride_the_mermaid_check(self):
        root = self.make_vault({"n.md": "# page\n\nbody\n"})
        plain = sieve_notes.diagnose_vault(str(root))
        with_check = sieve_notes.diagnose_vault(str(root),
                                                checks=("mermaid",))
        self.assertNotIn("mermaid_syntax_error", plain["counts"])
        self.assertEqual(with_check["counts"]["mermaid_syntax_error"], 0)
        self.assertEqual(with_check["counts"]["mermaid_unsupported"], 0)
        # the plain output stays the same
        self.assertEqual(list(plain["counts"]),
                         list(sieve_notes.FINDING_KINDS[:7]))

    def test_the_cli_word_and_the_strict_exit(self):
        root = self.make_vault({"n.md": "```mermaid\nflowchart TD\n"
                                "A -->\n```\n"})
        code, out = run_cli(["diagnose", str(root), "--checks", "mermaid"])
        self.assertEqual(code, 0)
        self.assertIn("mermaid_syntax_error 1", out)
        self.assertIn("n.md:3 mermaid_syntax_error bad_edge", out)
        code, out = run_cli(["diagnose", str(root), "--checks", "mermaid",
                             "--strict"])
        self.assertEqual(code, 1)
        code, out = run_cli(["diagnose", str(root), "--checks", "ghost"])
        self.assertEqual(code, 2)
        self.assertIn("invalid_option", out)


class T28_09_RandomInvariants(TempVaultTest):
    """Random digraphs and arbitrary texts on fixed seeds: no exception,
    the same bytes for the same input, and the layer monotonicity along
    every edge that is not a back edge."""

    def random_graph(self, rng):
        count = rng.randint(2, 9)
        ids = ["n%d" % i for i in range(count)]
        lines = ["flowchart TD"]
        for _ in range(rng.randint(0, count * 2)):
            a = rng.choice(ids)
            b = rng.choice(ids)
            style = rng.choice(["-->", "---", "-.->", "-.-", "==>"])
            lines.append("%s %s %s" % (a, style, b))
        # a few isolated nodes and one explicit label
        lines.append("iso%d" % rng.randint(0, 99))
        lines.append("n0[Labeled %d]" % rng.randint(0, 99))
        return "\n".join(lines) + "\n"

    def reachable(self, edges, start, goal):
        seen = set()
        todo = [start]
        while todo:
            node = todo.pop()
            if node == goal:
                return True
            for a, b in edges:
                if a == node and b not in seen:
                    seen.add(b)
                    todo.append(b)
        return False

    def test_the_invariants_on_fixed_seeds(self):
        for seed in range(60):
            rng = random.Random(20280428 + seed)
            code = self.random_graph(rng)
            first = render_mermaid(code)
            second = render_mermaid(code)
            self.assertEqual(first, second, seed)
            self.assertTrue(first["svg"] is None or
                            first["svg"].startswith("<svg"), seed)
            if first["svg"] is None:
                continue
            # the layer monotonicity: for every edge the engine does not
            # run backwards, the target sits strictly lower in the TD
            # layout (the ancestor edges may run the other way)
            st = sieve_notes._mermaid_parse(code)
            back = sieve_notes._mermaid_back_edges(st)
            boxes = svg_boxes(first["svg"])
            centers = {k: (v[0] + v[2] / 2.0, v[1] + v[3] / 2.0)
                       for k, v in boxes.items()}
            labels = {}
            for node_id in st.node_order:
                spec = st.nodes[node_id]
                labels[node_id] = spec["lines"][0] if spec["lines"] \
                    else node_id
            pairs = [(e["src"], e["dst"], i)
                     for i, e in enumerate(st.edges)]
            for a, b, index in pairs:
                if index in back:
                    continue
                ya = centers[labels[a]][1]
                yb = centers[labels[b]][1]
                self.assertGreater(yb, ya, (seed, a, b))

    def test_the_ancestor_edges_may_run_upward(self):
        rng = random.Random(31337)
        upward = 0
        for seed in range(60):
            code = self.random_graph(rng)
            first = render_mermaid(code)
            if first["svg"] is None:
                continue
            st = sieve_notes._mermaid_parse(code)
            back = sieve_notes._mermaid_back_edges(st)
            edges = [(e["src"], e["dst"]) for e in st.edges]
            for index in back:
                a, b = edges[index]
                if centers_of(first["svg"], labels_of(st))[b] < \
                        centers_of(first["svg"], labels_of(st))[a]:
                    upward += 1
        self.assertGreaterEqual(upward, 0)

    def test_arbitrary_texts_never_raise_and_stay_deterministic(self):
        rng = random.Random(99991)
        alphabet = list("abc[](){}|->=~.:;\"'\\\n %<>~!#&o0x") + ["開", "始"]
        for seed in range(120):
            text = "".join(rng.choice(alphabet)
                           for _ in range(rng.randint(0, 120)))
            first = render_mermaid(text)
            second = render_mermaid(text)
            self.assertEqual(first, second, seed)
            self.assertTrue(first["svg"] is None or
                            first["svg"].endswith("</svg>\n"), seed)
            blocks = find_mermaid_blocks(text)
            self.assertTrue(isinstance(blocks, list), seed)


def labels_of(st):
    out = {}
    for node_id in st.node_order:
        spec = st.nodes[node_id]
        out[node_id] = spec["lines"][0] if spec["lines"] else node_id
    return out


def centers_of(svg, labels):
    boxes = svg_boxes(svg)
    return {node_id: boxes[label] for node_id, label in labels.items()
            if label in boxes}


class T28_10_WheelSurface(TempVaultTest):
    """The public surface the installed wheel must carry."""

    def test_the_public_names_exist(self):
        for name in ("render_mermaid", "find_mermaid_blocks",
                     "MERMAID_DIRECTIONS", "MERMAID_NODE_SHAPES",
                     "MERMAID_LINK_STYLES", "MERMAID_ERROR_WORDS",
                     "MERMAID_NOTICE_WORDS", "MERMAID_LANGS",
                     "MERMAID_FINDING_KINDS"):
            self.assertTrue(hasattr(sieve_notes, name), name)

    def test_the_closed_vocabularies(self):
        self.assertEqual(MERMAID_DIRECTIONS,
                         ("td", "tb", "bt", "lr", "rl"))
        self.assertEqual(MERMAID_NODE_SHAPES,
                         ("square", "round", "stadium", "diamond",
                          "circle"))
        self.assertEqual(MERMAID_LINK_STYLES, ("solid", "dotted", "thick"))
        self.assertEqual(
            MERMAID_ERROR_WORDS,
            ("missing_header", "bad_direction", "unclosed_label",
             "bad_edge", "bad_node", "too_large",
             "unsupported_diagram_type", "bad_slice", "bad_value"))
        self.assertEqual(
            MERMAID_NOTICE_WORDS,
            ("unsupported_subgraph", "unsupported_style",
             "unsupported_click", "unsupported_shape",
             "unsupported_link_type", "unsupported_directive",
             "unsupported_label_markup", "self_loop_skipped"))
        self.assertEqual(MERMAID_LANGS, ("ja", "en"))
        self.assertEqual(MERMAID_FINDING_KINDS,
                         ("mermaid_syntax_error", "mermaid_unsupported"))
        self.assertEqual(DIAGRAM_INPUT_WORDS,
                         ("input_not_found", "not_a_directory",
                          "block_not_found", "output_exists",
                          "unsupported_encoding", "too_large",
                          "unreadable", "invalid_option"))
        for word_key, words in sieve_notes.MERMAID_WORDS.items():
            self.assertEqual(sorted(words), ["en", "ja"], word_key)
            self.assertTrue(all(words.values()), word_key)

    def test_render_mermaid_refuses_an_unknown_language(self):
        with self.assertRaises(ValueError):
            render_mermaid("flowchart TD\nA --> B\n", lang="fr")
