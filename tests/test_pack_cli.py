"""Sieve Notes 0.8.0 — acceptance tests for the pack/diet/chunks/templates CLI.

The tests run the CLI as a child process (the same shape `test_notes_nt.py`
uses) so the stdout of every command is captured exactly. The pack command
must never print the materials body or the input values to stdout or
stderr; the tests pin that.
"""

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

import sieve_notes  # noqa: E402

CLI = [sys.executable, str(REPO / "sieve_notes.py")]
EX_VAULTS = REPO / "examples"
WIKILINK = EX_VAULTS / "vault_wikilink"


def run_cli(args, env_extra=None, cwd=None):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(CLI + list(args), capture_output=True,
                          encoding="utf-8", env=env, cwd=cwd)


def jrun(args, env_extra=None):
    proc = run_cli(list(args) + ["--format", "json"], env_extra=env_extra)
    parsed = json.loads(proc.stdout) if proc.stdout else None
    return proc, parsed


class TestPackCommand(unittest.TestCase):
    """The `pack` command writes a materials file and an optional receipt."""

    def test_pack_writes_output_and_receipt(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "materials.txt"
            receipt = Path(td) / "receipt.json"
            proc = run_cli([
                "pack", str(WIKILINK),
                "--root", "index.md", "--hops", "1", "--direction", "out",
                "-o", str(out), "--receipt", str(receipt),
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(out.exists())
            self.assertTrue(receipt.exists())
            # The materials file holds the note blocks.
            text = out.read_text(encoding="utf-8")
            self.assertIn("%%--note path=index.md", text)
            self.assertIn("%%--note path=daily/2026-11-28.md", text)
            self.assertIn("%%--note path=ideas/plan.md", text)
            self.assertIn("%%--end--%%", text)
            # The receipt is JSON with the expected shape.
            data = json.loads(receipt.read_text(encoding="utf-8"))
            self.assertEqual(data["engine_version"], sieve_notes.NOTES_VERSION)
            self.assertEqual(data["selection"]["roots"], ["index.md"])
            self.assertEqual(data["selection"]["hops"], 1)
            self.assertEqual(len(data["notes"]), 3)
            self.assertIn("sha256", data["output"])

    def test_pack_stdout_has_no_material_body(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "materials.txt"
            proc = run_cli([
                "pack", str(WIKILINK),
                "--root", "index.md", "--hops", "1",
                "-o", str(out),
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            # The note delimiters, the body and the input values never reach
            # stdout or stderr.
            self.assertNotIn("%%--note", proc.stdout)
            self.assertNotIn("%%--end--%%", proc.stdout)
            self.assertNotIn("%%--note", proc.stderr)
            # The summary is just the count and the inspection counts.
            lines = [l for l in proc.stdout.splitlines() if l]
            self.assertTrue(lines[0].startswith("notes "))
            self.assertTrue(lines[1].startswith("tokens "))
            self.assertEqual(len(lines), 2 + len(sieve_notes.PACK_INSPECTION_WORDS))

    def test_pack_with_template_and_ask(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "materials.txt"
            proc = run_cli([
                "pack", str(WIKILINK),
                "--root", "index.md", "--hops", "0",
                "--template", "basic",
                "--ask", "課題=ノートの構造",
                "-o", str(out),
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            text = out.read_text(encoding="utf-8")
            self.assertIn("ノートの構造", text)
            # The ask value must not appear on stdout.
            self.assertNotIn("ノートの構造", proc.stdout)

    def test_pack_output_exists_error(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "materials.txt"
            out.write_text("already here\n", encoding="utf-8")
            proc, data = jrun([
                "pack", str(WIKILINK),
                "--root", "index.md", "--hops", "0",
                "-o", str(out),
            ])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "output_exists")
            # The existing file is untouched.
            self.assertEqual(out.read_text(encoding="utf-8"),
                             "already here\n")

    def test_pack_output_inside_vault_error(self):
        with tempfile.TemporaryDirectory() as td:
            vault = Path(td) / "vault"
            shutil.copytree(str(WIKILINK), str(vault))
            out = vault / "materials.txt"
            proc, data = jrun([
                "pack", str(vault),
                "--root", "index.md", "--hops", "0",
                "-o", str(out),
            ])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "output_inside_vault")
            # The file was not created.
            self.assertFalse(out.exists())

    def test_pack_missing_root_is_invalid_option(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "materials.txt"
            proc, data = jrun([
                "pack", str(WIKILINK),
                "--hops", "0",
                "-o", str(out),
            ])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "invalid_option")
            self.assertFalse(out.exists())

    def test_pack_missing_output_is_invalid_option(self):
        with tempfile.TemporaryDirectory() as td:
            proc, data = jrun([
                "pack", str(WIKILINK),
                "--root", "index.md", "--hops", "0",
            ])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "invalid_option")


class TestPackVerifyCommand(unittest.TestCase):
    """The `pack --verify` command exits 0 for reproduced, 1 for changed."""

    def _make_receipt(self, td):
        out = Path(td) / "materials.txt"
        receipt = Path(td) / "receipt.json"
        proc = run_cli([
            "pack", str(WIKILINK),
            "--root", "index.md", "--hops", "1", "--direction", "out",
            "-o", str(out), "--receipt", str(receipt),
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return receipt

    def test_verify_reproduced_exits_zero(self):
        with tempfile.TemporaryDirectory() as td:
            receipt = self._make_receipt(td)
            proc = run_cli([
                "pack", "--verify", str(receipt), str(WIKILINK),
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("result reproduced", proc.stdout)

    def test_verify_changed_exits_one(self):
        with tempfile.TemporaryDirectory() as td:
            receipt = self._make_receipt(td)
            # Copy the vault and modify one note so the sha256 differs.
            vault2 = Path(td) / "vault"
            shutil.copytree(str(WIKILINK), str(vault2))
            with open(vault2 / "index.md", "a", encoding="utf-8") as fh:
                fh.write("\n# 追加セクション\n")
            proc = run_cli([
                "pack", "--verify", str(receipt), str(vault2),
            ])
            self.assertEqual(proc.returncode, 1, proc.stderr)
            self.assertIn("result changed", proc.stdout)
            self.assertIn("cause note_changed", proc.stdout)

    def test_verify_missing_receipt_is_input_not_found(self):
        with tempfile.TemporaryDirectory() as td:
            receipt = Path(td) / "no-such.json"
            proc, data = jrun([
                "pack", "--verify", str(receipt), str(WIKILINK),
            ])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "input_not_found")

    def test_verify_json_carries_result_and_causes(self):
        with tempfile.TemporaryDirectory() as td:
            receipt = self._make_receipt(td)
            proc, data = jrun([
                "pack", "--verify", str(receipt), str(WIKILINK),
            ])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(data["result"], "reproduced")
            self.assertEqual(data["causes"], [])


class TestTemplatesCommand(unittest.TestCase):
    """The `templates` command lists the eleven pack templates."""

    def test_templates_lists_eleven(self):
        proc = run_cli(["templates"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = [l for l in proc.stdout.splitlines() if l]
        self.assertEqual(len(lines), 11)
        names = [l.split(" ", 1)[0] for l in lines]
        self.assertEqual(set(names), set(sieve_notes.PACK_TEMPLATE_NAMES))

    def test_templates_json_shape(self):
        proc, data = jrun(["templates"])
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(data["command"], "templates")
        self.assertEqual(len(data["templates"]), 11)
        for t in data["templates"]:
            self.assertIn("name", t)
            self.assertIn("description", t)
            self.assertTrue(t["description"])


class TestDietCommand(unittest.TestCase):
    """The `diet` command writes a leaner copy of one note."""

    def test_diet_writes_dieted_file(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "note.md"
            src.write_text("ＡＢＣ  test  \n\n\n\nb\n", encoding="utf-8")
            out = Path(td) / "dieted.md"
            proc = run_cli(["diet", str(src), "-o", str(out)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(out.exists())
            text = out.read_text(encoding="utf-8")
            self.assertNotIn("Ａ", text)
            self.assertIn("ABC", text)
            # The summary lines are on stdout.
            self.assertIn("saved_tokens ", proc.stdout)
            self.assertIn("saved_percent ", proc.stdout)

    def test_diet_output_exists_error(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "note.md"
            src.write_text("abc\n", encoding="utf-8")
            out = Path(td) / "dieted.md"
            out.write_text("already here\n", encoding="utf-8")
            proc, data = jrun(["diet", str(src), "-o", str(out)])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "output_exists")

    def test_diet_input_not_found(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "no-such.md"
            out = Path(td) / "dieted.md"
            proc, data = jrun(["diet", str(src), "-o", str(out)])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "input_not_found")


class TestChunksCommand(unittest.TestCase):
    """The `chunks` command writes chunk files into a new directory."""

    def test_chunks_writes_chunk_files(self):
        with tempfile.TemporaryDirectory() as td:
            src = (WIKILINK / "index.md")
            out_dir = Path(td) / "chunks"
            proc = run_cli([
                "chunks", str(src), "--max-tokens", "60",
                "-o", str(out_dir),
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(out_dir.is_dir())
            files = sorted(p.name for p in out_dir.iterdir())
            # The names are chunk-001.md, chunk-002.md, ... in order.
            self.assertTrue(files[0].startswith("chunk-001"))
            for i, name in enumerate(files, 1):
                self.assertEqual(name, f"chunk-{i:03d}.md")
            # The concatenation of the chunk files reproduces the source
            # body (after LF normalization).
            joined = "".join(
                (out_dir / f"chunk-{i:03d}.md").read_text(encoding="utf-8")
                for i in range(1, len(files) + 1))
            expected = sieve_notes._normalize_text(
                src.read_text(encoding="utf-8"))
            self.assertEqual(joined, expected)

    def test_chunks_output_exists_error(self):
        with tempfile.TemporaryDirectory() as td:
            src = (WIKILINK / "index.md")
            out_dir = Path(td) / "chunks"
            out_dir.mkdir()
            proc, data = jrun([
                "chunks", str(src), "--max-tokens", "60",
                "-o", str(out_dir),
            ])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "output_exists")

    def test_chunks_missing_max_tokens_is_invalid_option(self):
        with tempfile.TemporaryDirectory() as td:
            src = (WIKILINK / "index.md")
            out_dir = Path(td) / "chunks"
            proc, data = jrun([
                "chunks", str(src), "-o", str(out_dir),
            ])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(data["error"], "invalid_option")


class TestExistingCommandsUnchanged(unittest.TestCase):
    """An existing command still produces the same output."""

    def test_index_still_works(self):
        proc, data = jrun(["index", str(WIKILINK)])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(data["command"], "index")
        self.assertEqual(data["notes_version"], 1)
        self.assertEqual(data["totals"]["notes"], 3)
        # The closed link kinds are still the four words.
        self.assertEqual(set(data["totals"]["links"]),
                         set(sieve_notes.LINK_TYPES))


if __name__ == "__main__":
    unittest.main()
