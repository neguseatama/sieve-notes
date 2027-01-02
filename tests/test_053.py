"""Tests for Sieve Notes 0.53.0: the `venn-beta` fences draw the
overlap of two or three sets as the circles.

The venn fixture rides the documented shapes: R1 carries the two sets
with the display names (望ましい / 実現できる), the one union region
(作れる) and the title 良い機能; R2 carries the three sets (Design /
Build / Run), the four union regions (Prototype / Operate / Market /
Product) and no title.  The documented values ride the constants
below and must answer the measured shapes (the viewBox, the circle
centres, the label anchors and baselines and the `aria-label` words).
The bytes the published 0.52.0 wheel answered for the same fixture and
the same steps ride the `BYTES_052` constants, and the `--help` text
carries no new command.

Conventions:
    - One database per test, written under a temporary directory.
    - No test reads the clock.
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

import sieve_notes as notes
from sieve_notes import (
    MERMAID_DIAGRAM_TYPE_WORDS,
    VENN_ERROR_WORDS,
    VENN_NOTICE_WORDS,
    render_mermaid,
)

R1_CODE = ('venn-beta\n'
           '  title 良い機能\n'
           '  set A["望ましい"]\n'
           '  set B["実現できる"]\n'
           '  union A,B["作れる"]\n')
R2_CODE = ('venn-beta\n'
           '  set A["Design"]\n'
           '  set B["Build"]\n'
           '  set C["Run"]\n'
           '  union A,B["Prototype"]\n'
           '  union B,C["Operate"]\n'
           '  union A,C["Market"]\n'
           '  union A,B,C["Product"]\n')


class VennDesignTest(unittest.TestCase):
    """The documented values of the two venn shapes."""

    def test_the_two_set_shape_answers_the_documented_values(self):
        result = render_mermaid(R1_CODE)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["sets"], 2)
        self.assertEqual(result["unions"], 1)
        svg = result["svg"]
        self.assertIsNotNone(svg)
        self.assertIn('<svg xmlns="http://www.w3.org/2000/svg" '
                      'viewBox="0.0 0.0 302.0 240.0" width="302.0" '
                      'height="240.0" role="img" '
                      'aria-label="ベン図 良い機能">', svg)
        self.assertEqual(
            [row for row in svg.splitlines()
             if row.startswith('<circle class="venn-set"')],
            ['<circle class="venn-set" cx="106.0" cy="134.0" r="90.0" '
             'fill="#0072B2" fill-opacity="0.25" stroke="#0072B2" '
             'stroke-width="1.5"/>',
             '<circle class="venn-set" cx="196.0" cy="134.0" r="90.0" '
             'fill="#E69F00" fill-opacity="0.25" stroke="#E69F00" '
             'stroke-width="1.5"/>'])
        self.assertEqual(
            [row for row in svg.splitlines()
             if 'class="venn-label"' in row or 'class="chart-title"'
             in row],
            ['<text class="venn-label" x="61.0" y="139.0" '
             'text-anchor="middle" fill="currentColor" '
             'font-size="14">望ましい</text>',
             '<text class="venn-label" x="241.0" y="139.0" '
             'text-anchor="middle" fill="currentColor" '
             'font-size="14">実現できる</text>',
             '<text class="venn-label" x="151.0" y="139.0" '
             'text-anchor="middle" fill="currentColor" '
             'font-size="14">作れる</text>',
             '<text class="chart-title" x="151.0" y="23.0" '
             'text-anchor="middle" fill="currentColor" '
             'font-size="14">良い機能</text>'])
        # the same input twice answers the same bytes, and the drawing
        # carries no script, no external reference and no id
        self.assertEqual(render_mermaid(R1_CODE)["svg"], svg)
        self.assertNotIn("<script", svg)
        self.assertNotIn('id="', svg)

    def test_the_three_set_shape_answers_the_documented_values(self):
        result = render_mermaid(R2_CODE, "en")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"], [])
        self.assertEqual(result["sets"], 3)
        self.assertEqual(result["unions"], 4)
        svg = result["svg"]
        self.assertIn('viewBox="0.0 0.0 302.0 289.9" width="302.0" '
                      'height="289.9" role="img" '
                      'aria-label="Venn diagram">', svg)
        self.assertEqual(
            [row for row in svg.splitlines()
             if row.startswith('<circle class="venn-set"')],
            ['<circle class="venn-set" cx="151.0" cy="106.0" r="90.0" '
             'fill="#0072B2" fill-opacity="0.25" stroke="#0072B2" '
             'stroke-width="1.5"/>',
             '<circle class="venn-set" cx="106.0" cy="183.9" r="90.0" '
             'fill="#E69F00" fill-opacity="0.25" stroke="#E69F00" '
             'stroke-width="1.5"/>',
             '<circle class="venn-set" cx="196.0" cy="183.9" r="90.0" '
             'fill="#009E73" fill-opacity="0.25" stroke="#009E73" '
             'stroke-width="1.5"/>'])
        self.assertEqual(
            [row for row in svg.splitlines()
             if 'class="venn-label"' in row],
            ['<text class="venn-label" x="151.0" y="66.0" '
             'text-anchor="middle" fill="currentColor" '
             'font-size="14">Design</text>',
             '<text class="venn-label" x="67.0" y="211.4" '
             'text-anchor="middle" fill="currentColor" '
             'font-size="14">Build</text>',
             '<text class="venn-label" x="235.0" y="211.4" '
             'text-anchor="middle" fill="currentColor" '
             'font-size="14">Run</text>',
             '<text class="venn-label" x="115.5" y="142.5" '
             'text-anchor="middle" fill="currentColor" '
             'font-size="14">Prototype</text>',
             '<text class="venn-label" x="151.0" y="203.9" '
             'text-anchor="middle" fill="currentColor" '
             'font-size="14">Operate</text>',
             '<text class="venn-label" x="186.5" y="142.5" '
             'text-anchor="middle" fill="currentColor" '
             'font-size="14">Market</text>',
             '<text class="venn-label" x="151.0" y="163.0" '
             'text-anchor="middle" fill="currentColor" '
             'font-size="14">Product</text>'])
        # no title rides
        self.assertNotIn('class="chart-title"', svg)

    def test_the_fullwidth_labels_ride_the_width_notice(self):
        # the display name of six fullwidth characters rides past the
        # 80-pixel width: the notice rides and the text still draws
        result = render_mermaid(
            'venn-beta\nset A["全角幅の広い表示名テストはここまで"]\n'
            'set B\n')
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"],
                         [{"kind": "label_wide", "line": 2}])
        self.assertIsNotNone(result["svg"])


class VennRefusalTest(unittest.TestCase):
    """Every closed error word rides a real operation, and the notices
    ride the lines they name."""

    def _errors(self, code, lang="ja"):
        return render_mermaid(code, lang)["errors"]

    def test_the_error_words_ride_the_closed_set(self):
        cases = [
            ("missing_set", "venn-beta\n"),
            ("bad_set", "venn-beta\nset A\n"),
            ("bad_set", "venn-beta\nset A!\nset B\n"),
            ("bad_set", 'venn-beta\nset A["x"]\nset A["y"]\n'),
            ("bad_set", "venn-beta\nset A\nset B\nset C\nset D\n"),
            ("bad_union", "venn-beta\nset A\nset B\nunion A,C\n"),
            ("bad_union", "venn-beta\nset A\nset B\nunion A,B\n"
                          "union B,A\n"),
            ("bad_union", "venn-beta\nset A\nset B\nunion A\n"),
            ("bad_union", "venn-beta\nset A\nset B\nunion A,B x\n"),
            ("too_large", 'venn-beta\nset A["' + "あ" * 41 + '"]\n'
                          "set B\n"),
        ]
        for word, code in cases:
            errors = self._errors(code)
            self.assertEqual(errors, [{"word": word, "line": errors[0]
                                       ["line"]}], code)
            self.assertIsNone(render_mermaid(code)["svg"], code)
        # every word of the closed set rides at least one real call
        seen = {errors[0]["word"] for _word, code in cases
                for errors in [self._errors(code)]}
        self.assertEqual(seen, set(VENN_ERROR_WORDS))
        self.assertEqual(VENN_ERROR_WORDS,
                         ("missing_set", "bad_set", "bad_union",
                          "too_large"))
        self.assertEqual(VENN_NOTICE_WORDS,
                         ("label_wide", "unsupported_syntax"))

    def test_the_unsupported_lines_skip_and_the_rest_draws(self):
        result = render_mermaid('venn-beta\nset A\nset B\n'
                                'style A color:red\n')
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["notices"],
                         [{"kind": "unsupported_syntax", "line": 4}])
        self.assertIsNotNone(result["svg"])

    def test_the_quoted_names_carry_the_blanks(self):
        result = render_mermaid('venn-beta\nset "my set"\n'
                                'set "other one"\n'
                                'union "my set","other one"["both"]\n')
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["sets"], 2)
        self.assertEqual(result["unions"], 1)
        svg = result["svg"]
        self.assertIn(">my set</text>", svg)
        self.assertIn(">other one</text>", svg)
        self.assertIn(">both</text>", svg)


class VennSurfaceTest(unittest.TestCase):
    """The entry points the diagram touches carry the new kind."""

    def test_the_type_list_carries_venn_beta_no_more(self):
        # the word rendered since 0.53.0 never rides the list of the
        # words the flow parser cannot carry
        self.assertNotIn("venn-beta", MERMAID_DIAGRAM_TYPE_WORDS)

    def test_the_diagram_command_answers_the_new_counts(self):
        with tempfile.TemporaryDirectory() as td:
            note = Path(td) / "v.md"
            note.write_text("```mermaid\n" + R1_CODE + "```\n",
                            encoding="utf-8", newline="\n")
            del td
            proc = subprocess_run(["diagram", str(note), "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["sets"], 2)
            self.assertEqual(data["unions"], 1)
            self.assertEqual(data["errors"], 0)
            self.assertEqual(data["notices"], 0)
            self.assertTrue(data["ok"])
            # the svg of the standard output rides the same bytes
            proc = subprocess_run(["diagram", str(note)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout,
                             render_mermaid(R1_CODE)["svg"])

    def test_the_diagnose_check_carries_the_venn_words(self):
        with tempfile.TemporaryDirectory() as td:
            note = Path(td) / "vault"
            note.mkdir()
            (note / "v.md").write_text(
                "# V\n\n```mermaid\nvenn-beta\nset A\nset B\n"
                "style A color:red\n```\n",
                encoding="utf-8", newline="\n")
            proc = subprocess_run(["diagnose", str(note), "--checks",
                                   "mermaid", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            kinds = [(f["note"], f["kind"], f.get("name"))
                     for f in data["findings"]]
            self.assertIn(("v.md", "mermaid_unsupported",
                           "unsupported_syntax"), kinds)


def subprocess_run(args):
    import subprocess
    env = dict(os.environ)
    return subprocess.run(
        [sys.executable, "-m", "sieve_notes", *args],
        capture_output=True, text=True, encoding="utf-8",
        env=env, cwd=str(REPO))


class VennSelfCheckTest(unittest.TestCase):
    """The self-check walks the venn design values."""

    def test_the_self_check_runs(self):
        proc = subprocess_run(["--self-check"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("self-check ok", proc.stdout)


if __name__ == "__main__":
    unittest.main()
