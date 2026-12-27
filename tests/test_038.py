"""Tests for Sieve Notes 0.41.0: the written site becomes a site to walk
through (`--backlinks` switches the backlinks nav to the richer section —
the heading word follows `--lang`, the sources ride in the sitemap order
and the embed sources count like the `index` backlinks do;
`--local-graph [--depth N]` appends the neighborhood figure of the page
under the backlinks nav with the nodes riding the links of their pages
and the center on the thick border, a page whose neighborhood is the
center alone carries none; `--graph-page` writes the whole-site
`graph.html` the sitemap leads with, and `--graph-color` colors both
figures the way `graph --color-by` does), the dot output of
`graph --color-by` carries `style=filled`, the refusal words stay
`invalid_option` (exit code 2, nothing written), the notice word rides
the closed `EXPORT_SITE_NOTICE_WORDS`, and without the new arguments
every export stays at the 0.37.0 bytes (the pinned site rides the
fixture).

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
from sieve_notes import EXPORT_SITE_NOTICE_WORDS, GRAPH_COLOR_KEYS


def _find_repo_root():
    """The root that carries `tests/fixtures` (the repository in the
    checkout, the copied tree of the wheel feature check)."""
    here = Path(__file__).resolve().parent
    for cand in (here, *here.parents):
        if (cand / "tests" / "fixtures" / "site_038.json").is_file():
            return cand
    return here


REPO = _find_repo_root()
FIXTURE_038 = json.loads(
    (REPO / "tests" / "fixtures" / "site_038.json").read_text(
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


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory; the
    site export always writes outside the vault."""

    def make_vault(self, files):
        root = Path(tempfile.mkdtemp(prefix="nt038-"))
        vault = root / "vault"
        vault.mkdir()
        for name, body in files.items():
            target = vault / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body.encode("utf-8"))
        return vault

    def export(self, vault, *args, out_name="site"):
        out = vault.parent / out_name
        code, text = run_cli(["export-site", str(vault), str(out), *args])
        return out, code, text

    def read(self, out, name):
        return (out / name).read_text(encoding="utf-8")


DESIGN = FIXTURE_038["files"]


class T38_01_Backlinks(TempVaultTest):
    """`--backlinks`: the richer section takes the nav over, the sources
    ride in the sitemap order with the embeds included, and a page with
    no backlinks carries none."""

    def test_the_design_backlinks(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            out, code, text = self.export(vault, "--backlinks")
            self.assertEqual(code, 0, text)
            # the pinned design section: b is named by a, c by a and b in
            # this order
            self.assertEqual(self.read(out, "b.html"),
                             FIXTURE_038["backlinks_only"]["b.html"])
            self.assertEqual(self.read(out, "c.html"),
                             FIXTURE_038["backlinks_only"]["c.html"])
            self.assertIn("このノートを指しているノート",
                          self.read(out, "b.html"))
            self.assertNotIn("リンク元", self.read(out, "b.html"))
            # a page with no backlinks carries no section: the whole
            # file stays at the 0.37.0 bytes
            for name in ("a.html", "d.html", "sitemap.html"):
                self.assertEqual(self.read(out, name),
                                 FIXTURE_038["no_flag"][name], name)

    def test_the_flagless_nav_stays(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            out, code, text = self.export(vault)
            self.assertEqual(code, 0, text)
            for name, body in FIXTURE_038["no_flag"].items():
                self.assertEqual(self.read(out, name), body, name)
            self.assertIn("リンク元", self.read(out, "b.html"))
            self.assertNotIn("このノートを指しているノート",
                             self.read(out, "b.html"))

    def test_the_order_rides_the_sitemap(self):
        files = {"B.md": "[[c]]\n", "a.md": "[[c]]\n", "c.md": "# C\n"}
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            out, code, text = self.export(vault, "--backlinks")
            self.assertEqual(code, 0, text)
            nav = re.search(r'<nav class="backlinks"><p>[^<]*</p><ul>(.*?)'
                            r"</ul></nav>", self.read(out, "c.html"),
                            re.S).group(1)
            self.assertEqual(
                re.findall(r"<a href=\"([^\"]*)\">", nav),
                ["a.html", "B.html"])

    def test_the_embed_source_rides(self):
        files = {"a.md": "# A\n\n![[c]]\n", "c.md": "# C\n"}
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            out, code, text = self.export(vault, "--backlinks")
            self.assertEqual(code, 0, text)
            self.assertIn('<nav class="backlinks"><p>'
                          "このノートを指しているノート</p><ul><li>"
                          '<a href="a.html">A</a></li></ul></nav>',
                          self.read(out, "c.html"))

    def test_the_en_words(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            out, code, text = self.export(vault, "--backlinks",
                                          "--local-graph", "--graph-page",
                                          "--lang", "en")
            self.assertEqual(code, 0, text)
            self.assertIn("Notes that link here", self.read(out, "b.html"))
            self.assertIn("Nearby notes", self.read(out, "b.html"))
            self.assertIn("<h1>Graph</h1>", self.read(out, "graph.html"))
            self.assertIn('<li><a href="graph.html">Graph</a></li>',
                          self.read(out, "sitemap.html"))


class T38_02_LocalGraph(TempVaultTest):
    """`--local-graph`: the neighborhood figure of the page rides under
    the backlinks nav with the nodes riding the links of their pages,
    the center on the thick border, and a lonely center carries none."""

    def test_the_design_figures(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            out, code, text = self.export(vault, "--backlinks",
                                          "--local-graph", "--graph-page")
            self.assertEqual(code, 0, text)
            b = self.read(out, "b.html")
            self.assertEqual(b.count('<nav class="local-graph">'), 1)
            self.assertEqual(b.count('<g id="n'), 3)
            self.assertEqual(b.count("marker-end"), 3)
            self.assertIn("currentColor", b)
            self.assertNotIn('fill="white"', b)
            self.assertNotIn("<script", b)
            for href in ("a.html", "b.html", "c.html"):
                self.assertIn(f'<a href="{href}">', b)
            # the center draws with the thick border
            own = b.split('<g id="')[2]
            self.assertTrue(own.startswith('n2">'))
            self.assertIn('stroke-width="2"', own)
            # the lonely center carries no section and keeps the 0.37.0
            # bytes
            d = self.read(out, "d.html")
            self.assertNotIn("local-graph", d)
            self.assertEqual(d, FIXTURE_038["no_flag"]["d.html"])
            # a.html draws its own neighborhood (a, b, c)
            a = self.read(out, "a.html")
            self.assertEqual(a.count('<g id="n'), 3)
            self.assertIn('<a href="a.html">', a)

    def test_the_depth_walks_the_chain(self):
        files = {"n1.md": "[[n2]]\n", "n2.md": "[[n3]]\n",
                 "n3.md": "[[n4]]\n", "n4.md": "# N4\n"}
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            out, code, text = self.export(vault, "--local-graph",
                                          "--graph-page")
            self.assertEqual(code, 0, text)
            self.assertEqual(self.read(out, "n2.html").count('<g id="n'), 3)
            out2, code, text = self.export(vault, "--local-graph",
                                           "--graph-page", "--depth", "2",
                                           out_name="site2")
            self.assertEqual(code, 0, text)
            self.assertEqual(self.read(out2, "n2.html").count('<g id="n'),
                             4)

    def test_the_depth_bounds(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            for depth in ("0", "4", "abc"):
                out, code, text = self.export(vault, "--local-graph",
                                              "--depth", depth,
                                              out_name="bad" + depth)
                self.assertEqual(code, 2, depth)
                self.assertIn("invalid_option", text, depth)
                self.assertFalse(out.exists(), depth)
            out, code, text = self.export(vault, "--local-graph",
                                          "--depth", "3",
                                          out_name="ok3")
            self.assertEqual(code, 0, text)

    def test_the_depth_needs_the_local_graph(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            out, code, text = self.export(vault, "--graph-page",
                                          "--depth", "2")
            self.assertEqual(code, 2)
            self.assertEqual(text, "sieve-notes: error: invalid_option\n")
            self.assertFalse(out.exists())

    def test_the_center_alone_carries_none(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            out, code, text = self.export(vault, "--local-graph")
            self.assertEqual(code, 0, text)
            self.assertNotIn("local-graph", self.read(out, "d.html"))
            # the linked pages carry theirs
            self.assertIn("近傍のノート", self.read(out, "b.html"))


class T38_03_GraphPage(TempVaultTest):
    """`--graph-page`: the whole-site figure page rides the sitemap head,
    `--graph-color` colors both figures, and the refusals write
    nothing."""

    def test_the_design_graph_page(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            out, code, text = self.export(vault, "--graph-page")
            self.assertEqual(code, 0, text)
            self.assertEqual(self.read(out, "sitemap.html"),
                             FIXTURE_038["graph_page"]["sitemap.html"])
            self.assertIn(
                '<li><a href="graph.html">グラフ</a></li>',
                self.read(out, "sitemap.html"))
            g = self.read(out, "graph.html")
            self.assertIn("<h1>グラフ</h1>", g)
            self.assertEqual(g.count('<g id="n'), 4)
            self.assertEqual(g.count("marker-end"), 3)
            self.assertIn('stroke-dasharray="4 3"', g)
            self.assertIn("currentColor", g)
            self.assertNotIn('fill="white"', g)
            self.assertNotIn("<script", g)
            for href in ("a.html", "b.html", "c.html", "d.html"):
                self.assertIn(f'<a href="{href}">', g)

    def test_the_color_alone_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            for value in ("tag", "none", "frob"):
                out, code, text = self.export(vault, "--graph-color",
                                              value, out_name="bad" + value)
                self.assertEqual(code, 2, value)
                self.assertEqual(text,
                                 "sieve-notes: error: invalid_option\n")
                self.assertFalse(out.exists(), value)
            data = sieve_notes.export_vault(str(vault), str(
                vault.parent / "api-out"), graph_color="tag")
            self.assertEqual(data["error"], "invalid_option")
            self.assertEqual(data["exit_code"], 2)
            self.assertFalse((vault.parent / "api-out").exists())

    def test_the_color_key_word_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            data = sieve_notes.export_vault(str(vault),
                                            str(vault.parent / "api-out2"),
                                            graph_page=True,
                                            graph_color="stars")
            self.assertEqual(data["error"], "invalid_option")
            self.assertNotIn(data["error"], EXPORT_SITE_NOTICE_WORDS)

    def test_the_graph_color_tags(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            out, code, text = self.export(vault, "--graph-page",
                                          "--local-graph",
                                          "--graph-color", "tag")
            self.assertEqual(code, 0, text)
            g = self.read(out, "graph.html")
            self.assertIn('fill="#0072B2"', g)
            self.assertIn('fill="#E69F00"', g)
            self.assertEqual(g.count('<g class="legend">'), 1)
            self.assertEqual(
                len(re.findall(r'<rect x="16" y="\d+" width="12" '
                               r'height="12" fill="(?:#0072B2'
                               r'|#E69F00)"/>', g)),
                2)
            # the neighborhood figure takes the same assignment
            self.assertIn('fill="#0072B2"', self.read(out, "b.html"))

    def test_the_twice_run_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            args = ("--backlinks", "--local-graph", "--graph-page",
                    "--graph-color", "tag")
            out1, code1, text1 = self.export(vault, *args, out_name="one")
            out2, code2, text2 = self.export(vault, *args, out_name="two")
            self.assertEqual(code1, 0, text1)
            self.assertEqual(code2, 0, text2)
            names1 = sorted(p.name for p in out1.iterdir())
            names2 = sorted(p.name for p in out2.iterdir())
            self.assertEqual(names1, names2)
            for name in names1:
                self.assertEqual((out1 / name).read_bytes(),
                                 (out2 / name).read_bytes(), name)

    def test_the_graph_md_collides(self):
        files = dict(DESIGN)
        files["graph.md"] = "# Graph\n"
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            out, code, text = self.export(vault, "--graph-page")
            self.assertEqual(code, 2)
            self.assertEqual(text, "sieve-notes: error: output_collision\n")
            self.assertFalse(out.exists())


class T38_04_Selection(TempVaultTest):
    """The selection narrows the figures: only the exported pages draw,
    the links to the other notes stay as they were."""

    def test_the_selection_narrows_the_figures(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            out, code, text = self.export(vault, "--where", "tag:x",
                                          "--local-graph", "--graph-page",
                                          "--backlinks")
            self.assertEqual(code, 0, text)
            self.assertIn("pages 1", text)
            a = self.read(out, "a.html")
            # the neighborhood inside the selection is the center alone
            self.assertNotIn("local-graph", a)
            # the links to the other notes stay as they were
            self.assertIn('data-state="outside"', a)
            g = self.read(out, "graph.html")
            self.assertEqual(g.count('<g id="n'), 1)
            self.assertNotIn("marker-end", g)
            sm = self.read(out, "sitemap.html")
            self.assertEqual(sm.count("<li><a href="), 2)

    def test_the_backlinks_read_inside_the_selection(self):
        files = {"x1.md": "---\ntags: [w]\n---\n\n[[t]]\n",
                 "x2.md": "---\ntags: [v]\n---\n\n[[t]]\n",
                 "t.md": "---\ntags: [w]\n---\n\n# T\n"}
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            out, code, text = self.export(vault, "--where", "tag:w",
                                          "--backlinks")
            self.assertEqual(code, 0, text)
            nav = re.search(r'<nav class="backlinks"><p>[^<]*</p><ul>(.*?)'
                            r"</ul></nav>", self.read(out, "t.html"),
                            re.S).group(1)
            # x2 (the tag v) rides outside the selection: only x1 names t
            self.assertEqual(re.findall(r"<a href=\"([^\"]*)\">", nav),
                             ["x1.html"])


class T38_05_Notices(TempVaultTest):
    """The closed notice words and the text form of the summary."""

    def test_the_notice_words(self):
        self.assertEqual(EXPORT_SITE_NOTICE_WORDS, ("graph_empty",))

    def test_the_notice_rides_the_summary(self):
        data = {"pages": 0, "attachments": 0,
                "links": {"resolved": 0, "outside": 0, "broken": 0,
                          "ambiguous": 0, "fragment_missing": 0},
                "embeds": {"attached": 0, "unresolved": 0},
                "files": ["sitemap.html"], "exit_code": 0,
                "notices": ["graph_empty"]}
        out = _Stdout()
        old = sys.stdout
        sys.stdout = out
        try:
            sieve_notes._emit_export_site(data, "text")
        finally:
            sys.stdout = old
        line = out.buffer.getvalue().decode("utf-8")
        self.assertTrue(line.startswith("pages 0 attachments 0 "))
        self.assertTrue(line.endswith("files 1 notices graph_empty\n"))
        # a run without notices carries no field
        plain = dict(data)
        del plain["notices"]
        out = _Stdout()
        sys.stdout = out
        try:
            sieve_notes._emit_export_site(plain, "text")
        finally:
            sys.stdout = old
        self.assertNotIn(" notices", out.buffer.getvalue().decode("utf-8"))

    def test_the_flagged_run_carries_no_notice(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            out = vault.parent / "site"
            code, text = run_cli(["export-site", str(vault), str(out),
                                  "--graph-page", "--json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertIn("graph.html", data["files"])
            self.assertNotIn("notices", data)


class T38_06_Dot(TempVaultTest):
    """The dot output of `graph --color-by` paints the colored nodes
    (`style=filled`); the plain dot keeps the 0.37.0 bytes."""

    def test_the_colored_dot_paints(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, dot = run_cli(["graph", str(vault), "--color-by", "tag",
                                 "--format", "dot"])
            self.assertEqual(code, 0, dot)
            self.assertEqual(dot, FIXTURE_038["graph_color_dot"])
            self.assertIn('"n1" [label="a.md", fillcolor="#0072B2", '
                          'style=filled];', dot)
            self.assertIn('"n3" [label="c.md"];', dot)
            self.assertNotIn('"n3" [label="c.md", style=filled];', dot)

    def test_the_plain_dot_stays(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, dot = run_cli(["graph", str(vault), "--format", "dot"])
            self.assertEqual(code, 0, dot)
            self.assertEqual(dot, FIXTURE_038["graph_plain_dot"])
            self.assertNotIn("style=filled", dot)


class T38_07_Japanese(TempVaultTest):
    """A Japanese note name rides the links and the figures whole."""

    def test_the_japanese_pages_walk(self):
        files = {"顧客.md": "[[注文]]\n", "注文.md": "# 注文\n"}
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(files)
            out, code, text = self.export(vault, "--backlinks",
                                          "--local-graph", "--graph-page")
            self.assertEqual(code, 0, text)
            tyuumon = self.read(out, "注文.html")
            self.assertIn('<nav class="backlinks"><p>'
                          "このノートを指しているノート</p><ul><li>"
                          '<a href="顧客.html">顧客</a>'
                          "</li></ul></nav>", tyuumon)
            kokyaku = self.read(out, "顧客.html")
            self.assertIn("<text", kokyaku)
            self.assertIn("顧客.md</text>", kokyaku)
            self.assertIn('<a href="注文.html">', kokyaku)
            self.assertNotIn("<script", kokyaku)
            # the width table covers the wide letters: the canvas never
            # cuts a label (the labels sit inside the viewBox)
            width = int(re.search(r'width="(\d+)"', kokyaku).group(1))
            self.assertGreaterEqual(width, 240)


class T38_08_Cli(TempVaultTest):
    """The CLI parses the new flags; the JSON form carries the files."""

    def test_the_flag_forms(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli([
                "export-site", str(vault), str(vault.parent / "site"),
                "--backlinks", "--local-graph", "--depth", "1",
                "--graph-page", "--graph-color", "none"])
            self.assertEqual(code, 0, text)
            self.assertIn("files 6", text)
            self.assertTrue((vault.parent / "site" / "graph.html").exists())

    def test_the_json_result(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli(["export-site", str(vault),
                                  str(vault.parent / "site"),
                                  "--graph-page", "--json"])
            self.assertEqual(code, 0, text)
            data = json.loads(text)
            self.assertEqual(data["command"], "export-site")
            self.assertEqual(data["exit_code"], 0)
            self.assertIn("graph.html", data["files"])
            self.assertIn("manifest_sha256", data)

    def test_the_local_graph_refuses_the_unknown_depth_word(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            code, text = run_cli(["export-site", str(vault),
                                  str(vault.parent / "site"),
                                  "--local-graph", "--depth", ""])
            self.assertEqual(code, 2)
            # the empty value rides the same word (the --hops form)
            self.assertIn("invalid_option", text)
            self.assertFalse((vault.parent / "site").exists())


class T38_09_Vocabulary(TempVaultTest):
    """The color keys stay the graph words; the refusal of the new
    combinations rides the existing word only."""

    def test_the_color_keys_are_shared(self):
        self.assertEqual(GRAPH_COLOR_KEYS, ("tag", "folder", "none"))
        self.assertNotIn("graph_empty", GRAPH_COLOR_KEYS)

    def test_the_refusals_stay_outside_the_notice_words(self):
        with tempfile.TemporaryDirectory() as td:
            vault = self.make_vault(DESIGN)
            data = sieve_notes.export_vault(str(vault),
                                            str(vault.parent / "api-out"),
                                            local_depth=9, local_graph=True)
            self.assertEqual(data["error"], "invalid_option")
            self.assertNotIn(data["error"], EXPORT_SITE_NOTICE_WORDS)
            self.assertFalse((vault.parent / "api-out").exists())


if __name__ == "__main__":
    unittest.main()
