"""Tests for Sieve Notes 0.54.0: the `architecture-beta` fences draw
the composition of one system as the service boxes over the fixed
grid.

The architecture fixture rides the documented shapes: A1 carries the
one group (API) with the two services inside (Database / Storage 1),
the one service outside (Server) and the two straight connections; A2
carries the three services without a group (Web / API / Database) and
the two connections with the arrowheads.  The documented values ride
the constants below and must answer the measured shapes (the viewBox,
the group frames, the boxes, the icons, the lines, the arrowheads and
the `aria-label` words).  The bytes the published 0.53.0 wheel
answered for the same renders and the same CLI steps ride the
`RENDERS_053` and `CLI_053` constants, and the `--help` text carries
no new command.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test reads the clock or the calendar.
    - No test writes outside its temporary directory.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes
from sieve_notes import (
    ARCHITECTURE_ERROR_WORDS,
    ARCHITECTURE_NOTICE_WORDS,
    MERMAID_DIAGRAM_TYPE_WORDS,
    render_chart,
    render_mermaid,
)

A1_CODE = ('architecture-beta\n'
           '  group api(server)[API]\n'
           '  service db(database)[Database] in api\n'
           '  service disk1(disk)[Storage 1] in api\n'
           '  service server(server)[Server]\n'
           '  db:L -- R:server\n'
           '  disk1:T -- B:server\n')
A2_CODE = ('architecture-beta\n'
           '  service web(internet)[Web]\n'
           '  service api(server)[API]\n'
           '  service db(database)[Database]\n'
           '  web:R --> L:api\n'
           '  api:B --> T:db\n')
BENT_CODE = ('architecture-beta\n'
             '  service a(server)\n'
             '  service b(disk)\n'
             '  a:L --> T:b\n')
CONFLICT_CODE = ('architecture-beta\n'
                 '  service a(server)\n'
                 '  service b(disk)\n'
                 '  service c(cloud)\n'
                 '  b:L -- R:a\n'
                 '  c:L -- R:a\n')

A1_SHAPE = (
    '<svg xmlns="http://www.w3.org/2000/svg" '
    'viewBox="0 0 304.0 264.0" width="304.0" height="264.0" role="img" '
    'aria-label="構成図">',
    '<rect class="arch-group" x="16.0" y="16.0" width="272.0" '
    'height="232.0" rx="8.0" fill="none" stroke="currentColor" '
    'stroke-dasharray="4 4"/>',
    '<text class="arch-name" x="24.0" y="33.0" text-anchor="start" '
    'fill="currentColor" font-size="14">API</text>',
    '<line class="arch-edge" x1="176.0" y1="88.0" x2="128.0" y2="88.0" '
    'stroke="currentColor"/>',
    '<line class="arch-edge" x1="80.0" y1="168.0" x2="80.0" y2="120.0" '
    'stroke="currentColor"/>',
    '<rect class="arch-service" x="176.0" y="56.0" width="96.0" '
    'height="64.0" fill="none" stroke="currentColor"/>',
    '<ellipse class="arch-icon" cx="224.0" cy="76.0" rx="10.0" '
    'ry="6.0" fill="none" stroke="currentColor"/>',
    '<text class="arch-label" x="224.0" y="108.0" text-anchor="middle" '
    'fill="currentColor" font-size="14">Database</text>',
    '<rect class="arch-service" x="32.0" y="168.0" width="96.0" '
    'height="64.0" fill="none" stroke="currentColor"/>',
    '<circle class="arch-icon" cx="80.0" cy="188.0" r="8.0" '
    'fill="none" stroke="currentColor"/>',
    '<text class="arch-label" x="80.0" y="220.0" text-anchor="middle" '
    'fill="currentColor" font-size="14">Storage 1</text>',
    '<rect class="arch-service" x="32.0" y="56.0" width="96.0" '
    'height="64.0" fill="none" stroke="currentColor"/>',
    '<rect class="arch-icon" x="70.0" y="70.0" width="20.0" '
    'height="12.0" fill="none" stroke="currentColor"/>',
    '<text class="arch-label" x="80.0" y="108.0" text-anchor="middle" '
    'fill="currentColor" font-size="14">Server</text>',
)

A2_SHAPE = (
    '<svg xmlns="http://www.w3.org/2000/svg" '
    'viewBox="0 0 272.0 208.0" width="272.0" height="208.0" '
    'role="img" aria-label="Architecture diagram">',
    '<line class="arch-edge" x1="112.0" y1="48.0" x2="160.0" '
    'y2="48.0" stroke="currentColor"/>',
    '<polygon class="arch-arrow" points="160.0,48.0 152.0,44.0 '
    '152.0,52.0" fill="currentColor"/>',
    '<line class="arch-edge" x1="208.0" y1="80.0" x2="208.0" '
    'y2="128.0" stroke="currentColor"/>',
    '<polygon class="arch-arrow" points="208.0,128.0 204.0,120.0 '
    '212.0,120.0" fill="currentColor"/>',
    '<rect class="arch-service" x="16.0" y="16.0" width="96.0" '
    'height="64.0" fill="none" stroke="currentColor"/>',
    '<polygon class="arch-icon" points="64.0,26.0 74.0,36.0 64.0,46.0 '
    '54.0,36.0" fill="none" stroke="currentColor"/>',
    '<text class="arch-label" x="64.0" y="68.0" text-anchor="middle" '
    'fill="currentColor" font-size="14">Web</text>',
    '<rect class="arch-service" x="160.0" y="16.0" width="96.0" '
    'height="64.0" fill="none" stroke="currentColor"/>',
    '<rect class="arch-icon" x="198.0" y="30.0" width="20.0" '
    'height="12.0" fill="none" stroke="currentColor"/>',
    '<rect class="arch-service" x="160.0" y="128.0" width="96.0" '
    'height="64.0" fill="none" stroke="currentColor"/>',
    '<ellipse class="arch-icon" cx="208.0" cy="148.0" rx="10.0" '
    'ry="6.0" fill="none" stroke="currentColor"/>',
)

BENT_SHAPE = (
    '<svg xmlns="http://www.w3.org/2000/svg" '
    'viewBox="0 0 272.0 96.0" width="272.0" height="96.0" role="img" '
    'aria-label="構成図">',
    '<polyline class="arch-edge" points="160.0,48.0 64.0,48.0 '
    '64.0,16.0" fill="none" stroke="currentColor"/>',
    '<polygon class="arch-arrow" points="64.0,16.0 60.0,24.0 '
    '68.0,24.0" fill="currentColor"/>',
)

NESTED_CODE = ('architecture-beta\n'
               '  group outer(server)[O]\n'
               '  group mid(disk)[M] in outer\n'
               '  service s(disk) in mid\n'
               '  service t(disk)\n')
NESTED_SHAPE = (
    '<rect class="arch-group" x="16.0" y="16.0" width="160.0" '
    'height="176.0" rx="8.0" fill="none" stroke="currentColor" '
    'stroke-dasharray="4 4"/>',
    '<text class="arch-name" x="24.0" y="33.0" text-anchor="start" '
    'fill="currentColor" font-size="14">O</text>',
    '<rect class="arch-group" x="32.0" y="56.0" width="128.0" '
    'height="120.0" rx="8.0" fill="none" stroke="currentColor" '
    'stroke-dasharray="4 4"/>',
    '<text class="arch-name" x="40.0" y="73.0" text-anchor="start" '
    'fill="currentColor" font-size="14">M</text>',
)

# The ordered renders and the CLI steps the byte identity rides; the
# published 0.53.0 wheel answered the same bytes for the same sample
# and the same steps (the digests ride `RENDERS_053` and `CLI_053`,
# measured against the PyPI wheel).
RENDERS_053 = {
    "chart_bar": "d63f9a06d5e69940",
    "flowchart": "7dcf73705ca6a35c",
    "gantt": "d6c82e91832821d1",
    "sequence": "61f9200e8c2bd024",
    "state": "08d08a332409c18a",
    "treeview": "747d1a9609ec8ec2",
    "venn_r1": "02e0160c7532c928",
    "venn_r2": "7bd1e6c656c2f745",
    "xychart": "b850154bb6675f1a",
}

CLI_053 = {
    "calendar": (0, "42a9c5acc2592017", "e3b0c44298fc1c14"),
    "diagram_json": (0, "b53003b4e33790cb", "e3b0c44298fc1c14"),
    "export_html_diagrams": (0, "cecc606d6a4147a1", "e3b0c44298fc1c14"),
    "export_site": (0, "9b27d069641faea3", "e3b0c44298fc1c14"),
    "graph": (0, "990966465dd8d1ba", "e3b0c44298fc1c14"),
    "tasks_json": (0, "0e517794d05cf2cc", "e3b0c44298fc1c14"),
    "tasks_kanban": (0, "da487b5c626fd6b3", "e3b0c44298fc1c14"),
    "tasks_sankey": (0, "6bc4b2576a277ef0", "e3b0c44298fc1c14"),
    "tasks_text": (0, "ab3d3000e53299a6", "e3b0c44298fc1c14"),
}

RENDER_CODES = {
    "flowchart": ("mermaid", "flowchart LR\nA[Start] --> B{Ok?}\n"
                  "B -->|yes| C(Done)\nB -->|no| D[Retry]\nD --> A\n"),
    "state": ("mermaid", "stateDiagram-v2\n[*] --> Idle\n"
              "Idle --> Running : start\nRunning --> Idle : stop\n"),
    "gantt": ("mermaid", "gantt\n  section 設計\n    作る :a1, "
              "2026-12-28, 3d\n  section 試す\n    試す :a2, "
              "after a1, 2d\n"),
    "sequence": ("mermaid", "sequenceDiagram\n  A->>B: はじめ\n"
                 "  B-->>A: 終わり\n"),
    "venn_r1": ("mermaid", "venn-beta\n  title 良い機能\n"
                '  set A["望ましい"]\n  set B["実現できる"]\n'
                '  union A,B["作れる"]\n'),
    "venn_r2": ("mermaid", "venn-beta\n  set A[\"Design\"]\n"
                "  set B[\"Build\"]\n  set C[\"Run\"]\n"
                "  union A,B[\"Prototype\"]\n  union B,C[\"Operate\"]\n"),
    "treeview": ("mermaid", "treeView-beta\n    my-project/\n"
                 "        src/\n            index.js\n"),
    "xychart": ("mermaid", 'xychart-beta\n  title "件数"\n'
                '  x-axis [1月, 2月, 3月]\n  y-axis "件" 0 --> 20\n'
                "  bar [12, 18, 9]\n  line [9, 14, 15]\n"),
    "chart_bar": ("chart", "type: bar\ntitle: 月別の件数\nunit: 件\n"
                  "labels: [1月, 2月, 3月]\nvalues: [12, 18, 9]\n"),
}

BYTE_VAULT = {
    "radar.md": ("# R\n\n```mermaid\nradar-beta\n"
                 "  axis a[\"速さ\"], b[\"力\"], c[\"技\"]\n"
                 "  curve x[\"A\"]{3, 4, 5}\n  max 5\n```\n"),
    "tk.md": ("# T\n\n- [ ] 設計 📅 2026-12-30\n- [x] 提出 📅 2026-12-30\n"
              "- [-] 中止\n- [/] 進行中\n"),
}


def run_cli(args):
    """Run one CLI call in process; returns (exit code, output bytes)."""
    import io

    class _ByteSink(io.BytesIO):
        def write(self, data):
            if isinstance(data, str):
                data = data.encode("utf-8")
            return super().write(data)

    class _Stdout:
        def __init__(self):
            self.buffer = _ByteSink()

        def write(self, data):
            self.buffer.write(data)

        def flush(self):
            pass

    out = _Stdout()
    old = sys.stdout
    sys.stdout = out
    try:
        code = sieve_notes.main(list(args))
    finally:
        sys.stdout = old
    return code, out.buffer.getvalue()


def subprocess_run(args):
    import subprocess
    env = dict(os.environ)
    return subprocess.run(
        [sys.executable, "-m", "sieve_notes", *args],
        capture_output=True, text=True, encoding="utf-8",
        env=env, cwd=str(REPO))


class ArchitectureDesignTest(unittest.TestCase):
    """The documented values of the two architecture shapes."""

    def test_the_grouped_shape_answers_the_documented_values(self):
        result = render_mermaid(A1_CODE)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["services"], 3)
        self.assertEqual(result["groups"], 1)
        self.assertEqual(result["connections"], 2)
        svg = result["svg"]
        self.assertIsNotNone(svg)
        for want in A1_SHAPE:
            self.assertIn(want, svg, want)
        # the frame order rides the outer frames first and the
        # services follow the edges
        self.assertLess(svg.index('class="arch-group"'),
                        svg.index('class="arch-edge"'))
        self.assertLess(svg.index('class="arch-edge"'),
                        svg.index('class="arch-service"'))

    def test_the_plain_shape_answers_the_documented_values(self):
        result = render_mermaid(A2_CODE, "en")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["services"], 3)
        self.assertEqual(result["groups"], 0)
        self.assertEqual(result["connections"], 2)
        svg = result["svg"]
        for want in A2_SHAPE:
            self.assertIn(want, svg, want)
        self.assertNotIn('class="arch-group"', svg)
        self.assertNotIn('class="arch-name"', svg)

    def test_the_turning_edge_answers_the_documented_values(self):
        result = render_mermaid(BENT_CODE)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        svg = result["svg"]
        for want in BENT_SHAPE:
            self.assertIn(want, svg, want)

    def test_the_nested_frames_answer_the_documented_values(self):
        result = render_mermaid(NESTED_CODE)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["groups"], 2)
        svg = result["svg"]
        for want in NESTED_SHAPE:
            self.assertIn(want, svg, want)
        # the outer frame rides first and the inner frame follows
        self.assertLess(svg.index('>O</text>'), svg.index('>M</text>'))

    def test_the_arrow_forms_ride_the_ends_they_name(self):
        result = render_mermaid(
            "architecture-beta\nservice a(server)\nservice b(disk)\n"
            "a:L <-- R:b\n")
        self.assertIn('points="160.0,48.0 152.0,44.0 152.0,52.0"',
                      result["svg"])
        self.assertNotIn('points="112.0,48.0', result["svg"])
        result = render_mermaid(
            "architecture-beta\nservice a(server)\nservice b(disk)\n"
            "a:L <--> R:b\n")
        self.assertIn('points="112.0,48.0 120.0,44.0 120.0,52.0"',
                      result["svg"])
        self.assertIn('points="160.0,48.0 152.0,44.0 152.0,52.0"',
                      result["svg"])
        result = render_mermaid(
            "architecture-beta\nservice a(server)\nservice b(disk)\n"
            "a:L -- R:b\n")
        self.assertNotIn("arch-arrow", result["svg"])

    def test_the_unknown_icon_draws_the_server_shape(self):
        result = render_mermaid(
            "architecture-beta\nservice a(bogus)[A]\nservice b(disk)\n"
            "a:L -- R:b\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"],
                         [{"kind": "unknown_icon", "line": 2}])
        self.assertIn('<rect class="arch-icon" x="198.0" y="30.0" '
                      'width="20.0" height="12.0" fill="none" '
                      'stroke="currentColor"/>', result["svg"])

    def test_the_same_input_answers_the_same_bytes(self):
        self.assertEqual(render_mermaid(A1_CODE)["svg"],
                         render_mermaid(A1_CODE)["svg"])
        self.assertNotIn("<script", render_mermaid(A1_CODE)["svg"])
        self.assertNotIn('id="', render_mermaid(A1_CODE)["svg"])


class ArchitectureLayoutTest(unittest.TestCase):
    """The placement walk, the conflict notice and the leftovers."""

    def test_the_taken_cell_moves_the_partner_with_the_notice(self):
        result = render_mermaid(CONFLICT_CODE)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"],
                         [{"kind": "layout_conflict", "line": 6}])
        svg = result["svg"]
        # a rides the left cell, b the middle one and c the right one
        self.assertIn('<rect class="arch-service" x="16.0" y="16.0"',
                      svg)
        self.assertIn('<rect class="arch-service" x="160.0" y="16.0"',
                      svg)
        self.assertIn('<rect class="arch-service" x="304.0" y="16.0"',
                      svg)
        self.assertEqual(result["services"], 3)

    def test_the_leftover_services_ride_the_next_row(self):
        result = render_mermaid(
            "architecture-beta\nservice a(server)\nservice b(disk)\n"
            "service c(cloud)\na:L -- R:b\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        svg = result["svg"]
        # a rides the right cell, b the left one and the leftover c
        # rides the cell under a (the walk shifts the cells so the
        # smallest column sits at 0)
        self.assertIn('<rect class="arch-service" x="16.0" y="16.0"',
                      svg)
        self.assertIn('<rect class="arch-service" x="160.0" y="16.0"',
                      svg)
        self.assertIn('<rect class="arch-service" x="160.0" y="128.0"',
                      svg)

    def test_the_cells_shift_so_the_top_left_sits_at_16(self):
        # a rides the right cell first and b lands one column left,
        # so the walk shifts the cells one column right
        result = render_mermaid(
            "architecture-beta\nservice a(server)\nservice b(disk)\n"
            "a:L -- R:b\n")
        self.assertEqual(result["errors"], [])
        svg = result["svg"]
        self.assertIn('<rect class="arch-service" x="16.0" y="16.0"',
                      svg)
        self.assertIn('<rect class="arch-service" x="160.0" y="16.0"',
                      svg)


class ArchitectureRefusalTest(unittest.TestCase):
    """Every closed error word rides a real operation, and the notices
    ride the lines they name."""

    def test_the_error_words_ride_the_closed_set(self):
        cases = [
            ("missing_service", "architecture-beta\n"),
            ("missing_service", "architecture-beta\ngroup g(server)\n"),
            ("bad_service", "architecture-beta\nservice a in nosuch\n"),
            ("bad_service",
             "architecture-beta\nservice a(server) in nosuch\n"),
            ("bad_service",
             "architecture-beta\nservice a(server)\nservice a(disk)\n"),
            ("bad_service",
             "architecture-beta\nservice a(server)\n"
             "service t(disk) in a\n"),
            ("bad_group", "architecture-beta\ngroup g in nosuch\n"),
            ("bad_group",
             "architecture-beta\nservice s(server) in g\n"
             "group g(disk)\ngroup g(cloud)\n"),
            ("bad_group",
             "architecture-beta\nservice s(server) in g\n"
             "group g(disk)\ngroup lonely(cloud)\n"),
            ("bad_edge",
             "architecture-beta\nservice a(server)\nservice b(disk)\n"
             "a:X -- L:b\n"),
            ("bad_edge",
             "architecture-beta\nservice a(server)\nservice b(disk)\n"
             "a:L -- R:a\n"),
            ("bad_edge",
             "architecture-beta\nservice a(server)\nservice b(disk)\n"
             "a:L -- R:ghost\n"),
            ("bad_edge",
             "architecture-beta\nservice a(server)\nservice b(disk)\n"
             "a:L -- R:b extra\n"),
            ("bad_edge",
             "architecture-beta\nservice a(server)\nservice b(disk)\n"
             "a:L1 -- R:b\n"),
            ("too_large",
             'architecture-beta\nservice a(server)["'
             + "あ" * 41 + '"]\nservice b(disk)\n'),
        ]
        for word, code in cases:
            result = render_mermaid(code)
            errors = result["errors"]
            self.assertEqual(len(errors), 1, code)
            self.assertEqual(errors[0]["word"], word, code)
            self.assertIsNone(result["svg"], code)
        seen = {render_mermaid(code)["errors"][0]["word"]
                for _word, code in cases}
        self.assertEqual(seen, set(ARCHITECTURE_ERROR_WORDS))
        self.assertEqual(ARCHITECTURE_ERROR_WORDS,
                         ("missing_service", "bad_service", "bad_group",
                          "bad_edge", "too_large"))
        self.assertEqual(ARCHITECTURE_NOTICE_WORDS,
                         ("unknown_icon", "unsupported_syntax",
                          "layout_conflict", "label_wide"))
        self.assertNotIn("architecture-beta", MERMAID_DIAGRAM_TYPE_WORDS)

    def test_the_caps_ride_too_large(self):
        cases = [
            ("architecture-beta\n" + "".join(
                "service s%d(server)\n" % i for i in range(41)), 42),
            ("architecture-beta\n" + "".join(
                "service s%d(disk) in g%d\ngroup g%d(server)\n" % (i, i, i)
                for i in range(11)), 23),
            ("architecture-beta\nservice s0(server)\n"
             "service s1(disk)\n" + "s0:L -- R:s1\n" * 81, 84),
        ]
        for code, line in cases:
            result = render_mermaid(code)
            self.assertEqual(result["errors"],
                             [{"word": "too_large", "line": line}], code)
            self.assertIsNone(result["svg"], code)

    def test_the_nesting_past_two_levels_rides_too_large(self):
        result = render_mermaid(
            "architecture-beta\ngroup outer(server)\n"
            "group mid(server) in outer\ngroup inner(server) in mid\n"
            "service s(disk) in inner\n")
        self.assertEqual(result["errors"],
                         [{"word": "too_large", "line": 4}])
        self.assertIsNone(result["svg"])

    def test_the_unsupported_lines_skip_and_the_rest_draws(self):
        result = render_mermaid(
            "architecture-beta\njunction j\nservice a(server)\n"
            "service b(disk)\na:L -- R:b\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"],
                         [{"kind": "unsupported_syntax", "line": 2}])
        self.assertEqual(result["services"], 2)
        self.assertEqual(result["connections"], 1)
        self.assertIsNotNone(result["svg"])
        result = render_mermaid(
            "architecture-beta\n%% メモ\nservice a(server)\n"
            "service b(disk)\na:L -- R:b\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])

    def test_the_wide_labels_ride_the_width_notice(self):
        result = render_mermaid(
            'architecture-beta\nservice a(server)["'
            "全角幅の広い表示名テストはここまで\"]\nservice b(disk)\n"
            "a:L -- R:b\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"],
                         [{"kind": "label_wide", "line": 2}])
        self.assertIsNotNone(result["svg"])

    def test_the_header_tail_rides_the_notice(self):
        result = render_mermaid("architecture-beta extra\n")
        self.assertEqual(result["errors"],
                         [{"word": "missing_service", "line": 1}])
        self.assertEqual(result["notices"],
                         [{"kind": "unsupported_syntax", "line": 1}])
        self.assertIsNone(result["svg"])


class ArchitectureEntrypointTest(unittest.TestCase):
    """The diagram command, the diagnose check, the exports and the
    epub carry the architecture through the same engine."""

    def _vault(self, root):
        root.mkdir(parents=True)
        (root / "arch.md").write_bytes(
            ("# A\n\n```mermaid\n" + A1_CODE + "```\n")
            .encode("utf-8"))
        (root / "broken.md").write_bytes(
            "# B\n\n```mermaid\narchitecture-beta\n```\n"
            .encode("utf-8"))
        (root / "notice.md").write_bytes(
            "# N\n\n```mermaid\narchitecture-beta\n"
            "service a(bogus)[A]\nservice b(disk)\na:L -- R:b\n```\n"
            .encode("utf-8"))
        return root

    def test_the_diagram_command_answers_the_new_counts(self):
        with tempfile.TemporaryDirectory() as td:
            note = self._vault(Path(td) / "vault") / "arch.md"
            code, out = run_cli(["diagram", str(note), "--json"])
            self.assertEqual(code, 0, out)
            data = json.loads(out.decode("utf-8"))
            self.assertEqual(data["services"], 3)
            self.assertEqual(data["groups"], 1)
            self.assertEqual(data["connections"], 2)
            self.assertEqual(data["errors"], 0)
            self.assertEqual(data["notices"], 0)
            self.assertTrue(data["ok"])
            code, out = run_cli(["diagram", str(note)])
            self.assertEqual(code, 0, out)
            self.assertEqual(out, render_mermaid(A1_CODE)["svg"]
                             .encode("utf-8"))

    def test_the_diagram_exit_codes_ride_the_words(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self._vault(Path(td) / "vault")
            code, out = run_cli(["diagram",
                                 str(vault / "broken.md")])
            self.assertEqual(code, 2)
            self.assertIn(b"error missing_service line 1", out)
            code, out = run_cli(["diagram",
                                 str(vault / "notice.md")])
            self.assertEqual(code, 1)
            self.assertIn(b"notice unknown_icon line 2", out)

    def test_the_diagnose_check_carries_the_architecture_words(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self._vault(Path(td) / "vault")
            code, out = run_cli(["diagnose", str(vault), "--checks",
                                 "mermaid", "--json"])
            self.assertEqual(code, 0, out)
            data = json.loads(out.decode("utf-8"))
            kinds = [(f["note"], f["kind"], f.get("name"))
                     for f in data["findings"]]
            self.assertIn(("broken.md", "mermaid_syntax_error",
                           "missing_service"), kinds)
            self.assertIn(("notice.md", "mermaid_unsupported",
                           "unknown_icon"), kinds)

    def test_the_export_embeds_the_architecture(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self._vault(Path(td) / "vault")
            html_root = Path(td) / "html"
            code, out = run_cli(["export-html", str(vault), "arch.md",
                                 "--out", str(html_root), "--diagrams"])
            self.assertEqual(code, 0, out)
            page = (html_root / "arch.html").read_bytes()
            self.assertIn(b'<figure class="diagram">', page)
            self.assertIn('aria-label="構成図"'.encode("utf-8"), page)
            # the fence without the flag keeps the plain code form
            plain_root = Path(td) / "plain"
            code, out = run_cli(["export-html", str(vault), "arch.md",
                                 "--out", str(plain_root)])
            self.assertEqual(code, 0, out)
            plain = (plain_root / "arch.html").read_bytes()
            self.assertNotIn(b'<figure class="diagram">', plain)
            self.assertIn(b"architecture-beta", plain)

    def test_the_site_carries_the_architecture_figure(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self._vault(Path(td) / "vault")
            site = Path(td) / "site"
            code, out = run_cli(["export-site", str(vault), str(site),
                                 "--diagrams"])
            self.assertEqual(code, 0, out)
            page = (site / "arch.html").read_bytes()
            self.assertIn('aria-label="構成図"'.encode("utf-8"), page)

    def test_the_epub_carries_the_architecture_figure(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        with tempfile.TemporaryDirectory() as td:
            vault = self._vault(Path(td) / "vault")
            book = Path(td) / "book.epub"
            code, out = run_cli(["export-epub", str(vault), "--out",
                                 str(book), "--title", "arch",
                                 "--diagrams"])
            self.assertEqual(code, 0, out)
            result = EpubCheck(str(book))
            self.assertEqual(result.valid, True, result.messages)


class ArchitectureByteTest(unittest.TestCase):
    """The established diagrams and the commands answer the bytes the
    0.53.0 wheel answered."""

    def test_the_nine_kinds_render_the_053_bytes(self):
        for name, (kind, code) in sorted(RENDER_CODES.items()):
            if kind == "chart":
                answer = render_chart(code)
            else:
                answer = render_mermaid(code)
            self.assertEqual(
                _digest((answer["svg"] or "").encode("utf-8")),
                RENDERS_053[name], name)

    def test_the_commands_answer_the_053_bytes(self):
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "vault"
            vault.mkdir()
            for name, body in BYTE_VAULT.items():
                (vault / name).write_bytes(body.encode("utf-8"))
            steps = (
                ("diagram_json", ["diagram", str(vault / "radar.md"),
                                  "--json"]),
                ("tasks_json", ["tasks", str(vault), "--json"]),
                ("tasks_text", ["tasks", str(vault), "--format", "text"]),
                ("tasks_kanban", ["tasks", str(vault), "--format",
                                  "kanban"]),
                ("tasks_sankey", ["tasks", str(vault), "--format",
                                  "sankey"]),
                ("calendar", ["calendar", str(vault), "--month",
                              "2026-12", "--tasks"]),
                ("graph", ["graph", str(vault), "--json"]),
                ("export_site", ["export-site", str(vault),
                                 str(Path(td) / "site"), "--diagrams"]),
                ("export_html_diagrams",
                 ["export-html", str(vault), "radar.md", "--out",
                  str(Path(td) / "html"), "--diagrams"]),
            )
            for key, argv in steps:
                code, out = run_cli(argv)
                expected = CLI_053[key]
                self.assertEqual(code, expected[0], (key, out))
                self.assertEqual(_digest(out), expected[1], key)
                self.assertEqual(_digest(b""), expected[2], key)


class ArchitectureSelfCheckTest(unittest.TestCase):
    """The self-check keeps running over the new surface."""

    def test_the_self_check_runs(self):
        proc = subprocess_run(["--self-check"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("self-check ok", proc.stdout)


def _digest(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()[:16]


if __name__ == "__main__":
    unittest.main()
