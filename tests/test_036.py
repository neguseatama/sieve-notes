"""Tests for Sieve Notes 0.39.0: the ```mermaid fence draws the class
diagrams (`classDiagram`) through the same engine as the other subsets:
the three-band boxes (the stereotype band over the name, the attribute
band and the method band), the eight relation tokens of the closed set
with one arrowhead marker per relation kind, the quoted multiplicities
beside the line, the layering that puts the marked side one layer above
its partner, and the closed error and notice words (the `class_none`
error stops the draw and rides the exit code 2 of the `diagram`
command; the unsupported lines ride out with a notice while the rest
draws).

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
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import sieve_notes
from sieve_notes import (
    CLASS_ERROR_WORDS,
    CLASS_LIMIT_CLASSES,
    CLASS_LIMIT_RELATIONS,
    CLASS_LIMIT_TEXT,
    CLASS_NOTICE_WORDS,
    CLASS_RELATIONS,
    CLASS_UNSUPPORTED_HEADS,
    CLASS_VISIBILITY,
    DIAGNOSE_CHECKS,
    FINDING_KINDS,
    MERMAID_DIAGRAM_TYPE_WORDS,
    MERMAID_LIMIT_TEXT,
    diagnose_vault,
    export_epub,
    export_html,
    export_vault,
    render_canvas,
    render_mermaid,
)


def _find_repo_root():
    """The root that carries `tests/fixtures` (the repository in the
    checkout, the copied tree of the wheel feature check)."""
    here = Path(__file__).resolve().parent
    for cand in (here, *here.parents):
        if (cand / "tests" / "fixtures" / "class_036.json").is_file():
            return cand
    return here


REPO = _find_repo_root()
FIXTURE_036 = json.loads(
    (REPO / "tests" / "fixtures" / "class_036.json")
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
        root = Path(tempfile.mkdtemp(prefix="nt036-"))
        return make_vault(root, files)


DESIGN = FIXTURE_036["design"]["code"]
DESIGN_SVG = FIXTURE_036["design"]["svg"]
SIX = FIXTURE_036["six"]["code"]
SIX_SVG = FIXTURE_036["six"]["svg"]
MULTI = FIXTURE_036["multi"]["code"]
MULTI_SVG = FIXTURE_036["multi"]["svg"]


class T36_01_ClassNotation(unittest.TestCase):
    """The closed class subset: the declarations, the members, the
    stereotype and the words that the reader accepts."""

    def test_the_declaration_forms(self):
        r = render_mermaid("classDiagram\nclass A\nclass B\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["classes"], 2)
        self.assertEqual(r["relations"], 0)
        r = render_mermaid("classDiagram\nclass A {\n  +name\n}\n"
                           "class B\nclass C\nA <|-- B\nA <|-- C\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["classes"], 3)
        self.assertEqual(r["relations"], 2)
        # the bodies fill the class they declare again
        r = render_mermaid("classDiagram\nclass A\nclass A {\n"
                           "  +name\n  +go()\n}\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["classes"], 1)
        svg = r["svg"]
        self.assertIn(">+name<", svg)
        self.assertIn(">+go()<", svg)

    def test_the_members(self):
        r = render_mermaid("classDiagram\nclass A {\n  +attr\n  -priv\n"
                           "  #prot\n  ~pack\n  +go()\n  -hide()\n}\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["classes"], 1)
        svg = r["svg"]
        # four attribute lines and two method lines: the bands are
        # 4 * 20 + 12 = 92 and 2 * 20 + 12 = 52, the box 44 + 92 + 52
        self.assertIn('height="188.0"', svg)
        self.assertEqual(svg.count(">+attr<"), 1)
        self.assertEqual(svg.count(">-hide()<"), 1)
        # the one-line form rides the same bands
        r = render_mermaid("classDiagram\nA : +attr\nA : +go()\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["classes"], 1)
        svg = r["svg"]
        self.assertIn(">+attr<", svg)
        self.assertIn(">+go()<", svg)
        self.assertIn('height="108.0"', svg)

    def test_the_stereotype(self):
        code = ("classDiagram\nclass Shape {\n  <<interface>>\n"
                "  +area()\n}\nclass Dot\nShape <|-- Dot\n")
        r = render_mermaid(code)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["notices"], [])
        svg = r["svg"]
        self.assertIn("&lt;&lt;interface&gt;&gt;<", svg)
        # the stereotype band rides 20 over the name band: 20 + 44 +
        # the empty attribute band 12 + the method band 32
        self.assertIn('height="108.0"', svg)
        # two bands per box (the Shape carries the stereotype): 4 in
        # the whole SVG
        self.assertEqual(svg.count('class="band"'), 4)
        # the same input never moves
        self.assertEqual(svg, render_mermaid(code)["svg"])

    def test_the_word_lists_stay_closed(self):
        self.assertEqual(
            CLASS_ERROR_WORDS,
            ("missing_header", "unsupported_diagram_type", "class_none",
             "bad_relation", "bad_member", "too_large"))
        self.assertEqual(CLASS_NOTICE_WORDS, ("unsupported_syntax",))
        self.assertEqual(
            CLASS_RELATIONS,
            {"<|--": ("inherit", "solid"), "*--": ("compose", "solid"),
             "o--": ("aggregate", "solid"), "-->": ("associate", "solid"),
             "..>": ("depend", "dotted"), "..|>": ("realize", "dotted"),
             "--": ("plain", "solid"), "..": ("plain", "dotted")})
        self.assertEqual(CLASS_VISIBILITY, ("+", "-", "#", "~"))
        self.assertEqual(
            CLASS_UNSUPPORTED_HEADS,
            ("note", "namespace", "direction", "click", "cssClass",
             "title"))
        self.assertEqual(CLASS_LIMIT_CLASSES, 200)
        self.assertEqual(CLASS_LIMIT_RELATIONS, 200)
        self.assertEqual(CLASS_LIMIT_TEXT, MERMAID_LIMIT_TEXT)
        self.assertEqual(CLASS_LIMIT_TEXT, 200)

    def test_the_type_word_leaves_the_list(self):
        self.assertNotIn("classDiagram", MERMAID_DIAGRAM_TYPE_WORDS)
        # 0.39.0: the journey and the quadrant chart draw now, so the
        # two type words leave the list the same way
        self.assertNotIn("journey", MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertNotIn("quadrantChart", MERMAID_DIAGRAM_TYPE_WORDS)
        for word in ("gitGraph", "zenuml"):
            self.assertIn(word, MERMAID_DIAGRAM_TYPE_WORDS)
        # a diagram header past the first line is a line the relation
        # reading cannot carry (the same rule the other subsets ride)
        failed = render_mermaid("classDiagram\nflowchart LR\nA --> B\n")
        self.assertEqual(failed["svg"], None)
        self.assertEqual(failed["errors"],
                         [{"word": "bad_relation", "line": 2}])


class T36_02_ClassDesignValues(unittest.TestCase):
    """The design values: the three-band boxes, the layering that puts
    the marked side above, and the pinned bytes of the design."""

    def test_the_design_counts(self):
        r = render_mermaid(DESIGN)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["notices"], [])
        self.assertEqual(r["classes"], 2)
        self.assertEqual(r["relations"], 1)
        self.assertEqual(r["markers"], 1)
        self.assertEqual(r["svg"], DESIGN_SVG)

    def test_the_design_geometry(self):
        svg = render_mermaid(DESIGN)["svg"]
        # the Animal box: 96 wide (the widest line +speak() rides 64)
        # and 108 high (44 + 32 + 32)
        self.assertIn('<rect x="8.0" y="8.0" width="96.0" '
                      'height="108.0"', svg)
        # the Dog box: 56 wide and 68 high (44 + 12 + 12), below
        self.assertIn('<rect x="8.0" y="188.0" width="56.0" '
                      'height="68.0"', svg)
        # the inheritance polyline runs from the Dog top edge up to
        # the Animal bottom edge, the hollow triangle on the Animal
        self.assertIn('d="M36.0 188.0 L36.0 152.0 L56.0 152.0 '
                      'L56.0 116.0"', svg)
        self.assertIn('marker-end="url(#arrow)"', svg)
        self.assertIn('<path d="M0.0 0.0 L8.0 4.0 L0.0 8.0 Z" '
                      'fill="none" stroke="currentColor"/></marker>', svg)
        # the members ride left at the box padding, the lines 20 apart
        self.assertIn('x="24.0" y="73.0"', svg)
        self.assertIn(">+name<", svg)
        self.assertIn('x="24.0" y="105.0"', svg)
        self.assertIn(">+speak()<", svg)
        self.assertEqual(svg.count('class="band"'), 4)
        # the name rides the band middle
        self.assertIn('x="56.0" y="35.0"', svg)
        self.assertIn('x="36.0" y="215.0"', svg)

    def test_the_determinism(self):
        self.assertEqual(render_mermaid(DESIGN)["svg"],
                         render_mermaid(DESIGN)["svg"])
        self.assertEqual(render_mermaid(SIX)["svg"],
                         render_mermaid(SIX)["svg"])
        self.assertEqual(render_mermaid(MULTI)["svg"],
                         render_mermaid(MULTI)["svg"])

    def test_the_english_words(self):
        svg = render_mermaid(DESIGN, lang="en")["svg"]
        self.assertIn('aria-label="Class diagram"', svg)
        svg = render_mermaid(SIX, lang="en")["svg"]
        self.assertIn('aria-label="Class diagram"', svg)


class T36_03_ClassErrors(unittest.TestCase):
    """Every error word, with the line it stops on."""

    def check(self, code, word, line):
        r = render_mermaid(code)
        self.assertEqual(r["svg"], None, code)
        self.assertEqual(r["errors"], [{"word": word, "line": line}],
                         code)
        return r

    def test_the_error_words(self):
        self.check("classDiagram\n", "class_none", 1)
        self.check("classDiagram\n  \n", "class_none", 1)
        self.check("classDiagram\nA ?? B\n", "bad_relation", 2)
        self.check("classDiagram\nA\n", "bad_relation", 2)
        for token in ("--|>", "--*", "--o", "<--", "<..", "<|.."):
            self.check("classDiagram\nA %s B\n" % token, "bad_relation",
                       2)
        self.check("classDiagram\nA <|-- B -- C\n", "bad_relation", 2)
        self.check('classDiagram\n"A" -- B\n', "bad_relation", 2)
        self.check('classDiagram\nA -- B"1"\n', "bad_relation", 2)
        self.check('classDiagram\nA "1" B\n', "bad_relation", 2)
        self.check('classDiagram\nA "1 -- B\n', "bad_relation", 2)
        self.check('classDiagram\nA "" -- B\n', "bad_relation", 2)
        self.check("classDiagram\nA-b B\n", "bad_relation", 2)
        self.check("classDiagram\nA.b B\n", "bad_relation", 2)
        self.check("classDiagram\nclass A {\n+name\n", "bad_member", 2)
        self.check("classDiagram\nclass {\n}\n", "bad_member", 2)
        self.check("classDiagram\nclass A B {\n}\n", "bad_member", 2)
        self.check("classDiagram\nclass A {\n+name}\n}\n", "bad_member",
                   3)
        self.check("classDiagram\nA : \n", "bad_member", 2)
        self.check("note\n", "missing_header", 1)
        self.check("gitGraph\n", "unsupported_diagram_type", 1)
        # a diagram header past the first line reads as a line the
        # relation reading cannot carry
        self.check("classDiagram\nsequenceDiagram\nA->>B: x\n",
                   "bad_relation", 2)

    def test_the_limits(self):
        many = ["classDiagram"] + ["class C%d" % i for i in range(200)]
        r = render_mermaid("\n".join(many) + "\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["classes"], 200)
        many.append("class C200")
        self.check("\n".join(many) + "\n", "too_large", 202)
        # the automatic classes count as well: A, B and the B0..B198
        # of the relations ride 201 classes
        rels = ["classDiagram", "class A", "class B"]
        rels += ["A -- B%d" % i for i in range(199)]
        self.check("\n".join(rels) + "\n", "too_large", 202)
        # the relations of one pair carry the limit without the class
        # growth
        rels = ["classDiagram", "class A", "class B"]
        rels += ["A -- B" for _ in range(200)]
        r = render_mermaid("\n".join(rels) + "\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["relations"], 200)
        self.check("\n".join(rels) + "\nA -- B\n", "too_large", 204)
        self.check("classDiagram\nA -- %s\n" % ("x" * 201), "too_large",
                   2)
        self.check("classDiagram\nA -- B : %s\n" % ("x" * 201),
                   "too_large", 2)
        self.check("classDiagram\nclass A {\n%s\n}\n" % ("+" + "x" * 200),
                   "too_large", 3)

    def test_the_first_error_wins(self):
        r = self.check("classDiagram\nA ?? B\nclass A {\n", "bad_relation",
                       2)
        self.assertEqual(r["classes"], 0)


class T36_04_ClassNotices(unittest.TestCase):
    """The notice word keeps the line number and the rest draws."""

    def test_the_unsupported_heads(self):
        for head in CLASS_UNSUPPORTED_HEADS:
            code = ("classDiagram\n%s x\nclass A {\n+name\n}\nclass B\n"
                    "A -- B\n" % head)
            r = render_mermaid(code)
            self.assertEqual(r["errors"], [], head)
            self.assertEqual([(n["kind"], n["line"]) for n in
                              r["notices"]],
                             [("unsupported_syntax", 2)], head)
            self.assertEqual(r["classes"], 2, head)
            self.assertEqual(r["relations"], 1, head)

    def test_the_generics(self):
        r = render_mermaid("classDiagram\nclass A~T~\nclass B\nA -- B\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_syntax", 2)])
        self.assertEqual(r["classes"], 2)
        self.assertEqual(r["relations"], 1)
        # the generics member rides out too
        r = render_mermaid("classDiagram\nclass A {\n  +get(T~)\n"
                           "  +name\n}\nclass B\nA -- B\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_syntax", 3)])
        svg = r["svg"]
        self.assertNotIn(">+get(T~)<", svg)
        self.assertIn(">+name<", svg)

    def test_the_stereotype_position(self):
        r = render_mermaid("classDiagram\nclass A {\n  +name\n"
                           "  <<interface>>\n}\nclass B\nA -- B\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_syntax", 4)])
        self.assertNotIn("><<interface>><", r["svg"])

    def test_the_dotted_comment_directive(self):
        r = render_mermaid("classDiagram\n%%{init}%%\nclass A\n"
                           "class B\nA -- B\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual([(n["kind"], n["line"]) for n in r["notices"]],
                         [("unsupported_syntax", 2)])


class T36_05_ClassRelations(unittest.TestCase):
    """The eight relation tokens, the six marker kinds, the labels and
    the multiplicities, and the layering."""

    def test_the_six_marker_kinds(self):
        r = render_mermaid(SIX)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["relations"], 6)
        self.assertEqual(r["markers"], 6)
        self.assertEqual(r["svg"], SIX_SVG)
        svg = r["svg"]
        self.assertEqual(svg.count("<marker "), 6)
        for number in ("", "-2", "-3", "-4", "-5", "-6"):
            self.assertIn('id="arrow%s"' % number, svg)
        # the hollow triangle, the filled diamond, the hollow diamond
        # and the open arrowheads keep their shapes
        self.assertIn('<path d="M0.0 0.0 L8.0 4.0 L0.0 8.0 Z" '
                      'fill="none" stroke="currentColor"/></marker>',
                      svg)
        self.assertIn('<path d="M0.0 4.0 L4.0 0.0 L8.0 4.0 L4.0 8.0 Z" '
                      'fill="currentColor"/></marker>', svg)
        self.assertIn('<path d="M0.0 4.0 L4.0 0.0 L8.0 4.0 L4.0 8.0 Z" '
                      'fill="none" stroke="currentColor"/></marker>',
                      svg)
        self.assertEqual(svg.count(
            '<path d="M0.0 0.0 L8.0 4.0 L0.0 8.0" fill="none" '
            'stroke="currentColor"/></marker>'), 2)

    def test_the_plain_relations(self):
        r = render_mermaid("classDiagram\nclass A\nclass B\nA -- B\n"
                           "A .. B\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["relations"], 2)
        self.assertEqual(r["markers"], 0)
        svg = r["svg"]
        self.assertEqual(svg.count("<marker "), 0)
        self.assertEqual(svg.count('stroke-dasharray="4 3"'), 1)
        self.assertIn('d="M48.0 42.0 L88.0 42.0"', svg)

    def test_the_multiplicities(self):
        r = render_mermaid(MULTI)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["notices"], [])
        self.assertEqual(r["classes"], 2)
        self.assertEqual(r["relations"], 1)
        self.assertEqual(r["svg"], MULTI_SVG)
        svg = r["svg"]
        # the multiplicities ride 16px along the line, 6px above it
        self.assertIn('<text class="edge-label" x="136.0" y="56.0" '
                      'text-anchor="middle"', svg)
        self.assertIn(">1<", svg)
        self.assertIn('<text class="edge-label" x="144.0" y="56.0" '
                      'text-anchor="middle"', svg)
        self.assertIn(">*<", svg)
        # the label rides the middle of the line
        self.assertIn(">持つ<", svg)

    def test_the_labels(self):
        r = render_mermaid("classDiagram\nclass A\nclass B\nA --> B : "
                           "uses\n")
        self.assertEqual(r["errors"], [])
        svg = r["svg"]
        self.assertIn('class="edge-label"', svg)
        self.assertIn(">uses<", svg)

    def test_the_layering(self):
        # the marked side sits one layer above its partner
        r = render_mermaid("classDiagram\nA <|-- B\nB <|-- C\n")
        svg = r["svg"]
        self.assertIn('<rect x="8.0" y="8.0"', svg)
        self.assertIn('<rect x="8.0" y="148.0"', svg)
        self.assertIn('<rect x="8.0" y="288.0"', svg)
        # the realization puts the right side above
        r = render_mermaid("classDiagram\nA ..|> B\n")
        svg = r["svg"]
        self.assertIn('<rect x="8.0" y="8.0" width="40.0" '
                      'height="68.0"', svg)  # B above
        self.assertIn('<rect x="8.0" y="148.0" width="40.0" '
                      'height="68.0"', svg)  # A below
        # the association layers nothing: both classes ride one row
        r = render_mermaid("classDiagram\nA --> B\n")
        svg = r["svg"]
        self.assertIn('<rect x="8.0" y="8.0"', svg)
        self.assertIn('<rect x="88.0" y="8.0"', svg)
        # the composition and the aggregation put the left side above
        r = render_mermaid("classDiagram\nA *-- B\nA o-- C\n")
        svg = r["svg"]
        self.assertIn('<rect x="8.0" y="8.0"', svg)   # A above
        self.assertIn('<rect x="8.0" y="148.0"', svg)  # B below

    def test_the_auto_classes(self):
        # a name the relations name first rides an empty box
        r = render_mermaid("classDiagram\nA <|-- B\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["classes"], 2)
        svg = r["svg"]
        self.assertEqual(svg.count('class="band"'), 4)
        self.assertIn('<rect x="8.0" y="8.0" width="40.0" '
                      'height="68.0"', svg)


class T36_06_ClassCommand(TempVaultTest):
    """The `diagram` command: the JSON counts, the exit codes and the
    SVG file."""

    def test_the_json_form(self):
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"cl/c.md": DESIGN})
            code, out = run_cli(["diagram", str(root / "cl" / "c.md"),
                                 "--json"])
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertEqual(data["command"], "diagram")
            self.assertTrue(data["ok"])
            self.assertEqual(data["notices"], 0)
            self.assertEqual(data["errors"], 0)
            self.assertEqual(data["classes"], 2)
            self.assertEqual(data["relations"], 1)

    def test_the_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({
                "err.md": "classDiagram\n",
                "noted.md": ("classDiagram\nnote for A \"x\"\nclass A\n"
                             "class B\nA -- B\n"),
            })
            code, out = run_cli(["diagram", str(root / "err.md"),
                                 "--json"])
            self.assertEqual(code, 2)
            data = json.loads(out)
            self.assertEqual(data["errors"], 1)
            self.assertEqual(data["classes"], 0)
            self.assertFalse(data["ok"])
            code, out = run_cli(["diagram", str(root / "noted.md"),
                                 "--json"])
            self.assertEqual(code, 1)
            data = json.loads(out)
            self.assertEqual(data["notices"], 1)
            self.assertEqual(data["errors"], 0)
            self.assertEqual(data["classes"], 2)
            self.assertFalse(data["ok"])

    def test_the_svg_file_out(self):
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"cl/c.md": DESIGN})
            out_path = Path(td) / "c.svg"
            code, _ = run_cli(["diagram", str(root / "cl" / "c.md"),
                               "-o", str(out_path)])
            self.assertEqual(code, 0)
            self.assertEqual(out_path.read_bytes(),
                             DESIGN_SVG.encode("utf-8"))

    def test_the_japanese_diagram(self):
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"cl/jp.md": MULTI})
            code, out = run_cli(["diagram", str(root / "cl" / "jp.md")])
            self.assertEqual(code, 0)
            self.assertEqual(out.encode("utf-8"),
                             MULTI_SVG.encode("utf-8"))
            self.assertIn("顧客", out)
            self.assertIn("+注文する()", out)
            self.assertIn("持つ", out)


class T36_07_Exports(TempVaultTest):
    """The exports: the class fences become the figures of
    `--diagrams`, the plain form keeps the code, and the per-document
    marker numbers skip the six markers of the first figure."""

    def test_the_figure_of_export_html(self):
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"cl.md": ("# page\n\n```mermaid\n"
                                              + DESIGN + "```\n\nmore\n")})
            out_root = Path(td) / "out"
            exp = export_html(str(root), "cl.md", str(out_root),
                              diagrams=True)
            self.assertEqual(exp.get("error"), None)
            page = (out_root / "cl.html").read_bytes()
            self.assertEqual(page.count(b"<svg"), 1)
            self.assertIn(b'<figure class="diagram">', page)
            self.assertIn(b'aria-label="\xe3\x82\xaf\xe3\x83\xa9\xe3\x82'
                          b'\xb9\xe5\x9b\xb3"', page)  # クラス図
            self.assertIn(b'id="arrow-1"', page)
            self.assertNotIn(b"```mermaid", page)

    def test_the_figure_marker_numbers(self):
        note = ("# page\n\n```mermaid\n" + SIX + "```\n\nmid\n\n"
                "```mermaid\n" + DESIGN + "```\n")
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"cl.md": note})
            out_root = Path(td) / "out"
            exp = export_html(str(root), "cl.md", str(out_root),
                              diagrams=True)
            self.assertEqual(exp.get("error"), None)
            page = (out_root / "cl.html").read_text(encoding="utf-8")
            self.assertEqual(page.count("<svg"), 2)
            # the first figure carries the six markers arrow-1..arrow-6
            for number in ("arrow-1", "arrow-2", "arrow-3", "arrow-4",
                           "arrow-5", "arrow-6"):
                self.assertIn('id="%s"' % number, page)
            # the second figure takes the next number past the six
            self.assertIn('id="arrow-7"', page)
            self.assertIn('marker-end="url(#arrow-7)"', page)
            self.assertNotIn('id="arrow-8"', page)

    def test_the_plain_form_keeps_the_bytes(self):
        note = "# page\n\n```mermaid\n" + DESIGN + "```\n\nmore\n"
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"cl.md": note})
            out_root = Path(td) / "out"
            exp = export_html(str(root), "cl.md", str(out_root))
            self.assertEqual(exp.get("error"), None)
            page = (out_root / "cl.html").read_bytes()
            self.assertNotIn(b"<svg", page)
            self.assertIn(b"language-mermaid", page)
            self.assertIn(b"classDiagram", page)

    def test_the_site_and_the_epub(self):
        note = "# page\n\n```mermaid\n" + DESIGN + "```\n"
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"cl.md": note})
            site_root = Path(td) / "site"
            exp = export_vault(str(root), str(site_root), diagrams=True)
            self.assertEqual(exp.get("error"), None)
            page = list(site_root.rglob("cl.html"))
            self.assertEqual(len(page), 1)
            self.assertEqual(page[0].read_bytes().count(b"<svg"), 1)
            book = Path(td) / "b.epub"
            data = sieve_notes.export_epub(str(root), str(book),
                                           diagrams=True)
            self.assertEqual(data.get("error"), None)
            with zipfile.ZipFile(book) as z:
                xhtml = [n for n in z.namelist() if n.endswith(".xhtml")]
                joined = b"".join(z.read(n) for n in xhtml)
            self.assertEqual(joined.count(b"<svg"), 1)

    def test_the_epubcheck_of_the_class_book(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        from epubcheck import EpubCheck
        note = "# page\n\n```mermaid\n" + DESIGN + "```\n\nmore\n"
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"cl.md": note})
            book = Path(td) / "b.epub"
            data = sieve_notes.export_epub(str(root), str(book),
                                           diagrams=True)
            self.assertEqual(data.get("error"), None)
            check = EpubCheck(str(book))
            self.assertTrue(check.valid, check.messages)


class T36_08_DiagnoseClass(TempVaultTest):
    """`diagnose --checks mermaid` observes the class words."""

    def test_the_findings(self):
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"a.md": (
                "```mermaid\nclassDiagram\nA ?? B\n```\n\n"
                "```mermaid\nclassDiagram\nnote for A \"x\"\nclass A\n"
                "class B\nA -- B\n```\n")})
            data = diagnose_vault(str(root), checks=("mermaid",))
            rows = [f for f in data["findings"]
                    if f["kind"] in ("mermaid_syntax_error",
                                     "mermaid_unsupported")]
            self.assertEqual(rows, [
                {"note": "a.md", "line": 3, "kind": "mermaid_syntax_error",
                 "name": "bad_relation"},
                {"note": "a.md", "line": 8, "kind": "mermaid_unsupported",
                 "name": "unsupported_syntax"}])
            self.assertEqual(data["counts"]["mermaid_syntax_error"], 1)
            self.assertEqual(data["counts"]["mermaid_unsupported"], 1)

    def test_the_diagnose_checks_stay_closed(self):
        self.assertEqual(
            DIAGNOSE_CHECKS,
            ("markdown", "attachments", "duplicates", "mermaid", "math",
             "chart", "canvas"))


class T36_09_BytesUnchanged(TempVaultTest):
    """The outputs of 0.35.0 stay the same bytes: every mermaid and
    canvas fixture of the past versions draws the same SVG, and the
    plain export keeps the code form."""

    def test_the_035_mermaid_svgs_stay(self):
        for name in ("mermaid_029.json", "mermaid_030.json",
                     "mermaid_034.json"):
            fixture = json.loads(
                (REPO / "tests" / "fixtures" / name)
                .read_text(encoding="utf-8"))
            for key, entry in fixture.items():
                r = render_mermaid(entry["code"])
                self.assertEqual(r["svg"], entry["svg"],
                                 "%s/%s" % (name, key))

    def test_the_035_canvas_svgs_stay(self):
        fixture = json.loads(
            (REPO / "tests" / "fixtures" / "canvas_035.json")
            .read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"a.md": "# A\n"})
            for key, entry in fixture.items():
                r = render_canvas(entry["code"], vault=vault)
                self.assertEqual(r["svg"], entry["svg"], key)

    def test_the_plain_export_stays_the_code(self):
        note = ("# page\n\n```mermaid\n" + DESIGN + "```\n\n"
                "```mermaid\nflowchart LR\nA --> B\n```\n")
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"cl.md": note})
            out_root = Path(td) / "out"
            exp = export_html(str(root), "cl.md", str(out_root))
            self.assertEqual(exp.get("error"), None)
            page = (out_root / "cl.html").read_bytes()
            self.assertNotIn(b"<svg", page)
            self.assertEqual(page.count(b"language-mermaid"), 2)


def _rects(svg):
    """The (x, y, w, h) of every `<rect>` of the SVG."""
    out = []
    for m in re.finditer(r'<rect x="([0-9.-]+)" y="([0-9.-]+)" '
                         r'width="([0-9.-]+)" height="([0-9.-]+)"', svg):
        out.append(tuple(float(g) for g in m.groups()))
    return out


def _viewbox(svg):
    m = re.search(r'viewBox="0\.0 0\.0 ([0-9.]+) ([0-9.]+)"', svg)
    return float(m.group(1)), float(m.group(2))


class T36_10_PropertyTests(TempVaultTest):
    """The random invariants on fixed seeds: no error, the same bytes
    twice, the geometry inside the viewbox, and the input bytes that
    never move."""

    def _random_class(self, rng):
        lines = ["classDiagram"]
        count = rng.randint(2, 6)
        members = {}
        for i in range(count):
            members["C%d" % i] = rng.randint(0, 3)
        for i in range(count):
            cid = "C%d" % i
            if rng.random() < 0.6:
                lines.append("class %s {" % cid)
                for j in range(members[cid]):
                    if rng.random() < 0.5:
                        lines.append("  +attr%d" % j)
                    else:
                        lines.append("  +go%d()" % j)
                lines.append("}")
        tokens = list(CLASS_RELATIONS)
        for _ in range(rng.randint(1, 8)):
            a, b = rng.sample([("C%d" % i) for i in range(count)], 2)
            token = rng.choice(tokens)
            line = "%s %s %s" % (a, token, b)
            if rng.random() < 0.3:
                line += " : label%d" % rng.randint(0, 9)
            lines.append(line)
        return "\n".join(lines) + "\n"

    def test_the_random_diagrams_stay_deterministic(self):
        rng = random.Random(360)
        for _ in range(120):
            code = self._random_class(rng)
            r = render_mermaid(code)
            self.assertEqual(r["errors"], [], code)
            self.assertNotEqual(r["svg"], None)
            self.assertEqual(r["svg"], render_mermaid(code)["svg"], code)

    def test_the_geometry_stays_inside_the_viewbox(self):
        rng = random.Random(361)
        for _ in range(60):
            code = self._random_class(rng)
            svg = render_mermaid(code)["svg"]
            w, h = _viewbox(svg)
            for x, y, bw, bh in _rects(svg):
                self.assertGreaterEqual(x, 0.0)
                self.assertGreaterEqual(y, 0.0)
                self.assertLessEqual(x + bw, w)
                self.assertLessEqual(y + bh, h)

    def test_the_input_bytes_never_move(self):
        rng = random.Random(362)
        code = self._random_class(rng)
        with tempfile.TemporaryDirectory() as td:
            root = self.make_vault({"cl/c.md": code})
            before = (root / "cl" / "c.md").read_bytes()
            run_cli(["diagram", str(root / "cl" / "c.md"), "-o",
                     str(root / "out.svg")])
            self.assertEqual((root / "cl" / "c.md").read_bytes(), before)
            self.assertTrue((root / "out.svg").is_file())


class T36_11_Surface(unittest.TestCase):
    """The public surface: the finding kinds, the help and the
    self-check."""

    def test_the_finding_kinds_stay(self):
        self.assertEqual(len(FINDING_KINDS), 27)
        self.assertEqual(FINDING_KINDS[-2:],
                         ("canvas_invalid", "canvas_file_missing"))

    def test_the_help_names_the_commands(self):
        code, text = run_cli(["--help"])
        self.assertEqual(code, 0)
        # 0.36.0 changes no command line: the help keeps the lines of
        # the earlier commands
        self.assertIn("`canvas FILE`", text)
        self.assertIn("`canvases PATH`", text)
        self.assertIn("`graph PATH`", text)

    def test_the_version(self):
        code, text = run_cli(["--version"])
        self.assertEqual(code, 0)
        self.assertEqual(text, "sieve-notes 0.39.0\n")

    def test_the_self_check(self):
        code, text = run_cli(["--self-check"])
        self.assertEqual(code, 0)
        self.assertEqual(text, "self-check ok\n")


if __name__ == "__main__":
    unittest.main()
