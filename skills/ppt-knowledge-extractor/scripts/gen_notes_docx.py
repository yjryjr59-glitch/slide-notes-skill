#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Word 复习资料生成器（ppt-knowledge-extractor 配套脚本）。

把 output-standard.md 的输出规范固化为可复用 API，核心能力：
封面、五级标题、正文、三列表格、等宽树形图、图片插入（带图注）、分页。

The build_word.py helper imports NotesDoc to format a local guide.
字体：微软雅黑，正文 10.5pt，表格 9.5pt（默认，可改）。
"""

import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

DARK_BLUE = (0x1F, 0x3B, 0x73)
GRAY = (0x88, 0x88, 0x88)
RED = (0x8B, 0x00, 0x00)


class NotesDoc:
    def __init__(self, title="复习资料", subtitle="", font="微软雅黑",
                 body_size=10.5, table_size=9.5):
        self.doc = Document()
        self.title = title
        self.subtitle = subtitle
        self.font = font
        self.body_size = body_size
        self.table_size = table_size
        style = self.doc.styles["Normal"]
        style.font.name = font
        style.font.size = Pt(body_size)
        style._element.rPr.rFonts.set(qn("w:eastAsia"), font)

    # ---------- 基础 ----------
    def _run(self, p, text, size, bold=False, color=None, italic=False, font=None):
        r = p.add_run(text)
        f = font or self.font
        r.font.name = f
        r._element.rPr.rFonts.set(qn("w:eastAsia"), f)
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.italic = italic
        if color:
            r.font.color.rgb = RGBColor(*color)
        return r

    def _para(self, text="", size=None, bold=False, color=None, align=None,
              space_after=4, font=None, indent=None):
        p = self.doc.add_paragraph()
        if align is not None:
            p.alignment = align
        p.paragraph_format.space_after = Pt(space_after)
        if indent is not None:
            p.paragraph_format.left_indent = Cm(indent)
        if text:
            self._run(p, text, size or self.body_size, bold=bold, color=color, font=font)
        return p

    # ---------- 封面 ----------
    def cover(self, meta=None, note=None):
        for _ in range(6):
            self.doc.add_paragraph()
        if self.subtitle:
            self._para(self.subtitle, size=14, bold=True,
                       align=WD_ALIGN_PARAGRAPH.CENTER, color=(0x66, 0x66, 0x66))
            self.doc.add_paragraph()
        self._para(self.title, size=26, bold=True,
                   align=WD_ALIGN_PARAGRAPH.CENTER, color=DARK_BLUE)
        self.doc.add_paragraph()
        for line in (meta or []):
            self._para(line, size=11, align=WD_ALIGN_PARAGRAPH.CENTER)
        if note:
            self.doc.add_paragraph()
            self._para(note, size=9, color=GRAY, align=WD_ALIGN_PARAGRAPH.CENTER)

    # ---------- 标题 ----------
    def h1(self, text, color=DARK_BLUE):
        self._heading(text, 1, 16, color)

    def h2(self, text, color=DARK_BLUE):
        self._heading(text, 2, 13.5, color)

    def h3(self, text, color=DARK_BLUE):
        self._heading(text, 3, 12, color)

    def _heading(self, text, level, size, color):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(10 if level > 1 else 6)
        p.paragraph_format.space_after = Pt(6)
        self._run(p, text, size, bold=True, color=color)
        pPr = p._p.get_or_add_pPr()
        ol = OxmlElement("w:outlineLvl")
        ol.set(qn("w:val"), str(level))
        pPr.append(ol)

    # ---------- 正文 ----------
    def para(self, text, size=None, bold=False, color=None, indent=None, space_after=4):
        return self._para(text, size=size, bold=bold, color=color,
                          indent=indent, space_after=space_after)

    def bullet(self, text, size=None, bold=False, color=None):
        return self._para("• " + text, size=size, bold=bold, color=color, indent=0.2)

    def formula(self, text, caption=None):
        """公式行：加粗深蓝，可带前置说明。"""
        p = self._para("📐 " + text, bold=True, color=DARK_BLUE, indent=0.4)
        if caption:
            self._para(caption, size=9, color=GRAY, indent=0.4)
        return p

    def key(self, text):
        """重点原理：红色加粗。"""
        return self._para(text, size=self.body_size, bold=True, color=RED)

    # ---------- 表格 ----------
    def table(self, headers, rows, widths_cm=None, header_fill="D9E2F3"):
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        for j, h in enumerate(headers):
            c = t.rows[0].cells[j]
            if widths_cm:
                c.width = Cm(widths_cm[j])
            c.text = ""
            self._run(c.paragraphs[0], h, self.table_size, bold=True)
            self._shade(c, header_fill)
        for row in rows:
            cells = t.add_row().cells
            for j, v in enumerate(row):
                if widths_cm:
                    cells[j].width = Cm(widths_cm[j])
                cells[j].text = ""
                self._run(cells[j].paragraphs[0], v, self.table_size)
        return t

    @staticmethod
    def _shade(cell, hexcolor):
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:fill"), hexcolor)
        tcPr.append(shd)

    # ---------- 树形图（等宽字体） ----------
    def tree(self, text, size=9, font="Consolas"):
        for line in text.split("\n"):
            self._para(line, size=size, font=font, space_after=0)

    # ---------- 图片（核心：复习资料插图） ----------
    def image(self, path, width_cm=12, caption=None):
        """插入课件/渲染图，居中，可带图注。文件不存在时输出警告占位。"""
        if not os.path.exists(path):
            self._para(f"[图片缺失] {path}", size=9, color=RED)
            return
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        run.add_picture(path, width=Cm(width_cm))
        if caption:
            self._para(caption, size=9, color=GRAY, align=WD_ALIGN_PARAGRAPH.CENTER)

    # ---------- 分页 / 保存 ----------
    def page_break(self):
        self.doc.add_page_break()

    def save(self, path):
        self.doc.save(path)
        return path
