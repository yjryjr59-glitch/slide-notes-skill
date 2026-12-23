"""Run the indexing CLI on disposable copies, without optional packages."""

import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "skills/ppt-knowledge-extractor/scripts/audit.py"


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.demo = self.root / "inputs/demo"
        shutil.copytree(ROOT / "inputs/demo", self.demo)
        self.views = self.demo / "conversion-pages"
        self.output = self.root / "outputs/demo"

    def audit(self, *args, error=None):
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-S", str(AUDIT), *args],
            cwd=self.root, capture_output=True, encoding="utf-8", timeout=30,
        )
        if error is None:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            self.assertFalse(self.output.exists())
        return result.stdout

    def test_pdf_views_and_repeat_runs(self):
        log = self.audit("prepare", "inputs/demo")
        self.assertIn("Using verified page views", log)
        for page in ("01", "02"):
            self.assertEqual((self.output / f"p{page}-img1.png").read_bytes(),
                             (self.views / f"{page}.png").read_bytes())
        index = self.output / "source.md"
        expected = (ROOT / "outputs/demo/source.md").read_text(encoding="utf-8")
        self.assertEqual(index.read_text(encoding="utf-8"), expected)
        for n in (1, 2):
            index.write_text(f"Edited run {n}", encoding="utf-8")
            self.audit("prepare", "inputs/demo")
            self.assertEqual(index.read_text(encoding="utf-8"), f"Edited run {n}")
            index = self.output / f"repeat-{n:02d}/source.md"
            self.assertEqual(index.read_text(encoding="utf-8"), expected)

    def test_pdf_without_views_requires_a_renderer(self):
        self.views.rename(self.demo / "unrelated")
        self.audit("prepare", "inputs/demo", error="PyMuPDF")

    def test_missing_manifest(self):
        (self.views / "manifest.json").rename(self.views / "missing.json")
        self.audit("prepare", "inputs/demo", error="manifest.json")

    def test_missing_page(self):
        (self.views / "02.png").rename(self.views / "missing.png")
        self.audit("prepare", "inputs/demo", error="02.png")

    def test_wrong_page_with_valid_png_signature(self):
        shutil.copyfile(self.views / "01.png", self.views / "02.png")
        self.audit("prepare", "inputs/demo", error="PDF view 2")

    def test_pdf_changed_after_manifest_creation(self):
        with (self.demo / "conversion.pdf").open("ab") as pdf:
            pdf.write(b"\n% changed\n")
        self.audit("prepare", "inputs/demo", error="do not match")

    def test_pptx_index_reads_table_once_and_flags_complex_objects(self):
        # Minimal OOXML parts exercise the indexer without a presentation library.
        folder = self.root / "inputs/table"
        folder.mkdir()
        image = (self.views / "02.png").read_bytes()
        ns = "http://schemas.openxmlformats.org"
        p = f'xmlns:p="{ns}/presentationml/2006/main"'
        a = f'xmlns:a="{ns}/drawingml/2006/main"'
        r = f'xmlns:r="{ns}/officeDocument/2006/relationships"'
        with ZipFile(folder / "table.pptx", "w") as deck:
            deck.writestr("ppt/presentation.xml", f'<p:presentation {p} {r}>'
                          '<p:sldIdLst><p:sldId r:id="s"/></p:sldIdLst></p:presentation>')
            deck.writestr("ppt/_rels/presentation.xml.rels", '<Relationships>'
                          '<Relationship Id="s" Target="slides/slide1.xml"/></Relationships>')
            deck.writestr("ppt/slides/slide1.xml", f"""<p:sld {p} {a} {r}>
                <a:p><a:r><a:t>Funnel</a:t></a:r></a:p>
                <a:tbl><a:tr>
                    <a:tc><a:p><a:t>Visitors</a:t></a:p></a:tc>
                    <a:tc><a:p><a:t>200</a:t></a:p></a:tc>
                </a:tr></a:tbl>
                <a:blip r:embed="fig"/><p:cxnSp/>
            </p:sld>""")
            deck.writestr("ppt/slides/_rels/slide1.xml.rels", '<Relationships>'
                          '<Relationship Id="fig" Target="../media/view.png"/></Relationships>')
            deck.writestr("ppt/media/view.png", image)
        self.audit("prepare", "inputs/table")
        output = self.root / "outputs/table"
        text = (output / "source.md").read_text(encoding="utf-8")
        self.assertIn("Funnel", text)
        self.assertIn("Visitors | 200", text)
        self.assertEqual(text.count("Visitors"), 1)
        self.assertEqual((output / "p01-img1.png").read_bytes(), image)
        self.assertIn("Review: complex content needs slide view", text)
