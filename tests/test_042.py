"""Tests for Sieve Notes 0.42.0: the ```mermaid fence draws the git
history diagrams (`gitGraph`) through the same engine as the other
subsets: one lane per branch (the `main` rides the top lane, the
created branches follow in creation order), the branch name rides the
left edge as the chip of the branch color (the fixed eight in creation
order, the ninth branch and past ride the gray), and the commits ride
the shared column of the command order (left to right, evenly spaced)
with the kind shapes (the circle, the circle with the cross, the
square, the double circle of a merge), the id text under the commit,
the tag chip over it, and the closed error and notice words (the
errors ride the exit code 2 of the `diagram` command; the unsupported
lines ride out with a notice while the rest draws). Every output that
does not take the new words keeps the bytes of the previous release
(the sha256 constants below).

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - No test reads the clock or the calendar.
"""
import hashlib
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
    GIT_COMMIT_INNER_R,
    GIT_COMMIT_R,
    GIT_COMMIT_TYPES,
    GIT_ERROR_WORDS,
    GIT_LIMIT_BRANCHES,
    GIT_LIMIT_COMMITS,
    GIT_LIMIT_TEXT,
    GIT_NOTICE_WORDS,
    GIT_UNSUPPORTED_HEADS,
    MERMAID_DIAGRAM_TYPE_WORDS,
    export_epub,
    export_html,
    export_vault,
    render_mermaid,
)

# the design fence of the git history (the command walk of the release
# notes: two branches, one merge, one tag and one id)
DESIGN_CODE = ('gitGraph\n'
               '  commit id: "初期"\n'
               '  branch develop\n'
               '  checkout develop\n'
               '  commit\n'
               '  commit tag: "v0.1"\n'
               '  checkout main\n'
               '  merge develop\n'
               '  commit\n')

DESIGN_NOTE = "# G\n\n```mermaid\n" + DESIGN_CODE + "```\n"

# the note that carries every fence the previous release drew (the 11
# mermaid kinds of the closed subsets and the chart fence); the bytes
# of every block, page and file stay the ones of the previous release
DIAGRAM_NOTE = """# D

```mermaid
flowchart LR
A[Start] --> B{Ok?}
B -->|yes| C(Done)
B -->|no| D[Retry]
D --> A
```

```mermaid
stateDiagram-v2
[*] --> Idle
Idle --> Running : start
Running --> Idle : stop
Running --> [*]
```

```mermaid
pie title 割合
    "A" : 42
    "B" : 58
```

```mermaid
gantt
title Plan
dateFormat YYYY-MM-DD
section A
Design :a1, 2026-01-05, 5d
Build :after a1, 7d
section B
Test :crit, 2026-01-20, 3d
```

```mermaid
erDiagram
CUSTOMER ||--o{ ORDER : places
ORDER ||--|{ ITEM : contains
```

```mermaid
sequenceDiagram
participant U as 利用者
participant S as サーバー
U->>S: 要求
S-->>U: 応答
```

```mermaid
mindmap
  root((計画))
    設計
      画面
      API
    実装
```

```mermaid
timeline
  title 沿革
  2026 : 設計
  2027 : 実装 : 公開
```

```mermaid
classDiagram
Animal <|-- Duck
Duck : +string beak
Duck : +swim()
```

```mermaid
journey
title 一日
section 朝
起きる: 3: 私
食べる: 5: 私, 猫
section 昼
働く: 2: 私
```

```mermaid
quadrantChart
title 配置
x-axis 低 --> 高
y-axis 下 --> 上
quadrant-1 拡大
quadrant-2 宣伝
quadrant-3 見直し
quadrant-4 改善
案A: [0.3, 0.6]
案B: [0.8, 0.2]
```

```chart
type: bar
labels: [1月, 2月, 3月]
values: [12, 18, 9]
```
"""

P_MD = "# P\n- [ ] 設計 #todo 📅 2026-12-30\n- [x] 実装 ✅ 2026-12-20\n" \
       "- [ ] 検収 due:: 2026-12-31\n- [-] 中止\n- [/] 進行中\n"
Q_MD = "---\ndate: 2026-12-30\n---\n\n# Q\n"
R_MD = "---\ndate: 2026-11-30\n---\n\n# R\n"

# the sha256 of the same outputs drawn by the previous release
CONSTANTS = {
    "CAL_HTML": ("e0430c885feed625e11ddedf3da60040",
                 "ce5ca58ed30789d7d20bb96f559234a7"),
    "CAL_JSON": ("cef75a2c2337a25e0d08ae385ba37a58",
                 "0a347821a18fa11d9de34e47917319d3"),
    "CAL_MD": ("e51e3dd304ee1021ec3e871e1ff73490",
                 "79bd53c4326fe5a9c842d83f14ac6133"),
    "CAL_NOV_JSON": ("1e5806b56d08df02c024317ac904f0b6",
                 "5d46c897330e2ea2a9f4726b511cbdbd"),
    "CAL_SVG": ("ca5d9c9ad96676de05ed9b56038a677b",
                 "3739b3319074f74eda604114c96d580f"),
    "CAL_TASKS_HTML": ("a5534cf4d67f45b35e63a2b6cc604d08",
                 "0c31c6b51b35c8cc2b9e21c3377d6e94"),
    "CAL_TASKS_JSON": ("8d0f4ebe7c44dc2319b31d1eb59deec6",
                 "07ef98efc39085c3c204d5d62ad440e8"),
    "CAL_TASKS_MD": ("25ffc36645ed8efd4a12a356541fee81",
                 "bada4689eafc6c7743eeeead0ddb946a"),
    "CAL_TASKS_SUN_SVG": ("7368130416538fbfaeb8fd89a08c34b0",
                 "9775fb81d4089c1c7d44acde05560ade"),
    "CAL_TASKS_SVG": ("4b4abe6b411462dcb000d5c2a0826339",
                 "858a317756e64595a5e14a25491fe3f4"),
    "DIAGRAM_BLOCK_1": ("7dcf73705ca6a35cb27250836e83865a",
                 "e9e73dbc91a2f5e4fa995899d49c1ba3"),
    "DIAGRAM_BLOCK_10": ("3c2fe31a9aebb61c29bbe5c22b4d8d49",
                 "cd800eb70db696298995c52556e1db87"),
    "DIAGRAM_BLOCK_11": ("fa6f8275fb41070e9b29933abaecc19b",
                 "2775df058feffa6ee29603080d810e2a"),
    "DIAGRAM_BLOCK_12": ("b8fd4cf315fbded99235aeb0c8c9c80c",
                 "df4beb4248844fdbc0a6e12526a30ad3"),
    "DIAGRAM_BLOCK_2": ("ef1b8b6a57bc55b8d19af7655debb569",
                 "d731ac8f55e555cb794e45f50bd2bf98"),
    "DIAGRAM_BLOCK_3": ("c738086776eb3670c02248d53d38c043",
                 "9cf86c51acb8e01d3255076d2502b2b1"),
    "DIAGRAM_BLOCK_4": ("685f126492d7fd0380e89d75c2a9edd4",
                 "ebf008dd438e9fb1b96c55afb50abd25"),
    "DIAGRAM_BLOCK_5": ("63d9889d56b1e12814fe3b06dc62fd91",
                 "595f00bde485a4442098d8f7c2815770"),
    "DIAGRAM_BLOCK_6": ("e419501637e4da45fa22b743f0259a09",
                 "c47710ce8458131d6d3ca41d1bf5cc4a"),
    "DIAGRAM_BLOCK_7": ("41418ea63388cefe0fdec0631e6006e6",
                 "f026bb86e51b95423cf02491c2b109a0"),
    "DIAGRAM_BLOCK_8": ("20adc038daca0a7480c98e1c19441b0c",
                 "71542b27ded5ca601523c1d8172ed666"),
    "DIAGRAM_BLOCK_9": ("d3b845bb9611e5171444cf263f71ed37",
                 "b9cbbbfeb3427cfa64d57eb530a22704"),
    "GIT_BLOCK_040_REFUSAL": ("78154795efa84fe3e69a3b919aebcb57",
                 "9e8a4b7dbe6e1c0769f2c84238a6e653"),
    "GIT_HTML_040": ("4ea2c6b36f62ce59f9f830a510aa909d",
                 "2589a3ba75a82294565621d7c5472103"),
    "GRAPH": ("cf5b5a9e527d3ed29b9865b056e0336b",
                 "ddccfc38039680a4e375227a45f69cf1"),
    "HTML_d_html": ("539f2dfbd25247eb4797191cfce2be7b",
                 "0877ff66f22f3e2926ccf6897c9e9c46"),
    "SITE_D_d_html": ("539f2dfbd25247eb4797191cfce2be7b",
                 "0877ff66f22f3e2926ccf6897c9e9c46"),
    "SITE_D_g_html": ("4ea2c6b36f62ce59f9f830a510aa909d",
                 "2589a3ba75a82294565621d7c5472103"),
    "SITE_D_p_html": ("bd4a90d4e57b4018cb8d9461d705a0e8",
                 "bde0ed05b8843492c6eec7967073165d"),
    "SITE_D_q_html": ("f73c6945d4a02c7693eb6f218a0c684f",
                 "3605e2d6eaf47b13831bee06c71529cd"),
    "SITE_D_r_html": ("6a01c2c8e99cdbefa72c34a2cc5c027a",
                 "7d7bf5ceb207a59ce0aa1f94b212f586"),
    "SITE_D_sitemap_html": ("2d1eaad4d9a5ba3c458779faec101fd1",
                 "1a9d1a1127481870f70009cb74d4c4c9"),
    # the dates index carries the year grids now (0.43.0); the month
    # pages and the other files keep the previous bytes
    "SITE_MANIFEST": ("94d8a6fee7b63886f1bac6cd36fd7aa988c37e86e7",
                 "00660f45aec3d29b83d046"),
    "SITE_d_html": ("48b054392bdd2a8557dcbb5b8e229356",
                 "cf952e9fafc48b6c639f092de1cf511d"),
    "SITE_dates_2026-11_html": ("50b482dfacd3a28874d0f4fa217340f4",
                 "bf9a69b0deb461f2c49172704f22497a"),
    "SITE_dates_2026-12_html": ("438622e6912487e91a732bbc2ec91011",
                 "f601b7d281fb0d3ebdfac908910dfc44"),
    "SITE_dates_index_html": ("2cb88e12ce34c75163bcfda3e3c5985f",
                 "fd1754d096e507a6e89ba68929b1cf82"),
    "SITE_g_html": ("4ea2c6b36f62ce59f9f830a510aa909d",
                 "2589a3ba75a82294565621d7c5472103"),
    "SITE_p_html": ("bd4a90d4e57b4018cb8d9461d705a0e8",
                 "bde0ed05b8843492c6eec7967073165d"),
    "SITE_q_html": ("05449106d0e4ab9c1461662a75488c01",
                 "d7c2bddd187610fe40230214b79e7b01"),
    "SITE_r_html": ("24962accd8847f6037af0d307a4a3208",
                 "f4b9e63b7f5efe30a8495aaea80255bb"),
    "SITE_sitemap_html": ("8f77cd5e98f91fbe3204abc95195a7ec",
                 "0497a678a0675ebe37877ef956ad7473"),
    "TASKS_DUE_JSON": ("2121175830e76f33a40683ca21cf7e6a",
                 "df3fefeacc2fbac21bd2ace260eee917"),
    "TASKS_JSON": ("e911ed5f9abe2b3fb62520c6cc77bcec",
                 "802bda7cdbebe3eb3fb2ad3b4fd37fee"),
    "TASKS_TEXT": ("86914d8032d2fc7101630e5af7fde3b4",
                 "9ecf79506bf33d3e0e5d82e3bd586489"),
}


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


def sha(data):
    return hashlib.sha256(data).hexdigest()


def numbers(svg, attribute):
    """The float values of one attribute of the SVG elements."""
    return [float(value) for value in
            re.findall(r'%s="(-?[0-9.]+)"' % attribute, svg)]


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files):
        root = Path(tempfile.mkdtemp(prefix="nt042-"))
        return make_vault(root, files)


class T42_01_TheDesignValues(TempVaultTest):
    """The design values of the release notes walk (`g.md`)."""

    def setUp(self):
        self.result = render_mermaid(DESIGN_CODE)

    def test_the_counts(self):
        r = self.result
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["notices"], [])
        self.assertEqual(r["commits"], 5)
        self.assertEqual(r["branches"], 2)
        self.assertEqual(r["merges"], 1)
        self.assertEqual(r["tags"], 1)

    def test_the_svg_rides_the_drawing(self):
        self.assertEqual(self.result["svg"][:5], "<svg ")
        self.assertNotIn("<script", self.result["svg"])
        self.assertNotIn('id="', self.result["svg"])

    def test_the_lanes_ride_the_creation_order(self):
        svg = self.result["svg"]
        # the develop lane rides under the main lane
        cys = set(numbers(svg, "cy"))
        self.assertEqual(cys, {36.0, 92.0})
        self.assertTrue(all(cy > 36.0 for cy in cys if cy != 36.0))
        self.assertIn('y1="36.0"', svg)
        self.assertIn('y1="92.0"', svg)

    def test_the_columns_rise_and_stay_even(self):
        svg = self.result["svg"]
        xs = sorted(set(numbers(svg, "cx")))
        self.assertEqual(len(xs), 5)
        gaps = {b - a for a, b in zip(xs, xs[1:])}
        self.assertEqual(gaps, {72.0})

    def test_the_merge_rides_the_double_circle(self):
        svg = self.result["svg"]
        self.assertEqual(svg.count('class="git-commit"'), 5)
        self.assertEqual(svg.count('class="git-commit-inner"'), 1)
        self.assertEqual(numbers(svg, "cx").count(320.0), 2)
        # the inner ring of the merge commit
        self.assertIn('class="git-commit-inner" cx="320.0" cy="36.0" '
                      'r="%s"' % ("%.1f" % GIT_COMMIT_INNER_R), svg)

    def test_the_tag_rides_over_and_the_id_under(self):
        svg = self.result["svg"]
        # the v0.1 chip rides over the second develop circle (cx 248)
        self.assertIn('class="git-tag" x="228.0" y="64.0" width="40.0"',
                      svg)
        self.assertIn('>v0.1</text>', svg)
        self.assertLess(64.0 + 18.0, 92.0 - GIT_COMMIT_R)
        # the 初期 id rides under the first circle (cy 36)
        self.assertIn('>初期</text>', svg)
        self.assertIn('x="104.0" y="61.0"', svg)
        self.assertGreater(61.0, 36.0 + GIT_COMMIT_R)

    def test_the_branch_colors_ride_the_creation_order(self):
        svg = self.result["svg"]
        self.assertIn('class="git-label" x="8.0" y="24.0" width="48.0" '
                      'height="24.0" rx="6.0" fill="none" '
                      'stroke="#0072B2"/>', svg)
        self.assertIn('class="git-label" x="8.0" y="80.0" width="72.0" '
                      'height="24.0" rx="6.0" fill="none" '
                      'stroke="#E69F00"/>', svg)
        self.assertIn('class="git-lane" x1="104.0" y1="36.0" x2="392.0" '
                      'y2="36.0" stroke="#0072B2"/>', svg)
        self.assertIn('class="git-lane" x1="176.0" y1="92.0" x2="248.0" '
                      'y2="92.0" stroke="#E69F00"/>', svg)

    def test_the_curves_join_the_fork_and_the_merge(self):
        svg = self.result["svg"]
        links = re.findall(r'<path class="git-link" d="([^"]+)" '
                           r'fill="none" stroke="([^"]+)"/>', svg)
        self.assertEqual(len(links), 2)
        # the fork curve rides the develop color, the merge curve too
        self.assertEqual([color for _d, color in links],
                         ["#E69F00", "#E69F00"])

    def test_the_aria_word_follows_the_language(self):
        self.assertIn('aria-label="Git の履歴図"', self.result["svg"])
        en = render_mermaid(DESIGN_CODE, lang="en")["svg"]
        self.assertIn('aria-label="Git history diagram"', en)

    def test_the_same_input_rides_the_same_bytes(self):
        self.assertEqual(render_mermaid(DESIGN_CODE),
                         render_mermaid(DESIGN_CODE))

    def test_the_full_width_texts_stay_inside(self):
        svg = render_mermaid('gitGraph\n  commit id: "初期"\n'
                             '  branch 機能\n  checkout 機能\n  commit\n'
                             '  commit tag: "終点"\n')["svg"]
        width = float(re.search(r'viewBox="0\.0 0\.0 ([0-9.]+)', svg)
                      .group(1))
        for name in ("cx", "x1", "x2"):
            values = numbers(svg, name)
            self.assertTrue(all(0.0 <= value <= width for value in values),
                            (name, values, width))


class T42_02_TheCommandWalk(TempVaultTest):
    """The closed command forms and the counts they carry."""

    def test_the_counts_of_the_shapes(self):
        r = render_mermaid("gitGraph\n  commit\n  branch dev\n  commit\n"
                           "  checkout main\n  merge dev\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual((r["commits"], r["branches"], r["merges"],
                          r["tags"]), (3, 2, 1, 0))

    def test_the_branch_creates_and_moves(self):
        r = render_mermaid("gitGraph\n  commit\n  branch dev\n  commit\n"
                           "  checkout main\n  commit\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["commits"], 3)
        self.assertEqual(r["branches"], 2)
        svg = r["svg"]
        # the fork curve joins the main commit with the first dev commit
        self.assertEqual(svg.count('class="git-link"'), 1)
        # the main lane carries the first and the last commit
        self.assertIn('class="git-lane" x1="80.0"', svg)

    def test_the_switch_moves_the_same_way(self):
        r = render_mermaid("gitGraph\n  commit\n  branch dev\n  switch main\n"
                           "  commit\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["branches"], 2)
        self.assertEqual(r["commits"], 2)
        # the two main commits join on the main lane
        svg = r["svg"]
        self.assertEqual(svg.count('class="git-lane"'), 1)
        self.assertIn('class="git-lane" x1="80.0" y1="36.0" x2="152.0"',
                      svg)

    def test_the_short_commit_form_rides_the_id(self):
        r = render_mermaid('gitGraph\n  commit "はじめ"\n')
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["commits"], 1)
        self.assertIn(">はじめ</text>", r["svg"])

    def test_the_attributes_ride_any_order(self):
        r = render_mermaid('gitGraph\n  commit tag: "t" id: "i" '
                           'type: REVERSE\n')
        self.assertEqual(r["errors"], [])
        self.assertEqual((r["commits"], r["tags"]), (1, 1))
        svg = r["svg"]
        self.assertEqual(svg.count('class="git-reverse"'), 2)
        self.assertIn(">i</text>", svg)
        self.assertIn(">t</text>", svg)

    def test_the_merge_takes_the_attributes(self):
        r = render_mermaid('gitGraph\n  commit\n  branch dev\n  commit\n'
                           '  checkout main\n  merge dev id: "m" '
                           'type: HIGHLIGHT tag: "v1"\n')
        self.assertEqual(r["errors"], [])
        self.assertEqual((r["commits"], r["merges"], r["tags"]), (3, 1, 1))
        svg = r["svg"]
        self.assertEqual(svg.count('class="git-highlight"'), 1)
        self.assertEqual(svg.count('class="git-commit-inner"'), 1)
        self.assertIn(">m</text>", svg)
        self.assertIn(">v1</text>", svg)

    def test_the_lane_line_joins_the_first_and_the_last_commit(self):
        r = render_mermaid("gitGraph\n  commit\n  commit\n  commit\n")
        svg = r["svg"]
        self.assertEqual(svg.count('class="git-lane"'), 1)
        self.assertIn('class="git-lane" x1="80.0" y1="36.0" x2="224.0" '
                      'y2="36.0" stroke="#0072B2"/>', svg)

    def test_the_branch_without_commits_rides_no_lane_line(self):
        r = render_mermaid("gitGraph\n  commit\n  branch dev\n"
                           "  checkout main\n")
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["branches"], 2)
        self.assertEqual(r["svg"].count('class="git-lane"'), 0)

    def test_the_ninth_branch_rides_the_gray(self):
        code = "gitGraph\n"
        for index in range(9):
            code += "  branch b%d\n  checkout b%d\n  commit\n" % (index,
                                                                  index)
            code += "  checkout main\n"
        r = render_mermaid(code)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["branches"], 10)
        self.assertIn('stroke="#999999"', r["svg"])


class T42_03_TheKindShapes(unittest.TestCase):
    """The shapes carry the kinds without the color alone."""

    def test_the_normal_rides_the_circle(self):
        svg = render_mermaid("gitGraph\n  commit\n")["svg"]
        self.assertEqual(svg.count('class="git-commit"'), 1)
        self.assertEqual(svg.count('class="git-reverse"'), 0)
        self.assertEqual(svg.count('class="git-highlight"'), 0)

    def test_the_reverse_rides_the_cross(self):
        svg = render_mermaid("gitGraph\n  commit type: REVERSE\n")["svg"]
        self.assertEqual(svg.count('class="git-commit"'), 1)
        self.assertEqual(svg.count('class="git-reverse"'), 2)

    def test_the_highlight_rides_the_square(self):
        svg = render_mermaid("gitGraph\n  commit type: HIGHLIGHT\n")["svg"]
        self.assertEqual(svg.count('class="git-highlight"'), 1)
        self.assertEqual(svg.count('class="git-commit"'), 0)

    def test_the_merge_rides_the_double_circle(self):
        r = render_mermaid("gitGraph\n  commit\n  branch dev\n  commit\n"
                           "  checkout main\n  merge dev\n")
        svg = r["svg"]
        self.assertEqual(svg.count('class="git-commit-inner"'), 1)
        self.assertEqual(svg.count('class="git-commit"'), 3)

    def test_the_commit_types_are_a_closed_set(self):
        self.assertEqual(GIT_COMMIT_TYPES,
                         ("NORMAL", "REVERSE", "HIGHLIGHT"))


class T42_04_TheClosedWords(TempVaultTest):
    """The error and notice words, the exit codes and the report."""

    def test_the_word_lists(self):
        self.assertEqual(
            GIT_ERROR_WORDS,
            ("git_none", "bad_command", "bad_commit", "unknown_branch",
             "duplicate_branch", "merge_self", "too_large"))
        self.assertEqual(GIT_NOTICE_WORDS, ("unsupported_syntax",))
        self.assertEqual(GIT_UNSUPPORTED_HEADS,
                         ("cherry-pick", "accTitle", "accDescr", "options"))
        self.assertNotIn("gitGraph", MERMAID_DIAGRAM_TYPE_WORDS)

    def test_the_errors_stop_the_render(self):
        for code, word, line in (
                ("gitGraph\n", "git_none", 1),
                ("gitGraph\ncheckout x\n", "unknown_branch", 2),
                ("gitGraph\nswitch x\n", "unknown_branch", 2),
                ("gitGraph\nbranch a\nbranch a\n", "duplicate_branch", 3),
                ("gitGraph\ncommit\nmerge main\n", "merge_self", 3),
                ("gitGraph\nmerge gone\n", "unknown_branch", 2),
                ("gitGraph\ncommit type: FOO\n", "bad_commit", 2),
                ("gitGraph\ncommit id: bare\n", "bad_commit", 2),
                ("gitGraph\ncommit id: \"open\n", "bad_commit", 2),
                ("gitGraph\ncommit extra: \"x\"\n", "bad_commit", 2),
                ("gitGraph\nfoo\n", "bad_command", 2),
                ("gitGraph\nbranch\n", "bad_command", 2),
                ("gitGraph\nmerge\n", "bad_command", 2),
                ("zenuml\nA\n", "unsupported_diagram_type", 1),
                ("hello world\n", "missing_header", 1)):
            r = render_mermaid(code)
            self.assertEqual(r["svg"], None, code)
            self.assertEqual(r["errors"], [{"word": word, "line": line}],
                             code)

    def test_the_notices_keep_the_rest(self):
        for code, lines, commits in (
                ('gitGraph\n  cherry-pick id:"x"\n  commit id: "a"\n',
                 [(2, "unsupported_syntax")], 1),
                ("gitGraph LR:\n  commit id: \"a\"\n",
                 [(1, "unsupported_syntax")], 1),
                ("gitGraph\n  %%{init: {\"theme\": \"dark\"}}%%\n"
                 "  commit\n", [(2, "unsupported_syntax")], 1),
                ("gitGraph\n  options\n  commit\n  accTitle: x\n",
                 [(2, "unsupported_syntax"), (4, "unsupported_syntax")], 1)):
            r = render_mermaid(code)
            self.assertEqual(r["errors"], [], code)
            self.assertEqual([(n["line"], n["kind"])
                              for n in r["notices"]], lines, code)
            self.assertEqual(r["commits"], commits, code)
            self.assertTrue(r["svg"], code)

    def test_the_limits(self):
        plain = "gitGraph\n" + "  commit\n" * GIT_LIMIT_COMMITS
        self.assertEqual(render_mermaid(plain)["errors"], [])
        over = "gitGraph\n" + "  commit\n" * (GIT_LIMIT_COMMITS + 1)
        r = render_mermaid(over)
        self.assertEqual(r["errors"],
                         [{"word": "too_large",
                           "line": GIT_LIMIT_COMMITS + 2}])
        branches = "gitGraph\n  commit\n"
        for index in range(GIT_LIMIT_BRANCHES - 1):
            branches += "  branch b%d\n  checkout main\n" % index
        self.assertEqual(render_mermaid(branches)["errors"], [])
        branches += "  branch one-more\n"
        r = render_mermaid(branches)
        self.assertEqual(r["errors"][0]["word"], "too_large")
        ok = 'gitGraph\n  commit id: "%s"\n' % ("a" * GIT_LIMIT_TEXT)
        self.assertEqual(render_mermaid(ok)["errors"], [])
        over = 'gitGraph\n  commit id: "%s"\n' % ("a" * (GIT_LIMIT_TEXT + 1))
        self.assertEqual(render_mermaid(over)["errors"][0]["word"],
                         "too_large")

    def test_the_command_exit_codes(self):
        root = self.make_vault({
            "g.md": DESIGN_NOTE,
            "n.md": "# N\n\n```mermaid\ngitGraph\n  cherry-pick id:\"x\"\n"
                    "  commit id: \"a\"\n```\n",
            "e.md": "# E\n\n```mermaid\ngitGraph\n  checkout x\n```\n",
        })
        code, out = run_cli(["diagram", str(root / "g.md"), "--block", "1",
                             "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["commits"], 5)
        self.assertEqual(data["branches"], 2)
        self.assertEqual(data["merges"], 1)
        self.assertEqual(data["tags"], 1)
        self.assertEqual((data["notices"], data["errors"], data["ok"]),
                         (0, 0, True))
        code, out = run_cli(["diagram", str(root / "n.md"), "--block", "1"])
        self.assertEqual(code, 1)
        self.assertIn(b"notice unsupported_syntax line 2", out)
        self.assertTrue(out.startswith(b"<svg"))
        code, out = run_cli(["diagram", str(root / "e.md"), "--block", "1"])
        self.assertEqual(code, 2)
        self.assertEqual(out, b"error unknown_branch line 2\n")
        code, out = run_cli(["diagram", str(root / "e.md"), "--block", "1",
                             "--json"])
        self.assertEqual(code, 2)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["errors"], 1)
        self.assertEqual(data["ok"], False)


class T42_05_ThePrivacyAndDeterminism(unittest.TestCase):
    """The same input rides the same bytes and the counts carry no
    branch name, id or tag text."""

    def test_the_same_cli_input_rides_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "v"
            root.mkdir()
            (root / "g.md").write_bytes(DESIGN_NOTE.encode("utf-8"))
            first = run_cli(["diagram", str(root / "g.md"), "--block", "1"])
            second = run_cli(["diagram", str(root / "g.md"), "--block", "1"])
            self.assertEqual(first, second)

    def test_the_counts_carry_no_text(self):
        r = render_mermaid(DESIGN_CODE)
        report = {k: v for k, v in r.items() if k != "svg"}
        body = json.dumps(report, ensure_ascii=False)
        for word in ("develop", "初期", "v0.1"):
            self.assertNotIn(word, body)
        # the svg alone carries the drawing texts
        self.assertIn(">develop<", r["svg"])
        self.assertIn(">初期<", r["svg"])
        self.assertIn(">v0.1<", r["svg"])


class T42_06_TheIntegration(TempVaultTest):
    """The diagnose check, the exports and the book validation."""

    def test_the_diagnose_findings(self):
        root = self.make_vault({
            "g.md": "# G\n\n```mermaid\ngitGraph\n  checkout x\n```\n",
        })
        data = sieve_notes.diagnose_vault(str(root), checks=("mermaid",))
        kinds = [f for f in data["findings"]
                 if f["kind"] == "mermaid_syntax_error"]
        self.assertEqual(len(kinds), 1)
        self.assertEqual(kinds[0]["name"], "unknown_branch")
        self.assertEqual(kinds[0]["line"], 5)
        self.assertEqual(data["counts"]["mermaid_syntax_error"], 1)

    def test_the_exports_draw_the_figure(self):
        root = self.make_vault({"g.md": DESIGN_NOTE})
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "html"
            data = export_html(str(root), "g.md", str(out), diagrams=True)
            self.assertEqual(data.get("error"), None)
            page = (out / "g.html").read_bytes()
            self.assertEqual(page.count(b"<figure class=\"diagram\">"), 1)
            self.assertIn(b'class="git-commit"', page)
            self.assertIn(b'aria-label="Git \xe3\x81\xae'
                          b'\xe5\xb1\xa5\xe6\xad\xb4\xe5\x9b\xb3"', page)

    def test_the_export_keeps_the_plain_form_on_errors(self):
        root = self.make_vault({
            "e.md": "# E\n\n```mermaid\ngitGraph\n  checkout x\n```\n",
        })
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "html"
            data = export_html(str(root), "e.md", str(out), diagrams=True)
            self.assertEqual(data.get("error"), None)
            page = (out / "e.html").read_bytes()
            self.assertNotIn(b"<figure", page)
            self.assertIn(b'language-mermaid', page)

    def test_the_site_carries_the_figure(self):
        root = self.make_vault({"g.md": DESIGN_NOTE})
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "site"
            data = export_vault(str(root), str(out), diagrams=True)
            self.assertEqual(data.get("error"), None)
            page = (out / "g.html").read_bytes()
            self.assertIn(b'class="git-commit"', page)

    def test_the_book_passes_the_validation(self):
        root = self.make_vault({"g.md": DESIGN_NOTE, "d.md": DIAGRAM_NOTE})
        with tempfile.TemporaryDirectory() as td:
            book = Path(td) / "b.epub"
            data = export_epub(str(root), str(book), diagrams=True)
            self.assertEqual(data.get("error"), None)
            try:
                from epubcheck import EpubCheck
            except ImportError:
                self.skipTest("epubcheck not installed")
            check = EpubCheck(str(book))
            self.assertTrue(check.valid, check.messages)

    def test_the_git_fence_draws_where_the_refusal_was(self):
        # the same fence the previous release refused; the sha256 of
        # the plain code page and of the refusal text ride the
        # constants, and the drawing replaces both
        root = self.make_vault({"g.md": DESIGN_NOTE})
        code, out = run_cli(["diagram", str(root / "g.md"), "--block", "1"])
        self.assertEqual(code, 0)
        self.assertNotEqual(sha(out),
                            "".join(CONSTANTS["GIT_BLOCK_040_REFUSAL"]))
        self.assertTrue(out.startswith(b"<svg"))
        with tempfile.TemporaryDirectory() as td:
            code, out = run_cli(["export-site", str(root), td,
                                 "--diagrams", "--json"])
            self.assertEqual(code, 0)
            page = (Path(td) / "g.html").read_bytes()
            self.assertNotEqual(sha(page),
                                "".join(CONSTANTS["SITE_D_g_html"]))
            self.assertIn(b'class="git-commit"', page)


class T42_07_ThePreviousBytes(TempVaultTest):
    """Every output without the new words keeps the previous bytes."""

    def make_full_vault(self):
        return self.make_vault({
            "d.md": DIAGRAM_NOTE, "g.md": DESIGN_NOTE,
            "p.md": P_MD, "q.md": Q_MD, "r.md": R_MD,
        })

    def test_the_diagram_blocks(self):
        root = self.make_full_vault()
        for block in range(1, 13):
            code, out = run_cli(["diagram", str(root / "d.md"), "--block",
                                 str(block)])
            # the mind map block rides the unsupported shape notice
            self.assertIn(code, (0, 1), block)
            self.assertEqual(sha(out), "".join(CONSTANTS
                                               ["DIAGRAM_BLOCK_%d" % block]),
                             block)

    def test_the_graph(self):
        root = self.make_full_vault()
        code, out = run_cli(["graph", str(root)])
        self.assertEqual(code, 0)
        self.assertEqual(sha(out), "".join(CONSTANTS["GRAPH"]))

    def test_the_calendar(self):
        root = self.make_full_vault()
        plans = [("CAL_SVG", ["--format", "svg"]),
                 ("CAL_MD", ["--format", "md"]),
                 ("CAL_HTML", ["--format", "html"]),
                 ("CAL_JSON", ["--format", "json"]),
                 ("CAL_TASKS_SVG", ["--format", "svg", "--tasks"]),
                 ("CAL_TASKS_MD", ["--format", "md", "--tasks"]),
                 ("CAL_TASKS_HTML", ["--format", "html", "--tasks"]),
                 ("CAL_TASKS_JSON", ["--format", "json", "--tasks"]),
                 ("CAL_TASKS_SUN_SVG", ["--format", "svg", "--tasks",
                                        "--week-start", "sun"]),
                 ("CAL_NOV_JSON", ["--format", "json", "--month", "2026-11"])]
        for name, extra in plans:
            code, out = run_cli(["calendar", str(root), "--month", "2026-12",
                                 *extra])
            self.assertEqual(code, 0, name)
            self.assertEqual(sha(out), "".join(CONSTANTS[name]), name)

    def test_the_tasks(self):
        root = self.make_full_vault()
        for name, args in (("TASKS_JSON", ["--json"]),
                           ("TASKS_TEXT", []),
                           ("TASKS_DUE_JSON", ["--due-month", "2026-12",
                                               "--json"])):
            code, out = run_cli(["tasks", str(root), *args])
            self.assertEqual(code, 0, name)
            self.assertEqual(sha(out), "".join(CONSTANTS[name]), name)

    def test_the_site(self):
        root = self.make_full_vault()
        out = Path(tempfile.mkdtemp(prefix="nt042-site-"))
        code, out_bytes = run_cli(["export-site", str(root), str(out),
                                   "--date-pages", "--calendar",
                                   "--calendar-tasks", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out_bytes.decode("utf-8"))
        self.assertEqual(data["manifest_sha256"],
                         "".join(CONSTANTS["SITE_MANIFEST"]))
        for rel, name in (
                ("d.html", "SITE_d_html"), ("g.html", "SITE_g_html"),
                ("p.html", "SITE_p_html"), ("q.html", "SITE_q_html"),
                ("r.html", "SITE_r_html"), ("sitemap.html",
                                            "SITE_sitemap_html"),
                ("dates/2026-11.html", "SITE_dates_2026-11_html"),
                ("dates/2026-12.html", "SITE_dates_2026-12_html"),
                ("dates/index.html", "SITE_dates_index_html")):
            got = sha((out / rel).read_bytes())
            self.assertEqual(got, "".join(CONSTANTS[name]), name)

    def test_the_html_diagrams(self):
        root = self.make_full_vault()
        with tempfile.TemporaryDirectory() as td:
            code, out = run_cli(["export-html", str(root), "d.md", "--out",
                                 td, "--diagrams"])
            self.assertEqual(code, 0)
            got = sha((Path(td) / "d.html").read_bytes())
            self.assertEqual(got, "".join(CONSTANTS["HTML_d_html"]))
            site_out = Path(td) / "site"
            code, out = run_cli(["export-site", str(root), str(site_out),
                                 "--diagrams", "--json"])
            self.assertEqual(code, 0)
            for rel, name in (
                    ("d.html", "SITE_D_d_html"),
                    ("p.html", "SITE_D_p_html"),
                    ("q.html", "SITE_D_q_html"),
                    ("r.html", "SITE_D_r_html"),
                    ("sitemap.html", "SITE_D_sitemap_html")):
                self.assertEqual(
                    sha((site_out / rel).read_bytes()),
                    "".join(CONSTANTS[name]), name)


if __name__ == "__main__":
    unittest.main()
