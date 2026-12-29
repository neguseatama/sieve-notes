"""Tests for Sieve Notes 0.45.0: the ` ```mermaid ` fence draws the
sankey diagrams (`sankey-beta`, the `sankey` word rides the same
subset). The CSV three-field rows carry the `元,先,量` flows (the
quoted field carries the commas, the doubled quote rides back as one
quote), the column of one node rides the longest path of its incoming
flows, the node value rides the larger of its in and out sums, and the
scale carries the tallest column, so the node heights and the band
widths ride the value. The nodes ride the fixed eight colors in the
first-seen order, every band carries the color of its source node at
the stroke opacity 0.4 with the `<title>` of its value, and the names
ride right of their nodes in `currentColor`. The `tasks` command gains
`--format sankey`: the tasks of a vault ride back as the same flow
code text (one `note,state,count` row per note and task state, the
zero counts stay out, and the scan rides the first 60 notes). Every
output that does not take the new words keeps the bytes of the
previous release (the sha256 constants below).

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - No test reads the clock or the calendar.
"""
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import sieve_notes
from sieve_notes import (
    SANKEY_COLORS,
    SANKEY_ERROR_WORDS,
    SANKEY_LIMIT_LINKS,
    SANKEY_LIMIT_NODES,
    SANKEY_LIMIT_TEXT,
    SANKEY_NOTICE_WORDS,
    SANKEY_STATE_NAMES,
    SANKEY_TASK_STATES,
    render_mermaid,
    tasks_sankey_rows,
)

# the flow the design values ride (the three columns of the request)
SK_DESIGN = "sankey-beta\nA,B,10\nA,C,5\nB,D,10\nC,D,5\n"

# the task vault the flow output rides (p.md carries the seven task
# lines, q.md carries none)
P_MD = ("# P\n"
        "- [ ] 設計 #todo 📅 2026-12-30\n"
        "- [x] 実装 ✅ 2026-12-20\n"
        "- [ ] 検収 due:: 2026-12-31\n"
        "- [-] 中止\n"
        "- [/] 進行中\n"
        "- [x] 提出 📅 2026-12-30\n"
        "- [ ] 無効 📅 2026-02-30\n")
Q_MD = "---\ndate: 2026-12-30\n---\n\n# Q\n"

# the flow text the seven tasks ride (one row per note and state)
TK3_FLOW = ("sankey-beta\np.md,未着手,3\np.md,完了,2\n"
            "p.md,その他,2\n")

# the fences of the byte-identity manifest (the twelve closed subsets
# and the three charts)
DIAGRAM_CODES = {
    "flow": "flowchart LR\nA --> B\n",
    "class": "classDiagram\nA <|-- B\n",
    "sequence": "sequenceDiagram\nA->>B: やあ\nB-->>A: やあ\n",
    "state": "stateDiagram-v2\n[*] --> s1\n",
    "er": "erDiagram\nA ||--o{ B : has\n",
    "journey": "journey\ntitle 旅\nsection 朝\n起きる: 3: 私\n",
    "quadrant": ("quadrantChart\ntitle 配置\nx-axis 低 --> 高\n"
                 "y-axis 下 --> 上\nquadrant-1 拡大\nquadrant-4 改善\n"
                 "案A: [0.3, 0.6]\n案B: [0.8, 0.2]\n"),
    "gantt": "gantt\ntitle 予定\nsection 期\n作業1 :a1, 2026-01-01, 30d\n",
    "mindmap": "mindmap\n根\n  子\n    孫\n",
    "pie": "pie title 割合\n\"A\" : 3\n\"B\" : 2\n",
    "timeline": "timeline\ntitle 歴\n2026 : 事A\n2027 : 事B\n",
    "git": ("gitGraph\ncommit id: \"初期\"\nbranch develop\n"
            "checkout develop\ncommit\ncheckout main\nmerge develop\n"),
}

CHART_CODES = {
    "chart_bar": ("type: bar\ntitle: 月別の件数\nunit: 件\n"
                  "labels: [1月, 2月, 3月]\nvalues: [12, 18, 9]\n"),
    "chart_line": ("type: line\nlabels: [1月, 2月, 3月]\nseries:\n"
                   "  - 東京: [10, 20, 15]\n  - 大阪: [5, 10, 30]\n"),
    "chart_pie": ("type: pie\ntitle: 割合\nlabels: [a, b, c]\n"
                  "values: [3, 1, 2]\n"),
}

VAULT_N = (
    "# N\n\n```mermaid\nflowchart LR\nA --> B\n```\n\n"
    "```mermaid\nclassDiagram\nA <|-- B\n```\n\n"
    "```mermaid\nsequenceDiagram\nA->>B: やあ\nB-->>A: やあ\n```\n\n"
    "```mermaid\nstateDiagram-v2\n[*] --> s1\n```\n\n"
    "```mermaid\nerDiagram\nA ||--o{ B : has\n```\n\n"
    "```mermaid\njourney\ntitle 旅\nsection 朝\n起きる: 3: 私\n```\n\n"
    "```mermaid\nquadrantChart\ntitle 配置\nx-axis 低 --> 高\n"
    "y-axis 下 --> 上\nquadrant-1 拡大\nquadrant-4 改善\n"
    "案A: [0.3, 0.6]\n案B: [0.8, 0.2]\n```\n\n"
    "```mermaid\ngantt\ntitle 予定\nsection 期\n作業1 :a1, 2026-01-01, "
    "30d\n```\n\n"
    "```mermaid\nmindmap\n根\n  子\n    孫\n```\n\n"
    "```mermaid\npie title 割合\n\"A\" : 3\n\"B\" : 2\n```\n\n"
    "```mermaid\ntimeline\ntitle 歴\n2026 : 事A\n2027 : 事B\n```\n\n"
    "```mermaid\ngitGraph\ncommit id: \"初期\"\nbranch develop\n"
    "checkout develop\ncommit\ncheckout main\nmerge develop\n```\n\n"
    "```chart\ntype: bar\ntitle: 月別の件数\nunit: 件\n"
    "labels: [1月, 2月, 3月]\nvalues: [12, 18, 9]\n```\n\n"
    "```chart\ntype: line\nlabels: [1月, 2月, 3月]\nseries:\n"
    "  - 東京: [10, 20, 15]\n  - 大阪: [5, 10, 30]\n```\n\n"
    "```chart\ntype: pie\ntitle: 割合\nlabels: [a, b, c]\n"
    "values: [3, 1, 2]\n```\n\n"
    "- [ ] 設計 📅 2026-12-30\n"
    "- [x] 提出 📅 2026-12-30\n"
)

VAULT_A = "---\ndate: 2026-12-03\n---\n\n# A\n\n本文A\n"
VAULT_B = "---\ndate: 2026-12-03\n---\n\n# B\n\n本文B\n"
VAULT_C = "---\ndate: 2026-11-30\n---\n\n# C\n\n本文C\n"
VAULT_D = "# D\n\n日付なし\n"

CANVAS_CODE = json.dumps({
    "nodes": [
        {"id": "n1", "type": "text", "text": "ノート A", "x": 0, "y": 0,
         "width": 220, "height": 60},
        {"id": "n2", "type": "file", "file": "a.md", "x": 280, "y": 40,
         "width": 220, "height": 60},
    ],
    "edges": [
        {"id": "e1", "fromNode": "n1", "fromSide": "right",
         "toNode": "n2", "toSide": "left"},
    ],
}, ensure_ascii=False)

# the sha256 of the same outputs drawn by the previous release
MANIFEST_044 = {
    "blocks_json":
        ("850fa620ddfeb9cf4a377d933a659aef9fe296fe03f111203157"
         "b8d8d7bb1594"),
    "cal_month_html":
        ("6ddaa2350f9cfc0ffef3b4512777500243c847a04c247d74dff4"
         "1b87f030e15f"),
    "cal_month_json":
        ("4116767658c8189c249d43d34a50d03f953da2b77ed8fff24d3a"
         "548e36befd71"),
    "cal_month_lang_en_md":
        ("c6e5e44ad863981827a60e820b5121d1700e98717af5768cec1a"
         "f0dce640c754"),
    "cal_month_md":
        ("f08c6a0fdcf066ab3be6f850fd6a37399ebc76c352ff736936f3"
         "2845fbd85391"),
    "cal_month_nov_svg":
        ("8e9c9566f50defd4431444bc26535bfe708b7efaab8384de2f49"
         "51455002fb87"),
    "cal_month_sun_svg":
        ("406e3228c0aed2cb344b27d0e353a07fbfd3f19bbb34063b320a"
         "09e6edc405b3"),
    "cal_month_svg":
        ("ba56c2843c4905646cac13ae4fcc110ac445ad834314b43d6745"
         "c7206c178523"),
    "cal_month_tasks_html":
        ("ea3ad8bd9fc921fa6ea1c70ef129e8dadcaaed5b4ffd031abee1"
         "ce280e11cc89"),
    "cal_month_tasks_json":
        ("c1918557ecfdc5e98a5d57b68c657b28d6a35a0b55fab3d160fc"
         "a9691938aaf4"),
    "cal_month_tasks_md":
        ("856c4d560a7c7c533e2268e82beaa1e01b5d56096eb2e7f1856c"
         "37db3d5c0704"),
    "cal_month_tasks_svg":
        ("8d3ddb71ffbb9a175a168b29d551630fe5c2cb265556ce907c09"
         "82bdc72646e3"),
    "cal_year_json":
        ("af5e1a50d9085e7bc8cad5160e8ada9a819ed555b1c4c78e3f3f"
         "19a255a88437"),
    "cal_year_svg":
        ("67df260ac112c6db415fd4046226ed13072165443d5ed52a69be"
         "b54230eaf50b"),
    "diagnose_json":
        ("b6eed998d3003888db7672223c64278aca4d7ecbbbce561a3721"
         "02e9f6ee79c5"),
    "diagnose_mermaid_json":
        ("47275af83c96808541e8dba6534faaf318c607b7813304cb0a2d"
         "9018ae7c41ea"),
    "diagram_canvas":
        ("ed2b7e055e47915b9fd1ed33367d8685825890753a249883e105"
         "30eb0e9a13e4"),
    "diagram_chart_bar":
        ("d63f9a06d5e699408e7b879005004891e9f667738757cf02a62a"
         "bc7414e0cdec"),
    "diagram_chart_line":
        ("427d0c6a5e6c8478d3acd702bfb752b2dad7f6ee7a4a17362de6"
         "0c79da08b919"),
    "diagram_chart_pie":
        ("deb8f3714c10c5a407ee7520c689fda0bd0c9dbd0e7f69e1f01f"
         "48e27f02eaf7"),
    "diagram_class":
        ("d0ea81be3fe1518d20be143b7a299fa1c644d3a77164cb5c4cfb"
         "c5ba08505df6"),
    "diagram_class_en":
        ("397025574ab9f6cc499fca6a8ff380f7d979a5995ed973b979ce"
         "4e93af80407d"),
    "diagram_er":
        ("5f06b6b39e7a5421282a6cadcfa27866a00c694915435ae4969e"
         "78dd591bc5e2"),
    "diagram_er_en":
        ("1374d8ab19b7f2fe22ee226684434f4b924a8b6a33253e197e5f"
         "3a16a77f2d3f"),
    "diagram_flow":
        ("70404699ff39b032d694cd182a4232cb0eb893f67f5f45253678"
         "0945294b232f"),
    "diagram_flow_en":
        ("5f8b9c724bd9d26696833768a4bfbab2afa9a60bdac5f86e8c74"
         "cc5aa9e7132b"),
    "diagram_gantt":
        ("fdc19ffcc5310c82a141cd7d566f871bd01392a64a2e2949e941"
         "83217a2ac384"),
    "diagram_gantt_en":
        ("99615c14e29691f2ccbfbed2f02e563c9cd5fb72cbe24cbb8cdb"
         "f5d6a28ff82d"),
    "diagram_git":
        ("68a6a0437807e617c811cccaa6b7a63f05023d61d11eb8445eab"
         "0f7b5c134a9e"),
    "diagram_git_en":
        ("4f85675148b0cfe98ba36dadcf44a6c3009584c39213c78e00a3"
         "ceaf8d716df2"),
    "diagram_journey":
        ("9016e1c54da6382ad86c2e8874c35412bf1e4943cf742b8ad99e"
         "a5e559a5bdb7"),
    "diagram_journey_en":
        ("2f317fc4a85e454d347820394075ac54abec962be071f62dfa2f"
         "9f7d1ff59f76"),
    "diagram_mindmap":
        ("de30492d3528ef4042528ef77d8a4d0ab13f1de8f2c1e2a9504b"
         "69d0a668b498"),
    "diagram_mindmap_en":
        ("f732e8171f6715c79e61baedf8ed1c0d6d5025a6522e5b35fd86"
         "4597144668e8"),
    "diagram_pie":
        ("56c91a9186e862046d7b95425e5cbbd969b99e57133c1ca57fc0"
         "33cf91491d6c"),
    "diagram_pie_en":
        ("1b0c4b556be3c50c098eadcedbcbe3de85e45f3aea9fa3412f68"
         "9a22f71e145f"),
    "diagram_quadrant":
        ("085df418445598e195fe352ddd274fb99b5f61503a8606788824"
         "23e7bab7eb27"),
    "diagram_quadrant_en":
        ("81f8b48e6ae5ef5dab89850f45d6e4710706d2b9e94ad2a49222"
         "2df0b9b22fea"),
    "diagram_sequence":
        ("c0a62d1f00a8be12349d4e92fa9c87efa993412e6499b03f0b5f"
         "4f1e0a889ee7"),
    "diagram_sequence_en":
        ("9d0506e76b9077febe145c7daba0d5e9902f2648ad0603d0b5c3"
         "989a880eae24"),
    "diagram_state":
        ("d4d8293126346eef64ebdbdd79bf21d8363789559214ce653945"
         "9b213c342782"),
    "diagram_state_en":
        ("f033408dab728d85329462bc3905295144981af97ef994dc11a6"
         "cb97ea453a20"),
    "diagram_timeline":
        ("91690c1fc83d1bc9e7d48b7355af000e963efe9bc44ded5f9efc"
         "44f65a89f509"),
    "diagram_timeline_en":
        ("bc1f260d7e521f58c0a6f4a124ec3f4c8cf7f6559148ef24ce1d"
         "8a0371ce31f4"),
    "export_epub_diagrams":
        ("e558a717afc56fde3d32144828ae08854f92aba9a5aed4fa274c"
         "054a7d456fb3"),
    "export_html_diagrams":
        ("318ed62323a33bf737e36dc42841690db665e2c95d6a09dbecc6"
         "c776f2ccf0a5"),
    "export_html_plain":
        ("d7ac18e0d217c6ffbd93e8d4648d53bac39d5431d0148fff4388"
         "bd1582742603"),
    "export_site_dates_index":
        ("e8435c1cd0dff69dc7a2394c6d38336ab9066c8a933e0a0cb991"
         "cf641fd1765f"),
    "export_site_diagrams":
        ("318ed62323a33bf737e36dc42841690db665e2c95d6a09dbecc6"
         "c776f2ccf0a5"),
    "export_site_plain":
        ("b248190585017d4c4dc9b6c2d14cf0766abebea3c7748c4225df"
         "0afe4922257c"),
    "graph_dot":
        ("029fd14acc8bef50fa34dab458bc9f03ce48b847aa24873ecf12"
         "7d02a448f6d8"),
    "graph_json":
        ("38e0a6589ccc99b155d5b211b95fc832d98e4d77589331b4f486"
         "2ebaf72debeb"),
    "graph_mermaid":
        ("6f8de93a39ea0a26edf011e6cf45127634faf4422ef8751ea4b9"
         "11b7d78ba7a1"),
    "graph_svg":
        ("c275bcdd59e9551c1e2cab4e6d61a70908e37c7e65754bf13c8c"
         "5ab2c4e8e09e"),
    "index_json":
        ("53dd54459aabb05c4786de9ca8d6d36b5743b5d26260e238493c"
         "c873959592f8"),
    "tags_json":
        ("2c7efd26df1e3b54968c37190d334ea01ccd7455c29a1818f1fe"
         "d0d968696ac9"),
    "tasks_due_json":
        ("95d07be45b07b7f38042b2245d5e1fecb46456207339fcb1cbb7"
         "e23b49fdfb47"),
    "tasks_json":
        ("915b10877675234741d596cc96789ec547d1b4246ec9e67a6edf"
         "212ce9e8fb44"),
    "tasks_kanban":
        ("bc857fa11e6c00f8910045c66eb186387c12b1f276e4f532b516"
         "ac4143b8fe59"),
    "tasks_text":
        ("10e7aac795bccc05e9e344faa62df7ecb7eccca48e01494666c4"
         "c3789a5396c0"),
}

REPO_ROOT = Path(sieve_notes.__file__).resolve().parent
REPO_DIST = REPO_ROOT / "dist"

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
        if isinstance(body, bytes):
            target.write_bytes(body)
        else:
            # write_bytes, not write_text: the Windows text mode would
            # turn the \n of the body into \r\n, and the byte rules of
            # these tests compare read_bytes with the text above
            target.write_bytes(body.encode("utf-8"))
    return root


def _sha(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _canonical(data):
    """The stable json text of one result object."""
    return json.dumps(data, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files):
        root = Path(tempfile.mkdtemp(prefix="nt045-"))
        return make_vault(root, files)

    def task_vault(self):
        return self.make_vault({"p.md": P_MD, "q.md": Q_MD})


class SankeyDesignTest(TempVaultTest):
    """The shapes of the design flow: the columns, the nodes, the
    bands and the names."""

    def test_the_design_counts_and_canvas(self):
        first = render_mermaid(SK_DESIGN)
        second = render_mermaid(SK_DESIGN)
        self.assertEqual(first["errors"], [])
        self.assertEqual(first["notices"], [])
        self.assertEqual(first["nodes"], 4)
        self.assertEqual(first["links"], 4)
        self.assertEqual(first["svg"], second["svg"])
        svg = first["svg"]
        self.assertTrue(svg.startswith(
            '<svg xmlns="http://www.w3.org/2000/svg" '
            'viewBox="0.0 0.0 460.0 164.0" width="460.0" '
            'height="164.0" role="img" aria-label="サンキー図">'))
        self.assertNotIn("<script", svg)
        self.assertNotIn('id="', svg)
        self.assertTrue(svg.endswith("</svg>\n"))

    def test_the_nodes_of_the_design(self):
        svg = render_mermaid(SK_DESIGN)["svg"]
        self.assertEqual(svg.count('class="sankey-node"'), 4)
        for rect in (
                '<rect class="sankey-node" x="16.0" y="16.0" '
                'width="12.0" height="120.0" fill="#0072B2"/>',
                '<rect class="sankey-node" x="216.0" y="16.0" '
                'width="12.0" height="80.0" fill="#E69F00"/>',
                '<rect class="sankey-node" x="216.0" y="108.0" '
                'width="12.0" height="40.0" fill="#009E73"/>',
                '<rect class="sankey-node" x="416.0" y="16.0" '
                'width="12.0" height="120.0" fill="#D55E00"/>'):
            self.assertEqual(svg.count(rect), 1)
        # the fixed eight ride the first-seen order (the gray rides
        # the ninth node and past)
        self.assertEqual(SANKEY_COLORS,
                         ("#0072B2", "#E69F00", "#009E73", "#D55E00",
                          "#CC79A7", "#56B4E9", "#F0E442", "#999999"))

    def test_the_bands_of_the_design(self):
        svg = render_mermaid(SK_DESIGN)["svg"]
        self.assertEqual(svg.count('class="sankey-link"'), 4)
        self.assertEqual(svg.count("<title>"), 4)
        for d, color, width, title in (
                ("M28.0 56.0 C122.0 56.0 122.0 56.0 216.0 56.0",
                 "#0072B2", "80.0", "A → B: 10"),
                ("M28.0 116.0 C122.0 116.0 122.0 128.0 216.0 128.0",
                 "#0072B2", "40.0", "A → C: 5"),
                ("M228.0 56.0 C322.0 56.0 322.0 56.0 416.0 56.0",
                 "#E69F00", "80.0", "B → D: 10"),
                ("M228.0 128.0 C322.0 128.0 322.0 116.0 416.0 116.0",
                 "#009E73", "40.0", "C → D: 5")):
            line = ('<path class="sankey-link" d="%s" fill="none" '
                    'stroke="%s" stroke-opacity="0.4" '
                    'stroke-width="%s">' % (d, color, width))
            self.assertEqual(svg.count(line), 1, title)
            self.assertIn("<title>%s</title>" % title, svg, title)
        self.assertIn('stroke-opacity="0.4"', svg)
        self.assertIn('fill="none"', svg)

    def test_the_names_of_the_design(self):
        svg = render_mermaid(SK_DESIGN)["svg"]
        self.assertEqual(svg.count('class="sankey-name"'), 4)
        for text in (
                '<text class="sankey-name" x="36.0" y="81.0" '
                'text-anchor="start" fill="currentColor" '
                'font-size="14">A</text>',
                '<text class="sankey-name" x="236.0" y="61.0" '
                'text-anchor="start" fill="currentColor" '
                'font-size="14">B</text>',
                '<text class="sankey-name" x="236.0" y="133.0" '
                'text-anchor="start" fill="currentColor" '
                'font-size="14">C</text>',
                '<text class="sankey-name" x="436.0" y="81.0" '
                'text-anchor="start" fill="currentColor" '
                'font-size="14">D</text>'):
            self.assertEqual(svg.count(text), 1)

    def test_the_english_words_ride_the_lang(self):
        svg = render_mermaid(SK_DESIGN, lang="en")["svg"]
        self.assertIn('aria-label="Sankey diagram"', svg)
        self.assertNotIn('aria-label="サンキー図"', svg)

    def test_the_columns_and_the_scale(self):
        # the column rides the longest incoming path (the gray rides
        # the ninth node and past)
        chain = render_mermaid(
            "sankey-beta\n" + "".join("n%d,n%d,1\n" % (i, i + 1)
                                      for i in range(9)))
        st = sieve_notes._sankey_parse(
            "sankey-beta\n" + "".join("n%d,n%d,1\n" % (i, i + 1)
                                      for i in range(9)))
        columns = sieve_notes._sankey_columns(st)
        self.assertEqual(max(columns.values()), 9)
        self.assertEqual(columns["n0"], 0)
        # the scale carries the tallest column (the heights ride the
        # value x k)
        flow = render_mermaid("sankey-beta\nA,B,2\nA,C,1\n")
        svg = flow["svg"]
        self.assertIn('height="80.0" fill="#E69F00"', svg)
        self.assertIn('height="40.0" fill="#009E73"', svg)
        # the ninth node rides the gray
        gray = render_mermaid(
            "sankey-beta\n" + "".join("A,n%d,%d\n" % (i, i + 1)
                                      for i in range(9)))
        self.assertIn('fill="#999999"', gray["svg"])

    def test_the_decimals_ride_the_value(self):
        flow = render_mermaid("sankey-beta\nA,B,2.5\nA,C,2.5\n")
        st = sieve_notes._sankey_parse("sankey-beta\nA,B,2.5\n")
        self.assertEqual(st.errors, [])
        self.assertIn('stroke-width="60.0"', flow["svg"])

    def test_the_limits_of_the_diagram(self):
        nodes = "sankey-beta\n" + "".join(
            "A,n%d,%d\n" % (i, i + 1)
            for i in range(SANKEY_LIMIT_NODES - 1))
        self.assertEqual(render_mermaid(nodes)["nodes"],
                         SANKEY_LIMIT_NODES)
        over = render_mermaid("sankey-beta\n" + "".join(
            "A,n%d,%d\n" % (i, i + 1)
            for i in range(SANKEY_LIMIT_NODES)))
        self.assertEqual(over["errors"][0]["word"], "too_large")
        # the flows ride 200 within the node limit
        rows = ["A,B,1"]
        for i in range(SANKEY_LIMIT_NODES - 2):
            rows.append("A,n%d,%d" % (i, i + 1))
        count = SANKEY_LIMIT_NODES - 1
        done = False
        for i in range(SANKEY_LIMIT_NODES - 2):
            for j in range(i + 1, SANKEY_LIMIT_NODES - 2):
                count += 1
                rows.append("n%d,n%d,1" % (i, j))
                if count == SANKEY_LIMIT_LINKS:
                    done = True
                    break
            if done:
                break
        full = render_mermaid("sankey-beta\n" + "\n".join(rows) + "\n")
        self.assertEqual(full["links"], SANKEY_LIMIT_LINKS)
        rows.append("n0,n1,1")
        # the duplicate rides first (the pair n0,n1 already rode the
        # ladder rows); a fresh pair rides the count over
        rows[-1] = "n%d,n%d,1" % (SANKEY_LIMIT_NODES - 2,
                                  SANKEY_LIMIT_NODES - 2 - 1)
        code = "sankey-beta\n" + "\n".join(rows) + "\n"
        self.assertEqual(render_mermaid(code)["errors"][0]["word"],
                         "too_large")
        name = render_mermaid(
            "sankey-beta\nA,%s,1\n" % ("名" * SANKEY_LIMIT_TEXT))
        self.assertEqual(name["links"], 1)
        over = render_mermaid(
            "sankey-beta\nA,%s,1\n" % ("名" * (SANKEY_LIMIT_TEXT + 1)))
        self.assertEqual(over["errors"][0]["word"], "too_large")


class SankeyErrorsTest(TempVaultTest):
    """The error words stop the render (no SVG, the exit code 2); the
    notice words skip the line and the rest draws."""

    def test_the_error_words(self):
        cases = [
            ("sankey-beta\n", "sankey_none", 1),
            ("sankey\n", "sankey_none", 1),
            ("sankey-beta\nA,B\n", "bad_row", 2),
            ("sankey-beta\nA,B,1,2\n", "bad_row", 2),
            ("sankey-beta\n\"A,B,c,3\n", "bad_row", 2),
            ("sankey-beta\n\"A\"x,B,1\n", "bad_row", 2),
            ("sankey-beta\nA,B,-1\n", "bad_value", 2),
            ("sankey-beta\nA,B,x\n", "bad_value", 2),
            ("sankey-beta\nA,B,0\n", "bad_value", 2),
            ("sankey-beta\nA,B,1.\n", "bad_value", 2),
            ("sankey-beta\nA,B,1000000001\n", "bad_value", 2),
            ("sankey-beta\nA,A,1\n", "self_link", 2),
            ("sankey-beta\nA,B,1\nB,A,1\n", "cycle", 3),
            ("sankey-beta\nA,B,1\nA,B,1\n", "duplicate_link", 3),
        ]
        for code, word, line in cases:
            result = render_mermaid(code)
            self.assertIsNone(result["svg"], word)
            self.assertEqual(result["errors"][0]["word"], word, word)
            self.assertEqual(result["errors"][0]["line"], line, word)

    def test_the_duplicate_and_the_cycle_of_longer_loops(self):
        # a loop of three rows rides the cycle at the closing row
        result = render_mermaid(
            "sankey-beta\nA,B,1\nB,C,1\nC,A,1\n")
        self.assertEqual(result["errors"][0]["word"], "cycle")
        self.assertEqual(result["errors"][0]["line"], 4)

    def test_the_notices(self):
        # the header tail rides the notice and the flow draws
        tail = render_mermaid("sankey-beta ja\nA,B,1\n")
        self.assertEqual(tail["errors"], [])
        self.assertEqual(tail["links"], 1)
        self.assertEqual([(n["kind"], n["line"]) for n in tail["notices"]],
                         [("unsupported_syntax", 1)])
        noted = render_mermaid("sankey-beta\n%%{init: {}}%%\nA,B,1\n")
        self.assertEqual(noted["errors"], [])
        self.assertEqual(noted["links"], 1)
        self.assertEqual([(n["kind"], n["line"]) for n in noted["notices"]],
                         [("unsupported_syntax", 2)])
        settings = render_mermaid(
            "sankey-beta\n---\nconfig: x\n---\nA,B,1\n")
        self.assertEqual(settings["errors"], [])
        self.assertEqual(settings["links"], 1)
        self.assertEqual([(n["kind"], n["line"]) for n in settings["notices"]],
                         [("unsupported_syntax", 2)])
        unterminated = render_mermaid("sankey-beta\n---\nA,B,1\n")
        self.assertEqual([(n["kind"], n["line"])
                          for n in unterminated["notices"]],
                         [("unsupported_syntax", 2)])
        self.assertEqual(unterminated["links"], 0)
        # the plain `%%` comment rides nowhere
        plain = render_mermaid("sankey-beta\n%% 注釈\nA,B,1\n")
        self.assertEqual(plain["notices"], [])
        self.assertEqual(plain["links"], 1)

    def test_the_quoted_names(self):
        result = render_mermaid('sankey-beta\n"a,b",c,3\n')
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["nodes"], 2)
        self.assertEqual(result["links"], 1)
        st = sieve_notes._sankey_parse('sankey-beta\n"a,b",c,3\n')
        self.assertEqual(st.order[0], "a,b")
        doubled = render_mermaid('sankey-beta\n"a""b",c,3\n')
        self.assertEqual(doubled["errors"], [])
        st = sieve_notes._sankey_parse('sankey-beta\n"a""b",c,3\n')
        self.assertEqual(st.order[0], 'a"b')
        # the blanks ride away and the quoted field keeps the commas
        spaced = render_mermaid("sankey-beta\n A , B , 10 \n")
        self.assertEqual(spaced["errors"], [])
        st = sieve_notes._sankey_parse("sankey-beta\n A , B , 10 \n")
        self.assertEqual(st.order, ["A", "B"])

    def test_the_empty_names_refuse(self):
        result = render_mermaid("sankey-beta\nA,,1\n")
        self.assertEqual(result["errors"][0]["word"], "bad_row")


class SankeyVocabularyTest(unittest.TestCase):
    """The closed words of the diagram and their presence in the docs."""

    def test_the_closed_words(self):
        self.assertEqual(SANKEY_ERROR_WORDS,
                         ("sankey_none", "bad_row", "bad_value",
                          "self_link", "cycle", "duplicate_link",
                          "too_large"))
        self.assertEqual(SANKEY_NOTICE_WORDS, ("unsupported_syntax",))
        self.assertEqual(SANKEY_TASK_STATES, ("open", "done", "other"))
        self.assertEqual(SANKEY_STATE_NAMES["ja"],
                         {"open": "未着手", "done": "完了",
                          "other": "その他"})
        self.assertEqual(SANKEY_STATE_NAMES["en"],
                         {"open": "To Do", "done": "Done",
                          "other": "Other"})
        self.assertEqual(SANKEY_LIMIT_NODES, 60)
        self.assertEqual(SANKEY_LIMIT_LINKS, 200)
        self.assertEqual(SANKEY_LIMIT_TEXT, 100)
        # the word left the mermaid type list when the subset started
        # to draw
        self.assertNotIn("sankey", sieve_notes.MERMAID_DIAGRAM_TYPE_WORDS)
        self.assertEqual(len(sieve_notes.MERMAID_DIAGRAM_TYPE_WORDS), 7)

    def test_the_vocabulary_page_carries_the_words(self):
        root = Path(sieve_notes.__file__).resolve().parent
        page = None
        for cand in (root, *root.parents):
            if (cand / "docs" / "vocabulary.md").is_file():
                page = (cand / "docs" / "vocabulary.md").read_text(
                    encoding="utf-8")
                break
        else:
            self.skipTest("the vocabulary page rides the repository")
        for word in SANKEY_ERROR_WORDS:
            self.assertIn("`%s`" % word, page, word)
        for word in SANKEY_NOTICE_WORDS:
            self.assertIn("`%s`" % word, page, word)
        for word in SANKEY_STATE_NAMES["ja"].values():
            self.assertIn("`%s`" % word, page, word)
        for word in SANKEY_STATE_NAMES["en"].values():
            self.assertIn("`%s`" % word, page, word)
        self.assertIn("`SANKEY_ERROR_WORDS`", page)
        self.assertIn("`SANKEY_NOTICE_WORDS`", page)
        self.assertIn("`SANKEY_TASK_STATES`", page)
        self.assertIn("`SANKEY_STATE_NAMES`", page)


class SankeyTasksTest(TempVaultTest):
    """The `tasks --format sankey` output: one row per note and state
    with a count above zero."""

    def test_the_flow_of_the_seven_tasks(self):
        rows = tasks_sankey_rows(str(self.task_vault()))
        self.assertIsNone(rows.get("error"))
        self.assertEqual(rows["truncated"], False)
        self.assertEqual(rows["rows"],
                         [("p.md", "open", 3), ("p.md", "done", 2),
                          ("p.md", "other", 2)])

    def test_the_flow_text_of_the_cli(self):
        code, out = run_cli(["tasks", str(self.task_vault()),
                             "--format", "sankey"])
        self.assertEqual(code, 0)
        self.assertEqual(out.decode("utf-8"), TK3_FLOW)
        code, out = run_cli(["tasks", str(self.task_vault()),
                             "--format", "sankey", "--lang", "en"])
        self.assertEqual(code, 0)
        self.assertEqual(out.decode("utf-8"),
                         "sankey-beta\np.md,To Do,3\np.md,Done,2\n"
                         "p.md,Other,2\n")
        code, out = run_cli(["tasks", str(self.task_vault()),
                             "--format", "sankey", "--lang", "fr"])
        self.assertEqual(code, 2)
        self.assertIn(b"invalid_option", out)

    def test_the_flow_rides_the_fence_again(self):
        back = render_mermaid(TK3_FLOW)
        self.assertEqual(back["errors"], [])
        self.assertEqual(back["notices"], [])
        self.assertEqual(back["nodes"], 4)
        self.assertEqual(back["links"], 3)

    def test_the_states_ride_the_counts_of_the_marks(self):
        root = self.make_vault({
            "t.md": "# T\n"
                    "- [ ] 未完成\n"
                    "- [X] 大文字\n"
                    "- [-] 中止\n"
                    "- [/] 進行中\n",
        })
        rows = tasks_sankey_rows(str(root))
        self.assertEqual(rows["rows"],
                         [("t.md", "open", 1), ("t.md", "done", 1),
                          ("t.md", "other", 2)])

    def test_the_note_name_that_reads_as_a_state(self):
        root = self.make_vault({"p.md": P_MD,
                                "未着手.md": "# N\n- [ ] 作業\n"})
        rows = tasks_sankey_rows(str(root))
        # the relative path keeps its suffix, so no prefix rides
        text = sieve_notes._tasks_sankey_text(rows["rows"])
        self.assertIn("未着手.md,未着手,1", text)
        self.assertIn("p.md,未着手,3", text)
        back = render_mermaid(text)
        self.assertEqual(back["errors"], [])
        self.assertEqual(back["notices"], [])

    def test_the_name_with_a_comma_rides_in_quotes(self):
        root = self.make_vault({"a,b.md": "# AB\n- [ ] 作業\n"})
        rows = tasks_sankey_rows(str(root))
        text = sieve_notes._tasks_sankey_text(rows["rows"])
        self.assertIn('"a,b.md",未着手,1', text)
        back = render_mermaid(text)
        self.assertEqual(back["errors"], [])
        self.assertEqual(back["links"], 1)
        st = sieve_notes._sankey_parse(text)
        self.assertEqual(st.order[0], "a,b.md")

    def test_the_vault_without_tasks_refuses(self):
        root = self.make_vault({"q.md": Q_MD})
        rows = tasks_sankey_rows(str(root))
        self.assertEqual(rows.get("error"), "sankey_none")
        self.assertEqual(rows["exit_code"], 2)
        code, out = run_cli(["tasks", str(root), "--format", "sankey"])
        self.assertEqual(code, 2)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["error"], "sankey_none")

    def test_the_cap_of_the_scan(self):
        files = {}
        for i in range(SANKEY_LIMIT_NODES + 1):
            files["n%02d.md" % i] = "# N\n- [ ] タスク%02d\n" % i
        root = self.make_vault(files)
        rows = tasks_sankey_rows(str(root))
        self.assertEqual(rows["truncated"], True)
        self.assertEqual(len(rows["rows"]), SANKEY_LIMIT_NODES)
        err = io.StringIO()
        old_err = sys.stderr
        sys.stderr = err
        try:
            code, out = run_cli(["tasks", str(root), "--format",
                                 "sankey"])
        finally:
            sys.stderr = old_err
        self.assertEqual(code, 1)
        text = out.decode("utf-8")
        self.assertEqual(len(text.strip().split("\n")) - 1,
                         SANKEY_LIMIT_NODES)
        self.assertEqual(err.getvalue(),
                         "sieve-notes: notice: sankey_truncated\n")
        self.assertEqual(text.split("\n")[1], "n00.md,未着手,1")

    def test_the_counts_ride_the_json_form(self):
        root = self.task_vault()
        code, out = run_cli(["tasks", str(root), "--format", "sankey",
                             "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["command"], "tasks")
        self.assertEqual(data["totals"]["open"], 3)


class SankeyCommandTest(TempVaultTest):
    """The `diagram` command and the exports of the flow."""

    def test_the_diagram_command_of_the_flow(self):
        root = self.make_vault({"s.md": "```mermaid\n" + SK_DESIGN
                                        + "```\n"})
        code, out = run_cli(["diagram", str(root / "s.md"), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["nodes"], 4)
        self.assertEqual(data["links"], 4)
        self.assertEqual(data["errors"], 0)
        self.assertEqual(data["notices"], 0)
        # the errors ride the exit code 2, the notices the 1
        root = self.make_vault({"bad.md": "```mermaid\nsankey-beta\n```\n"})
        code, out = run_cli(["diagram", str(root / "bad.md"), "--json"])
        self.assertEqual(code, 2)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["errors"], 1)
        self.assertEqual(data["links"], 0)
        root = self.make_vault({"note.md": "```mermaid\nsankey-beta\n"
                                           "%%{init: {}}%%\nA,B,1\n```\n"})
        code, out = run_cli(["diagram", str(root / "note.md"), "--json"])
        self.assertEqual(code, 1)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["notices"], 1)
        self.assertEqual(data["links"], 1)
        # the bare code file reads as the flow
        root = self.make_vault({"bare.md": SK_DESIGN})
        code, out = run_cli(["diagram", str(root / "bare.md"), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["links"], 4)

    def test_the_exports_carry_the_figure(self):
        root = self.make_vault({"s.md": "```mermaid\n" + SK_DESIGN
                                        + "```\n"})
        out_dir = Path(tempfile.mkdtemp(prefix="nt045-out"))
        data = sieve_notes.export_html(str(root), "s.md",
                                       str(out_dir / "single"),
                                       diagrams=True)
        self.assertIsNone(data.get("error"))
        page = (out_dir / "single" / "s.html").read_text(encoding="utf-8")
        self.assertIn('<figure class="diagram">', page)
        self.assertIn('aria-label="サンキー図"', page)
        self.assertNotIn("```mermaid", page)
        root = self.make_vault({"bad.md": "```mermaid\nsankey-beta\n```\n"})
        data = sieve_notes.export_html(str(root), "bad.md",
                                       str(out_dir / "plain"),
                                       diagrams=True)
        page = (out_dir / "plain" / "bad.html").read_text(encoding="utf-8")
        self.assertNotIn('<figure class="diagram">', page)
        self.assertIn('class="language-mermaid"', page)

    def test_the_diagnose_check_carries_the_flow(self):
        root = self.make_vault({"s.md": "```mermaid\n" + SK_DESIGN
                                        + "```\n"})
        data = sieve_notes.diagnose_vault(str(root), checks=("mermaid",))
        self.assertEqual(data["counts"]["mermaid_syntax_error"], 0)
        self.assertEqual(data["counts"]["mermaid_unsupported"], 0)
        root = self.make_vault({
            "bad.md": "```mermaid\nsankey-beta\nA,A,1\n```\n",
        })
        data = sieve_notes.diagnose_vault(str(root), checks=("mermaid",))
        self.assertEqual(data["counts"]["mermaid_syntax_error"], 1)
        row = [f for f in data["findings"]
               if f["kind"] == "mermaid_syntax_error"][0]
        self.assertEqual(row["name"], "self_link")
        self.assertEqual(row["line"], 3)

    def test_the_self_check_passes(self):
        code, message = sieve_notes._self_check()
        self.assertEqual((code, message), (0, "self-check ok"))


class ByteIdentityTest(TempVaultTest):
    """The outputs without the new words keep the previous bytes."""

    def _digest_vault(self, root):
        import sieve_notes as sn
        from sieve_notes import (
            block_tree, diagnose_vault, graph_vault, index_vault,
            tags_vault, tasks_vault,
        )
        got = {}
        for name, kw in (
                ("svg", {}), ("md", {"fmt": "md"}),
                ("html", {"fmt": "html"}), ("json", {"fmt": "json"}),
                ("sun_svg", {"week_start": "sun"}),
                ("tasks_json", {"fmt": "json", "tasks": True}),
                ("tasks_md", {"fmt": "md", "tasks": True}),
                ("tasks_svg", {"fmt": "svg", "tasks": True}),
                ("tasks_html", {"fmt": "html", "tasks": True}),
                ("lang_en_md", {"fmt": "md", "lang": "en"})):
            data = sn.calendar_month(str(root), "2026-12", **kw)
            got["cal_month_" + name] = _sha(data["output_text"])
        data = sn.calendar_month(str(root), "2026-11")
        got["cal_month_nov_svg"] = _sha(data["output_text"])
        got["cal_year_svg"] = _sha(sn.calendar_year(str(root), 2026)
                                   ["output_text"])
        got["cal_year_json"] = _sha(_canonical(
            sn.calendar_year(str(root), 2026, fmt="json")))
        got["tasks_text"] = _sha(
            sn._tasks_text(sn.tasks_vault(str(root))))
        got["tasks_json"] = _sha(_canonical(sn.tasks_vault(str(root))))
        got["tasks_due_json"] = _sha(_canonical(
            sn.tasks_vault(str(root), due_month="2026-12")))
        got["tasks_kanban"] = _sha(
            sn._tasks_kanban_text(sn.tasks_kanban_cards(str(root))))
        for key, code in DIAGRAM_CODES.items():
            got["diagram_" + key] = _sha(render_mermaid(code)["svg"])
            got["diagram_%s_en" % key] = _sha(
                render_mermaid(code, lang="en")["svg"])
        for key, code in CHART_CODES.items():
            got["diagram_" + key] = _sha(
                sn.render_chart(code)["svg"])
        got["diagram_canvas"] = _sha(
            sn.render_canvas(CANVAS_CODE)["svg"])
        for fmt in ("svg", "dot", "mermaid", "json"):
            data = graph_vault(str(root), fmt=fmt)
            if fmt == "json":
                got["graph_json"] = _sha(_canonical(data))
            else:
                got["graph_" + fmt] = _sha(data["output_text"])
        got["index_json"] = _sha(_canonical(index_vault(str(root))))
        got["diagnose_json"] = _sha(_canonical(
            diagnose_vault(str(root))))
        got["diagnose_mermaid_json"] = _sha(_canonical(
            diagnose_vault(str(root), checks=("mermaid",))))
        got["tags_json"] = _sha(_canonical(tags_vault(str(root))))
        got["blocks_json"] = _sha(_canonical(
            block_tree(VAULT_N)))
        return got

    def full_vault(self):
        return self.make_vault({
            "a.md": VAULT_A, "b.md": VAULT_B,
            "c.md": VAULT_C, "d.md": VAULT_D,
            "n.md": VAULT_N,
            "board.canvas": CANVAS_CODE + "\n",
        })

    def test_the_commands_keep_the_bytes(self):
        got = self._digest_vault(self.full_vault())
        for key, sha in MANIFEST_044.items():
            if key.startswith("export_"):
                continue
            self.assertEqual(got[key], sha, key)

    def test_the_exports_keep_the_bytes(self):
        from sieve_notes import export_epub, export_html, export_vault
        root = self.full_vault()
        with tempfile.TemporaryDirectory(prefix="nt045-") as tmp:
            out = Path(tmp)
            export_html(str(root), "n.md", str(out / "single"),
                        diagrams=True)
            self.assertEqual(
                _sha((out / "single" / "n.html").read_bytes()),
                MANIFEST_044["export_html_diagrams"])
            export_html(str(root), "a.md", str(out / "plain"))
            self.assertEqual(
                _sha((out / "plain" / "a.html").read_bytes()),
                MANIFEST_044["export_html_plain"])
            named = Path(tmp) / "site-vault"
            named.mkdir()
            make_vault(named, {
                "a.md": VAULT_A, "b.md": VAULT_B,
                "c.md": VAULT_C, "d.md": VAULT_D, "n.md": VAULT_N,
            })
            export_vault(str(named), str(out / "site"))
            self.assertEqual(
                _sha((out / "site" / "n.html").read_bytes()),
                MANIFEST_044["export_site_plain"])
            export_vault(str(named), str(out / "site2"), diagrams=True)
            self.assertEqual(
                _sha((out / "site2" / "n.html").read_bytes()),
                MANIFEST_044["export_site_diagrams"])
            export_vault(str(named), str(out / "site3"), date_pages=True,
                         calendar=True)
            self.assertEqual(
                _sha((out / "site3" / "dates" / "index.html")
                     .read_bytes()),
                MANIFEST_044["export_site_dates_index"])
            export_epub(str(named), str(out / "book.epub"), diagrams=True)
            self.assertEqual(
                _sha((out / "book.epub").read_bytes()),
                MANIFEST_044["export_epub_diagrams"])


class WheelTest(TempVaultTest):
    """The installed wheel carries the flow (the fresh virtual
    environment runs the module with the isolated interpreter)."""

    def test_the_wheel_answers_the_flow(self):
        work = REPO_DIST
        work.mkdir(exist_ok=True)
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
                vault = self.make_vault({"p.md": P_MD})
                probe = (
                    "import sieve_notes as sn\n"
                    "r = sn.render_mermaid("
                    "\"sankey-beta\\nA,B,10\\nA,C,5\\n\")\n"
                    "print(r['nodes'], r['links'], r['errors'],\n"
                    "      r['svg'] is not None)\n"
                    "rows = sn.tasks_sankey_rows(%s)\n"
                    "print(rows['rows'])\n"
                    % repr(str(vault)))
                run = subprocess.run(
                    [str(py), "-I", "-c", probe],
                    capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(run.stdout.strip().split("\n"),
                                 ["3 2 [] True",
                                  "[('p.md', 'open', 3), "
                                  "('p.md', 'done', 2), "
                                  "('p.md', 'other', 2)]"])
                src = vault / "flow.md"
                src.write_text(
                    "```mermaid\nsankey-beta\nA,B,1\n```\n",
                    encoding="utf-8")
                cli = subprocess.run(
                    [str(py), "-I", "-m", "sieve_notes", "diagram",
                     str(src), "--json"],
                    capture_output=True, encoding="utf-8")
                self.assertEqual(cli.returncode, 0, cli.stderr)
                data = json.loads(cli.stdout)
                self.assertEqual(data["links"], 1)
                cli = subprocess.run(
                    [str(py), "-I", "-m", "sieve_notes", "tasks",
                     str(vault), "--format", "sankey"],
                    capture_output=True, encoding="utf-8")
                self.assertEqual(cli.returncode, 0, cli.stderr)
                self.assertEqual(cli.stdout, TK3_FLOW)
        finally:
            if work.exists():
                for f in work.glob("sieve_notes-*.whl"):
                    f.unlink()


if __name__ == "__main__":
    unittest.main()
