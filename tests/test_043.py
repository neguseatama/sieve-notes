"""Tests for Sieve Notes 0.44.0: the yearly calendar of the dated
notes. The `calendar` command gains `--year YYYY` (1900 through 2999,
exclusive with `--month`): the dated notes of one year draw as one grid
in svg, md and json (the columns are the weeks, the rows are the seven
weekdays, the days outside the year stay empty), and every day carries
one circle whose size carries the note count (the small dot for an
empty day, the radius 3 to 6 circles of the one blue for the counted
days — the size carries the count, never the shade). `export-site
--date-pages --calendar` lays the same grid per year above the month
list of the dates index, and the circle of every counted day links at
that day's heading of its month page. Every output that does not take
the new words keeps the bytes of the previous release (the sha256
constants below).

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - No test reads the clock or the calendar.
"""
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import sieve_notes
from sieve_notes import (
    CALENDAR_ERROR_WORDS,
    CALENDAR_MONTH_NAMES,
    CALENDAR_WEEK_STARTS,
    CALENDAR_YEAR_ARIA_WORDS,
    CALENDAR_YEAR_COUNT_COLOR,
    CALENDAR_YEAR_EMPTY_R,
    CALENDAR_YEAR_FORMATS,
    CALENDAR_YEAR_LEVELS,
    CALENDAR_YEAR_MAX,
    CALENDAR_YEAR_MIN,
    CALENDAR_YEAR_RAIL_ROWS,
    calendar_month,
    calendar_year,
    export_epub,
    export_html,
    export_vault,
    render_mermaid,
    tasks_vault,
)

# the 4-note vault the design values ride (a, b share 2026-12-03; c is
# 2026-11-30; d carries no date)
VAULT_A = "---\ndate: 2026-12-03\n---\n\n# A\n\n本文A\n"
VAULT_B = "---\ndate: 2026-12-03\n---\n\n# B\n\n本文B\n"
VAULT_C = "---\ndate: 2026-11-30\n---\n\n# C\n\n本文C\n"
VAULT_D = "# D\n\n日付なし\n"

# the same notes with one due task each (the byte-identity vault rides
# these forms: the task text rides no output)
VAULT_A_TASK = ("---\ndate: 2026-12-03\n---\n\n# A\n\n本文A\n"
                "- [ ] 設計 📅 2026-12-30\n")
VAULT_C_TASK = ("---\ndate: 2026-11-30\n---\n\n# C\n\n本文C\n"
                "- [x] 提出 📅 2026-12-30\n")
VAULT_NOTE_N = (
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
)

# the fences of the byte-identity manifest (the twelve closed subsets)
DIAGRAM_CODES = {
    "flow": "flowchart LR\nA --> B\n",
    "class": "classDiagram\nA <|-- B\n",
    "sequence": "sequenceDiagram\nA->>B: やあ\nB-->>A: やあ\n",
    "state": "stateDiagram-v2\n[*] --> s1\n",
    "er": "erDiagram\nA ||--o{ B : has\n",
    "journey": "journey\ntitle 旅\nsection 朝\n起きる: 3: 私\n",
    "quadrant": "quadrantChart\ntitle 配置\nx-axis 低 --> 高\n"
                "y-axis 下 --> 上\nquadrant-1 拡大\nquadrant-4 改善\n"
                "案A: [0.3, 0.6]\n案B: [0.8, 0.2]\n",
    "gantt": "gantt\ntitle 予定\nsection 期\n作業1 :a1, 2026-01-01, 30d\n",
    "mindmap": "mindmap\n根\n  子\n    孫\n",
    "pie": "pie title 割合\n\"A\" : 3\n\"B\" : 2\n",
    "timeline": "timeline\ntitle 歴\n2026 : 事A\n2027 : 事B\n",
    "git": "gitGraph\ncommit id: \"初期\"\nbranch develop\n"
           "checkout develop\ncommit\ncheckout main\nmerge develop\n",
}

# the sha256 of the same outputs drawn by the previous release (the
# two dates indexes with --calendar ride the year grids now, so they
# ride the new-value tests below instead of this manifest)
SITE_PLAIN_042 = {
    "a.html": ("33e01f76a3931ff512cd5607b13a3702b313d08af8ea7b15c7f0d"
               "efae88a04f1"),
    "b.html": ("2374c99c1b15c60f65f8c84f19231674813c01e5c7f86bdb0169"
               "41bae1aaa62c"),
    "c.html": ("58e13422e157c25c05b0c42e7a7f0bf3a42a52b79da0086985ac"
               "78ea52703004"),
    "d.html": ("0908353bd852ecb51891dee3fec7b80d374921ebf0bc8e99c48a"
               "8d66edbda8c1"),
    "n.html": ("f46b8a33985e42eec1dbf063d79fc7353bd9b841754c6b67a744"
               "ac71420406c3"),
    "sitemap.html": ("68d8048f7a9051f70f0f75b62e7b8fbb889075e1cbdeb40"
                     "f8428ab6413485741"),
}
SITE_DP_042 = {
    "a.html": ("8e417855c73952885b374e31f2ff811695086a4213a51dd2c64c"
               "e042df1d6759"),
    "b.html": ("a6abe18d3587d947d98b98134b9e624efc475980634ec689f405"
               "34d6341e53ae"),
    "c.html": ("5a24a8dcbf36a3c95806cfba47c80965919d8123cdb5681a452c"
               "c4365c9eeda2"),
    "d.html": ("0908353bd852ecb51891dee3fec7b80d374921ebf0bc8e99c48a"
               "8d66edbda8c1"),
    "n.html": ("f46b8a33985e42eec1dbf063d79fc7353bd9b841754c6b67a744"
               "ac71420406c3"),
    "dates/2026-11.html": ("5be4f05937615ed8549c6e1be2f896df0952d6c3"
                           "2e4cf47ef7b739f794a6a380"),
    "dates/2026-12.html": ("f3ef441e45c14b476ce8cf353e69a5c4438076f8"
                           "d2b807ce221c2c7c33cb9f3f"),
    "dates/index.html": ("4d44bbb9a13339c48cf1f409e63dd47c30376ce9a0"
                         "9e846b4682b49da19e3a0f"),
    "sitemap.html": ("ec6021278ad5c7d93a9716e917bc957625e1b11da6f982"
                     "8e4d703a81423df987"),
}
SITE_DPC_FILES_042 = {
    "dates/2026-11.html": ("9638083b583e99ad4e591f2db24eb059e60cc6f5"
                           "77599529283d24c452ad175c"),
    "dates/2026-12.html": ("b7e5469ec97df15ea1a5f631c248b778b0b6947d"
                           "060a2caed26ebee11ca68219"),
}
SITE_DPCT_FILES_042 = {
    "dates/2026-12.html": ("be75dc02a8bc5526b4163380abd43d3ab1dc124b"
                           "f41c5796232a576d2f860b63"),
    "dates/2026-11.html": ("9638083b583e99ad4e591f2db24eb059e60cc6f5"
                           "77599529283d24c452ad175c"),
}
CAL_MONTH_042 = {
    "svg": ("ba56c2843c4905646cac13ae4fcc110ac445ad834314b43d6745c72"
            "06c178523"),
    "md": ("f08c6a0fdcf066ab3be6f850fd6a37399ebc76c352ff736936f32845"
           "fbd85391"),
    "html": ("6ddaa2350f9cfc0ffef3b4512777500243c847a04c247d74dff41b"
             "87f030e15f"),
    "json": ("4116767658c8189c249d43d34a50d03f953da2b77ed8fff24d3a54"
             "8e36befd71"),
    "sun_svg": ("406e3228c0aed2cb344b27d0e353a07fbfd3f19bbb34063b320"
                "a09e6edc405b3"),
    "tasks_json": ("c1918557ecfdc5e98a5d57b68c657b28d6a35a0b55fab3d1"
                   "60fca9691938aaf4"),
    "tasks_md": ("856c4d560a7c7c533e2268e82beaa1e01b5d56096eb2e7f185"
                 "6c37db3d5c0704"),
    "tasks_svg": ("8d3ddb71ffbb9a175a168b29d551630fe5c2cb265556ce907"
                  "c0982bdc72646e3"),
    "tasks_html": ("ef03f73ed08725534b174ce1cf7ef37cc2b32b1bb1649016"
                   "9a077ea566be4f00"),
    "lang_en_md": ("c6e5e44ad863981827a60e820b5121d1700e98717af5768c"
                   "ec1af0dce640c754"),
    "nov_svg": ("8e9c9566f50defd4431444bc26535bfe708b7efaab8384de2f4"
                "951455002fb87"),
}
DIAGRAM_042 = {
    "flow": ("70404699ff39b032d694cd182a4232cb0eb893f67f5f4525367809"
             "45294b232f"),
    "class": ("d0ea81be3fe1518d20be143b7a299fa1c644d3a77164cb5c4cfbc"
              "5ba08505df6"),
    "sequence": ("c0a62d1f00a8be12349d4e92fa9c87efa993412e6499b03f0b"
                 "5f4f1e0a889ee7"),
    "state": ("d4d8293126346eef64ebdbdd79bf21d8363789559214ce6539459"
              "b213c342782"),
    "er": ("5f06b6b39e7a5421282a6cadcfa27866a00c694915435ae4969e78dd"
           "591bc5e2"),
    "journey": ("9016e1c54da6382ad86c2e8874c35412bf1e4943cf742b8ad9"
                "9ea5e559a5bdb7"),
    "quadrant": ("085df418445598e195fe352ddd274fb99b5f61503a86067888"
                 "2423e7bab7eb27"),
    "gantt": ("fdc19ffcc5310c82a141cd7d566f871bd01392a64a2e2949e941"
              "83217a2ac384"),
    "mindmap": ("de30492d3528ef4042528ef77d8a4d0ab13f1de8f2c1e2a9504"
                "b69d0a668b498"),
    "pie": ("56c91a9186e862046d7b95425e5cbbd969b99e57133c1ca57fc033c"
            "f91491d6c"),
    "timeline": ("91690c1fc83d1bc9e7d48b7355af000e963efe9bc44ded5f9e"
                 "fc44f65a89f509"),
    "git": ("68a6a0437807e617c811cccaa6b7a63f05023d61d11eb8445eab0f7"
            "b5c134a9e"),
}
OTHER_042 = {
    "tasks_due_json": ("d279f2c5050e6c006fe95df21a232133bea7c792cca0"
                       "2beb392ebebdcef0909d"),
    "index_json": ("53dd54459aabb05c4786de9ca8d6d36b5743b5d26260e238"
                   "493cc873959592f8"),
    "diagnose_json": ("b6eed998d3003888db7672223c64278aca4d7ecbbbce5"
                      "61a372102e9f6ee79c5"),
    "graph_json": ("64958673cb558b67d993e2f54e972a25046e64ad8ea8a82f"
                   "49830c811cd5f6b3"),
    "tags_json": ("2c7efd26df1e3b54968c37190d334ea01ccd7455c29a1818f"
                  "1fed0d968696ac9"),
    "find_json": ("b4f7c94b22884640d089c259d5f0b5d845d9ade0afdab7212"
                  "f9d1c2a7b8d798e"),
    "block_tree_json": ("746b35bc39c9050f13bbffbc8c21c6e26725051952f"
                        "71bd8d02c3d6a48eb3704"),
    "plan_json": ("876cf86d66306a93f5fead87f5894677797648616e2072e0e"
                  "770a27c3599e883"),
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


def _canonical(data):
    """The stable json text of one result object (the same form the
    manifest constants ride)."""
    return json.dumps(data, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files):
        root = Path(tempfile.mkdtemp(prefix="nt043-"))
        return make_vault(root, files)

    def dated_vault(self):
        return self.make_vault({"a.md": VAULT_A, "b.md": VAULT_B,
                                "c.md": VAULT_C, "d.md": VAULT_D})

    def full_vault(self):
        return self.make_vault({
            "a.md": VAULT_A_TASK, "b.md": VAULT_B,
            "c.md": VAULT_C_TASK, "d.md": VAULT_D,
            "n.md": VAULT_NOTE_N,
        })


def _sha(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


class YearCountsTest(TempVaultTest):
    """The json values of the year counts."""

    def test_the_year_counts(self):
        root = self.dated_vault()
        data = calendar_year(str(root), 2026, fmt="json")
        self.assertIsNone(data.get("error"))
        self.assertEqual(data["year"], 2026)
        self.assertEqual(data["week_start"], "mon")
        self.assertEqual(data["weeks"], 53)
        self.assertEqual(data["total"], 3)
        self.assertEqual(data["days"], [
            {"date": "2026-11-30", "count": 1},
            {"date": "2026-12-03", "count": 2}])
        zero = [(m["month"], m["total"], m["days"])
                for m in data["months"] if m["total"] == 0]
        self.assertEqual(len(zero), 10)
        self.assertEqual([(m["month"], m["total"], m["days"])
                          for m in data["months"] if m["total"]],
                         [(11, 1, 1), (12, 2, 1)])
        self.assertEqual([m["month"] for m in data["months"]],
                         list(range(1, 13)))

    def test_the_json_text_rides_the_exact_bytes(self):
        root = self.dated_vault()
        data = calendar_year(str(root), 2026, fmt="json")
        months = [{"month": m, "total": 0, "days": 0}
                  for m in range(1, 13)]
        months[10] = {"month": 11, "total": 1, "days": 1}
        months[11] = {"month": 12, "total": 2, "days": 1}
        self.assertEqual(
            data["output_text"],
            sieve_notes._dump_json({
                "year": 2026,
                "week_start": "mon",
                "weeks": 53,
                "months": months,
                "days": [{"date": "2026-11-30", "count": 1},
                         {"date": "2026-12-03", "count": 2}],
                "total": 3,
            }).decode("utf-8"))

    def test_the_weeks_of_the_neighbor_years(self):
        root = self.dated_vault()
        for year, weeks in ((2024, 53), (2025, 53), (2026, 53)):
            data = calendar_year(str(root), year, fmt="json")
            self.assertIsNone(data.get("error"), year)
            self.assertEqual(data["weeks"], weeks, year)
        data = calendar_year(str(root), 2026, week_start="sun",
                             fmt="json")
        self.assertEqual(data["weeks"], 53)
        self.assertEqual(data["week_start"], "sun")

    def test_the_empty_year_draws(self):
        root = self.dated_vault()
        data = calendar_year(str(root), 2030, fmt="json")
        self.assertIsNone(data.get("error"))
        self.assertEqual(data["total"], 0)
        self.assertEqual(data["days"], [])
        self.assertEqual(data["year"], 2030)
        code, out = run_cli(["calendar", str(root), "--year", "2030"])
        self.assertEqual(code, 0)
        self.assertTrue(out.decode("utf-8").startswith("<svg"))

    def test_the_leap_year_carries_the_leap_day(self):
        root = self.make_vault({
            "a.md": "---\ndate: 2028-02-29\n---\n\n# A\n",
            "b.md": "---\ndate: 2027-02-28\n---\n\n# B\n"})
        data = calendar_year(str(root), 2028, fmt="json")
        self.assertEqual(data["days"],
                         [{"date": "2028-02-29", "count": 1}])
        data = calendar_year(str(root), 2027, fmt="json")
        self.assertEqual(data["days"],
                         [{"date": "2027-02-28", "count": 1}])

    def test_the_out_file_rides_alone(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt043-") as tmp:
            target = Path(tmp) / "year.json"
            data = calendar_year(str(root), 2026, fmt="json",
                                 out_path=str(target))
            self.assertEqual(data["path"], str(target))
            self.assertEqual(target.read_bytes(),
                             data["output_text"].encode("utf-8"))


class YearSvgTest(TempVaultTest):
    """The svg shapes of the year grid."""

    def test_the_levels_ride_the_radii(self):
        root = self.dated_vault()
        svg = calendar_year(str(root), 2026)["output_text"]
        counted = [line for line in svg.split("\n")
                   if 'class="calendar-year-count"' in line]
        self.assertEqual(len(counted), 2)
        # the days ride the ascending date order: November 30 (one
        # note) first, December 3 (two notes) second
        self.assertIn('r="3.0"', counted[0], counted[0])
        self.assertIn('r="4.0"', counted[1], counted[1])
        self.assertTrue(any('r="1.0"' in line
                            for line in svg.split("\n")
                            if 'class="calendar-year-dot"' in line))
        self.assertEqual(svg.count("<circle"), 365)
        self.assertEqual(svg.count('class="calendar-year-dot"'), 363)
        self.assertEqual(svg.count('fill="#0072B2"'), 2)
        # the 363 dots plus the 16 texts (the year, the twelve months,
        # the three rail names) ride currentColor
        self.assertEqual(svg.count('fill="currentColor"'), 379)

    def test_the_days_outside_the_year_stay_empty(self):
        root = self.dated_vault()
        svg = calendar_year(str(root), 2026)["output_text"]
        # the first circle of the Monday grid is January 1 (Thursday,
        # the row 3 of the first column); the three cells above it stay
        # empty
        circles = [line for line in svg.split("\n")
                   if line.startswith("<circle")]
        self.assertEqual(circles[0],
                         '<circle class="calendar-year-dot" cx="40.0" '
                         'cy="98.0" r="1.0" fill="currentColor"/>')
        # the grid draws 365 days, so the six outside cells (three at
        # the head, three at the tail) ride no circle
        self.assertEqual(len(circles), 365)
        sun = calendar_year(str(root), 2026, week_start="sun")[
            "output_text"]
        sun_circles = [line for line in sun.split("\n")
                       if line.startswith("<circle")]
        self.assertEqual(len(sun_circles), 365)
        self.assertEqual(
            sun_circles[0],
            '<circle class="calendar-year-dot" cx="40.0" '
            'cy="114.0" r="1.0" fill="currentColor"/>')

    def test_the_names_ride_the_rails(self):
        root = self.dated_vault()
        svg = calendar_year(str(root), 2026)["output_text"]

        def names(text):
            return [line.split(">")[-2].split("<")[0]
                    for line in text.split("\n")
                    if 'class="calendar-year-weekday"' in line]

        self.assertEqual(svg.count('class="calendar-year-month"'), 12)
        for name in CALENDAR_MONTH_NAMES["ja"]:
            self.assertIn(">%s</text>" % name, svg, name)
        self.assertEqual(names(svg), ["月", "水", "金"])
        sun = calendar_year(str(root), 2026, week_start="sun")[
            "output_text"]
        self.assertEqual(names(sun), ["日", "火", "木", "土"])
        en = calendar_year(str(root), 2026, lang="en")["output_text"]
        for name in CALENDAR_MONTH_NAMES["en"]:
            self.assertIn(">%s</text>" % name, en, name)
        self.assertIn('aria-label="Yearly calendar 2026"', en)
        self.assertIn('aria-label="年間カレンダー 2026"', svg)

    def test_the_grid_stays_deterministic_and_nameless(self):
        root = self.dated_vault()
        first = calendar_year(str(root), 2026)["output_text"]
        again = calendar_year(str(root), 2026)["output_text"]
        self.assertEqual(first, again)
        self.assertNotEqual(
            first, calendar_year(str(root), 2026, week_start="sun")[
                "output_text"])
        for word in ("a.md", "b.md", "c.md", "d.md", "本文"):
            self.assertNotIn(word, first, word)
        self.assertNotIn("<script", first)
        self.assertNotIn("<title>", first)
        self.assertIn('class="calendar-year-title"', first)
        self.assertIn("<text class=\"calendar-year-title\" x=\"444.0\"",
                      first)


class YearMdTest(TempVaultTest):
    """The md table of the year counts."""

    def test_the_month_table_and_the_total_row(self):
        root = self.dated_vault()
        md = calendar_year(str(root), 2026, fmt="md")["output_text"]
        lines = md.split("\n")
        self.assertEqual(lines[-1], "")
        self.assertEqual(lines[0],
                         "| 月 | ノート数 | 日付のある日の数 |")
        self.assertEqual(lines[1], "| --- | --- | --- |")
        self.assertEqual(lines[12], "| 2026-11 | 1 | 1 |")
        self.assertEqual(lines[13], "| 2026-12 | 2 | 1 |")
        self.assertEqual(lines[14], "| 合計 | 3 | 2 |")
        for month in range(1, 13):
            self.assertIn("| 2026-%02d | " % month, md, month)

    def test_the_english_words_ride_the_lang(self):
        root = self.dated_vault()
        md = calendar_year(str(root), 2026, fmt="md", lang="en")[
            "output_text"]
        self.assertTrue(md.startswith("| Month | Notes | "
                                      "Days with notes |"))
        self.assertIn("| Total | 3 | 2 |", md)
        again = calendar_year(str(root), 2026, fmt="md", lang="en")[
            "output_text"]
        self.assertEqual(md, again)


class YearRefusalsTest(TempVaultTest):
    """The refusals of the year grid (exit code 2, nothing written)."""

    def test_the_api_refusals(self):
        root = self.dated_vault()
        self.assertEqual(
            calendar_year(str(root), 2026, fmt="html")["error"],
            "invalid_option")
        for year in (1899, 3000, 26, 9999):
            self.assertEqual(calendar_year(str(root), year)["error"],
                             "bad_year", year)
        self.assertEqual(
            calendar_year(str(root / "missing"), 2026)["error"],
            "input_not_found")
        self.assertEqual(
            calendar_year(str(root / "a.md"), 2026)["error"],
            "not_a_directory")
        self.assertEqual(
            calendar_year(str(root), 2026, week_start="wed")["error"],
            "invalid_option")
        self.assertEqual(
            calendar_year(str(root), 2026, lang="fr")["error"],
            "invalid_option")

    def test_the_cli_refusals(self):
        root = self.dated_vault()
        for args, word in (
                (["calendar", str(root)], "invalid_option"),
                (["calendar", str(root), "--year", "2026", "--month",
                  "2026-12"], "invalid_option"),
                (["calendar", str(root), "--year", "2026", "--format",
                  "html"], "invalid_option"),
                (["calendar", str(root), "--year", "2026", "--tasks"],
                 "invalid_option"),
                (["calendar", str(root), "--year", "26"], "bad_year"),
                (["calendar", str(root), "--year", "3000"],
                 "bad_year"),
                (["calendar", str(root), "--year", "abc"],
                 "bad_year"),
                (["calendar", str(root), "--year", ""],
                 "invalid_option")):
            code, out = run_cli(args)
            self.assertEqual(code, 2, args)
            self.assertEqual(out, b"sieve-notes: error: %s\n"
                             % word.encode("utf-8"), args)

    def test_the_refusals_write_nothing(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt043-") as tmp:
            target = Path(tmp) / "year.svg"
            code, out = run_cli(["calendar", str(root), "--year", "abc",
                                 "-o", str(target)])
            self.assertEqual(code, 2)
            self.assertFalse(target.exists())
            code, out = run_cli(["calendar", str(root), "--year", "2026",
                                 "-o", str(target)])
            self.assertEqual(code, 0)
            self.assertTrue(target.exists())
            again = Path(tmp) / "again.svg"
            code, out = run_cli(["calendar", str(root), "--year", "2026",
                                 "-o", str(target)])
            self.assertEqual(code, 2)
            self.assertEqual(out, b"sieve-notes: error: output_exists\n")
            code, out = run_cli(["calendar", str(root), "--year", "2026",
                                 "-o", str(again)])
            self.assertEqual(code, 0)
            self.assertEqual(target.read_bytes(), again.read_bytes())


class ExportYearGridTest(TempVaultTest):
    """The year grids of the dates index."""

    def test_the_index_carries_the_year_grid(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt043-") as tmp:
            out = Path(tmp) / "site"
            ev = export_vault(str(root), str(out), date_pages=True,
                              calendar=True)
            self.assertIsNone(ev.get("error"))
            index = (out / "dates" / "index.html").read_bytes()
            text = index.decode("utf-8")
            self.assertIn("<h2>2026</h2>", text)
            self.assertEqual(text.count("<h2>"), 1)
            # the grid rides above the month list
            self.assertLess(text.index("<h2>2026</h2>"),
                            text.index("<ul>"))
            self.assertIn('href="2026-12.html#d-03"', text)
            self.assertIn('href="2026-11.html#d-30"', text)
            segment = text.split("<h2>2026</h2>")[1].split("<ul>")[0]
            self.assertEqual(
                segment.count('<a class="calendar-link"'), 2)
            self.assertEqual(segment.count("<circle"), 365)
            # the circles of the zero days ride no link
            linked = segment.count("</a>")
            self.assertEqual(linked, 2)
            self.assertIn('<li><a href="2026-11.html">2026-11</a> (1)'
                          '</li>', text)
            self.assertIn('<li><a href="2026-12.html">2026-12</a> (2)'
                          '</li>', text)
            for word in ("a.md", "本文"):
                self.assertNotIn(word, text, word)

    def test_the_years_ride_the_newest_first(self):
        root = self.make_vault({
            "old.md": "---\ndate: 2024-05-05\n---\n\n# O\n",
            "new.md": "---\ndate: 2026-01-02\n---\n\n# N\n",
            "mid.md": "---\ndate: 2025-07-07\n---\n\n# M\n"})
        with tempfile.TemporaryDirectory(prefix="nt043-") as tmp:
            out = Path(tmp) / "site"
            ev = export_vault(str(root), str(out), date_pages=True,
                              calendar=True)
            self.assertIsNone(ev.get("error"))
            text = (out / "dates" / "index.html").read_text(
                encoding="utf-8")
            self.assertEqual([line for line in text.split("\n")
                              if line.startswith("<h2>")],
                             ["<h2>2026</h2>", "<h2>2025</h2>",
                              "<h2>2024</h2>"])
            self.assertEqual(text.count('class="calendar-link"'), 3)
            self.assertIn('href="2026-01.html#d-02"', text)
            self.assertIn('href="2025-07.html#d-07"', text)
            self.assertIn('href="2024-05.html#d-05"', text)

    def test_the_month_pages_keep_the_previous_bytes(self):
        root = self.full_vault()
        with tempfile.TemporaryDirectory(prefix="nt043-") as tmp:
            out = Path(tmp) / "dpc"
            ev = export_vault(str(root), str(out), date_pages=True,
                              calendar=True)
            self.assertIsNone(ev.get("error"))
            for rel, sha in SITE_DPC_FILES_042.items():
                self.assertEqual(_sha((out / rel).read_bytes()), sha,
                                 rel)
            out = Path(tmp) / "dpct"
            ev = export_vault(str(root), str(out), date_pages=True,
                              calendar=True, calendar_tasks=True)
            self.assertIsNone(ev.get("error"))
            for rel, sha in SITE_DPCT_FILES_042.items():
                self.assertEqual(_sha((out / rel).read_bytes()), sha,
                                 rel)
            # the flagless index keeps the previous bytes too
            out = Path(tmp) / "dp"
            ev = export_vault(str(root), str(out), date_pages=True)
            self.assertIsNone(ev.get("error"))
            self.assertEqual(
                _sha((out / "dates" / "index.html").read_bytes()),
                SITE_DP_042["dates/index.html"])

    def test_the_alone_flag_stays_refused(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt043-") as tmp:
            out = Path(tmp) / "site"
            ev = export_vault(str(root), str(out), calendar=True)
            self.assertEqual(ev.get("error"), "invalid_option")


class VocabularyTest(unittest.TestCase):
    """The closed word lists ride the module and the vocabulary page."""

    def test_the_year_word_lists_stay_closed(self):
        self.assertEqual(CALENDAR_YEAR_FORMATS, ("svg", "md", "json"))
        self.assertEqual(CALENDAR_ERROR_WORDS,
                         ("bad_month", "bad_year", "input_not_found",
                          "not_a_directory", "output_exists",
                          "invalid_option"))
        self.assertEqual(CALENDAR_YEAR_LEVELS,
                         ((1, 3), (2, 4), (4, 5), (7, 6)))
        self.assertEqual(CALENDAR_YEAR_EMPTY_R, 1.0)
        self.assertEqual(CALENDAR_YEAR_COUNT_COLOR, "#0072B2")
        self.assertEqual(CALENDAR_YEAR_MIN, 1900)
        self.assertEqual(CALENDAR_YEAR_MAX, 2999)
        self.assertEqual(CALENDAR_YEAR_ARIA_WORDS,
                         {"ja": "年間カレンダー",
                          "en": "Yearly calendar"})
        self.assertEqual(CALENDAR_MONTH_NAMES["ja"],
                         ("1月", "2月", "3月", "4月", "5月", "6月",
                          "7月", "8月", "9月", "10月", "11月", "12月"))
        self.assertEqual(CALENDAR_MONTH_NAMES["en"],
                         ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"))
        self.assertEqual(CALENDAR_YEAR_RAIL_ROWS,
                         {"mon": (0, 2, 4), "sun": (0, 2, 4, 6)})
        self.assertEqual(CALENDAR_WEEK_STARTS, ("mon", "sun"))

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
        for word in CALENDAR_ERROR_WORDS:
            self.assertIn("`%s`" % word, page, word)
        for word in CALENDAR_YEAR_FORMATS:
            self.assertIn("`%s`" % word, page, word)
        self.assertIn("`CALENDAR_YEAR_LEVELS`", page)
        self.assertIn("`CALENDAR_YEAR_FORMATS`", page)
        self.assertIn("`calendar-year-count`", page)
        self.assertIn("`calendar-year-dot`", page)


class ByteIdentityTest(TempVaultTest):
    """The outputs without the new words keep the previous bytes."""

    def _digest_vault(self, root):
        import sieve_notes as sn
        from sieve_notes import (
            block_tree, diagnose_vault, find_vault, graph_vault,
            index_vault, plan_vault, tags_vault,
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
            data = calendar_month(str(root), "2026-12", **kw)
            got["cal_month_" + name] = _sha(data["output_text"])
        data = calendar_month(str(root), "2026-11")
        got["cal_month_nov_svg"] = _sha(data["output_text"])
        got["tasks_due_json"] = _sha(_canonical(
            tasks_vault(str(root), due_month="2026-12")))
        got["index_json"] = _sha(_canonical(index_vault(str(root))))
        got["diagnose_json"] = _sha(_canonical(
            diagnose_vault(str(root))))
        got["graph_json"] = _sha(_canonical(graph_vault(str(root))))
        got["tags_json"] = _sha(_canonical(tags_vault(str(root))))
        got["find_json"] = _sha(_canonical(
            find_vault(str(root), predicates=())))
        got["block_tree_json"] = _sha(_canonical(
            block_tree((root / "n.md").read_text(encoding="utf-8"))))
        got["plan_json"] = _sha(_canonical(plan_vault(str(root))))
        for key, code in DIAGRAM_CODES.items():
            got["diagram_" + key] = _sha(render_mermaid(code)["svg"])
        return got

    def test_the_commands_keep_the_bytes(self):
        root = self.full_vault()
        got = self._digest_vault(root)
        expected = {}
        for key, sha in CAL_MONTH_042.items():
            expected["cal_month_" + key] = sha
        for key, sha in DIAGRAM_042.items():
            expected["diagram_" + key] = sha
        expected.update(OTHER_042)
        for key, sha in expected.items():
            self.assertEqual(got[key], sha, key)

    def test_the_exports_keep_the_bytes(self):
        root = self.full_vault()
        with tempfile.TemporaryDirectory(prefix="nt043-") as tmp:
            out = Path(tmp)
            got = {}
            # the epub title rides the vault folder's own name, so the
            # byte rule runs on the fixed name vault
            named = Path(tmp) / "vault"
            named.mkdir()
            make_vault(named, {"a.md": VAULT_A_TASK, "b.md": VAULT_B,
                               "c.md": VAULT_C_TASK, "d.md": VAULT_D,
                               "n.md": VAULT_NOTE_N})
            export_html(str(named), "a.md", str(out / "single"))
            got["export_html"] = _sha(
                (out / "single" / "a.html").read_bytes())
            self.assertEqual(got["export_html"],
                             ("33e01f76a3931ff512cd5607b13a3702b313d08"
                              "af8ea7b15c7f0defae88a04f1"))
            export_epub(str(named), str(out / "book.epub"))
            got["export_epub"] = _sha(
                (out / "book.epub").read_bytes())
            self.assertEqual(got["export_epub"],
                             ("2a8458fbc509ca59b2b001c3516fe57e99d29903d"
                              "a433847b3344a03e17812db"))
            for name, kw in (("plain", {}), ("dp", {"date_pages": True}),
                             ("dpc", {"date_pages": True,
                                      "calendar": True}),
                             ("dpct", {"date_pages": True,
                                       "calendar": True,
                                       "calendar_tasks": True})):
                site = out / name
                ev = export_vault(str(root), str(site), **kw)
                self.assertIsNone(ev.get("error"), name)
                for p in sorted(site.rglob("*")):
                    if p.is_file():
                        rel = p.relative_to(site).as_posix()
                        got["site_" + name + "/" + rel] = _sha(
                            p.read_bytes())
            # the plain and the date-pages site keep every byte
            for rel, sha in SITE_PLAIN_042.items():
                self.assertEqual(got["site_plain/" + rel], sha, rel)
            for rel, sha in SITE_DP_042.items():
                self.assertEqual(got["site_dp/" + rel], sha, rel)
            # the calendar sites keep every byte but the dates index,
            # which carries the year grids now (the index bytes ride
            # the shape tests above); the note pages and the sitemap
            # equal the date-pages values (the month pages carry the
            # calendar grid, so they ride their own constants)
            for name, files in (("dpc", SITE_DPC_FILES_042),
                                ("dpct", SITE_DPCT_FILES_042)):
                prefix = "site_" + name + "/"
                for rel, sha in files.items():
                    self.assertEqual(got[prefix + rel], sha, rel)
                for rel, sha in SITE_DP_042.items():
                    if rel.startswith("dates/"):
                        continue
                    self.assertEqual(got[prefix + rel], sha, rel)
                self.assertIn(prefix + "dates/index.html", got)
                self.assertNotEqual(
                    got[prefix + "dates/index.html"],
                    SITE_DP_042["dates/index.html"])


if __name__ == "__main__":
    unittest.main()
