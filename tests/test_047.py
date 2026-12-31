"""Tests for Sieve Notes 0.47.0: the ` ```mermaid ` fence draws the
packet diagrams (`packet-beta`) and the block diagrams (`block-beta`).
The packet diagram carries the `title` line and the field lines from
bit 0 without a gap or an overlap, one row carries 32 bits, a field
that crosses a row boundary splits into the row fragments with the
label on the first fragment only, and the bit number of every row head
rides the column at the left. The block diagram carries the `columns N`
line, the blocks that run left to right and move to the head of the
next row when they do not fit, the `space` word that reserves the room
of its span, and the unit width that carries the widest line of every
block over its span. Every output that does not take the new words
keeps the bytes of the previous release (the manifest
`mermaid_047.json` pins the drawings of every diagram kind and the
answers of the `graph`, `calendar`, `tasks`, `export-site` and
`export-html --diagrams` commands, taken from the published 0.46.0
wheel).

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
    BLOCK_ERROR_WORDS,
    BLOCK_LIMIT_BLOCKS,
    BLOCK_LIMIT_COLUMNS,
    BLOCK_LIMIT_TEXT,
    BLOCK_MIN_UNIT,
    BLOCK_NOTICE_WORDS,
    MERMAID_DIAGRAM_TYPE_WORDS,
    PACKET_BIT_W,
    PACKET_ERROR_WORDS,
    PACKET_LIMIT_BITS,
    PACKET_LIMIT_FIELDS,
    PACKET_LIMIT_TEXT,
    PACKET_NOTICE_WORDS,
    PACKET_ROW_BITS,
    render_chart,
    render_mermaid,
)

REPO_ROOT = Path(sieve_notes.__file__).resolve().parent
REPO_DIST = REPO_ROOT / "dist"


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

P1_CODE = ('packet-beta\n'
           '  title 通信の形式\n'
           '  0-15: "送信元ポート"\n'
           '  16-31: "宛先ポート"\n'
           '  32-63: "シーケンス番号"\n')
P2_CODE = ('packet-beta\n'
           '  0-15: "A"\n'
           '  16-39: "B"\n'
           '  40: "F"\n'
           '  41-63: "C"\n')
P3_CODE = 'packet-beta\n  0-3: "長いラベル"\n'
B1_CODE = ('block-beta\n'
           '  columns 3\n'
           '  a["入力"] b["処理"] c["出力"]\n'
           '  d["保存"]:3\n')
B2_CODE = ('block-beta\n'
           '  columns 4\n'
           '  api["API"]:2 db["データ"] space\n'
           '  cache["キャッシュ"]:4\n')
B3_CODE = 'block-beta\n  columns 2\n  a b:2 c\n'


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
        target.write_bytes(body.encode("utf-8"))
    return root


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files):
        root = Path(tempfile.mkdtemp(prefix="nt047-"))
        self.addCleanup(_rmtree, root)
        return make_vault(root, files)


def _rmtree(path):
    import shutil
    shutil.rmtree(path, ignore_errors=True)


def _boxes(svg, cls):
    """The (x, y, width[, height]) tuples of one rect class."""
    pattern = (r'<rect class="%s" x="([^"]+)" y="([^"]+)"'
               r' width="([^"]+)"(?: height="([^"]+)")?' % cls)
    return re.findall(pattern, svg)


def _view_box(svg):
    return re.search(r'viewBox="([^"]+)"', svg).group(1)


class PacketDesignTest(unittest.TestCase):
    """The documented texts of the packet diagram."""

    def test_the_design_frame_answers(self):
        answer = render_mermaid(P1_CODE)
        self.assertEqual(answer["errors"], [])
        self.assertEqual(answer["notices"], [])
        self.assertEqual(answer["fields"], 3)
        self.assertEqual(answer["rows"], 2)
        svg = answer["svg"]
        self.assertEqual(_view_box(svg), "0.0 0.0 572.0 120.0")
        self.assertIn('aria-label="パケット図 通信の形式"', svg)
        self.assertEqual(_boxes(svg, "packet-field"),
                         [("44.0", "16.0", "256.0", "44.0"),
                          ("300.0", "16.0", "256.0", "44.0"),
                          ("44.0", "60.0", "512.0", "44.0")])
        self.assertEqual(
            re.findall(r'<text class="packet-bit" x="([^"]+)" '
                       r'y="([^"]+)"[^>]*>([^<]+)</text>', svg),
            [("16.0", "43.0", "0"), ("16.0", "87.0", "32")])
        # the labels carry the first line of the stored text and the
        # full-width words never cut
        self.assertIn(">送信元ポート</text>", svg)
        self.assertIn(">シーケンス番号</text>", svg)
        self.assertEqual(svg, render_mermaid(P1_CODE)["svg"])
        self.assertNotIn("<script", svg)
        self.assertNotIn('id="', svg)

    def test_the_row_crossing_and_the_one_bit_field(self):
        answer = render_mermaid(P2_CODE)
        self.assertEqual(answer["errors"], [])
        self.assertEqual(answer["notices"], [])
        self.assertEqual(answer["fields"], 4)
        self.assertEqual(answer["rows"], 2)
        svg = answer["svg"]
        self.assertEqual(_view_box(svg), "0.0 0.0 572.0 120.0")
        self.assertEqual(_boxes(svg, "packet-field"),
                         [("44.0", "16.0", "256.0", "44.0"),
                          ("300.0", "16.0", "256.0", "44.0"),
                          ("44.0", "60.0", "128.0", "44.0"),
                          ("172.0", "60.0", "16.0", "44.0"),
                          ("188.0", "60.0", "368.0", "44.0")])
        labels = re.findall(r'<text class="packet-label"[^>]*>([^<]*)'
                            r'</text>', svg)
        self.assertEqual(labels, ["A", "B", "F", "C"])

    def test_the_wide_label_rides_the_notice_and_still_draws(self):
        answer = render_mermaid(P3_CODE)
        self.assertEqual(answer["errors"], [])
        self.assertEqual(answer["notices"],
                         [{"kind": "label_wide", "line": 2}])
        self.assertIsNotNone(answer["svg"])
        # the boundary: a label of 4 full-width characters rides the
        # fragment of 4 bits exactly (56 against 64 - 8) and draws
        # without the notice
        edge = render_mermaid('packet-beta\n  0-3: "全角四字"\n')
        self.assertEqual(edge["notices"], [])

    def test_the_missing_field_and_the_broken_chain_refuse(self):
        cases = (
            ("packet-beta\n", "missing_field", 1),
            ('packet-beta\n0-15: "a"\n17-31: "b"\n', "not_contiguous", 2),
            ('packet-beta\n5-15: "a"\n', "not_contiguous", 2),
            ('packet-beta\n0-15: "a"\n0-7: "b"\n', "not_contiguous", 2),
            ('packet-beta\n0-15 "a"\n', "bad_field", 2),
            ('packet-beta\n15-0: "a"\n', "bad_field", 2),
            ('packet-beta\n0-15: a\n', "bad_field", 2),
            ('packet-beta\n0-2047: "a"\n', None, None),
            ('packet-beta\n0-2047: "a"\n2048-2049: "b"\n', "too_large", 3),
        )
        for code, word, line in cases:
            answer = render_mermaid(code)
            if word is None:
                self.assertEqual(answer["errors"], [], code)
                continue
            self.assertEqual(answer["errors"],
                             [{"word": word, "line": line}], code)
            self.assertIsNone(answer["svg"], code)

    def test_the_limits_refuse(self):
        fields = "".join('%d-%d: "f%d"\n' % (i * 2, i * 2 + 1, i)
                         for i in range(PACKET_LIMIT_FIELDS))
        answer = render_mermaid("packet-beta\n" + fields
                                + '200-201: "x"\n')
        self.assertEqual(answer["errors"],
                         [{"word": "too_large", "line": 102}])
        answer = render_mermaid('packet-beta\n0-15: "%s"\n'
                                % ("あ" * (PACKET_LIMIT_TEXT + 1)))
        self.assertEqual(answer["errors"],
                         [{"word": "too_large", "line": 2}])
        answer = render_mermaid('packet-beta\n0-%d: "a"\n'
                                % PACKET_LIMIT_BITS)
        self.assertEqual(answer["errors"],
                         [{"word": "too_large", "line": 2}])

    def test_the_lines_outside_the_closed_forms_skip(self):
        answer = render_mermaid('packet-beta\n0-15: "a"\nsubgraph one\n'
                                '16-31: "b"\n')
        self.assertEqual(answer["notices"],
                         [{"kind": "unsupported_syntax", "line": 3}])
        self.assertEqual(answer["fields"], 2)
        self.assertIsNotNone(answer["svg"])


class BlockDesignTest(unittest.TestCase):
    """The documented texts of the block diagram."""

    def test_the_design_grid_answers(self):
        answer = render_mermaid(B1_CODE)
        self.assertEqual(answer["errors"], [])
        self.assertEqual(answer["notices"], [])
        self.assertEqual(answer["blocks"], 4)
        self.assertEqual(answer["rows"], 2)
        svg = answer["svg"]
        self.assertEqual(_view_box(svg), "0.0 0.0 244.0 136.0")
        self.assertIn('aria-label="ブロック図"', svg)
        self.assertEqual(_boxes(svg, "block-box"),
                         [("16.0", "16.0", "60.0", "44.0"),
                          ("92.0", "16.0", "60.0", "44.0"),
                          ("168.0", "16.0", "60.0", "44.0"),
                          ("16.0", "76.0", "212.0", "44.0")])
        self.assertEqual(
            re.findall(r'<text class="block-text" x="([^"]+)" '
                       r'y="([^"]+)"', svg),
            [("46.0", "43.0"), ("122.0", "43.0"), ("198.0", "43.0"),
             ("122.0", "103.0")])
        self.assertEqual(svg, render_mermaid(B1_CODE)["svg"])
        self.assertNotIn("<script", svg)
        self.assertNotIn('id="', svg)

    def test_the_spans_and_the_space_answer(self):
        answer = render_mermaid(B2_CODE)
        self.assertEqual(answer["errors"], [])
        self.assertEqual(answer["notices"], [])
        self.assertEqual(answer["blocks"], 3)
        self.assertEqual(answer["rows"], 2)
        svg = answer["svg"]
        self.assertEqual(_view_box(svg), "0.0 0.0 376.0 136.0")
        self.assertEqual(_boxes(svg, "block-box"),
                         [("16.0", "16.0", "164.0", "44.0"),
                          ("196.0", "16.0", "74.0", "44.0"),
                          ("16.0", "76.0", "344.0", "44.0")])

    def test_the_blocks_move_to_the_next_row_head(self):
        answer = render_mermaid(B3_CODE)
        self.assertEqual(answer["errors"], [])
        self.assertEqual(answer["notices"], [])
        self.assertEqual(answer["blocks"], 3)
        self.assertEqual(answer["rows"], 3)
        svg = answer["svg"]
        self.assertEqual(_view_box(svg), "0.0 0.0 144.0 196.0")
        self.assertEqual(_boxes(svg, "block-box"),
                         [("16.0", "16.0", "48.0", "44.0"),
                          ("16.0", "76.0", "112.0", "44.0"),
                          ("16.0", "136.0", "48.0", "44.0")])

    def test_the_label_wraps_at_the_br(self):
        answer = render_mermaid('block-beta\n  columns 2\n'
                                '  a["一行"]\n  b["二行<br/>目"]\n')
        svg = answer["svg"]
        # the row of the two-line label carries the height 64 (the
        # lines 2 x 20 + 24) and the text runs over two tspans
        self.assertIn('height="64.0"', svg)
        self.assertEqual(svg.count("<tspan"), 2)
        self.assertIn(">二行</tspan>", svg)

    def test_the_errors_ride_the_closed_words(self):
        cases = (
            ("block-beta\n", "missing_block", 1),
            ("block-beta\ncolumns 13\n", "bad_columns", 2),
            ("block-beta\ncolumns 0\n", "bad_columns", 2),
            ("block-beta\ncolumns abc\n", "bad_columns", 2),
            ("block-beta\na[\"x\"]\ncolumns 3\n", "bad_columns", 3),
            ("block-beta\na[\"x\"]\na[\"y\"]\n", "bad_block", 3),
            ("block-beta\ncolumns 2\na:3\n", "bad_span", 3),
            ("block-beta\nspace:0\n", "bad_span", 2),
            ("block-beta\na[\"x\n", "bad_block", 2),
            ("block-beta\nあ[\"x\"]\n", "bad_block", 2),
        )
        for code, word, line in cases:
            answer = render_mermaid(code)
            if word is None:
                self.assertEqual(answer["errors"], [], code)
                continue
            self.assertEqual(answer["errors"],
                             [{"word": word, "line": line}], code)
            self.assertIsNone(answer["svg"], code)

    def test_the_too_large_refuses(self):
        blocks = " ".join('b%d["x"]' % i for i in range(BLOCK_LIMIT_BLOCKS))
        answer = render_mermaid("block-beta\n%s b100[\"x\"]\n" % blocks)
        self.assertEqual(answer["errors"],
                         [{"word": "too_large", "line": 2}])
        answer = render_mermaid('block-beta\na["%s"]\n'
                                % ("あ" * (BLOCK_LIMIT_TEXT + 1)))
        self.assertEqual(answer["errors"],
                         [{"word": "too_large", "line": 2}])

    def test_the_lines_outside_the_closed_forms_skip(self):
        answer = render_mermaid('block-beta\na["入力"]\na --> b\n'
                                'block:nest\nb["保存"]\nc("丸")\n')
        self.assertEqual(
            answer["notices"],
            [{"kind": "unsupported_syntax", "line": 3},
             {"kind": "unsupported_syntax", "line": 4},
             {"kind": "unsupported_syntax", "line": 6}])
        self.assertEqual(answer["blocks"], 2)
        self.assertIsNotNone(answer["svg"])

    def test_the_multispan_space_reserves_the_room(self):
        answer = render_mermaid('block-beta\n  columns 4\n'
                                '  a["x"] space:2 b["y"]\n')
        svg = answer["svg"]
        self.assertEqual(_boxes(svg, "block-box"),
                         [("16.0", "16.0", "48.0", "44.0"),
                          ("208.0", "16.0", "48.0", "44.0")])


class VocabularyTest(unittest.TestCase):
    """The closed words of the two diagrams and the type list."""

    def test_the_packet_words_ride(self):
        self.assertEqual(PACKET_ERROR_WORDS,
                         ("missing_field", "bad_field",
                          "not_contiguous", "too_large"))
        self.assertEqual(PACKET_NOTICE_WORDS,
                         ("label_wide", "unsupported_syntax"))
        self.assertEqual(PACKET_ROW_BITS, 32)
        self.assertEqual(PACKET_BIT_W, 16)
        self.assertEqual(PACKET_LIMIT_FIELDS, 100)
        self.assertEqual(PACKET_LIMIT_BITS, 2048)
        self.assertEqual(PACKET_LIMIT_TEXT, 60)

    def test_the_block_words_ride(self):
        self.assertEqual(BLOCK_ERROR_WORDS,
                         ("missing_block", "bad_block", "bad_columns",
                          "bad_span", "too_large"))
        self.assertEqual(BLOCK_NOTICE_WORDS, ("unsupported_syntax",))
        self.assertEqual(BLOCK_LIMIT_BLOCKS, 100)
        self.assertEqual(BLOCK_LIMIT_COLUMNS, 12)
        self.assertEqual(BLOCK_LIMIT_TEXT, 60)
        self.assertEqual(BLOCK_MIN_UNIT, 48)

    def test_the_type_list_carries_block_beta_no_more(self):
        self.assertEqual(
            MERMAID_DIAGRAM_TYPE_WORDS,
            ("zenuml", "xychart", "requirementDiagram",
             "flowchart-v2", "C4Context", "C4Container"))
        # the two drawn headers answer their own subsets now
        for header in ("packet-beta", "block-beta"):
            answer = render_mermaid(header + "\n")
            self.assertNotIn(
                "unsupported_diagram_type",
                [error["word"] for error in answer["errors"]], header)

    def test_the_aria_words_ride_both_languages(self):
        words = sieve_notes.MERMAID_WORDS
        self.assertEqual(words["aria-packet"],
                         {"ja": "パケット図", "en": "Packet diagram"})
        self.assertEqual(words["aria-block"],
                         {"ja": "ブロック図", "en": "Block diagram"})
        answer = render_mermaid(P1_CODE, lang="en")
        self.assertIn('aria-label="Packet diagram 通信の形式"',
                      answer["svg"])
        answer = render_mermaid(B1_CODE, lang="en")
        self.assertIn('aria-label="Block diagram"', answer["svg"])


class CliAnswerTest(TempVaultTest):
    """The `diagram` command, the diagnose check and the exports carry
    the two diagrams."""

    def test_the_diagram_command_answers_the_new_counts(self):
        note = self.make_vault({"p.md": "```mermaid\n" + P1_CODE
                                        + "```\n",
                                "b.md": "```mermaid\n" + B1_CODE
                                        + "```\n"})
        code, out = run_cli(["diagram", str(note / "p.md"), "--json"])
        self.assertEqual(code, 0, out)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["fields"], 3)
        self.assertEqual(data["rows"], 2)
        self.assertEqual(data["errors"], 0)
        self.assertEqual(data["notices"], 0)
        self.assertTrue(data["ok"])
        code, out = run_cli(["diagram", str(note / "b.md"), "--json"])
        self.assertEqual(code, 0, out)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["blocks"], 4)
        self.assertEqual(data["rows"], 2)
        # the svg of the standard output rides the same bytes
        code, out = run_cli(["diagram", str(note / "p.md")])
        self.assertEqual(code, 0, out)
        self.assertEqual(out, render_mermaid(P1_CODE)["svg"]
                         .encode("utf-8"))

    def test_the_diagram_exit_codes_ride_the_words(self):
        note = self.make_vault({
            "clean.md": "```mermaid\n" + P1_CODE + "```\n",
            "notice.md": "```mermaid\n" + P3_CODE + "```\n",
            "broken.md": "```mermaid\npacket-beta\n```\n",
        })
        code, _ = run_cli(["diagram", str(note / "clean.md")])
        self.assertEqual(code, 0)
        code, out = run_cli(["diagram", str(note / "notice.md")])
        self.assertEqual(code, 1)
        self.assertIn(b"notice label_wide line 2", out)
        code, out = run_cli(["diagram", str(note / "broken.md")])
        self.assertEqual(code, 2)
        self.assertIn(b"error missing_field line 1", out)

    def test_the_diagnose_check_carries_the_two_diagrams(self):
        note = self.make_vault({
            "p.md": "# P\n\n```mermaid\npacket-beta\n17-31: \"a\"\n```\n",
            "b.md": "# B\n\n```mermaid\nblock-beta\na --> b\n```\n",
        })
        code, out = run_cli(["diagnose", str(note), "--checks",
                             "mermaid", "--json"])
        self.assertEqual(code, 0, out)
        data = json.loads(out.decode("utf-8"))
        kinds = [(f["note"], f["kind"], f.get("name"))
                 for f in data["findings"]]
        self.assertIn(("p.md", "mermaid_syntax_error",
                       "not_contiguous"), kinds)
        self.assertIn(("b.md", "mermaid_unsupported",
                       "unsupported_syntax"), kinds)

    def test_the_export_embeds_the_two_diagrams(self):
        note = self.make_vault({"p.md": "# P\n\n```mermaid\n" + P1_CODE
                                        + "```\n\n```mermaid\n"
                                        + B1_CODE + "```\n"})
        html_root = Path(tempfile.mkdtemp(prefix="nt047-html-"))
        self.addCleanup(_rmtree, html_root)
        out_dir = html_root / "out"
        code, out = run_cli(["export-html", str(note), "p.md",
                             "--out", str(out_dir), "--diagrams"])
        self.assertEqual(code, 0, out)
        page = (out_dir / "p.html").read_bytes()
        self.assertIn(b'<figure class="diagram">', page)
        self.assertIn('aria-label="パケット図 通信の形式"'
                      .encode("utf-8"), page)
        self.assertIn('aria-label="ブロック図"'.encode("utf-8"), page)


class Bytes046Test(unittest.TestCase):
    """The bytes the published 0.46.0 wheel answered stay: every
    diagram kind, and the `graph`, `calendar`, `tasks`, `export-site`
    and `export-html --diagrams` answers."""

    def test_the_renders_keep_the_046_bytes(self):
        for name, pinned in sorted(FIXTURE_047["renders"].items()):
            kind = FIXTURE_047["codes"][name]["kind"]
            code = FIXTURE_047["codes"][name]["code"]
            result = (render_chart(code) if kind == "chart"
                      else render_mermaid(code))
            self.assertEqual(result, pinned, name)

    def test_the_cli_answers_keep_the_046_bytes(self):
        import shutil
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "vault"
            make_vault(root, FIXTURE_047["vault"])
            steps = FIXTURE_047["cli"]
            targets = {"export_site": Path(td) / "site",
                       "export_site_diagrams": Path(td) / "site2",
                       "export_html_diagrams": Path(td) / "html"}
            for name, step in sorted(steps.items()):
                argv = [str(root) if part == "@V@" else part
                        for part in
                        _step_argv(name, FIXTURE_047)]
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


def _step_argv(name, fixture):
    """The argv of one CLI step, with the placeholders left in."""
    codes = {
        "graph_svg": ("graph", "@V@", "--format", "svg"),
        "calendar_month": ("calendar", "@V@", "--month", "2026-12"),
        "tasks_counts": ("tasks", "@V@"),
        "export_site": ("export-site", "@V@", "@SITE@"),
        "export_site_diagrams": ("export-site", "@V@", "@SITE2@",
                                 "--diagrams"),
        "export_html_diagrams": ("export-html", "@V@", "a.md",
                                 "--out", "@HTML@", "--diagrams"),
    }
    return list(codes[name])


class PacketEpubTest(TempVaultTest):
    """The EPUB of the two diagrams passes epubcheck."""

    def test_the_epub_of_the_two_diagrams_passes_epubcheck(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        root = self.make_vault({"p.md": "# P\n\n```mermaid\n" + P1_CODE
                                        + "```\n\n```mermaid\n"
                                        + B1_CODE + "```\n"})
        out = Path(tempfile.mkdtemp(prefix="nt047-epub-")) / "p.epub"
        self.addCleanup(_rmtree, out.parent)
        data = sieve_notes.export_epub(str(root), str(out),
                                       on_exists="overwrite")
        self.assertIsNone(data.get("error"))
        from epubcheck import EpubCheck
        result = EpubCheck(str(out))
        self.assertTrue(result.valid, result.messages)


class PacketWheelTest(TempVaultTest):
    """The installed wheel carries the two diagrams (the fresh virtual
    environment, `python -I`)."""

    def test_the_wheel_answers_the_two_diagrams(self):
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
            wheel = wheels[-1]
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
                note = self.make_vault({"p.md": "```mermaid\n" + P1_CODE
                                                + "```\n\n```mermaid\n"
                                                + B1_CODE + "```\n"})
                probe = (
                    "import sieve_notes as sn\n"
                    "p = sn.render_mermaid(%s)\n"
                    "print(p['fields'], p['rows'], p['errors'],\n"
                    "      p['svg'] is not None)\n"
                    "b = sn.render_mermaid(%s)\n"
                    "print(b['blocks'], b['rows'], b['errors'])\n"
                    "print('packet-field' in p['svg'],"
                    " 'block-box' in b['svg'])\n"
                    % (repr(P1_CODE), repr(B1_CODE)))
                run = subprocess.run(
                    [str(py), "-I", "-X", "utf8", "-c", probe],
                    capture_output=True, encoding="utf-8",
                    errors="replace", env=env)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(
                    run.stdout.strip().split("\n"),
                    ["3 2 [] True", "4 2 []", "True True"])
                cli = subprocess.run(
                    [str(py), "-I", "-X", "utf8", "-m", "sieve_notes",
                     "diagram", str(note / "p.md"), "--json"],
                    capture_output=True, encoding="utf-8",
                    errors="replace", env=env)
                self.assertEqual(cli.returncode, 0, cli.stderr)
                data = json.loads(cli.stdout)
                self.assertEqual(data["fields"], 3)
                self.assertEqual(data["rows"], 2)
        finally:
            if work.exists():
                for f in work.glob("sieve_notes-*.whl"):
                    f.unlink()


if __name__ == "__main__":
    unittest.main()
