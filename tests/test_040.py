"""Tests for Sieve Notes 0.40.0: the monthly calendar of the dated
notes. The `calendar` command counts the dated notes of one month (the
same date rule the date pages use: the frontmatter `date`, else a
`YYYY-MM-DD` file name) and draws the seven-column month grid as svg,
md, html or json; the count of a day rides the output and the note
names ride nothing. `export-site --calendar` (with `--date-pages`)
embeds the same grid at the head of every month page, the day cells
link at the one note's page or at the day heading of the list, and the
day headings carry the `d-DD` anchors. The quadrant charts draw without
the axis lines. Every output that does not take the new words keeps the
bytes of the previous release (the sha256 constants below).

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
    CALENDAR_FORMATS,
    CALENDAR_LANGS,
    CALENDAR_WEEK_STARTS,
    calendar_month,
    export_epub,
    export_html,
    export_vault,
    render_mermaid,
)

# the 4-note vault the values ride (a, b share 2026-12-03; c is
# 2026-11-30; d carries no date)
VAULT_A = "---\ndate: 2026-12-03\n---\n\n# A\n\n本文A\n"
VAULT_B = "---\ndate: 2026-12-03\n---\n\n# B\n\n本文B\n"
VAULT_C = "---\ndate: 2026-11-30\n---\n\n# C\n\n本文C\n"
VAULT_D = "# D\n\n日付なし\n"

# the sha256 of the same outputs drawn by the previous release
PLAIN_MANIFEST_039 = ("c4336d423408daa3107de29657d1667844d30e90be3e"
                      "4912308f8078ad896186")
DATE_TAG_MANIFEST_039 = ("c4f3af74875c4e8314d1d36741ac7a0ebb8883cddd96f"
                         "1429aa51a833f290a0b")
DATE_TAG_FILES_039 = {
    "a.html": "04bb7eba9053a191084780cf5cccdfad46884bfdacf63fb1a9eb7fec8"
              "d60ca8a",
    "b.html": "a6abe18d3587d947d98b98134b9e624efc475980634ec689f40534d6"
              "341e53ae",
    "c.html": "27657277785e25ae9593d76579468d8bdb9eca6fb476fec996f2da6"
              "7590f6e2f",
    "d.html": "0908353bd852ecb51891dee3fec7b80d374921ebf0bc8e99c48a8d6"
              "6edbda8c1",
    "dates/2026-11.html": ("5be4f05937615ed8549c6e1be2f896df0952d6c32e"
                           "4cf47ef7b739f794a6a380"),
    "dates/2026-12.html": ("f3ef441e45c14b476ce8cf353e69a5c4438076f8d2"
                           "b807ce221c2c7c33cb9f3f"),
    "dates/index.html": ("4d44bbb9a13339c48cf1f409e63dd47c30376ce9a09e"
                         "846b4682b49da19e3a0f"),
    "sitemap.html": ("2f0adb33d7ab9dce16b76bb2d0d00640c5f13d47e83ea2b6"
                     "40a7a7e27771aa38"),
    "tags/index.html": ("aa66962d7be0127ac56ed179072b974649f1edeed4e61"
                        "6fab55dc5f9c212db8a"),
}
EPUB_039 = ("f116cadf08a49f3da9bb591c1f40f5c0d017eb3fd1f764a99f828fad"
            "36939761")  # the book of the fixed --title Notes
GRAPH_039 = ("264506d6c2df48335506a8a7cee31cc4c4e53b22df67908e3b8de326"
             "ef8d6335")
MERMAID_039 = {
    "flow": ("70404699ff39b032d694cd182a4232cb0eb893f67f5f452536780945"
             "294b232f"),
    "class": ("d0ea81be3fe1518d20be143b7a299fa1c644d3a77164cb5c4cfbc5b"
              "a08505df6"),
    "sequence": ("c0a62d1f00a8be12349d4e92fa9c87efa993412e6499b03f0b5f"
                 "4f1e0a889ee7"),
    "mindmap": ("de30492d3528ef4042528ef77d8a4d0ab13f1de8f2c1e2a9504b6"
                "9d0a668b498"),
    "timeline": ("91690c1fc83d1bc9e7d48b7355af000e963efe9bc44ded5f9efc"
                 "44f65a89f509"),
    "journey": ("177ca941ba5acbf5f2c60ffec4f33da6b5ae3f9a0e388663d3b8d"
                "f7e4ed4c1bd"),
    "quadrant": ("085df418445598e195fe352ddd274fb99b5f61503a8606788824"
                 "23e7bab7eb27"),
}
MERMAID_CODES = {
    "flow": "flowchart LR\nA --> B\n",
    "class": "classDiagram\nA <|-- B\n",
    "sequence": "sequenceDiagram\nA->>B: やあ\nB-->>A: やあ\n",
    "mindmap": "mindmap\n根\n  子\n    孫\n",
    "timeline": "timeline\ntitle 歴\n2026 : 事A\n2027 : 事B\n",
    "journey": "journey\ntitle 旅\nsection 朝\n起きる: 3: 私\n"
               "section 昼\n食べる: 5: 私\n",
    "quadrant": "quadrantChart\ntitle 配置\nx-axis 低 --> 高\n"
                "y-axis 下 --> 上\nquadrant-1 拡大\nquadrant-4 改善\n"
                "案A: [0.3, 0.6]\n案B: [0.8, 0.2]\n",
}
QUADRANT_AXIS_SVG_039 = ("911705ea8e284fb9d0f1aa147cf7f9323548152177df"
                         "2d5d36fb5427466e86ec")
QUADRANT_AXIS_CODE = "quadrantChart\nx-axis 低\ny-axis 下\n案: [0.3, 0.6]\n"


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


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files):
        root = Path(tempfile.mkdtemp(prefix="nt040-"))
        return make_vault(root, files)

    def dated_vault(self):
        return self.make_vault({"a.md": VAULT_A, "b.md": VAULT_B,
                                "c.md": VAULT_C, "d.md": VAULT_D})


def _sha(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


class CalendarCountsTest(TempVaultTest):
    """The json values of the month counts."""

    def test_the_december_counts(self):
        root = self.dated_vault()
        cal = calendar_month(str(root), "2026-12", fmt="json")
        self.assertIsNone(cal.get("error"))
        self.assertEqual(cal["month"], "2026-12")
        self.assertEqual(cal["week_start"], "mon")
        self.assertEqual(cal["days"], [{"day": 3, "count": 2}])
        self.assertEqual(cal["total"], 2)
        self.assertEqual(cal["weeks"], 5)

    def test_the_sun_weeks_of_december(self):
        root = self.dated_vault()
        cal = calendar_month(str(root), "2026-12", week_start="sun",
                             fmt="json")
        self.assertEqual(cal["days"], [{"day": 3, "count": 2}])
        self.assertEqual(cal["weeks"], 5)
        self.assertEqual(cal["week_start"], "sun")

    def test_the_november_counts(self):
        root = self.dated_vault()
        cal = calendar_month(str(root), "2026-11", fmt="json")
        self.assertEqual(cal["days"], [{"day": 30, "count": 1}])
        self.assertEqual(cal["total"], 1)
        self.assertEqual(cal["weeks"], 6)
        cal = calendar_month(str(root), "2026-11", week_start="sun",
                             fmt="json")
        self.assertEqual(cal["weeks"], 5)
        self.assertEqual(cal["days"], [{"day": 30, "count": 1}])

    def test_the_empty_month_draws(self):
        root = self.dated_vault()
        cal = calendar_month(str(root), "2026-10", fmt="json")
        self.assertEqual(cal["days"], [])
        self.assertEqual(cal["total"], 0)
        self.assertEqual(cal["weeks"], 5)
        self.assertEqual(cal["exit_code"], 0)
        svg = calendar_month(str(root), "2026-10", fmt="svg")
        self.assertIsNone(svg.get("error"))
        self.assertEqual(svg["output_text"].count("calendar-cell"), 31)
        self.assertIn("calendar-day", svg["output_text"])

    def test_the_cli_json_form(self):
        root = self.dated_vault()
        code, out = run_cli(["calendar", str(root), "--month", "2026-12",
                             "--format", "json"])
        self.assertEqual(code, 0)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(sorted(data.keys()),
                         ["days", "month", "total", "week_start", "weeks"])
        self.assertEqual(data["days"], [{"count": 2, "day": 3}])
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["weeks"], 5)
        self.assertEqual(data["week_start"], "mon")
        self.assertEqual(data["month"], "2026-12")
        # the day items carry the count and the day alone; the note
        # names ride nowhere
        self.assertNotIn("a.md", out.decode("utf-8"))

    def test_the_content_rides_the_stdout(self):
        root = self.dated_vault()
        code, out = run_cli(["calendar", str(root), "--month", "2026-12",
                             "--format", "svg"])
        self.assertEqual(code, 0)
        self.assertTrue(out.decode("utf-8").startswith("<svg"))


class CalendarGridTest(TempVaultTest):
    """The grid shapes of the svg and the md."""

    def test_the_mon_first_row_starts_at_tuesday(self):
        root = self.dated_vault()
        svg = calendar_month(str(root), "2026-12", fmt="svg")["output_text"]
        # 2026-12-01 is a Tuesday: the Monday cell stays out of the
        # first row and the day 1 rides the second column (text x = 53.0)
        self.assertIn('<text class="calendar-day" x="53.0" y="82.0" '
                      'text-anchor="start" fill="currentColor" '
                      'font-size="12">1</text>', svg)
        self.assertNotIn('x="13.0" y="82.0"', svg)
        self.assertIn('aria-label="月間カレンダー 2026-12"', svg)

    def test_the_sun_first_row_starts_at_tuesday_too(self):
        root = self.dated_vault()
        svg = calendar_month(str(root), "2026-12", week_start="sun",
                             fmt="svg")["output_text"]
        # the Sunday and the Monday cells stay out; the day 1 rides the
        # third column (text x = 93.0)
        self.assertIn('<text class="calendar-day" x="93.0" y="82.0" '
                      'text-anchor="start" fill="currentColor" '
                      'font-size="12">1</text>', svg)
        self.assertNotIn('x="13.0" y="82.0"', svg)
        self.assertNotIn('x="53.0" y="82.0"', svg)
        self.assertIn(">日</text>", svg)
        self.assertIn(">月</text>", svg)

    def test_the_day_of_two_notes_carries_the_dots_and_the_count(self):
        root = self.dated_vault()
        svg = calendar_month(str(root), "2026-12", fmt="svg")["output_text"]
        # the day 3 cell: two dots of the one blue and the count 2 at
        # the bottom right; the border stays thin
        self.assertEqual(svg.count('class="calendar-dot"'), 2)
        self.assertEqual(svg.count('fill="#0072B2"'), 2)
        self.assertIn('<text class="calendar-count" x="164.0" y="104.0" '
                      'text-anchor="end" fill="currentColor" '
                      'font-size="10">2</text>', svg)
        self.assertNotIn('stroke-width="2"', svg)

    def test_the_day_of_one_note_carries_the_thick_border(self):
        root = self.dated_vault()
        svg = calendar_month(str(root), "2026-11", fmt="svg")["output_text"]
        # the day 30 cell rides the thick border and the count 1; the
        # other 29 days stay thin
        self.assertEqual(svg.count('stroke-width="2"'), 1)
        self.assertIn('<text class="calendar-count" x="44.0" y="304.0" '
                      'text-anchor="end" fill="currentColor" '
                      'font-size="10">1</text>', svg)
        self.assertNotIn("calendar-dot", svg)

    def test_the_md_table_rows(self):
        root = self.dated_vault()
        md = calendar_month(str(root), "2026-12", fmt="md")["output_text"]
        lines = md.split("\n")
        self.assertEqual(lines[0],
                         "| 月 | 火 | 水 | 木 | 金 | 土 | 日 |")
        self.assertEqual(lines[1],
                         "| --- | --- | --- | --- | --- | --- | --- |")
        self.assertEqual(lines[2],
                         "|  | 1 | 2 | 3 (2) | 4 | 5 | 6 |")
        self.assertEqual(len([ln for ln in lines if ln.startswith("|")]),
                         7)
        sun = calendar_month(str(root), "2026-12", week_start="sun",
                             fmt="md")["output_text"]
        self.assertTrue(sun.startswith("| 日 | 月 | 火 | 水 | 木 | 金 | "
                                       "土 |"))
        self.assertIn("|  |  | 1 | 2 | 3 (2) | 4 | 5 |", sun)

    def test_the_en_weekday_names(self):
        root = self.dated_vault()
        svg = calendar_month(str(root), "2026-12", lang="en",
                             fmt="svg")["output_text"]
        self.assertIn(">Mon</text>", svg)
        self.assertIn(">Sun</text>", svg)
        self.assertNotIn(">月</text>", svg)
        auto = calendar_month(str(root), "2026-12", lang="auto",
                              fmt="md")["output_text"]
        self.assertTrue(auto.startswith("| 月 | 火 |"))
        en = calendar_month(str(root), "2026-12", lang="en",
                            fmt="md")["output_text"]
        self.assertTrue(en.startswith("| Mon | Tue |"))

    def test_the_twice_run_is_byte_identical(self):
        root = self.dated_vault()
        for args in (
                ("svg", {}), ("md", {}), ("html", {}), ("json", {}),
                ("svg", {"week_start": "sun"}), ("md", {"lang": "en"}),
                ("html", {"week_start": "sun"}), ("json", {"lang": "en"})):
            fmt, opts = args
            first = calendar_month(str(root), "2026-12", fmt=fmt,
                                   **opts)["output_text"]
            second = calendar_month(str(root), "2026-12", fmt=fmt,
                                    **opts)["output_text"]
            self.assertEqual(first, second, (fmt, opts))
        # the cli forms agree with the library forms
        code, out = run_cli(["calendar", str(root), "--month", "2026-12",
                             "--format", "md"])
        self.assertEqual(out.decode("utf-8"),
                         calendar_month(str(root), "2026-12",
                                        fmt="md")["output_text"])


class CalendarRefusalsTest(TempVaultTest):
    """The closed refusals: the exit code 2 and nothing written."""

    def test_the_wrong_months(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            target = Path(tmp) / "c.svg"
            for month in ("2026-13", "2026-1", "abc", "2026-00",
                          "2026/12"):
                code, out = run_cli(["calendar", str(root), "--month",
                                     month, "-o", str(target)])
                self.assertEqual(code, 2, month)
                self.assertIn(b"bad_month", out, month)

    def test_the_wrong_month_writes_no_file(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            target = Path(tmp) / "cal.json"
            code, out = run_cli(["calendar", str(root), "--month",
                                 "2026-13", "--format", "json",
                                 "-o", str(target)])
            self.assertEqual(code, 2)
            self.assertFalse(target.exists())
            self.assertIn(b"bad_month", out)

    def test_the_existing_output_refuses(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            target = Path(tmp) / "cal.svg"
            target.write_bytes(b"keep\n")
            code, out = run_cli(["calendar", str(root), "--month",
                                 "2026-12", "-o", str(target)])
            self.assertEqual(code, 2)
            self.assertIn(b"output_exists", out)
            self.assertEqual(target.read_bytes(), b"keep\n")

    def test_the_input_refusals(self):
        root = self.dated_vault()
        code, out = run_cli(["calendar", str(root / "nope"), "--month",
                             "2026-12"])
        self.assertEqual(code, 2)
        self.assertIn(b"input_not_found", out)
        note = root / "a.md"
        code, out = run_cli(["calendar", str(note), "--month", "2026-12"])
        self.assertEqual(code, 2)
        self.assertIn(b"not_a_directory", out)
        code, out = run_cli(["calendar", str(root)])
        self.assertEqual(code, 2)
        self.assertIn(b"invalid_option", out)
        code, out = run_cli(["calendar", str(root), "--month", "2026-12",
                             "--format", "bogus"])
        self.assertEqual(code, 2)
        self.assertIn(b"invalid_option", out)
        code, out = run_cli(["calendar", str(root), "--month", "2026-12",
                             "--week-start", "tue"])
        self.assertEqual(code, 2)
        self.assertIn(b"invalid_option", out)
        code, out = run_cli(["calendar", str(root), "--month", "2026-12",
                             "--lang", "fr"])
        self.assertEqual(code, 2)
        self.assertIn(b"invalid_option", out)


class CalendarPrivacyTest(TempVaultTest):
    """The names of the notes ride no svg, no md and no json."""

    def test_the_names_stay_out(self):
        root = self.dated_vault()
        for fmt in ("svg", "md", "json"):
            text = calendar_month(str(root), "2026-12", fmt=fmt)[
                "output_text"]
            self.assertNotIn("a.md", text, fmt)
            self.assertNotIn("d.md", text, fmt)
            self.assertNotIn("本文", text, fmt)
        # the note without a date rides no count
        cal = calendar_month(str(root), "2026-12", fmt="json")
        self.assertEqual(cal["total"], 2)

    def test_the_html_links_carry_the_pages(self):
        root = self.dated_vault()
        html = calendar_month(str(root), "2026-12", fmt="html")[
            "output_text"]
        self.assertIn('<a href="a.html">A</a>', html)
        self.assertIn('<a href="b.html">B</a>', html)
        self.assertNotIn("a.md", html)
        self.assertNotIn("d.html", html)
        self.assertNotIn("<script", html)
        self.assertNotIn('href="http', html)
        # the count and the day number ride the day cell
        self.assertIn('<span class="calendar-count">2</span>', html)
        self.assertIn('<span class="calendar-no">3</span>', html)

    def test_the_html_uses_the_fixed_style(self):
        root = self.dated_vault()
        html = calendar_month(str(root), "2026-12", fmt="html")[
            "output_text"]
        site = None
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            export_vault(str(root), str(Path(tmp) / "site"))
            site = (Path(tmp) / "site" / "a.html").read_text(
                encoding="utf-8")
        style = site.split("<style>")[1].split("</style>")[0]
        self.assertIn(style, html)

    def test_the_link_text_falls_back_to_the_file_name(self):
        root = self.make_vault({"2026-12-05.md": "本文だけ\n"})
        html = calendar_month(str(root), "2026-12", fmt="html")[
            "output_text"]
        self.assertIn('<a href="2026-12-05.html">2026-12-05</a>', html)

    def test_the_file_write_rides(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            target = Path(tmp) / "cal.md"
            code, out = run_cli(["calendar", str(root), "--month",
                                 "2026-12", "--format", "md",
                                 "-o", str(target)])
            self.assertEqual(code, 0)
            self.assertEqual(out, b"")
            self.assertEqual(target.read_text(encoding="utf-8"),
                             calendar_month(str(root), "2026-12",
                                            fmt="md")["output_text"])


class ExportSiteCalendarTest(TempVaultTest):
    """The month pages carry the grid with the `--calendar` flag."""

    def test_the_grid_rides_the_month_page_head(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            out = Path(tmp) / "site"
            ev = export_vault(str(root), str(out), date_pages=True,
                              calendar=True)
            self.assertIsNone(ev.get("error"))
            dec = (out / "dates" / "2026-12.html").read_text(
                encoding="utf-8")
            head = dec.split("</h1>")[1][:400]
            self.assertIn("<svg", head)
            # the day cell of the two notes links at the day heading;
            # the list below keeps the page links as before
            self.assertIn('<a class="calendar-link" href="#d-03">', dec)
            self.assertIn('<a id="d-03"></a>', dec)
            nov = (out / "dates" / "2026-11.html").read_text(
                encoding="utf-8")
            # the day cell of the one note links at the note page
            self.assertIn('<a class="calendar-link" href="../c.html">',
                          nov)
            self.assertIn('<a id="d-30"></a>', nov)

    def test_the_anchors_carry_both_ids(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            out = Path(tmp) / "site"
            export_vault(str(root), str(out), date_pages=True,
                         calendar=True)
            dec = (out / "dates" / "2026-12.html").read_text(
                encoding="utf-8")
            # the note date navs keep the full-date fragment
            self.assertIn('<h2 id="2026-12-03"><a id="d-03"></a>'
                          '2026-12-03</h2>', dec)

    def test_the_flagless_month_pages_stay_the_same(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            out = Path(tmp) / "site"
            export_vault(str(root), str(out), date_pages=True)
            dec = (out / "dates" / "2026-12.html").read_text(
                encoding="utf-8")
            self.assertNotIn("<svg", dec)
            self.assertNotIn("d-03", dec)
            self.assertIn('<h2 id="2026-12-03">2026-12-03</h2>', dec)

    def test_the_flag_alone_refuses(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            out = Path(tmp) / "site"
            ev = export_vault(str(root), str(out), calendar=True)
            self.assertEqual(ev["error"], "invalid_option")
            self.assertEqual(ev["exit_code"], 2)
            self.assertFalse(out.exists())
            code, out_bytes = run_cli(["export-site", str(root),
                                       str(out), "--calendar"])
            self.assertEqual(code, 2)
            self.assertIn(b"invalid_option", out_bytes)
            self.assertFalse(out.exists())

    def test_the_dated_pages_of_the_flagless_run_keep_the_bytes(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            out = Path(tmp) / "site"
            ev = export_vault(str(root), str(out), date_pages=True,
                              tag_pages=True)
            self.assertEqual(ev["manifest_sha256"], DATE_TAG_MANIFEST_039)
            for rel, sha in DATE_TAG_FILES_039.items():
                self.assertEqual(_sha((out / rel).read_bytes()), sha, rel)


class ByteIdentityTest(TempVaultTest):
    """The outputs without the new words keep the previous bytes."""

    def test_the_plain_site_keeps_the_bytes(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            out = Path(tmp) / "site"
            ev = export_vault(str(root), str(out))
            self.assertEqual(ev["manifest_sha256"], PLAIN_MANIFEST_039)

    def test_the_one_note_export_keeps_the_bytes(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            out = Path(tmp) / "one"
            export_html(str(root), "a.md", str(out))
            # the export-html bytes agree with the site page of a.md
            with tempfile.TemporaryDirectory(prefix="nt040-") as tmp2:
                out2 = Path(tmp2) / "site"
                export_vault(str(root), str(out2))
                self.assertEqual((out / "a.html").read_bytes(),
                                 (out2 / "a.html").read_bytes())

    def test_the_epub_keeps_the_bytes(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            book = Path(tmp) / "book.epub"
            ev = export_epub(str(root), str(book), title="Notes")
            self.assertIsNone(ev.get("error"))
            self.assertEqual(_sha(book.read_bytes()), EPUB_039)

    def test_the_graph_svg_keeps_the_bytes(self):
        root = self.dated_vault()
        with tempfile.TemporaryDirectory(prefix="nt040-") as tmp:
            code, out = run_cli(["graph", str(root), "-o",
                                 str(Path(tmp) / "g.svg")])
            self.assertEqual(code, 0)
            self.assertEqual(_sha((Path(tmp) / "g.svg").read_bytes()),
                             GRAPH_039)

    def test_the_mermaid_svgs_keep_the_bytes(self):
        for key, code_text in MERMAID_CODES.items():
            drawn = render_mermaid(code_text)
            self.assertIsNone(drawn.get("error"), key)
            self.assertEqual(_sha(drawn["svg"]), MERMAID_039[key], key)

    def test_the_quadrant_with_axis_lines_keeps_the_bytes(self):
        drawn = render_mermaid(QUADRANT_AXIS_CODE)
        self.assertEqual(drawn["errors"], [])
        self.assertEqual(drawn["points"], 1)
        self.assertEqual(_sha(drawn["svg"]), QUADRANT_AXIS_SVG_039)


class QuadrantAxesTest(TempVaultTest):
    """The quadrant charts draw without the axis lines."""

    def test_the_bare_axes_draw(self):
        drawn = render_mermaid("quadrantChart\n案: [0.3, 0.6]\n")
        self.assertEqual(drawn["errors"], [])
        self.assertEqual(drawn["notices"], [])
        self.assertEqual(drawn["points"], 1)
        svg = drawn["svg"]
        self.assertIn('class="quadrant-frame"', svg)
        self.assertIn('class="quadrant-point"', svg)
        self.assertIn('class="quadrant-label"', svg)
        # the end names ride no text (the cross lines keep their class)
        self.assertNotIn('<text class="quadrant-axis"', svg)
        # the frame rides the margin alone (no room for the names)
        self.assertIn('<rect class="quadrant-frame" x="16.0"', svg)

    def test_the_partial_axes_draw(self):
        drawn = render_mermaid("quadrantChart\nx-axis 低\n"
                               "案: [0.3, 0.6]\n")
        self.assertEqual(drawn["errors"], [])
        self.assertEqual(drawn["points"], 1)
        self.assertIn(">低</text>", drawn["svg"])
        self.assertNotIn(">下</text>", drawn["svg"])

    def test_the_cli_draws_and_answers_points(self):
        root = self.make_vault({"q.md": "```mermaid\nquadrantChart\n"
                                "案: [0.3, 0.6]\n```\n"})
        code, out = run_cli(["diagram", str(root / "q.md"), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out.decode("utf-8"))
        self.assertEqual(data["points"], 1)
        self.assertEqual(data["errors"], 0)

    def test_the_empty_axis_line_still_refuses(self):
        drawn = render_mermaid("quadrantChart\nx-axis\n案: [0.3, 0.6]\n")
        self.assertEqual(drawn["svg"], None)
        self.assertEqual(drawn["errors"][0]["word"], "bad_axis")


class VocabularyTest(unittest.TestCase):
    """The closed word lists ride the module and the vocabulary page."""

    def test_the_word_lists_stay_closed(self):
        self.assertEqual(CALENDAR_FORMATS, ("svg", "md", "html", "json"))
        self.assertEqual(CALENDAR_WEEK_STARTS, ("mon", "sun"))
        self.assertEqual(CALENDAR_LANGS, ("ja", "en", "auto"))
        # 0.43.0: the year grid gains bad_year beside the month words
        self.assertEqual(CALENDAR_ERROR_WORDS,
                         ("bad_month", "bad_year", "input_not_found",
                          "not_a_directory", "output_exists",
                          "invalid_option"))

    def test_the_vocabulary_page_carries_the_words(self):
        import sieve_notes as sn
        root = Path(sn.__file__).resolve().parent
        for cand in (root, *root.parents):
            if (cand / "docs" / "vocabulary.md").is_file():
                page = (cand / "docs" / "vocabulary.md").read_text(
                    encoding="utf-8")
                break
        else:
            self.skipTest("the vocabulary page rides the repository")
        for word in CALENDAR_ERROR_WORDS:
            self.assertIn("`%s`" % word, page, word)
        for word in CALENDAR_FORMATS:
            self.assertIn("`%s`" % word, page, word)
        for word in CALENDAR_WEEK_STARTS:
            self.assertIn("`%s`" % word, page, word)


if __name__ == "__main__":
    unittest.main()
