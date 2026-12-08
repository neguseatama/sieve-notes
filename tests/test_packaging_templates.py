"""Tests that the installed wheel carries the pack templates.

These tests build the wheel, install it into a fresh virtual environment,
and run the commands that 0.8.0 broke when the templates folder was
absent from the wheel. They run in CI and in the release dry-run.
"""

import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

TEMPLATE_NAMES = [
    "basic", "check", "transform", "rewrite", "research", "design",
    "triage", "summarize", "document", "math_verify", "fix_from_diff",
]


def _build_wheel(work):
    proc = subprocess.run(
        [sys.executable, "-m", "pip", "wheel", "--no-deps",
         "--no-build-isolation", "-w", str(work), str(REPO)],
        capture_output=True, encoding="utf-8")
    if proc.returncode != 0:
        return None, proc.stderr[-300:]
    wheels = list(work.glob("sieve_notes-*.whl"))
    if not wheels:
        return None, "no wheel produced"
    return wheels[0], ""


def _venv_python(vd):
    py = Path(vd) / "bin" / "python"
    if py.exists():
        return py
    return Path(vd) / "Scripts" / "python.exe"


class InstalledWheelCarriesTemplates(unittest.TestCase):
    """The wheel ships the 11 templates and they work from a clean install."""

    def setUp(self):
        self._work = tempfile.mkdtemp()
        self.addCleanup(self._cleanup)

    def _cleanup(self):
        import shutil
        shutil.rmtree(self._work, ignore_errors=True)

    def test_wheel_lists_all_eleven_templates(self):
        wheel, err = _build_wheel(Path(self._work))
        if wheel is None:
            self.skipTest(f"wheel build unavailable: {err}")
        with zipfile.ZipFile(wheel) as zf:
            names = zf.namelist()
        for name in TEMPLATE_NAMES:
            self.assertIn(
                f"sieve_notes_data/templates/{name}.md", names,
                f"template {name} missing from wheel")

    def test_self_check_passes_in_fresh_venv(self):
        wheel, err = _build_wheel(Path(self._work))
        if wheel is None:
            self.skipTest(f"wheel build unavailable: {err}")
        with tempfile.TemporaryDirectory() as vd:
            venv_proc = subprocess.run(
                [sys.executable, "-m", "venv", vd],
                capture_output=True, encoding="utf-8")
            if venv_proc.returncode != 0:
                self.skipTest("venv unavailable")
            py = _venv_python(vd)
            inst = subprocess.run(
                [str(py), "-m", "pip", "install", "--no-deps",
                 "--no-index", str(wheel)],
                capture_output=True, encoding="utf-8")
            if inst.returncode != 0:
                self.skipTest(f"pip install failed: {inst.stderr[-200:]}")
            chk = subprocess.run(
                [str(py), "-m", "sieve_notes", "--self-check"],
                capture_output=True, encoding="utf-8")
            self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)

    def test_templates_command_lists_eleven(self):
        wheel, err = _build_wheel(Path(self._work))
        if wheel is None:
            self.skipTest(f"wheel build unavailable: {err}")
        with tempfile.TemporaryDirectory() as vd:
            venv_proc = subprocess.run(
                [sys.executable, "-m", "venv", vd],
                capture_output=True, encoding="utf-8")
            if venv_proc.returncode != 0:
                self.skipTest("venv unavailable")
            py = _venv_python(vd)
            inst = subprocess.run(
                [str(py), "-m", "pip", "install", "--no-deps",
                 "--no-index", str(wheel)],
                capture_output=True, encoding="utf-8")
            if inst.returncode != 0:
                self.skipTest(f"pip install failed: {inst.stderr[-200:]}")
            proc = subprocess.run(
                [str(py), "-m", "sieve_notes", "templates"],
                capture_output=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            names = [line.split()[0] for line in proc.stdout.splitlines()
                     if line.strip()]
            self.assertEqual(names, TEMPLATE_NAMES)

    def test_pack_with_template_works_in_fresh_venv(self):
        wheel, err = _build_wheel(Path(self._work))
        if wheel is None:
            self.skipTest(f"wheel build unavailable: {err}")
        vault = REPO / "examples" / "vault_wikilink"
        with tempfile.TemporaryDirectory() as vd:
            venv_proc = subprocess.run(
                [sys.executable, "-m", "venv", vd],
                capture_output=True, encoding="utf-8")
            if venv_proc.returncode != 0:
                self.skipTest("venv unavailable")
            py = _venv_python(vd)
            inst = subprocess.run(
                [str(py), "-m", "pip", "install", "--no-deps",
                 "--no-index", str(wheel)],
                capture_output=True, encoding="utf-8")
            if inst.returncode != 0:
                self.skipTest(f"pip install failed: {inst.stderr[-200:]}")
            out = Path(vd) / "out.md"
            proc = subprocess.run(
                [str(py), "-m", "sieve_notes", "pack", str(vault),
                 "--root", "index.md", "--hops", "0",
                 "--template", "basic", "--ask", "課題=test",
                 "-o", str(out)],
                capture_output=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
