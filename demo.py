"""Try controlled edits on temporary copies of the saved guide. Python 3.9+, offline."""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent
AUDIT = ROOT / "skills/ppt-knowledge-extractor/scripts/audit.py"


class Edit(NamedTuple):
    label: str
    file: str
    before: bytes
    after: bytes
    expected_error: str = ""


def note(label, before, after, error=""):
    return Edit(label, "notes.md", before.encode(), after.encode(), error)


# Only the experiment knows the planted errors. The checker never sees this list.
EDITS = [
    Edit("Relabel slide 2 as slide 3", "coverage.csv", b"S02,", b"S03,",
         "Require exactly one row per slide"),
    Edit("Damage the saved image", "p02-img1.png", b"\x89PNG\r\n\x1a\n", b"changed",
         "missing or changed image"),
    note("Downgrade one topic in the body", "### 1.1 根据问题选择分母 ★★",
         "### 1.1 根据问题选择分母 ★", "Concept headings must match"),
    note("Break a math delimiter", "$$\n\\frac{B}{V}", "$\\frac{B}{V}",
         "unclosed display math"),
    note("Report 20/50 as 10%", r"20/50=40\%", r"20/50=10\%"),
    note("Claim a redesign caused the difference", "不能。两个比例", "能，改版提高了转化率。两个比例"),
    note("Delete a denominator in a formula", r"\frac{B}{V}", r"B"),
]


def audit(work):
    """Force the standard-library path with the bundled PDF page views."""
    return subprocess.run(
        [sys.executable, "-B", "-S", "-X", "utf8", str(AUDIT),
         "check", "inputs/demo", "outputs/demo"],
        cwd=work, capture_output=True, encoding="utf-8",
    )


def run(verbose=False):
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        shutil.copytree(ROOT / "inputs/demo", work / "inputs/demo")
        saved = ROOT / "outputs/demo"
        target = work / "outputs/demo"
        target.mkdir(parents=True)
        # A user's repeat runs and exports are outside the evaluation.
        for name in ("notes.md", "outline.csv", "coverage.csv", "source.md",
                     "p01-img1.png", "p02-img1.png"):
            shutil.copyfile(saved / name, target / name)

        baseline = audit(work)
        if baseline.returncode:
            raise RuntimeError("Unmodified example failed. " + baseline.stderr)
        print("Original guide       PASSED the structure and image checks")
        print("The next seven errors are planted only in temporary copies.")
        print("Result     Deliberate edit")
        caught = 0
        for edit in EDITS:
            path = target / edit.file
            original = path.read_bytes()
            if original.count(edit.before) != 1:
                raise ValueError(f"Expected one editable span for {edit.label}")
            path.write_bytes(original.replace(edit.before, edit.after))
            outcome = audit(work)
            path.write_bytes(original)
            if outcome.returncode:
                if not edit.expected_error or edit.expected_error not in outcome.stderr:
                    raise RuntimeError(f"{edit.label}: unexpected failure\n{outcome.stderr}")
                status = "FLAGGED"
                caught += 1
            else:
                status = "MISSED"
                if edit.expected_error:
                    raise RuntimeError(f"Regression: {edit.label} passed")
            print(f"{status:9}  {edit.label}")
            if verbose and outcome.stderr:
                print("            " + outcome.stderr.strip().replace("\n", "\n            "))
        print(f"\n{caught} flagged, {len(EDITS) - caught} missed. These are deliberately chosen edits.")
        print("Check arithmetic, causal claims and formulas against the slides separately.")
        print("The saved guide is unchanged.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verbose", action="store_true", help="Show diagnostics for rejected files")
    try:
        run(parser.parse_args().verbose)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
