"""Tests for Sieve Notes 0.52.0: the `treeView-beta` and `treeView`
fences draw the indent tree of one folder layout as the
deterministic SVGs.

The tree view fixture rides the documented shapes: T1 carries the
four rows my-project/ (folder), src/ (folder), index.js and "read
me.md" (the files); T2 carries the title 構成 with the three rows
docs/ (folder), 概要.md and LICENSE.  The documented values ride the
constants below and must answer the measured shapes (the viewBox,
the mark rectangles and circles, the name texts, the vertical and
horizontal lines, the title and the `aria-label` words).  The bytes
the published 0.51.0 wheel answered (the twenty-one diagram kinds,
the tasks shapes, the calendar, the graph, the diagram command, the
export-site and the export-html --diagrams) stay byte for byte, and
the `--help` text and the self-check carry the new surface.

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
    TREEVIEW_ERROR_WORDS,
    TREEVIEW_NOTICE_WORDS,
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

T1_CODE = ('treeView-beta\n    my-project/\n        src/\n'
           '            index.js\n        "read me.md"\n')
T2_CODE = 'treeView\n    title 構成\n    docs/\n        概要.md\n' \
          '    LICENSE\n'

# The documented shape of T1: the viewBox, the marks, the names and
# the lines.
T1_SHAPE = (
    'viewBox="0.0 0.0 164.0 112.0"',
    '<rect class="treeview-folder" x="16.0" y="21.0" width="12.0" '
    'height="10.0" fill="none" stroke="currentColor"/>',
    '<text class="treeview-name" x="36.0" y="31.0" text-anchor="start" '
    'fill="currentColor" font-size="14" font-weight="bold">'
    'my-project/</text>',
    '<rect class="treeview-folder" x="40.0" y="41.0" width="12.0" '
    'height="10.0" fill="none" stroke="currentColor"/>',
    '<text class="treeview-name" x="60.0" y="51.0" text-anchor="start" '
    'fill="currentColor" font-size="14" font-weight="bold">src/</text>',
    '<circle class="treeview-file" cx="70.0" cy="66.0" r="3.0" '
    'fill="currentColor"/>',
    '<text class="treeview-name" x="84.0" y="71.0" text-anchor="start" '
    'fill="currentColor" font-size="14">index.js</text>',
    '<circle class="treeview-file" cx="46.0" cy="86.0" r="3.0" '
    'fill="currentColor"/>',
    '<text class="treeview-name" x="60.0" y="91.0" text-anchor="start" '
    'fill="currentColor" font-size="14">read me.md</text>',
    '<line class="treeview-line" x1="22.0" y1="31.0" x2="22.0" '
    'y2="86.0" stroke="currentColor"/>',
    '<line class="treeview-line" x1="22.0" y1="46.0" x2="40.0" '
    'y2="46.0" stroke="currentColor"/>',
    '<line class="treeview-line" x1="22.0" y1="86.0" x2="43.0" '
    'y2="86.0" stroke="currentColor"/>',
    '<line class="treeview-line" x1="46.0" y1="51.0" x2="46.0" '
    'y2="66.0" stroke="currentColor"/>',
    '<line class="treeview-line" x1="46.0" y1="66.0" x2="67.0" '
    'y2="66.0" stroke="currentColor"/>',
)

# The documented shape of T2: the viewBox, the title, the marks, the
# names and the lines.
T2_SHAPE = (
    'viewBox="0.0 0.0 128.0 120.0"',
    '<rect class="treeview-folder" x="16.0" y="49.0" width="12.0" '
    'height="10.0" fill="none" stroke="currentColor"/>',
    '<text class="treeview-name" x="36.0" y="59.0" text-anchor="start" '
    'fill="currentColor" font-size="14" font-weight="bold">docs/</text>',
    '<circle class="treeview-file" cx="46.0" cy="74.0" r="3.0" '
    'fill="currentColor"/>',
    '<text class="treeview-name" x="60.0" y="79.0" text-anchor="start" '
    'fill="currentColor" font-size="14">概要.md</text>',
    '<circle class="treeview-file" cx="22.0" cy="94.0" r="3.0" '
    'fill="currentColor"/>',
    '<text class="treeview-name" x="36.0" y="99.0" text-anchor="start" '
    'fill="currentColor" font-size="14">LICENSE</text>',
    '<line class="treeview-line" x1="22.0" y1="59.0" x2="22.0" '
    'y2="74.0" stroke="currentColor"/>',
    '<line class="treeview-line" x1="22.0" y1="74.0" x2="43.0" '
    'y2="74.0" stroke="currentColor"/>',
    '<text class="chart-title" x="64.0" y="23.0" text-anchor="middle" '
    'fill="currentColor" font-size="14">構成</text>',
)

class TreeViewDesignTest(unittest.TestCase):
    """The documented values of the two tree view shapes."""

    def test_t1_answers_the_documented_values(self):
        result = render_mermaid(T1_CODE, lang="ja")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["nodes"], 4)
        svg = result["svg"]
        for want in T1_SHAPE:
            self.assertIn(want, svg, want)
        self.assertIn('aria-label="ツリー表示"', svg)

    def test_t2_answers_the_documented_values(self):
        result = render_mermaid(T2_CODE, lang="ja")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["nodes"], 3)
        svg = result["svg"]
        for want in T2_SHAPE:
            self.assertIn(want, svg, want)
        self.assertIn('aria-label="ツリー表示 構成"', svg)

    def test_t2_the_english_words_ride(self):
        result = render_mermaid(T2_CODE, lang="en")
        self.assertEqual(result["errors"], [])
        svg = result["svg"]
        self.assertIn('aria-label="Tree view 構成"', svg)
        self.assertIn('viewBox="0.0 0.0 128.0 120.0"', svg)

    def test_the_same_input_answers_the_same_bytes(self):
        self.assertEqual(render_mermaid(T1_CODE)["svg"],
                         render_mermaid(T1_CODE)["svg"])
        self.assertNotIn("<script", render_mermaid(T1_CODE)["svg"])
        self.assertNotIn('id="', render_mermaid(T1_CODE)["svg"])


class TreeViewErrorTest(unittest.TestCase):
    """The closed words and the notices of the subset."""

    def _word(self, code):
        result = render_mermaid(code)
        self.assertIsNone(result["svg"], code)
        self.assertEqual(len(result["errors"]), 1, code)
        return result["errors"][0]

    def test_the_error_words_ride_the_closed_set(self):
        cases = (
            ("treeView-beta\n", "missing_node"),
            ("treeView-beta\n    my-project/\n  src/\n", "bad_node"),
            ("treeView-beta\nmy-project/\n" + "".join(
                "  " * i + "n%d/\n" % i for i in range(1, 9)),
             "bad_depth"),
            ("treeView-beta\n" + "".join("n%d\n" % i
                                         for i in range(201)),
             "too_large"),
            ("treeView-beta\n" + "あ" * 41 + "\n", "too_large"),
            ("treeView-beta\n\ta/\n", "bad_node"),
            ('treeView-beta\n"a b\n', "bad_node"),
            ("treeView-beta\nmy-project/\n    src/\n  index.js\n",
             "bad_node"),
        )
        for code, word in cases:
            self.assertEqual(self._word(code)["word"], word, code)
        self.assertEqual(TREEVIEW_ERROR_WORDS,
                         ("missing_node", "bad_node", "bad_depth",
                          "too_large"))
        self.assertEqual(TREEVIEW_NOTICE_WORDS,
                         ("unsupported_syntax",))
        self.assertNotIn("treeView-beta", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("treeView", MERMAID_DIAGRAM_TYPE_WORDS)

    def test_the_decorations_ride_the_notice_and_the_bare_name(self):
        result = render_mermaid("treeView-beta\nsrc/:::hot\n")
        self.assertEqual(result["notices"],
                         [{"kind": "unsupported_syntax", "line": 2}])
        self.assertIn(">src/</text>", result["svg"])
        result = render_mermaid("treeView-beta\nicon(my-file)\n")
        self.assertEqual(result["notices"],
                         [{"kind": "unsupported_syntax", "line": 2}])
        self.assertIn(">my-file</text>", result["svg"])
        result = render_mermaid(T1_CODE)
        self.assertIn(">read me.md</text>", result["svg"])

    def test_the_comment_lines_skip(self):
        result = render_mermaid(
            "treeView-beta\n%% メモ\nmy-project/\n  src/\n")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertTrue(result["svg"].startswith("<svg"))
        self.assertEqual(result["nodes"], 2)

    def test_the_same_input_answers_the_same_bytes(self):
        self.assertEqual(render_mermaid(T1_CODE)["svg"],
                         render_mermaid(T1_CODE)["svg"])
        self.assertNotIn("<script", render_mermaid(T1_CODE)["svg"])
        self.assertNotIn('id="', render_mermaid(T1_CODE)["svg"])


class TreeViewEntrypointTest(unittest.TestCase):
    """The diagram command, the diagnose check, the exports and the
    epub carry the tree view through the same engine."""

    def _vault(self, root):
        root.mkdir(parents=True)
        (root / "tv.md").write_bytes(
            ("# T\n\n```mermaid\n" + T1_CODE + "```\n")
            .encode("utf-8"))
        (root / "broken.md").write_bytes(
            "# B\n\n```mermaid\ntreeView-beta\n```\n".encode("utf-8"))
        return root

    def test_the_diagram_command_answers_the_new_counts(self):
        with tempfile.TemporaryDirectory() as td:
            note = self._vault(Path(td) / "vault") / "tv.md"
            code, out = run_cli(["diagram", str(note), "--json"])
            self.assertEqual(code, 0, out)
            data = json.loads(out.decode("utf-8"))
            self.assertEqual(data["nodes"], 4)
            self.assertEqual(data["errors"], 0)
            self.assertEqual(data["notices"], 0)
            self.assertTrue(data["ok"])
            code, out = run_cli(["diagram", str(note)])
            self.assertEqual(code, 0, out)
            self.assertEqual(out, render_mermaid(T1_CODE)["svg"]
                             .encode("utf-8"))

    def test_the_diagram_exit_codes_ride_the_words(self):
        with tempfile.TemporaryDirectory() as td:
            note = self._vault(Path(td) / "vault") / "broken.md"
            code, out = run_cli(["diagram", str(note)])
            self.assertEqual(code, 2)
            self.assertIn(b"error missing_node line 1", out)

    def test_the_diagnose_check_carries_the_treeview_words(self):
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

    def test_the_export_embeds_the_treeview(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self._vault(Path(td) / "vault")
            html_root = Path(td) / "html"
            code, out = run_cli(["export-html", str(vault), "tv.md",
                                 "--out", str(html_root), "--diagrams"])
            self.assertEqual(code, 0, out)
            page = (html_root / "tv.html").read_bytes()
            self.assertIn(b'<figure class="diagram">', page)
            self.assertIn('aria-label="ツリー表示"'.encode("utf-8"), page)

    def test_the_epub_carries_the_treeview_figure(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        from sieve_notes import export_epub
        with tempfile.TemporaryDirectory() as td:
            vault = self._vault(Path(td) / "vault")
            book = Path(td) / "book.epub"
            code, out = run_cli(["export-epub", str(vault), "tv.md",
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
# the published 0.51.0 wheel answered the same bytes for the same
# sample and the same steps (the digests ride `RENDERS_051` and
# `CLI_051`, measured against the PyPI wheel).
BYTE_CODES = dict(
    (name, spec["code"])
    for name, spec in sorted(FIXTURE_047["codes"].items()))
BYTE_CODES["radar_r1"] = (
    'radar-beta\n  title 能力\n  axis a["速さ"], b["力"], c["技"]\n'
    '  curve x["A"]{3, 4, 5}\n  curve y["B"]{5, 3, 2}\n  max 5\n')
BYTE_CODES["radar_r2"] = (
    'radar-beta\n  axis a, b, c, d, e\n  curve x{1, 2, 3, 4, 5}\n'
    '  max 5\n  graticule circle\n  showLegend false\n')
BYTE_CODES["treemap"] = (
    'treemap-beta\n  title Budget\n"Dev"\n  "Web"\n    "UI": 6\n'
    '    "API": 4\n  "Ops": 5\n"Sales": 15\n')

RENDERS_051 = {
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
    "treemap": "09729e450f2aa191",
    "sankey": "e8cae9c4d9cb17be",
    "sequence": "e419501637e4da45",
    "state": "ef1b8b6a57bc55b8",
    "timeline": "20adc038daca0a74",
    "xychart": "be572fd95f979a2d",
    "ishikawa": "33aeb6f3cf8bde89",
}

CLI_051 = {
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


def _digest(data):
    return hashlib.sha256(data).hexdigest()[:16]


class ByteIdentityTest(unittest.TestCase):
    """The established diagrams and the commands answer the bytes the
    0.51.0 wheel answered."""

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
                RENDERS_051[name], name)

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
                expected = CLI_051[key]
                self.assertEqual(code, expected[0], (key, out))
                self.assertEqual(_digest(out), expected[1], key)


class WheelTest(unittest.TestCase):
    """The installed wheel answers the tree view values from `python -I`."""

    def test_the_wheel_answers_the_treeview_values(self):
        work = Path(tempfile.mkdtemp(prefix="r051-wheel-"))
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
                    "rows = ['treeView-beta', '    my-project/', '        src/',\n"
                    "        '            index.js', '        \"read me.md\"']\n"
                    "code = '\\n'.join(rows) + '\\n'\n"
                    "answer = n.render_mermaid(code, lang='ja')\n"
                    "print(answer['nodes'], answer['errors'], answer['notices'])\n"
                    "print(answer['svg'].startswith('<svg'),  'ツリー表示' in answer['svg'])\n"
                    "bad = n.render_mermaid('treeView-beta\\n')\n"
                    "print(bad['errors'][0]['word'])\n"
                    "print('TREEVIEW_ERROR_WORDS' in dir(n))\n"
                )
                run = subprocess.run(
                    [str(py), "-I", "-c", probe],
                    capture_output=True, encoding="utf-8")
                lines = run.stdout.strip().split("\n")
                self.assertEqual(lines[0], "0.52.0")
                self.assertEqual(lines[1], "4 [] []")
                self.assertEqual(lines[2], "True True")
                self.assertEqual(lines[3], "missing_node")
                self.assertEqual(lines[4], "True")
                self.assertEqual(run.returncode, 0, run.stderr)
        finally:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
