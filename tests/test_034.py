"""Tests for Sieve Notes 0.49.0: the ` ```mermaid ` fence draws the
sequence diagrams, the mind maps and the timelines as deterministic
inline SVGs (the participant boxes and the lifelines, the indentation
tree from the root on the left, one column per period), the equation
environments of the align family ride the forms the table environments
carry, the `diagram` command answers the new counts, the exports carry
the three figures, and `diagnose --checks mermaid` observes the new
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
from pathlib import Path

import sieve_notes
from sieve_notes import (
    MATH_EQUATION_ENVS,
    MATH_REFUSED_ENVS,
    MERMAID_DIAGRAM_TYPE_WORDS,
    MINDMAP_ERROR_WORDS,
    MINDMAP_LIMIT_DEPTH,
    MINDMAP_LIMIT_NODES,
    MINDMAP_LIMIT_TEXT,
    MINDMAP_NOTICE_WORDS,
    SEQUENCE_ERROR_WORDS,
    SEQUENCE_LIMIT_MESSAGES,
    SEQUENCE_LIMIT_PARTICIPANTS,
    SEQUENCE_LIMIT_TEXT,
    SEQUENCE_NOTICE_WORDS,
    TIMELINE_ERROR_WORDS,
    TIMELINE_LIMIT_EVENTS,
    TIMELINE_LIMIT_PERIODS,
    TIMELINE_LIMIT_SECTIONS,
    TIMELINE_LIMIT_TEXT,
    TIMELINE_NOTICE_WORDS,
    latex_to_mathml,
    latex_to_unicode,
    render_mermaid,
)


def _find_repo_root():
    """The root that carries `tests/fixtures` (the repository in the
    checkout, the copied tree of the wheel feature check)."""
    here = Path(__file__).resolve().parent
    for cand in (here, *here.parents):
        if (cand / "tests" / "fixtures" / "mermaid_034.json").is_file():
            return cand
    return here


REPO = _find_repo_root()
FIXTURE_034 = json.loads(
    (REPO / "tests" / "fixtures" / "mermaid_034.json")
    .read_text(encoding="utf-8"))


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
        root = Path(tempfile.mkdtemp(prefix="nt034-"))
        return make_vault(root, files)


SEQUENCE_DESIGN = FIXTURE_034["sequence_design"]["code"]
MINDMAP_DESIGN = FIXTURE_034["mindmap_design"]["code"]
TIMELINE_DESIGN = FIXTURE_034["timeline_design"]["code"]


def strip_annotation(mathml):
    """The MathML element without the annotation (the annotation keeps
    the input text, so the environment forms compare without it)."""
    return mathml.split("<annotation encoding")[0]


class T34_01_SequenceNotation(TempVaultTest):
    """The closed sequence subset: the participants, the messages, the
    marks and the closed words."""

    def test_the_participant_forms(self):
        r = render_mermaid("sequenceDiagram\n"
                           "participant U as 利用者\n"
                           "actor S\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["participants"], 2)
        svg = r["svg"]
        self.assertIn(">利用者<", svg)
        self.assertIn(">S<", svg)
        # the actor rides the same box with its own class
        self.assertIn('<g class="node actor">', svg)
        self.assertEqual(svg.count('<g class="node">'), 1)
        # a message before any definition registers in the order it
        # appears (the display name stays the id)
        r = render_mermaid("sequenceDiagram\nB->>A: hi\n")
        self.assertEqual(r["participants"], 2)
        self.assertEqual(r["messages"], 1)
        svg = r["svg"]
        self.assertIn(">A<", svg)
        self.assertIn(">B<", svg)
        # the first lifeline rides the first registered participant
        self.assertIn('<line class="lifeline" x1="', svg)

    def test_the_message_forms(self):
        r = render_mermaid(SEQUENCE_DESIGN)
        svg = r["svg"]
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["messages"], 2)
        # the solid arrow carries the head, the dotted one the dashes
        self.assertIn('d="M45.0 92.0 L165.0 92.0" fill="none" '
                      'stroke="currentColor" marker-end="url(#arrow)"/>',
                      svg)
        self.assertIn('d="M165.0 132.0 L45.0 132.0" fill="none" '
                      'stroke="currentColor" stroke-dasharray="6 4" '
                      'marker-end="url(#arrow)"/>', svg)
        r = render_mermaid("sequenceDiagram\nA->B: 実線\nA-->B: 点線\n")
        svg = r["svg"]
        self.assertEqual(r["messages"], 2)
        self.assertEqual(svg.count("marker-end"), 0)
        self.assertEqual(svg.count('stroke-dasharray="6 4"'), 3)

    def test_the_empty_text_and_the_spaces(self):
        r = render_mermaid("sequenceDiagram\nA->>B:\nA ->> B : 後の空白\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["messages"], 2)
        # the empty text draws no label, the written one rides
        self.assertEqual(r["svg"].count("edge-label"), 1)
        self.assertIn(">後の空白<", r["svg"])
        # the form without the colon rides the empty text too
        r = render_mermaid("sequenceDiagram\nA->>B\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["messages"], 1)
        self.assertNotIn("edge-label", r["svg"])

    def test_the_marks_and_the_arrows_outside_the_four(self):
        r = render_mermaid("sequenceDiagram\nA->>+B: 開く\nA->>-B: 閉じる\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_directive", 2),
                          ("unsupported_directive", 3)])
        self.assertEqual(r["messages"], 2)
        for line in ("A-xB: x", "A-)B: x", "A--xB: x", "A--)B: x",
                     "A<<->>B: x"):
            r = render_mermaid("sequenceDiagram\n%s\n" % line)
            self.assertEqual(r["errors"], [], line)
            self.assertEqual([(n["kind"], n["line"])
                              for n in r["notices"]],
                             [("unsupported_arrow", 2)], line)
            self.assertEqual(r["messages"], 1, line)
            # the outside arrow draws as the solid arrowhead form
            self.assertIn("marker-end", r["svg"], line)

    def test_the_self_loop_skips_the_line(self):
        r = render_mermaid("sequenceDiagram\nA->>A: 自分\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("self_loop_skipped", 2)])
        self.assertEqual(r["messages"], 0)
        self.assertEqual(r["participants"], 1)

    def test_the_blocks_and_the_directives_ride_out(self):
        code = ("sequenceDiagram\n"
                "loop 毎回\n"
                "U->>S: 要求\n"
                "end\n"
                "alt 場合\n"
                "S-->>U: 応答\n"
                "else ほか\n"
                "opt 時に\n"
                "par 並行\n"
                "and 両方\n"
                "critical 不可欠\n"
                "option どれか\n"
                "break 中断\n"
                "rect 帯\n"
                "box 箱\n"
                "S->>S: 自己\n"
                "end\n")
        r = render_mermaid(code)
        self.assertEqual(r["errors"], [])
        kinds = [(n["kind"], n["line"]) for n in r["notices"]]
        self.assertEqual(kinds,
                         [("unsupported_subgraph", 2),
                          ("unsupported_subgraph", 4),
                          ("unsupported_subgraph", 5),
                          ("unsupported_subgraph", 7),
                          ("unsupported_subgraph", 8),
                          ("unsupported_subgraph", 9),
                          ("unsupported_subgraph", 10),
                          ("unsupported_subgraph", 11),
                          ("unsupported_subgraph", 12),
                          ("unsupported_subgraph", 13),
                          ("unsupported_subgraph", 14),
                          ("unsupported_subgraph", 15),
                          ("self_loop_skipped", 16),
                          ("unsupported_subgraph", 17)])
        self.assertEqual(r["messages"], 2)
        r = render_mermaid("sequenceDiagram\nautonumber\n"
                           "activate A\nA->>B: x\ndestroy B\n"
                           "Note over A: 印\n%%{ init }%%\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_directive", 2),
                          ("unsupported_directive", 3),
                          ("unsupported_directive", 5),
                          ("unsupported_directive", 6),
                          ("unsupported_directive", 7)])
        self.assertEqual(r["messages"], 1)
        r = render_mermaid("sequenceDiagram\nclassDef c fill:#fff\n"
                           "class A c\nstyle A fill:#fff\n")
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_style", 2),
                          ("unsupported_style", 3),
                          ("unsupported_style", 4)])

    def test_the_errors_stop_the_render(self):
        for code, word, line in (
                ("U->>S: x\n", "missing_header", 1),
                ("sequenceDiagram\nU=>>S: x\n", "bad_message", 2),
                ("sequenceDiagram\nparticipant\n", "bad_participant", 2),
                ("sequenceDiagram\nparticipant U as \n",
                 "bad_participant", 2),
                ("sequenceDiagram\nU->>: x\n", "bad_message", 2)):
            r = render_mermaid(code)
            self.assertEqual(r["svg"], None, code)
            self.assertEqual(r["errors"][0]["word"], word, code)
            self.assertEqual(r["errors"][0]["line"], line, code)

    def test_the_limits(self):
        r = render_mermaid("sequenceDiagram\nA->>B: %s\n" % ("x" * 201))
        self.assertEqual(r["errors"][0]["word"], "too_large")
        r = render_mermaid("sequenceDiagram\n"
                           + "".join("P%d->>Q%d: x\n" % (i, i)
                                     for i in range(21)))
        self.assertEqual(r["errors"][0]["word"], "too_large")
        chain = "".join("p%d->>p%d: x\n" % (i, i + 1)
                        for i in range(SEQUENCE_LIMIT_PARTICIPANTS - 1))
        r = render_mermaid("sequenceDiagram\n" + chain)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["participants"], SEQUENCE_LIMIT_PARTICIPANTS)
        r = render_mermaid("sequenceDiagram\n"
                           + "".join("A->>B: x%d\n" % i
                                     for i in range(SEQUENCE_LIMIT_MESSAGES
                                                    + 1)))
        self.assertEqual(r["errors"][0]["word"], "too_large")
        self.assertEqual(r["messages"], SEQUENCE_LIMIT_MESSAGES)

    def test_the_title_rides_the_top(self):
        r = render_mermaid("sequenceDiagram\ntitle 注文\nA->>B: 文\n")
        svg = r["svg"]
        self.assertIn('class="diagram-title"', svg)
        self.assertIn("y=\"31.0\"", svg)
        # the boxes ride 36 lower and the first message follows
        self.assertIn('<rect x="', svg)
        self.assertEqual(
            re.search(r'<rect x="[0-9.]+" y="([0-9.]+)"', svg).group(1),
            "44.0")
        self.assertEqual(
            re.search(r'class="edge" d="M[0-9.]+ ([0-9.]+)', svg).group(1),
            "128.0")


class T34_02_SequenceDesignValues(TempVaultTest):
    """The fixture pins the exact bytes; the geometry rides the design
    values (the boxes 74 and 88 wide, the lifelines 45 and 165, the
    first message at 92)."""

    def test_the_fixture_stays_byte_identical(self):
        for name, case in FIXTURE_034.items():
            with self.subTest(name=name):
                result = render_mermaid(case["code"])
                self.assertEqual(result["svg"], case["svg"])
                self.assertEqual(result["errors"], case["errors"])
                self.assertEqual(result["notices"], case["notices"])
                for key in ("participants", "messages", "nodes", "depth",
                            "sections", "periods", "events"):
                    if key in case:
                        self.assertEqual(result[key], case[key])

    def test_the_geometry_of_the_design_example(self):
        r = render_mermaid(SEQUENCE_DESIGN)
        svg = r["svg"]
        self.assertEqual(r["participants"], 2)
        self.assertEqual(r["messages"], 2)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["notices"], [])
        self.assertIn('viewBox="0.0 0.0 217.0 172.0"', svg)
        self.assertIn('<line class="lifeline" x1="45.0" y1="52.0" '
                      'x2="45.0" y2="164.0"', svg)
        self.assertIn('<line class="lifeline" x1="165.0" y1="52.0" '
                      'x2="165.0" y2="164.0"', svg)
        self.assertIn('width="74.0"', svg)
        self.assertIn('width="88.0"', svg)
        # the labels ride 8 above the lines, on the middle of them
        self.assertIn('class="edge-label" x="105.0" y="84.0"', svg)
        self.assertIn('class="edge-label" x="105.0" y="124.0"', svg)
        self.assertIn('aria-label="シーケンス図"', svg)

    def test_the_widen_rule_grows_the_rightmost_gap(self):
        case = FIXTURE_034["sequence_widen"]
        r = render_mermaid(case["code"])
        svg = r["svg"]
        self.assertEqual(r["errors"], [])
        self.assertIn('x1="80.0"', svg)
        self.assertIn('x1="490.0"', svg)
        # the line spans the widened interval and the label fits
        self.assertIn('d="M80.0 92.0 L490.0 92.0"', svg)
        self.assertIn('class="edge-label" x="285.0" y="84.0"', svg)

    def test_two_renders_stay_byte_identical(self):
        self.assertEqual(render_mermaid(SEQUENCE_DESIGN)["svg"],
                         render_mermaid(SEQUENCE_DESIGN)["svg"])

    def test_the_english_aria_word(self):
        r = render_mermaid(SEQUENCE_DESIGN, lang="en")
        self.assertIn('aria-label="Sequence diagram"', r["svg"])
        r = render_mermaid("sequenceDiagram\ntitle 注文\nA->>B: 文\n",
                           lang="en")
        self.assertIn('aria-label="Sequence diagram 注文"', r["svg"])


class T34_03_MindmapNotation(TempVaultTest):
    """The closed mind map subset: the indentation tree, the shapes,
    the style markers and the closed words."""

    def test_the_shapes_lose_the_brackets(self):
        r = render_mermaid(FIXTURE_034["mindmap_shapes"]["code"])
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["nodes"], 7)
        self.assertEqual(r["depth"], 2)
        kinds = [(n["kind"], n["line"]) for n in r["notices"]]
        self.assertEqual(kinds, [("unsupported_shape", 4),
                                 ("unsupported_shape", 5),
                                 ("unsupported_shape", 6),
                                 ("unsupported_shape", 7),
                                 ("unsupported_shape", 8)])
        svg = r["svg"]
        for text in (">角<", ">丸<", ">円<", ">六<", ">爆<", ">波<"):
            self.assertIn(text, svg)
        self.assertNotIn("角]", svg)
        self.assertNotIn("((円))", svg)

    def test_the_style_markers_ride_out(self):
        r = render_mermaid("mindmap\n  根:::cls\n    子::icon(fa book)\n"
                           "    孫:::other\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_style", 2),
                          ("unsupported_style", 3),
                          ("unsupported_style", 4)])
        self.assertEqual(r["nodes"], 3)
        svg = r["svg"]
        self.assertIn(">根<", svg)
        self.assertIn(">子<", svg)
        self.assertNotIn("cls", svg)

    def test_the_indent_errors(self):
        for code, word, line in (
                ("  A\n", "missing_header", 1),
                ("mindmap\n  A\n  B\n", "multiple_roots", 3),
                ("mindmap\n\ta\n  b\n", "bad_indent", 2),
                ("mindmap\n    a\n        b\n      c\n",
                 "bad_indent", 4),
                ("mindmap\n  a\n  b\n  c\n", "multiple_roots", 3)):
            r = render_mermaid(code)
            self.assertEqual(r["svg"], None, code)
            self.assertEqual(r["errors"][0]["word"], word, code)
            self.assertEqual(r["errors"][0]["line"], line, code)

    def test_the_node_errors(self):
        for code, word, line in (
                ("mindmap\n  a[\n", "bad_node", 2),
                ("mindmap\n  a(子\n", "bad_node", 2),
                ("mindmap\n  a[]\n", "bad_node", 2),
                ("mindmap\n  ()\n", "bad_node", 2)):
            r = render_mermaid(code)
            self.assertEqual(r["svg"], None, code)
            self.assertEqual(r["errors"][0]["word"], word, code)
            self.assertEqual(r["errors"][0]["line"], line, code)

    def test_the_limits(self):
        r = render_mermaid("mindmap\n  root\n"
                           + "".join("    a%d\n" % i
                                     for i in range(MINDMAP_LIMIT_NODES)))
        self.assertEqual(r["errors"][0]["word"], "too_large")
        deep = "mindmap\n  a\n"
        deep += "".join(" " * (4 + 2 * i) + "b%d\n" % i
                        for i in range(MINDMAP_LIMIT_DEPTH))
        r = render_mermaid(deep)
        self.assertEqual(r["errors"][0]["word"], "too_large")
        r = render_mermaid("mindmap\n  %s\n" % ("y" * (MINDMAP_LIMIT_TEXT
                                                     + 1)))
        self.assertEqual(r["errors"][0]["word"], "too_large")


class T34_04_MindmapDesignValues(TempVaultTest):
    """The fixture pins the bytes; the tree rides the design values
    (the columns 8, 124 and 240, the leaf rows 60 apart, the parents at
    the mean of their children)."""

    def test_the_geometry_of_the_design_example(self):
        r = render_mermaid(MINDMAP_DESIGN)
        svg = r["svg"]
        self.assertEqual(r["nodes"], 5)
        self.assertEqual(r["depth"], 3)
        self.assertEqual(r["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_shape", 2)])
        self.assertIn('viewBox="0.0 0.0 308.0 180.0"', svg)
        # the root rides its own class with the wider stroke
        self.assertEqual(svg.count('class="node mindmap-root"'), 1)
        self.assertIn('<rect x="8.0" y="83.0" width="60.0" '
                      'height="44.0" rx="8" fill="none" '
                      'stroke="currentColor" stroke-width="2"/>', svg)
        self.assertIn('<rect x="124.0" y="38.0" width="60.0"', svg)
        self.assertIn('<rect x="240.0" y="8.0" width="60.0"', svg)
        self.assertIn('<rect x="240.0" y="68.0" width="56.0"', svg)
        self.assertIn('<rect x="124.0" y="128.0" width="60.0"', svg)
        # the edges bend 28 right of the parent box
        self.assertIn('d="M68.0 105.0 L96.0 105.0 L96.0 60.0 '
                      'L124.0 60.0"', svg)
        self.assertEqual(svg.count('<path class="edge"'), 4)
        self.assertNotIn("marker", svg)
        self.assertIn('aria-label="マインドマップ"', svg)


class T34_05_TimelineNotation(TempVaultTest):
    """The closed timeline subset: the periods, the events, the
    sections and the closed words."""

    def test_the_line_forms(self):
        r = render_mermaid("timeline\n"
                           "title 沿革\n"
                           "section 第一\n"
                           "2026 : 設計 : 試作\n"
                           ": 追加\n"
                           "2027 : 公開\n"
                           "%% メモ\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["periods"], 2)
        self.assertEqual(r["events"], 4)
        self.assertEqual(r["sections"], 1)
        svg = r["svg"]
        self.assertIn(">追加<", svg)
        self.assertIn('class="diagram-title"', svg)
        self.assertIn(">第一<", svg)
        self.assertEqual(svg.count('class="timeline-section"'), 2)

    def test_the_errors(self):
        for code, word in (
                ("timeline\n: 設計\n", "bad_period"),
                ("timeline\n2026 設計\n", "bad_period"),
                ("timeline\n2026 :\n", "bad_event"),
                ("timeline\n2026 : a : \n", "bad_event"),
                ("timeline\nsection\n", "bad_section")):
            r = render_mermaid(code)
            self.assertEqual(r["svg"], None, code)
            self.assertEqual(r["errors"][0]["word"], word, code)

    def test_the_limits(self):
        r = render_mermaid("timeline\n"
                           + "".join("%d : イベント\n" % i
                                     for i in range(TIMELINE_LIMIT_PERIODS
                                                    + 1)))
        self.assertEqual(r["errors"][0]["word"], "too_large")
        events = " : ".join("a%d" % i
                            for i in range(TIMELINE_LIMIT_EVENTS + 1))
        r = render_mermaid("timeline\n2026 : %s\n" % events)
        self.assertEqual(r["errors"][0]["word"], "too_large")
        r = render_mermaid("timeline\n"
                           + "".join("section S%d\n2026 : a\n" % i
                                     for i in range(TIMELINE_LIMIT_SECTIONS
                                                    + 1)))
        self.assertEqual(r["errors"][0]["word"], "too_large")
        r = render_mermaid("timeline\n%s : a\n" % ("y" * (TIMELINE_LIMIT_TEXT
                                                          + 1)))
        self.assertEqual(r["errors"][0]["word"], "too_large")

    def test_the_directives_and_the_styles(self):
        r = render_mermaid("timeline\n%%{ init }%%\nclassDef c x\n"
                           "2026 : a\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_directive", 2),
                          ("unsupported_style", 3)])
        self.assertEqual(r["periods"], 1)


class T34_06_TimelineDesignValues(TempVaultTest):
    """The fixture pins the bytes; the columns ride the design values
    (the column 64 wide, the boxes at 44 and the events at 104 and
    164, the canvas 160 by 216)."""

    def test_the_geometry_of_the_design_example(self):
        r = render_mermaid(TIMELINE_DESIGN)
        svg = r["svg"]
        self.assertEqual(r["periods"], 2)
        self.assertEqual(r["events"], 3)
        self.assertEqual(r["sections"], 0)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["notices"], [])
        self.assertIn('viewBox="0.0 0.0 160.0 216.0"', svg)
        self.assertIn('<line class="timeline-axis" x1="8.0" y1="66.0" '
                      'x2="152.0" y2="66.0" stroke="currentColor"/>', svg)
        self.assertIn('<rect x="8.0" y="44.0" width="64.0" '
                      'height="44.0"', svg)
        self.assertIn('<rect x="88.0" y="44.0" width="64.0"', svg)
        self.assertIn('<rect x="8.0" y="104.0" width="64.0"', svg)
        self.assertIn('<rect x="88.0" y="104.0" width="64.0"', svg)
        self.assertIn('<rect x="88.0" y="164.0" width="64.0"', svg)
        # the axis rides behind the period boxes (the line draws first)
        self.assertLess(svg.index("timeline-axis"),
                        svg.index('<g class="node">'))
        self.assertNotIn("marker", svg)
        self.assertIn('aria-label="年表 沿革"', svg)
        self.assertEqual(render_mermaid(TIMELINE_DESIGN)["svg"], svg)


class T34_07_DiagramCommand(TempVaultTest):
    """The `diagram` command answers the new counts and keeps the exit
    codes."""

    def note_file(self):
        root = Path(tempfile.mkdtemp(prefix="nt034-"))
        p = root / "n.md"
        p.write_bytes(
            ("# n\n\n```mermaid\n" + SEQUENCE_DESIGN + "```\n\n"
             "```mermaid\n" + MINDMAP_DESIGN + "```\n\n"
             "```mermaid\n" + TIMELINE_DESIGN + "```\n")
            .encode("utf-8"))
        return p

    def test_the_json_counts_of_the_three_subsets(self):
        p = self.note_file()
        code, text = run_cli(["diagram", str(p), "--block", "1",
                              "--json"])
        self.assertEqual(code, 0)
        data = json.loads(text)
        self.assertEqual(data["ok"], True)
        self.assertEqual(data["participants"], 2)
        self.assertEqual(data["messages"], 2)
        code, text = run_cli(["diagram", str(p), "--block", "2",
                              "--json"])
        self.assertEqual(code, 1)
        data = json.loads(text)
        self.assertEqual(data["ok"], False)
        self.assertEqual(data["nodes"], 5)
        self.assertEqual(data["depth"], 3)
        self.assertEqual(data["notices"], 1)
        code, text = run_cli(["diagram", str(p), "--block", "3",
                              "--json"])
        self.assertEqual(code, 0)
        data = json.loads(text)
        self.assertEqual(data["periods"], 2)
        self.assertEqual(data["events"], 3)
        self.assertEqual(data["sections"], 0)

    def test_the_exit_codes_and_the_svg_output(self):
        p = self.note_file()
        code, text = run_cli(["diagram", str(p), "--block", "1"])
        self.assertEqual(code, 0)
        self.assertTrue(text.startswith("<svg"))
        # a notice rides exit code 1 with the drawn SVG
        code, text = run_cli(["diagram", str(p), "--block", "2"])
        self.assertEqual(code, 1)
        self.assertTrue(text.startswith("<svg"))
        self.assertIn("notice unsupported_shape line 2", text)
        # an error draws nothing and rides exit code 1
        bad = Path(tempfile.mkdtemp(prefix="nt034-")) / "bad.md"
        bad.write_bytes(b"```mermaid\nsequenceDiagram\nU=>>S: x\n```\n")
        code, text = run_cli(["diagram", str(bad)])
        self.assertEqual(code, 1)
        self.assertIn("error bad_message line 2", text)
        self.assertNotIn("<svg", text)

    def test_the_out_file_and_the_existing_path(self):
        p = self.note_file()
        out = Path(tempfile.mkdtemp(prefix="nt034-")) / "a.svg"
        code, text = run_cli(["diagram", str(p), "--block", "1",
                              "-o", str(out), "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(text)["participants"], 2)
        self.assertEqual(out.read_bytes(),
                         render_mermaid(SEQUENCE_DESIGN)["svg"]
                         .encode("utf-8"))
        code, text = run_cli(["diagram", str(p), "--block", "1",
                              "-o", str(out)])
        self.assertEqual(code, 2)
        self.assertIn("output_exists", text)


class T34_08_ExportsAndRegression(TempVaultTest):
    """The exports carry the three figures; the fences stay without the
    flag; the book passes the EPUB validation."""

    def note_file(self):
        root = Path(tempfile.mkdtemp(prefix="nt034-"))
        (root / "a.md").write_bytes(
            ("# plan\n\n```mermaid\n" + SEQUENCE_DESIGN + "```\n\n"
             "```mermaid\n" + MINDMAP_DESIGN + "```\n\n"
             "```mermaid\n" + TIMELINE_DESIGN + "```\n")
            .encode("utf-8"))
        return root

    def test_the_three_figures_export(self):
        root = self.note_file()
        with tempfile.TemporaryDirectory() as td:
            data = sieve_notes.export_html(str(root), "a.md", td,
                                           diagrams=True)
            self.assertEqual(data.get("error"), None)
            page = (Path(td) / "a.html").read_text(encoding="utf-8")
            self.assertEqual(page.count('<figure class="diagram">'), 3)
            self.assertEqual(page.count("<svg"), 3)
            self.assertIn("lifeline", page)
            self.assertIn("mindmap-root", page)
            self.assertIn("timeline-axis", page)
            # only the sequence diagram carries the marker, so the
            # page keeps one numbered id (its two arrows reference it)
            self.assertEqual(re.findall(r'id="(arrow[^"]*)"', page),
                             ["arrow-1"])
            self.assertEqual(page.count("url(#arrow-"), 2)

    def test_without_the_flag_the_fences_stay(self):
        root = self.note_file()
        with tempfile.TemporaryDirectory() as td1, \
                tempfile.TemporaryDirectory() as td2:
            sieve_notes.export_html(str(root), "a.md", td1)
            sieve_notes.export_html(str(root), "a.md", td2)
            self.assertEqual((Path(td1) / "a.html").read_bytes(),
                             (Path(td2) / "a.html").read_bytes())
            page = (Path(td1) / "a.html").read_text(encoding="utf-8")
            self.assertNotIn('<figure class="diagram">', page)
            self.assertEqual(page.count("language-mermaid"), 3)

    def test_an_error_block_stays_the_code_form_with_the_flag(self):
        root = self.make_vault({
            "b.md": ("# b\n\n```mermaid\nsequenceDiagram\nU=>>S: x\n"
                     "```\n"),
        })
        with tempfile.TemporaryDirectory() as td:
            sieve_notes.export_html(str(root), "b.md", td, diagrams=True)
            page = (Path(td) / "b.html").read_text(encoding="utf-8")
            self.assertIn("language-mermaid", page)
            self.assertNotIn('<figure class="diagram">', page)

    def test_the_book_passes_epubcheck_with_the_new_figures(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        root = self.note_file()
        book = Path(tempfile.mkdtemp(prefix="nt034-epub-")) / "b.epub"
        data = sieve_notes.export_epub(str(root), str(book),
                                       diagrams=True)
        self.assertEqual(data.get("error"), None)
        check = EpubCheck(str(book))
        self.assertTrue(check.valid, check.messages)

    def test_the_diagnose_check_observes_the_new_words(self):
        root = self.make_vault({
            "a.md": ("```mermaid\nsequenceDiagram\nU=>>S: x\n```\n\n"
                     "```mermaid\nmindmap\n  A\n  B\n```\n\n"
                     "```mermaid\nsequenceDiagram\nloop x\nA->>B: y\n"
                     "end\n```\n"),
        })
        data = sieve_notes.diagnose_vault(str(root), checks=("mermaid",))
        rows = [f for f in data["findings"]
                if f["kind"] in ("mermaid_syntax_error",
                                 "mermaid_unsupported")]
        self.assertEqual(rows, [
            {"note": "a.md", "line": 3, "kind": "mermaid_syntax_error",
             "name": "bad_message"},
            {"note": "a.md", "line": 9, "kind": "mermaid_syntax_error",
             "name": "multiple_roots"},
            {"note": "a.md", "line": 14, "kind": "mermaid_unsupported",
             "name": "unsupported_subgraph"},
            {"note": "a.md", "line": 16, "kind": "mermaid_unsupported",
             "name": "unsupported_subgraph"}])
        self.assertEqual(data["counts"]["mermaid_syntax_error"], 2)
        self.assertEqual(data["counts"]["mermaid_unsupported"], 2)

    def test_the_type_words_of_the_new_subsets_leave_the_list(self):
        self.assertNotIn("sequenceDiagram", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("mindmap", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("timeline", MERMAID_DIAGRAM_TYPE_WORDS)
        # 0.36.0: the class diagram draws now, so the type word leaves
        # the list the same way
        self.assertNotIn("classDiagram", MERMAID_DIAGRAM_TYPE_WORDS)
        # 0.42.0: the git history diagram draws now, so the type
        # word leaves the list the same way
        self.assertNotIn("journey", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("quadrantChart", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("gitGraph", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertIn("zenuml", MERMAID_DIAGRAM_TYPE_WORDS)

    def test_the_closed_vocabularies(self):
        self.assertEqual(
            SEQUENCE_ERROR_WORDS,
            ("missing_header", "bad_participant", "bad_message",
             "too_large"))
        self.assertEqual(
            SEQUENCE_NOTICE_WORDS,
            ("unsupported_arrow", "unsupported_subgraph",
             "unsupported_directive", "unsupported_style",
             "self_loop_skipped"))
        self.assertEqual(
            MINDMAP_ERROR_WORDS,
            ("missing_header", "bad_indent", "multiple_roots",
             "bad_node", "too_large"))
        self.assertEqual(
            MINDMAP_NOTICE_WORDS,
            ("unsupported_shape", "unsupported_style",
             "unsupported_directive"))
        self.assertEqual(
            TIMELINE_ERROR_WORDS,
            ("missing_header", "bad_period", "bad_event", "bad_section",
             "too_large", "timeline_none"))
        self.assertEqual(
            TIMELINE_NOTICE_WORDS,
            ("unsupported_directive", "unsupported_style"))
        self.assertEqual(SEQUENCE_LIMIT_PARTICIPANTS, 20)
        self.assertEqual(SEQUENCE_LIMIT_MESSAGES, 200)
        self.assertEqual(SEQUENCE_LIMIT_TEXT, 200)
        self.assertEqual(MINDMAP_LIMIT_NODES, 200)
        self.assertEqual(MINDMAP_LIMIT_DEPTH, 8)
        self.assertEqual(MINDMAP_LIMIT_TEXT, 60)
        self.assertEqual(TIMELINE_LIMIT_PERIODS, 50)
        self.assertEqual(TIMELINE_LIMIT_EVENTS, 10)
        self.assertEqual(TIMELINE_LIMIT_SECTIONS, 20)
        self.assertEqual(TIMELINE_LIMIT_TEXT, 60)


class T34_09_MathEnvironments(unittest.TestCase):
    """The equation environments ride the forms the table environments
    carry; the MathML matches the environment it rides (without the
    annotation, which keeps the input as written)."""

    def test_the_align_family_rides_the_aligned_table(self):
        for env in ("align", "align*", "flalign", "flalign*",
                    "eqnarray", "eqnarray*"):
            with self.subTest(env=env):
                new = latex_to_mathml(
                    r"\begin{%s}a&=b\\c&=d\end{%s}" % (env, env))
                ref = latex_to_mathml(r"\begin{aligned}a&=b\\c&=d"
                                      r"\end{aligned}")
                self.assertEqual(new["state"], "rendered", env)
                self.assertEqual(strip_annotation(new["mathml"]),
                                 strip_annotation(ref["mathml"]), env)

    def test_the_multline_and_the_gather_star_ride_the_gather_table(self):
        for env in ("gather*", "multline", "multline*"):
            with self.subTest(env=env):
                new = latex_to_mathml(r"\begin{%s}x\\y\end{%s}"
                                      % (env, env))
                ref = latex_to_mathml(r"\begin{gather}x\\y\end{gather}")
                self.assertEqual(new["state"], "rendered", env)
                self.assertEqual(strip_annotation(new["mathml"]),
                                 strip_annotation(ref["mathml"]), env)

    def test_the_equation_body_rides_as_one_expression(self):
        r = latex_to_mathml(r"\begin{equation}E=mc^2\end{equation}")
        self.assertEqual(r["state"], "rendered")
        self.assertNotIn("mtable", r["mathml"])
        self.assertIn("<mi>E</mi>", r["mathml"])
        r = latex_to_mathml(r"\begin{equation*}a_1\end{equation*}")
        self.assertEqual(r["state"], "rendered")
        self.assertNotIn("mtable", r["mathml"])

    def test_the_matrix_forms(self):
        new = latex_to_mathml(r"\begin{smallmatrix}a&b\\c&d"
                              r"\end{smallmatrix}")
        ref = latex_to_mathml(r"\begin{matrix}a&b\\c&d\end{matrix}")
        self.assertEqual(new["state"], "rendered")
        self.assertEqual(strip_annotation(new["mathml"]),
                         strip_annotation(ref["mathml"]))
        new = latex_to_mathml(r"\begin{Vmatrix}a&b\\c&d\end{Vmatrix}")
        ref = latex_to_mathml(r"\begin{vmatrix}a&b\\c&d\end{vmatrix}")
        self.assertEqual(new["state"], "rendered")
        self.assertEqual(strip_annotation(new["mathml"]),
                         strip_annotation(ref["mathml"]).replace("|",
                                                                 "\u2016"))
        self.assertEqual(new["mathml"].count("\u2016"), 2)

    def test_the_refused_environments_stay_outside(self):
        for env in MATH_REFUSED_ENVS:
            with self.subTest(env=env):
                r = latex_to_mathml("\\begin{%s} a \\end{%s}"
                                    % (env, env))
                self.assertEqual(r["reason"], "unsupported_environment",
                                 env)
                self.assertEqual(r["command"], env, env)
        r = latex_to_mathml(r"\begin{alignat}{2}a&=b\end{alignat}")
        self.assertEqual(r["reason"], "unsupported_environment")
        self.assertEqual(r["command"], "alignat")

    def test_the_closed_env_vocabularies(self):
        self.assertEqual(
            MATH_EQUATION_ENVS,
            ("align", "align*", "flalign", "flalign*", "eqnarray",
             "eqnarray*", "equation", "equation*", "multline",
             "multline*", "gather*", "Vmatrix", "smallmatrix"))
        self.assertEqual(
            MATH_REFUSED_ENVS,
            ("CD", "alignat", "alignat*", "subequations", "displaymath",
             "math"))

    def test_the_unicode_fallback_stays_outside_the_environments(self):
        # the closed unicode subset carries no table form; the
        # environments stay not_converted as they were
        for env in ("align", "equation", "gather*", "Vmatrix",
                    "aligned", "matrix"):
            r = latex_to_unicode("\\begin{%s}a\\end{%s}" % (env, env))
            self.assertEqual(r["state"], "not_converted", env)


class T34_10_PropertyTests(unittest.TestCase):
    """The fixed-seed invariants: no exception, the same bytes, the
    message lines on the lifelines, the parent centers at the mean of
    the children, the boxes inside the canvas."""

    def svg_size(self, svg):
        m = re.search(r'viewBox="0\.0 0\.0 ([0-9.]+) ([0-9.]+)"', svg)
        return float(m.group(1)), float(m.group(2))

    def svg_rects(self, svg, cls):
        out = []
        for m in re.finditer(
                r'<rect x="([0-9.]+)" y="([0-9.]+)" width="([0-9.]+)" '
                r'height="([0-9.]+)"', svg):
            out.append(tuple(float(v) for v in m.groups()))
        return out

    def test_the_random_sequence_diagrams_draw_deterministically(self):
        rng = random.Random(3401)
        for round_no in range(60):
            ids = ["A", "B", "C", "u1", "u2"]
            lines = []
            count = rng.randint(1, 12)
            for _i in range(count):
                a = rng.choice(ids)
                b = rng.choice(ids)
                arrow = rng.choice(("->>", "-->>", "->", "-->"))
                text = rng.choice(("要求", "hi", "x" * rng.randint(1, 20),
                                   ""))
                lines.append("%s%s%s: %s" % (a, arrow, b, text))
            code = "sequenceDiagram\n" + "\n".join(lines) + "\n"
            try:
                r = render_mermaid(code)
            except Exception as exc:  # noqa: BLE001
                self.fail("raised %r on %r" % (exc, code))
            self.assertEqual(r["errors"], [], code)
            self.assertEqual(r["svg"], render_mermaid(code)["svg"],
                             "round %d" % round_no)
            # every message line starts and ends on a lifeline
            svg = r["svg"]
            lifelines = [float(x) for x in
                         re.findall(r'<line class="lifeline" '
                                    r'x1="([0-9.]+)"', svg)]
            for m in re.finditer(r'class="edge" d="M([0-9.]+) '
                                 r'[0-9.]+ L([0-9.]+) [0-9.]+"', svg):
                self.assertIn(float(m.group(1)), lifelines, code)
                self.assertIn(float(m.group(2)), lifelines, code)
            w, h = self.svg_size(svg)
            for x, y, rw, rh in self.svg_rects(svg, "node"):
                self.assertGreaterEqual(x, 7.9)
                self.assertGreaterEqual(y, 7.9)
                self.assertLessEqual(x + rw, w + 0.1)
                self.assertLessEqual(y + rh, h + 0.1)

    def test_the_random_mindmaps_draw_deterministically(self):
        rng = random.Random(3402)
        for round_no in range(60):
            lines = []
            text_words = ("計画", "設計", "画面", "API", "root", "x")
            root_width = rng.randint(0, 3)
            path = [root_width]     # the widths of the open ancestors
            for _i in range(rng.randint(1, 25)):
                shape = rng.choice(("%s", "%s", "id[%s]", "id(%s)",
                                    "id((%s))", "id{{%s}}", "id))%s((",
                                    "id)%s("))
                cur = path[-1]
                if _i == 0:
                    new = root_width
                else:
                    step = rng.choice((0, 1, 1, 2, -1, -2))
                    new = cur + step
                    if new == root_width:
                        # a second line of the root width would ride
                        # one root too many
                        new = cur + 1
                    elif new < cur:
                        # a shallower line rides the width of one of
                        # the ancestors above the root (with none
                        # open, the only way is one deeper)
                        lower = path[1:-1]
                        if lower:
                            new = rng.choice(lower)
                        else:
                            new = cur + 1
                    # the same width stays a sibling, the deeper one a
                    # child
                if new > cur:
                    path.append(new)
                elif new < cur:
                    path = path[:path.index(new) + 1]
                lines.append(" " * new
                             + shape % rng.choice(text_words))
            code = "mindmap\n" + "\n".join(lines) + "\n"
            try:
                r = render_mermaid(code)
            except Exception as exc:  # noqa: BLE001
                self.fail("raised %r on %r" % (exc, code))
            if r["errors"]:
                self.assertEqual(r["errors"][0]["word"], "too_large",
                                 code)
                continue
            self.assertEqual(r["svg"], render_mermaid(code)["svg"],
                             "round %d" % round_no)
            svg = r["svg"]
            w, h = self.svg_size(svg)
            rects = self.svg_rects(svg, "node")
            self.assertEqual(len(rects), r["nodes"], code)
            # the boxes stay inside the canvas and do not overlap
            for x, y, rw, rh in rects:
                self.assertGreaterEqual(x, 7.9)
                self.assertGreaterEqual(y, 7.9)
                self.assertLessEqual(x + rw, w + 0.1)
                self.assertLessEqual(y + rh, h + 0.1)
            for i, (x1, y1, w1, h1) in enumerate(rects):
                for x2, y2, w2, h2 in rects[i + 1:]:
                    overlap = (x1 < x2 + w2 and x2 < x1 + w1 and
                               y1 < y2 + h2 and y2 < y1 + h1)
                    self.assertFalse(overlap, code)

    def test_the_random_timelines_draw_deterministically(self):
        rng = random.Random(3403)
        for round_no in range(60):
            lines = []
            if rng.random() < 0.5:
                lines.append("title 沿革 %d" % round_no)
            for _i in range(rng.randint(1, 15)):
                if rng.random() < 0.3:
                    lines.append("section 時代%d" % rng.randint(0, 2))
                year = rng.randint(1900, 2100)
                events = rng.randint(1, 4)
                lines.append("%d : %s" %
                             (year, " : ".join("出来事%d" % rng.randint(0, 9)
                                               for _e in range(events))))
            code = "timeline\n" + "\n".join(lines) + "\n"
            try:
                r = render_mermaid(code)
            except Exception as exc:  # noqa: BLE001
                self.fail("raised %r on %r" % (exc, code))
            self.assertEqual(r["errors"], [], code)
            self.assertEqual(r["svg"], render_mermaid(code)["svg"],
                             "round %d" % round_no)
            svg = r["svg"]
            w, h = self.svg_size(svg)
            rects = self.svg_rects(svg, "node")
            self.assertEqual(len(rects), r["periods"] + r["events"], code)
            for x, y, rw, rh in rects:
                self.assertGreaterEqual(x, 7.9)
                self.assertGreaterEqual(y, 7.9)
                self.assertLessEqual(x + rw, w + 0.1)
                self.assertLessEqual(y + rh, h + 0.1)

    def test_the_parent_centers_ride_the_mean_of_the_children(self):
        code = ("mindmap\n  根\n    子1\n      孫1\n      孫2\n"
                "    子2\n")
        r = render_mermaid(code)
        svg = r["svg"]
        rects = self.svg_rects(svg, "node")
        # the document order of the boxes follows the nodes
        ys = [y + 22.0 for _x, y, _w, _h in rects]
        # 子1 rides the mean of its two children, the root the mean of
        # 子1 and 子2
        self.assertEqual(ys[1], (ys[2] + ys[3]) / 2.0)
        self.assertEqual(ys[0], (ys[1] + ys[4]) / 2.0)


class T34_11_Surface(unittest.TestCase):
    """The bundled self-check and the version ride the new subsets."""

    def test_the_self_check_runs(self):
        code, text = run_cli(["--self-check"])
        self.assertEqual(code, 0, text)
        self.assertEqual(text, "self-check ok\n")

    def test_the_version_rides_the_new_release(self):
        self.assertEqual(sieve_notes.__version__, "0.49.0")
        code, text = run_cli(["--version"])
        self.assertEqual(code, 0)
        self.assertIn("0.49.0", text)


if __name__ == "__main__":
    unittest.main()
