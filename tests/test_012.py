"""Tests for Sieve Notes 0.14.1: attachments observation and rename fix."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from sieve_notes import attachments_vault, rename_vault  # noqa: E402

VAULT_SRC = str(REPO / "examples" / "vault_wikilink")
SPEC_PDF_BYTES = b"%PDF-1.4\n%unused\n"
SPEC_PDF_SHA = hashlib.sha256(SPEC_PDF_BYTES).hexdigest()


def _prep_vault(td):
    """vault_wikilink + unused.png + docs/spec.pdf + .obsidian/x.png."""
    v = os.path.join(td, "v")
    shutil.copytree(VAULT_SRC, v)
    shutil.copy(os.path.join(v, "figures", "diagram.png"),
                os.path.join(v, "figures", "unused.png"))
    os.makedirs(os.path.join(v, "docs"))
    with open(os.path.join(v, "docs", "spec.pdf"), "wb") as f:
        f.write(SPEC_PDF_BYTES)
    os.makedirs(os.path.join(v, ".obsidian"))
    with open(os.path.join(v, ".obsidian", "x.png"), "wb") as f:
        f.write(b"hidden")
    return v


class TestAttachmentsA(unittest.TestCase):
    """the spec.A: full vault observation."""

    def test_totals_and_attachments(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            r = attachments_vault(v)
            self.assertEqual(r["exit_code"], 0)
            t = r["totals"]
            self.assertEqual(t["attachments"], 4)
            self.assertEqual(t["referenced"], 2)
            self.assertEqual(t["unreferenced"], 2)
            self.assertEqual(t["bytes"], 103)
            self.assertEqual(t["duplicate_groups"], 1)
            self.assertEqual(t["duplicate_files"], 2)

    def test_attachment_details(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            r = attachments_vault(v)
            atts = {a["path"]: a for a in r["attachments"]}
            self.assertEqual(atts["docs/spec.pdf"]["bytes"], 17)
            self.assertEqual(atts["docs/spec.pdf"]["referenced_by"], 0)
            self.assertEqual(atts["docs/spec.pdf"]["state"], "unreferenced")
            self.assertEqual(atts["figures/diagram.png"]["referenced_by"], 1)
            self.assertEqual(atts["figures/diagram.png"]["state"], "referenced")
            self.assertEqual(atts["figures/report.pdf"]["referenced_by"], 1)
            self.assertEqual(atts["figures/report.pdf"]["state"], "referenced")
            self.assertEqual(atts["figures/unused.png"]["referenced_by"], 0)
            self.assertEqual(atts["figures/unused.png"]["state"], "unreferenced")

    def test_duplicates(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            r = attachments_vault(v)
            self.assertEqual(r["duplicates"],
                             [["figures/diagram.png", "figures/unused.png"]])

    def test_hidden_folder_excluded(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            r = attachments_vault(v)
            paths = [a["path"] for a in r["attachments"]]
            self.assertNotIn(".obsidian/x.png", paths)


class TestAttachmentsB(unittest.TestCase):
    """the spec.B: extra.md referencing unused.png."""

    def test_extra_reference(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            with open(os.path.join(v, "extra.md"), "w", encoding="utf-8") as f:
                f.write("![図](figures/unused.png)\n")
            r = attachments_vault(v)
            atts = {a["path"]: a for a in r["attachments"]}
            self.assertEqual(atts["figures/unused.png"]["referenced_by"], 1)
            self.assertEqual(atts["figures/unused.png"]["state"], "referenced")
            self.assertEqual(r["totals"]["referenced"], 3)
            self.assertEqual(r["totals"]["unreferenced"], 1)


class TestAttachmentsD(unittest.TestCase):
    """the spec.D: duplicate references from same note count as 1."""

    def test_same_note_duplicate_ref(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            with open(os.path.join(v, "index.md"), "a", encoding="utf-8") as f:
                f.write("\n[[report.pdf]]\n![[figures/report.pdf]]\n")
            r = attachments_vault(v)
            atts = {a["path"]: a for a in r["attachments"]}
            self.assertEqual(atts["figures/report.pdf"]["referenced_by"], 1)


class TestRenameFix(unittest.TestCase):
    """the spec.E: folder name collision."""

    def test_rename_to_existing_folder(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            r = rename_vault(v, "index.md", "ideas")
            self.assertEqual(r["error"], "target_exists")
            self.assertEqual(r["exit_code"], 2)

    def test_rename_attachment_to_folder_name(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            r = rename_vault(v, "figures/diagram.png", "docs")
            self.assertEqual(r["error"], "target_exists")
            self.assertEqual(r["exit_code"], 2)

    def test_rename_to_safe_name_still_works(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            r = rename_vault(v, "index.md", "手引き.md")
            self.assertEqual(r.get("error"), None)
            self.assertEqual(r.get("action"), "dry_run")

    def test_execute_does_nothing_on_collision(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            pre = hashlib.sha256(
                Path(v, "index.md").read_bytes()).hexdigest()
            r = rename_vault(v, "index.md", "ideas", execute=True)
            self.assertEqual(r["error"], "target_exists")
            post = hashlib.sha256(
                Path(v, "index.md").read_bytes()).hexdigest()
            self.assertEqual(pre, post)


class TestDeterminism(unittest.TestCase):
    """Determinism: same input, same output."""

    def test_two_runs_identical(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            r1 = attachments_vault(v)
            r2 = attachments_vault(v)
            self.assertEqual(json.dumps(r1, sort_keys=True),
                             json.dumps(r2, sort_keys=True))


class TestCLI(unittest.TestCase):
    """the spec.F: CLI output."""

    def test_cli_json_matches_api(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            api = attachments_vault(v)
            proc = subprocess.run(
                [sys.executable, "-m", "sieve_notes", "attachments",
                 v, "--json"],
                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0)
            cli = json.loads(proc.stdout)
            self.assertEqual(json.dumps(api, sort_keys=True),
                             json.dumps(cli, sort_keys=True))

    def test_cli_two_runs_identical(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep_vault(td)
            p1 = subprocess.run(
                [sys.executable, "-m", "sieve_notes", "attachments",
                 v, "--json"],
                capture_output=True, text=True, encoding="utf-8")
            p2 = subprocess.run(
                [sys.executable, "-m", "sieve_notes", "attachments",
                 v, "--json"],
                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(p1.stdout, p2.stdout)


class TestVersion(unittest.TestCase):
    def test_version_is_0120(self):
        import sieve_notes
        self.assertEqual(sieve_notes.__version__, "0.14.1")


if __name__ == "__main__":
    unittest.main()
