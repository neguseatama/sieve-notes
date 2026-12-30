"""Tests for Sieve Notes 0.39.0: the ```mermaid fence draws the user
journeys (`journey`) and the quadrant charts (`quadrantChart`) through
the same engine as the other subsets: the journey carries the section
bands with the task faces of five fixed kinds (the score picks the
color and the mouth), the person dots with the first-seen colors and
the legend under the figure, the quadrant chart carries the square
frame with the fixed side, the two axes with their end names outside,
the corner names and the points of the one blue, and the closed error
and notice words (the errors ride the exit code 2 of the `diagram`
command; the unsupported lines ride out with a notice while the rest
draws).

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - No test reads the clock or the calendar.
"""
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

import sieve_notes
from sieve_notes import (
    CHART_COLORS,
    JOURNEY_ERROR_WORDS,
    JOURNEY_LIMIT_ACTORS,
    JOURNEY_LIMIT_TASKS,
    JOURNEY_LIMIT_TEXT,
    JOURNEY_NOTICE_WORDS,
    JOURNEY_SCORE_COLORS,
    JOURNEY_UNSUPPORTED_HEADS,
    MERMAID_DIAGRAM_TYPE_WORDS,
    MERMAID_LIMIT_TEXT,
    QUADRANT_ERROR_WORDS,
    QUADRANT_LIMIT_POINTS,
    QUADRANT_LIMIT_TEXT,
    QUADRANT_NOTICE_WORDS,
    QUADRANT_POINT_COLOR,
    QUADRANT_SIZE,
    QUADRANT_UNSUPPORTED_HEADS,
    diagnose_vault,
    export_epub,
    export_html,
    export_vault,
    render_chart,
    render_mermaid,
)


def _find_repo_root():
    """The root that carries `tests/fixtures` (the repository in the
    checkout, the copied tree of the wheel feature check)."""
    here = Path(__file__).resolve().parent
    for cand in (here, *here.parents):
        if (cand / "tests" / "fixtures" / "diagrams_039.json").is_file():
            return cand
    return here


REPO = _find_repo_root()
FIXTURE_039 = json.loads(
    (REPO / "tests" / "fixtures" / "diagrams_039.json")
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
        root = Path(tempfile.mkdtemp(prefix="nt039-"))
        return make_vault(root, files)


JOURNEY = FIXTURE_039["journey"]["code"]
JOURNEY_SVG = FIXTURE_039["journey"]["svg"]
QUADRANT = FIXTURE_039["quadrant"]["code"]
QUADRANT_SVG = FIXTURE_039["quadrant"]["svg"]
GANTT = FIXTURE_039["gantt"]["code"]
GANTT_SVG = FIXTURE_039["gantt"]["svg"]
ER = FIXTURE_039["er"]["code"]
ER_SVG = FIXTURE_039["er"]["svg"]
BAR = FIXTURE_039["chart_bar"]["code"]
BAR_SVG = FIXTURE_039["chart_bar"]["svg"]
LINE = FIXTURE_039["chart_line"]["code"]
LINE_SVG = FIXTURE_039["chart_line"]["svg"]
PAGE_NOTE = FIXTURE_039["html_page"]["note"]
PAGE_HTML = FIXTURE_039["html_page"]["page"]


class T39_01_JourneyNotation(unittest.TestCase):
    """The closed journey subset: the forms, the words and the errors."""

    def test_the_design_values(self):
        r = render_mermaid(JOURNEY)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["notices"], [])
        self.assertEqual(r["sections"], 2)
        self.assertEqual(r["tasks"], 3)
        self.assertEqual(r["actors"], 2)
        svg = r["svg"]
        # the three faces carry the score colors; the score 3 and the
        # score 5 faces differ
        self.assertEqual(svg.count('class="journey-face"'), 3)
        self.assertIn('cy="120.0" r="20.0" fill="#F0E442"', svg)
        self.assertIn('cy="120.0" r="20.0" fill="#009E73"', svg)
        self.assertIn('cy="244.0" r="20.0" fill="#E69F00"', svg)
        # the person dots ride 4 (1 + 2 + 1) and the legend 2
        self.assertEqual(svg.count('class="journey-person"'), 4)
        self.assertEqual(svg.count('class="journey-legend-dot"'), 2)
        self.assertIn(">私</text>", svg)
        self.assertIn(">猫</text>", svg)
        # the people colors ride the first-seen order
        self.assertEqual(svg.count('fill="#0072B2"'), 4)
        self.assertEqual(svg.count('fill="#E69F00"'), 3)

    def test_the_task_forms(self):
        # the score alone carries no person
        r = render_mermaid("journey\n起きる: 3\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["tasks"], 1)
        self.assertEqual(r["actors"], 0)
        self.assertNotIn('class="journey-person"', r["svg"])
        self.assertNotIn("journey-legend-dot", r["svg"])
        # two people ride two dots of the two colors
        r = render_mermaid("journey\n食べる: 5: 私, 猫\n")
        self.assertEqual(r["actors"], 2)
        svg = r["svg"]
        self.assertIn('fill="#0072B2"', svg)
        self.assertIn('fill="#E69F00"', svg)
        # the same person keeps the color of the first appearance
        r = render_mermaid("journey\n起きる: 3: 私\n食べる: 5: 私, 猫\n")
        svg = r["svg"]
        self.assertEqual(svg.count('fill="#0072B2"'), 3)
        self.assertEqual(svg.count('fill="#E69F00"'), 2)
        # the sections stack and the tasks ride under their band
        r = render_mermaid("journey\nsection 朝\n起きる: 3\n"
                           "section 昼\n働く: 2\n食べる: 5\n")
        self.assertEqual(r["sections"], 2)
        self.assertEqual(r["tasks"], 3)
        svg = r["svg"]
        self.assertEqual(svg.count('class="journey-section"'), 4)
        self.assertEqual(svg.count(">朝</text>"), 1)
        self.assertEqual(svg.count(">昼</text>"), 1)
        # the tasks before the first section ride without a band
        r = render_mermaid("journey\n起きる: 3\nsection 朝\n働く: 2\n")
        self.assertEqual(r["sections"], 1)
        svg = r["svg"]
        self.assertEqual(svg.count('class="journey-section"'), 2)
        # the title rides the aria and the title line
        r = render_mermaid("journey\ntitle 一日\n起きる: 3\n")
        self.assertIn('aria-label="ユーザージャーニー 一日"', r["svg"])
        self.assertIn('class="diagram-title"', r["svg"])
        r = render_mermaid(JOURNEY, lang="en")
        self.assertIn('aria-label="User journey 一日"', r["svg"])
        # the same input never moves
        self.assertEqual(render_mermaid(JOURNEY)["svg"], JOURNEY_SVG)

    def test_the_word_lists_stay_closed(self):
        self.assertEqual(
            JOURNEY_ERROR_WORDS,
            ("missing_header", "unsupported_diagram_type", "journey_none",
             "bad_task", "bad_score", "too_large"))
        self.assertEqual(JOURNEY_NOTICE_WORDS, ("unsupported_syntax",))
        self.assertEqual(
            JOURNEY_SCORE_COLORS,
            ("#D55E00", "#E69F00", "#F0E442", "#56B4E9", "#009E73"))
        # the five colors ride the fixed eight
        self.assertEqual(len(set(JOURNEY_SCORE_COLORS)), 5)
        self.assertEqual(set(JOURNEY_SCORE_COLORS) - set(CHART_COLORS),
                         set())
        self.assertEqual(JOURNEY_UNSUPPORTED_HEADS, ("accTitle",
                                                     "accDescr"))
        self.assertEqual(JOURNEY_LIMIT_TASKS, 200)
        self.assertEqual(JOURNEY_LIMIT_ACTORS, 50)
        self.assertEqual(JOURNEY_LIMIT_TEXT, MERMAID_LIMIT_TEXT)
        self.assertEqual(JOURNEY_LIMIT_TEXT, 200)
        # the type words of the new subsets leave the shared list
        self.assertNotIn("journey", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("quadrantChart", MERMAID_DIAGRAM_TYPE_WORDS)
        # 0.42.0: the git history diagram draws now, so the type
        # word leaves the list the same way
        self.assertNotIn("gitGraph", MERMAID_DIAGRAM_TYPE_WORDS)
        # 0.46.0: the sankey diagrams draw now, so the type word
        # leaves the list the same way
        self.assertNotIn("sankey", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertEqual(len(MERMAID_DIAGRAM_TYPE_WORDS), 7)

    def test_the_errors_stop_the_draw(self):
        for code, word, line in (
                ("journey\n", "journey_none", 1),
                ("%% note\njourney\n", "journey_none", 2),
                ("journey\n働く: 9: 私\n", "bad_score", 2),
                ("journey\n働く: 0: 私\n", "bad_score", 2),
                ("journey\n働く: x: 私\n", "bad_score", 2),
                ("journey\n働く: 3.5: 私\n", "bad_score", 2),
                ("journey\n働く\n", "bad_task", 2),
                ("journey\n働く:\n", "bad_task", 2),
                ("journey\n: 3\n", "bad_task", 2),
                ("journey\n働く: 3: 私, \n", "bad_task", 2),
                ("journey\n働く: 3: 私: 猫\n", "bad_task", 2),
                # a diagram header past the first line reads as a line
                # the task reading cannot carry (the same rule the
                # other subsets ride)
                ("journey\nflowchart LR\nA --> B\n", "bad_task", 2)):
            r = render_mermaid(code)
            self.assertEqual(r["svg"], None, code)
            self.assertEqual(r["errors"][0]["word"], word, code)
            self.assertEqual(r["errors"][0]["line"], line, code)

    def test_the_notices_ride_the_draw(self):
        r = render_mermaid("journey\naccTitle: x\nsection 朝\n"
                           "起きる: 3: 私\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["tasks"], 1)
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_syntax", 2)])
        r = render_mermaid("journey\naccDescr: y\n起きる: 3\n")
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_syntax", 2)])
        r = render_mermaid("journey\n%%{init: {}}%%\n起きる: 3\n")
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_syntax", 2)])
        r = render_mermaid("journey\n%% comment\n起きる: 3\n")
        self.assertEqual(r["notices"], [])
        # the comments never ride the count
        r = render_mermaid("journey\nsection\n起きる: 3\n")
        self.assertEqual(r["sections"], 0)
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_syntax", 2)])
        # the plain comments ride the line numbers of the errors
        r = render_mermaid("journey\n%% note\n起きる: 9\n")
        self.assertEqual(r["errors"][0]["line"], 3)

    def test_the_limits(self):
        code = "journey\n" + "働く: 3\n" * (JOURNEY_LIMIT_TASKS + 1)
        r = render_mermaid(code)
        self.assertEqual(r["errors"][0]["word"], "too_large")
        self.assertEqual(r["errors"][0]["line"],
                         2 + JOURNEY_LIMIT_TASKS)
        code = ("journey\n" + "".join("t%d: 3: p%d\n" % (i, i)
                                      for i in range(JOURNEY_LIMIT_ACTORS
                                                     + 1)))
        r = render_mermaid(code)
        self.assertEqual(r["errors"][0]["word"], "too_large")
        self.assertEqual(r["errors"][0]["line"],
                         2 + JOURNEY_LIMIT_ACTORS)
        code = "journey\n" + "あ" * (JOURNEY_LIMIT_TEXT + 1) + ": 3\n"
        r = render_mermaid(code)
        self.assertEqual(r["errors"][0]["word"], "too_large")
        self.assertEqual(r["errors"][0]["line"], 2)
        # the five mouths stay five fixed kinds
        mouths = set()
        for score in range(1, 6):
            r = render_mermaid("journey\n働く: %d\n" % score)
            self.assertEqual(r["errors"], [])
            mouths.add(re.search(r'class="journey-mouth" d="([^"]+)"',
                                 r["svg"]).group(1))
        self.assertEqual(len(mouths), 5)


class T39_02_JourneyCommandAndExports(TempVaultTest):
    """The `diagram` command and the exports ride the journey."""

    def test_the_command_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"j.md": JOURNEY})
            code, out = run_cli(["diagram", str(root / "j.md")])
            self.assertEqual(code, 0)
            self.assertEqual(out, JOURNEY_SVG)
            code, out = run_cli(["diagram", str(root / "j.md"),
                                 "--json"])
            data = json.loads(out)
            self.assertEqual(data["ok"], True)
            self.assertEqual(data["errors"], 0)
            self.assertEqual(data["notices"], 0)
            self.assertEqual(data["sections"], 2)
            self.assertEqual(data["tasks"], 3)
            self.assertEqual(data["actors"], 2)
            # the errors ride the exit code 2
            (root / "none.md").write_bytes(b"journey\n")
            code, out = run_cli(["diagram", str(root / "none.md")])
            self.assertEqual(code, 2)
            self.assertEqual(out, "error journey_none line 1\n")
            code, out = run_cli(["diagram", str(root / "none.md"),
                                 "--json"])
            self.assertEqual(json.loads(out)["errors"], 1)
            (root / "score.md").write_bytes(
                "journey\n働く: 9: 私\n".encode("utf-8"))
            code, out = run_cli(["diagram", str(root / "score.md")])
            self.assertEqual(code, 2)
            self.assertEqual(out, "error bad_score line 2\n")
            # the notices draw and ride the exit code 1
            (root / "acc.md").write_bytes(
                "journey\naccTitle: x\n起きる: 3\n".encode("utf-8"))
            code, out = run_cli(["diagram", str(root / "acc.md")])
            self.assertEqual(code, 1)
            self.assertTrue(out.endswith("notice unsupported_syntax "
                                         "line 2\n"))
            self.assertIn("</svg>", out)

    def test_the_exports_carry_the_figures(self):
        note = ("# page\n\n```mermaid\n" + JOURNEY + "```\n\nmore\n")
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"j.md": note})
            out_root = Path(td) / "out"
            exp = export_html(str(root), "j.md", str(out_root),
                              diagrams=True)
            self.assertEqual(exp.get("error"), None)
            page = (out_root / "j.html").read_bytes()
            self.assertEqual(page.count(b"<svg"), 1)
            self.assertIn(b'<figure class="diagram">', page)
            self.assertIn("ユーザージャーニー".encode("utf-8"), page)
            self.assertNotIn(b"```mermaid", page)
            # a fence an error stops keeps the plain code form
            bad = ("# page\n\n```mermaid\njourney\n働く: 9\n```\n")
            root2 = self.make_vault({"bad.md": bad})
            out2 = Path(td) / "out2"
            exp = export_html(str(root2), "bad.md", str(out2),
                              diagrams=True)
            self.assertEqual(exp.get("error"), None)
            page = (out2 / "bad.html").read_bytes()
            self.assertNotIn(b"<svg", page)
            self.assertIn(b"language-mermaid", page)

    def test_the_site_and_the_book(self):
        note = ("# page\n\n```mermaid\n" + JOURNEY + "```\n\n\n"
                "```mermaid\n" + QUADRANT + "```\n")
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"j.md": note})
            site_root = Path(td) / "site"
            exp = export_vault(str(root), str(site_root), diagrams=True)
            self.assertEqual(exp.get("error"), None)
            page = (site_root / "j.html").read_bytes()
            self.assertEqual(page.count(b"<svg"), 2)
            book = Path(td) / "b.epub"
            data = export_epub(str(root), str(book), diagrams=True)
            self.assertEqual(data.get("error"), None)
            try:
                from epubcheck import EpubCheck
            except ImportError:
                self.skipTest("epubcheck not installed")
            check = EpubCheck(str(book))
            self.assertTrue(check.valid, check.messages)


class T39_03_QuadrantNotation(unittest.TestCase):
    """The closed quadrant chart subset: the axes, the names, the
    points and the words."""

    def test_the_design_values(self):
        r = render_mermaid(QUADRANT)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["notices"], [])
        self.assertEqual(r["points"], 2)
        self.assertEqual(r["quadrants"], 4)
        svg = r["svg"]
        self.assertEqual(svg.count('class="quadrant-point"'), 2)
        self.assertEqual(svg.count('fill="#0072B2"'), 2)
        # the y rides flipped: the higher y rides the smaller cy
        cys = [float(v) for v in
               re.findall(r'class="quadrant-point" cx="[^"]+" cy="([^"]+)"',
                          svg)]
        self.assertEqual(len(cys), 2)
        self.assertLess(cys[0], cys[1])
        # 案A rides the quadrant 2 side (left and up) and 案B the
        # quadrant 4 side (right and down)
        cxs = [float(v) for v in
               re.findall(r'class="quadrant-point" cx="([^"]+)"', svg)]
        self.assertEqual(cxs, [114.0, 254.0])
        self.assertEqual(cys, [180.0, 292.0])
        # the square frame rides the fixed side with the cross
        self.assertIn('<rect class="quadrant-frame" x="30.0" y="68.0" '
                      'width="280.0" height="280.0" fill="none" '
                      'stroke="currentColor"/>', svg)
        self.assertEqual(svg.count('class="quadrant-axis"'), 6)
        # the axis end names ride outside the frame
        self.assertIn('>低</text>', svg)
        self.assertIn('>高</text>', svg)
        self.assertIn('>上</text>', svg)
        self.assertIn('>下</text>', svg)
        # the quadrant names ride the corners
        self.assertEqual(svg.count('class="quadrant-name"'), 4)
        self.assertIn(">拡大</text>", svg)
        self.assertIn(">見直し</text>", svg)
        # the same input never moves
        self.assertEqual(render_mermaid(QUADRANT)["svg"], QUADRANT_SVG)
        # the frame side stays the fixed one under other names
        r = render_mermaid("quadrantChart\nx-axis a --> b\n"
                           "y-axis c --> d\n案: [0.5, 0.5]\n")
        self.assertIn('width="%s"' % _m1_text(QUADRANT_SIZE), r["svg"])

    def test_the_axis_and_point_forms(self):
        # the right end rides alone
        r = render_mermaid("quadrantChart\nx-axis 低\ny-axis 下 --> 上\n"
                           "案: [0.3, 0.6]\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["points"], 1)
        svg = r["svg"]
        self.assertIn(">低</text>", svg)
        self.assertNotIn(">高</text>", svg)
        # the last axis line wins
        r = render_mermaid("quadrantChart\nx-axis a --> b\n"
                           "x-axis c --> d\ny-axis 下\n案: [0.5, 0.5]\n")
        svg = r["svg"]
        self.assertNotIn(">a</text>", svg)
        self.assertIn(">c</text>", svg)
        self.assertIn(">d</text>", svg)
        # the bare quadrant line rides no name and no count
        r = render_mermaid("quadrantChart\nx-axis a\ny-axis c\n"
                           "quadrant-1\n案: [0.5, 0.5]\n")
        self.assertEqual(r["quadrants"], 0)
        self.assertEqual(r["errors"], [])
        # the duplicate point names draw twice without a notice
        r = render_mermaid("quadrantChart\nx-axis a\ny-axis c\n"
                           "案: [0.2, 0.2]\n案: [0.8, 0.8]\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["notices"], [])
        self.assertEqual(r["points"], 2)
        self.assertEqual(r["svg"].count('class="quadrant-point"'), 2)
        # the whole numbers and the zero ride the frame edges
        r = render_mermaid("quadrantChart\nx-axis a\ny-axis c\n"
                           "A: [0, 0]\nB: [1, 1]\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["svg"].count('cx="24.0" cy="288.0"'), 1)
        self.assertEqual(r["svg"].count('cx="304.0" cy="8.0"'), 1)

    def test_the_word_lists_stay_closed(self):
        self.assertEqual(
            QUADRANT_ERROR_WORDS,
            ("missing_header", "unsupported_diagram_type", "chart_none",
             "bad_axis", "bad_point", "point_out_of_range", "too_large"))
        self.assertEqual(QUADRANT_NOTICE_WORDS, ("unsupported_syntax",))
        self.assertEqual(QUADRANT_POINT_COLOR, "#0072B2")
        self.assertEqual(QUADRANT_SIZE, 280.0)
        self.assertEqual(QUADRANT_LIMIT_POINTS, 200)
        self.assertEqual(QUADRANT_LIMIT_TEXT, 200)
        self.assertEqual(
            QUADRANT_UNSUPPORTED_HEADS,
            ("accTitle", "accDescr", "classDef", "class", "style"))

    def test_the_errors_stop_the_draw(self):
        for code, word, line in (
                ("quadrantChart\n", "chart_none", 1),
                ("quadrantChart\nx-axis 低\ny-axis 下\n",
                 "chart_none", 1),
                ("quadrantChart\nx-axis\ny-axis 下\n案: [0.3, 0.6]\n",
                 "bad_axis", 2),
                ("quadrantChart\nx-axis --> 高\ny-axis 下\n"
                 "案: [0.3, 0.6]\n", "bad_axis", 2),
                ("quadrantChart\nx-axis a --> b --> c\ny-axis 下\n"
                 "案: [0.3, 0.6]\n", "bad_axis", 2),
                ("quadrantChart\nx-axis 低\ny-axis 下\n案: 0.3\n",
                 "bad_point", 4),
                ("quadrantChart\nx-axis 低\ny-axis 下\n"
                 "案: [0.3, 0.6\n", "bad_point", 4),
                ("quadrantChart\nx-axis 低\ny-axis 下\n"
                 "案: [a, b]\n", "bad_point", 4),
                ("quadrantChart\nx-axis 低\ny-axis 下\n"
                 ": [0.3, 0.6]\n", "bad_point", 4),
                ("quadrantChart\nx-axis 低\ny-axis 下\n"
                 "案: [1.5, 0.2]\n", "point_out_of_range", 4),
                ("quadrantChart\nx-axis 低\ny-axis 下\n"
                 "案: [0.3, -0.1]\n", "point_out_of_range", 4),
                # a diagram header past the first line reads as a line
                # the point reading cannot carry (the same rule the
                # other subsets ride)
                ("quadrantChart\nquadrantChart\n", "bad_point", 2),
                ("quadrantChart\nflowchart LR\nA --> B\n",
                 "bad_point", 2)):
            r = render_mermaid(code)
            self.assertEqual(r["svg"], None, code)
            self.assertEqual(r["errors"][0]["word"], word, code)
            self.assertEqual(r["errors"][0]["line"], line, code)

    def test_the_notices_ride_the_draw(self):
        r = render_mermaid("quadrantChart\nx-axis 低\ny-axis 下\n"
                           "classDef x\n案A: [0.3, 0.6]\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["points"], 1)
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_syntax", 4)])
        for head in ("style 案A fill:#f00", "class 案A c1",
                     "accTitle: x", "accDescr: y", "quadrant-5 x",
                     "%%{init: {}}%%"):
            r = render_mermaid("quadrantChart\nx-axis 低\ny-axis 下\n"
                               + head + "\n案A: [0.3, 0.6]\n")
            self.assertEqual(r["errors"], [], head)
            self.assertEqual(r["points"], 1, head)
            self.assertEqual([(n["kind"], n["line"])
                              for n in r["notices"]],
                             [("unsupported_syntax", 4)], head)
        r = render_mermaid("quadrantChart\nx-axis 低\ny-axis 下\n"
                           "%% note\n案A: [0.3, 0.6]\n")
        self.assertEqual(r["notices"], [])
        # the style suffix rides the notice and the point draws plain
        r = render_mermaid("quadrantChart\nx-axis 低\ny-axis 下\n"
                           "案A: [0.3, 0.6]:::c1\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["points"], 1)
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_syntax", 4)])
        self.assertIn('fill="#0072B2"', r["svg"])

    def test_the_limits(self):
        code = ("quadrantChart\nx-axis 低\ny-axis 下\n"
                + "p: [0.5, 0.5]\n" * (QUADRANT_LIMIT_POINTS + 1))
        r = render_mermaid(code)
        self.assertEqual(r["errors"][0]["word"], "too_large")
        self.assertEqual(r["errors"][0]["line"],
                         4 + QUADRANT_LIMIT_POINTS)
        code = ("quadrantChart\nx-axis 低\ny-axis 下\n"
                + "あ" * (QUADRANT_LIMIT_TEXT + 1) + ": [0.5, 0.5]\n")
        r = render_mermaid(code)
        self.assertEqual(r["errors"][0]["word"], "too_large")
        self.assertEqual(r["errors"][0]["line"], 4)
        code = ("quadrantChart\nx-axis " + "あ" * 201 + "\n"
                "y-axis 下\n案: [0.5, 0.5]\n")
        r = render_mermaid(code)
        self.assertEqual(r["errors"][0]["word"], "too_large")
        self.assertEqual(r["errors"][0]["line"], 2)

    def test_the_label_direction_switches(self):
        # the name rides right of the dot while it stays in the frame
        r = render_mermaid("quadrantChart\nx-axis 低 --> 高\n"
                           "y-axis 下 --> 上\n案: [0.3, 0.6]\n")
        self.assertIn('class="quadrant-label" x="124.0" y="149.0" '
                      'text-anchor="start"', r["svg"])
        # a name at the right edge that the right side cannot carry
        # rides left of the dot
        r = render_mermaid("quadrantChart\nx-axis 低 --> 高\n"
                           "y-axis 下 --> 上\n"
                           "とても長い名前の案: [1.0, 0.5]\n")
        self.assertIn('class="quadrant-label" x="300.0" y="177.0" '
                      'text-anchor="end"', r["svg"])
        # a name neither side carries keeps the right side
        r = render_mermaid("quadrantChart\nx-axis 低 --> 高\n"
                           "y-axis 下 --> 上\n" + "あ" * 30 +
                           ": [1.0, 0.5]\n")
        self.assertIn('class="quadrant-label" x="320.0" y="177.0" '
                      'text-anchor="start"', r["svg"])


class T39_04_QuadrantCommandAndDiagnose(TempVaultTest):
    """The `diagram` command and the diagnose check ride the quadrant
    chart."""

    def test_the_command_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"q.md": QUADRANT})
            code, out = run_cli(["diagram", str(root / "q.md")])
            self.assertEqual(code, 0)
            self.assertEqual(out, QUADRANT_SVG)
            code, out = run_cli(["diagram", str(root / "q.md"),
                                 "--json"])
            data = json.loads(out)
            self.assertEqual(data["ok"], True)
            self.assertEqual(data["points"], 2)
            self.assertEqual(data["quadrants"], 4)
            (root / "none.md").write_bytes(b"quadrantChart\n")
            code, out = run_cli(["diagram", str(root / "none.md")])
            self.assertEqual(code, 2)
            self.assertEqual(out, "error chart_none line 1\n")
            (root / "range.md").write_bytes(
                "quadrantChart\nx-axis 低\ny-axis 下\n"
                "案: [1.5, 0.2]\n".encode("utf-8"))
            code, out = run_cli(["diagram", str(root / "range.md")])
            self.assertEqual(code, 2)
            self.assertEqual(out, "error point_out_of_range line 4\n")
            (root / "def.md").write_bytes(
                "quadrantChart\nx-axis 低\ny-axis 下\n"
                "classDef x\n案: [0.5, 0.5]\n".encode("utf-8"))
            code, out = run_cli(["diagram", str(root / "def.md")])
            self.assertEqual(code, 1)
            self.assertTrue(out.endswith("notice unsupported_syntax "
                                         "line 4\n"))

    def test_the_diagnose_check_observes_the_new_words(self):
        root = self.make_vault({
            "a.md": ("```mermaid\njourney\n働く: 9\n```\n\n"
                     "```mermaid\nquadrantChart\nx-axis 低\ny-axis 下\n"
                     "classDef x\n案: [0.5, 0.5]\n```\n\n"
                     "```mermaid\njourney\n起きる: 3\n```\n"),
        })
        data = diagnose_vault(str(root), checks=("mermaid",))
        rows = [f for f in data["findings"]
                if f["kind"] in ("mermaid_syntax_error",
                                 "mermaid_unsupported")]
        self.assertEqual(rows, [
            {"note": "a.md", "line": 3, "kind": "mermaid_syntax_error",
             "name": "bad_score"},
            {"note": "a.md", "line": 10,
             "kind": "mermaid_unsupported", "name": "unsupported_syntax"},
        ])
        self.assertEqual(data["counts"]["mermaid_syntax_error"], 1)
        self.assertEqual(data["counts"]["mermaid_unsupported"], 1)


class T39_05_ExistingOutputsStayBytes(unittest.TestCase):
    """The outputs of 0.38.0 stay byte for byte (the fixture pins the
    answers of the PyPI 0.38.0 wheel)."""

    def test_the_mermaid_and_chart_svgs_stay(self):
        for key, render in (("gantt", render_mermaid),
                            ("er", render_mermaid),
                            ("chart_bar", render_chart),
                            ("chart_line", render_chart)):
            code = FIXTURE_039[key]["code"]
            self.assertEqual(render(code)["svg"],
                             FIXTURE_039[key]["svg"], key)
            # the same input never moves
            self.assertEqual(render(code)["svg"], render(code)["svg"],
                             key)

    def test_the_diagrams_page_of_export_html_stays(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(tempfile.mkdtemp(prefix="nt039-page-"))
            (root / ".sieve-notes").mkdir(parents=True)
            (root / "d.md").write_bytes(PAGE_NOTE.encode("utf-8"))
            out = Path(td) / "out"
            exp = export_html(str(root), "d.md", str(out), diagrams=True)
            self.assertEqual(exp.get("error"), None)
            page = (out / "d.html").read_bytes().decode("utf-8")
            self.assertEqual(page, PAGE_HTML)

    def test_the_new_svgs_carry_no_script_and_no_id(self):
        for svg in (JOURNEY_SVG, QUADRANT_SVG):
            self.assertNotIn("<script", svg)
            self.assertNotIn('id="', svg)
            self.assertNotIn("foreignObject", svg)
            self.assertNotIn("http://", svg.replace(
                'xmlns="http://www.w3.org/2000/svg"', ""))
            self.assertIn("currentColor", svg)
            # the lines ride LF only
            self.assertNotIn("\r", svg)

    def test_the_flagless_site_stays_with_the_new_fences_off(self):
        # a note whose fences the subsets cannot draw keeps the plain
        # code form with and without the flag
        note = "# page\n\n```mermaid\njourney\n働く: 9\n```\n"
        with tempfile.TemporaryDirectory() as td:
            root = Path(tempfile.mkdtemp(prefix="nt039-site-"))
            (root / ".sieve-notes").mkdir(parents=True)
            (root / "d.md").write_bytes(note.encode("utf-8"))
            plain = Path(td) / "plain"
            withfig = Path(td) / "fig"
            export_html(str(root), "d.md", str(plain))
            export_html(str(root), "d.md", str(withfig), diagrams=True)
            a = (plain / "d.html").read_bytes()
            b = (withfig / "d.html").read_bytes()
            self.assertEqual(a, b)
            self.assertNotIn(b"<svg", a)
            self.assertIn(b"language-mermaid", a)


def _m1_text(value):
    """The one-decimal text the SVG coordinates ride."""
    return "%.1f" % float(value)


if __name__ == "__main__":
    unittest.main()
