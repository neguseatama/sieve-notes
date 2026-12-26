"""Tests for Sieve Notes 0.27.0: the properties of a note (the leading
`---` YAML or `+++` TOML region) are observed with a closed type list and
rewritten by `props-apply` under the byte rules: only the lines of the
touched keys change, the comment of a touched line survives, the body
never moves, and the execution is undoable with `undo`.

Conventions:
    - One vault per test, written under a temporary directory.
    - No test measures time and compares it.
    - The random-note invariants run on fixed seeds, so every run is the
      same byte for byte.
"""
import io
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import sieve_notes
from sieve_notes import (
    PropertyOpError,
    apply_property_ops,
    diagnose_vault,
    find_vault,
    index_vault,
    load_properties_definition,
    parse_properties,
    props_apply_vault,
    props_file,
    props_inventory_vault,
    tags_vault,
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


N1 = (
    "---\n"
    "title: \"Plan: 2027\"   # keep\n"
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
    "  multi\n"
    "  line\n"
    "---\n"
    "Body\n"
)

N1_CRLF = N1.replace("\n", "\r\n")
N1_BOM = b"\xef\xbb\xbf" + N1_CRLF.encode("utf-8")

TOML_NOTE = (
    "+++\n"
    "title = \"x\"\n"
    "n = 3\n"
    "ok = false\n"
    "when = 2027-01-15\n"
    "tags = [\"a\", \"b\"]\n"
    "# a full-line comment\n"
    "[table]\n"
    "inner = 1\n"
    "+++\n"
    "Body\n"
)

INVENTORY_VAULT = {
    "a.md": "---\nstatus: draft\ntags: [x]\n---\nBody a\n",
    "b.md": "---\nstatus: published\nTags: [y]\n---\nBody b\n",
    "c.md": "---\nstatus: draft\n---\nBody c\n",
}

DEFINITION = {
    "schema": 1,
    "keys": {
        "status": {"type": "string", "required": True,
                   "description": "the state of the note",
                   "example": "draft",
                   "values": ["draft", "published"]},
    },
}


class TempVaultTest(unittest.TestCase):
    """A tiny vault per test, written under a temporary directory."""

    def make_vault(self, files):
        root = Path(tempfile.mkdtemp(prefix="nt027-"))
        return make_vault(root, files)

    def note_file(self, body):
        root = Path(tempfile.mkdtemp(prefix="nt027-"))
        p = root / "n.md"
        if isinstance(body, bytes):
            p.write_bytes(body)
        else:
            # write_bytes, not write_text: the Windows text mode would
            # turn the \n of the body into \r\n, and the byte rules of
            # these tests compare read_bytes with the text above
            p.write_bytes(body.encode("utf-8"))
        return p


class T27_01_Parse(TempVaultTest):
    """The closed types of the bundled note (the shapes of the request)."""

    def test_the_bundled_note_types(self):
        parsed = parse_properties(N1)
        self.assertEqual(parsed["format"], "yaml")
        self.assertEqual(parsed["start"], 0)
        self.assertEqual(parsed["end"], 14)
        got = [(e["key"], e["type"], e["editable"])
               for e in parsed["entries"]]
        self.assertEqual(got, [
            ("title", "string", True),
            ("tags", "list", True),
            ("draft", "boolean", True),
            ("priority", "number", True),
            ("due", "date", True),
            ("aliases", "list", True),
            ("meta", "other", False),
            ("note", "other", False),
        ])
        by_key = {e["key"]: e for e in parsed["entries"]}
        self.assertEqual(by_key["title"]["value"], "Plan: 2027")
        self.assertEqual(by_key["tags"]["items"], ["a", "b"])
        self.assertEqual(by_key["tags"]["list_style"], "inline")
        self.assertEqual(by_key["aliases"]["items"], ["alpha", "beta"])
        self.assertEqual(by_key["aliases"]["list_style"], "block")
        self.assertEqual(by_key["aliases"]["item_indent"], "  ")
        self.assertEqual(by_key["meta"]["start"], 9)
        self.assertEqual(by_key["meta"]["end"], 10)
        self.assertEqual(by_key["note"]["end"], 13)

    def test_the_comment_of_a_quoted_value_is_not_part_of_it(self):
        parsed = parse_properties(N1)
        title = parsed["entries"][0]
        self.assertEqual(title["value"], "Plan: 2027")

    def test_the_region_ends_before_a_blank_line(self):
        self.assertEqual(parse_properties("---\ntitle: x\n\nBody\n")
                         ["format"], "none")
        self.assertEqual(parse_properties("---\ntitle: x")
                         ["format"], "none")
        self.assertEqual(parse_properties("Body\n---\ntitle: x\n---\n")
                         ["format"], "none")

    def test_empty_and_stray_and_duplicates_are_other(self):
        parsed = parse_properties(
            "---\n"
            "draft:\n"
            "nothing here\n"
            "flag: true\n"
            "flag: false\n"
            "---\n")
        got = [(e["key"], e["type"], e["editable"])
               for e in parsed["entries"]]
        self.assertEqual(got, [
            ("draft", "empty", True),
            ("nothing here", "other", False),
            ("flag", "other", False),
            ("flag", "other", False),
        ])

    def test_full_line_comments_are_ignored_on_read(self):
        parsed = parse_properties(
            "---\n# a comment\ntitle: x   # tail\n---\n")
        got = [(e["key"], e["type"]) for e in parsed["entries"]]
        self.assertEqual(got, [("title", "string")])

    def test_number_and_word_notations(self):
        # the shapes decide the type: only lowercase true/false, plain
        # integers and decimals, and the two date forms are special
        shapes = {
            "1e3": "string", "0x1A": "string", ".inf": "string",
            "yes": "string", "on": "string", "True": "string",
            "TRUE": "string", "no": "string", "Null": "string",
            "1_000": "string", "+3": "string", "3.": "string",
            ".5": "string", "-": "string", "2027-1-5": "string",
            "2027-01-15T10:20:30+09:00": "string", "a:b": "string",
            "null": "empty", "~": "empty",
            "true": "boolean", "false": "boolean",
            "3": "number", "-2": "number", "3.5": "number",
            "2027-01-15": "date",
            "2027-01-15T10:20:30": "date",
            "2027-01-15T10:20:30Z": "date",
        }
        lines = ["---"]
        order = []
        for i, (value, _kind) in enumerate(shapes.items()):
            lines.append("k%d: %s" % (i, value))
            order.append("k%d" % i)
        lines.append("---")
        parsed = parse_properties("\n".join(lines) + "\n")
        got = {e["key"]: e["type"] for e in parsed["entries"]}
        for i, (value, kind) in enumerate(shapes.items()):
            self.assertEqual(got["k%d" % i], kind,
                             "value %r typed %s, expected %s"
                             % (value, got["k%d" % i], kind))

    def test_a_bare_value_with_a_colon_space_is_other(self):
        parsed = parse_properties("---\nbroken: a: b\n---\n")
        self.assertEqual(parsed["entries"][0]["type"], "other")

    def test_toml_shapes(self):
        parsed = parse_properties(TOML_NOTE)
        self.assertEqual(parsed["format"], "toml")
        got = [(e["key"], e["type"], e["editable"])
               for e in parsed["entries"]]
        self.assertEqual(got, [
            ("title", "string", True),
            ("n", "number", True),
            ("ok", "boolean", True),
            ("when", "date", True),
            ("tags", "list", True),
            ("[table]", "other", False),
        ])
        by_key = {e["key"]: e for e in parsed["entries"]}
        self.assertEqual(by_key["tags"]["items"], ["a", "b"])
        self.assertEqual(by_key["[table]"]["end"], 8)
        # a bare value is not a written TOML form: reported, not editable
        bare = parse_properties("+++\nname = value\n+++\n")
        self.assertEqual(bare["entries"][0]["type"], "other")
        # the RFC 3339 forms are dates in a TOML region
        rfc = parse_properties(
            "+++\nwhen = 2027-01-15T10:20:30Z\nat = 2027-01-15T10:20:30+09:00\n"
            "frac = 2027-01-15T10:20:30.5Z\n+++\n")
        got = {e["key"]: e["type"] for e in rfc["entries"]}
        self.assertEqual(got, {"when": "date", "at": "date",
                               "frac": "date"})

    def test_inline_lists_with_nested_items_are_other(self):
        parsed = parse_properties("---\nnest: [a, [b]]\nempty: []\n---\n")
        got = [(e["key"], e["type"]) for e in parsed["entries"]]
        self.assertEqual(got, [("nest", "other"), ("empty", "list")])

    def test_block_lists_with_nested_items_are_other(self):
        parsed = parse_properties(
            "---\nnest:\n  - a\n  - b: c\n---\n")
        self.assertEqual(parsed["entries"][0]["type"], "other")
        ragged = parse_properties("---\nrag:\n - a\n   - b\n---\n")
        self.assertEqual(ragged["entries"][0]["type"], "other")

    def test_anchors_flow_and_block_scalars_are_other(self):
        parsed = parse_properties(
            "---\na: &anchor x\nb: *anchor\nc: !!tag x\nd: {k: v}\n"
            "e: |\n  text\nf: >\n  text\n---\n")
        self.assertTrue(all(e["type"] == "other" and not e["editable"]
                            for e in parsed["entries"]))
        self.assertEqual([e["key"] for e in parsed["entries"]],
                         ["a", "b", "c", "d", "e", "f"])


class T27_02_OpDesignValues(TempVaultTest):
    """The rewrite design values: one line per touched key, the comment
    and every other byte verbatim."""

    def setUp(self):
        self.p = self.note_file(N1)
        self.text = N1

    def apply(self, ops):
        return apply_property_ops(self.text, ops)

    def test_set_number(self):
        got = self.apply([{"op": "set", "key": "priority",
                           "type": "number", "value": 4}])
        self.assertIn("priority: 4\n", got)
        self.assertIn("title: \"Plan: 2027\"   # keep\n", got)
        self.assertIn("Body\n", got)

    def test_list_add_inline_keeps_the_separator_style(self):
        got = self.apply([{"op": "list_add", "key": "tags", "value": "c"}])
        self.assertIn("tags: [a, b, c]\n", got)

    def test_list_add_block_grows_at_the_item_indent(self):
        got = self.apply([{"op": "list_add", "key": "aliases",
                           "value": "gamma"}])
        self.assertIn("  - beta\n  - gamma\n", got)

    def test_remove_deletes_the_line(self):
        got = self.apply([{"op": "remove", "key": "draft"}])
        self.assertNotIn("draft", got)
        self.assertIn("priority: 3\n", got)

    def test_rename_key_touches_the_key_only(self):
        got = self.apply([{"op": "rename_key", "key": "title",
                           "new_key": "name"}])
        self.assertIn("name: \"Plan: 2027\"   # keep\n", got)
        self.assertNotIn("title", got)

    def test_set_string_quotes_when_the_text_needs_it(self):
        got = self.apply([{"op": "set", "key": "title", "type": "string",
                           "value": "a: b"}])
        self.assertIn("title: \"a: b\"   # keep\n", got)

    def test_set_string_quotes_a_boolean_reading(self):
        got = self.apply([{"op": "set", "key": "title", "type": "string",
                           "value": True}])
        self.assertIn("title: \"true\"   # keep\n", got)
        got = self.apply([{"op": "set", "key": "title", "type": "string",
                           "value": "true"}])
        self.assertIn("title: \"true\"   # keep\n", got)

    def test_set_writes_the_declared_type(self):
        got = self.apply([{"op": "set", "key": "priority",
                           "type": "string", "value": 4}])
        self.assertIn("priority: \"4\"\n", got)

    def test_a_new_key_lands_before_the_closing_delimiter(self):
        got = self.apply([{"op": "set", "key": "status", "type": "string",
                           "value": "draft"}])
        self.assertIn("status: draft\n---\nBody\n", got)
        got = self.apply([{"op": "list_add", "key": "topics",
                           "value": "z"}])
        self.assertIn("topics:\n  - z\n---\nBody\n", got)

    def test_set_empty_writes_a_bare_key(self):
        got = self.apply([{"op": "set", "key": "draft", "type": "empty",
                           "value": None}])
        self.assertNotIn("draft: true", got)
        self.assertIn("draft:\n", got)
        got = self.apply([{"op": "set", "key": "ghost", "type": "empty",
                           "value": None}])
        self.assertIn("ghost:\n---\n", got)

    def test_a_set_on_a_block_list_keeps_the_block_shape(self):
        got = self.apply([{"op": "set", "key": "aliases", "type": "list",
                           "value": ["one", "two"]}])
        self.assertIn("aliases:\n  - one\n  - two\n", got)

    def test_a_set_on_an_inline_list_keeps_the_one_line_shape(self):
        got = self.apply([{"op": "set", "key": "tags", "type": "list",
                           "value": ["x"]}])
        self.assertIn("tags: [x]\n", got)

    def test_a_set_on_a_scalar_makes_a_block_list(self):
        got = self.apply([{"op": "set", "key": "priority", "type": "list",
                           "value": [1, 2]}])
        self.assertIn("priority:\n  - 1\n  - 2\n", got)

    def test_a_scalar_set_on_a_block_list_makes_one_line(self):
        got = self.apply([{"op": "set", "key": "aliases",
                           "type": "string", "value": "one"}])
        self.assertIn("aliases: one\n", got)
        self.assertNotIn("- alpha", got)

    def test_list_remove_takes_the_first_match_out(self):
        got = self.apply([{"op": "list_remove", "key": "tags",
                           "value": "a"}])
        self.assertIn("tags: [b]\n", got)
        got = self.apply([{"op": "list_remove", "key": "aliases",
                           "value": "alpha"}])
        self.assertIn("  - beta\n", got)
        self.assertNotIn("alpha", got)

    def test_list_remove_of_a_missing_value_refuses(self):
        with self.assertRaises(PropertyOpError) as ctx:
            self.apply([{"op": "list_remove", "key": "tags",
                         "value": "zz"}])
        self.assertEqual(ctx.exception.word, "key_missing")

    def test_the_ops_run_in_order(self):
        got = self.apply([
            {"op": "rename_key", "key": "title", "new_key": "name"},
            {"op": "set", "key": "name", "type": "string", "value": "N"},
        ])
        self.assertIn("name: N   # keep\n", got)


class T27_03_Rejections(TempVaultTest):
    """One rejection keeps the note untouched; the words are closed."""

    def setUp(self):
        self.p = self.note_file(N1)
        self.text = N1

    def apply(self, ops):
        return apply_property_ops(self.text, ops)

    def test_not_editable_for_other_keys(self):
        for ops in (
            [{"op": "set", "key": "meta.owner", "type": "string",
              "value": "y"}],
            [{"op": "set", "key": "note", "type": "string", "value": "y"}],
            [{"op": "remove", "key": "meta"}],
            [{"op": "list_add", "key": "meta", "value": "x"}],
            [{"op": "rename_key", "key": "note", "new_key": "memo"}],
        ):
            with self.assertRaises(PropertyOpError) as ctx:
                self.apply(ops)
            self.assertEqual(ctx.exception.word, "not_editable")

    def test_type_mismatch_for_list_ops_on_scalars(self):
        with self.assertRaises(PropertyOpError) as ctx:
            self.apply([{"op": "list_add", "key": "priority",
                         "value": "x"}])
        self.assertEqual(ctx.exception.word, "type_mismatch")
        with self.assertRaises(PropertyOpError) as ctx:
            self.apply([{"op": "list_remove", "key": "draft",
                         "value": "x"}])
        self.assertEqual(ctx.exception.word, "type_mismatch")

    def test_key_missing_and_key_exists(self):
        with self.assertRaises(PropertyOpError) as ctx:
            self.apply([{"op": "remove", "key": "ghost"}])
        self.assertEqual(ctx.exception.word, "key_missing")
        with self.assertRaises(PropertyOpError) as ctx:
            self.apply([{"op": "rename_key", "key": "title",
                         "new_key": "draft"}])
        self.assertEqual(ctx.exception.word, "key_exists")
        with self.assertRaises(PropertyOpError) as ctx:
            self.apply([{"op": "rename_key", "key": "ghost",
                         "new_key": "memo"}])
        self.assertEqual(ctx.exception.word, "key_missing")

    def test_no_properties_for_everything_but_set(self):
        text = "Body only\n"
        for ops in (
            [{"op": "remove", "key": "a"}],
            [{"op": "list_add", "key": "a", "value": "x"}],
            [{"op": "list_remove", "key": "a", "value": "x"}],
            [{"op": "rename_key", "key": "a", "new_key": "b"}],
        ):
            with self.assertRaises(PropertyOpError) as ctx:
                apply_property_ops(text, ops)
            self.assertEqual(ctx.exception.word, "no_properties")

    def test_one_rejection_keeps_the_whole_note(self):
        got = props_apply_vault(
            self.p.parent, ops=[
                {"op": "set", "key": "priority", "type": "number",
                 "value": 9},
                {"op": "set", "key": "meta.owner", "type": "string",
                 "value": "y"},
            ], notes=("n.md",))
        self.assertEqual(got["exit_code"], 1)
        self.assertEqual(got["totals"]["changed"], 0)
        self.assertEqual(got["totals"]["rejected"], 1)
        self.assertEqual(got["notes"][0]["rejects"][0]["word"],
                         "not_editable")
        self.assertEqual(self.p.read_bytes(), N1.encode("utf-8"))

    def test_the_library_refuses_an_op_outside_the_closed_shape(self):
        for ops in (
            [{"op": "ghost", "key": "a"}],
            [{"op": "set", "key": "a", "type": "ghost", "value": 1}],
            [{"op": "set", "key": "a", "type": "number", "value": "x"}],
            [{"op": "set", "key": "a", "type": "string", "value": ["b"]}],
            [{"op": "set", "key": "a", "type": "string", "value": "b\nc"}],
            [{"op": "set", "key": "a", "type": "list", "value": "b"}],
            [{"op": "remove", "key": "a", "extra": 1}],
            [{"op": "rename_key", "key": "a", "new_key": ":b"}],
            [{"op": "rename_key", "key": "a", "new_key": ""}],
            [{"op": "set", "key": "", "type": "string", "value": "x"}],
            [{"op": "set", "key": " b", "type": "string", "value": "x"}],
        ):
            with self.assertRaises(PropertyOpError):
                apply_property_ops(self.text, ops)

    def test_a_key_with_a_blank_matches_when_it_exists(self):
        text = "---\na b: x\n---\n"
        got = apply_property_ops(text, [{"op": "set", "key": "a b",
                                         "type": "string", "value": "y"}])
        self.assertIn("a b: y\n", got)


class T27_04_Bytes(TempVaultTest):
    """The byte rules: untouched lines verbatim, the note newline for the
    written lines, determinism and the undo round trip."""

    def test_empty_ops_change_nothing(self):
        p = self.note_file(N1)
        before = p.read_bytes()
        got = props_apply_vault(p.parent, ops=[], notes=("n.md",))
        self.assertEqual(got["exit_code"], 0)
        self.assertEqual(got["totals"]["changed"], 0)
        self.assertEqual(p.read_bytes(), before)

    def test_the_same_input_and_ops_give_the_same_bytes(self):
        p = self.note_file(N1)
        ops = [{"op": "set", "key": "priority", "type": "number",
                "value": 4},
               {"op": "list_add", "key": "tags", "value": "c"}]
        root = p.parent
        log1 = root.parent / "u1.json"
        log2 = root.parent / "u2.json"
        first = props_apply_vault(root, ops=ops, notes=("n.md",),
                                  execute=True, undo_log_path=str(log1))
        after_first = p.read_bytes()
        (root / "n.md").write_bytes(N1.encode("utf-8"))
        second = props_apply_vault(root, ops=ops, notes=("n.md",),
                                   execute=True, undo_log_path=str(log2))
        self.assertEqual(first["action"], "executed")
        self.assertEqual(second["action"], "executed")
        self.assertEqual(p.read_bytes(), after_first)

    def test_crlf_and_bom_notes_write_their_own_newline(self):
        for body in (N1_CRLF.encode("utf-8"), N1_BOM):
            p = self.note_file(body)
            got = props_apply_vault(
                p.parent, ops=[{"op": "set", "key": "priority",
                                "type": "number", "value": 4},
                               {"op": "list_add", "key": "tags",
                                "value": "c"}],
                notes=("n.md",), execute=True,
                undo_log_path=str(p.parent.parent / "u.json"))
            self.assertEqual(got["exit_code"], 0)
            data = p.read_bytes()
            expected = body.replace(b"priority: 3", b"priority: 4") \
                .replace(b"tags: [a, b]", b"tags: [a, b, c]")
            self.assertEqual(data, expected)
            self.assertIn(b"priority: 4\r\n", data)
            self.assertIn(b"tags: [a, b, c]\r\n", data)
            self.assertNotIn(b"priority: 4\n",
                             data.replace(b"\r\n", b"\x00"))
            # the undo restores the original bytes
            undo = sieve_notes.undo_apply_log(p.parent.parent / "u.json")
            self.assertEqual(undo["exit_code"], 0)
            self.assertEqual(p.read_bytes(), body)

    def test_a_cp932_note_keeps_its_encoding(self):
        body = "---\ntitle: 題名\n---\n本文\n".encode("cp932")
        p = self.note_file(body)
        got = props_apply_vault(
            p.parent, ops=[{"op": "set", "key": "title", "type": "string",
                            "value": "新的"}],
            notes=("n.md",), execute=True,
            undo_log_path=str(p.parent.parent / "u.json"))
        self.assertEqual(got["exit_code"], 0)
        # the text is safe as a plain scalar, so it stays bare
        self.assertIn("title: 新的".encode("cp932"), p.read_bytes())
        undo = sieve_notes.undo_apply_log(p.parent.parent / "u.json")
        self.assertEqual(undo["exit_code"], 0)
        self.assertEqual(p.read_bytes(), body)

    def test_a_new_character_the_encoding_cannot_carry_refuses(self):
        body = "---\ntitle: 名前\n---\n".encode("cp932")
        p = self.note_file(body)
        got = props_apply_vault(
            p.parent, ops=[{"op": "set", "key": "title", "type": "string",
                            "value": "𩸽"}],
            notes=("n.md",))
        self.assertEqual(got["exit_code"], 1)
        self.assertEqual(got["blocked"][0]["word"], "unencodable")
        self.assertEqual(p.read_bytes(), body)

    def test_the_body_and_the_untouched_lines_stay_verbatim(self):
        p = self.note_file(N1)
        got = props_apply_vault(
            p.parent, ops=[{"op": "set", "key": "priority",
                            "type": "number", "value": 4}],
            notes=("n.md",), execute=True,
            undo_log_path=str(p.parent.parent / "u.json"))
        data = p.read_text(encoding="utf-8")
        for line in N1.split("\n"):
            if line.startswith("priority"):
                continue
            self.assertIn(line, data)
        self.assertEqual(data.split("---\n")[-1], "Body\n")

    def test_an_execute_stops_when_a_file_changed_since_the_plan(self):
        root = self.make_vault({"n.md": N1})
        ops = [{"op": "set", "key": "priority", "type": "number",
                "value": 4}]
        plan = props_apply_vault(root, ops=ops, notes=("n.md",))
        self.assertEqual(plan["action"], "dry_run")
        # the gate compares the bytes the plan saw with the bytes on disk
        # right before the writes: the change lands between the two
        real_read = sieve_notes._read_note_bytes
        calls = {"n": 0}

        def sneaky(path, max_bytes):
            data, reason = real_read(path, max_bytes)
            if path.name == "n.md":
                calls["n"] += 1
                if calls["n"] == 2:
                    path.write_text(
                        N1.replace("priority: 3", "priority: 5"),
                        encoding="utf-8")
            return data, reason

        sieve_notes._read_note_bytes = sneaky
        try:
            done = props_apply_vault(root, ops=ops, notes=("n.md",),
                                     execute=True,
                                     undo_log_path=str(root.parent
                                                       / "u.json"))
        finally:
            sieve_notes._read_note_bytes = real_read
        self.assertEqual(done["action"], "blocked")
        self.assertEqual(done["blocked"][0]["word"], "source_changed")
        self.assertIn("priority: 5",
                      (root / "n.md").read_text(encoding="utf-8"))

    def test_an_undo_log_inside_the_vault_refuses(self):
        root = self.make_vault({"n.md": N1})
        done = props_apply_vault(
            root, ops=[{"op": "set", "key": "priority", "type": "number",
                        "value": 4}], notes=("n.md",), execute=True,
            undo_log_path=str(root / "inside.json"))
        self.assertEqual(done["error"], "invalid_option")
        self.assertIn("priority: 3",
                      (root / "n.md").read_text(encoding="utf-8"))


class T27_05_NoProperties(TempVaultTest):
    """A set on a note without properties opens the region; the other
    ops refuse with `no_properties`."""

    def test_set_opens_a_yaml_region_before_the_body(self):
        p = self.note_file("Body\n")
        got = props_apply_vault(
            p.parent, ops=[{"op": "set", "key": "status", "type": "string",
                            "value": "draft"}],
            notes=("n.md",), execute=True,
            undo_log_path=str(p.parent.parent / "u.json"))
        self.assertEqual(got["exit_code"], 0)
        self.assertEqual(p.read_text(encoding="utf-8"),
                         "---\nstatus: draft\n---\nBody\n")

    def test_set_toml_opens_a_toml_region(self):
        p = self.note_file("Body\n")
        got = props_apply_vault(
            p.parent, ops=[{"op": "set", "key": "n", "type": "number",
                            "value": 3}],
            notes=("n.md",), execute=True, new_format="toml",
            undo_log_path=str(p.parent.parent / "u.json"))
        self.assertEqual(p.read_text(encoding="utf-8"),
                         "+++\nn = 3\n+++\nBody\n")
        self.assertEqual(got["exit_code"], 0)

    def test_the_region_form_follows_the_crlf_and_bom_of_the_note(self):
        cases = (
            ("Body\r\n".encode("utf-8"),
             "---\r\nstatus: draft\r\n---\r\nBody\r\n".encode("utf-8")),
            (b"\xef\xbb\xbfBody\n",
             b"\xef\xbb\xbf---\nstatus: draft\n---\nBody\n"),
        )
        for body, expected in cases:
            p = self.note_file(body)
            got = props_apply_vault(
                p.parent, ops=[{"op": "set", "key": "status",
                                "type": "string", "value": "draft"}],
                notes=("n.md",), execute=True,
                undo_log_path=str(p.parent.parent / "u.json"))
            self.assertEqual(got["exit_code"], 0)
            self.assertEqual(p.read_bytes(), expected)

    def test_an_empty_note_gets_a_region(self):
        p = self.note_file("")
        got = props_apply_vault(
            p.parent, ops=[{"op": "set", "key": "status", "type": "string",
                            "value": "draft"}],
            notes=("n.md",), execute=True,
            undo_log_path=str(p.parent.parent / "u.json"))
        self.assertEqual(got["exit_code"], 0)
        self.assertEqual(p.read_text(encoding="utf-8"),
                         "---\nstatus: draft\n---\n")

    def test_an_unclosed_region_counts_as_none(self):
        p = self.note_file("---\ntitle: x\nBody\n")
        got = props_apply_vault(
            p.parent, ops=[{"op": "set", "key": "status", "type": "string",
                            "value": "draft"}],
            notes=("n.md",))
        self.assertEqual(got["notes"][0]["changes"], [
            {"after": "---"}, {"after": "status: draft"},
            {"after": "---"},
        ])
        undo = got  # the plan form carries the rows only
        self.assertTrue(undo)

    def test_other_ops_refuse_without_properties(self):
        p = self.note_file("Body\n")
        got = props_apply_vault(p.parent, ops=[{"op": "remove",
                                                "key": "a"}],
                                notes=("n.md",))
        self.assertEqual(got["totals"]["rejected"], 1)
        self.assertEqual(got["notes"][0]["rejects"][0]["word"],
                         "no_properties")


class T27_06_TOMLRewrite(TempVaultTest):
    """The TOML region reads and writes like the YAML one."""

    def setUp(self):
        self.p = self.note_file(TOML_NOTE)

    def test_set_string_is_always_quoted_in_toml(self):
        got = apply_property_ops(TOML_NOTE, [
            {"op": "set", "key": "title", "type": "string",
             "value": "a b"}])
        self.assertIn("title = \"a b\"\n", got)

    def test_set_number_boolean_and_date(self):
        got = apply_property_ops(TOML_NOTE, [
            {"op": "set", "key": "n", "type": "number", "value": 5},
            {"op": "set", "key": "ok", "type": "boolean", "value": True},
            {"op": "set", "key": "when", "type": "date",
             "value": "2027-02-20"},
        ])
        self.assertIn("n = 5\n", got)
        self.assertIn("ok = true\n", got)
        self.assertIn("when = 2027-02-20\n", got)

    def test_list_add_keeps_the_one_line_array(self):
        got = apply_property_ops(TOML_NOTE, [
            {"op": "list_add", "key": "tags", "value": "c"}])
        self.assertIn("tags = [\"a\", \"b\", \"c\"]\n", got)

    def test_rename_key_and_set_empty(self):
        got = apply_property_ops(TOML_NOTE, [
            {"op": "rename_key", "key": "n", "new_key": "count"}])
        self.assertIn("count = 3\n", got)
        with self.assertRaises(PropertyOpError) as ctx:
            apply_property_ops(TOML_NOTE, [
                {"op": "set", "key": "n", "type": "empty", "value": None}])
        self.assertEqual(ctx.exception.word, "type_mismatch")

    def test_the_table_part_stays_verbatim(self):
        got = apply_property_ops(TOML_NOTE, [
            {"op": "set", "key": "n", "type": "number", "value": 5}])
        self.assertIn("[table]\ninner = 1\n", got)
        self.assertEqual(got.split("[table]")[1], "\ninner = 1\n+++\nBody\n")

    def test_a_new_list_is_a_one_line_array_in_toml(self):
        got = apply_property_ops(TOML_NOTE, [
            {"op": "list_add", "key": "topics", "value": "z"}])
        self.assertIn("topics = [\"z\"]\n", got)


class T27_07_Inventory(TempVaultTest):
    """The vault aggregation: the note counts, the types, the top values
    and the spelling variants."""

    def test_the_three_note_design(self):
        root = self.make_vault(INVENTORY_VAULT)
        data = props_inventory_vault(root)
        self.assertEqual(data["totals"],
                         {"notes": 3, "keys": 3, "key_variants": 1})
        rows = {row["key"]: row for row in data["keys"]}
        self.assertEqual(rows["status"]["notes"], 3)
        self.assertEqual(rows["status"]["paths"],
                         ["a.md", "b.md", "c.md"])
        self.assertEqual(rows["status"]["types"], ["string"])
        self.assertEqual(rows["status"]["values"],
                         [{"value": "draft", "count": 2,
                           "paths": ["a.md", "c.md"]},
                          {"value": "published", "count": 1,
                           "paths": ["b.md"]}])
        self.assertEqual(rows["tags"]["notes"], 1)
        self.assertEqual(rows["Tags"]["notes"], 1)
        self.assertEqual(data["key_variants"], [["Tags", "tags"]])

    def test_list_values_count_elements(self):
        root = self.make_vault({
            "a.md": "---\ntags: [x, y]\n---\n",
            "b.md": "---\ntags:\n  - x\n---\n",
        })
        data = props_inventory_vault(root)
        row = data["keys"][0]
        self.assertEqual(row["key"], "tags")
        self.assertEqual(row["paths"], ["a.md", "b.md"])
        self.assertEqual(row["values"],
                         [{"value": "x", "count": 2,
                           "paths": ["a.md", "b.md"]},
                          {"value": "y", "count": 1,
                           "paths": ["a.md"]}])

    def test_the_key_order_is_notes_descending_then_code_points(self):
        root = self.make_vault({
            "a.md": "---\nalpha: 1\nbeta: 1\ngamma: 1\ndelta: 1\n---\n",
            "b.md": "---\nalpha: 2\nbeta: 2\n---\n",
        })
        data = props_inventory_vault(root)
        self.assertEqual([row["key"] for row in data["keys"]],
                         ["alpha", "beta", "delta", "gamma"])

    def test_top_caps_the_value_rows(self):
        root = self.make_vault({
            "a.md": "---\nk: a\n---\n", "b.md": "---\nk: b\n---\n",
            "c.md": "---\nk: c\n---\n",
        })
        data = props_inventory_vault(root, top=2)
        self.assertEqual(len(data["keys"][0]["values"]), 2)

    def test_the_variant_fold(self):
        root = self.make_vault({
            "a.md": "---\nMy Key: 1\nmy_key: 2\n---\n",
        })
        data = props_inventory_vault(root)
        self.assertEqual(data["key_variants"], [["My Key", "my_key"]])


class T27_08_Definition(TempVaultTest):
    """The definition file at `.sieve-notes/properties.json` and the four
    property findings of `diagnose --properties`."""

    def write_definition(self, root, doc):
        folder = root / ".sieve-notes"
        folder.mkdir(exist_ok=True)
        (folder / "properties.json").write_text(
            json.dumps(doc, ensure_ascii=False), encoding="utf-8")

    def test_a_valid_definition_loads(self):
        root = self.make_vault(INVENTORY_VAULT)
        self.write_definition(root, DEFINITION)
        loaded = load_properties_definition(
            root / ".sieve-notes" / "properties.json")
        self.assertIsNone(loaded["error"])
        self.assertIn("status", loaded["definition"]["keys"])

    def test_unknown_keys_and_bad_types_refuse_with_one_key_name(self):
        root = self.make_vault(INVENTORY_VAULT)
        self.write_definition(root, {"schema": 1, "keys": {}, "extra": 1})
        loaded = load_properties_definition(
            root / ".sieve-notes" / "properties.json")
        self.assertEqual(loaded["error"],
                         {"key": "extra", "reason": "unknown_key"})
        self.write_definition(root, {"schema": 1, "keys": {"status": {
            "type": "text"}}})
        loaded = load_properties_definition(
            root / ".sieve-notes" / "properties.json")
        self.assertEqual(loaded["error"],
                         {"key": "status", "reason": "bad_type"})
        self.write_definition(root, {"schema": 2, "keys": {}})
        loaded = load_properties_definition(
            root / ".sieve-notes" / "properties.json")
        self.assertEqual(loaded["error"]["reason"], "bad_schema")
        self.write_definition(root, {"keys": {}})
        loaded = load_properties_definition(
            root / ".sieve-notes" / "properties.json")
        self.assertEqual(loaded["error"]["reason"], "bad_schema")
        self.write_definition(root, {"schema": 1, "keys": {"status": {
            "type": "string", "values": "draft"}}})
        loaded = load_properties_definition(
            root / ".sieve-notes" / "properties.json")
        self.assertEqual(loaded["error"]["reason"], "bad_values")
        self.write_definition(root, {"schema": 1, "keys": {"status": {
            "type": "string", "required": "yes"}}})
        loaded = load_properties_definition(
            root / ".sieve-notes" / "properties.json")
        self.assertEqual(loaded["error"]["reason"], "bad_required")

    def test_the_three_findings_of_the_definition(self):
        root = self.make_vault({
            "ok.md": "---\nstatus: draft\n---\n",
            "bad_value.md": "---\nstatus: archived\n---\n",
            "bad_type.md": "---\nstatus: 3\n---\n",
            "missing.md": "Body\n",
            "variant.md": "---\nStatus: draft\n---\n",
        })
        self.write_definition(root, DEFINITION)
        data = diagnose_vault(root, properties=True)
        self.assertEqual(data["exit_code"], 0)
        rows = [(f["note"], f["line"], f["kind"], f["name"])
                for f in data["findings"] if
                f["kind"].startswith("property")]
        self.assertIn(("bad_value.md", 2, "property_value_not_allowed",
                       "status"), rows)
        self.assertIn(("bad_type.md", 2, "property_type_mismatch",
                       "status"), rows)
        self.assertIn(("missing.md", 1, "property_missing_required",
                       "status"), rows)
        self.assertIn(("variant.md", 2, "property_key_variant", "Status"),
                      rows)
        self.assertNotIn(("ok.md", 2, "property_type_mismatch", "status"),
                         rows)
        counts = {k: data["counts"][k] for k in sieve_notes.PROP_FINDING_KINDS}
        self.assertEqual(counts, {
            "property_missing_required": 1,
            "property_type_mismatch": 1,
            "property_value_not_allowed": 1,
            "property_key_variant": 1,
        })

    def test_the_value_check_rides_a_list_definition(self):
        root = self.make_vault({
            "a.md": "---\ntags: [x, ghost]\n---\n",
        })
        self.write_definition(root, {"schema": 1, "keys": {"tags": {
            "type": "list", "values": ["x", "y"]}}})
        data = diagnose_vault(root, properties=True)
        rows = [(f["note"], f["kind"], f["name"]) for f in data["findings"]
                if f["kind"].startswith("property")]
        self.assertIn(("a.md", "property_value_not_allowed", "tags"), rows)

    def test_without_a_definition_only_intra_note_variants_fire(self):
        root = self.make_vault({
            "a.md": "---\ntags: [x]\nTags: [y]\n---\n",
            "b.md": "---\ntags: [x]\n---\n",
        })
        data = diagnose_vault(root, properties=True)
        rows = [(f["note"], f["kind"], f["name"]) for f in data["findings"]
                if f["kind"].startswith("property")]
        self.assertIn(("a.md", "property_key_variant", "tags"), rows)
        self.assertIn(("a.md", "property_key_variant", "Tags"), rows)
        self.assertNotIn(("b.md", "property_key_variant", "tags"), rows)

    def test_a_schema_file_overrides_the_vault_file(self):
        root = self.make_vault(INVENTORY_VAULT)
        self.write_definition(root, DEFINITION)
        other = root / "other.json"
        other.write_text(json.dumps({"schema": 1, "keys": {
            "status": {"type": "number", "required": True}}}),
            encoding="utf-8")
        data = diagnose_vault(root, properties=True, properties_schema=other)
        rows = [(f["note"], f["kind"]) for f in data["findings"]
                if f["kind"].startswith("property")]
        self.assertIn(("a.md", "property_type_mismatch"), rows)
        self.assertIn(("b.md", "property_type_mismatch"), rows)
        self.assertIn(("c.md", "property_type_mismatch"), rows)

    def test_a_malformed_definition_refuses_the_run(self):
        root = self.make_vault(INVENTORY_VAULT)
        folder = root / ".sieve-notes"
        folder.mkdir()
        (folder / "properties.json").write_text("{ no json", encoding="utf-8")
        data = diagnose_vault(root, properties=True)
        self.assertEqual(data["exit_code"], 2)
        self.assertEqual(data["error"], "invalid_properties")
        self.assertEqual(data["key"], "-")
        self.assertEqual(data["reason"], "bad_json")

    def test_the_definition_file_is_invisible_to_the_scan(self):
        root = self.make_vault(INVENTORY_VAULT)
        before = index_vault(root)
        self.write_definition(root, DEFINITION)
        after = index_vault(root)
        self.assertEqual(before["totals"], after["totals"])
        self.assertEqual(before["exit_code"], after["exit_code"])


class T27_09_CLI(TempVaultTest):
    """The CLI of the three commands: the words, the counts and the exit
    codes 0 / 1 / 2."""

    def setUp(self):
        self.root = self.make_vault({
            "n.md": N1,
            "plain.md": "Body\n",
        })
        self.ops = self.root / "ops.json"
        self.ops.write_text(json.dumps({
            "schema": 1,
            "ops": [{"op": "set", "key": "priority", "type": "number",
                     "value": 4}],
        }), encoding="utf-8")
        self.log_dir = Path(tempfile.mkdtemp(prefix="nt027-log-"))
        self.log = self.log_dir / "undo.json"

    def test_props_reports_the_entries(self):
        code, out = run_cli(["props", str(self.root / "n.md")])
        self.assertEqual(code, 0)
        self.assertEqual(out, "format yaml\n"
                              "title string editable\n"
                              "tags list editable\n"
                              "draft boolean editable\n"
                              "priority number editable\n"
                              "due date editable\n"
                              "aliases list editable\n"
                              "meta other not_editable\n"
                              "note other not_editable\n")
        code, out = run_cli(["props", "--values",
                             str(self.root / "n.md")])
        self.assertEqual(code, 0)
        self.assertIn("title string editable Plan: 2027\n", out)
        self.assertIn("tags list editable [a, b]\n", out)
        self.assertIn("meta other not_editable\n", out)
        code, out = run_cli(["props", str(self.root / "plain.md")])
        self.assertEqual(out, "format none\n")

    def test_props_refuses_missing_and_broken_input(self):
        code, out = run_cli(["props", str(self.root / "ghost.md")])
        self.assertEqual(code, 2)
        self.assertIn("error: input_not_found", out)
        code, out = run_cli(["props", str(self.root)])
        self.assertEqual(code, 2)
        self.assertIn("error: not_a_directory", out)

    def test_props_inventory_text_gates_the_value_texts(self):
        root = self.make_vault(INVENTORY_VAULT)
        code, out = run_cli(["props-inventory", str(root)])
        self.assertEqual(code, 0)
        self.assertIn("status notes=3 types=string values=2\n", out)
        self.assertNotIn("draft", out)
        self.assertNotIn("note a.md", out)
        code, out = run_cli(["props-inventory", "--values", str(root)])
        self.assertIn("  draft 2\n", out)
        self.assertIn("  published 1\n", out)
        self.assertIn("key_variants 1\n  Tags tags\n", out)
        self.assertNotIn("note a.md", out)
        code, out = run_cli(["props-inventory", "--notes", str(root)])
        self.assertIn("status notes=3 types=string values=2\n"
                      "  note a.md\n  note b.md\n  note c.md\n", out)
        self.assertNotIn("draft", out)
        code, out = run_cli(["props-inventory", "--values", "--notes",
                             str(root)])
        self.assertEqual(code, 0)
        self.assertEqual(out,
                         "notes 3\n"
                         "keys 3\n"
                         "status notes=3 types=string\n"
                         "  note a.md\n"
                         "  note b.md\n"
                         "  note c.md\n"
                         "  draft 2\n"
                         "    note a.md\n"
                         "    note c.md\n"
                         "  published 1\n"
                         "    note b.md\n"
                         "Tags notes=1 types=list\n"
                         "  note b.md\n"
                         "  y 1\n"
                         "    note b.md\n"
                         "tags notes=1 types=list\n"
                         "  note a.md\n"
                         "  x 1\n"
                         "    note a.md\n"
                         "key_variants 1\n"
                         "  Tags tags\n")

    def test_props_apply_plan_and_exit_codes(self):
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(self.ops), "--note", "n.md"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "props-apply dry_run\nnotes 1\nchanged 1\n"
                              "rejected 0\nn.md\n  - priority: 3\n"
                              "  + priority: 4\n")
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(self.ops), "--note", "n.md",
                             "--execute"])
        self.assertEqual(code, 2)
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(self.ops), "--note", "n.md",
                             "--execute",
                             "--undo-log", str(self.root / "inside.json")])
        self.assertEqual(code, 2)
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(self.ops), "--note", "n.md",
                             "--execute",
                             "--undo-log", str(self.log)])
        self.assertEqual(code, 0)
        self.assertEqual(out, "props-apply executed\nnotes 1\nchanged 1\n"
                              "rejected 0\nn.md\n  - priority: 3\n"
                              "  + priority: 4\n")
        self.assertIn("priority: 4",
                      (self.root / "n.md").read_text(encoding="utf-8"))
        code, out = run_cli(["undo", str(self.log)])
        self.assertEqual(code, 0)
        # the log carries the changed head: five lines stand after the
        # run and five lines restore the note
        self.assertIn("line_edit n.md:1 5->5", out)
        self.assertEqual((self.root / "n.md").read_bytes(),
                         N1.encode("utf-8"))

    def test_a_set_gives_a_note_without_properties_its_region(self):
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(self.ops), "--note", "plain.md"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "props-apply dry_run\nnotes 1\nchanged 1\n"
                              "rejected 0\nplain.md\n  + ---\n"
                              "  + priority: 4\n  + ---\n")
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(self.ops)])
        self.assertEqual(out.split("\n")[:4],
                         ["props-apply dry_run", "notes 2", "changed 2",
                          "rejected 0"])

    def test_props_apply_where_selects_the_targets(self):
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(self.ops),
                             "--where", "name:n"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "props-apply dry_run\nnotes 1\nchanged 1\n"
                              "rejected 0\nn.md\n  - priority: 3\n"
                              "  + priority: 4\n")
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(self.ops),
                             "--where", "path:ghost*"])
        self.assertEqual(out.split("\n")[1:4],
                         ["notes 0", "changed 0", "rejected 0"])
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(self.ops),
                             "--where", "ghost:x"])
        self.assertEqual(code, 2)

    def test_props_apply_unknown_note_refuses(self):
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(self.ops),
                             "--note", "ghost.md"])
        self.assertEqual(code, 2)

    def test_props_apply_rejection_exit_code_is_one(self):
        ops = self.root / "bad.json"
        ops.write_text(json.dumps({"schema": 1, "ops": [
            {"op": "remove", "key": "ghost"}]}), encoding="utf-8")
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(ops), "--note", "n.md"])
        self.assertEqual(code, 1)
        self.assertIn("  reject key_missing ghost", out)

    def test_props_apply_report_shape_comes_from_the_api(self):
        data = props_apply_vault(self.root, ops=[
            {"op": "set", "key": "priority", "type": "number",
             "value": 4}], notes=("n.md",))
        self.assertEqual(data["command"], "props-apply")
        self.assertEqual(data["action"], "dry_run")
        self.assertEqual(data["totals"],
                         {"notes": 1, "changed": 1, "rejected": 0})
        self.assertEqual(data["notes"][0]["changes"],
                         [{"before": "priority: 3",
                           "after": "priority: 4"}])
        code, out = run_cli(["props-apply", str(self.root),
                             "--ops", str(self.ops), "--note", "n.md",
                             "--format", "json"])
        self.assertEqual(code, 2)

    def test_props_json_always_carries_the_values(self):
        code, out = run_cli(["props", "--format", "json",
                             str(self.root / "n.md")])
        data = json.loads(out)
        self.assertEqual(data["entries"][0]["value"], "Plan: 2027")

    def test_diagnose_properties_flag(self):
        root = self.make_vault({
            "a.md": "---\nstatus: archived\n---\n",
            "b.md": "Body\n",
        })
        folder = root / ".sieve-notes"
        folder.mkdir()
        (folder / "properties.json").write_text(
            json.dumps({"schema": 1, "keys": {"status": {
                "type": "string", "required": True,
                "values": ["draft", "published"]}}}), encoding="utf-8")
        code, out = run_cli(["diagnose", str(root), "--properties"])
        self.assertEqual(code, 0)
        self.assertIn("property_missing_required 1", out)
        self.assertIn("property_value_not_allowed 1", out)
        self.assertIn("b.md:1 property_missing_required status", out)
        self.assertIn("a.md:2 property_value_not_allowed status", out)
        # the existing --require-key findings ride unchanged
        code, out = run_cli(["diagnose", str(root), "--require-key",
                             "status"])
        self.assertIn("missing_front_key 1", out)

    def test_diagnose_schema_flag_requires_properties(self):
        code, out = run_cli(["diagnose", str(self.root), "--schema",
                             str(self.ops)])
        self.assertEqual(code, 2)

    def test_the_diagnose_output_without_the_flag_is_unchanged(self):
        root = self.make_vault(INVENTORY_VAULT)
        code1, out1 = run_cli(["diagnose", str(root)])
        self.assertNotIn("property_", out1)
        self.assertTrue(out1.startswith("broken_link 0\n"
                                        "ambiguous_link 0\n"
                                        "fragment_missing 0\n"))
        code2, out2 = run_cli(["diagnose", str(root), "--properties"])
        self.assertEqual(code1, code2)
        self.assertIn("property_missing_required 0", out2)
        self.assertIn("property_key_variant 0", out2)
        self.assertEqual(out1.split("a.md:0 orphan_note")[0],
                         out2.split("property_missing_required 0"
                                    "\nproperty_type_mismatch 0"
                                    "\nproperty_value_not_allowed 0"
                                    "\nproperty_key_variant 0\n"
                                    "a.md:0 orphan_note")[0])


class T27_10_IndexInvariance(TempVaultTest):
    """The body carries no link change: the `index` observation is byte
    for byte the same before and after an execution."""

    def test_index_stays_the_same(self):
        root = self.make_vault({
            "a.md": N1 + "\nSee [[b]].\n",
            "b.md": "---\ntitle: b\n---\nBack [[a]].\n",
        })
        before = index_vault(root)
        ops = [{"op": "set", "key": "priority", "type": "number",
                "value": 4},
               {"op": "remove", "key": "draft"},
               {"op": "rename_key", "key": "title", "new_key": "name"}]
        done = props_apply_vault(root, ops=ops, notes=("a.md",),
                                 execute=True,
                                 undo_log_path=str(root.parent / "u.json"))
        self.assertEqual(done["exit_code"], 0)
        after = index_vault(root)
        self.assertEqual(before, after)
        undo = sieve_notes.undo_apply_log(root.parent / "u.json")
        self.assertEqual(undo["exit_code"], 0)
        self.assertEqual((root / "a.md").read_bytes(),
                         (N1 + "\nSee [[b]].\n").encode("utf-8"))


class T27_11_RandomInvariants(TempVaultTest):
    """Random notes and ops on fixed seeds: empty ops change nothing, the
    untouched lines and the body stay verbatim, the undo restores the
    original bytes, and a re-run is byte for byte the same."""

    KEYS = ["title", "status", "tags", "due", "draft", "priority",
            "aliases", "meta", "note", "done"]
    VALUES = ["draft", "2027-01-15", "true", "false", "3", "4.5", "x y",
              "null", "~", "a: b", "[1, 2]", "plain"]

    def random_note(self, rng):
        lines = []
        keys = rng.sample(self.KEYS, rng.randint(1, 6))
        use_block = rng.random() < 0.5
        for key in keys:
            if use_block and key in ("tags", "aliases", "done"):
                lines.append("%s:" % key)
                for _ in range(rng.randint(1, 3)):
                    lines.append("  - %s"
                                 % rng.choice(["a", "b", "c", "x"]))
            elif key in ("meta", "note") and rng.random() < 0.5:
                lines.append("%s:" % key)
                lines.append("  owner: x")
            else:
                lines.append("%s: %s" % (key, rng.choice(self.VALUES)))
            if rng.random() < 0.3:
                lines[-1] += "   # comment"
        body = ["Body %d" % rng.randint(0, 99), "", "text [[link]]"]
        return "---\n" + "\n".join(lines) + "\n---\n" + "\n".join(body) \
            + "\n", keys

    def random_ops(self, rng, keys):
        ops = []
        for _ in range(rng.randint(1, 4)):
            key = rng.choice(keys + ["ghost"])
            pick = rng.random()
            if pick < 0.4:
                ops.append({"op": "set", "key": key, "type": "string",
                            "value": rng.choice(["v1", "v 2", "a: b"])})
            elif pick < 0.6:
                ops.append({"op": "list_add", "key": key,
                            "value": rng.choice(["n1", "n2"])})
            elif pick < 0.75:
                ops.append({"op": "remove", "key": key})
            elif pick < 0.9:
                ops.append({"op": "rename_key", "key": key,
                            "new_key": "renamed_%d" % rng.randint(0, 99)})
            else:
                ops.append({"op": "set", "key": key, "type": "number",
                            "value": rng.randint(0, 9)})
        return ops

    def test_the_invariants_on_fixed_seeds(self):
        for seed in range(40):
            rng = random.Random(20270427 + seed)
            note, keys = self.random_note(rng)
            root = self.make_vault({"n.md": note})
            p = root / "n.md"
            before = p.read_bytes()
            # 1. empty ops change nothing
            got = props_apply_vault(root, ops=[], notes=("n.md",))
            self.assertEqual(got["totals"]["changed"], 0, seed)
            self.assertEqual(p.read_bytes(), before, seed)
            # 2. the plan of one batch applies, the untouched lines and
            #    the body stay verbatim, and the undo restores the bytes
            ops = self.random_ops(rng, keys)
            plan = props_apply_vault(root, ops=ops, notes=("n.md",))
            self.assertEqual(plan["action"], "dry_run", seed)
            if plan["totals"]["changed"] == 0:
                self.assertEqual(p.read_bytes(), before, seed)
                continue
            done = props_apply_vault(root, ops=ops, notes=("n.md",),
                                     execute=True,
                                     undo_log_path=str(root.parent
                                                       / ("u-%d.json"
                                                          % seed)))
            self.assertEqual(done["action"], "executed", seed)
            new_text = p.read_text(encoding="utf-8")
            new_lines = new_text.split("\n")
            old_lines = before.decode("utf-8").split("\n")
            # the body (after the closing delimiter) is untouched
            self.assertEqual(new_text.rsplit("---\n", 1)[-1],
                             note.rsplit("---\n", 1)[-1], seed)
            # the untouched lines are verbatim, in order
            kept = [line for line in old_lines
                    if line not in
                    [ch.get("before") for ch in
                     plan["notes"][0]["changes"] if "before" in ch]]
            self.assertEqual([line for line in new_lines
                              if line in kept and line != ""],
                             [line for line in kept if line != ""], seed)
            # 3. the undo restores the original bytes
            undo = sieve_notes.undo_apply_log(root.parent
                                              / ("u-%d.json" % seed))
            self.assertEqual(undo["exit_code"], 0, seed)
            self.assertEqual(p.read_bytes(), before, seed)
            # 4. a re-run is byte for byte the same
            again = props_apply_vault(root, ops=ops, notes=("n.md",),
                                      execute=True,
                                      undo_log_path=str(root.parent
                                                        / ("u2-%d.json"
                                                           % seed)))
            self.assertEqual(again["action"], "executed", seed)
            first_run = new_text
            p.write_bytes(before)
            third = props_apply_vault(root, ops=ops, notes=("n.md",),
                                      execute=True,
                                      undo_log_path=str(root.parent
                                                        / ("u3-%d.json"
                                                           % seed)))
            self.assertEqual(third["action"], "executed", seed)
            self.assertEqual(p.read_text(encoding="utf-8"), first_run, seed)
            sieve_notes.undo_apply_log(root.parent / ("u3-%d.json" % seed))
            self.assertEqual(p.read_bytes(), before, seed)

    def test_crlf_and_bom_invariants_on_a_fixed_seed(self):
        rng = random.Random(271828)
        note, keys = self.random_note(rng)
        for body in (note.replace("\n", "\r\n"),
                     b"\xef\xbb\xbf" + note.replace("\n", "\r\n").encode()):
            root = self.make_vault({"n.md": body})
            p = root / "n.md"
            before = p.read_bytes()
            ops = self.random_ops(rng, keys)
            done = props_apply_vault(root, ops=ops, notes=("n.md",))
            if done["totals"]["changed"] == 0:
                continue
            done = props_apply_vault(root, ops=ops, notes=("n.md",),
                                     execute=True,
                                     undo_log_path=str(root.parent
                                                       / "u.json"))
            self.assertEqual(done["action"], "executed")
            data = p.read_bytes()
            self.assertIn(b"\r\n", data)
            if before.startswith(b"\xef\xbb\xbf"):
                self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
            undo = sieve_notes.undo_apply_log(root.parent / "u.json")
            self.assertEqual(undo["exit_code"], 0)
            self.assertEqual(p.read_bytes(), before)


class T27_13_FindProperty(TempVaultTest):
    """The `--property` conditions of `find`: the existence form, the
    `KEY=VALUE` form (the scalar value texts and the list elements), the
    AND of repeats and the unchanged predicate reading."""

    def test_the_design_values(self):
        root = self.make_vault(INVENTORY_VAULT)
        data = find_vault(root, predicates=(), properties=("status=draft",))
        self.assertEqual(data["exit_code"], 0)
        self.assertEqual(data["totals"], {"notes": 2})
        self.assertEqual(data["notes"],
                         [{"path": "a.md"}, {"path": "c.md"}])
        data = find_vault(root, predicates=(), properties=("tags=x",))
        self.assertEqual(data["notes"], [{"path": "a.md"}])
        data = find_vault(root, predicates=(), properties=("status",))
        self.assertEqual([n["path"] for n in data["notes"]],
                         ["a.md", "b.md", "c.md"])

    def test_the_scalar_value_kinds(self):
        root = self.make_vault({
            "n.md": '---\ntitle: "Plan: 2027"   # keep\ntags: [a, b]\n'
                    'draft: true\npriority: 3\ndue: 2027-01-15\n---\nBody\n',
        })
        for spec, ok in (("priority=3", True), ("priority=03", False),
                         ("priority=3.0", False), ("draft=true", True),
                         ("draft=True", False), ("due=2027-01-15", True),
                         ("title=Plan: 2027", True),
                         ("title=Plan", False), ("priority=4", False)):
            data = find_vault(root, predicates=(), properties=(spec,))
            self.assertEqual(bool(data["notes"]), ok, spec)

    def test_the_list_element_form(self):
        root = self.make_vault({
            "inline.md": "---\ntags: [x, y]\n---\nBody\n",
            "block.md": "---\ntags:\n  - x\n  - z\n---\nBody\n",
        })
        data = find_vault(root, predicates=(), properties=("tags=x",))
        self.assertEqual([n["path"] for n in data["notes"]],
                         ["block.md", "inline.md"])
        data = find_vault(root, predicates=(), properties=("tags=z",))
        self.assertEqual([n["path"] for n in data["notes"]], ["block.md"])
        data = find_vault(root, predicates=(), properties=("tags=q",))
        self.assertEqual(data["notes"], [])

    def test_the_empty_and_other_entries_match_no_value(self):
        root = self.make_vault({
            "e.md": "---\nflag:\nmeta:\n  owner: x\n---\nBody\n",
        })
        for spec in ("flag=", "flag=anything", "meta.owner=x"):
            data = find_vault(root, predicates=(), properties=(spec,))
            self.assertEqual(data["notes"], [], spec)
        data = find_vault(root, predicates=(), properties=("flag",))
        self.assertEqual(data["notes"], [{"path": "e.md"}])

    def test_the_repeats_and_the_predicates_are_and(self):
        root = self.make_vault(INVENTORY_VAULT)
        data = find_vault(root, predicates=(),
                          properties=("status=draft", "tags=x"))
        self.assertEqual([n["path"] for n in data["notes"]], ["a.md"])
        data = find_vault(root, predicates=("path:a*",),
                          properties=("status=draft",))
        self.assertEqual([n["path"] for n in data["notes"]], ["a.md"])
        data = find_vault(root, predicates=("path:b*",),
                          properties=("status=draft",))
        self.assertEqual(data["notes"], [])

    def test_the_property_conditions_run_without_a_predicate(self):
        root = self.make_vault(INVENTORY_VAULT)
        code, out = run_cli(["find", str(root),
                             "--property", "status=draft"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "notes 2\na.md\nc.md\n")

    def test_the_predicate_reading_is_unchanged(self):
        root = self.make_vault(INVENTORY_VAULT)
        # the `property:` word keeps the folded, single-string reading
        data = find_vault(root, predicates=("property:STATUS=draft",),
                          properties=())
        self.assertEqual([n["path"] for n in data["notes"]],
                         ["a.md", "c.md"])
        data = find_vault(root, predicates=("property:tags=x",),
                          properties=())
        self.assertEqual(data["notes"], [])

    def test_the_toml_values(self):
        root = self.make_vault({
            "n.md": '+++\ntitle = "x"\nn = 3\nok = false\n'
                    'when = 2027-01-15\ntags = ["a", "b"]\n+++\nBody\n',
        })
        for spec, ok in (("n=3", True), ("ok=false", True),
                         ("when=2027-01-15", True), ("tags=a", True),
                         ("tags=b", True), ("title=x", True),
                         ("n=4", False), ("ok=true", False)):
            data = find_vault(root, predicates=(), properties=(spec,))
            self.assertEqual(bool(data["notes"]), ok, spec)

    def test_the_malformed_specs(self):
        root = self.make_vault(INVENTORY_VAULT)
        code, out = run_cli(["find", str(root), "--property", "=draft"])
        self.assertEqual(code, 2)
        self.assertIn("error: invalid_option", out)
        data = find_vault(root, predicates=(), properties=("=draft",))
        self.assertEqual(data["error"], "invalid_option")
        self.assertEqual(data["property"], 1)
        self.assertEqual(data["reason"], "bad_syntax")
        code, out = run_cli(["find", str(root), "--property"])
        self.assertEqual(code, 2)
        code, out = run_cli(["find", str(root)])
        self.assertEqual(code, 2)


class T27_14_TagVariants(TempVaultTest):
    """The `tag_variants` groups of `tags`: the spellings the notes write,
    folded by the key variant rules, with the counts and the paths."""

    def test_the_design_value_group(self):
        root = self.make_vault({
            "a.md": "# T\n\n#Project one\n",
            "b.md": "# T\n\n#project two\n",
            "c.md": "# T\n\n#pro-ject three\n",
        })
        data = tags_vault(root)
        self.assertEqual(data["totals"]["tag_variants"], 1)
        self.assertEqual(data["tag_variants"], [
            {"names": ["Project", "pro-ject", "project"], "notes": 3,
             "occurrences": 3, "paths": ["a.md", "b.md", "c.md"]}])
        # the rows keep the folded names and their counts
        self.assertEqual([(t["name"], t["notes"], t["occurrences"])
                          for t in data["tags"]],
                         [("project", 2, 2), ("pro-ject", 1, 1)])

    def test_the_counts_mix_kinds_and_spellings(self):
        root = self.make_vault({
            "a.md": "---\ntags: [Foo]\n---\n#foo once #foo twice",
            "b.md": "# T\n\n#pro_ject x\n",
        })
        data = tags_vault(root)
        self.assertEqual(data["tag_variants"], [
            {"names": ["Foo", "foo"], "notes": 1, "occurrences": 3,
             "paths": ["a.md"]}])
        self.assertEqual(data["totals"]["tag_variants"], 1)

    def test_the_separator_and_width_forms_fold(self):
        root = self.make_vault({
            "a.md": "#my_tag #my-tag #mytag\n",
            "b.md": "#Ｆｕｌｌ\n#Full\n",
        })
        data = tags_vault(root)
        self.assertEqual(data["tag_variants"], [
            {"names": ["Full", "Ｆｕｌｌ"], "notes": 1, "occurrences": 2,
             "paths": ["b.md"]},
            {"names": ["my-tag", "my_tag", "mytag"], "notes": 1,
             "occurrences": 3, "paths": ["a.md"]}])

    def test_one_spelling_is_no_group(self):
        root = self.make_vault({
            "a.md": "#single #double #other\n",
        })
        data = tags_vault(root)
        self.assertEqual(data["tag_variants"], [])
        self.assertEqual(data["totals"]["tag_variants"], 0)

    def test_the_text_reports_the_counts_and_gates_the_paths(self):
        root = self.make_vault({
            "a.md": "# T\n\n#Project one\n",
            "b.md": "# T\n\n#project two\n",
            "c.md": "# T\n\n#pro-ject three\n",
        })
        code, out = run_cli(["tags", str(root)])
        self.assertEqual(code, 0)
        self.assertIn("tag_variants 1\n"
                      "  Project pro-ject project notes=3 occurrences=3\n",
                      out)
        self.assertNotIn("note a.md", out)
        code, out = run_cli(["tags", str(root), "--notes"])
        self.assertIn("tag_variants 1\n"
                      "  Project pro-ject project notes=3 occurrences=3\n"
                      "    note a.md\n"
                      "    note b.md\n"
                      "    note c.md\n", out)

    def test_the_json_always_carries_the_groups(self):
        root = self.make_vault({
            "a.md": "# T\n\n#Project one\n",
            "b.md": "# T\n\n#project two\n",
        })
        code, out = run_cli(["tags", str(root), "--format", "json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["tag_variants"], [
            {"names": ["Project", "project"], "notes": 2,
             "occurrences": 2, "paths": ["a.md", "b.md"]}])
        self.assertEqual(data["totals"]["tag_variants"], 1)
        self.assertNotIn("note_tags", data)


class T27_12_WheelSurface(TempVaultTest):
    """The wheel ships the whole new surface (the same check the CI runs
    outside the repository)."""

    def test_the_installed_module_carries_the_new_api(self):
        module_dir = Path(sieve_notes.__file__).resolve().parent
        probe = subprocess.run(
            [sys.executable, "-c",
             "import sys; sys.path.insert(0, r'%s');" % module_dir +
             "import sieve_notes as sn;"
             "print(sn.__version__);"
             "print(sn.parse_properties('---\\ntitle: x\\n---\\n')"
             "['entries'][0]['type']);"
             "print(len(sn.PROP_TYPES));"
             "print(sn.props_file is not None);"
             "print(sn.props_inventory_vault is not None);"
             "print(sn.props_apply_vault is not None);"
             "print(sn.apply_property_ops('---\\na: 1\\n---\\n',"
             " [{'op': 'set', 'key': 'a', 'type': 'number',"
             " 'value': 2}]) == '---\\na: 2\\n---\\n');"
             "print(sn.load_properties_definition is not None)"],
            capture_output=True, text=True, cwd=tempfile.gettempdir())
        self.assertEqual(probe.returncode, 0, probe.stderr)
        got = probe.stdout.strip().split("\n")
        self.assertEqual(got[0], "0.36.0")
        self.assertEqual(got[1], "string")
        self.assertEqual(got[2], "7")
        self.assertEqual(got[3], "True")
        self.assertEqual(got[4], "True")
        self.assertEqual(got[5], "True")
        self.assertEqual(got[6], "True")
        self.assertEqual(got[7], "True")


if __name__ == "__main__":
    unittest.main()
