"""Tests for Sieve Notes 0.19.0: alias link resolution and the two new
diagnose checks (unreferenced attachments, notes with equal content)."""

import hashlib
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402
from sieve_notes import diagnose_vault, index_vault  # noqa: E402

CLI = [sys.executable, str(REPO / "sieve_notes.py")]

INDEX_MD = "# 索引\n\n[[計画書]] と [[プラン#先頭]] と [[plan]] と [[無い]]\n"
PLAN_MD = ("---\naliases: [計画書, プラン]\ntags: [t]\n---\n"
           "# 計画\n\n本文\n")
DUP_MD = "# 重複\n\n本文\n"
DUP_SHA = "bc56daf89ba5ed17535de675852f9b2099dbc5d39119b97bbd86ad7ff6f6cc9b"

# the deterministic default outputs of the previous version for the vault
# below (captured from the published distribution); the default output of
# every target function must stay byte-identical
GOLDEN_INDEX_TEXT = (
    "notes 4\n"
    "links wikilink=4 embed=0 markdown_link=0 block_ref=0\n"
    "link_states resolved=1 broken=3 ambiguous=0 fragment_missing=0\n"
    "orphan_notes 3\n"
    "excluded_dirs 0\n"
    "skipped symlink_skipped=0 too_large=0 unreadable=0 "
    "unsupported_encoding=0 file_limit=0\n"
    "math_blocks 0\n"
    "math_inline 0\n"
    "note dup1.md resolved=0 broken=0 ambiguous=0 fragment_missing=0 "
    "backlinks=0 collapsed=0 comments=0 math_blocks=0 math_inline=0\n"
    "note dup2.md resolved=0 broken=0 ambiguous=0 fragment_missing=0 "
    "backlinks=0 collapsed=0 comments=0 math_blocks=0 math_inline=0\n"
    "note ideas/plan.md resolved=0 broken=0 ambiguous=0 fragment_missing=0 "
    "backlinks=1 collapsed=0 comments=0 math_blocks=0 math_inline=0\n"
    "note index.md resolved=1 broken=3 ambiguous=0 fragment_missing=0 "
    "backlinks=0 collapsed=0 comments=0 math_blocks=0 math_inline=0\n"
    "broken index.md:3 wikilink broken プラン#先頭\n"
    "broken index.md:3 wikilink broken 無い\n"
    "broken index.md:3 wikilink broken 計画書\n"
)
GOLDEN_DIAGNOSE_TEXT = (
    "broken_link 3\n"
    "ambiguous_link 0\n"
    "fragment_missing 0\n"
    "orphan_note 3\n"
    "duplicate_name 0\n"
    "empty_note 0\n"
    "skipped_file 0\n"
    "dup1.md:0 orphan_note\n"
    "dup2.md:0 orphan_note\n"
    "index.md:0 orphan_note\n"
    "index.md:3 broken_link プラン#先頭\n"
    "index.md:3 broken_link 無い\n"
    "index.md:3 broken_link 計画書\n"
)
GOLDEN_DIAGNOSE_COUNTS = {
    "broken_link": 3, "ambiguous_link": 0, "fragment_missing": 0,
    "orphan_note": 3, "duplicate_name": 0, "empty_note": 0,
    "skipped_file": 0,
}
GOLDEN_EXPORT_HTML_SHA256 = \
    "42600da08cfefab9acf5f400d3838f38689a7257d1641b52db787d6684695c16"
GOLDEN_EXPORT_SITE_MANIFEST_SHA256 = \
    "a89e246e615807240e4f8342fedd4b52d9fd404931722cacccc32a65d995ea63"
GOLDEN_EXPORT_SLIDES_SHA256 = \
    "9d4321bb25eec321bd476db555b6aeea884d3bc81a86d5cd6226aa7a71f81bef"
GOLDEN_PACK_FILE_SHA256 = \
    "7fd3e5ff72168a924a8f9ffff2bf0c2d16952a932c04f973e9ac3111deb19831"
GOLDEN_PACK_STDOUT = (
    "notes 2\ntokens 56\noutside_reference 0\nbroken_link 1\n"
    "placeholder_unfilled 0\nover_budget 0\n"
)


def write_vault(root, files, binaries=None):
    root = Path(root)
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    for rel, data in (binaries or {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def run_cli(args, env_extra=None):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(CLI + list(args), capture_output=True,
                          encoding="utf-8", env=env)


def jrun(args, env_extra=None):
    proc = run_cli(list(args) + ["--format", "json"], env_extra=env_extra)
    parsed = json.loads(proc.stdout) if proc.stdout else None
    return proc, parsed


def make_vault(td, extra=None):
    """The request vault: an index with four links (one resolves by file
    name), a note owning two aliases, two notes with equal content, and
    one unreferenced attachment."""
    v = Path(td) / "v"
    files = {
        "index.md": INDEX_MD,
        "ideas/plan.md": PLAN_MD,
        "dup1.md": DUP_MD,
        "dup2.md": DUP_MD,
    }
    if extra:
        files.update(extra)
    write_vault(v, files, {"figures/u.png": b"x"})
    return v


class TestSection5CurrentValues(unittest.TestCase):
    """The current values of the request (the real engine, defaults)."""

    def test_index_current_values(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            data = index_vault(str(v))
            self.assertEqual(data["exit_code"], 0)
            t = data["totals"]
            self.assertEqual(t["notes"], 4)
            self.assertEqual(t["links"]["wikilink"], 4)
            self.assertEqual(t["link_states"], {
                "resolved": 1, "broken": 3, "ambiguous": 0,
                "fragment_missing": 0})
            self.assertEqual(t["orphan_notes"], 3)
            self.assertNotIn("alias_resolved", t)
            self.assertEqual([(r["note"], r["line"], r["state"], r["name"])
                              for r in data["broken_links"]],
                             [("index.md", 3, "broken", "プラン#先頭"),
                              ("index.md", 3, "broken", "無い"),
                              ("index.md", 3, "broken", "計画書")])

    def test_diagnose_current_values(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            data = diagnose_vault(str(v))
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["counts"], GOLDEN_DIAGNOSE_COUNTS)
            self.assertEqual(data["totals"]["findings"], 6)
            self.assertEqual(
                [(f["note"], f["line"], f["kind"], f.get("name"))
                 for f in data["findings"]],
                [("dup1.md", 0, "orphan_note", None),
                 ("dup2.md", 0, "orphan_note", None),
                 ("index.md", 0, "orphan_note", None),
                 ("index.md", 3, "broken_link", "プラン#先頭"),
                 ("index.md", 3, "broken_link", "無い"),
                 ("index.md", 3, "broken_link", "計画書")])


class TestSection5AliasExpectations(unittest.TestCase):
    """The expected values of the request for `aliases=True`."""

    def test_index_with_aliases(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            data = index_vault(str(v), aliases=True)
            t = data["totals"]
            self.assertEqual(t["link_states"], {
                "resolved": 2, "broken": 1, "ambiguous": 0,
                "fragment_missing": 1})
            self.assertEqual(t["alias_resolved"], 2)
            self.assertEqual(t["orphan_notes"], 3)
            self.assertEqual([(r["note"], r["line"], r["state"], r["name"])
                              for r in data["broken_links"]],
                             [("index.md", 3, "broken", "無い"),
                              ("index.md", 3, "fragment_missing",
                               "プラン#先頭")])

    def test_diagnose_with_aliases(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            data = diagnose_vault(str(v), aliases=True)
            self.assertEqual(data["counts"]["broken_link"], 1)
            self.assertEqual(data["counts"]["fragment_missing"], 1)
            names = {(f["kind"], f.get("name")) for f in data["findings"]}
            self.assertIn(("broken_link", "無い"), names)
            self.assertIn(("fragment_missing", "プラン#先頭"), names)
            self.assertNotIn(("broken_link", "計画書"), names)

    def test_two_alias_owners_are_ambiguous(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td, extra={
                "ideas/plan2.md": "---\naliases: [計画書]\n---\n"
                                  "# 計画 2\n\n本文 2\n"})
            data = index_vault(str(v), aliases=True)
            rows = {r["name"]: r["state"] for r in data["broken_links"]}
            self.assertEqual(rows["計画書"], "ambiguous")
            # the heading fragment still resolves through its single owner
            self.assertEqual(rows["プラン#先頭"], "fragment_missing")
            self.assertEqual(data["totals"]["alias_resolved"], 1)
            data_plain = index_vault(str(v))
            self.assertEqual(data_plain["totals"]["link_states"]["broken"], 3)

    def test_alias_with_present_and_missing_heading(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {
                "a.md": "---\naliases: [ノート]\n---\n"
                        "# 表紙\n\n## 先頭\n\n本文\n",
                "b.md": "# b\n\n[[ノート#先頭]] と [[ノート#無い]] と "
                        "[[ノート]]\n",
            })
            data = index_vault(str(v), aliases=True)
            states = data["totals"]["link_states"]
            self.assertEqual(states, {"resolved": 2, "broken": 0,
                                      "ambiguous": 0,
                                      "fragment_missing": 1})
            self.assertEqual(data["totals"]["alias_resolved"], 3)
            rows = {r["name"]: r["state"] for r in data["broken_links"]}
            self.assertEqual(rows, {"ノート#無い": "fragment_missing"})

    def test_path_links_never_use_aliases(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {
                "ideas/plan.md": "---\naliases: [計画書]\n---\n# 計画\n",
                "index.md": "# i\n\n[[ideas/計画書]]\n",
            })
            data = index_vault(str(v), aliases=True)
            self.assertEqual(data["totals"]["link_states"]["broken"], 1)
            self.assertEqual(data["totals"].get("alias_resolved", 0), 0)
            self.assertEqual(data["broken_links"][0]["name"],
                             "ideas/計画書")

    def test_file_name_beats_alias(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {
                "計画書.md": "# 計画書\n",
                "plan.md": "---\naliases: [計画書]\n---\n# 計画\n",
                "index.md": "# i\n\n[[計画書]]\n",
            })
            data = index_vault(str(v), aliases=True)
            self.assertEqual(data["totals"]["link_states"]["resolved"], 1)
            self.assertEqual(data["totals"]["alias_resolved"], 0)
            self.assertEqual(data["broken_links"], [])
            data_expl = index_vault(str(v), aliases=True, explain=True)
            self.assertEqual(data_expl["broken_links"], [])

    def test_alias_ambiguous_reason_and_candidates(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td, extra={
                "ideas/plan2.md": "---\naliases: [計画書]\n---\n"
                                  "# 計画 2\n\n本文 2\n"})
            data = index_vault(str(v), aliases=True, explain=True)
            rows = {r["name"]: r for r in data["broken_links"]}
            self.assertEqual(rows["計画書"]["reason"], "several_notes")
            self.assertEqual(rows["計画書"]["candidates"],
                             ["ideas/plan.md", "ideas/plan2.md"])

    def test_alias_forms_and_quotes(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {
                "flow.md": "---\naliases: [エイ, リアス]\n---\n# flow\n",
                "block.md": "---\naliases:\n  - 別名A\n  - 別名B\n---\n"
                            "# block\n",
                "single.md": "---\naliases: 一つだけ\n---\n# single\n",
                "quoted.md": "---\naliases: [\"引用A\", '引用B']\n---\n"
                             "# quoted\n",
                "index.md": "# i\n\n[[エイ]] と [[別名B]] と [[一つだけ]] "
                            "と [[引用A]] と [[引用B]] と [[無い]]\n",
            })
            data = index_vault(str(v), aliases=True)
            self.assertEqual(data["totals"]["link_states"]["resolved"], 5)
            self.assertEqual(data["totals"]["alias_resolved"], 5)
            self.assertEqual(data["totals"]["link_states"]["broken"], 1)

    def test_singular_alias_key_is_not_read(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {
                "a.md": "---\nalias: 単数\n---\n# a\n",
                "index.md": "# i\n\n[[単数]]\n",
            })
            data = index_vault(str(v), aliases=True)
            self.assertEqual(data["totals"]["link_states"]["broken"], 1)

    def test_empty_and_non_string_alias_values_are_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {
                "a.md": "---\naliases: []\n---\n# a\n",
                "b.md": "---\naliases:\n---\n# b\n",
                "c.md": "---\naliases: \"\"\n---\n# c\n",
                "d.md": "---\naliases: {x: 1}\n---\n# d\n",
                "index.md": "# i\n\n[[x]] と [[y]]\n",
            })
            data = index_vault(str(v), aliases=True)
            self.assertEqual(data["totals"]["link_states"]["broken"], 2)
            self.assertEqual(data["totals"]["link_states"]["resolved"], 0)


class TestAliasDisplayAndExport(unittest.TestCase):
    """The written display text is kept; the export points at the page."""

    def test_broken_row_keeps_the_name_before_the_pipe(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            data = index_vault(str(v))
            self.assertIn(("index.md", 3, "broken", "計画書"),
                          [(r["note"], r["line"], r["state"], r["name"])
                           for r in data["broken_links"]])

    def test_export_vault_renders_alias_links(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            out = Path(td) / "site"
            data = sieve_notes.export_vault(str(v), str(out), aliases=True)
            self.assertEqual(data["links"], {
                "resolved": 2, "outside": 0, "broken": 1, "ambiguous": 0,
                "fragment_missing": 1})
            page = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn('<a class="wikilink" href="ideas/plan.html">'
                          "計画書</a>", page)
            self.assertIn('<span class="wikilink" '
                          'data-state="fragment_missing">プラン &gt; 先頭</span>',
                          page)
            plan_page = (out / "ideas" / "plan.html").read_text(
                encoding="utf-8")
            self.assertIn('href="../index.html"', plan_page)
            data_plain = sieve_notes.export_vault(str(v),
                                                  str(Path(td) / "site2"))
            self.assertEqual(data_plain["links"]["resolved"], 1)
            self.assertNotEqual(data_plain["manifest_sha256"],
                                data["manifest_sha256"])

    def test_export_html_state_moves_from_broken_to_resolved(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            out_a = Path(td) / "a"
            out_b = Path(td) / "b"
            sieve_notes.export_html(str(v), "index.md", str(out_a),
                                    aliases=True)
            sieve_notes.export_html(str(v), "index.md", str(out_b))
            page_a = (out_a / "index.html").read_text(encoding="utf-8")
            page_b = (out_b / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-state="outside">計画書</span>', page_a)
            self.assertIn('data-state="broken">計画書</span>', page_b)
            self.assertNotIn('data-state="outside">計画書</span>', page_b)

    def test_export_slides_state_moves_from_broken_to_resolved(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            out_a = Path(td) / "a"
            out_b = Path(td) / "b"
            sieve_notes.export_slides(str(v), "index.md", str(out_a),
                                      aliases=True)
            sieve_notes.export_slides(str(v), "index.md", str(out_b))
            deck_a = (out_a / "index.slides.html").read_text(
                encoding="utf-8")
            deck_b = (out_b / "index.slides.html").read_text(
                encoding="utf-8")
            self.assertIn('data-state="outside">計画書</span>', deck_a)
            self.assertIn('data-state="broken">計画書</span>', deck_b)

    def test_graph_edge_through_alias(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            data = sieve_notes.graph_vault(str(v), view="links", fmt="json",
                                           aliases=True)
            paths = {n["id"]: n["path"] for n in data["nodes"]}
            edges = [(paths[e["from"]], paths[e["to"]], e["links"])
                     for e in data["edges"]]
            self.assertEqual(edges, [("index.md", "ideas/plan.md", 2)])
            data_plain = sieve_notes.graph_vault(str(v), view="links",
                                                 fmt="json")
            paths = {n["id"]: n["path"] for n in data_plain["nodes"]}
            edges = [(paths[e["from"]], paths[e["to"]], e["links"])
                     for e in data_plain["edges"]]
            self.assertEqual(edges, [("index.md", "ideas/plan.md", 1)])

    def test_pack_selection_follows_alias_and_verifies(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {
                "solo.md": "# s\n\n[[プラン]]\n",
                "ideas/plan.md": "---\naliases: [プラン]\n---\n# 計画\n\n"
                                 "本文\n",
            })
            data = sieve_notes.pack_vault(str(v), roots=("solo.md",),
                                          hops=1, aliases=True)
            self.assertEqual([n["path"] for n in data["notes"]],
                             ["ideas/plan.md", "solo.md"])
            self.assertTrue(data["receipt"]["selection"]["aliases"])
            plain = sieve_notes.pack_vault(str(v), roots=("solo.md",),
                                           hops=1)
            self.assertEqual([n["path"] for n in plain["notes"]],
                             ["solo.md"])
            self.assertNotIn("aliases", plain["receipt"]["selection"])
            verify = sieve_notes.pack_verify(str(v), data["receipt"])
            self.assertEqual(verify["result"], "reproduced")
            plain_verify = sieve_notes.pack_verify(str(v),
                                                   plain["receipt"])
            self.assertEqual(plain_verify["result"], "reproduced")


class TestDefaultOutputByteIdentity(unittest.TestCase):
    """Without the new options, every target function emits the same bytes
    as the previous version (two runs, and a CRLF copy of the vault)."""

    def _vault_outputs(self, crlf=False):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            if crlf:
                for p in sorted(v.rglob("*.md")):
                    p.write_bytes(
                        p.read_bytes().replace(b"\n", b"\r\n"))
            outs = {}
            outs["index_json"] = run_cli(
                ["index", str(v), "--format", "json"]).stdout
            outs["index_text"] = run_cli(["index", str(v)]).stdout
            outs["diagnose_json"] = run_cli(
                ["diagnose", str(v), "--format", "json"]).stdout
            outs["diagnose_text"] = run_cli(["diagnose", str(v)]).stdout
            outs["graph_json"] = run_cli(
                ["graph", str(v), "--view", "links",
                 "--format", "json"]).stdout
            return outs

    def test_text_forms_match_the_previous_version(self):
        outs = self._vault_outputs()
        self.assertEqual(outs["index_text"], GOLDEN_INDEX_TEXT)
        self.assertEqual(outs["diagnose_text"], GOLDEN_DIAGNOSE_TEXT)

    def test_diagnose_json_counts_match_the_previous_version(self):
        outs = self._vault_outputs()
        data = json.loads(outs["diagnose_json"])
        self.assertEqual(data["counts"], GOLDEN_DIAGNOSE_COUNTS)
        self.assertEqual(data["totals"]["findings"], 6)

    def test_two_runs_produce_the_same_bytes(self):
        a = self._vault_outputs()
        b = self._vault_outputs()
        for key in a:
            self.assertEqual(a[key], b[key], key)

    def test_crlf_copy_produces_the_same_outputs(self):
        outs = self._vault_outputs(crlf=True)
        self.assertEqual(outs["index_text"], GOLDEN_INDEX_TEXT)
        self.assertEqual(outs["diagnose_text"], GOLDEN_DIAGNOSE_TEXT)

    def test_exports_and_pack_match_the_previous_version(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            out_html = Path(td) / "html"
            data_html = sieve_notes.export_html(str(v), "index.md",
                                                str(out_html))
            self.assertEqual(data_html["exit_code"], 0)
            self.assertEqual(hashlib.sha256(
                (out_html / "index.html").read_bytes()).hexdigest(),
                GOLDEN_EXPORT_HTML_SHA256)
            data_site = sieve_notes.export_vault(str(v),
                                                 str(Path(td) / "site"))
            self.assertEqual(data_site["manifest_sha256"],
                             GOLDEN_EXPORT_SITE_MANIFEST_SHA256)
            data_slides = sieve_notes.export_slides(str(v), "index.md",
                                                    str(Path(td) / "slides"))
            self.assertEqual(data_slides["sha256"],
                             GOLDEN_EXPORT_SLIDES_SHA256)
            materials = Path(td) / "materials.md"
            proc = run_cli(["pack", str(v), "--root", "index.md",
                            "--hops", "1", "-o", str(materials)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout, GOLDEN_PACK_STDOUT)
            self.assertEqual(hashlib.sha256(
                materials.read_bytes()).hexdigest(),
                GOLDEN_PACK_FILE_SHA256)


class TestNewDiagnoseChecks(unittest.TestCase):
    """The `attachments` and `duplicates` checks of `diagnose`."""

    def test_both_checks_on_the_request_vault(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            data = diagnose_vault(str(v),
                                  checks=("attachments", "duplicates"))
            self.assertEqual(list(data["counts"]), [
                "broken_link", "ambiguous_link", "fragment_missing",
                "orphan_note", "duplicate_name", "empty_note",
                "skipped_file", "unreferenced_attachment",
                "duplicate_note_content"])
            self.assertEqual(data["counts"]["unreferenced_attachment"], 1)
            self.assertEqual(data["counts"]["duplicate_note_content"], 1)
            self.assertEqual(data["totals"]["findings"], 8)
            rows = {(f["kind"], f["note"]): f for f in data["findings"]}
            att = rows[("unreferenced_attachment", "figures/u.png")]
            self.assertEqual(att["line"], 0)
            dup = rows[("duplicate_note_content", "dup1.md")]
            self.assertEqual(dup["line"], 0)
            self.assertEqual(dup["name"], DUP_SHA)
            self.assertEqual(dup["paths"], ["dup1.md", "dup2.md"])

    def test_text_form_counts_in_vocabulary_order(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            proc = run_cli(["diagnose", str(v),
                            "--checks", "attachments,duplicates"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            head = proc.stdout.split("\n")[:9]
            self.assertEqual(head, [
                "broken_link 3", "ambiguous_link 0", "fragment_missing 0",
                "orphan_note 3", "duplicate_name 0", "empty_note 0",
                "skipped_file 0", "unreferenced_attachment 1",
                "duplicate_note_content 1"])
            self.assertIn("figures/u.png:0 unreferenced_attachment",
                          proc.stdout)
            self.assertIn("dup1.md:0 duplicate_note_content " + DUP_SHA
                          + " dup1.md,dup2.md", proc.stdout)

    def test_cli_and_api_agree(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            proc, data = jrun(["diagnose", str(v),
                               "--checks", "attachments,duplicates"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            api = diagnose_vault(str(v),
                                 checks=("attachments", "duplicates"))
            self.assertEqual(data, api)
            proc2, data2 = jrun(["diagnose", str(v), "--checks",
                                 "attachments", "--checks", "duplicates"])
            self.assertEqual(data2, data)
            proc3, data3 = jrun(["diagnose", str(v), "--checks",
                                 "duplicates,attachments"])
            self.assertEqual(list(data3["counts"]),
                             list(data["counts"]))

    def test_each_check_alone_and_with_markdown(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            att_only = diagnose_vault(str(v), checks=("attachments",))
            self.assertEqual(list(att_only["counts"]), [
                "broken_link", "ambiguous_link", "fragment_missing",
                "orphan_note", "duplicate_name", "empty_note",
                "skipped_file", "unreferenced_attachment"])
            dup_only = diagnose_vault(str(v), checks=("duplicates",))
            self.assertEqual(list(dup_only["counts"]), [
                "broken_link", "ambiguous_link", "fragment_missing",
                "orphan_note", "duplicate_name", "empty_note",
                "skipped_file", "duplicate_note_content"])
            self.assertEqual(dup_only["counts"]["duplicate_note_content"],
                             1)
            mixed = diagnose_vault(
                str(v), checks=("markdown", "duplicates", "attachments"))
            self.assertEqual(list(mixed["counts"]), list(
                sieve_notes.FINDING_KINDS[:9]
                + sieve_notes.FINDING_KINDS[10:12]))
            self.assertEqual(mixed["counts"]["heading_jump"], 0)
            self.assertEqual(mixed["counts"]["unreferenced_attachment"], 1)

    def test_strict_counts_the_new_kinds(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            proc = run_cli(["diagnose", str(v),
                            "--checks", "attachments,duplicates",
                            "--strict"])
            self.assertEqual(proc.returncode, 1)
            clean = Path(td) / "clean"
            write_vault(clean, {"a.md": "# a\n\n[[a]] と [[b]]\n",
                                "b.md": "# b\n\n[[a]]\n"})
            proc_clean = run_cli(["diagnose", str(clean), "--checks",
                                  "attachments,duplicates", "--strict"])
            self.assertEqual(proc_clean.returncode, 0)

    def test_unknown_check_word_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            proc = run_cli(["diagnose", str(v), "--checks", "nonsense"])
            self.assertEqual(proc.returncode, 2)
            proc_empty = run_cli(["diagnose", str(v), "--checks", ""])
            self.assertEqual(proc_empty.returncode, 2)

    def test_crlf_and_lf_notes_share_a_group(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "# 重複\n\n本文\n",
                            "b.md": "# 重複\n\n本文\n".replace(
                                "\n", "\r\n")})
            data = diagnose_vault(str(v), checks=("duplicates",))
            rows = [f for f in data["findings"]
                    if f["kind"] == "duplicate_note_content"]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["paths"], ["a.md", "b.md"])
            self.assertEqual(rows[0]["name"], DUP_SHA)

    def test_frontmatter_only_differences_share_a_group(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "---\ntitle: A\n---\n# 重複\n\n本文\n",
                            "b.md": "---\ntitle: B\ntags: [t]\n---\n"
                                    "# 重複\n\n本文\n"})
            data = diagnose_vault(str(v), checks=("duplicates",))
            rows = [f for f in data["findings"]
                    if f["kind"] == "duplicate_note_content"]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["paths"], ["a.md", "b.md"])

    def test_empty_bodies_are_not_grouped(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "---\ntitle: A\n---\n",
                            "b.md": "---\ntitle: B\n---\n",
                            "c.md": "  \n",
                            "d.md": "\t\n"})
            data = diagnose_vault(str(v), checks=("duplicates",))
            self.assertEqual(data["counts"]["duplicate_note_content"], 0)
            # the whitespace-only bodies are the empty_note findings; a
            # frontmatter-only note keeps its text in the existing check
            self.assertEqual(data["counts"]["empty_note"], 2)

    def test_skipped_notes_enter_neither_observation(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"keep.md": "# keep\n\n[[u.png]]\n"})
            # a note that no codec can read: never an attachment reference
            bad = v / "broken.md"
            bad.write_bytes(b"# broken\n\n[[u.png]]\n\n\x81\x30\x81\n")
            (v / "u.png").write_bytes(b"x")
            data = diagnose_vault(str(v),
                                  checks=("attachments", "duplicates"))
            self.assertEqual(data["counts"]["skipped_file"], 1)
            self.assertEqual(data["counts"]["unreferenced_attachment"], 0)
            self.assertEqual(data["counts"]["duplicate_note_content"], 0)

    def test_no_names_omits_the_checksum(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vault(td)
            data = diagnose_vault(str(v), checks=("duplicates",),
                                  no_names=True)
            rows = [f for f in data["findings"]
                    if f["kind"] == "duplicate_note_content"]
            self.assertEqual(len(rows), 1)
            self.assertNotIn("name", rows[0])
            self.assertEqual(rows[0]["paths"], ["dup1.md", "dup2.md"])

    def test_same_attachment_judgment_as_attachments_vault(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "# a\n\n%%[[used.png]]%% と [[used.png]]"
                                    " と ![[gone.png]]\n"})
            (v / "used.png").write_bytes(b"u")
            (v / "gone.png").write_bytes(b"g")
            (v / "lost.png").write_bytes(b"l")
            att = sieve_notes.attachments_vault(str(v))
            unref_att = {a["path"] for a in att["attachments"]
                         if a["state"] == "unreferenced"}
            data = diagnose_vault(str(v), checks=("attachments",))
            unref_diag = {f["note"] for f in data["findings"]
                          if f["kind"] == "unreferenced_attachment"}
            self.assertEqual(unref_att, unref_diag)
            self.assertEqual(unref_diag, {"lost.png"})


class TestVocabularyAndDistribution(unittest.TestCase):
    """The vocabulary words and the new options survive into the wheel."""

    def test_constants(self):
        # 0.35.0: the canvas check rides the diagnose checks
        self.assertEqual(sieve_notes.DIAGNOSE_CHECKS,
                         ("markdown", "attachments", "duplicates",
                          "mermaid", "math", "chart", "canvas"))
        self.assertEqual(sieve_notes.FINDING_KINDS, (
            "broken_link", "ambiguous_link", "fragment_missing",
            "orphan_note", "duplicate_name", "empty_note", "skipped_file",
            "heading_jump", "fence_no_language", "missing_front_key",
            "unreferenced_attachment", "duplicate_note_content",
            "property_missing_required", "property_type_mismatch",
            "property_value_not_allowed", "property_key_variant",
            "mermaid_syntax_error", "mermaid_unsupported",
            "math_not_rendered", "chart_syntax_error",
            "chart_unsupported", "search_invalid", "search_empty",
            "view_invalid", "view_empty",
            # 0.35.0: the canvas findings ride the kinds
            "canvas_invalid", "canvas_file_missing"))

    def test_target_functions_accept_aliases(self):
        for name in ("index_vault", "diagnose_vault", "graph_vault",
                     "pack_vault", "export_html", "export_vault",
                     "export_slides"):
            func = getattr(sieve_notes, name)
            params = func.__kwdefaults__ or {}
            self.assertIn("aliases", params, name)
            self.assertIs(params["aliases"], False, name)
        for name in ("rename_vault", "plan_vault", "apply_vault"):
            params = getattr(sieve_notes, name).__kwdefaults__ or {}
            self.assertNotIn("aliases", params, name)

    def test_wheel_install_runs_the_new_options(self):
        work = REPO / "dist"
        work.mkdir(exist_ok=True)
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pip", "wheel", "--no-deps",
                 "--no-build-isolation", "-w", str(work), str(REPO)],
                capture_output=True, encoding="utf-8")
            if proc.returncode != 0:
                self.skipTest(
                    f"wheel build unavailable: {proc.stderr[-200:]}")
            wheels = sorted(work.glob("sieve_notes-*.whl"))
            if not wheels:
                self.skipTest("wheel not produced")
            wheel = wheels[-1]
            with tempfile.TemporaryDirectory() as vd:
                venv = subprocess.run(
                    [sys.executable, "-m", "venv", vd],
                    capture_output=True, encoding="utf-8")
                if venv.returncode != 0:
                    self.skipTest("venv unavailable")
                py = Path(vd) / "bin" / "python"
                if not py.exists():
                    py = Path(vd) / "Scripts" / "python.exe"
                inst = subprocess.run(
                    [str(py), "-m", "pip", "install", "--no-deps",
                     "--no-index", str(wheel)],
                    capture_output=True, encoding="utf-8")
                if inst.returncode != 0:
                    self.skipTest(
                        f"pip install failed: {inst.stderr[-200:]}")

                def in_wheel_cli(args):
                    return subprocess.run(
                        [str(py), "-m", "sieve_notes"] + list(args),
                        capture_output=True, encoding="utf-8")

                self.assertEqual(in_wheel_cli(
                    ["--version"]).stdout, "sieve-notes 0.35.0\n")
                self.assertEqual(in_wheel_cli(["--self-check"]).stdout,
                                 "self-check ok\n")
                sig = subprocess.run(
                    [str(py), "-c",
                     "import inspect, sieve_notes as m;"
                     "print(all('aliases' in (f.__kwdefaults__ or {})"
                     " for f in (m.index_vault, m.diagnose_vault,"
                     " m.graph_vault, m.pack_vault, m.export_html,"
                     " m.export_vault, m.export_slides)));"
                     "print(m.DIAGNOSE_CHECKS)"],
                    capture_output=True, encoding="utf-8")
                # 0.35.0: the canvas check rides the diagnose checks
                self.assertEqual(sig.stdout,
                                 "True\n('markdown', 'attachments', "
                                 "'duplicates', 'mermaid', 'math', "
                                 "'chart', 'canvas')\n")
                with tempfile.TemporaryDirectory() as td:
                    v = Path(td) / "v"
                    write_vault(v, {"a.md": INDEX_MD,
                                    "ideas/plan.md": PLAN_MD,
                                    "dup1.md": DUP_MD,
                                    "dup2.md": DUP_MD},
                                {"figures/u.png": b"x"})
                    proc_alias = in_wheel_cli(
                        ["index", str(v), "--aliases", "--format", "json"])
                    self.assertEqual(proc_alias.returncode, 0,
                                     proc_alias.stderr)
                    totals = json.loads(proc_alias.stdout)["totals"]
                    self.assertEqual(totals["alias_resolved"], 2)
                    self.assertEqual(totals["link_states"]["resolved"], 2)
                    proc_check = in_wheel_cli(
                        ["diagnose", str(v),
                         "--checks", "attachments,duplicates",
                         "--format", "json"])
                    self.assertEqual(proc_check.returncode, 0,
                                     proc_check.stderr)
                    counts = json.loads(proc_check.stdout)["counts"]
                    self.assertEqual(counts["unreferenced_attachment"], 1)
                    self.assertEqual(counts["duplicate_note_content"], 1)
        finally:
            if work.exists():
                for f in work.glob("sieve_notes-*.whl"):
                    f.unlink()

    def test_sdist_carries_the_new_documents(self):
        work = REPO / "dist"
        work.mkdir(exist_ok=True)
        try:
            proc = subprocess.run(
                [sys.executable, "-c",
                 "import setuptools.build_meta as b;"
                 " print(b.build_sdist('dist'))"],
                capture_output=True, encoding="utf-8", cwd=str(REPO))
            sdists = sorted(work.glob("sieve_notes-*.tar.gz"))
            if proc.returncode != 0 or not sdists:
                self.skipTest(
                    f"sdist build unavailable: {proc.stderr[-200:]}")
            with tarfile.open(sdists[-1]) as tf:
                names = tf.getnames()
            for doc in ("docs/aliases.md", "docs/diagnose-checks.md",
                        "docs/diagnose.md", "docs/markdown-checks.md"):
                self.assertTrue(
                    any(n.endswith("/" + doc) for n in names), doc)
            self.assertTrue(
                any(n.endswith("/CHANGELOG.md") for n in names))
        finally:
            if work.exists():
                for f in work.glob("sieve_notes-*.tar.gz"):
                    f.unlink()


class TestVersion(unittest.TestCase):
    def test_version(self):
        self.assertEqual(sieve_notes.__version__, "0.35.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.35.0"', pyproject)
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(changelog.startswith("## [0.35.0]"))
        proc = run_cli(["--version"])
        self.assertEqual(proc.stdout, "sieve-notes 0.35.0\n")


if __name__ == "__main__":
    unittest.main()
