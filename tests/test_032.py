"""Tests for Sieve Notes 0.36.0: the named searches of a vault live in
`.sieve-notes/searches.json` (the `find --where` predicates under a name,
written back in one canonical byte form), `searches` lists them with the
note counts of the current vault, `search-run` runs one with the `find`
output shape, `search-save` / `search-remove` / `search-rename` edit the
definition file only (a dry run by default), `find` and `props-apply`
ride a saved search with `--search`, and `diagnose --searches` observes
the `search_invalid` and `search_empty` findings.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - The random invariants run on fixed seeds, so every run is the
      same byte for byte.
"""
import hashlib
import io
import json
import os
import random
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
    SEARCH_DESCRIPTION_MAX,
    SEARCH_ERROR_WORDS,
    SEARCH_FINDING_KINDS,
    SEARCH_LANGS,
    SEARCH_NAME_MAX,
    SEARCH_PREDICATE_REASONS,
    SEARCHES_DEFINITION_RELPATH,
    SEARCHES_MAX,
    SEARCH_WHERE_MAX,
    SEARCH_WORDS,
    diagnose_vault,
    find_vault,
    props_apply_vault,
    read_searches,
    remove_search,
    rename_search,
    run_search,
    save_search,
    searches_vault,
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
    `name`, `where`, `description`, one trailing newline, non-ASCII
    characters stay as written)."""
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def write_definition(root, doc):
    folder = root / ".sieve-notes"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "searches.json"
    target.write_bytes(canonical_text(doc).encode("utf-8"))
    return target


VAULT_4 = {
    "a.md": "---\nstatus: draft\ntags: [x]\n---\n\nbody a\n",
    "b.md": "---\nstatus: published\nTags: [y]\n---\n\nbody b\n",
    "c.md": "---\nstatus: draft\n---\n\nbody c\n",
    "n1.md": "no status\n",
}

# the design values: the five searches of the request, and the counts the
# shipped `find` measures on the four notes above
DESIGN_DOC = {
    "schema": 1,
    "searches": [
        {"name": "下書き", "where": ["property:status=draft"]},
        {"name": "下書きの x タグ",
         "where": ["property:status=draft", "tag:x"]},
        {"name": "孤立", "where": ["orphan"]},
        {"name": "空", "where": ["property:status=archived"]},
        {"name": "誤り", "where": ["bogus"]},
    ],
}
DESIGN_COUNTS = [2, 1, 4, 0]


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files=VAULT_4):
        root = Path(tempfile.mkdtemp(prefix="nt032-"))
        return make_vault(root, files)


class T32_01_DefinitionFile(TempVaultTest):
    """The definition file: the canonical bytes, the reading rules and
    the closed words."""

    def test_the_vocabulary_is_closed(self):
        for words, expected in ((SEARCH_ERROR_WORDS, 8),
                                (SEARCH_PREDICATE_REASONS, 3),
                                (SEARCH_FINDING_KINDS, 2),
                                (SEARCH_LANGS, 2)):
            self.assertEqual(len(words), expected)
            self.assertEqual(len(set(words)), expected)
        self.assertEqual(
            SEARCH_ERROR_WORDS,
            ("bad_json", "bad_schema", "bad_name", "duplicate_name",
             "bad_where", "bad_predicate", "too_many", "name_not_found"))
        self.assertEqual(SEARCH_PREDICATE_REASONS,
                         ("bad_syntax", "unknown_predicate", "bad_glob"))
        for word_key, words in SEARCH_WORDS.items():
            self.assertEqual(sorted(words), ["en", "ja"])
            self.assertTrue(all(words.values()))
        self.assertEqual(FINDING_KINDS[-6:-4], ("search_invalid",
                                                "search_empty"))
        self.assertEqual(FINDING_KINDS[-4:-2], ("view_invalid",
                                                "view_empty"))
        # 0.35.0: the canvas findings ride the kinds
        self.assertEqual(FINDING_KINDS[-2:],
                         ("canvas_invalid", "canvas_file_missing"))
        self.assertEqual(len(FINDING_KINDS), 27)

    def test_the_canonical_form_of_the_write(self):
        root = self.make_vault({})
        doc = {"schema": 1, "searches": [
            {"name": "下書き", "where": ["property:status=draft"]},
            {"name": "b", "where": ["orphan"],
             "description": "仕上げる前のもの"},
        ]}
        text = canonical_text(doc)
        self.assertTrue(text.startswith('{\n  "schema": 1,'))
        self.assertIn('"name": "下書き"', text)
        self.assertNotIn("\\u", text)
        self.assertTrue(text.endswith("}\n"))
        self.assertFalse(text.endswith("\n\n"))
        target = write_definition(root, doc)
        self.assertEqual(target.read_bytes(), text.encode("utf-8"))
        # the key order of one search is name, where, description
        self.assertLess(text.index('"name": "下書き"'),
                        text.index('"where"'))
        back = read_searches(root)
        self.assertEqual([r["name"] for r in back["searches"]],
                         ["下書き", "b"])
        self.assertEqual(back["searches"][1]["description"],
                         "仕上げる前のもの")
        self.assertIsNone(back["searches"][0]["description"])
        self.assertEqual(back["errors"], [])
        # the same rows write the same bytes
        self.assertEqual(
            sieve_notes._dump_searches_doc(
                sieve_notes._searches_doc_of(back["searches"])),
            text)

    def test_a_missing_file_reads_as_no_searches(self):
        root = self.make_vault({})
        self.assertEqual(read_searches(root),
                         {"searches": [], "errors": []})

    def test_the_whole_file_defects(self):
        root = self.make_vault({})
        folder = root / ".sieve-notes"
        folder.mkdir(exist_ok=True)
        target = folder / "searches.json"
        for body, word in (
                (b"{not json", "bad_json"),
                (b"[]", "bad_schema"),
                (b'{"schema": 2, "searches": []}', "bad_schema"),
                (b'{"schema": 1}', "bad_schema"),
                (b'{"schema": 1, "searches": {}}', "bad_schema"),
                (b'{"schema": 1, "searches": [], "x": 1}', "bad_schema"),
        ):
            target.write_bytes(body)
            read = read_searches(root)
            self.assertEqual(read["searches"], [])
            self.assertEqual([r["reason"] for r in read["errors"]], [word])

    def test_the_defects_of_one_search_carry_the_number(self):
        root = self.make_vault({})
        folder = root / ".sieve-notes"
        folder.mkdir(exist_ok=True)
        target = folder / "searches.json"
        cases = [
            ([{"where": ["orphan"]}], [(1, "bad_name")], []),
            ([{"name": "a", "where": []}], [(1, "bad_where")], []),
            ([{"name": "a", "where": "orphan"}], [(1, "bad_where")], []),
            ([{"name": "a", "where": [1]}], [(1, "bad_where")], []),
            ([{"name": "a", "where": ["orphan"] * 21}],
             [(1, "too_many")], []),
            ([{"name": "ａ", "where": ["orphan"]},
              {"name": "a", "where": ["any"]}],
             [(2, "duplicate_name")], ["ａ"]),
            ([{"name": "a", "where": ["orphan"], "x": 1}],
             [(1, "bad_schema")], []),
            ([{"name": "a", "where": ["orphan"],
               "description": "あ" * (SEARCH_DESCRIPTION_MAX + 1)}],
             [(1, "bad_schema")], []),
            ([{"name": " x ", "where": ["orphan"]}], [(1, "bad_name")], []),
            ([{"name": "a\nb", "where": ["orphan"]}], [(1, "bad_name")],
             []),
            ([{"name": "a" * (SEARCH_NAME_MAX + 1),
               "where": ["orphan"]}], [(1, "bad_name")], []),
            ([{"name": "a", "where": ["orphan"]},
              {"name": "Ａ", "where": ["any"]},
              {"name": "A", "where": ["any"]}],
             [(2, "duplicate_name"), (3, "duplicate_name")], ["a"]),
        ]
        for searches, expected, names in cases:
            target.write_bytes(
                canonical_text({"schema": 1, "searches": searches})
                .encode("utf-8"))
            read = read_searches(root)
            self.assertEqual([r["name"] for r in read["searches"]], names,
                             msg=str(searches))
            self.assertEqual([(r["search"], r["reason"])
                              for r in read["errors"]], expected,
                             msg=str(searches))

    def test_the_limits_of_one_search_edge(self):
        root = self.make_vault({})
        folder = root / ".sieve-notes"
        folder.mkdir(exist_ok=True)
        target = folder / "searches.json"
        # 60 characters ride, 61 do not; 20 predicates ride, 21 do not
        good = {"name": "あ" * SEARCH_NAME_MAX,
                "where": ["any"] * SEARCH_WHERE_MAX}
        target.write_bytes(canonical_text(
            {"schema": 1, "searches": [good]}).encode("utf-8"))
        self.assertEqual(read_searches(root)["errors"], [])
        bad = {"name": "あ" * (SEARCH_NAME_MAX + 1),
               "where": ["any"] * SEARCH_WHERE_MAX}
        target.write_bytes(canonical_text(
            {"schema": 1, "searches": [bad]}).encode("utf-8"))
        self.assertEqual([r["reason"] for r in read_searches(root)
                          ["errors"]], ["bad_name"])
        target.write_bytes(canonical_text(
            {"schema": 1,
             "searches": [{"name": "a",
                           "where": ["any"] * (SEARCH_WHERE_MAX + 1)}]})
            .encode("utf-8"))
        self.assertEqual([r["reason"] for r in read_searches(root)
                          ["errors"]], ["too_many"])

    def test_the_searches_limit(self):
        root = self.make_vault({})
        folder = root / ".sieve-notes"
        folder.mkdir(exist_ok=True)
        target = folder / "searches.json"
        many = [{"name": "s%d" % i, "where": ["any"]}
                for i in range(SEARCHES_MAX)]
        target.write_bytes(canonical_text(
            {"schema": 1, "searches": many}).encode("utf-8"))
        read = read_searches(root)
        self.assertEqual(read["errors"], [])
        self.assertEqual(len(read["searches"]), SEARCHES_MAX)
        many.append({"name": "over", "where": ["any"]})
        target.write_bytes(canonical_text(
            {"schema": 1, "searches": many}).encode("utf-8"))
        read = read_searches(root)
        self.assertEqual(len(read["searches"]), SEARCHES_MAX)
        self.assertEqual(read["errors"],
                         [{"search": SEARCHES_MAX + 1,
                           "reason": "too_many"}])

    def test_a_broken_predicate_is_not_a_read_error(self):
        root = self.make_vault({})
        write_definition(root, DESIGN_DOC)
        read = read_searches(root)
        self.assertEqual(read["errors"], [])
        self.assertEqual(read["searches"][4],
                         {"name": "誤り", "where": ["bogus"],
                          "description": None})


class T32_02_SearchesCommand(TempVaultTest):
    """`searches`: the listing, the counts and the exit codes."""

    def test_the_design_counts(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        data = searches_vault(str(root), counts=True)
        self.assertEqual(data["command"], "searches")
        self.assertEqual(data["totals"], {"searches": 5})
        self.assertEqual([row["matches"] for row in data["searches"][:4]],
                         DESIGN_COUNTS)
        last = data["searches"][4]
        self.assertTrue(last["invalid"])
        self.assertEqual(last["reason"], "unknown_predicate")
        self.assertNotIn("matches", last)
        self.assertEqual(data["exit_code"], 1)
        # the rows carry the file position, the name, the predicate count
        # and, with --counts, the where texts and the description
        first = data["searches"][0]
        self.assertEqual(first["search"], 1)
        self.assertEqual(first["predicates"], 1)
        self.assertEqual(first["where"], ["property:status=draft"])
        self.assertIsNone(first["description"])

    def test_the_text_and_json_forms(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        code, text = run_cli(["searches", str(root), "--counts"])
        self.assertEqual(code, 1)
        self.assertEqual(text, "searches 5\n"
                         "1 下書き 1 matches=2\n"
                         "2 下書きの x タグ 2 matches=1\n"
                         "3 孤立 1 matches=4\n"
                         "4 空 1 matches=0\n"
                         "5 誤り invalid unknown_predicate\n")
        code, text = run_cli(["searches", str(root)])
        self.assertEqual(code, 1)
        self.assertEqual(text, "searches 5\n"
                         "1 下書き 1\n"
                         "2 下書きの x タグ 2\n"
                         "3 孤立 1\n"
                         "4 空 1\n"
                         "5 誤り invalid unknown_predicate\n")
        code, text = run_cli(["searches", str(root), "--counts", "--json"])
        self.assertEqual(code, 1)
        data = json.loads(text)
        self.assertEqual(data["command"], "searches")
        self.assertEqual([row["matches"] for row in data["searches"][:4]],
                         DESIGN_COUNTS)
        self.assertNotIn("matches", data["searches"][4])
        self.assertEqual(data["searches"][4]["reason"],
                         "unknown_predicate")

    def test_a_clean_file_exits_zero(self):
        root = self.make_vault()
        write_definition(root, {"schema": 1, "searches": [
            {"name": "a", "where": ["orphan"]}]})
        code, text = run_cli(["searches", str(root)])
        self.assertEqual((code, text), (0, "searches 1\n1 a 1\n"))
        code, text = run_cli(["searches", str(root), "--counts"])
        self.assertEqual((code, text), (0, "searches 1\n1 a 1 matches=4\n"))

    def test_a_vault_without_the_file(self):
        root = self.make_vault()
        code, text = run_cli(["searches", str(root)])
        self.assertEqual((code, text), (0, "searches 0\n"))
        code, text = run_cli(["searches", str(root), "--counts"])
        self.assertEqual((code, text), (0, "searches 0\n"))

    def test_a_structural_defect_refuses(self):
        root = self.make_vault()
        target = write_definition(root, DESIGN_DOC)
        target.write_bytes(b"{not json")
        code, text = run_cli(["searches", str(root)])
        self.assertEqual((code, text), (2, "sieve-notes: error: bad_json\n"))
        code, text = run_cli(["searches", str(root), "--json"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(text)["error"], "bad_json")
        target.write_bytes(canonical_text(
            {"schema": 1, "searches": [
                {"name": "a", "where": ["orphan"]},
                {"where": ["any"]}]}).encode("utf-8"))
        code, text = run_cli(["searches", str(root)])
        self.assertEqual(code, 2)
        self.assertEqual(text, "sieve-notes: error: bad_name search=2\n")
        code, text = run_cli(["searches", str(root), "--json"])
        data = json.loads(text)
        self.assertEqual((data["error"], data["search"]),
                         ("bad_name", 2))

    def test_another_file_rides_the_flag(self):
        root = self.make_vault()
        other = root / "elsewhere.json"
        other.write_bytes(canonical_text(
            {"schema": 1, "searches": [
                {"name": "他", "where": ["tag:x"]}]}).encode("utf-8"))
        code, text = run_cli(["searches", str(root),
                              "--searches", str(other)])
        self.assertEqual((code, text), (0, "searches 1\n1 他 1\n"))
        code, text = run_cli(["searches", str(root),
                              "--searches", str(other), "--counts"])
        self.assertEqual((code, text), (0, "searches 1\n1 他 1 matches=1\n"))
        data = searches_vault(str(root), file=str(other), counts=True)
        self.assertEqual(data["searches"][0]["matches"], 1)

    def test_the_input_gates(self):
        root = self.make_vault()
        self.assertEqual(run_cli(["searches"])[0], 2)
        self.assertEqual(run_cli(["searches", str(root), "x"])[0], 2)
        self.assertEqual(run_cli(["searches", str(root), "--lang", "fr"])
                         [0], 2)
        self.assertEqual(run_cli(["searches", str(root), "--counts"])
                         [0], 0)


class T32_03_SearchRun(TempVaultTest):
    """`search-run`: the find shape, the exact name and the refusals."""

    def test_the_result_equals_find(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        for name, preds in (("下書き", ["property:status=draft"]),
                            ("下書きの x タグ",
                             ["property:status=draft", "tag:x"]),
                            ("孤立", ["orphan"]),
                            ("空", ["property:status=archived"])):
            run_row = run_search(str(root), name)
            find_row = find_vault(str(root), predicates=preds)
            self.assertEqual(run_row["command"], "search-run")
            self.assertEqual({k: v for k, v in run_row.items()
                              if k != "command"},
                             {k: v for k, v in find_row.items()
                              if k != "command"}, msg=name)
        run_row = run_search(str(root), "下書き")
        self.assertEqual([n["path"] for n in run_row["notes"]],
                         ["a.md", "c.md"])
        self.assertEqual(run_row["totals"], {"notes": 2})
        code, text = run_cli(["search-run", str(root), "下書き"])
        self.assertEqual((code, text), (0, "notes 2\na.md\nc.md\n"))
        code, text = run_cli(["search-run", str(root), "下書き", "--json"])
        self.assertEqual(json.loads(text)["command"], "search-run")

    def test_the_name_matches_exactly(self):
        root = self.make_vault()
        write_definition(root, {"schema": 1, "searches": [
            {"name": "ａ", "where": ["orphan"]}]})
        # no pattern, no fold: a* does not run, a does not hit ａ
        self.assertEqual(run_search(str(root), "a*")["error"],
                         "name_not_found")
        self.assertEqual(run_search(str(root), "a")["error"],
                         "name_not_found")
        self.assertEqual(run_search(str(root), "ａ")["totals"],
                         {"notes": 4})

    def test_the_refusals(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        result = run_search(str(root), "ない")
        self.assertEqual((result["error"], result["exit_code"]),
                         ("name_not_found", 2))
        result = run_search(str(root), "誤り")
        self.assertEqual(result["error"], "bad_predicate")
        self.assertEqual((result["search"], result["predicate"],
                          result["reason"]), (5, 1, "unknown_predicate"))
        self.assertEqual(result["exit_code"], 2)
        code, text = run_cli(["search-run", str(root), "誤り"])
        self.assertEqual((code, text),
                         (2, "sieve-notes: error: bad_predicate search=5\n"))
        # a broken definition refuses before the name looks up
        target = root / ".sieve-notes" / "searches.json"
        target.write_bytes(b"{not json")
        self.assertEqual(run_search(str(root), "下書き")["error"],
                         "bad_json")
        self.assertEqual(run_search(str(root), "ない")["error"],
                         "bad_json")
        self.assertEqual(run_cli(["search-run", str(root), "x"])[0], 2)
        self.assertEqual(run_cli(["search-run", str(root)])[0], 2)


class T32_04_WriteCommands(TempVaultTest):
    """`search-save`, `search-remove`, `search-rename`: the dry run, the
    write, the byte restores and the refusals."""

    def snapshot(self, root):
        out = {}
        for p in sorted(root.rglob("*")):
            if p.is_file():
                # the POSIX separators keep the keys the same on Windows
                out[p.relative_to(root).as_posix()] = hashlib.sha256(
                    p.read_bytes()).hexdigest()
        return out

    def test_save_appends_and_replaces_in_place(self):
        root = self.make_vault()
        target = write_definition(root, DESIGN_DOC)
        original = target.read_bytes()
        dry = save_search(str(root), "新しい", where=["tag:x"])
        self.assertEqual(dry["action"], "dry_run")
        self.assertEqual(dry["totals"], {"searches": 6, "added": 1,
                                         "changed": 0, "removed": 0})
        self.assertEqual(dry["added"], ["新しい"])
        self.assertEqual(target.read_bytes(), original)
        done = save_search(str(root), "新しい", where=["tag:x"],
                           execute=True)
        self.assertEqual(done["action"], "executed")
        self.assertNotEqual(target.read_bytes(), original)
        rows = read_searches(root)["searches"]
        self.assertEqual([r["name"] for r in rows],
                         ["下書き", "下書きの x タグ", "孤立", "空", "誤り",
                          "新しい"])
        # the replace keeps the position of the replaced search
        save_search(str(root), "下書き",
                    where=["property:status=draft", "tag:x"],
                    execute=True)
        rows = read_searches(root)["searches"]
        self.assertEqual(rows[0]["where"],
                         ["property:status=draft", "tag:x"])
        self.assertEqual([r["name"] for r in rows][1], "下書きの x タグ")

    def test_save_restores_the_bytes(self):
        root = self.make_vault()
        target = write_definition(root, DESIGN_DOC)
        original = target.read_bytes()
        save_search(str(root), "下書き",
                    where=["property:status=draft", "tag:x"],
                    description="変える", execute=True)
        self.assertNotEqual(target.read_bytes(), original)
        back = save_search(str(root), "下書き",
                           where=["property:status=draft"], execute=True)
        self.assertEqual(back["totals"]["changed"], 1)
        self.assertEqual(target.read_bytes(), original)

    def test_the_dry_run_reports_and_writes_nothing(self):
        root = self.make_vault()
        target = write_definition(root, DESIGN_DOC)
        before = self.snapshot(root)
        code, text = run_cli(["search-save", str(root), "下書き", "--where",
                              "property:status=draft", "--where", "tag:x"])
        self.assertEqual(code, 0)
        self.assertEqual(text, "search-save dry_run\nsearches 5\n"
                         "変わる 1\n  変わる 下書き\n")
        self.assertEqual(self.snapshot(root), before)
        code, text = run_cli(["search-save", str(root), "下書き", "--where",
                              "property:status=draft", "--where", "tag:x",
                              "--lang", "en"])
        self.assertEqual(text, "search-save dry_run\nsearches 5\n"
                         "changed 1\n  changed 下書き\n")
        code, text = run_cli(["search-save", str(root), "新しい", "--where",
                              "tag:x"])
        self.assertEqual(text, "search-save dry_run\nsearches 6\n"
                         "増える 1\n  増える 新しい\n")
        self.assertEqual(self.snapshot(root), before)

    def test_rename_round_trip_restores_the_bytes(self):
        root = self.make_vault()
        target = write_definition(root, DESIGN_DOC)
        original = target.read_bytes()
        dry = rename_search(str(root), "下書き", "草稿")
        self.assertEqual((dry["action"], dry["changed"]),
                         ("dry_run", ["草稿"]))
        self.assertEqual(target.read_bytes(), original)
        rename_search(str(root), "下書き", "草稿", execute=True)
        rows = read_searches(root)["searches"]
        self.assertEqual(rows[0]["name"], "草稿")
        self.assertEqual(rows[0]["where"], ["property:status=draft"])
        self.assertEqual(target.read_bytes() != original, True)
        rename_search(str(root), "草稿", "下書き", execute=True)
        self.assertEqual(target.read_bytes(), original)

    def test_remove_and_the_inverse_operation(self):
        root = self.make_vault()
        target = write_definition(root, DESIGN_DOC)
        original = target.read_bytes()
        dry = remove_search(str(root), "誤り")
        self.assertEqual((dry["action"], dry["removed"]),
                         ("dry_run", ["誤り"]))
        self.assertEqual(dry["totals"],
                         {"searches": 4, "added": 0, "changed": 0,
                          "removed": 1})
        self.assertEqual(target.read_bytes(), original)
        remove_search(str(root), "誤り", execute=True)
        self.assertEqual([r["name"] for r in read_searches(root)
                          ["searches"]],
                         ["下書き", "下書きの x タグ", "孤立", "空"])
        # the removed search is the last one, so saving it back appends
        # at the same place and the original bytes come back
        save_search(str(root), "誤り", where=["bogus"], execute=True)
        self.assertEqual(target.read_bytes(), original)

    def test_the_write_touches_the_definition_file_only(self):
        root = self.make_vault()
        make_vault(root, {"extra.txt": "keep\n", "sub/n.md": "# n\n"})
        target = write_definition(root, DESIGN_DOC)
        before = self.snapshot(root)
        self.assertIn("extra.txt", before)
        save_search(str(root), "新しい", where=["tag:x"], execute=True)
        rename_search(str(root), "新しい", "別名", execute=True)
        after = self.snapshot(root)
        changed = {k for k in before
                   if before[k] != after.get(k)}
        self.assertEqual(changed, {".sieve-notes/searches.json"})
        self.assertEqual(after.get("extra.txt"), before["extra.txt"])
        self.assertEqual(after.get("sub/n.md"), before["sub/n.md"])
        # the inverse operation brings the definition file back, and the
        # notes of the vault are the original bytes all along
        remove_search(str(root), "別名", execute=True)
        self.assertEqual(self.snapshot(root), before)
        for rel, body in VAULT_4.items():
            self.assertEqual((root / rel).read_bytes(),
                             body.encode("utf-8"))

    def test_the_definition_file_is_canonical_after_the_write(self):
        root = self.make_vault()
        target = write_definition(root, DESIGN_DOC)
        # a hand-written file (other spacing, escaped Japanese) becomes
        # canonical on the first write
        hand = json.dumps(DESIGN_DOC, indent=4, ensure_ascii=True) + "\n"
        target.write_bytes(hand.encode("utf-8"))
        save_search(str(root), "手書き", where=["orphan"], execute=True)
        text = target.read_bytes().decode("utf-8")
        self.assertIn('"name": "手書き"', text)
        rows = read_searches(root)["searches"]
        again = sieve_notes._dump_searches_doc(
            sieve_notes._searches_doc_of(rows))
        self.assertEqual(text, again)
        self.assertNotIn("\\u", text)

    def test_no_temporary_file_stays(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        save_search(str(root), "新しい", where=["tag:x"], execute=True)
        folder = root / ".sieve-notes"
        self.assertEqual([p.name for p in sorted(folder.iterdir())],
                         ["searches.json"])

    def test_save_creates_the_folder(self):
        root = self.make_vault()
        self.assertFalse((root / ".sieve-notes").exists())
        result = save_search(str(root), "a", where=["orphan"],
                             execute=True)
        self.assertEqual(result["totals"]["added"], 1)
        self.assertTrue((root / ".sieve-notes" / "searches.json").is_file())

    def test_the_refusals_of_the_write_commands(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        cases = [
            (save_search(str(root), "", where=["orphan"]), "bad_name"),
            (save_search(str(root), " x ", where=["orphan"]), "bad_name"),
            (save_search(str(root), "a", where=[]), "bad_where"),
            (save_search(str(root), "a", where=["orphan"] * 21),
             "too_many"),
            (save_search(str(root), "a", where=["orphan"],
                         description="あ" * (SEARCH_DESCRIPTION_MAX + 1)),
             "bad_schema"),
            (remove_search(str(root), "ない"), "name_not_found"),
            (rename_search(str(root), "ない", "x"), "name_not_found"),
            (rename_search(str(root), "下書き", ""), "bad_name"),
            (rename_search(str(root), "下書き", "孤立"), "duplicate_name"),
            (rename_search(str(root), "下書き", "下書きの ｘ タグ"),
             "duplicate_name"),
        ]
        for result, word in cases:
            self.assertEqual(result["error"], word, msg=word)
            self.assertEqual(result["exit_code"], 2)
        # the fold also drives the replace: Z replaces ｚ in place, and
        # a different content reports the change
        save_search(str(root), "ｚ", where=["any"], execute=True)
        self.assertEqual([r["name"] for r in read_searches(root)
                          ["searches"]][-1], "ｚ")
        replaced = save_search(str(root), "Z", where=["any"])
        self.assertEqual(replaced["totals"]["changed"], 0)
        self.assertEqual(replaced["added"], [])
        replaced = save_search(str(root), "Z", where=["orphan"])
        self.assertEqual(replaced["totals"]["changed"], 1)
        save_search(str(root), "Z", where=["orphan"], execute=True)
        rows = read_searches(root)["searches"]
        self.assertEqual(rows[-1]["name"], "Z")
        # 6 searches now; fill up to the limit and refuse the next one
        while len(read_searches(root)["searches"]) < SEARCHES_MAX:
            save_search(str(root), "s%d" % len(read_searches(root)
                                               ["searches"]),
                        where=["any"], execute=True)
        full = save_search(str(root), "one more", where=["any"])
        self.assertEqual(full["error"], "too_many")
        dry = save_search(str(root), "one more", where=["any"],
                          execute=False)
        self.assertEqual(dry["error"], "too_many")

    def test_the_write_failure_word(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        original = sieve_notes._write_searches_definition

        def broken(target, rows):
            return "write_failed"

        sieve_notes._write_searches_definition = broken
        try:
            result = save_search(str(root), "新しい", where=["tag:x"],
                                 execute=True)
            self.assertEqual((result["error"], result["exit_code"]),
                             ("write_failed", 2))
        finally:
            sieve_notes._write_searches_definition = original
        # the dry run never reaches the write
        result = save_search(str(root), "新しい", where=["tag:x"])
        self.assertEqual(result["action"], "dry_run")

    def test_the_json_form_of_the_write_commands(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        code, text = run_cli(["search-save", str(root), "新しい", "--where",
                              "tag:x", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(text)
        self.assertEqual(data["command"], "search-save")
        self.assertEqual(data["action"], "dry_run")
        self.assertEqual(data["totals"], {"searches": 6, "added": 1,
                                          "changed": 0, "removed": 0})
        self.assertEqual(data["added"], ["新しい"])
        self.assertEqual(data["changed"], [])
        self.assertEqual(data["removed"], [])
        run_cli(["search-save", str(root), "新しい", "--where", "tag:x",
                 "--execute"])
        code, text = run_cli(["search-rename", str(root), "新しい", "別名",
                              "--execute", "--json"])
        data = json.loads(text)
        self.assertEqual((data["action"], data["changed"]),
                         ("executed", ["別名"]))

    def test_the_input_gates(self):
        root = self.make_vault()
        self.assertEqual(run_cli(["search-save", str(root), "a"])[0], 2)
        self.assertEqual(run_cli(["search-save", str(root), "a", "--where"])
                         [0], 2)
        self.assertEqual(run_cli(["search-remove", str(root)])[0], 2)
        self.assertEqual(run_cli(["search-rename", str(root), "a"])[0], 2)
        self.assertEqual(run_cli(["search-save", str(root), "a", "--where",
                                  "orphan", "--extra"])[0], 0)


class T32_05_SearchOptionAndDiagnose(TempVaultTest):
    """`find --search`, `props-apply --search` and
    `diagnose --searches`."""

    def test_find_rides_a_saved_search(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        # the saved search alone
        self.assertEqual(find_vault(str(root), predicates=(),
                                    search="下書き")["totals"],
                         {"notes": 2})
        # the saved search AND the --where predicates
        result = find_vault(str(root), predicates=["tag:x"],
                            search="下書き")
        self.assertEqual([n["path"] for n in result["notes"]], ["a.md"])
        # the saved search AND the --property conditions
        result = find_vault(str(root), predicates=(),
                            properties=["status=draft"], search="孤立")
        self.assertEqual([n["path"] for n in result["notes"]],
                         ["a.md", "c.md"])
        code, text = run_cli(["find", str(root), "--search", "下書き"])
        self.assertEqual((code, text), (0, "notes 2\na.md\nc.md\n"))
        code, text = run_cli(["find", str(root), "--search", "下書きの x タグ",
                              "--where", "tag:x"])
        self.assertEqual((code, text), (0, "notes 1\na.md\n"))
        # the CLI keeps the empty-condition gate with --search absent
        self.assertEqual(run_cli(["find", str(root)])[0], 2)

    def test_find_refuses_like_search_run(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        result = find_vault(str(root), predicates=(), search="ない")
        self.assertEqual((result["error"], result["exit_code"]),
                         ("name_not_found", 2))
        result = find_vault(str(root), predicates=(), search="誤り")
        self.assertEqual(result["error"], "bad_predicate")
        self.assertEqual((result["search"], result["predicate"],
                          result["reason"]), (5, 1, "unknown_predicate"))
        # a broken --where refuses first (the --where positions stay the
        # positions of the --where flags)
        result = find_vault(str(root), predicates=["bogus"],
                            search="下書き")
        self.assertEqual((result["error"], result["where"],
                          result["reason"]),
                         ("invalid_option", 1, "unknown_predicate"))
        # a structurally broken file refuses
        target = root / ".sieve-notes" / "searches.json"
        target.write_bytes(canonical_text(
            {"schema": 1, "searches": [{"name": "a"}]}).encode("utf-8"))
        result = find_vault(str(root), predicates=(), search="a")
        self.assertEqual((result["error"], result["search"]),
                         ("bad_where", 1))

    def test_props_apply_selects_the_saved_search(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        ops = [{"op": "set", "key": "reviewed", "type": "boolean",
                "value": True}]
        plan = props_apply_vault(str(root), ops=ops, search="下書き")
        self.assertEqual(plan["action"], "dry_run")
        self.assertEqual([n["path"] for n in plan["notes"]],
                         ["a.md", "c.md"])
        self.assertEqual(plan["totals"],
                         {"notes": 2, "changed": 2, "rejected": 0})
        # --search AND --where narrow the targets together
        plan = props_apply_vault(str(root), ops=ops, search="下書き",
                                 where=["tag:x"])
        self.assertEqual([n["path"] for n in plan["notes"]], ["a.md"])
        # the notes stay untouched in the dry run
        for rel, body in VAULT_4.items():
            self.assertEqual((root / rel).read_bytes(),
                             body.encode("utf-8"))

    def test_diagnose_reports_the_saved_search_findings(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        data = diagnose_vault(str(root), searches=True)
        self.assertEqual(data["counts"]["search_invalid"], 1)
        self.assertEqual(data["counts"]["search_empty"], 1)
        rows = [f for f in data["findings"]
                if f["kind"].startswith("search")]
        self.assertEqual(rows[0],
                         {"note": "空", "line": 4, "kind": "search_empty"})
        self.assertEqual(rows[1],
                         {"note": "誤り", "line": 5,
                          "kind": "search_invalid",
                          "reason": "unknown_predicate"})
        self.assertEqual(data["exit_code"], 0)
        code, text = run_cli(["diagnose", str(root), "--searches"])
        self.assertEqual(code, 1)
        self.assertIn("search_invalid 1", text)
        self.assertIn("search_empty 1", text)
        self.assertIn("空:4 search_empty", text)
        self.assertIn("誤り:5 search_invalid unknown_predicate", text)
        code, text = run_cli(["diagnose", str(root), "--searches",
                              "--json"])
        self.assertEqual(code, 1)
        data = json.loads(text)
        self.assertEqual(data["counts"]["search_invalid"], 1)

    def test_diagnose_without_the_flag_stays_the_same(self):
        root = self.make_vault()
        write_definition(root, DESIGN_DOC)
        without = diagnose_vault(str(root))
        self.assertNotIn("search_invalid", without["counts"])
        self.assertNotIn("search_empty", without["counts"])
        code, text = run_cli(["diagnose", str(root)])
        self.assertEqual(code, 0)
        self.assertNotIn("search_invalid", text)
        # --strict keeps its meaning next to the searches exit
        code, text = run_cli(["diagnose", str(root), "--searches",
                              "--strict"])
        self.assertEqual(code, 1)
        clean = self.make_vault()
        write_definition(clean, {"schema": 1, "searches": [
            {"name": "a", "where": ["orphan"]}]})
        self.assertEqual(diagnose_vault(str(clean),
                                        searches=True)["exit_code"], 0)
        self.assertEqual(run_cli(["diagnose", str(clean), "--searches"])[0],
                         0)

    def test_diagnose_refuses_a_broken_definition(self):
        root = self.make_vault()
        target = write_definition(root, DESIGN_DOC)
        target.write_bytes(b"{not json")
        result = diagnose_vault(str(root), searches=True)
        self.assertEqual((result["error"], result["exit_code"]),
                         ("bad_json", 2))
        target.write_bytes(canonical_text(
            {"schema": 1, "searches": [
                {"name": "a", "where": ["orphan"]},
                {"name": "", "where": ["any"]}]}).encode("utf-8"))
        result = diagnose_vault(str(root), searches=True)
        self.assertEqual((result["error"], result["search"]),
                         ("bad_name", 2))
        code, text = run_cli(["diagnose", str(root), "--searches"])
        self.assertEqual((code, text),
                         (2, "sieve-notes: error: bad_name search=2\n"))

    def test_the_explicit_file_rides_diagnose(self):
        root = self.make_vault()
        other = root / "elsewhere.json"
        other.write_bytes(canonical_text(
            {"schema": 1, "searches": [
                {"name": "他", "where": ["tag:x"]},
                {"name": "悪い", "where": ["bogus"]}]}).encode("utf-8"))
        data = diagnose_vault(str(root), searches=True,
                              searches_file=str(other))
        self.assertEqual(data["counts"]["search_invalid"], 1)
        self.assertEqual(data["counts"]["search_empty"], 0)
        code, text = run_cli(["diagnose", str(root), "--searches",
                              "--searches-file", str(other)])
        self.assertEqual(code, 1)
        # the file flag without the checks flag is an input error
        self.assertEqual(run_cli(["diagnose", str(root), "--searches-file",
                                  str(other)])[0], 2)


class T32_06_SearchesProperties(TempVaultTest):
    """The fixed-seed invariants: no exceptions on arbitrary input, the
    read/write round trip, the byte equality of the writes and the
    equality of `search-run` with `find`."""

    NAME_POOL = ["下書き", "a", "Ａ", "x タグ", "s" * SEARCH_NAME_MAX,
                 "s" * (SEARCH_NAME_MAX + 1), " 先頭 ", "終わり ",
                 "ｚ", "Z", "名前 42", "レ", ""]

    PRED_POOL = ["orphan", "any", "property:status=draft", "tag:x",
                 "name:a*", "path:*.md", "links-to:b", "linked-from:b",
                 "bogus", "name:", "tag:", "property:status", "path:a**b"]

    def test_the_random_definitions_round_trip(self):
        rng = random.Random(20321224)
        for round_no in range(60):
            count = rng.choice([0, 1, 2, 3, 5])
            searches = []
            for _ in range(count):
                name = rng.choice(self.NAME_POOL) or "あ"
                where = [rng.choice(self.PRED_POOL)
                         for _ in range(rng.randint(1, 4))]
                item = {"name": name, "where": where}
                if rng.random() < 0.3:
                    item["description"] = rng.choice(
                        ["説明", "x" * SEARCH_DESCRIPTION_MAX,
                         "y" * (SEARCH_DESCRIPTION_MAX + 1), ""])
                searches.append(item)
            doc = {"schema": 1, "searches": searches}
            root = self.make_vault({})
            target = write_definition(root, doc)
            original = target.read_bytes()
            read = read_searches(root)
            # the reading never raises and the errors carry closed words
            for rec in read["errors"]:
                self.assertIn(rec["reason"], SEARCH_ERROR_WORDS)
            # read -> write -> read keeps the content, and the write of
            # the same rows is byte-identical
            again = sieve_notes._dump_searches_doc(
                sieve_notes._searches_doc_of(read["searches"]))
            target.write_bytes(again.encode("utf-8"))
            second = read_searches(root)
            self.assertEqual(second["searches"], read["searches"],
                             msg=round_no)
            self.assertEqual(
                sieve_notes._dump_searches_doc(
                    sieve_notes._searches_doc_of(second["searches"])),
                again)
            if not read["errors"]:
                # a fully well-formed file writes its own bytes back
                self.assertEqual(again.encode("utf-8"), original,
                                 msg=round_no)

    def test_the_arbitrary_bytes_never_raise(self):
        rng = random.Random(31203222)
        root = self.make_vault({})
        folder = root / ".sieve-notes"
        folder.mkdir(exist_ok=True)
        target = folder / "searches.json"
        for _ in range(120):
            body = bytes(rng.randrange(256) for _ in
                         range(rng.randint(0, 80)))
            target.write_bytes(body)
            read = read_searches(root)
            self.assertIsInstance(read["searches"], list)
            for rec in read["errors"]:
                self.assertIn(rec["reason"],
                             ("bad_json", "bad_schema", "bad_name",
                              "duplicate_name", "bad_where", "too_many"))

    def test_the_random_runs_equal_find(self):
        rng = random.Random(32220321)
        root = self.make_vault()
        for round_no in range(40):
            preds = [rng.choice(self.PRED_POOL)
                     for _ in range(rng.randint(1, 3))]
            name = "s%d" % round_no
            save_search(str(root), name, where=preds, execute=True)
            run_row = run_search(str(root), name)
            if any(_parse_reason(p) for p in preds):
                self.assertEqual(run_row["error"], "bad_predicate")
                continue
            find_row = find_vault(str(root), predicates=preds)
            self.assertEqual({k: v for k, v in run_row.items()
                              if k != "command"},
                             {k: v for k, v in find_row.items()
                              if k != "command"}, msg=str(preds))

    def test_the_write_sequence_touches_the_definition_file_only(self):
        rng = random.Random(32032222)
        root = self.make_vault()
        make_vault(root, {"extra/n.md": "# n\n"})
        target = write_definition(root, DESIGN_DOC)
        names = ["下書き", "下書きの x タグ", "孤立", "空", "誤り"]
        for round_no in range(30):
            before = self.snapshot_all(root)
            op = rng.choice(["save", "remove", "rename", "dry"])
            if op == "save":
                save_search(str(root), rng.choice(names + ["追加"]),
                            where=[rng.choice(self.PRED_POOL)],
                            execute=True)
            elif op == "remove":
                remove_search(str(root), rng.choice(names + ["追加"]),
                              execute=True)
            elif op == "rename":
                rename_search(str(root), rng.choice(names), "改名",
                              execute=True)
            else:
                save_search(str(root), rng.choice(names),
                            where=[rng.choice(self.PRED_POOL)])
            after = self.snapshot_all(root)
            for rel in before:
                if rel == ".sieve-notes/searches.json":
                    continue
                self.assertEqual(before[rel], after.get(rel), msg=rel)

    def snapshot_all(self, root):
        out = {}
        for p in sorted(root.rglob("*")):
            if p.is_file():
                # the POSIX separators keep the keys the same on Windows
                out[p.relative_to(root).as_posix()] = hashlib.sha256(
                    p.read_bytes()).hexdigest()
        return out


def _parse_reason(text):
    _w, _a, reason = sieve_notes._parse_predicate(text)
    return reason


class T32_07_ModuleSurface(unittest.TestCase):
    """The command surface the help names, and the self-check."""

    def test_the_help_names_the_commands(self):
        doc = sieve_notes.__doc__
        for word in ("searches PATH", "search-run PATH NAME",
                     "search-save PATH NAME", "search-remove PATH NAME",
                     "search-rename PATH NAME", "--search NAME",
                     "--counts"):
            self.assertIn(word, doc)
        self.assertIn("`search-save --execute`", doc)

    def test_the_self_check_rides_the_wheel(self):
        code, text = run_module(["--self-check"])
        self.assertEqual((code, text.strip()), (0, "self-check ok"))
        code, text = run_module(["--version"])
        self.assertEqual(text, "sieve-notes %s\n"
                         % sieve_notes.__version__)

    @unittest.skipUnless((Path(_REPO_ROOT) / "examples" / "vault_searches")
                         .is_dir(),
                         "the example vault rides the repository tree")
    def test_the_readme_example_matches_the_real_output(self):
        root = Path(_REPO_ROOT) / "examples" / "vault_searches"
        code, text = run_cli(["searches", str(root), "--counts"])
        self.assertEqual((code, text), (0, "searches 2\n"
                         "1 下書き 1 matches=2\n"
                         "2 下書きの x タグ 2 matches=1\n"))
        readme = (Path(_REPO_ROOT) / "README.md").read_text(
            encoding="utf-8")
        self.assertIn(text, readme)
        ja = (Path(_REPO_ROOT) / "README.ja.md").read_text(
            encoding="utf-8")
        self.assertIn(text, ja)


if __name__ == "__main__":
    unittest.main()
