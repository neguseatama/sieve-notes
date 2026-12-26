"""Tests for Sieve Notes 0.36.0: the `.canvas` files (JSON Canvas 1.0)
render to deterministic inline SVGs drawn exactly as they are placed
(the fixed width table, the fixed classes, the closed error and notice
words), the `canvas` and `canvases` commands ride the same closed
vocabulary, `--diagrams` turns the solo `![[x.canvas]]` embeds of the
three exports into `<figure class="diagram">`, and `diagnose --checks
canvas` observes the closed words.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - The random invariants run on fixed seeds, so every run is the
      same byte for byte.
"""
import io
import os
import json
import random
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import sieve_notes
from sieve_notes import (
    CANVAS_COLORS,
    CANVAS_ENDS,
    CANVAS_ERROR_WORDS,
    CANVAS_FINDING_KINDS,
    CANVAS_INPUT_WORDS,
    CANVAS_LANGS,
    CANVAS_LIMIT_COORD,
    CANVAS_LIMIT_EDGES,
    CANVAS_LIMIT_NODES,
    CANVAS_LIMIT_SIZE,
    CANVAS_LIMIT_TEXT,
    CANVAS_NODE_TYPES,
    CANVAS_NOTICE_WORDS,
    CANVAS_SIDES,
    DIAGNOSE_CHECKS,
    FINDING_KINDS,
    list_canvases,
    diagnose_vault,
    export_epub,
    export_html,
    export_vault,
    list_canvases,
    render_canvas,
)


def _find_repo_root():
    """The root that carries `tests/fixtures` (the repository in the
    checkout, the copied tree of the wheel feature check)."""
    here = Path(__file__).resolve().parent
    for cand in (here, *here.parents):
        if (cand / "tests" / "fixtures" / "canvas_035.json").is_file():
            return cand
    return here


REPO = _find_repo_root()
FIXTURE_035 = json.loads(
    (REPO / "tests" / "fixtures" / "canvas_035.json")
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
        root = Path(tempfile.mkdtemp(prefix="nt035-"))
        return make_vault(root, files)


DESIGN = FIXTURE_035["design"]["code"]
DESIGN_SVG = FIXTURE_035["design"]["svg"]
CLEAN = ('{"nodes":[{"id":"n1","type":"text","text":"t","x":0,"y":0,'
         '"width":240,"height":100}],"edges":[]}')
CLEAN_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" '
             'viewBox="0.0 0.0 256.0 116.0" width="256.0" '
             'height="116.0" role="img" aria-label="キャンバス">\n'
             '<defs>\n</defs>\n<g class="canvas-node canvas-text">\n'
             '<rect x="8.0" y="8.0" width="240.0" height="100.0" rx="8" '
             'fill="none" stroke="currentColor"/>\n'
             '<text x="20.0" y="35.0" text-anchor="start" '
             'fill="currentColor" font-size="14">t</text>\n</g>\n'
             '</svg>\n')
GROUP = FIXTURE_035["group"]["code"]
GROUP_SVG = FIXTURE_035["group"]["svg"]


class T35_01_CanvasNotation(TempVaultTest):
    """The closed canvas subset: the shapes, the colors and the words
    that the reader accepts."""

    def test_the_node_fields(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"a.md": "# A\n"})
            r = render_canvas(json.dumps({
                "nodes": [
                    {"id": "t", "type": "text", "text": "はい",
                     "x": 0, "y": 0, "width": 100, "height": 60},
                    {"id": "f", "type": "file", "file": "a.md",
                     "subpath": "# A", "x": 10, "y": 10,
                     "width": 100, "height": 60},
                    {"id": "l", "type": "link",
                     "url": "https://example.com/", "x": 20, "y": 20,
                     "width": 100, "height": 60},
                ], "edges": []}), vault=vault)
            self.assertEqual(r["errors"], [])
            self.assertEqual(r["nodes"], 3)
            svg = r["svg"]
            self.assertEqual(svg.count('class="canvas-node canvas-text"'),
                             1)
            self.assertEqual(svg.count('class="canvas-node canvas-file"'),
                             1)
            self.assertEqual(svg.count('class="canvas-node canvas-link"'),
                             1)
            # the file label carries the name without the .md and the
            # subpath text
            self.assertIn(">a# A</text>", svg)

    def test_the_colors(self):
        with tempfile.TemporaryDirectory() as td:
            for value, hex_text in (("1", "#D32F2F"), ("2", "#F57C00"),
                                    ("3", "#F9A825"), ("4", "#388E3C"),
                                    ("5", "#0097A7"), ("6", "#7B1FA2")):
                r = render_canvas(json.dumps({
                    "nodes": [{"id": "n", "type": "text", "text": "t",
                               "x": 0, "y": 0, "width": 100, "height": 60,
                               "color": value}],
                    "edges": []}))
                self.assertIn('stroke="%s"' % hex_text, r["svg"])
                self.assertIn('fill="%s" fill-opacity="0.1"' % hex_text,
                              r["svg"])
            for value in ("#AbC", "#A0B0C0", "#abc", "#aaBBcc"):
                r = render_canvas(json.dumps({
                    "nodes": [{"id": "n", "type": "text", "text": "t",
                               "x": 0, "y": 0, "width": 100, "height": 60,
                               "color": value}],
                    "edges": []}))
                self.assertIn('stroke="%s"'
                              % value.lower(), r["svg"])
            for value in ("9", "", "#12", "#12345", "#1234G", "red",
                          "#aabbccdd", 7):
                r = render_canvas(json.dumps({
                    "nodes": [{"id": "n", "type": "text", "text": "t",
                               "x": 0, "y": 0, "width": 100, "height": 60,
                               "color": value}],
                    "edges": []}))
                self.assertEqual(r["errors"][0]["word"], "bad_color")
                self.assertIsNone(r["svg"])

    def test_the_unknown_keys_ride_out(self):
        plain = json.dumps({
            "nodes": [{"id": "n", "type": "text", "text": "t",
                       "x": 0, "y": 0, "width": 100, "height": 60}],
            "edges": [{"id": "e", "fromNode": "n", "toNode": "n"}]})
        r = render_canvas(json.dumps({
            "foo": 1, "nodes": [{"id": "n", "type": "text", "text": "t",
                                 "x": 0, "y": 0, "width": 100,
                                 "height": 60, "foo": [1]}],
            "edges": [{"id": "e", "fromNode": "n", "toNode": "n",
                       "bar": {"x": 1}}], "nope": True}))
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["nodes"], 1)
        # the unknown keys change no byte of the drawing
        self.assertEqual(render_canvas(plain)["svg"], r["svg"])

    def test_the_text_cap_cuts_silently(self):
        r = render_canvas(json.dumps({
            "nodes": [{"id": "n", "type": "text", "text": "あ" * 2500,
                       "x": 0, "y": 0, "width": 200, "height": 100}],
            "edges": []}))
        self.assertEqual(r["errors"], [])
        self.assertNotIn("あ" * 2001, r["svg"])
        self.assertIn("あ" * 5, r["svg"])

    def test_the_word_lists_stay_closed(self):
        self.assertEqual(CANVAS_NODE_TYPES,
                         ("text", "file", "link", "group"))
        self.assertEqual(CANVAS_SIDES, ("top", "right", "bottom", "left"))
        self.assertEqual(CANVAS_ENDS, ("none", "arrow"))
        self.assertEqual(CANVAS_ERROR_WORDS,
                         ("bad_json", "bad_schema", "bad_node",
                          "duplicate_id", "bad_edge", "unknown_node",
                          "bad_color", "no_nodes", "too_large"))
        self.assertEqual(CANVAS_NOTICE_WORDS, ("file_missing",))
        self.assertEqual(CANVAS_FINDING_KINDS,
                         ("canvas_invalid", "canvas_file_missing"))
        self.assertEqual(CANVAS_COLORS, ("1", "2", "3", "4", "5", "6"))
        self.assertEqual(CANVAS_LANGS, ("ja", "en"))
        self.assertEqual(CANVAS_INPUT_WORDS,
                         ("input_not_found", "not_a_directory",
                          "output_exists", "unsupported_encoding",
                          "too_large", "unreadable", "invalid_option"))
        for word_key, words in sieve_notes.CANVAS_WORDS.items():
            self.assertEqual(sorted(words), ["en", "ja"])
            self.assertTrue(all(words.values()))
        self.assertEqual(sieve_notes.CANVAS_COLOR_VALUES,
                         {"1": "#D32F2F", "2": "#F57C00", "3": "#F9A825",
                          "4": "#388E3C", "5": "#0097A7", "6": "#7B1FA2"})

    def test_the_limits_of_the_module(self):
        self.assertEqual(CANVAS_LIMIT_NODES, 500)
        self.assertEqual(CANVAS_LIMIT_EDGES, 1000)
        self.assertEqual(CANVAS_LIMIT_COORD, 100000)
        self.assertEqual(CANVAS_LIMIT_SIZE, 20000)
        self.assertEqual(CANVAS_LIMIT_TEXT, 2000)


class T35_02_CanvasDesignValues(TempVaultTest):
    """The design values: the placement, the text lines, the curves and
    the pinned bytes of the example canvas."""

    def test_the_design_counts(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"a.md": "# A\n"})
            r = render_canvas(DESIGN, vault=vault)
            self.assertEqual(r["errors"], [])
            self.assertEqual(r["nodes"], 3)
            self.assertEqual(r["edges"], 1)
            self.assertEqual(r["groups"], 0)
            self.assertEqual([(n["kind"], n["id"])
                              for n in r["notices"]],
                             [("file_missing", "n3")])
            self.assertEqual(r["svg"], DESIGN_SVG)
            self.assertEqual(r["svg"],
                             render_canvas(DESIGN,
                                          vault=vault)["svg"])

    def test_the_design_geometry(self):
        svg = DESIGN_SVG
        self.assertIn('viewBox="0.0 0.0 576.0 276.0"', svg)
        self.assertIn('width="576.0" height="276.0"', svg)
        self.assertIn('aria-label="キャンバス"', svg)
        self.assertIn('<rect x="8.0" y="8.0" width="240.0" '
                      'height="100.0" rx="8" fill="none" '
                      'stroke="currentColor"/>', svg)
        self.assertIn('<rect x="328.0" y="8.0" width="240.0" '
                      'height="100.0" rx="8" fill="none" '
                      'stroke="currentColor"/>', svg)
        self.assertIn('<rect x="328.0" y="168.0" width="240.0" '
                      'height="100.0" rx="8" fill="#388E3C" '
                      'fill-opacity="0.1" stroke="#388E3C" '
                      'stroke-dasharray="3 3"/>', svg)
        self.assertIn('<text x="20.0" y="35.0" text-anchor="start" '
                      'fill="currentColor" font-size="14"># 計画</text>',
                      svg)
        self.assertIn('<text x="20.0" y="55.0" text-anchor="start" '
                      'fill="currentColor" font-size="14">'
                      '設計から始める</text>', svg)
        self.assertIn('<text x="340.0" y="35.0" text-anchor="start" '
                      'fill="currentColor" font-size="14">a</text>', svg)
        self.assertIn('<text x="340.0" y="195.0" text-anchor="start" '
                      'fill="currentColor" font-size="14">zz</text>', svg)
        self.assertIn('class="canvas-node canvas-file canvas-broken"',
                      svg)
        self.assertIn('d="M248.0 58.0 C288.0 58.0 288.0 58.0 328.0 '
                      '58.0"', svg)
        self.assertIn('x="288.0" y="63.0"', svg)
        self.assertIn(">参照</text>", svg)
        self.assertIn('orient="auto-start-reverse"', svg)
        self.assertIn('marker-end="url(#arrow)"', svg)
        self.assertNotIn("marker-start", svg)

    def test_the_design_group(self):
        self.assertIn('viewBox="0.0 0.0 616.0 316.0"', GROUP_SVG)
        self.assertLess(GROUP_SVG.find('<g class="canvas-group">'),
                        GROUP_SVG.find('<g class="canvas-node'))
        self.assertIn('<rect x="8.0" y="8.0" width="600.0" '
                      'height="300.0" rx="8" fill="none" '
                      'stroke="currentColor" stroke-dasharray="6 4"/>',
                      GROUP_SVG)
        self.assertIn('<text class="canvas-group-label" x="20.0" '
                      'y="28.0"', GROUP_SVG)
        self.assertIn(">案</text>", GROUP_SVG)
        # two head colors: the colored edge marker first, the plain one
        # second (the per-document numbers keep the mermaid figures
        # unique in one document)
        self.assertIn('<marker id="arrow" viewBox="0.0 0.0 8.0 8.0" '
                      'refX="8.0" refY="4.0" markerWidth="8.0" '
                      'markerHeight="8.0" orient="auto-start-reverse">'
                      '<path d="M0.0 0.0 L8.0 4.0 L0.0 8.0 Z" '
                      'fill="#0097A7"/></marker>', GROUP_SVG)
        self.assertIn('<marker id="arrow-2"', GROUP_SVG)
        self.assertIn('stroke="#0097A7" marker-end="url(#arrow)"/>',
                      GROUP_SVG)
        self.assertIn('stroke="currentColor" '
                      'marker-start="url(#arrow-2)"/>', GROUP_SVG)

    def test_the_edges_without_sides(self):
        with tempfile.TemporaryDirectory() as td:
            flat = render_canvas(json.dumps({
                "nodes": [
                    {"id": "n1", "type": "text", "text": "t",
                     "x": 0, "y": 0, "width": 240, "height": 100},
                    {"id": "n2", "type": "text", "text": "u",
                     "x": 320, "y": 0, "width": 240, "height": 100}],
                "edges": [{"id": "e", "fromNode": "n1",
                           "toNode": "n2"}]}))
            self.assertEqual(flat["errors"], [])
            self.assertIn('d="M248.0 58.0 C288.0 58.0 288.0 58.0 '
                          '328.0 58.0"', flat["svg"])
            vert = render_canvas(json.dumps({
                "nodes": [
                    {"id": "n2", "type": "text", "text": "u",
                     "x": 320, "y": 0, "width": 240, "height": 100},
                    {"id": "n3", "type": "text", "text": "v",
                     "x": 320, "y": 160, "width": 240, "height": 100}],
                "edges": [{"id": "e", "fromNode": "n2",
                           "toNode": "n3"}]}))
            self.assertIn('d="M128.0 108.0 C128.0 148.0 128.0 128.0 '
                          '128.0 168.0"', vert["svg"])

    def test_the_wrap_and_the_ellipsis(self):
        # width 100: the text area carries 76, so one line takes five
        # fullwidth characters
        wide = render_canvas(json.dumps({
            "nodes": [{"id": "t", "type": "text",
                       "text": "全角文字が二十個並んだとても長い行のテスト",
                       "x": 0, "y": 0, "width": 100, "height": 200}],
            "edges": []}))
        lines = [ln for ln in wide["svg"].split("\n")
                 if 'text-anchor="start"' in ln]
        self.assertEqual(len(lines), 5)
        self.assertIn(">全角文字が</text>", lines[0])
        self.assertIn(">二十個並ん</text>", lines[1])
        # height 64: two lines fit, the second ends with the ellipsis
        tall = render_canvas(json.dumps({
            "nodes": [{"id": "t", "type": "text",
                       "text": "一行目はそのまま入る長さの文です\n"
                               "この行はとても長いので二行目が縮んで点になる"
                               "のです",
                       "x": 0, "y": 0, "width": 240, "height": 64}],
            "edges": []}))
        lines = [ln for ln in tall["svg"].split("\n")
                 if 'text-anchor="start"' in ln]
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[-1].endswith("…</text>"))

    def test_the_english_words(self):
        with tempfile.TemporaryDirectory() as td:
            r = render_canvas(DESIGN, vault=td, lang="en")
            self.assertIn('aria-label="Canvas"', r["svg"])
            with self.assertRaises(ValueError):
                render_canvas(DESIGN, lang="fr")

    def test_the_file_without_a_vault(self):
        r = render_canvas(DESIGN)
        self.assertEqual([(n["kind"], n["id"]) for n in r["notices"]],
                         [("file_missing", "n2"), ("file_missing", "n3")])


class T35_03_CanvasErrors(TempVaultTest):
    """Every error word, and the node or edge position that rides the
    error instead of a line number."""

    def check(self, code, word, kind=None, index=None, node_id=None):
        r = render_canvas(code)
        self.assertEqual(r["svg"], None)
        self.assertEqual(r["errors"][0]["word"], word)
        self.assertEqual(r["errors"][0]["kind"], kind)
        self.assertEqual(r["errors"][0]["index"], index)
        self.assertEqual(r["errors"][0]["id"], node_id)
        return r

    def test_the_input_words(self):
        self.check("{", "bad_json")
        self.check("[]", "bad_schema")
        self.check('{"nodes":"x"}', "bad_schema")
        self.check('{"edges":[]}', "bad_schema")
        self.check('{"nodes":[]}', "no_nodes")
        self.check("NaN", "bad_json")

    def test_the_node_words(self):
        self.check('{"nodes":[{"id":"n","type":"image","x":0,"y":0,'
                   '"width":10,"height":10}]}', "bad_node", "node", 1,
                   "n")
        self.check('{"nodes":[{"type":"text","text":"t","x":0,"y":0,'
                   '"width":10,"height":10}]}', "bad_node", "node", 1,
                   None)
        self.check('{"nodes":[{"id":"n","type":"text","x":0,"y":0,'
                   '"width":10,"height":10}]}', "bad_node", "node", 1,
                   "n")
        self.check('{"nodes":[{"id":"n","type":"text","text":"t",'
                   '"x":0.5,"y":0,"width":10,"height":10}]}',
                   "bad_node", "node", 1, "n")
        self.check('{"nodes":[{"id":"n","type":"text","text":"t",'
                   '"x":0,"y":0,"width":0,"height":10}]}',
                   "bad_node", "node", 1, "n")
        self.check('{"nodes":[{"id":"n","type":"text","text":"t",'
                   '"x":0,"y":0,"width":10,"height":10},'
                   '{"id":"n","type":"text","text":"u","x":1,"y":1,'
                   '"width":10,"height":10}]}', "duplicate_id", "node",
                   2, "n")

    def test_the_edge_words(self):
        self.check('{"nodes":[{"id":"n","type":"text","text":"t",'
                   '"x":0,"y":0,"width":10,"height":10}],'
                   '"edges":[{"fromNode":"n","toNode":"n"}]}',
                   "bad_edge", "edge", 1, None)
        self.check('{"nodes":[{"id":"n","type":"text","text":"t",'
                   '"x":0,"y":0,"width":10,"height":10}],'
                   '"edges":[{"id":"e","fromNode":"n","toNode":"n",'
                   '"fromSide":"up"}]}', "bad_edge", "edge", 1, "e")
        self.check('{"nodes":[{"id":"n","type":"text","text":"t",'
                   '"x":0,"y":0,"width":10,"height":10}],'
                   '"edges":[{"id":"e","fromNode":"n","toNode":"n",'
                   '"toEnd":"both"}]}', "bad_edge", "edge", 1, "e")
        self.check('{"nodes":[{"id":"n","type":"text","text":"t",'
                   '"x":0,"y":0,"width":10,"height":10}],'
                   '"edges":[{"id":"e","fromNode":"zz","toNode":"n"}]}',
                   "unknown_node", "edge", 1, "e")
        self.check('{"nodes":[{"id":"n","type":"text","text":"t",'
                   '"x":0,"y":0,"width":10,"height":10}],'
                   '"edges":[{"id":"e","fromNode":"n","toNode":"n"},'
                   '{"id":"e","fromNode":"n","toNode":"n"}]}',
                   "duplicate_id", "edge", 2, "e")

    def test_the_limits(self):
        r = render_canvas(json.dumps({
            "nodes": [{"id": "n", "type": "text", "text": "t",
                       "x": 100001, "y": 0, "width": 10,
                       "height": 10}]}))
        self.assertEqual(r["errors"][0]["word"], "too_large")
        self.assertEqual(r["errors"][0]["id"], "n")
        many = {"nodes": [{"id": "n%d" % i, "type": "text", "text": "t",
                           "x": i, "y": 0, "width": 10, "height": 10}
                          for i in range(501)], "edges": []}
        self.assertEqual(render_canvas(json.dumps(many))
                         ["errors"][0]["word"], "too_large")
        many["nodes"] = many["nodes"][:500]
        many["edges"] = [{"id": "e%d" % i, "fromNode": "n0",
                          "toNode": "n1"} for i in range(1001)]
        self.assertEqual(render_canvas(json.dumps(many))
                         ["errors"][0]["word"], "too_large")
        wide = {"nodes": [{"id": "n0", "type": "text", "text": "t",
                           "x": 0, "y": 0, "width": 10, "height": 10},
                          {"id": "n1", "type": "text", "text": "t",
                           "x": 0, "y": 0, "width": 20001,
                           "height": 10}], "edges": []}
        r = render_canvas(json.dumps(wide))
        self.assertEqual(r["errors"][0]["word"], "too_large")
        self.assertEqual(r["errors"][0]["kind"], None)
        # the whole canvas fits the limit at exactly 20000
        edge = {"nodes": [{"id": "n0", "type": "text", "text": "t",
                           "x": 0, "y": 0, "width": 10, "height": 10},
                          {"id": "n1", "type": "text", "text": "t",
                           "x": 0, "y": 0, "width": 20000,
                           "height": 10}], "edges": []}
        r = render_canvas(json.dumps(edge))
        self.assertEqual(r["errors"], [])
        self.assertIn('viewBox="0.0 0.0 20016.0 26.0"', r["svg"])

    def test_the_first_error_wins(self):
        r = self.check('{"nodes":[{"id":"n","type":"text","text":"t",'
                       '"x":0,"y":0,"width":10,"height":10,'
                       '"color":"9"},{"id":"n","type":"text","text":"u",'
                       '"x":1,"y":1,"width":10,"height":10}]}',
                       "bad_color", "node", 1, "n")


class T35_04_CanvasCommand(TempVaultTest):
    """The `canvas` command: the exit codes, the JSON, the output path
    and the vault default."""

    def test_the_clean_render(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"c.canvas": CLEAN + "\n"})
            code, text = run_cli(["canvas", str(vault / "c.canvas")])
            self.assertEqual(code, 0)
            self.assertTrue(text.startswith("<svg"))
            code, text = run_cli(["canvas", str(vault / "c.canvas"),
                                  "--json"])
            self.assertEqual(code, 0)
            data = json.loads(text)
            self.assertEqual(sorted(data),
                             ["command", "edges", "errors", "groups",
                              "nodes", "notes_version", "notices", "ok"])
            self.assertEqual(data["command"], "canvas")
            self.assertEqual((data["nodes"], data["edges"],
                              data["groups"], data["notices"],
                              data["errors"], data["ok"]),
                             (1, 0, 0, 0, 0, True))

    def test_the_notice_exit_code(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"c.canvas": DESIGN + "\n"})
            code, text = run_cli(["canvas", str(vault / "c.canvas")])
            self.assertEqual(code, 1)
            self.assertTrue(text.startswith("<svg"))
            self.assertTrue(text.endswith("notice file_missing node n3\n"))

    def test_the_error_exit_code(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"c.canvas": "{\n"})
            code, text = run_cli(["canvas", str(vault / "c.canvas")])
            self.assertEqual(code, 1)
            self.assertEqual(text, "error bad_json\n")
            code, text = run_cli(["canvas", str(vault / "c.canvas"),
                                  "--json"])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(text)["errors"], 1)
            self.assertEqual(json.loads(text)["ok"], False)
            vault2 = self.make_vault({"c.canvas":
                                      '{"nodes":[{"id":"k","type":"text",'
                                      '"text":"t","x":0,"y":0,"width":0,'
                                      '"height":10}]}\n'})
            code, text = run_cli(["canvas", str(vault2 / "c.canvas")])
            self.assertEqual(text, "error bad_node node k\n")
            vault3 = self.make_vault({"c.canvas":
                                      '{"nodes":[{"type":"text","text":"t",'
                                      '"x":0,"y":0,"width":0,"height":10}'
                                      ']}\n'})
            code, text = run_cli(["canvas", str(vault3 / "c.canvas")])
            self.assertEqual(text, "error bad_node node 1\n")

    def test_the_input_errors(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"c.canvas": DESIGN + "\n"})
            code, text = run_cli(["canvas", str(vault / "nope.canvas")])
            self.assertEqual(code, 2)
            self.assertEqual(text, "sieve-notes: error: input_not_found\n")
            code, text = run_cli(["canvas", str(vault)])
            self.assertEqual(code, 2)
            self.assertEqual(text,
                             "sieve-notes: error: not_a_directory\n")
            code, text = run_cli(["canvas"])
            self.assertEqual(code, 2)
            code, text = run_cli(["canvas", str(vault / "c.canvas"),
                                  "--lang", "fr"])
            self.assertEqual(code, 2)
            self.assertEqual(text,
                             "sieve-notes: error: invalid_option\n")

    def test_the_output_path(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"c.canvas": CLEAN + "\n"})
            out = Path(td) / "out.svg"
            code, text = run_cli(["canvas", str(vault / "c.canvas"),
                                  "-o", str(out)])
            self.assertEqual(code, 0)
            self.assertEqual(text, "")
            self.assertEqual(out.read_bytes(),
                             CLEAN_SVG.encode("utf-8"))
            code, text = run_cli(["canvas", str(vault / "c.canvas"),
                                  "-o", str(out)])
            self.assertEqual(code, 2)
            self.assertEqual(text,
                             "sieve-notes: error: output_exists\n")
            out2 = Path(td) / "out2.svg"
            code, text = run_cli(["canvas", str(vault / "c.canvas"),
                                  "-o", str(out2), "--json"])
            self.assertEqual(code, 0)
            self.assertTrue(out2.exists())
            self.assertEqual(json.loads(text)["ok"], True)

    def test_the_vault_default(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            vault = root / "vault"
            (vault / "sub").mkdir(parents=True)
            (vault / ".obsidian").mkdir()
            make_vault(vault, {"a.md": "# A\n"})
            deep = ('{"nodes":[{"id":"n2","type":"file","file":"a.md",'
                    '"x":0,"y":0,"width":100,"height":60}],"edges":[]}')
            make_vault(vault / "sub", {"deep.canvas": deep + "\n"})
            code, text = run_cli(["canvas", str(vault / "sub"
                                                / "deep.canvas")])
            # the file node finds the a.md of the marker vault
            self.assertEqual(code, 0)
            lone = root / "lone"
            lone.mkdir()
            make_vault(lone, {"deep.canvas": deep + "\n"})
            code, text = run_cli(["canvas", str(lone / "deep.canvas")])
            self.assertEqual(code, 1)
            self.assertIn("notice file_missing node n2", text)
            code, text = run_cli(["canvas", str(vault / "sub"
                                                / "deep.canvas"),
                                  "--vault", str(lone)])
            self.assertEqual(code, 1)
            # the notice lines ride the plain form with the SVG

    def test_the_language(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"a.md": "# A\n",
                                     "c.canvas": DESIGN + "\n"})
            code, text = run_cli(["canvas", str(vault / "c.canvas"),
                                  "--lang", "en"])
            self.assertEqual(code, 1)
            self.assertIn('aria-label="Canvas"', text)


class T35_05_CanvasesCommand(TempVaultTest):
    """The `canvases` listing: the counts, the statuses and the walk."""

    def test_the_listing(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({
                "a.md": "# A\n",
                "c.canvas": DESIGN + "\n",
                "sub/other.canvas":
                    '{"nodes":[{"id":"n","type":"text","text":"t",'
                    '"x":0,"y":0,"width":10,"height":10}],'
                    '"edges":[]}',
                ".hidden/secret.canvas": "{",
            })
            data = list_canvases(vault)
            self.assertEqual(data["exit_code"], 1)
            self.assertEqual(data["totals"]["canvases"], 2)
            self.assertEqual([row["path"] for row in data["canvases"]],
                             ["c.canvas", "sub/other.canvas"])
            first = data["canvases"][0]
            self.assertEqual((first["nodes"], first["edges"],
                              first["files"], first["missing"],
                              first["status"]), (3, 1, 2, 1, "ok"))
            self.assertEqual(data["canvases"][1]["status"], "ok")
            code, text = run_cli(["canvases", str(vault)])
            self.assertEqual(code, 1)
            self.assertEqual(text.split("\n")[:3],
                             ["canvases 2",
                              "1 c.canvas nodes=3 edges=1 files=2 "
                              "missing=1 status=ok",
                              "2 sub/other.canvas nodes=1 edges=0 "
                              "files=0 missing=0 status=ok"])
            code, text = run_cli(["canvases", str(vault), "--json"])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(text)["totals"]["canvases"], 2)

    def test_the_broken_and_missing_vaults(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"bad.canvas": "{"})
            data = list_canvases(vault)
            self.assertEqual(data["exit_code"], 1)
            self.assertEqual(data["canvases"][0]["status"], "bad_json")
            self.assertEqual((data["canvases"][0]["nodes"],
                              data["canvases"][0]["edges"]), (0, 0))
            code, text = run_cli(["canvases", str(vault / "nope")])
            self.assertEqual(code, 2)
            self.assertEqual(text,
                             "sieve-notes: error: input_not_found\n")

    def test_the_library_form(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"a.md": "# A\n",
                                     "c.canvas": DESIGN + "\n"})
            data = list_canvases(vault)
            self.assertEqual(data["totals"]["canvases"], 1)
            self.assertEqual(data["exit_code"], 1)
            self.assertEqual(data["canvases"][0]["path"], "c.canvas")
            self.assertEqual(data["canvases"][0]["missing"], 1)


class T35_06_Exports(TempVaultTest):
    """The exports: the solo `.canvas` embeds become the figures of
    `--diagrams`, and the plain form keeps the 0.34.0 bytes."""

    VAULT = {
        "a.md": "# A\n",
        "c.canvas": DESIGN + "\n",
        "bad.canvas": "{\n",
        "p.md": ("# page\n\n![[c.canvas]]\n\n![[bad.canvas]]\n\n"
                 "a link [[c.canvas]] here\n"),
        "q.md": "text ![[c.canvas]] inside a sentence\n",
        "r.md": "![[c.canvas]] ^mk\n",
    }

    def test_the_figures_of_export_html(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(self.VAULT)
            out = Path(td) / "h"
            data = export_html(vault, "p.md", out, diagrams=True)
            self.assertIsNone(data.get("error"))
            page = (out / "p.html").read_bytes()
            self.assertEqual(page.count(b"<svg"), 1)
            self.assertEqual(
                page.count(b'<figure class="diagram">'), 1)
            self.assertIn(b'<p class="diagram-note">', page)
            self.assertIn(b'href="c.canvas"', page)
            self.assertIn(b'<a class="embed" href="bad.canvas">',
                          page)
            # the solo embed of the marked paragraph renders the
            # figure (a figure inside a <p> would not be valid HTML)
            out2 = Path(td) / "h2"
            export_html(vault, "r.md", out2, diagrams=True)
            page2 = (out2 / "r.html").read_bytes()
            self.assertEqual(page2.count(b"<svg"), 1)
            self.assertNotIn(b"<p><figure", page2)
            # an embed inside a sentence keeps the link form
            out3 = Path(td) / "h3"
            export_html(vault, "q.md", out3, diagrams=True)
            page3 = (out3 / "q.html").read_bytes()
            self.assertEqual(page3.count(b"<svg"), 0)
            self.assertIn(b'class="embed"', page3)

    def test_the_plain_form_keeps_the_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(self.VAULT)
            out = Path(td) / "h"
            export_html(vault, "p.md", out, diagrams=True)
            plain = Path(td) / "hp"
            export_html(vault, "p.md", plain)
            page = (plain / "p.html").read_bytes()
            self.assertNotIn(b"<svg", page)
            self.assertNotIn(b'<figure class="diagram">', page)
            self.assertIn(b'href="c.canvas"', page)
            self.assertNotIn(b'<p class="diagram-note">', page)

    def test_the_site_and_the_epub(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"a.md": "# A\n",
                                     "c.canvas": DESIGN + "\n",
                                     "p.md": "# page\n\n![[c.canvas]]\n"})
            site = Path(td) / "site"
            data = export_vault(vault, site, diagrams=True)
            self.assertIsNone(data.get("error"))
            page = (site / "p.html").read_bytes()
            self.assertEqual(page.count(b"<svg"), 1)
            book = Path(td) / "book.epub"
            data = export_epub(vault, book, diagrams=True)
            self.assertIsNone(data.get("error"))
            with zipfile.ZipFile(book) as zf:
                chapter = zf.read("OEBPS/p.xhtml").decode("utf-8")
            self.assertEqual(chapter.count("<svg"), 1)
            self.assertEqual(
                chapter.count('<figure class="diagram">'), 1)
            # the same book without --diagrams carries no figure
            book2 = Path(td) / "book2.epub"
            export_epub(vault, book2, on_exists="overwrite")
            with zipfile.ZipFile(book2) as zf:
                plain = zf.read("OEBPS/p.xhtml").decode("utf-8")
            self.assertNotIn("<svg", plain)

    def test_the_epubcheck_of_the_canvas_book(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"a.md": "# A\n",
                                     "c.canvas": DESIGN + "\n",
                                     "p.md": "# page\n\n![[c.canvas]]\n"})
            book = Path(td) / "book.epub"
            data = export_epub(vault, book, diagrams=True)
            self.assertIsNone(data.get("error"))
            result = EpubCheck(str(book))
            self.assertTrue(result.valid)


class T35_07_DiagnoseCanvas(TempVaultTest):
    """`diagnose --checks canvas`: the two finding kinds."""

    def test_the_findings(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({
                "a.md": "# A\n",
                "c.canvas": DESIGN + "\n",
                "bad.canvas": "{\n",
            })
            data = diagnose_vault(vault, checks=("canvas",))
            self.assertEqual(data["counts"]["canvas_file_missing"], 1)
            self.assertEqual(data["counts"]["canvas_invalid"], 1)
            rows = [f for f in data["findings"]
                    if f["kind"].startswith("canvas")]
            self.assertEqual(rows, [
                {"note": "bad.canvas", "line": 0,
                 "kind": "canvas_invalid", "name": "bad_json"},
                {"note": "c.canvas", "line": 0,
                 "kind": "canvas_file_missing", "name": "n3"},
            ])
            # without the check the counts stay out
            plain = diagnose_vault(vault)
            self.assertNotIn("canvas_file_missing", plain["counts"])
            # the strict mode counts the canvas findings
            code, text = run_cli(["diagnose", str(vault),
                                  "--checks", "canvas", "--strict",
                                  "--json"])
            self.assertEqual(code, 1)
            # an unreadable canvas reports the read reason (the
            # permission-based file rides only where the permissions
            # bite)
            if os.name == "nt" or (hasattr(os, "geteuid") and
                                   os.geteuid() == 0):
                self.skipTest("unreadable file not testable here")
            (vault / "unreadable.canvas").write_bytes(b"")
            (vault / "unreadable.canvas").chmod(0o000)
            try:
                data = diagnose_vault(vault, checks=("canvas",))
                self.assertEqual(data["counts"]["canvas_invalid"], 2)
                words = [f["name"] for f in data["findings"]
                         if f["kind"] == "canvas_invalid"]
                self.assertIn("unreadable", words)
            finally:
                (vault / "unreadable.canvas").chmod(0o644)

    def test_the_diagnose_checks_stay_closed(self):
        self.assertEqual(DIAGNOSE_CHECKS,
                         ("markdown", "attachments", "duplicates",
                          "mermaid", "math", "chart", "canvas"))


class T35_08_PropertyTests(TempVaultTest):
    """The random invariants on fixed seeds: no exception, the same
    bytes twice, the geometry of the drawing, and the input bytes that
    never move."""

    def _random_canvas(self, rng):
        nodes = []
        edges = []
        count = rng.randint(1, 6)
        types = ("text", "file", "link", "group")
        for i in range(count):
            node_type = types[rng.randrange(len(types))]
            node = {"id": "n%d" % i, "type": node_type,
                    "x": rng.randint(-50, 50),
                    "y": rng.randint(-50, 50),
                    "width": rng.randint(40, 240),
                    "height": rng.randint(40, 120)}
            if node_type == "text":
                words = ["計画", "設計", "実装", "公开", "a", "bb",
                         "ccc"]
                node["text"] = "\n".join(
                    "".join(rng.choice(words)
                            for _ in range(rng.randint(0, 8)))
                    for _ in range(rng.randint(1, 3)))
            elif node_type == "file":
                node["file"] = rng.choice(["a.md", "zz.md", "sub/b.md"])
                if rng.random() < 0.3:
                    node["subpath"] = "# 見出し"
            elif node_type == "link":
                node["url"] = rng.choice(
                    ["https://example.com/a", "https://example.com/"
                     "very/long/url/path/that/wraps"])
            else:
                if rng.random() < 0.7:
                    node["label"] = rng.choice(["案", "グループ", ""])
            if rng.random() < 0.4:
                node["color"] = rng.choice(
                    ["1", "2", "3", "4", "5", "6", "#abc", "#112233"])
            nodes.append(node)
        for i in range(rng.randint(0, 5)):
            edge = {"id": "e%d" % i,
                    "fromNode": "n%d" % rng.randrange(count),
                    "toNode": "n%d" % rng.randrange(count)}
            if rng.random() < 0.7:
                edge["fromSide"] = rng.choice(CANVAS_SIDES)
                edge["toSide"] = rng.choice(CANVAS_SIDES)
            if rng.random() < 0.4:
                edge["fromEnd"] = rng.choice(CANVAS_ENDS)
                edge["toEnd"] = rng.choice(CANVAS_ENDS)
            if rng.random() < 0.4:
                edge["label"] = rng.choice(["線", "参照", "long label"])
            if rng.random() < 0.3:
                edge["color"] = rng.choice(["1", "4", "#abc"])
            edges.append(edge)
        return {"nodes": nodes, "edges": edges}

    def test_the_random_canvases_stay_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({
                "a.md": "# A\n", "sub/b.md": "# B\n"})
            for seed in range(30):
                rng = random.Random(seed)
                code = json.dumps(self._random_canvas(rng),
                                  ensure_ascii=False)
                first = render_canvas(code, vault=td)
                second = render_canvas(code, vault=td)
                self.assertEqual(first["errors"], second["errors"])
                self.assertEqual(first["notices"], second["notices"])
                self.assertEqual(first["svg"], second["svg"])
                if not first["errors"]:
                    self.assertIsNotNone(first["svg"])

    def test_the_geometry_stays_inside_the_viewbox(self):
        for seed in range(30):
            rng = random.Random(1000 + seed)
            code = json.dumps(self._random_canvas(rng),
                              ensure_ascii=False)
            r = render_canvas(code)
            if r["errors"]:
                continue
            svg = r["svg"]
            m = re.search(r'viewBox="0\.0 0\.0 ([0-9.]+) ([0-9.]+)"',
                          svg)
            width = float(m.group(1))
            height = float(m.group(2))
            for rect in re.finditer(
                    r'<rect x="([0-9.]+)" y="([0-9.]+)" width="([0-9.]+)"'
                    r' height="([0-9.]+)"', svg):
                x = float(rect.group(1))
                y = float(rect.group(2))
                w = float(rect.group(3))
                h = float(rect.group(4))
                self.assertGreaterEqual(x, 0.0)
                self.assertGreaterEqual(y, 0.0)
                self.assertLessEqual(x + w, width)
                self.assertLessEqual(y + h, height)

    def test_the_edge_endpoints_sit_on_the_named_sides(self):
        for seed in range(30):
            rng = random.Random(2000 + seed)
            data = self._random_canvas(rng)
            # the self edges keep their endpoints too; the check below
            # reads every edge against its own nodes
            code = json.dumps(data, ensure_ascii=False)
            r = render_canvas(code)
            if r["errors"]:
                continue
            nodes = data["nodes"]
            shift_x = 8.0 - min(node["x"] for node in nodes)
            shift_y = 8.0 - min(node["y"] for node in nodes)
            paths = re.findall(
                r'<path class="edge" d="M(-?[0-9.]+) (-?[0-9.]+) '
                r'C[-0-9. ]+ (-?[0-9.]+) (-?[0-9.]+)"', r["svg"])
            self.assertEqual(len(paths), len(data["edges"]))
            for edge, (x1, y1, x2, y2) in zip(data["edges"], paths):
                src = next(n for n in nodes
                           if n["id"] == edge["fromNode"])
                dst = next(n for n in nodes
                           if n["id"] == edge["toNode"])
                src_side = edge.get("fromSide")
                dst_side = edge.get("toSide")
                if src_side is None or dst_side is None:
                    auto_src, auto_dst = \
                        sieve_notes._canvas_default_sides(
                            (src["x"] + shift_x, src["y"] + shift_y,
                             src["width"], src["height"]),
                            (dst["x"] + shift_x, dst["y"] + shift_y,
                             dst["width"], dst["height"]))
                    src_side = src_side or auto_src
                    dst_side = dst_side or auto_dst
                for box, side, point in (
                        (src, src_side, (float(x1), float(y1))),
                        (dst, dst_side, (float(x2), float(y2)))):
                    mx, my = sieve_notes._canvas_side_point(
                        (box["x"] + shift_x, box["y"] + shift_y,
                         box["width"], box["height"]), side)
                    self.assertAlmostEqual(point[0], mx, delta=0.1)
                    self.assertAlmostEqual(point[1], my, delta=0.1)

    def test_the_input_bytes_never_move(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({
                "a.md": "# A\n",
                "c.canvas": DESIGN + "\n",
            })
            before = (vault / "c.canvas").read_bytes()
            list_canvases(vault)
            diagnose_vault(vault, checks=("canvas",))
            run_cli(["canvas", str(vault / "c.canvas")])
            out = Path(td) / "site"
            export_vault(vault, out, diagrams=True)
            self.assertEqual((vault / "c.canvas").read_bytes(), before)


class T35_09_Surface(unittest.TestCase):
    """The public surface: the vocabularies, the help and the
    self-check."""

    def test_the_finding_kinds_gained_two_words(self):
        self.assertEqual(len(FINDING_KINDS), 27)
        self.assertEqual(FINDING_KINDS[-2:],
                         ("canvas_invalid", "canvas_file_missing"))
        self.assertEqual(FINDING_KINDS[-4:-2],
                         ("view_invalid", "view_empty"))

    def test_the_help_names_the_commands(self):
        code, text = run_cli(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("`canvas FILE`", text)
        self.assertIn("`canvases PATH`", text)

    def test_the_version(self):
        code, text = run_cli(["--version"])
        self.assertEqual(code, 0)
        self.assertEqual(text, "sieve-notes 0.36.0\n")

    def test_the_self_check(self):
        code, text = sieve_notes._self_check()
        self.assertEqual((code, text), (0, "self-check ok"))


if __name__ == "__main__":
    unittest.main()
