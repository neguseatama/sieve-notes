"""Tests for Sieve Notes 0.38.0: the `graph` command narrows and colors
the link graph (the `--focus`/`--depth` neighborhood that follows the
links in both directions inside the filtered set, the `--search`/`--where`
note filters of the `find` grammar with the `graph_empty` and
`focus_not_found` words, the `--color-by tag|folder|none` coloring that
assigns the fixed eight colors to the ascending values and rides the
legend, the dot `fillcolor`, the mermaid `style` lines and the JSON
`groups`, the `--theme currentcolor` figure without the fixed fills, and
the `--mark-orphans` dashed borders of the notes without any edge).  The
default-arg outputs of every format stay the 0.36.0 bytes.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - The random invariants run on fixed seeds, so every run is the
      same byte for byte.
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
    GRAPH_COLOR_KEYS,
    GRAPH_ERROR_WORDS,
    GRAPH_FOCUS_DEPTH_MAX,
    GRAPH_THEMES,
    GRAPH_VIEWS,
    GRAPH_FORMATS,
)


def _find_repo_root():
    """The root that carries `tests/fixtures` (the repository in the
    checkout, the copied tree of the wheel feature check)."""
    here = Path(__file__).resolve().parent
    for cand in (here, *here.parents):
        if (cand / "tests" / "fixtures" / "graph_037.json").is_file():
            return cand
    return here


REPO = _find_repo_root()
FIXTURE_037 = json.loads(
    (REPO / "tests" / "fixtures" / "graph_037.json").read_text(
        encoding="utf-8"))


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
            target.write_bytes(body.encode("utf-8"))
    return root


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files):
        root = Path(tempfile.mkdtemp(prefix="nt037-"))
        return make_vault(root, files)


DESIGN = {
    "a.md": "---\ntags: [x]\n---\n\n[[b]] [[c]] [[zz]]\n",
    "b.md": "---\ntags: [y]\n---\n\n[[c]]\n",
    "c.md": "\n",
    "d.md": "\n",
}


class T37_01_Focus(TempVaultTest):
    """`--focus`/`--depth`: the neighborhood of one note, the link
    direction aside, with the center on the thick border."""

    def test_the_design_neighborhood(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli(["graph", str(vault), "--focus", "b.md",
                                  "--depth", "1", "--format", "json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual([(n["id"], n["path"]) for n in data["nodes"]],
                             [("n1", "a.md"), ("n2", "b.md"),
                              ("n3", "c.md")])
            self.assertEqual([(e["from"], e["to"]) for e in data["edges"]],
                             [("n1", "n2"), ("n1", "n3"), ("n2", "n3")])
            self.assertEqual([c["id"] for c in data["components"]], ["c1"])
            self.assertEqual(data["totals"]["nodes"], 3)
            self.assertEqual(data["totals"]["edges"], 3)

    def test_the_lonely_center(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli(["graph", str(vault), "--focus", "d.md",
                                  "--format", "json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual([n["path"] for n in data["nodes"]], ["d.md"])
            self.assertEqual(data["edges"], [])
            self.assertEqual(data["isolated"], ["d.md"])

    def test_the_depth_walks_both_directions(self):
        files = dict(DESIGN)
        files["e.md"] = "[[a]]\n"
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            code, text = run_cli(["graph", str(vault), "--focus", "b.md",
                                  "--depth", "2", "--format", "json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual([n["path"] for n in data["nodes"]],
                             ["a.md", "b.md", "c.md", "e.md"])
            # depth 1 reaches the direct neighbours only (a and c)
            code, text = run_cli(["graph", str(vault), "--focus", "b.md",
                                  "--format", "json"])
            data = json.loads(text)
            self.assertEqual([n["path"] for n in data["nodes"]],
                             ["a.md", "b.md", "c.md"])

    def test_the_center_draws_the_thick_border(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, svg = run_cli(["graph", str(vault), "--focus", "b.md"])
            self.assertEqual(code, 0, svg)
            self.assertEqual(svg.count('stroke-width="2"'), 1)
            # the thick border rides the center note's own group
            groups = svg.split('<g id="')
            own = [part for part in groups[1:]
                   if part.startswith('n2">')][0]
            self.assertIn('stroke-width="2"', own)

    def test_the_missing_center_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli(["graph", str(vault), "--focus", "zz.md"])
            self.assertEqual(code, 2)
            self.assertEqual(text, "sieve-notes: error: focus_not_found\n")
            code, text = run_cli(["graph", str(vault), "--focus", "zz.md",
                                  "-o", "fig.svg"])
            self.assertEqual(code, 2)
            self.assertFalse((Path(td) / "fig.svg").exists())
            data = sieve_notes.graph_vault(str(vault), focus="zz.md")
            self.assertEqual(data["error"], "focus_not_found")
            self.assertEqual(data["exit_code"], 2)

    def test_the_depth_bounds(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli(["graph", str(vault), "--focus", "a.md",
                                  "--depth", str(GRAPH_FOCUS_DEPTH_MAX + 1)])
            self.assertEqual(code, 2)
            self.assertEqual(text,
                             "sieve-notes: error: invalid_option\n")
            code, text = run_cli(["graph", str(vault), "--focus", "a.md",
                                  "--depth", "0"])
            self.assertEqual(code, 2)
            code, text = run_cli(["graph", str(vault), "--focus", "a.md",
                                  "--depth", str(GRAPH_FOCUS_DEPTH_MAX),
                                  "--format", "json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual(data["totals"]["nodes"], 3)

    def test_the_other_views_refuse_the_focus(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            for view in ("folders", "tree"):
                code, text = run_cli(["graph", str(vault), "--focus", "a.md",
                                      "--view", view])
                self.assertEqual(code, 2)
                self.assertEqual(text,
                                 "sieve-notes: error: invalid_option\n")

    def test_the_relative_forms_name_the_same_note(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault({"sub/n.md": "[[x]]\n", "x.md": "\n"})
            first = sieve_notes.graph_vault(str(vault), focus="sub/n.md",
                                            fmt="json")
            second = sieve_notes.graph_vault(str(vault), focus="./sub/n.md",
                                             fmt="json")
            self.assertEqual(first["nodes"], second["nodes"])

    def test_the_same_input_answers_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            one = sieve_notes.graph_vault(str(vault), focus="b.md", depth=1)
            two = sieve_notes.graph_vault(str(vault), focus="b.md", depth=1)
            self.assertEqual(one["output_text"], two["output_text"])


class T37_02_Filters(TempVaultTest):
    """`--search`/`--where`: the `find` conditions choose the drawn
    notes, an edge stays only when both ends stay, and the focus walks
    inside the filtered set."""

    def test_the_design_filter(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli(["graph", str(vault), "--where", "tag:x",
                                  "--format", "json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual([n["path"] for n in data["nodes"]], ["a.md"])
            self.assertEqual(data["edges"], [])
            # the a->b edge drops with its far end
            self.assertEqual(data["totals"]["edges"], 0)

    def test_the_empty_filter_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli(["graph", str(vault), "--where", "tag:x",
                                  "--where", "tag:y"])
            self.assertEqual(code, 2)
            self.assertEqual(text, "sieve-notes: error: graph_empty\n")
            code, text = run_cli(["graph", str(vault), "--where", "tag:x",
                                  "--where", "tag:y", "-o", "fig.svg"])
            self.assertEqual(code, 2)
            self.assertFalse((Path(td) / "fig.svg").exists())
            data = sieve_notes.graph_vault(str(vault), where=("tag:x", "tag:y"))
            self.assertEqual(data["error"], "graph_empty")
            self.assertEqual(data["exit_code"], 2)

    def test_the_predicates_repeat_with_and(self):
        files = dict(DESIGN)
        files["a.md"] = ("---\ntags: [x]\n---\n\n[[b]] [[c]] [[zz]]\n\n"
                         "[[d]]\n")
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            code, text = run_cli(["graph", str(vault), "--where", "tag:x",
                                  "--where", "links-to:d.md",
                                  "--format", "json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual([n["path"] for n in data["nodes"]],
                             ["a.md"])
            self.assertEqual(data["edges"], [])

    def test_a_broken_predicate_refuses_like_find(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli(["graph", str(vault), "--where", "foo:bar"])
            self.assertEqual(code, 2)
            self.assertEqual(text,
                             "sieve-notes: error: invalid_option\n")
            data = sieve_notes.graph_vault(str(vault), where=("foo:bar",))
            self.assertEqual(data["error"], "invalid_option")
            self.assertEqual(data["where"], 1)
            self.assertEqual(data["reason"], "unknown_predicate")

    def test_the_saved_search_chooses_the_notes(self):
        files = dict(DESIGN)
        files[".sieve-notes/searches.json"] = json.dumps(
            {"schema": 1, "searches": [
                {"name": "x", "where": ["tag:x"]},
                {"name": "無い", "where": ["tag:なし"]},
                {"name": "壊れ", "where": ["foo:bar"]},
            ]}, ensure_ascii=False)
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            code, text = run_cli(["graph", str(vault), "--search", "x",
                                  "--format", "json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual([n["path"] for n in data["nodes"]], ["a.md"])
            code, text = run_cli(["graph", str(vault), "--search", "name_misses"])
            self.assertEqual(code, 2)
            self.assertEqual(text,
                             "sieve-notes: error: name_not_found\n")
            code, text = run_cli(["graph", str(vault), "--search", "壊れ"])
            self.assertEqual(code, 2)
            self.assertEqual(text,
                             "sieve-notes: error: bad_predicate\n")

    def test_the_search_and_the_where_join_with_and(self):
        files = dict(DESIGN)
        files[".sieve-notes/searches.json"] = json.dumps(
            {"schema": 1, "searches": [{"name": "all",
                                        "where": ["any"]}]},
            ensure_ascii=False)
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            code, text = run_cli(["graph", str(vault), "--search", "all",
                                  "--where", "tag:x", "--format", "json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual([n["path"] for n in data["nodes"]], ["a.md"])

    def test_the_focus_walks_inside_the_filtered_set(self):
        files = dict(DESIGN)
        files["e.md"] = "---\ntags: [x]\n---\n\n[[a]]\n"
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            # the x notes are a and e; from e the depth-1 neighborhood
            # reaches a alone (b and c left the set)
            code, text = run_cli(["graph", str(vault), "--focus", "e.md",
                                  "--where", "tag:x", "--format", "json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual([n["path"] for n in data["nodes"]],
                             ["a.md", "e.md"])
            self.assertEqual([(e["from"], e["to"]) for e in data["edges"]],
                             [("n2", "n1")])
            # a center the filter drops answers graph_empty
            code, text = run_cli(["graph", str(vault), "--focus", "b.md",
                                  "--where", "tag:x"])
            self.assertEqual(code, 2)
            self.assertEqual(text, "sieve-notes: error: graph_empty\n")

    def test_the_filters_refuse_the_other_views(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            for view in ("folders", "tree"):
                code, text = run_cli(["graph", str(vault), "--view", view,
                                      "--where", "tag:x"])
                self.assertEqual(code, 2)
                code, text = run_cli(["graph", str(vault), "--view", view,
                                      "--search", "x"])
                self.assertEqual(code, 2)


class T37_03_Colors(TempVaultTest):
    """`--color-by`: the ascending values ride the fixed eight colors,
    the legend rides under the figure, and the other formats carry the
    same assignment."""

    def test_the_design_colors(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli(["graph", str(vault), "--color-by", "tag",
                                  "--format", "json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual(data["groups"],
                             [{"key": "x", "color": "#0072B2", "count": 1},
                              {"key": "y", "color": "#E69F00", "count": 1}])
            code, svg = run_cli(["graph", str(vault), "--color-by", "tag"])
            # the node and its legend swatch carry the same color; the
            # uncolored nodes and the background keep the fixed white
            self.assertEqual(svg.count('fill="#0072B2"'), 2)
            self.assertEqual(svg.count('fill="#E69F00"'), 2)
            self.assertEqual(svg.count('fill="white"'), 3)
            self.assertEqual(svg.count("<g class=\"legend\">"), 1)
            self.assertIn(">x</text>", svg)
            self.assertIn(">y</text>", svg)

    def test_the_folder_colors(self):
        files = {"sub/one.md": "[[two]]\n", "sub/two.md": "\n",
                 "top.md": "\n"}
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            code, text = run_cli(["graph", str(vault), "--color-by", "folder",
                                  "--format", "json"])
            data = json.loads(text)
            self.assertEqual(data["groups"],
                             [{"key": "sub", "color": "#0072B2",
                               "count": 2}])
            code, svg = run_cli(["graph", str(vault), "--color-by", "folder"])
            self.assertEqual(svg.count('fill="#0072B2"'), 3)
            self.assertEqual(svg.count('fill="white"'), 2)

    def test_the_ninth_value_rides_the_last_color(self):
        files = {f"n{i:02d}.md": f"---\ntags: [t{i:02d}]\n---\n\n# {i}\n"
                 for i in range(1, 11)}
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            code, text = run_cli(["graph", str(vault), "--color-by", "tag",
                                  "--format", "json"])
            data = json.loads(text)
            self.assertEqual(len(data["groups"]), 10)
            self.assertEqual([g["key"] for g in data["groups"]],
                             [f"t{i:02d}" for i in range(1, 11)])
            self.assertEqual([g["color"] for g in data["groups"]],
                             list(CHART_COLORS) + ["#999999", "#999999"])
            code, svg = run_cli(["graph", str(vault), "--color-by", "tag"])
            self.assertIn(">others</text>", svg)
            # the legend carries the first eight values and the rest row
            self.assertEqual(svg.count("<text x=\"34\""), 9)
            self.assertEqual(len(CHART_COLORS), 8)

    def test_the_dot_and_the_mermaid_carry_the_colors(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, dot = run_cli(["graph", str(vault), "--color-by", "tag",
                                 "--format", "dot"])
            # 0.38.0: the colored nodes carry `style=filled`, so Graphviz
            # paints them; the uncolored nodes stay as they were
            self.assertIn('"n1" [label="a.md", fillcolor="#0072B2", '
                          'style=filled];', dot)
            self.assertIn('"n2" [label="b.md", fillcolor="#E69F00", '
                          'style=filled];', dot)
            self.assertIn('"n3" [label="c.md"];', dot)
            self.assertNotIn('"n3" [label="c.md", style=filled];', dot)
            code, mm = run_cli(["graph", str(vault), "--color-by", "tag",
                                "--format", "mermaid"])
            self.assertIn("  style n1 fill:#0072B2", mm)
            self.assertIn("  style n2 fill:#E69F00", mm)
            self.assertNotIn("style n3", mm)
            # the style lines ride after the edges, in node order
            self.assertGreater(mm.index("style n1"),
                               mm.index("n1 --> n2"))

    def test_none_keeps_the_default_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            for fmt in ("svg", "dot", "mermaid", "json"):
                plain = sieve_notes.graph_vault(str(vault), fmt=fmt)
                none = sieve_notes.graph_vault(str(vault), fmt=fmt,
                                               color_by="none")
                self.assertEqual(plain["output_text"],
                                 none["output_text"], fmt)
                self.assertNotIn("groups", json.loads(plain["output_text"])
                                 if fmt == "json" else {})

    def test_the_color_key_refuses_the_unknown_word(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli(["graph", str(vault), "--color-by", "stars"])
            self.assertEqual(code, 2)
            self.assertEqual(text,
                             "sieve-notes: error: invalid_option\n")
            code, text = run_cli(["graph", str(vault), "--view", "folders",
                                  "--color-by", "tag"])
            self.assertEqual(code, 2)


class T37_04_ThemeAndOrphans(TempVaultTest):
    """`--theme` and `--mark-orphans`: the svg-only figure words that
    the other formats take without an error."""

    def test_the_currentcolor_theme(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, svg = run_cli(["graph", str(vault), "--theme", "currentcolor"])
            self.assertEqual(code, 0, svg)
            self.assertIn("currentColor", svg)
            self.assertNotIn('fill="white"', svg)
            self.assertNotIn('fill="black"', svg)
            self.assertNotIn('stroke="black"', svg)
            self.assertNotIn("<rect x=\"0\"", svg)
            self.assertIn('fill="none"', svg)
            code, svg = run_cli(["graph", str(vault), "--theme", "currentcolor",
                                 "--color-by", "tag"])
            self.assertIn('fill="#0072B2"', svg)
            self.assertIn('stroke="currentColor"', svg)
            self.assertNotIn('fill="white"', svg)

    def test_the_fixed_theme_is_the_default(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            fixed = sieve_notes.graph_vault(str(vault))
            themed = sieve_notes.graph_vault(str(vault), theme="fixed")
            self.assertEqual(fixed["output_text"], themed["output_text"])
            self.assertIn('fill="white"', fixed["output_text"])
            self.assertIn('stroke="black"', fixed["output_text"])

    def test_the_theme_stays_out_of_the_other_formats(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            for fmt in ("dot", "mermaid", "json"):
                plain = sieve_notes.graph_vault(str(vault), fmt=fmt)
                themed = sieve_notes.graph_vault(str(vault), fmt=fmt,
                                                 theme="currentcolor",
                                                 mark_orphans=True)
                self.assertEqual(plain["output_text"],
                                 themed["output_text"], fmt)

    def test_the_orphan_rides_the_dashed_border(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, svg = run_cli(["graph", str(vault), "--mark-orphans"])
            self.assertEqual(code, 0, svg)
            self.assertEqual(svg.count('stroke-dasharray="4 3"'), 1)
            # d.md is n4: its own group carries the dash, the others not
            groups = svg.split('<g id="')
            own = [part for part in groups[1:]
                   if part.startswith('n4">')][0]
            self.assertIn('stroke-dasharray="4 3"', own)
            for nid in ("n1", "n2", "n3"):
                own = [part for part in groups[1:]
                       if part.startswith('%s">' % nid)][0]
                self.assertNotIn("stroke-dasharray", own)

    def test_the_orphan_marking_follows_the_drawn_graph(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            # inside the b neighborhood d is not drawn, so nobody is
            # orphaned there; from a the depth-2 walk still misses d
            code, svg = run_cli(["graph", str(vault), "--focus", "a.md",
                                 "--depth", "2", "--mark-orphans"])
            self.assertEqual(svg.count("stroke-dasharray"), 0)


class T37_05_ByteMatch(TempVaultTest):
    """The default-arg outputs of every format stay the 0.36.0 bytes."""

    def test_the_fixture_vault_answers_the_pinned_bytes(self):
        files = FIXTURE_037["files"]
        fixed = FIXTURE_037["fixed"]
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            for fmt in ("svg", "dot", "mermaid", "json"):
                code, text = run_cli(["graph", str(vault), "--format", fmt])
                self.assertEqual(code, 0, text)
                self.assertEqual(text, fixed[fmt], fmt)

    def test_the_pinned_svg_keeps_the_0360_shape(self):
        svg = FIXTURE_037["fixed"]["svg"]
        self.assertIn('width="348" height="348"', svg)
        self.assertEqual(svg.count("<ellipse"), 4)
        self.assertIn('id="arrow"', svg)
        self.assertIn('fill="white"', svg)
        self.assertIn('stroke="black"', svg)


class T37_06_Vocabulary(TempVaultTest):
    """The closed words of the new arguments and the completeness of the
    error answers."""

    def test_the_public_constants(self):
        self.assertEqual(GRAPH_ERROR_WORDS,
                         ("focus_not_found", "graph_empty"))
        self.assertEqual(GRAPH_COLOR_KEYS, ("tag", "folder", "none"))
        self.assertEqual(GRAPH_THEMES, ("fixed", "currentcolor"))
        self.assertEqual(GRAPH_FOCUS_DEPTH_MAX, 5)
        # the color words are exactly the constant, no copy
        self.assertEqual(tuple(sieve_notes.GRAPH_COLOR_KEYS),
                         GRAPH_COLOR_KEYS)
        self.assertIn("links", GRAPH_VIEWS)
        self.assertIn("svg", GRAPH_FORMATS)

    def test_every_new_refusal_rides_the_closed_words(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            refusals = [
                (sieve_notes.graph_vault(str(vault), focus="zz.md"),
                 "focus_not_found"),
                (sieve_notes.graph_vault(str(vault), where=("tag:なし",)),
                 "graph_empty"),
            ]
            for data, word in refusals:
                self.assertEqual(data["error"], word)
                self.assertIn(data["error"], GRAPH_ERROR_WORDS)
                self.assertEqual(data["exit_code"], 2)

    def test_the_view_and_format_words_stay_their_own(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            data = sieve_notes.graph_vault(str(vault), view="links", focus="a.md",
                                           color_by="stars")
            self.assertEqual(data["error"], "invalid_option")
            self.assertNotIn(data["error"], GRAPH_ERROR_WORDS)
            data = sieve_notes.graph_vault(str(vault), theme="dark")
            self.assertEqual(data["error"], "invalid_option")

    def test_the_japanese_names_draw_whole(self):
        files = {"日本語のノート.md": "[[もう一つ.md]]\n",
                 "もう一つ.md": "[[日本語のノート]]\n"}
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            code, svg = run_cli(["graph", str(vault)])
            self.assertEqual(code, 0, svg)
            self.assertIn("日本語のノート.md", svg)
            self.assertIn("もう一つ.md", svg)
            # the width table covers the wide letters: the canvas never
            # cuts a label (the labels sit inside the viewBox)
            width = int(re.search(r'width="(\d+)"', svg).group(1))
            self.assertGreaterEqual(width, 348)
            code, svg = run_cli(["graph", str(vault), "--color-by", "folder",
                                 "--focus", "日本語のノート.md"])
            self.assertIn("日本語のノート.md", svg)


class T37_07_Cli(TempVaultTest):
    """The CLI parses the new flags; `-o` writes the filtered figure."""

    def test_the_flag_forms(self):
        files = dict(DESIGN)
        files[".sieve-notes/searches.json"] = json.dumps(
            {"schema": 1, "searches": [{"name": "x",
                                        "where": ["tag:x"]}]},
            ensure_ascii=False)
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            code, text = run_cli(["graph", str(vault), "--focus", "a.md",
                                  "--depth", "2", "--search", "x",
                                  "--color-by", "tag",
                                  "--theme", "currentcolor",
                                  "--mark-orphans", "--format", "json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual([n["path"] for n in data["nodes"]], ["a.md"])
            self.assertEqual(data["groups"],
                             [{"key": "x", "color": "#0072B2",
                               "count": 1}])

    def test_the_empty_values_refuse(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            for args in (["--focus", ""], ["--search", ""],
                         ["--color-by", ""], ["--theme", ""],
                         ["--where", ""]):
                code, text = run_cli(["graph", str(vault), *args])
                self.assertEqual(code, 2, args)
                self.assertEqual(text,
                                 "sieve-notes: error: invalid_option\n")

    def test_the_output_file_writes_the_filtered_figure(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            out = Path(td) / "fig.svg"
            code, text = run_cli(["graph", str(vault), "--focus", "b.md",
                                  "-o", str(out)])
            self.assertEqual(code, 0, text)
            self.assertEqual(text, "")
            body = out.read_text(encoding="utf-8")
            self.assertIn('stroke-width="2"', body)
            again = Path(td) / "fig2.svg"
            code, _ = run_cli(["graph", str(vault), "--focus", "b.md",
                               "-o", str(again)])
            self.assertEqual(out.read_bytes(), again.read_bytes())


if __name__ == "__main__":
    unittest.main()
