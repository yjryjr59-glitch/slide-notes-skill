"""Known answers for the two synthetic slides, kept outside the general-purpose skill."""

import csv
from fractions import Fraction
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/demo"
SKILL = ROOT / "skills/ppt-knowledge-extractor"
# Counts transcribed from the image table on page 2, in column order.
VISITORS, CHECKOUTS, BUYERS = 200, 50, 20


def run_script(*args):
    return subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8", *args],
                          capture_output=True, encoding="utf-8", cwd=ROOT, timeout=30)


class ExampleTests(unittest.TestCase):
    def test_both_archived_guides_pass_the_audit(self):
        for folder in (OUT, OUT / "isolated"):
            with self.subTest(folder=folder):
                result = run_script(SKILL / "scripts/audit.py", "check", "inputs/demo", folder)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("2 slides, 5 sections, 2 rows, 2 raster images", result.stdout)
                self.assertIn("Open review: none reported", result.stdout)

    def test_saved_rates_against_the_known_image_counts(self):
        for folder in (OUT, OUT / "isolated"):
            with self.subTest(folder=folder):
                notes = (folder / "notes.md").read_text(encoding="utf-8")
                with (folder / "coverage.csv").open(encoding="utf-8", newline="") as stream:
                    evidence = list(csv.DictReader(stream))[1]["evidence"]
                for n in (VISITORS, CHECKOUTS):
                    percent = 100 * Fraction(BUYERS, n)
                    self.assertEqual(percent.denominator, 1)
                    fraction = f"{BUYERS}/{n}"
                    self.assertIn(fraction, evidence)
                    # Accept the two styles used by the saved examples.
                    latex = rf"\frac{{{BUYERS}}}{{{n}}}"
                    self.assertTrue(any(rf"{term}={percent}\%" in notes
                                        for term in (fraction, latex)))

    def test_text_layer_lacks_the_numbers(self):
        text = (OUT / "original-extract.txt").read_text(encoding="utf-8")
        self.assertIn("Same buyers, different rates", text)
        for n in (VISITORS, CHECKOUTS, BUYERS):
            self.assertNotRegex(text, rf"\b{n}\b")

    def test_deliberate_edits_leave_the_example_unchanged(self):
        originals = {p: p.read_bytes() for p in OUT.iterdir() if p.is_file()}
        result = run_script("demo.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("FLAGGED"), 4)
        self.assertEqual(result.stdout.count("MISSED"), 3)
        for path, before in originals.items():
            self.assertEqual(path.read_bytes(), before)

    def test_word_fallback_preserves_markdown(self):
        with self.subTest(dependency="python-docx unavailable under -S"):
            result = run_script(SKILL / "scripts/build_word.py", OUT)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Keep notes.md", result.stderr)
