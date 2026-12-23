#!/usr/bin/env python3
"""Build new printable notes from one local notes.md, using Pandoc and NotesDoc."""
import argparse
import io
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile

sys.dont_write_bytecode = True
try:
    from gen_notes_docx import NotesDoc
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT as Vertical
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    from docx.table import Table
except ImportError as exc:
    raise SystemExit(
        f"Word helper unavailable ({exc}). Keep notes.md and report the missing dependency. "
        "Word export requires python-docx and Pandoc 2.15+."
    )

NAVY, BLUE, INK, GREY, TEAL = "163D65", "1E5486", "1A2633", "50677D", "126561"
FONT = "Microsoft YaHei"
WIDTH = 17.4


def node(name, **attributes):
    tag = OxmlElement(name)
    for key, value in attributes.items():
        tag.set(qn(name.split(':')[0] + ':' + key), str(value))
    return tag


def font(run, size, color, bold=None):
    run.font.name = "Arial Unicode MS" if "☐" in getattr(run, "text", "") else "Arial"
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor.from_string(color)
    if bold is not None:
        run.font.bold = bold
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), FONT)


def space(p, before=1, after=4, line=1.12, align=Align.LEFT):
    fmt = p.paragraph_format
    fmt.space_before, fmt.space_after = Pt(before), Pt(after)
    fmt.line_spacing, fmt.widow_control = line, True
    p.alignment = align
    return fmt


def pandoc(data, source, dest):
    proc = subprocess.run(["pandoc", "--sandbox", "-f", source, "-t", dest],
                          input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=90, check=False)
    if proc.returncode or proc.stderr:
        raise ValueError("Pandoc conversion needs review. " +
                         proc.stderr.decode("utf-8", errors="replace").strip())
    return proc.stdout


def convert(root, text):
    # Parse before conversion. Never give a document-supplied file path to the DOCX writer.
    # Word's Pandoc writer turns a leading checkbox into a numbering scheme.
    # Keep each task as an independent paragraph so its checkbox survives copying.
    text = re.sub(r"(?m)^[ \t]*(?:[-*+] +)?(?=☐)", "\n", text)
    ast = json.loads(pandoc(text.encode(), "markdown+tex_math_dollars-implicit_figures-task_lists", "json"))
    pictures = {}
    if ast["meta"]:
        raise ValueError("Start the guide with a title, without document metadata.")
    if "NOTES_LOCAL_IMAGE_" in text:
        raise ValueError("Reserved image marker in notes.md.")
    if re.search(r"(?i)(?:https?|file|ftp|mailto|javascript):|\bdata:[^\s,]+,|www\.", text):
        raise ValueError("External references are not allowed.")

    def visit(obj):
        if isinstance(obj, list):
            for value in obj:
                visit(value)
        elif isinstance(obj, dict):
            tag = obj.get("t")
            if tag in {"Link", "RawBlock", "RawInline", "Note"}:
                raise ValueError(f"Unsupported {tag}. Use local Markdown with no links, raw code or footnotes.")
            if tag == "Image":
                _, caption, (filename, _) = obj["c"]
                path = root / filename
                if (not re.fullmatch(r"p[0-9]+-img[0-9]+\.(?:png|jpe?g|gif|bmp)", filename, re.I)
                        or path.is_symlink() or not path.is_file()
                        or path.resolve().parent != root or path.stat().st_size > 32*1024**2):
                    raise ValueError(f"Expected an exported local picture, got {filename!r}")
                visit(caption)
                mark = f"NOTES_LOCAL_IMAGE_{len(pictures)} "
                pictures[mark] = path
                obj.update(t="Span", c=[["", [], []], [{"t":"Str", "c":mark}, *caption]])
                return
            for value in obj.values():
                visit(value)

    visit(ast)
    data = pandoc(json.dumps(ast, ensure_ascii=False).encode(), "json", "docx")
    return Document(io.BytesIO(data)), pictures


def page(doc, title):
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm((21-WIDTH)/2)
    sec.top_margin = sec.bottom_margin = Cm(1.7)
    sec.header_distance, sec.footer_distance = Cm(.84), Cm(.84)
    h = sec.header.paragraphs[0]
    space(h, 0, 0, 1)
    font(h.add_run(title if len(title) <= 36 else title[:35] + "…"), 9, GREY)
    border = node("w:pBdr")
    border.append(node("w:bottom", val="single", sz=5, space=4, color="C0D4E6"))
    h._p.get_or_add_pPr().append(border)
    foot = sec.footer.paragraphs[0]
    space(foot, 0, 0, 1, Align.RIGHT)
    foot._p.append(node("w:fldSimple", instr="PAGE"))
    font(foot.add_run("   /   "), 9, GREY)
    foot._p.append(node("w:fldSimple", instr="NUMPAGES"))
    props = doc.core_properties
    props.title, props.author, props.last_modified_by, props.comments = title[:250], "", "", ""


def rich(p, old, size=10.5, color=INK, bold=None):
    # Carry Pandoc's editable inline and display math across without importing its page styles.
    for elem in old._p:
        if elem.tag != qn("w:pPr"):
            p._p.append(deepcopy(elem))
    for run in p.runs:
        font(run, size, TEAL if run.bold and bold is None else color, bold)


def width_weight(value):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in value)


def table(book, old):
    cells = [row.cells for row in old.rows]
    data = [[c.text for c in row] for row in cells]
    if not data or not data[0]:
        raise ValueError("Empty table.")
    weights = [max(5, min(46, max(map(width_weight, col))))**.54 for col in zip(*data)]
    widths = [WIDTH*n/sum(weights) for n in weights]
    out = book.table(data[0], data[1:], widths, header_fill="DBEAF7")
    for col, width in zip(out.columns, widths):
        col.width = Cm(width)
    borders = node("w:tblBorders")
    for side in ("top", "bottom", "left", "right", "insideH", "insideV"):
        borders.append(node("w:"+side, val="single", color="BDD2E4", sz=4))
    out._tbl.tblPr.append(borders)
    for i, row in enumerate(out.rows):
        pr = row._tr.get_or_add_trPr()
        pr.append(node("w:cantSplit"))
        if not i:
            pr.append(node("w:tblHeader"))
        for j, cell in enumerate(row.cells):
            cell.vertical_alignment = Vertical.CENTER
            if i and not i % 2:
                book._shade(cell, "F3F8FC")
            for k, source in enumerate(cells[i][j].paragraphs):
                p = cell.add_paragraph() if k else cell.paragraphs[0]
                p.clear()
                align = Align.RIGHT if i and re.fullmatch(r"[-+−\d.,% ]+", source.text) else Align.LEFT
                fmt = space(p, 1.6, 1.6, 1.03, align)
                fmt.keep_with_next = i == 0 or (len(data) < 6 and i < len(data)-1)
                rich(p, source, 9.5 if len(widths) < 6 else 9, NAVY if not i else INK, True if not i else None)


def fix_math(doc):
    for display in doc._element.xpath(".//m:oMathPara"):
        props = display.find(qn("m:oMathParaPr"))
        if props is None:
            props = node("m:oMathParaPr")
            display.insert(0, props)
        for jc in props.findall(qn("m:jc")):
            props.remove(jc)
        props.append(node("m:jc", val="center"))
    for acc in doc._element.xpath(".//m:acc"):
        mark = acc.find(qn("m:accPr") + "/" + qn("m:chr"))
        if mark is not None and mark.get(qn("m:val")) in ("‾", "̅", "¯"):
            acc.tag = qn("m:bar")
            mark.getparent().tag = qn("m:barPr")
            mark.tag = qn("m:pos")
            mark.set(qn("m:val"), "top")
    for r in doc._element.xpath(".//m:r"):
        symbol = r.find(qn("m:t"))
        if symbol is not None and symbol.text in ("∣", "|"):
            symbol.text = "|"
            props = r.find(qn("m:rPr"))
            if props is None:
                props = node("m:rPr")
                r.insert(0, props)
            props.append(node("m:nor"))


def build(root):
    source, output = root/"notes.md", root/"notes.docx"
    if output.is_symlink() or output.exists():
        raise ValueError("notes.docx already exists. Choose a new run folder.")
    if source.is_symlink() or not source.is_file() or source.stat().st_size > 10*1024**2:
        raise ValueError("Expected local notes.md.")
    if not shutil.which("pandoc"):
        raise ValueError("Pandoc is unavailable. Read notes.md directly. No Word file created.")
    text = source.read_text(encoding="utf-8-sig")
    raw, pictures = convert(root, text)
    blocks = [e for e in raw._element.body if e.tag in {qn("w:p"), qn("w:tbl")}]
    if (len(blocks) < 3 or not text.startswith("# ")
            or any(e.tag != qn("w:p") for e in blocks[:2])):
        raise ValueError("Expected a Chinese # title, an English subtitle and the guide.")
    title, subtitle = [Paragraph(e, raw).text.strip() for e in blocks[:2]]
    if not title or not subtitle or Paragraph(blocks[1], raw).style.name.startswith("Heading"):
        raise ValueError("Supply the title and subtitle on separate lines, before the first section.")
    book = NotesDoc(title=title, subtitle=subtitle, font=FONT)
    doc = book.doc
    page(doc, title)
    book.cover()
    # Compact the original cover so the directory fits on the same sheet.
    for p in doc.paragraphs:
        if not p.text:
            p._p.getparent().remove(p._p)
    sub, heading = doc.paragraphs
    sub._p.addprevious(heading._p)
    for p, size, color in [(heading, 19, NAVY), (sub, 12, GREY)]:
        space(p, 4, 6, 1.1, Align.CENTER).keep_with_next = True
        font(p.runs[0], size, color, p is heading)

    reference = False
    previous = None
    for block in blocks[2:]:
        if block.tag == qn("w:tbl"):
            table(book, Table(block, raw))
            previous = None
            continue
        old = Paragraph(block, raw)
        tx = old.text.strip()
        level = re.fullmatch(r"Heading ([2-9])", old.style.name)
        eq = bool(block.xpath(".//m:oMathPara"))
        if level:
            n = min(int(level.group(1))-1, 3)
            (book.h1, book.h2, book.h3)[n-1](tx)
            p = doc.paragraphs[-1]
            p.style = f"Heading {n}"
            p._p.xpath("./w:pPr/w:outlineLvl")[0].set(qn("w:val"), str(n-1))
            fmt = space(p, 8, 5, 1.08)
            fmt.keep_with_next = True
            if n == 1:
                reference = "公式速查" in tx
                fmt.page_break_before = reference
            p.clear()
            rich(p, old, (16,13,11.5)[n-1], NAVY if n==1 else BLUE, True)
        elif tx.startswith("NOTES_LOCAL_IMAGE_"):
            marker = tx.split(" ", 1)[0] + " "
            path = pictures.pop(marker)
            caption = tx[len(marker):].strip() or path.name
            book.image(str(path), width_cm=9.6 if reference else 12.5, caption=caption)
            shape = doc.inline_shapes[-1]
            if shape.height > Cm(13.5):
                shape.width = round(shape.width*Cm(13.5)/shape.height)
                shape.height = Cm(13.5)
            pic, p = doc.paragraphs[-2:]
            space(pic, 4, 0, 1.02, Align.CENTER).keep_with_next = True
            space(p, 1, 5, 1.06, Align.CENTER)
            font(p.runs[0], 9, GREY)
        else:
            p = book.para("")
            if eq:
                space(p, 2, 4, 1.04, Align.CENTER)
                if previous is not None and (reference or not previous._p.xpath(".//m:oMathPara")):
                    previous.paragraph_format.keep_with_next = True
            else:
                space(p, 1, 3, 1.04 if reference else 1.06)
                if tx.startswith("☐"):
                    space(p, 0, 2, 1.02).keep_together = True
                    if previous is not None and previous.text.startswith("☐"):
                        previous.paragraph_format.keep_with_next = True
                if block.xpath("./w:pPr/w:numPr") and not tx.startswith("☐"):
                    font(p.add_run("•  "), 10.5, TEAL, True)
                if reference and previous is not None and previous._p.xpath(".//m:oMathPara"):
                    previous.paragraph_format.keep_with_next = True
            rich(p, old)
        previous = p

    if pictures:
        raise ValueError("Place each picture on a separate Markdown paragraph.")
    fix_math(doc)
    memory = io.BytesIO()
    book.save(memory)
    memory.seek(0)
    with ZipFile(memory) as package:
        if any(b'TargetMode="External"' in package.read(k) for k in package.namelist() if k.endswith(".rels")):
            raise ValueError("External link in output.")
    memory.seek(0)
    check = Document(memory)
    count = lambda d: len(d._element.xpath(".//m:oMathPara"))
    if (count(raw) != count(check) or len(check.tables) != len(raw.tables)
            or text.count("☐") != "".join(check._element.xpath(".//w:t/text()")).count("☐")):
        raise ValueError("Check the tables and equations. Word output withheld.")
    with output.open("xb") as stream:
        stream.write(memory.getvalue())
    print(f"{output} | {len(check.tables)} tables, {len(check.inline_shapes)} images, {count(check)} display equations.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Local output folder containing notes.md")
    args = parser.parse_args()
    try:
        if args.folder.is_symlink() or not args.folder.is_dir():
            raise ValueError("Choose a local directory, not a link.")
        build(args.folder.resolve(strict=True))
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(str(exc))
