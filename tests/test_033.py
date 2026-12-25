"""Tests for Sieve Notes 0.35.0: the saved views of a vault live in
`.sieve-notes/views.json` (the columns and the conditions of one table,
written back in one canonical byte form), `views` lists them with the row
counts of the current vault, `view-run` builds the table (text and JSON),
`view-export` writes it as a new csv, md or html file outside the vault,
`view-save` / `view-remove` / `view-rename` edit the definition file only
(a dry run by default), and `diagnose --views` observes the
`view_invalid` and `view_empty` findings.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - The random invariants run on fixed seeds, so every run is the
      same byte for byte.
"""
import csv
import hashlib
import io
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import sieve_notes  # noqa: E402
from sieve_notes import (
    FINDING_KINDS,
    VIEW_COLUMN_FORMS,
    VIEW_COLUMNS_MAX,
    VIEW_DESCRIPTION_MAX,
    VIEW_ERROR_WORDS,
    VIEW_EXPORT_FORMATS,
    VIEW_FINDING_KINDS,
    VIEW_HEADINGS,
    VIEW_LANGS,
    VIEW_NAME_MAX,
    VIEW_ROWS_MAX,
    VIEW_WHERE_MAX,
    VIEWS_DEFINITION_RELPATH,
    VIEWS_MAX,
    VIEW_WORDS,
    diagnose_vault,
    export_view,
    read_views,
    read_searches,
    remove_view,
    rename_view,
    run_view,
    save_view,
    save_search,
    views_vault,
)


class _Stdout:
    """A stdout stand-in that captures the bytes the CLI writes."""

    def __init__(self):
        self.buffer = io.BytesIO()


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


def run_module(args):
    """Run one CLI call of the module in a subprocess (the same call
    works against the installed wheel; the module the test process
    imported stays the module the child imports)."""
    code = ("import sys, sieve_notes\n"
            "sys.exit(sieve_notes.main(sys.argv[1:]))")
    env = dict(os.environ)
    module_dir = str(Path(sieve_notes.__file__).resolve().parent)
    env["PYTHONPATH"] = module_dir + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.run([sys.executable, "-c", code, *args],
                          capture_output=True, env=env)
    return proc.returncode, proc.stdout.decode("utf-8")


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


def canonical_text(doc):
    """The canonical definition file text (indent 2, the key order
    `name`, `search`, `where`, `columns`, `sort`, `description`, one
    trailing newline, non-ASCII characters stay as written)."""
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def write_definition(root, doc, name="views.json"):
    folder = root / ".sieve-notes"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    target.write_bytes(canonical_text(doc).encode("utf-8"))
    return target


N1 = (
    "---\n"
    "title: \"Plan: 2027\"\n"
    "tags: [a, b]\n"
    "draft: true\n"
    "priority: 3\n"
    "due: 2027-01-15\n"
    "aliases:\n"
    "  - alpha\n"
    "  - beta\n"
    "meta:\n"
    "  owner: x\n"
    "note: |\n"
    "  two lines\n"
    "  here\n"
    "---\n"
    "Body n1\n"
)

# the design vault of the request (the notes the 0.32.0 surface measures)
VAULT_4 = {
    "a.md": "---\nstatus: draft\ntags: [x]\n---\n\nbody a\n",
    "b.md": "---\nstatus: published\nTags: [y]\n---\n\nbody b\n",
    "c.md": "---\nstatus: draft\n---\n\nbody c\n",
    "n1.md": N1,
}

SEARCH_DOC = {
    "schema": 1,
    "searches": [
        {"name": "下書き", "where": ["property:status=draft"]},
    ],
}

# the design views of the request, and the row counts the shipped `find`
# and `props` measure on the four notes above (the last view names a
# search the searches file does not carry)
DESIGN_VIEWS = {
    "schema": 1,
    "views": [
        {"name": "一覧",
         "columns": ["name", "property:status", "tags",
                     "property:priority"]},
        {"name": "下書き一覧", "search": "下書き",
         "columns": ["name", "property:status"],
         "sort": {"column": "name", "order": "desc"}},
        {"name": "優先度", "columns": ["name", "property:priority"],
         "sort": {"column": "property:priority", "order": "desc"}},
        {"name": "期限", "columns": ["name", "property:due"],
         "sort": {"column": "property:due", "order": "asc"}},
        {"name": "リンク", "columns": ["name", "links_out", "links_in"]},
        {"name": "その他",
         "columns": ["name", "property:aliases", "property:draft",
                     "property:meta"]},
        {"name": "誤り", "search": "存在しない", "columns": ["name"]},
    ],
}
DESIGN_COUNTS = [4, 2, 4, 4, 4, 4]


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files=VAULT_4, searches=True, views=True):
        root = Path(tempfile.mkdtemp(prefix="nt033-"))
        make_vault(root, files)
        if searches or views:
            (root / ".sieve-notes").mkdir()
        if searches:
            (root / ".sieve-notes" / "searches.json").write_bytes(
                canonical_text(SEARCH_DOC).encode("utf-8"))
        if views:
            (root / ".sieve-notes" / "views.json").write_bytes(
                canonical_text(DESIGN_VIEWS).encode("utf-8"))
        return root

    def snapshot(self, root):
        """Every file of the vault keyed by the POSIX relative path (the
        same keys on every platform)."""
        out = {}
        for p in sorted(root.rglob("*")):
            if p.is_file():
                out[p.relative_to(root).as_posix()] = hashlib.sha256(
                    p.read_bytes()).hexdigest()
        return out


class T33_01_DefinitionFile(TempVaultTest):
    """The definition file: the canonical bytes, the reading rules and
    the closed vocabulary of the errors."""

    def test_the_vocabulary_is_closed(self):
        for words, expected in ((VIEW_ERROR_WORDS, 12),
                                (VIEW_FINDING_KINDS, 2),
                                (VIEW_LANGS, 2),
                                (VIEW_COLUMN_FORMS, 6),
                                (VIEW_EXPORT_FORMATS, 3)):
            self.assertEqual(len(words), expected)
            self.assertEqual(len(set(words)), expected)
        self.assertEqual(
            VIEW_ERROR_WORDS,
            ("bad_json", "bad_schema", "bad_name", "duplicate_name",
             "bad_columns", "bad_column", "bad_sort", "bad_where",
             "bad_predicate", "unknown_search", "too_many",
             "name_not_found"))
        self.assertEqual(VIEW_FINDING_KINDS, ("view_invalid",
                                              "view_empty"))
        self.assertEqual(VIEW_COLUMN_FORMS,
                         ("name", "path", "tags", "links_out", "links_in",
                          "property:KEY"))
        self.assertEqual(VIEW_EXPORT_FORMATS, ("csv", "md", "html"))
        self.assertEqual(sorted(VIEW_HEADINGS),
                         ["links_in", "links_out", "name", "path", "tags"])
        for column, words in VIEW_HEADINGS.items():
            self.assertEqual(sorted(words), ["en", "ja"])
            self.assertTrue(all(words.values()))
        self.assertEqual(VIEW_HEADINGS["name"]["ja"], "名前")
        self.assertEqual(VIEW_HEADINGS["path"]["en"], "Path")
        self.assertEqual(VIEW_HEADINGS["tags"]["ja"], "タグ")
        self.assertEqual(VIEW_HEADINGS["links_out"]["ja"], "リンク（出）")
        self.assertEqual(VIEW_HEADINGS["links_in"]["en"], "Links in")
        self.assertEqual(VIEWS_DEFINITION_RELPATH, ".sieve-notes/views.json")
        for word_key, words in VIEW_WORDS.items():
            self.assertEqual(sorted(words), ["en", "ja"])
        # 0.35.0: the canvas findings ride the kinds
        self.assertEqual(len(FINDING_KINDS), 27)
        self.assertEqual(FINDING_KINDS[-4:-2], ("view_invalid",
                                                "view_empty"))
        self.assertEqual(FINDING_KINDS[-2:],
                         ("canvas_invalid", "canvas_file_missing"))

    def test_the_limits_of_the_module(self):
        self.assertEqual(VIEW_NAME_MAX, 60)
        self.assertEqual(VIEW_DESCRIPTION_MAX, 200)
        self.assertEqual(VIEW_WHERE_MAX, 20)
        self.assertEqual(VIEW_COLUMNS_MAX, 12)
        self.assertEqual(VIEWS_MAX, 50)
        self.assertEqual(VIEW_ROWS_MAX, 5000)

    def test_the_canonical_form_of_the_write(self):
        root = self.make_vault(views=False)
        doc = {"schema": 1, "views": [
            {"name": "一覧", "columns": ["name", "property:status"],
             "description": "表"}]}
        result = save_view(str(root), "一覧",
                           columns=["name", "property:status"],
                           description="表", execute=True)
        self.assertEqual(result["action"], "executed")
        target = root / ".sieve-notes" / "views.json"
        self.assertEqual(target.read_bytes(),
                         canonical_text(doc).encode("utf-8"))
        # a hand-written file (other spacing, escaped Japanese) becomes
        # canonical on the first write
        hand = json.dumps(doc, indent=4, ensure_ascii=True) + "\n"
        target.write_bytes(hand.encode("utf-8"))
        save_view(str(root), "手書き", columns=["name"], execute=True)
        text = target.read_bytes().decode("utf-8")
        self.assertIn('"name": "手書き"', text)
        self.assertNotIn("\\u", text)
        rows = read_views(str(root))["views"]
        again = sieve_notes._dump_views_doc(sieve_notes._views_doc_of(rows))
        self.assertEqual(text, again)
        # the file that already matches the canonical form is untouched
        before = target.read_bytes()
        save_view(str(root), "手書き", columns=["name"], execute=True)
        self.assertEqual(target.read_bytes(), before)

    def test_the_reading_rules(self):
        root = self.make_vault(views=False)
        folder = root / ".sieve-notes"
        # a missing file reads as no views
        self.assertEqual(read_views(str(root)),
                         {"views": [], "errors": []})
        self.assertEqual(run_cli(["views", str(root)]),
                         (0, "views 0\n"))
        # the decode and json defects refuse with the whole-file word
        for payload in (b"{not json", b"\xff\xfe\x00bad"):
            folder.joinpath("views.json").write_bytes(payload)
            self.assertEqual(read_views(str(root)),
                             {"views": [], "errors":
                              [{"reason": "bad_json"}]})

        def expect(word, doc, view=None):
            folder.joinpath("views.json").write_bytes(
                canonical_text(doc).encode("utf-8"))
            read = read_views(str(root))
            self.assertEqual(read["views"], [], doc)
            self.assertEqual([e["reason"] for e in read["errors"]],
                             [word], doc)
            if view is not None:
                self.assertEqual(read["errors"][0]["view"], view)

        # the whole-file shape (an empty `views` list is valid)
        for doc in ({"schema": 2, "views": []},
                    {"views": []},
                    {"schema": 1, "views": {}, "extra": 1}):
            expect("bad_schema", doc)
        # one view per defect: the shape, the name, the fold, the
        # columns, the column forms, the conditions, the sort and the
        # description
        expect("bad_schema", {"schema": 1, "views": [{"name": "x",
                                                      "columns": ["name"],
                                                      "extra": 1}]}, 1)
        expect("bad_name", {"schema": 1, "views": [
            {"name": "x" * 61, "columns": ["name"]}]}, 1)
        expect("bad_name", {"schema": 1, "views": [
            {"name": " x ", "columns": ["name"]}]}, 1)
        expect("bad_name", {"schema": 1, "views": [
            {"name": "a\nb", "columns": ["name"]}]}, 1)
        # a duplicate under the fold keeps the first view and reports
        # the second with its number
        folder.joinpath("views.json").write_bytes(canonical_text({
            "schema": 1, "views": [
                {"name": "Ａ", "columns": ["name"]},
                {"name": "a", "columns": ["name"]}],
        }).encode("utf-8"))
        read = read_views(str(root))
        self.assertEqual([row["name"] for row in read["views"]], ["Ａ"])
        self.assertEqual(read["errors"],
                         [{"view": 2, "reason": "duplicate_name"}])
        expect("bad_columns", {"schema": 1, "views": [
            {"name": "x", "columns": []}]}, 1)
        expect("bad_columns", {"schema": 1, "views": [
            {"name": "x", "columns": ["name"] * 13}]}, 1)
        expect("bad_columns", {"schema": 1, "views": [
            {"name": "x", "columns": ["name", "name"]}]}, 1)
        expect("bad_column", {"schema": 1, "views": [
            {"name": "x", "columns": ["bogus"]}]}, 1)
        expect("bad_column", {"schema": 1, "views": [
            {"name": "x", "columns": ["property:"]}]}, 1)
        expect("bad_column", {"schema": 1, "views": [
            {"name": "x", "columns": ["property:a=b"]}]}, 1)
        expect("bad_column", {"schema": 1, "views": [
            {"name": "x", "columns": ["property: a"]}]}, 1)
        expect("bad_column", {"schema": 1, "views": [
            {"name": "x", "columns": [7]}]}, 1)
        expect("bad_schema", {"schema": 1, "views": [
            {"name": "x", "columns": ["name"], "search": 9}]}, 1)
        expect("bad_where", {"schema": 1, "views": [
            {"name": "x", "columns": ["name"], "where": []}]}, 1)
        expect("bad_where", {"schema": 1, "views": [
            {"name": "x", "columns": ["name"], "where": ["tag:x", 1]}]},
            1)
        expect("too_many", {"schema": 1, "views": [
            {"name": "x", "columns": ["name"], "where":
             ["tag:x"] * 21}]}, 1)
        expect("bad_schema", {"schema": 1, "views": [
            {"name": "x", "columns": ["name"], "sort": "name"}]}, 1)
        expect("bad_schema", {"schema": 1, "views": [
            {"name": "x", "columns": ["name"], "sort":
             {"column": "name", "order": "asc", "extra": 1}}]}, 1)
        expect("bad_sort", {"schema": 1, "views": [
            {"name": "x", "columns": ["name"], "sort":
             {"column": "tags"}}]}, 1)
        expect("bad_sort", {"schema": 1, "views": [
            {"name": "x", "columns": ["name"], "sort":
             {"column": "name", "order": "up"}}]}, 1)
        expect("bad_schema", {"schema": 1, "views": [
            {"name": "x", "columns": ["name"], "description":
             "あ" * 201}]}, 1)
        # the missing order reads as asc, and a defect of one view
        # leaves the other views working
        folder.joinpath("views.json").write_bytes(canonical_text({
            "schema": 1, "views": [
                {"name": "壊れ", "columns": ["bogus"]},
                {"name": "OK", "columns": ["name"],
                 "sort": {"column": "name"}}],
        }).encode("utf-8"))
        read = read_views(str(root))
        self.assertEqual([row["name"] for row in read["views"]], ["OK"])
        self.assertEqual(read["views"][0]["sort"],
                         {"column": "name", "order": "asc"})
        self.assertEqual(read["errors"],
                         [{"view": 1, "reason": "bad_column"}])
        # the view count rides the too_many record, and the first 50
        # views still read
        folder.joinpath("views.json").write_bytes(canonical_text({
            "schema": 1, "views": [{"name": "v%d" % i,
                                    "columns": ["name"]}
                                   for i in range(51)],
        }).encode("utf-8"))
        read = read_views(str(root))
        self.assertEqual(len(read["views"]), 50)
        self.assertEqual(read["errors"],
                         [{"view": 51, "reason": "too_many"}])
        # the same file through a command refuses with the view number
        folder.joinpath("views.json").write_bytes(canonical_text({
            "schema": 1, "views": [
                {"name": "OK", "columns": ["name"]},
                {"name": "壊れ", "columns": ["bogus"]}],
        }).encode("utf-8"))
        code, text = run_cli(["views", str(root)])
        self.assertEqual((code, text),
                         (2, "sieve-notes: error: bad_column view=2\n"))
        code, text = run_cli(["view-run", str(root), "OK"])
        self.assertEqual((code, text),
                         (2, "sieve-notes: error: bad_column view=2\n"))
        # 50 views are fine
        folder.joinpath("views.json").write_bytes(canonical_text({
            "schema": 1, "views": [{"name": "v%d" % i,
                                    "columns": ["name"]}
                                   for i in range(50)],
        }).encode("utf-8"))
        code, text = run_cli(["views", str(root)])
        self.assertEqual((code, text.split("\n")[0]), (0, "views 50"))


class T33_02_ViewsCommand(TempVaultTest):
    """`views`: the listing of the saved views, the design values and
    the entry gates."""

    def test_the_design_values_of_the_listing(self):
        root = self.make_vault()
        code, text = run_cli(["views", str(root), "--counts"])
        self.assertEqual(code, 1)
        self.assertEqual(text, "views 7\n"
                         "1 一覧 4 rows=4\n"
                         "2 下書き一覧 2 rows=2\n"
                         "3 優先度 2 rows=4\n"
                         "4 期限 2 rows=4\n"
                         "5 リンク 3 rows=4\n"
                         "6 その他 4 rows=4\n"
                         "7 誤り invalid unknown_search\n")
        code, text = run_cli(["views", str(root)])
        self.assertEqual(code, 1)
        self.assertEqual(text, "views 7\n"
                         "1 一覧 4\n2 下書き一覧 2\n3 優先度 2\n"
                         "4 期限 2\n5 リンク 3\n6 その他 4\n"
                         "7 誤り invalid unknown_search\n")

    def test_the_json_shape_of_the_listing(self):
        root = self.make_vault()
        code, text = run_cli(["views", str(root), "--counts", "--json"])
        self.assertEqual(code, 1)
        data = json.loads(text)
        self.assertEqual(data["command"], "views")
        self.assertEqual(data["totals"], {"views": 7})
        self.assertEqual(data["exit_code"], 1)
        self.assertEqual(data["views"][0],
                         {"view": 1, "name": "一覧", "columns": 4,
                          "search": None, "where": None, "sort": None,
                          "description": None, "rows": 4})
        self.assertEqual(data["views"][1],
                         {"view": 2, "name": "下書き一覧", "columns": 2,
                          "search": "下書き", "where": None,
                          "sort": {"column": "name", "order": "desc"},
                          "description": None, "rows": 2})
        self.assertEqual(data["views"][6],
                         {"view": 7, "name": "誤り", "columns": 1,
                          "search": "存在しない", "where": None,
                          "sort": None, "description": None,
                          "invalid": True, "reason": "unknown_search"})
        code, text = run_cli(["views", str(root), "--json"])
        data = json.loads(text)
        self.assertEqual(data["views"][0],
                         {"view": 1, "name": "一覧", "columns": 4})

    def test_the_rows_counts_of_a_condition_view(self):
        root = self.make_vault(views=False)
        write_definition(root, {"schema": 1, "views": [
            {"name": "全部なし", "columns": ["name"]},
            {"name": "where だけ", "columns": ["name"],
             "where": ["property:status=draft"]},
            {"name": "search と where", "search": "下書き",
             "columns": ["name"], "where": ["tag:x"]},
            {"name": "壊れた述語", "columns": ["name"],
             "where": ["bogus"]},
        ]})
        code, text = run_cli(["views", str(root), "--counts"])
        self.assertEqual(code, 1)
        self.assertEqual(text, "views 4\n"
                         "1 全部なし 1 rows=4\n"
                         "2 where だけ 1 rows=2\n"
                         "3 search と where 1 rows=1\n"
                         "4 壊れた述語 invalid bad_predicate\n")

    def test_the_views_file_option(self):
        root = self.make_vault(views=False)
        other = root / "other-views.json"
        other.write_bytes(canonical_text({"schema": 1, "views": [
            {"name": "別物", "columns": ["path"]},
        ]}).encode("utf-8"))
        code, text = run_cli(["views", str(root), "--views", str(other)])
        self.assertEqual((code, text), (0, "views 1\n1 別物 1\n"))
        # the definition file of the vault stays untouched
        self.assertFalse((root / ".sieve-notes" / "views.json").exists())

    def test_the_entry_gates(self):
        root = self.make_vault()
        self.assertEqual(run_cli(["views", str(root / "nope")]),
                         (2, "sieve-notes: error: input_not_found\n"))
        self.assertEqual(run_cli(["views", str(root / "a.md")]),
                         (2, "sieve-notes: error: not_a_directory\n"))
        self.assertEqual(run_cli(["views", str(root), "--counts",
                                  "extra"]),
                         (2, "sieve-notes: error: invalid_option\n"))
        self.assertEqual(run_cli(["views", str(root), "--counts"]),
                         (1, run_cli(["views", str(root),
                                      "--counts"])[1]))


class T33_03_ViewRun(TempVaultTest):
    """`view-run`: the table of one view (the design values of the
    columns, the sort rules and the JSON shape)."""

    def test_the_design_values_of_the_columns(self):
        root = self.make_vault()
        code, text = run_cli(["view-run", str(root), "一覧"])
        self.assertEqual(code, 0)
        self.assertEqual(text, "名前\tstatus\tタグ\tpriority\n"
                         "a\tdraft\tx\t\n"
                         "b\tpublished\t\t\n"
                         "c\tdraft\t\t\n"
                         "n1\t\ta, b\t3\n")

    def test_the_sort_rules_of_the_design_values(self):
        root = self.make_vault()
        # the text order descends with the fold, the ties keep the path
        code, text = run_cli(["view-run", str(root), "下書き一覧"])
        self.assertEqual(text, "名前\tstatus\nc\tdraft\na\tdraft\n")
        # the numbers compare by value and the empty rows stay last for
        # both orders
        code, text = run_cli(["view-run", str(root), "優先度"])
        self.assertEqual(text, "名前\tpriority\nn1\t3\na\t\nb\t\nc\t\n")
        # the asc order keeps the empty rows last too
        doc = json.loads(json.dumps(DESIGN_VIEWS))
        doc["views"].append(
            {"name": "昇順", "columns": ["name", "property:priority"],
             "sort": {"column": "property:priority",
                      "order": "asc"}})
        write_definition(root, doc)
        code, text = run_cli(["view-run", str(root), "昇順"])
        self.assertEqual(text, "名前\tpriority\nn1\t3\na\t\nb\t\nc\t\n")
        # the date compares as a text
        code, text = run_cli(["view-run", str(root), "期限"])
        self.assertEqual(text, "名前\tdue\nn1\t2027-01-15\na\t\nb\t\n"
                         "c\t\n")
        # no sort is the path ascending
        code, text = run_cli(["view-run", str(root), "リンク"])
        self.assertEqual(text, "名前\tリンク（出）\tリンク（入）\n"
                         "a\t0\t0\nb\t0\t0\nc\t0\t0\nn1\t0\t0\n")

    def test_the_other_types_of_the_cells(self):
        root = self.make_vault()
        code, text = run_cli(["view-run", str(root), "その他"])
        self.assertEqual(text, "名前\taliases\tdraft\tmeta\n"
                         "a\t\t\t\nb\t\t\t\nc\t\t\t\n"
                         "n1\talpha, beta\ttrue\t\n")

    def test_the_heading_words_ride_the_lang(self):
        root = self.make_vault()
        code, text = run_cli(["view-run", str(root), "一覧", "--lang",
                              "en"])
        self.assertEqual(text.split("\n")[0],
                         "Name\tstatus\tTags\tpriority")
        code, text = run_cli(["view-run", str(root), "一覧", "--lang",
                              "ja"])
        self.assertEqual(text.split("\n")[0],
                         "名前\tstatus\tタグ\tpriority")
        self.assertEqual(run_cli(["view-run", str(root), "一覧",
                                  "--lang", "fr"])[0], 2)

    def test_the_json_shape_of_the_table(self):
        root = self.make_vault()
        code, text = run_cli(["view-run", str(root), "一覧", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(text),
                         {"notes_version": 1, "command": "view-run",
                          "columns": [{"key": "name", "label": "名前"},
                                      {"key": "property:status",
                                       "label": "status"},
                                      {"key": "tags", "label": "タグ"},
                                      {"key": "property:priority",
                                       "label": "priority"}],
                          "rows": [
                              {"path": "a.md",
                               "cells": ["a", "draft", "x", ""]},
                              {"path": "b.md",
                               "cells": ["b", "published", "", ""]},
                              {"path": "c.md",
                               "cells": ["c", "draft", "", ""]},
                              {"path": "n1.md",
                               "cells": ["n1", "", "a, b", "3"]}],
                          "totals": {"notes": 4}, "exit_code": 0})

    def test_the_name_matches_exactly(self):
        root = self.make_vault(views=False)
        write_definition(root, {"schema": 1, "views": [
            {"name": "一覧", "columns": ["name"]}]})
        self.assertEqual(run_cli(["view-run", str(root), "いちらん"]),
                         (2, "sieve-notes: error: name_not_found\n"))
        self.assertEqual(run_cli(["view-run", str(root), "一覧 "]),
                         (2, "sieve-notes: error: name_not_found\n"))
        self.assertEqual(run_cli(["view-run", str(root), "一覧"])[0], 0)

    def test_the_condition_refusals(self):
        root = self.make_vault()
        # the missing search refuses with the view number
        code, text = run_cli(["view-run", str(root), "誤り"])
        self.assertEqual((code, text),
                         (2, "sieve-notes: error: unknown_search "
                             "view=7\n"))
        # a broken predicate of the view rides the position and the
        # grammar word
        write_definition(root, {"schema": 1, "views": [
            {"name": "壊れ", "columns": ["name"], "where": ["bogus"]}]})
        code, text = run_cli(["view-run", str(root), "壊れ", "--json"])
        self.assertEqual(code, 2)
        data = json.loads(text)
        self.assertEqual((data["error"], data["view"], data["predicate"],
                          data["reason"]),
                         ("bad_predicate", 1, 1, "unknown_predicate"))
        # the saved search's predicates come first in the condition list
        write_definition(root, {"schema": 1, "views": [
            {"name": "壊れ", "search": "下書き", "columns": ["name"],
             "where": ["property:"]}]})
        code, text = run_cli(["view-run", str(root), "壊れ", "--json"])
        data = json.loads(text)
        self.assertEqual((data["error"], data["view"], data["predicate"],
                          data["reason"]),
                         ("bad_predicate", 1, 2, "bad_syntax"))
        # the listing carries the same word and the position
        code, text = run_cli(["views", str(root), "--counts"])
        self.assertIn("1 壊れ invalid bad_predicate\n", text)
        code, text = run_cli(["views", str(root), "--counts", "--json"])
        data = json.loads(text)
        self.assertEqual((data["views"][0]["invalid"],
                          data["views"][0]["reason"],
                          data["views"][0]["predicate"]),
                         (True, "bad_predicate", 2))
        # the diagnose findings carry the grammar word
        data = diagnose_vault(str(root), views=True)
        self.assertEqual(data["counts"]["view_invalid"], 1)
        finding = next(f for f in data["findings"]
                       if f["kind"] == "view_invalid")
        self.assertEqual(finding,
                         {"note": "壊れ", "line": 1,
                          "kind": "view_invalid",
                          "reason": "bad_syntax"})
        # a broken searches file refuses the commands that need it
        (root / ".sieve-notes" / "searches.json").write_bytes(b"{not")
        write_definition(root, {"schema": 1, "views": [
            {"name": "使う", "search": "下書き", "columns": ["name"]}]})
        self.assertEqual(run_cli(["view-run", str(root), "使う"]),
                         (2, "sieve-notes: error: bad_json\n"))
        self.assertEqual(run_cli(["views", str(root)]),
                         (2, "sieve-notes: error: bad_json\n"))
        write_definition(root, {"schema": 1, "views": [
            {"name": "使わない", "columns": ["name"]}]})
        self.assertEqual(run_cli(["views", str(root)]),
                         (0, "views 1\n1 使わない 1\n"))

    def test_the_row_cap(self):
        root = self.make_vault(files={}, views=False, searches=False)
        files = {"n%04d.md" % i: "# n\n" for i in range(5001)}
        make_vault(root, files)
        write_definition(root, {"schema": 1, "views": [
            {"name": "全部", "columns": ["name"],
             "sort": {"column": "name", "order": "desc"}}]})
        code, text = run_cli(["view-run", str(root), "全部", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(text)
        self.assertEqual(data["totals"], {"notes": 5001,
                                          "truncated": True})
        self.assertEqual(len(data["rows"]), 5000)
        # the cap keeps the first rows of the sorted order
        self.assertEqual(data["rows"][0]["path"], "n5000.md")
        self.assertEqual(data["rows"][-1]["path"], "n0001.md")
        code, text = run_cli(["view-run", str(root), "全部"])
        self.assertEqual(len(text.split("\n")), 5002)
        # 5000 rows exactly carry no truncation
        (root / "n5000.md").unlink()
        code, text = run_cli(["view-run", str(root), "全部", "--json"])
        data = json.loads(text)
        self.assertEqual(data["totals"], {"notes": 5000})
        self.assertNotIn("truncated", data["totals"])

    def test_the_entry_gates(self):
        root = self.make_vault()
        self.assertEqual(run_cli(["view-run", str(root / "nope"), "一覧"]),
                         (2, "sieve-notes: error: input_not_found\n"))
        self.assertEqual(run_cli(["view-run", str(root), "ない"]),
                         (2, "sieve-notes: error: name_not_found\n"))
        self.assertEqual(run_cli(["view-run", str(root)]),
                         (2, "sieve-notes: error: invalid_option\n"))
        self.assertEqual(run_cli(["view-run", str(root), "一覧", "extra"]),
                         (2, "sieve-notes: error: invalid_option\n"))


class T33_04_ViewExport(TempVaultTest):
    """`view-export`: the bytes of the three formats, the refusals of
    the output path and the all-or-nothing write."""

    def test_the_csv_bytes_of_the_design_value(self):
        root = self.make_vault()
        exports = root.parent / (root.name + "-out")
        exports.mkdir()
        out = exports / "out.csv"
        code, text = run_cli(["view-export", str(root), "一覧",
                              "--format", "csv", "--out", str(out)])
        self.assertEqual(code, 0)
        raw = out.read_bytes()
        self.assertEqual(raw[:3], b"\xef\xbb\xbf")
        self.assertEqual(raw.decode("utf-8-sig"),
                         "名前,status,タグ,priority\n"
                         "a,draft,x,\n"
                         "b,published,,\n"
                         "c,draft,,\n"
                         'n1,,"a, b",3\n')
        self.assertEqual(text, "view-export csv\nrows 4\nout %s\n" % out)
        # the same bytes twice
        out2 = exports / "out2.csv"
        run_cli(["view-export", str(root), "一覧", "--format", "csv",
                 "--out", str(out2)])
        self.assertEqual(out2.read_bytes(), raw)
        # the english headings
        out3 = exports / "out3.csv"
        code, _ = run_cli(["view-export", str(root), "一覧", "--lang",
                           "en", "--format", "csv", "--out", str(out3)])
        self.assertEqual(out3.read_text(encoding="utf-8-sig").split("\n")
                         [0], "Name,status,Tags,priority")

    def test_the_md_and_html_bytes_of_the_design_value(self):
        root = self.make_vault()
        exports = root.parent / (root.name + "-out")
        exports.mkdir()
        out_md = exports / "out.md"
        code, _ = run_cli(["view-export", str(root), "一覧", "--format",
                           "md", "--out", str(out_md)])
        self.assertEqual(code, 0)
        self.assertEqual(out_md.read_text(encoding="utf-8"),
                         "| 名前 | status | タグ | priority |\n"
                         "| --- | --- | --- | --- |\n"
                         "| a | draft | x |  |\n"
                         "| b | published |  |  |\n"
                         "| c | draft |  |  |\n"
                         "| n1 |  | a, b | 3 |\n")
        out_html = exports / "out.html"
        code, _ = run_cli(["view-export", str(root), "一覧", "--format",
                           "html", "--out", str(out_html)])
        self.assertEqual(code, 0)
        html = out_html.read_text(encoding="utf-8")
        self.assertEqual(html.count("<table>"), 1)
        self.assertEqual(html.count("<th>"), 4)
        self.assertEqual(html.split("<tbody>")[1].count("<tr>"), 4)
        self.assertNotIn("<script", html)
        self.assertIn("<title>一覧</title>", html)
        self.assertIn('<meta charset="utf-8">', html)
        self.assertNotIn("<img", html)
        # the english headings ride the md and the html exports too
        out_md2 = exports / "out2.md"
        run_cli(["view-export", str(root), "一覧", "--lang", "en",
                 "--format", "md", "--out", str(out_md2)])
        self.assertEqual(out_md2.read_text(encoding="utf-8")
                         .split("\n")[0],
                         "| Name | status | Tags | priority |")

    def test_the_escaping_of_the_cells(self):
        root = self.make_vault(files={}, views=False, searches=False)
        make_vault(root, {"m.md": "---\nt1: \"a|b\"\nt2: c,d\n"
                          "t3: 'say \"hi\"'\nt4: x <y> & z\n"
                          "---\n\nbody\n"})
        write_definition(root, {"schema": 1, "views": [
            {"name": "記号", "columns": ["name", "property:t1",
                                         "property:t2", "property:t3",
                                         "property:t4"]}]})
        exports = root.parent / (root.name + "-out")
        exports.mkdir()
        out_csv = exports / "sym.csv"
        out_md = exports / "sym.md"
        out_html = exports / "sym.html"
        run_cli(["view-export", str(root), "記号", "--format", "csv",
                 "--out", str(out_csv)])
        run_cli(["view-export", str(root), "記号", "--format", "md",
                 "--out", str(out_md)])
        run_cli(["view-export", str(root), "記号", "--format", "html",
                 "--out", str(out_html)])
        # the csv quotes the cells with `,` or `"` and doubles the `"`
        self.assertEqual(out_csv.read_text(encoding="utf-8-sig"),
                         "名前,t1,t2,t3,t4\n"
                         'm,a|b,"c,d","say ""hi""",x <y> & z\n')
        # the md escapes the pipe
        self.assertEqual(out_md.read_text(encoding="utf-8"),
                         "| 名前 | t1 | t2 | t3 | t4 |\n"
                         "| --- | --- | --- | --- | --- |\n"
                         '| m | a\\|b | c,d | say "hi" | x <y> & z |\n')
        # the html escapes the text
        html = out_html.read_text(encoding="utf-8")
        self.assertIn("<td>a|b</td>", html)
        self.assertIn("<td>c,d</td>", html)
        self.assertIn("<td>say &quot;hi&quot;</td>", html)
        self.assertIn("<td>x &lt;y&gt; &amp; z</td>", html)

    def test_the_output_path_refusals(self):
        root = self.make_vault()
        exports = root.parent / (root.name + "-out")
        exports.mkdir()
        existing = exports / "there.csv"
        existing.write_bytes(b"old")
        code, text = run_cli(["view-export", str(root), "一覧",
                              "--format", "csv", "--out",
                              str(existing)])
        self.assertEqual((code, text),
                         (2, "sieve-notes: error: output_exists\n"))
        self.assertEqual(existing.read_bytes(), b"old")
        # a file inside the vault refuses before the existence check
        inside = root / "inside.csv"
        inside.write_bytes(b"old")
        code, text = run_cli(["view-export", str(root), "一覧",
                              "--format", "csv", "--out", str(inside)])
        self.assertEqual((code, text),
                         (2, "sieve-notes: error: "
                             "output_inside_vault\n"))
        self.assertEqual(inside.read_bytes(), b"old")
        # a failing write leaves no file and no temporary leftover
        code, text = run_cli(["view-export", str(root), "一覧",
                              "--format", "csv", "--out",
                              str(exports / "no" / "such.csv")])
        self.assertEqual((code, text),
                         (2, "sieve-notes: error: write_failed\n"))
        self.assertFalse((exports / "no").exists())
        # the unknown format and the missing --out refuse as options
        self.assertEqual(run_cli(["view-export", str(root), "一覧",
                                  "--format", "tsv", "--out",
                                  str(exports / "x.tsv")]),
                         (2, "sieve-notes: error: invalid_option\n"))
        self.assertEqual(run_cli(["view-export", str(root), "一覧",
                                  "--format", "csv"]),
                         (2, "sieve-notes: error: invalid_option\n"))

    def test_the_export_touches_the_output_file_only(self):
        root = self.make_vault()
        before = self.snapshot(root)
        exports = root.parent / (root.name + "-out")
        exports.mkdir()
        out = exports / "clean.csv"
        code, _ = run_cli(["view-export", str(root), "一覧", "--format",
                           "csv", "--out", str(out)])
        self.assertEqual(code, 0)
        self.assertEqual(self.snapshot(root), before)
        self.assertTrue(out.exists())
        # the refusal paths also write nothing
        run_cli(["view-export", str(root), "一覧", "--format", "csv",
                 "--out", str(out)])
        run_cli(["view-export", str(root), "一覧", "--format", "csv",
                 "--out", str(root / "in.csv")])
        run_cli(["view-export", str(root), "ない", "--format", "csv",
                 "--out", str(exports / "never.csv")])
        self.assertEqual(self.snapshot(root), before)
        self.assertFalse((exports / "never.csv").exists())
        self.assertEqual(sorted(p.name for p in exports.iterdir()),
                         ["clean.csv"])

    def test_the_refusals_ride_the_conditions(self):
        root = self.make_vault()
        code, text = run_cli(["view-export", str(root), "誤り",
                              "--format", "csv", "--out",
                              str(root.parent / "x.csv")])
        self.assertEqual((code, text),
                         (2, "sieve-notes: error: unknown_search "
                             "view=7\n"))
        self.assertFalse((root.parent / "x.csv").exists())
        code, text = run_cli(["view-export", str(root), "ない",
                              "--format", "csv", "--out",
                              str(root.parent / "x.csv")])
        self.assertEqual((code, text),
                         (2, "sieve-notes: error: name_not_found\n"))


class T33_05_WriteCommands(TempVaultTest):
    """`view-save`, `view-remove`, `view-rename`: the dry run, the
    write, the byte restores and the refusals."""

    def test_save_appends_and_replaces_in_place(self):
        root = self.make_vault()
        target = root / ".sieve-notes" / "views.json"
        original = target.read_bytes()
        dry = save_view(str(root), "新しい", columns=["name"],
                        where=["tag:x"])
        self.assertEqual(dry["action"], "dry_run")
        self.assertEqual(dry["totals"], {"views": 8, "added": 1,
                                         "changed": 0, "removed": 0})
        self.assertEqual(dry["added"], ["新しい"])
        self.assertEqual(target.read_bytes(), original)
        done = save_view(str(root), "新しい", columns=["name"],
                         where=["tag:x"], execute=True)
        self.assertEqual(done["action"], "executed")
        self.assertNotEqual(target.read_bytes(), original)
        rows = read_views(str(root))["views"]
        self.assertEqual([r["name"] for r in rows],
                         ["一覧", "下書き一覧", "優先度", "期限", "リンク",
                          "その他", "誤り", "新しい"])
        self.assertEqual(rows[-1]["where"], ["tag:x"])
        # a name that folds to an existing view replaces in place
        save_view(str(root), "ＡＢＣ", columns=["name", "path"],
                  execute=True)
        save_view(str(root), "abc", columns=["name", "tags"],
                  execute=True)
        rows = read_views(str(root))["views"]
        self.assertEqual(rows[-1]["name"], "abc")
        self.assertEqual(rows[-1]["columns"], ["name", "tags"])
        self.assertEqual(len(rows), 9)
        self.assertEqual([r["name"] for r in rows][:-2],
                         ["一覧", "下書き一覧", "優先度", "期限", "リンク",
                          "その他", "誤り"])

    def test_save_restores_the_bytes(self):
        root = self.make_vault()
        target = root / ".sieve-notes" / "views.json"
        original = target.read_bytes()
        save_view(str(root), "一覧", columns=["name", "tags"],
                  description="変える", execute=True)
        self.assertNotEqual(target.read_bytes(), original)
        back = save_view(str(root), "一覧",
                         columns=["name", "property:status", "tags",
                                  "property:priority"], execute=True)
        self.assertEqual(back["totals"]["changed"], 1)
        self.assertEqual(target.read_bytes(), original)

    def test_the_dry_run_reports_and_writes_nothing(self):
        root = self.make_vault()
        target = root / ".sieve-notes" / "views.json"
        before = self.snapshot(root)
        code, text = run_cli(["view-save", str(root), "一覧",
                              "--columns", "name,tags"])
        self.assertEqual(code, 0)
        self.assertEqual(text, "view-save dry_run\nviews 7\n"
                         "変わる 1\n  変わる 一覧\n")
        self.assertEqual(self.snapshot(root), before)
        code, text = run_cli(["view-save", str(root), "一覧",
                              "--columns", "name,tags", "--lang", "en"])
        self.assertEqual(text, "view-save dry_run\nviews 7\n"
                         "changed 1\n  changed 一覧\n")
        code, text = run_cli(["view-save", str(root), "新しい",
                              "--columns", "name"])
        self.assertEqual(text, "view-save dry_run\nviews 8\n"
                         "増える 1\n  増える 新しい\n")
        self.assertEqual(self.snapshot(root), before)

    def test_rename_round_trip_restores_the_bytes(self):
        root = self.make_vault()
        target = root / ".sieve-notes" / "views.json"
        original = target.read_bytes()
        dry = rename_view(str(root), "一覧", "表")
        self.assertEqual((dry["action"], dry["changed"]), ("dry_run",
                                                           ["表"]))
        self.assertEqual(target.read_bytes(), original)
        rename_view(str(root), "一覧", "表", execute=True)
        rows = read_views(str(root))["views"]
        self.assertEqual(rows[0]["name"], "表")
        self.assertEqual(rows[0]["columns"], ["name", "property:status",
                                              "tags",
                                              "property:priority"])
        self.assertEqual(target.read_bytes() != original, True)
        rename_view(str(root), "表", "一覧", execute=True)
        self.assertEqual(target.read_bytes(), original)

    def test_remove_and_the_inverse_operation(self):
        root = self.make_vault()
        target = root / ".sieve-notes" / "views.json"
        original = target.read_bytes()
        dry = remove_view(str(root), "誤り")
        self.assertEqual((dry["action"], dry["removed"]),
                         ("dry_run", ["誤り"]))
        self.assertEqual(dry["totals"],
                         {"views": 6, "added": 0, "changed": 0,
                          "removed": 1})
        self.assertEqual(target.read_bytes(), original)
        remove_view(str(root), "誤り", execute=True)
        self.assertEqual([r["name"] for r in read_views(str(root))
                          ["views"]],
                         ["一覧", "下書き一覧", "優先度", "期限", "リンク",
                          "その他"])
        # the removed view is the last one, so saving it back appends
        # at the same place and the original bytes come back
        save_view(str(root), "誤り", columns=["name"], search="存在しない",
                  execute=True)
        self.assertEqual(target.read_bytes(), original)

    def test_the_sort_option_of_the_cli(self):
        root = self.make_vault()
        target = root / ".sieve-notes" / "views.json"
        original = target.read_bytes()
        code, text = run_cli(["view-save", str(root), "並び",
                              "--columns", "name,property:priority",
                              "--sort", "property:priority:desc",
                              "--execute"])
        self.assertEqual(code, 0)
        rows = read_views(str(root))["views"]
        self.assertEqual(rows[-1]["sort"],
                         {"column": "property:priority",
                          "order": "desc"})
        # the missing order reads as asc in the written file
        run_cli(["view-save", str(root), "並び",
                 "--columns", "name,property:priority",
                 "--sort", "name", "--execute"])
        rows = read_views(str(root))["views"]
        self.assertEqual(rows[-1]["sort"],
                         {"column": "name", "order": "asc"})
        # a property column carries its own colons
        code, text = run_cli(["view-save", str(root), "並び",
                              "--columns", "name,property:due",
                              "--sort", "property:due:asc",
                              "--execute"])
        self.assertEqual(code, 0)
        rows = read_views(str(root))["views"]
        self.assertEqual(rows[-1]["sort"],
                         {"column": "property:due", "order": "asc"})
        # the removal brings the original bytes back
        run_cli(["view-remove", str(root), "並び", "--execute"])
        self.assertEqual(target.read_bytes(), original)

    def test_the_refusals(self):
        root = self.make_vault()
        target = root / ".sieve-notes" / "views.json"
        before = target.read_bytes()

        def refuse(args, word):
            code, text = run_cli(args)
            self.assertEqual((code, text),
                             (2, "sieve-notes: error: %s\n" % word),
                             args)
            self.assertEqual(target.read_bytes(), before)

        refuse(["view-save", str(root), "新しい"], "invalid_option")
        refuse(["view-save", str(root), "新しい", "--columns", "name",
                "--lang", "fr"], "invalid_option")
        refuse(["view-save", str(root), "x" * 61, "--columns", "name"],
               "bad_name")
        refuse(["view-save", str(root), "新しい", "--columns", ","],
               "bad_columns")
        refuse(["view-save", str(root), "新しい", "--columns", "bogus"],
               "bad_column")
        refuse(["view-save", str(root), "新しい", "--columns", "property:"],
               "bad_column")
        refuse(["view-save", str(root), "新しい", "--columns",
                "name,name"], "bad_columns")
        refuse(["view-save", str(root), "新しい", "--columns",
                ",".join("name%d" % i for i in range(13))],
               "bad_columns")
        refuse(["view-save", str(root), "新しい", "--columns", "name",
                "--sort", "tags"], "bad_sort")
        refuse(["view-save", str(root), "新しい", "--columns", "name",
                "--sort", "name:up"], "bad_sort")
        refuse(["view-save", str(root), "新しい", "--columns", "name",
                "--where", "tag:x", "--where", "tag:y", "--where",
                "tag:z", "--description", "あ" * 201], "bad_schema")
        refuse(["view-save", str(root), "一覧", "--columns", "name",
                "--where", "tag:x"] + ["--where", "tag:x"] * 20,
               "too_many")
        refuse(["view-remove", str(root), "ない"], "name_not_found")
        refuse(["view-rename", str(root), "ない", "別名"],
               "name_not_found")
        # a name another view folds to is a duplicate
        refuse(["view-rename", str(root), "一覧", "優先度"],
               "duplicate_name")
        # the write commands can target another definition file
        other = root / "other-views.json"
        other.write_bytes(canonical_text({"schema": 1, "views": [
            {"name": "別物", "columns": ["path"]},
        ]}).encode("utf-8"))
        code, text = run_cli(["view-save", str(root), "別物",
                              "--columns", "name", "--views",
                              str(other)])
        self.assertEqual(text, "view-save dry_run\nviews 1\n"
                         "変わる 1\n  変わる 別物\n")
        self.assertEqual(target.read_bytes(), before)
        run_cli(["view-save", str(root), "別物", "--columns", "name",
                 "--views", str(other), "--execute"])
        self.assertEqual(target.read_bytes(), before)
        rows = read_views(str(root), file=str(other))["views"]
        self.assertEqual(rows[0]["columns"], ["name"])
        # the too_many of the file: the 51st view refuses
        save_view(str(root), "埋め", columns=["name"], execute=True)
        rows, error = sieve_notes._views_read_for_command(
            root, None, "views")
        self.assertIsNone(error)
        self.assertEqual(len(rows), 8)
        for i in range(len(rows), 50):
            save_view(str(root), "v%d" % i, columns=["name"],
                      execute=True)
        code, text = run_cli(["view-save", str(root), "あふれ",
                              "--columns", "name"])
        self.assertEqual((code, text),
                         (2, "sieve-notes: error: too_many\n"))

    def test_the_writes_touch_the_definition_file_only(self):
        root = self.make_vault()
        make_vault(root, {"extra.txt": "keep\n", "sub/n.md": "# n\n"})
        target = root / ".sieve-notes" / "views.json"
        before = self.snapshot(root)
        self.assertIn("extra.txt", before)
        save_view(str(root), "新しい", columns=["name", "tags"],
                  execute=True)
        rename_view(str(root), "新しい", "別名", execute=True)
        after = self.snapshot(root)
        changed = {k for k in before if before[k] != after.get(k)}
        self.assertEqual(changed, {".sieve-notes/views.json"})
        self.assertEqual(after.get("extra.txt"), before["extra.txt"])
        self.assertEqual(after.get("sub/n.md"), before["sub/n.md"])
        # the inverse operation brings the definition file back, and the
        # notes of the vault are the original bytes all along
        remove_view(str(root), "別名", execute=True)
        self.assertEqual(self.snapshot(root), before)
        for rel, body in VAULT_4.items():
            self.assertEqual((root / rel).read_bytes(),
                             body.encode("utf-8"))


class T33_06_ViewProperties(TempVaultTest):
    """The property tests: random definitions and random notes build
    tables that are deterministic, re-readable and ordered, and the
    writes touch the definition file and the export target only."""

    COLUMN_POOL = ("name", "path", "tags", "links_out", "links_in",
                   "property:status", "property:priority",
                   "property:due", "property:draft", "property:aliases",
                   "property:meta", "property:note2")
    # only predicates the shipped grammar accepts (a broken one is the
    # refusal of the evaluation commands, tested above)
    PRED_POOL = ("tag:x", "tag:y", "property:status=draft",
                 "property:status=published", "orphan", "any",
                 "property:priority=3", "name:a*", "name:n*")
    VALUE_POOL = (
        "draft", "published", "", "3", "10", "2027-01-15", "true",
        "false", "x,y", 'say "hi"', "a|b", "長い値" * 40, "値",
        "<b>]", "&amp;", "タブ\t値", None,
    )

    def _random_vault(self, rng):
        notes = {}
        records = {}
        for i in range(rng.randint(2, 6)):
            name = "n%d%s.md" % (i, rng.choice("abc"))
            body = "---\n"
            values = {}
            keys = ("status", "priority", "due", "draft", "aliases",
                    "meta", "note2")
            for key in keys:
                if rng.random() < 0.45:
                    continue
                value = rng.choice(self.VALUE_POOL)
                if value is None:
                    continue
                if key == "aliases" and rng.random() < 0.5:
                    body += "aliases:\n  - alpha\n  - beta\n"
                    values[key] = ("list", "alpha, beta")
                    continue
                if key == "meta":
                    body += "meta:\n  owner: x\n"
                    values[key] = ("other", "")
                    continue
                if key == "priority" and value in ("3", "10"):
                    body += "%s: %s\n" % (key, value)
                    values[key] = ("number", value)
                    continue
                if key == "due":
                    body += "%s: 2027-01-15\n" % key
                    values[key] = ("date", "2027-01-15")
                    continue
                if key == "draft" and value in ("true", "false"):
                    body += "%s: %s\n" % (key, value)
                    values[key] = ("boolean", value)
                    continue
                if value == "":
                    body += "%s:\n" % key
                    values[key] = ("empty", "")
                    continue
                if any(ch in value for ch in (":", "#", "\t")):
                    body += '%s: "%s"\n' % (key, value.replace('"', ''))
                    values[key] = ("string", value.replace('"', ''))
                    continue
                body += "%s: %s\n" % (key, value)
                values[key] = ("string", value)
            body += "tags: [%s]\n" % rng.choice(
                ("x", "x, y", "y", ""))
            body += "---\n\nbody %s\n" % name
            values["tags"] = ("tags", body)
            notes[name] = body
            records[name] = values
        return notes, records

    def _random_view(self, rng, name):
        columns = rng.sample(self.COLUMN_POOL,
                             rng.randint(1, len(self.COLUMN_POOL)))
        item = {"name": name, "columns": columns}
        kind = rng.random()
        if kind < 0.3:
            item["where"] = [rng.choice(self.PRED_POOL)]
        elif kind < 0.45:
            item["sort"] = {"column": rng.choice(columns),
                            "order": rng.choice(("asc", "desc"))}
        elif kind < 0.55:
            item["description"] = "説明 %s" % name
        return item

    def _reference_units(self, column, name, records):
        """The typed unit of one cell for the sort comparison, computed
        from the values the vault builder wrote (never from the
        implementation)."""
        if column == "name" or column == "path":
            return ("text", name[:-3])
        if column == "tags":
            line = [ln for ln in records[name]["tags"][1].split("\n")
                    if ln.startswith("tags:")][0]
            inner = line[6:].strip()
            inner = inner[1:-1] if inner.startswith("[") else inner
            tags = sorted({t.strip() for t in inner.split(",")
                           if t.strip()})
            if not tags:
                return ("empty",)
            return ("text", ", ".join(tags))
        if column in ("links_out", "links_in"):
            return ("num", 0.0)
        kind, value = records[name].get(column[9:], ("missing", ""))
        if kind in ("number",):
            return ("num", float(value))
        if value == "" or kind in ("other", "missing", "empty"):
            return ("empty",)
        return ("text", value)

    def _assert_sorted(self, rows, view, records):
        column = view["sort"]["column"]
        descending = view["sort"]["order"] == "desc"
        for a, b in zip(rows, rows[1:]):
            ua = self._reference_units(column, a["path"], records)
            ub = self._reference_units(column, b["path"], records)
            if ua[0] == "empty" or ub[0] == "empty":
                if ua[0] == "empty" and ub[0] == "empty":
                    continue
                # the empty row sits last for both orders
                self.assertEqual(ua[0] == "empty", False,
                                 (a["path"], b["path"]))
                continue
            if ua == ub:
                self.assertLess(a["path"], b["path"],
                                (a["path"], b["path"]))
                continue
            if ua[0] != ub[0]:
                self.assertEqual(ua[0], "num",
                                 (a["path"], b["path"]))
                continue
            if ua[0] == "num":
                smaller = ua[1] < ub[1]
            else:
                fa = ua[1].casefold()
                fb = ub[1].casefold()
                smaller = fa < fb if fa != fb else ua[1] < ub[1]
            if descending:
                smaller = not smaller
            self.assertTrue(smaller, (a["path"], b["path"]))

    def test_random_definitions_and_notes(self):
        rng = random.Random(33033222)
        for case in range(24):
            notes, records = self._random_vault(rng)
            root = self.make_vault(files=notes, searches=False,
                                   views=False)
            names = []
            for i in range(3):
                name = "ビュー%d" % i
                names.append(name)
                write_definition(root, {"schema": 1, "views": [
                    self._random_view(rng, name)]})
                if i == 0:
                    continue
                # the earlier view rides in the file too
                doc = {"schema": 1, "views": []}
                for done in names:
                    item = self._random_view(rng, done)
                    doc["views"].append(item)
                write_definition(root, doc)
            read = read_views(str(root))
            self.assertEqual([r["name"] for r in read["views"]], names,
                             case)
            # the exports of this case live in one fresh folder
            exports = root.parent / (root.name + "-out")
            if not exports.exists():
                exports.mkdir()
            # the reads run twice and answer the same bytes
            for name in names:
                first = run_cli(["view-run", str(root), name, "--json"])
                second = run_cli(["view-run", str(root), name,
                                  "--json"])
                self.assertEqual(first, second, case)
                if first[0] != 0:
                    continue
                data = json.loads(first[1])
                view = next(r for r in read["views"]
                            if r["name"] == name)
                # the csv re-read carries the same rows
                out = exports / "case.csv"
                code, _ = run_cli(["view-export", str(root), name,
                                   "--format", "csv", "--out", str(out)])
                self.assertEqual(code, 0, case)
                with out.open(encoding="utf-8-sig", newline="") as fh:
                    table = list(csv.reader(fh))
                out.unlink()
                self.assertEqual(table[0],
                                 [c["label"] for c in data["columns"]],
                                 case)
                self.assertEqual(table[1:],
                                 [r["cells"] for r in data["rows"]],
                                 case)
                # every md line carries the column count (the escaped
                # pipes stay inside one cell)
                out_md = exports / "case.md"
                code, _ = run_cli(["view-export", str(root), name,
                                   "--format", "md", "--out",
                                   str(out_md)])
                lines = out_md.read_text(encoding="utf-8").split("\n")
                out_md.unlink()
                self.assertEqual(code, 0, case)
                for line in lines[2:-1]:
                    # the escaped pipes stay inside one cell
                    parts = re.split(r"(?<!\\)\|", line)
                    self.assertEqual(len(parts), len(view["columns"])
                                     + 2, (case, line))
                # the sort follows the documented order
                if view["sort"] is not None and data["rows"]:
                    self._assert_sorted(data["rows"], view, records)
                # the html carries the counts
                out_html = exports / "case.html"
                code, _ = run_cli(["view-export", str(root), name,
                                   "--format", "html", "--out",
                                   str(out_html)])
                html = out_html.read_text(encoding="utf-8")
                out_html.unlink()
                self.assertEqual(code, 0, case)
                self.assertEqual(html.count("<table>"), 1, case)
                self.assertNotIn("<script", html, case)

    def test_random_write_sequence_touches_the_definition_only(self):
        rng = random.Random(33103311)
        root = self.make_vault(views=False)
        make_vault(root, {"extra/n.md": "# n\n"})
        save_view(str(root), "開始", columns=["name"], execute=True)
        names = ["開始", "二", "三"]
        for round_no in range(24):
            before = self.snapshot(root)
            op = rng.choice(["save", "remove", "rename", "dry", "export"])
            if op == "save":
                save_view(str(root), rng.choice(names + ["追加"]),
                          columns=rng.sample(
                              ["name", "path", "tags", "links_out"],
                              rng.randint(1, 4)),
                          execute=True)
            elif op == "remove":
                remove_view(str(root), rng.choice(names + ["追加"]),
                            execute=True)
            elif op == "rename":
                rename_view(str(root), rng.choice(names[:2]), "改名",
                            execute=True)
            elif op == "dry":
                save_view(str(root), rng.choice(names), columns=["name"])
            else:
                exports = root.parent / (root.name + "-out")
                if not exports.exists():
                    exports.mkdir()
                out = exports / "round.csv"
                code, _ = run_cli(["view-export", str(root),
                                   rng.choice(names), "--format", "csv",
                                   "--out", str(out)])
                if code == 0:
                    self.assertTrue(out.exists())
                    out.unlink()
            after = self.snapshot(root)
            changed = {k for k in before if before[k] != after.get(k)}
            self.assertEqual(changed <= {".sieve-notes/views.json"},
                             True, (round_no, changed))
            self.assertFalse(
                (root / ".sieve-notes" / "views.json.tmp").exists())

    def test_random_conditions_refuse_or_match_the_find(self):
        rng = random.Random(33203321)
        root = self.make_vault()
        for case in range(40):
            preds = [rng.choice(self.PRED_POOL + ("bogus",))
                     for _ in range(rng.randint(1, 3))]
            name = "乱%d" % case
            save_view(str(root), name, columns=["name"], where=preds,
                      execute=True)
            if any(sieve_notes._parse_predicate(p)[2] is not None
                   for p in preds):
                code, text = run_cli(["view-run", str(root), name])
                self.assertEqual(code, 2, case)
                continue
            code, text = run_cli(["view-run", str(root), name,
                                  "--json"])
            self.assertEqual(code, 0, case)
            got = [r["path"] for r in json.loads(text)["rows"]]
            want = [n["path"] for n in json.loads(
                run_cli(["find", str(root), "--json"] +
                        sum([['--where', p] for p in preds],
                            []))[1])["notes"]]
            self.assertEqual(got, want, (case, preds))


class T33_07_ModuleSurface(unittest.TestCase):
    """The command surface the help names, the self-check and the README
    example."""

    def test_the_help_names_the_commands(self):
        doc = sieve_notes.__doc__
        for word in ("views PATH", "view-run PATH NAME",
                     "view-export PATH NAME", "view-save PATH NAME",
                     "view-remove PATH NAME", "--columns COL[,COL...]",
                     "--counts", "--views FILE"):
            self.assertIn(word, doc)
        self.assertIn("`view-save --execute`", doc)

    def test_the_self_check_rides_the_wheel(self):
        code, text = run_module(["--self-check"])
        self.assertEqual((code, text.strip()), (0, "self-check ok"))
        code, text = run_module(["--version"])
        self.assertEqual(text, "sieve-notes %s\n"
                         % sieve_notes.__version__)

    @unittest.skipUnless((Path(_REPO_ROOT) / "examples" / "vault_views")
                         .is_dir(),
                         "the example vault rides the repository tree")
    def test_the_readme_example_matches_the_real_output(self):
        root = Path(_REPO_ROOT) / "examples" / "vault_views"
        code, text = run_cli(["views", str(root), "--counts"])
        self.assertEqual((code, text), (0, "views 2\n"
                         "1 下書き一覧 2 rows=2\n"
                         "2 優先度 2 rows=4\n"))
        readme = (Path(_REPO_ROOT) / "README.md").read_text(
            encoding="utf-8")
        self.assertIn(text, readme)
        ja = (Path(_REPO_ROOT) / "README.ja.md").read_text(
            encoding="utf-8")
        self.assertIn(text, ja)


if __name__ == "__main__":
    unittest.main()
