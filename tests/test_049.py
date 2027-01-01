"""Tests for Sieve Notes 0.49.0: the `radar-beta` fences draw the axes
and the curves of one balance as the polygons over the axes.

The radar fixture rides the documented shape: R1 carries the three
axes (the labels 速さ・力・技), the two curves (A with {3, 4, 5} and B
with {5, 3, 2}), the `max 5` and the title 能力; R2 carries the five
axes, the one curve {1, 2, 3, 4, 5}, the `max 5`, the circle
graticule, the legend off and no title.  The documented values ride
the constants below and must answer the measured shapes (the viewBox,
the ring points, the curve points, the label anchors and baselines,
the legend and note baselines and the `aria-label` words).  The bytes
the published 0.48.0 wheel answered (the `mermaid_047.json` and the
`tasks_048.json` pins: every diagram kind, the tasks shapes, the
calendar, the graph, the export-site and the export-html --diagrams)
stay byte for byte, and the `--help` text and the self-check carry the
new surface.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test reads the clock or the calendar.
    - No test writes outside its temporary directory.
"""
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import sieve_notes
from sieve_notes import (
    MERMAID_DIAGRAM_TYPE_WORDS,
    RADAR_ERROR_WORDS,
    RADAR_NOTICE_WORDS,
    render_chart,
    render_mermaid,
)

REPO_ROOT = Path(sieve_notes.__file__).resolve().parent


def _find_repo_root():
    """The root that carries `tests/fixtures` (the repository in the
    checkout, the copied tree of the wheel feature check)."""
    here = Path(__file__).resolve().parent
    for cand in (here, *here.parents):
        if (cand / "tests" / "fixtures" / "mermaid_047.json").is_file():
            return cand
    return here


FIXTURE_047 = json.loads(
    (_find_repo_root() / "tests" / "fixtures" / "mermaid_047.json")
    .read_text(encoding="utf-8"))
FIXTURE_048 = json.loads(
    (_find_repo_root() / "tests" / "fixtures" / "tasks_048.json")
    .read_text(encoding="utf-8"))

R1_CODE = ('radar-beta\n'
           '  title 能力\n'
           '  axis a["速さ"], b["力"], c["技"]\n'
           '  curve x["A"]{3, 4, 5}\n'
           '  curve y["B"]{5, 3, 2}\n'
           '  max 5\n')
R2_CODE = ('radar-beta\n'
           '  axis a, b, c, d, e\n'
           '  curve x{1, 2, 3, 4, 5}\n'
           '  max 5\n'
           '  graticule circle\n'
           '  showLegend false\n')


class _ByteSink(io.BytesIO):
    """One byte sink in memory that also takes the str writes."""

    def write(self, data):
        if isinstance(data, str):
            data = data.encode("utf-8")
        return super().write(data)


class _Stdout:
    """The stdout capture the in-process CLI calls ride (the CLI
    writes through `sys.stdout.buffer`)."""

    def __init__(self):
        self.buffer = _ByteSink()

    def write(self, data):
        self.buffer.write(data)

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
        target.write_bytes(body.encode("utf-8"))
    return root


def _rmtree(path):
    import shutil
    shutil.rmtree(path, ignore_errors=True)


class RadarDesignTest(unittest.TestCase):
    """The documented values of the two radar shapes."""

    def test_the_polygon_shape_answers_the_documented_values(self):
        result = render_mermaid(R1_CODE)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["axes"], 3)
        self.assertEqual(result["curves"], 2)
        svg = result["svg"]
        self.assertIsNotNone(svg)
        self.assertIn('<svg xmlns="http://www.w3.org/2000/svg" '
                      'viewBox="0.0 0.0 272.0 331.0" width="272.0" '
                      'height="331.0" role="img" '
                      'aria-label="レーダーチャート 能力">', svg)
        # the rings ride the five steps; the fifth ring rides the axis
        # ends
        rings = [row for row in svg.splitlines()
                 if row.startswith('<polygon class="chart-grid"')]
        self.assertEqual(len(rings), 5)
        self.assertIn('points="136.0,134.0 149.9,158.0 122.1,158.0"',
                      rings[0])
        self.assertIn('points="136.0,70.0 205.3,190.0 66.7,190.0"',
                      rings[4])
        # the axis lines run from the center to the ring-5 points
        axes = [row for row in svg.splitlines()
                if row.startswith('<line class="chart-grid"')]
        self.assertEqual(axes, [
            '<line class="chart-grid" x1="136.0" y1="150.0" x2="136.0" '
            'y2="70.0" stroke="currentColor"/>',
            '<line class="chart-grid" x1="136.0" y1="150.0" '
            'x2="205.3" y2="190.0" stroke="currentColor"/>',
            '<line class="chart-grid" x1="136.0" y1="150.0" x2="66.7" '
            'y2="190.0" stroke="currentColor"/>',
        ])
        # the curves ride the documented points with the fixed colors
        curves = [row for row in svg.splitlines()
                  if row.startswith('<polygon class="chart-line"')]
        self.assertEqual(curves, [
            '<polygon class="chart-line" points="136.0,102.0 '
            '191.4,182.0 66.7,190.0" fill="none" stroke="#0072B2"/>',
            '<polygon class="chart-line" points="136.0,70.0 177.6,174.0 '
            '108.3,166.0" fill="none" stroke="#E69F00"/>',
        ])
        # the point marks: one per vertex and one per legend row, the
        # shapes counting through the curves
        self.assertEqual(svg.count('<circle class="chart-point"'), 4)
        self.assertEqual(svg.count('<rect class="chart-point"'), 4)
        # the axis labels ride the documented anchors and baselines
        labels = [row for row in svg.splitlines()
                  if 'class="chart-label"' in row]
        self.assertEqual(labels, [
            '<text class="chart-label" x="136.0" y="58.0" '
            'text-anchor="middle" fill="currentColor" '
            'font-size="14">速さ</text>',
            '<text class="chart-label" x="215.7" y="210.0" '
            'text-anchor="start" fill="currentColor" '
            'font-size="14">力</text>',
            '<text class="chart-label" x="56.3" y="210.0" '
            'text-anchor="end" fill="currentColor" '
            'font-size="14">技</text>',
        ])
        # the legend rides the documented baselines and the note rides
        # the range word
        legends = [row for row in svg.splitlines()
                   if 'class="chart-legend"' in row]
        self.assertEqual(legends, [
            '<text class="chart-legend" x="34.0" y="275.0" '
            'text-anchor="start" fill="currentColor" '
            'font-size="14">A</text>',
            '<text class="chart-legend" x="34.0" y="295.0" '
            'text-anchor="start" fill="currentColor" '
            'font-size="14">B</text>',
        ])
        self.assertIn('<text class="chart-note" x="16.0" y="315.0" '
                      'text-anchor="start" fill="currentColor" '
                      'font-size="14">最小 0 / 最大 5</text>', svg)
        self.assertIn('<text class="chart-title" x="136.0" y="23.0" '
                      'text-anchor="middle" fill="currentColor" '
                      'font-size="14">能力</text>', svg)
        # the same input twice answers the same bytes, and the drawing
        # carries no script, no external reference and no id
        self.assertEqual(render_mermaid(R1_CODE)["svg"], svg)
        self.assertNotIn("<script", svg)
        self.assertNotIn('id="', svg)

    def test_the_circle_shape_answers_the_documented_values(self):
        result = render_mermaid(R2_CODE, "en")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["axes"], 5)
        self.assertEqual(result["curves"], 1)
        svg = result["svg"]
        self.assertIn('viewBox="0.0 0.0 232.0 263.0" width="232.0" '
                      'height="263.0" role="img" '
                      'aria-label="Radar chart">', svg)
        rings = [row for row in svg.splitlines()
                 if row.startswith('<circle class="chart-grid"')]
        self.assertEqual(rings, [
            '<circle class="chart-grid" cx="116.0" cy="122.0" r="16.0" '
            'fill="none" stroke="currentColor"/>',
            '<circle class="chart-grid" cx="116.0" cy="122.0" r="32.0" '
            'fill="none" stroke="currentColor"/>',
            '<circle class="chart-grid" cx="116.0" cy="122.0" r="48.0" '
            'fill="none" stroke="currentColor"/>',
            '<circle class="chart-grid" cx="116.0" cy="122.0" r="64.0" '
            'fill="none" stroke="currentColor"/>',
            '<circle class="chart-grid" cx="116.0" cy="122.0" r="80.0" '
            'fill="none" stroke="currentColor"/>',
        ])
        self.assertIn('<polygon class="chart-line" '
                      'points="116.0,106.0 146.4,112.1 144.2,160.8 '
                      '78.4,173.8 39.9,97.3" fill="none" '
                      'stroke="#0072B2"/>', svg)
        labels = [row for row in svg.splitlines()
                  if 'class="chart-label"' in row]
        self.assertEqual(labels, [
            '<text class="chart-label" x="116.0" y="30.0" '
            'text-anchor="middle" fill="currentColor" font-size="14">a'
            '</text>',
            '<text class="chart-label" x="203.5" y="93.6" '
            'text-anchor="start" fill="currentColor" font-size="14">b'
            '</text>',
            '<text class="chart-label" x="170.1" y="210.4" '
            'text-anchor="start" fill="currentColor" font-size="14">c'
            '</text>',
            '<text class="chart-label" x="61.9" y="210.4" '
            'text-anchor="end" fill="currentColor" font-size="14">d'
            '</text>',
            '<text class="chart-label" x="28.5" y="93.6" '
            'text-anchor="end" fill="currentColor" font-size="14">e'
            '</text>',
        ])
        self.assertIn('<text class="chart-note" x="16.0" y="247.0" '
                      'text-anchor="start" fill="currentColor" '
                      'font-size="14">min 0 / max 5</text>', svg)
        # the legend stays out and the title line rides nowhere
        self.assertNotIn('class="chart-legend"', svg)
        self.assertNotIn('class="chart-title"', svg)

    def test_the_fullwidth_labels_ride_the_width(self):
        # the widest axis label carries the width: the 40 fullwidth
        # characters never clip
        label = "あ" * 40
        code = ('radar-beta\n'
                '  axis a["%s"], b, c\n'
                '  curve x{1, 2, 3}\n' % label)
        result = render_mermaid(code)
        self.assertEqual(result["errors"], [])
        svg = result["svg"]
        self.assertIn('viewBox="0.0 0.0 1336.0', svg)
        self.assertIn('>%s</text>' % label, svg)
        # 41 characters refuse
        result = render_mermaid(code.replace("あ" * 40, "あ" * 41))
        self.assertEqual(result["errors"],
                         [{"word": "too_large", "line": 2}])
        self.assertIsNone(result["svg"])


class RadarRefusalTest(unittest.TestCase):
    """Every closed error word rides a real operation, and the notices
    ride the lines they name."""

    def _errors(self, code, lang="ja"):
        return render_mermaid(code, lang)["errors"]

    def test_the_error_words_ride_the_closed_set(self):
        cases = [
            ("missing_axis", "radar-beta\n"),
            ("bad_axis", "radar-beta\naxis a, b\n"),
            ("bad_axis", "radar-beta\naxis a[\"x\"], a[\"y\"], b\n"),
            ("bad_axis", "radar-beta\naxis a!, b, c\n"),
            ("bad_axis", "radar-beta\naxis a, b, c\naxis d, e, f, g,"
                         " h, i, j, k, l, m\n"),
            ("missing_curve", "radar-beta\naxis a, b, c\n"),
            ("bad_curve", "radar-beta\naxis a, b, c\ncurve x{1, 2}\n"),
            ("bad_curve", "radar-beta\naxis a, b, c\ncurve x{1, 2.3.4,"
                          " 3}\n"),
            ("bad_curve", "radar-beta\naxis a, b, c\ncurve x{1, 2, 3}\n"
                          "curve x{4, 5, 6}\n"),
            ("bad_curve", "radar-beta\naxis a, b, c\ncurve a{1, 2, 3}\n"
                          "curve b{1, 2, 3}\ncurve c{1, 2, 3}\n"
                          "curve d{1, 2, 3}\ncurve e{1, 2, 3}\n"
                          "curve f{1, 2, 3}\ncurve g{1, 2, 3}\n"),
            ("bad_range", "radar-beta\naxis a, b, c\ncurve x{1, 2, 3}\n"
                          "max 0\n"),
            ("bad_range", "radar-beta\naxis a, b, c\ncurve x{1, 2, 3}\n"
                          "max 2\nmin 5\n"),
            ("bad_option", "radar-beta\naxis a, b, c\ncurve x{1, 2, 3}\n"
                           "ticks 11\n"),
            ("bad_option", "radar-beta\naxis a, b, c\ncurve x{1, 2, 3}\n"
                           "ticks 0\n"),
            ("bad_option", "radar-beta\naxis a, b, c\ncurve x{1, 2, 3}\n"
                           "graticule x\n"),
            ("bad_option", "radar-beta\naxis a, b, c\ncurve x{1, 2, 3}\n"
                           "showLegend maybe\n"),
            ("bad_option", "radar-beta\naxis a, b, c\ncurve x{1, 2, 3}\n"
                           "max abc\n"),
            ("too_large", "radar-beta\naxis a[\"%s\"], b, c\n"
                          "curve x{1, 2, 3}\n" % ("い" * 41)),
            ("too_large", "radar-beta\naxis a, b, c\n"
                          "curve x[\"%s\"]{1, 2, 3}\n" % ("う" * 41)),
            ("too_large", "radar-beta\ntitle %s\naxis a, b, c\n"
                          "curve x{1, 2, 3}\n" % ("え" * 41)),
        ]
        for word, code in cases:
            errors = self._errors(code)
            self.assertEqual(errors, [{"word": word, "line": errors[0]
                                       ["line"]}], code)
            self.assertIsNone(render_mermaid(code)["svg"], code)
        # every word of the closed set rides at least one real call
        seen = {errors[0]["word"] for _word, code in cases
                for errors in [self._errors(code)]}
        self.assertEqual(seen, set(RADAR_ERROR_WORDS))
        self.assertEqual(RADAR_ERROR_WORDS,
                         ("missing_axis", "bad_axis", "missing_curve",
                          "bad_curve", "bad_range", "bad_option",
                          "too_large"))

    def test_the_value_clip_rides_the_notice_and_the_edge(self):
        result = render_mermaid('radar-beta\n'
                                '  axis a["速さ"], b["力"], c["技"]\n'
                                '  curve x{6, 2, 3}\n'
                                '  curve y{-1, 2, 3}\n'
                                '  max 5\n')
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"],
                         [{"kind": "value_clipped", "line": 3},
                          {"kind": "value_clipped", "line": 4}])
        svg = result["svg"]
        # the clipped points ride the axis ends (the full radius, and
        # the center for the value below the minimum)
        self.assertIn('points="136.0,42.0 163.7,138.0 94.4,146.0"',
                      svg)
        self.assertIn('points="136.0,122.0 163.7,138.0 94.4,146.0"',
                      svg)
        self.assertEqual(result["axes"], 3)
        self.assertEqual(result["curves"], 2)

    def test_the_unsupported_lines_skip_and_the_rest_draws(self):
        result = render_mermaid('radar-beta\n'
                                '  axis a, b, c\n'
                                '  curve x{a: 1}\n'
                                '  curve y{1, 2, 3}\n'
                                '  nonsense line\n'
                                '  %%{ init }\n')
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [
            {"kind": "unsupported_syntax", "line": 3},
            {"kind": "unsupported_syntax", "line": 5},
            {"kind": "unsupported_syntax", "line": 6},
        ])
        self.assertIsNotNone(result["svg"])
        self.assertEqual(result["curves"], 1)
        self.assertEqual(RADAR_NOTICE_WORDS,
                         ("value_clipped", "unsupported_syntax"))


class RadarSurfaceTest(unittest.TestCase):
    """The entry points the diagram touches carry the new kind."""

    def test_the_type_list_carries_radar_beta_no_more(self):
        # the word rendered since 0.49.0 never rides the list of the
        # words the flow parser cannot carry
        self.assertNotIn("radar-beta", MERMAID_DIAGRAM_TYPE_WORDS)

    def test_the_diagram_command_answers_the_new_counts(self):
        with tempfile.TemporaryDirectory() as td:
            note = make_vault(Path(td) / "vault", {
                "r1.md": "```mermaid\n" + R1_CODE + "```\n",
                "r2.md": "```mermaid\n" + R2_CODE + "```\n",
            })
            code, out = run_cli(["diagram", str(note / "r1.md"),
                                 "--json"])
            self.assertEqual(code, 0, out)
            data = json.loads(out.decode("utf-8"))
            self.assertEqual(data["axes"], 3)
            self.assertEqual(data["curves"], 2)
            self.assertEqual(data["errors"], 0)
            self.assertEqual(data["notices"], 0)
            self.assertTrue(data["ok"])
            code, out = run_cli(["diagram", str(note / "r2.md"),
                                 "--json"])
            self.assertEqual(code, 0, out)
            data = json.loads(out.decode("utf-8"))
            self.assertEqual(data["axes"], 5)
            self.assertEqual(data["curves"], 1)
            # the svg of the standard output rides the same bytes
            code, out = run_cli(["diagram", str(note / "r1.md")])
            self.assertEqual(code, 0, out)
            self.assertEqual(out, render_mermaid(R1_CODE)["svg"]
                             .encode("utf-8"))

    def test_the_diagram_exit_codes_ride_the_words(self):
        with tempfile.TemporaryDirectory() as td:
            note = make_vault(Path(td) / "vault", {
                "clean.md": "```mermaid\n" + R1_CODE + "```\n",
                "notice.md": "```mermaid\nradar-beta\naxis a, b, c\n"
                             "curve x{6, 2, 3}\nmax 5\n```\n",
                "broken.md": "```mermaid\nradar-beta\n```\n",
            })
            code, _ = run_cli(["diagram", str(note / "clean.md")])
            self.assertEqual(code, 0)
            code, out = run_cli(["diagram", str(note / "notice.md")])
            self.assertEqual(code, 1)
            self.assertIn(b"notice value_clipped line 3", out)
            code, out = run_cli(["diagram", str(note / "broken.md")])
            self.assertEqual(code, 2)
            self.assertIn(b"error missing_axis line 1", out)

    def test_the_diagnose_check_carries_the_radar_words(self):
        with tempfile.TemporaryDirectory() as td:
            note = make_vault(Path(td) / "vault", {
                "r.md": "# R\n\n```mermaid\nradar-beta\naxis a, b, c\n"
                        "curve x{a: 1}\ncurve y{1, 2, 3}\n```\n",
            })
            code, out = run_cli(["diagnose", str(note), "--checks",
                                 "mermaid", "--json"])
            self.assertEqual(code, 0, out)
            data = json.loads(out.decode("utf-8"))
            kinds = [(f["note"], f["kind"], f.get("name"))
                     for f in data["findings"]]
            self.assertIn(("r.md", "mermaid_unsupported",
                           "unsupported_syntax"), kinds)

    def test_the_export_embeds_the_radar(self):
        with tempfile.TemporaryDirectory() as td:
            note = make_vault(Path(td) / "vault", {
                "r.md": "# R\n\n```mermaid\n" + R1_CODE + "```\n",
            })
            html_root = Path(td) / "html"
            code, out = run_cli(["export-html", str(note), "r.md",
                                 "--out", str(html_root), "--diagrams"])
            self.assertEqual(code, 0, out)
            page = (html_root / "r.html").read_bytes()
            self.assertIn(b'<figure class="diagram">', page)
            self.assertIn('aria-label="レーダーチャート 能力"'
                          .encode("utf-8"), page)

    def test_the_epub_carries_the_radar_figure(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        from sieve_notes import export_epub
        with tempfile.TemporaryDirectory() as td:
            note = make_vault(Path(td) / "vault", {
                "r.md": "# R\n\n```mermaid\n" + R1_CODE + "```\n",
            })
            book = Path(td) / "book.epub"
            code, out = run_cli(["export-epub", str(note), "r.md",
                                 "--out", str(book)])
            self.assertEqual(code, 0, out)
            result = EpubCheck(str(book))
            self.assertEqual(result.valid, True, result.messages)


class RadarSelfCheckTest(unittest.TestCase):
    """The self-check walks the radar design values."""

    def test_the_self_check_runs(self):
        code, out = run_cli(["--self-check"])
        self.assertEqual(code, 0, out)
        self.assertIn(b"self-check ok", out)


class Bytes048Test(unittest.TestCase):
    """The bytes the published 0.48.0 wheel answered stay: every
    diagram kind, the tasks shapes, the calendar, the graph, the
    export-site and the export-html --diagrams answers."""

    def test_the_047_renders_keep_their_bytes(self):
        for name, pinned in sorted(FIXTURE_047["renders"].items()):
            kind = FIXTURE_047["codes"][name]["kind"]
            code = FIXTURE_047["codes"][name]["code"]
            result = (render_chart(code) if kind == "chart"
                      else render_mermaid(code))
            self.assertEqual(result, pinned, name)

    def test_the_048_renders_keep_their_bytes(self):
        for name, pinned in sorted(FIXTURE_048["renders"].items()):
            result = (render_chart(pinned["code"])
                      if name.startswith("chart_")
                      else render_mermaid(pinned["code"]))
            self.assertEqual(result, pinned["result"], name)

    def test_the_cli_answers_keep_their_bytes(self):
        import shutil
        steps_047 = {
            "graph_svg": ("graph", "@V@", "--format", "svg"),
            "calendar_month": ("calendar", "@V@", "--month", "2026-12"),
            "tasks_counts": ("tasks", "@V@"),
            "export_site": ("export-site", "@V@", "@SITE@"),
            "export_site_diagrams": ("export-site", "@V@", "@SITE2@",
                                     "--diagrams"),
            "export_html_diagrams": ("export-html", "@V@", "a.md",
                                     "--out", "@HTML@", "--diagrams"),
        }
        steps_048 = {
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
        with tempfile.TemporaryDirectory() as td:
            root = make_vault(Path(td) / "vault47", FIXTURE_047["vault"])
            targets = {"export_site": Path(td) / "site",
                       "export_site_diagrams": Path(td) / "site2",
                       "export_html_diagrams": Path(td) / "html"}
            for name, step in sorted(FIXTURE_047["cli"].items()):
                argv = [str(root) if part == "@V@" else part
                        for part in steps_047[name]]
                out_dir = targets.get(name)
                if out_dir is not None:
                    argv = [str(out_dir)
                            if part in ("@SITE@", "@SITE2@", "@HTML@")
                            else part for part in argv]
                code, out = run_cli(argv)
                self.assertEqual(code, step["exit"], name)
                self.assertEqual(out.decode("utf-8"), step["out"], name)
                if out_dir is not None:
                    digests = {}
                    for path in sorted(p for p in out_dir.rglob("*")
                                       if p.is_file()):
                        rel = path.relative_to(out_dir).as_posix()
                        digests[rel] = hashlib.sha256(
                            path.read_bytes()).hexdigest()
                    self.assertEqual(digests, step["files"], name)
                    shutil.rmtree(out_dir, ignore_errors=True)
            root = make_vault(Path(td) / "vault48", FIXTURE_048["vault"])
            site = Path(td) / "site48"
            for name, step in sorted(FIXTURE_048["cli"].items()):
                argv = [str(root) if part == "@V@" else part
                        for part in steps_048[name]]
                code, out = run_cli(argv)
                self.assertEqual(code, step["exit"], name)
                self.assertEqual(out.decode("utf-8"), step["out"], name)
            code, out = run_cli(["export-site", str(root), str(site)])
            self.assertEqual(code, FIXTURE_048["export_site"]["exit"])
            digests = {}
            for path in sorted(p for p in site.rglob("*")
                               if p.is_file()):
                rel = path.relative_to(site).as_posix()
                digests[rel] = hashlib.sha256(
                    path.read_bytes()).hexdigest()
            self.assertEqual(digests, FIXTURE_048["export_site"]["files"])


if __name__ == "__main__":
    unittest.main()
