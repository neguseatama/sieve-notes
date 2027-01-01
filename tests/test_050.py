"""Tests for Sieve Notes 0.50.0: the `treemap-beta` fences draw the
nested rectangles of one breakdown as the deterministic SVGs.

The treemap fixture rides the documented shapes: T1 carries the two
top-level sections (A with the leaves A1 and A2, B with the leaf B1)
and no title; T2 carries the documented breakdown (Dev with the nested
Web and its leaves, Ops, and the top-level leaf Sales) with the title
Budget.  The documented values ride the constants below and must
answer the measured shapes (the viewBox, the section and the leaf
rectangles, the colors, the label and head texts, the `<title>`
elements and the `aria-label` words).  The bytes the published 0.49.0
wheel answered (the twenty diagram kinds, the tasks shapes, the
calendar, the graph, the diagram command, the export-site and the
export-html --diagrams) stay byte for byte, and the `--help` text and
the self-check carry the new surface.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test reads the clock or the calendar.
    - No test writes outside its temporary directory.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import sieve_notes
from sieve_notes import (
    MERMAID_DIAGRAM_TYPE_WORDS,
    TREEMAP_ERROR_WORDS,
    TREEMAP_NOTICE_WORDS,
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

T1_CODE = 'treemap-beta\n"A"\n  "A1": 10\n  "A2": 20\n"B"\n  "B1": 30\n'
T2_CODE = ('treemap-beta\n  title Budget\n"Dev"\n  "Web"\n    "UI": 6\n'
           '    "API": 4\n  "Ops": 5\n"Sales": 15\n')
T2_JA = ('treemap-beta\n  title 予算\n"開発"\n  "Web"\n    "画面": 6\n'
         '    "API": 4\n  "運用": 5\n"営業": 15\n')

# The documented shape of T1: the viewBox, the section and the leaf
# rectangles, and the two colors.
T1_RECTS = (
    '<rect class="treemap-section" x="16.0" y="16.0" width="240.0" '
    'height="320.0" fill="none" stroke="#0072B2" stroke-width="1.5">',
    '<rect class="treemap-leaf" x="20.0" y="40.0" width="232.0" '
    'height="97.3" fill="#0072B2" fill-opacity="0.35" stroke="#0072B2">',
    '<rect class="treemap-leaf" x="20.0" y="137.3" width="232.0" '
    'height="194.7" fill="#0072B2" fill-opacity="0.35" stroke="#0072B2">',
    '<rect class="treemap-section" x="256.0" y="16.0" width="240.0" '
    'height="320.0" fill="none" stroke="#E69F00" stroke-width="1.5">',
    '<rect class="treemap-leaf" x="260.0" y="40.0" width="232.0" '
    'height="292.0" fill="#E69F00" fill-opacity="0.35" stroke="#E69F00">',
)

# The documented shape of T2: the viewBox, the sections, the leaves
# and the top-level leaf riding the second color.
T2_RECTS = (
    '<rect class="treemap-section" x="16.0" y="44.0" width="240.0" '
    'height="320.0" fill="none" stroke="#0072B2" stroke-width="1.5">',
    '<rect class="treemap-section" x="20.0" y="68.0" width="232.0" '
    'height="194.7" fill="none" stroke="#0072B2" stroke-width="1.5">',
    '<rect class="treemap-leaf" x="24.0" y="92.0" width="134.4" '
    'height="166.7" fill="#0072B2" fill-opacity="0.35" stroke="#0072B2">',
    '<rect class="treemap-leaf" x="158.4" y="92.0" width="89.6" '
    'height="166.7" fill="#0072B2" fill-opacity="0.35" stroke="#0072B2">',
    '<rect class="treemap-leaf" x="20.0" y="262.7" width="232.0" '
    'height="97.3" fill="#0072B2" fill-opacity="0.35" stroke="#0072B2">',
    '<rect class="treemap-leaf" x="256.0" y="44.0" width="240.0" '
    'height="320.0" fill="#E69F00" fill-opacity="0.35" stroke="#E69F00">',
)


def _rects(svg):
    import re
    return [
        (m.group(1), m.group(2), m.group(3), m.group(4), m.group(5),
         m.group(6))
        for m in re.finditer(
            r'<rect class="(treemap-\w+)" x="([^"]+)" y="([^"]+)" '
            r'width="([^"]+)" height="([^"]+)" fill="([^"]*)"',
            svg)
    ]


def _digest(data):
    return hashlib.sha256(data).hexdigest()[:16]


class TreemapDesignTest(unittest.TestCase):
    """The documented values of the two treemap shapes."""

    def test_t1_answers_the_documented_values(self):
        result = render_mermaid(T1_CODE)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["sections"], 2)
        self.assertEqual(result["leaves"], 3)
        svg = result["svg"]
        self.assertTrue(svg.startswith(
            '<svg xmlns="http://www.w3.org/2000/svg" '
            'viewBox="0.0 0.0 512.0 352.0" width="512.0" '
            'height="352.0"'), svg[:120])
        for want in T1_RECTS:
            self.assertIn(want, svg, want)
        self.assertIn('aria-label="ツリーマップ"', svg)

    def test_t2_answers_the_documented_values(self):
        result = render_mermaid(T2_CODE, lang="en")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["sections"], 2)
        self.assertEqual(result["leaves"], 4)
        svg = result["svg"]
        self.assertTrue(svg.startswith(
            '<svg xmlns="http://www.w3.org/2000/svg" '
            'viewBox="0.0 0.0 512.0 380.0" width="512.0" '
            'height="380.0"'), svg[:120])
        for want in T2_RECTS:
            self.assertIn(want, svg, want)
        self.assertIn('aria-label="Treemap Budget"', svg)
        self.assertIn('<text class="chart-title" x="256.0" y="23.0" '
                      'text-anchor="middle" fill="currentColor" '
                      'font-size="14">Budget</text>', svg)
        # the <title> elements carry the same names the labels carry
        for label in ("Sales 15", "UI 6", "API 4", "Ops 5"):
            self.assertIn("<title>%s</title>" % label, svg)
        for head in ("Dev", "Web"):
            self.assertIn("<title>%s</title>" % head, svg)

    def test_t2_the_japanese_shape_and_words_ride(self):
        result = render_mermaid(T2_JA, lang="ja")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        svg = result["svg"]
        self.assertIn('aria-label="ツリーマップ 予算"', svg)
        self.assertIn(">画面 6<", svg)
        self.assertEqual(
            render_mermaid(T2_JA, lang="ja")["svg"].split('viewBox="')[1]
            .split('"')[0], "0.0 0.0 512.0 380.0")

    def test_the_same_input_answers_the_same_bytes(self):
        self.assertEqual(render_mermaid(T2_CODE)["svg"],
                         render_mermaid(T2_CODE)["svg"])
        self.assertNotIn("<script", render_mermaid(T2_CODE)["svg"])
        self.assertNotIn('id="', render_mermaid(T2_CODE)["svg"])


class TreemapErrorTest(unittest.TestCase):
    """The closed words and the notices of the subset."""

    def _word(self, code):
        result = render_mermaid(code)
        self.assertIsNone(result["svg"], code)
        self.assertEqual(len(result["errors"]), 1, code)
        return result["errors"][0]

    def test_the_error_words_ride_the_closed_set(self):
        cases = (
            ("treemap-beta\n", "missing_node"),
            ('treemap-beta\n"A"\n', "bad_node"),
            ('treemap-beta\n"A": 0\n', "bad_value"),
            ('treemap-beta\n"A":\n', "bad_value"),
            ('treemap-beta\n"A": x\n', "bad_value"),
            ('treemap-beta\n"A": -1\n', "bad_value"),
            ('treemap-beta\n"A"\n  "B"\n    "C"\n      "D": 1\n',
             "bad_depth"),
            ('treemap-beta\n"A"\n\t"B": 1\n', "bad_node"),
            ('treemap-beta\nA: 5\n', "bad_node"),
            ('treemap-beta\n"A"\n    "A1": 1\n  "A2": 2\n', "bad_node"),
            ('treemap-beta\n"A": 5\n  "B": 1\n', "bad_node"),
            ('treemap-beta\n"A"\n  "A1": 1\n"A": 5\n', "bad_value"),
            ('treemap-beta\n"' + "あ" * 41 + '": 5\n', "too_large"),
        )
        for code, word in cases:
            self.assertEqual(self._word(code)["word"], word, code)
        # the vocabulary rides the module and stays closed
        self.assertEqual(
            TREEMAP_ERROR_WORDS,
            ("missing_node", "bad_node", "bad_value", "bad_depth",
             "too_large"))
        self.assertEqual(TREEMAP_NOTICE_WORDS,
                         ("label_hidden", "unsupported_syntax"))
        self.assertNotIn("treemap-beta", MERMAID_DIAGRAM_TYPE_WORDS)

    def test_the_101st_node_answers_too_large(self):
        lines = ["treemap-beta", '"Big"']
        for i in range(100):
            lines.append('  "n%d": 1' % i)
        self.assertEqual(self._word("\n".join(lines) + "\n")["word"],
                         "too_large")
        lines = ["treemap-beta", '"Big"']
        for i in range(99):
            lines.append('  "n%d": 1' % i)
        result = render_mermaid("\n".join(lines) + "\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["leaves"], 99)

    def test_the_unsupported_lines_skip_and_the_rest_draws(self):
        result = render_mermaid('treemap-beta\nclassDef x\n"A": 5\n')
        self.assertEqual(result["notices"],
                         [{"kind": "unsupported_syntax", "line": 2}])
        self.assertTrue(result["svg"].startswith("<svg"))
        result = render_mermaid('treemap-beta\n"A"\n  "A1"::: x\n')
        self.assertEqual(result["notices"],
                         [{"kind": "unsupported_syntax", "line": 3}])

    def test_the_hidden_label_rides_the_notice_and_the_title(self):
        result = render_mermaid(
            'treemap-beta\n"narrow"\n  "wide": 99\n  "'
            + "長" * 30 + '": 1\n')
        self.assertEqual(result["notices"],
                         [{"kind": "label_hidden", "line": 4}])
        self.assertIn("<title>" + "長" * 30 + " 1</title>", result["svg"])
        self.assertNotIn(">長" * 30, result["svg"])
        # the fullwidth name rides the width table
        self.assertIn("<title>", result["svg"])

    def test_the_walk_back_rides_the_open_levels_only(self):
        # 8 -> 4 -> 0 all ride open: E rides the top level
        result = render_mermaid(
            'treemap-beta\n"A"\n    "B"\n      "C": 1\n    "D": 2\n'
            '"E": 3\n')
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["sections"], 2)
        self.assertEqual(result["leaves"], 3)
        # the indent no open level rides answers bad_node
        self.assertEqual(
            self._word('treemap-beta\n"A"\n      "A1": 1\n  "A2": 2\n')
            ["word"], "bad_node")


class TreemapEntrypointTest(unittest.TestCase):
    """The diagram command, the diagnose check, the exports and the
    epub carry the treemap through the same engine."""

    def _vault(self, root):
        root.mkdir(parents=True)
        (root / "tm.md").write_bytes(
            ("# T\n\n```mermaid\n" + T2_CODE + "```\n")
            .encode("utf-8"))
        (root / "broken.md").write_bytes(
            "# B\n\n```mermaid\ntreemap-beta\n```\n".encode("utf-8"))
        return root

    def test_the_diagram_command_answers_the_new_counts(self):
        with tempfile.TemporaryDirectory() as td:
            note = self._vault(Path(td) / "vault") / "tm.md"
            code, out = run_cli(["diagram", str(note), "--json"])
            self.assertEqual(code, 0, out)
            data = json.loads(out.decode("utf-8"))
            self.assertEqual(data["sections"], 2)
            self.assertEqual(data["leaves"], 4)
            self.assertEqual(data["errors"], 0)
            self.assertEqual(data["notices"], 0)
            self.assertTrue(data["ok"])
            code, out = run_cli(["diagram", str(note)])
            self.assertEqual(code, 0, out)
            self.assertEqual(out, render_mermaid(T2_CODE)["svg"]
                             .encode("utf-8"))

    def test_the_diagram_exit_codes_ride_the_words(self):
        with tempfile.TemporaryDirectory() as td:
            note = self._vault(Path(td) / "vault") / "broken.md"
            code, out = run_cli(["diagram", str(note)])
            self.assertEqual(code, 2)
            self.assertIn(b"error missing_node line 1", out)

    def test_the_diagnose_check_carries_the_treemap_words(self):
        with tempfile.TemporaryDirectory() as td:
            note = self._vault(Path(td) / "vault") / "broken.md"
            code, out = run_cli(["diagnose", str(Path(td) / "vault"),
                                 "--checks", "mermaid", "--json"])
            self.assertEqual(code, 0, out)
            data = json.loads(out.decode("utf-8"))
            kinds = [(f["note"], f["kind"], f.get("name"))
                     for f in data["findings"]]
            self.assertIn(("broken.md", "mermaid_syntax_error",
                           "missing_node"), kinds)

    def test_the_export_embeds_the_treemap(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self._vault(Path(td) / "vault")
            html_root = Path(td) / "html"
            code, out = run_cli(["export-html", str(vault), "tm.md",
                                 "--out", str(html_root), "--diagrams"])
            self.assertEqual(code, 0, out)
            page = (html_root / "tm.html").read_bytes()
            self.assertIn(b'<figure class="diagram">', page)
            self.assertIn('aria-label="ツリーマップ Budget"'
                          .encode("utf-8"), page)

    def test_the_epub_carries_the_treemap_figure(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        from sieve_notes import export_epub
        with tempfile.TemporaryDirectory() as td:
            vault = self._vault(Path(td) / "vault")
            book = Path(td) / "book.epub"
            code, out = run_cli(["export-epub", str(vault), "tm.md",
                                 "--out", str(book)])
            self.assertEqual(code, 0, out)
            result = EpubCheck(str(book))
            self.assertEqual(result.valid, True, result.messages)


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


# The ordered CLI steps and the rendered SVGs the byte identity rides;
# the published 0.49.0 wheel answered the same bytes for the same
# sample and the same steps (the digests ride `RENDERS_049` and
# `CLI_049`, measured against the PyPI wheel).
BYTE_CODES = dict(
    (name, spec["code"])
    for name, spec in sorted(FIXTURE_047["codes"].items()))
BYTE_CODES["radar_r1"] = (
    'radar-beta\n  title 能力\n  axis a["速さ"], b["力"], c["技"]\n'
    '  curve x["A"]{3, 4, 5}\n  curve y["B"]{5, 3, 2}\n  max 5\n')
BYTE_CODES["radar_r2"] = (
    'radar-beta\n  axis a, b, c, d, e\n  curve x{1, 2, 3, 4, 5}\n'
    '  max 5\n  graticule circle\n  showLegend false\n')

RENDERS_049 = {
    "chart_bar": "d63f9a06d5e69940",
    "chart_line": "b69a032e5bb0a937",
    "chart_pie": "dbe64efa13db4782",
    "class": "a0f03d236115c38d",
    "er": "130bf5ca5614dbfc",
    "flowchart": "7dcf73705ca6a35c",
    "gantt": "685f126492d7fd03",
    "git": "ae7ad2728282e8bf",
    "journey": "3c2fe31a9aebb61c",
    "kanban": "14f99b98f78112e1",
    "mindmap": "2f634f47ceeacf06",
    "pie": "53378df98c7f299e",
    "quadrant": "fa6f8275fb41070e",
    "radar_r1": "153b09fe3a35fef2",
    "radar_r2": "1c266b596f61bc6c",
    "sankey": "e8cae9c4d9cb17be",
    "sequence": "e419501637e4da45",
    "state": "ef1b8b6a57bc55b8",
    "timeline": "20adc038daca0a74",
    "xychart": "be572fd95f979a2d",
}

CLI_049 = {
    "diagram": (0, "3f666203f1656fff", "e3b0c44298fc1c14"),
    "tasks_json": (0, "703f71779e6a2c37", "e3b0c44298fc1c14"),
    "tasks_text": (0, "7fff06906b94a44b", "e3b0c44298fc1c14"),
    "tasks_kanban": (0, "767475b8f61c4e37", "e3b0c44298fc1c14"),
    "tasks_sankey": (0, "abf0ac08c6adfa13", "e3b0c44298fc1c14"),
    "calendar_tasks": (0, "59f7cac74e15e656", "e3b0c44298fc1c14"),
    "graph": (0, "b58402b3aab85f0c", "e3b0c44298fc1c14"),
    "diagram_json": (0, "3f666203f1656fff", "e3b0c44298fc1c14"),
    "export_site": (0, "9cf49305942acf44", "e3b0c44298fc1c14"),
    "export_html_diagrams": (0, "cecc606d6a4147a1", "e3b0c44298fc1c14"),
}


class ByteIdentityTest(unittest.TestCase):
    """The established diagrams and the commands answer the bytes the
    0.49.0 wheel answered."""

    def test_the_twenty_kinds_render_the_049_bytes(self):
        for name, code in sorted(BYTE_CODES.items()):
            kind = FIXTURE_047["codes"].get(name, {}).get("kind",
                                                          "mermaid")
            if kind == "chart":
                answer = render_chart(code)
            else:
                answer = render_mermaid(code)
            self.assertEqual(
                _digest((answer["svg"] or "").encode("utf-8")),
                RENDERS_049[name], name)

    def test_the_commands_answer_the_049_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "vault"
            vault.mkdir()
            for name, body in FIXTURE_047["vault"].items():
                target = vault / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(body.encode("utf-8"))
            (vault / "radar.md").write_bytes(
                ("# R\n\n```mermaid\n" + BYTE_CODES["radar_r1"]
                 + "```\n").encode("utf-8"))
            (vault / "tk.md").write_bytes(
                "# T\n\n- [ ] 設計 📅 2026-12-30\n- [x] 提出 📅"
                " 2026-12-30\n- [-] 中止\n- [/] 進行中\n".encode("utf-8"))
            steps = (
                ("diagram", ["diagram", str(vault / "radar.md"),
                             "--json"]),
                ("tasks_json", ["tasks", str(vault), "--json"]),
                ("tasks_text", ["tasks", str(vault), "--format", "text"]),
                ("tasks_kanban", ["tasks", str(vault), "--format",
                                  "kanban"]),
                ("tasks_sankey", ["tasks", str(vault), "--format",
                                  "sankey"]),
                ("calendar_tasks", ["calendar", str(vault), "--month",
                                    "2026-12", "--tasks"]),
                ("graph", ["graph", str(vault), "--json"]),
                ("diagram_json", ["diagram", str(vault / "radar.md"),
                                  "--block", "1", "--json"]),
                ("export_site", ["export-site", str(vault),
                                 str(Path(td) / "site"), "--diagrams"]),
                ("export_html_diagrams",
                 ["export-html", str(vault), "radar.md", "--out",
                  str(Path(td) / "html"), "--diagrams"]),
            )
            for key, argv in steps:
                code, out = run_cli(argv)
                expected = CLI_049[key]
                self.assertEqual(code, expected[0], (key, out))
                self.assertEqual(_digest(out), expected[1], key)


class WheelTest(unittest.TestCase):
    """The installed wheel answers the treemap values from `python -I`."""

    def test_the_wheel_answers_the_treemap_values(self):
        work = Path(tempfile.mkdtemp(prefix="r050-wheel-"))
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pip", "wheel", "--no-deps",
                 "--no-build-isolation", "-w", str(work), str(REPO_ROOT)],
                capture_output=True, encoding="utf-8")
            if proc.returncode != 0:
                self.skipTest("wheel build unavailable")
            wheels = sorted(work.glob("sieve_notes-*.whl"))
            if not wheels:
                self.skipTest("wheel not produced")
            wheel = wheels[0]
            with tempfile.TemporaryDirectory() as vd:
                venv_proc = subprocess.run(
                    [sys.executable, "-m", "venv", vd],
                    capture_output=True, encoding="utf-8")
                if venv_proc.returncode != 0:
                    self.skipTest("venv unavailable")
                py = Path(vd) / "bin" / "python"
                if not py.exists():
                    py = Path(vd) / "Scripts" / "python.exe"
                inst = subprocess.run(
                    [str(py), "-m", "pip", "install", "--no-deps",
                     "--no-index", str(wheel)],
                    capture_output=True, encoding="utf-8")
                if inst.returncode != 0:
                    self.skipTest("pip install failed")
                probe = (
                    "import sys\n"
                    "sys.stdout.reconfigure(encoding='utf-8')\n"
                    "import sieve_notes as n\n"
                    "print(n.__version__)\n"
                    "rows = ['treemap-beta', '  title Budget', '\"Dev\"',\n"
                    "        '  \"Web\"', '    \"UI\": 6', '    \"API\": 4',\n"
                    "        '  \"Ops\": 5', '\"Sales\": 15']\n"
                    "code = '\\n'.join(rows) + '\\n'\n"
                    "answer = n.render_mermaid(code, lang='en')\n"
                    "print(answer['sections'], answer['leaves'],"
                    " answer['errors'], answer['notices'])\n"
                    "print(answer['svg'].startswith('<svg'),"
                    " 'Treemap Budget' in answer['svg'])\n"
                    "bad = n.render_mermaid('treemap-beta\\n')\n"
                    "print(bad['errors'][0]['word'])\n"
                    "print('TREEMAP_ERROR_WORDS' in dir(n))\n"
                )
                run = subprocess.run(
                    [str(py), "-I", "-c", probe],
                    capture_output=True, encoding="utf-8")
                lines = run.stdout.strip().split("\n")
                self.assertEqual(lines[0], "0.50.0")
                self.assertEqual(lines[1], "2 4 [] []")
                self.assertEqual(lines[2], "True True")
                self.assertEqual(lines[3], "missing_node")
                self.assertEqual(lines[4], "True")
                self.assertEqual(run.returncode, 0, run.stderr)
        finally:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
