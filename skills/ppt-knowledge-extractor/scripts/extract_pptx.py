#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
提取 PPTX 文件中的全部内容：文本、表格、原生公式(OMML)、OLE 公式对象、图片，按页码输出。

用法:
    python3 extract_pptx.py <pptx文件路径> [--max-chars N] [--images-dir DIR]

输出:
    1) 每页的标题、正文、表格、OMML 原生公式文本（📐 公式: ...）；
    2) [OLE公式] / [图片] 风险提示（文本提取不到，须视觉核对后补入）；
    3) 页面标题清单（页号 | 标题），用于对照"概念无遗漏"；
    4) --images-dir 指定时，把页面所有图片导出为文件，供复习资料插图使用。
"""

import argparse
import os
import sys

try:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
except ImportError:
    print("错误: 未安装 python-pptx，请先运行: pip install python-pptx", file=sys.stderr)
    sys.exit(1)

try:
    from lxml import etree
    HAS_LXML = True
except ImportError:
    HAS_LXML = False

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def extract_omml_formulas(shape):
    """提取 shape 中的 OMML 原生公式文本（PowerPoint 公式）。

    公式以 <m:oMath> 形式内嵌在文本框 XML 中，python-pptx 的 text_frame
    完全读不到其内容，必须从 XML 层提取 <m:t> 文本。
    """
    if not HAS_LXML or not hasattr(shape, "_element"):
        return []
    formulas = []
    for omath in shape._element.iter(f"{{{M_NS}}}oMath"):
        # 跳过嵌套在其它 oMath 内的子公式（其父节点可能是 <m:e> 而非 <m:oMath>），避免重复提取
        if any(a.tag == f"{{{M_NS}}}oMath" for a in omath.iterancestors()):
            continue
        chunks = [t.text or "" for t in omath.iter(f"{{{M_NS}}}t")]
        if chunks:
            formulas.append("".join(chunks))
    return formulas


def get_page_title(slide):
    """识别页面标题：优先标题占位符，兜底取第一个有文字的文本。"""
    for shape in slide.shapes:
        if shape.is_placeholder and shape.placeholder_format.idx == 0:
            if shape.has_text_frame and shape.text_frame.text.strip():
                return shape.text_frame.text.strip()
    for shape in slide.shapes:
        if shape.has_text_frame and shape.text_frame.text.strip():
            return shape.text_frame.text.strip().split("\n")[0][:60]
    return "(无标题)"


def extract_slide_text(slide):
    """提取单页所有文本与表格（跳过标题占位符，标题已单独输出）。"""
    texts = []
    for shape in slide.shapes:
        if shape.is_placeholder and shape.placeholder_format.idx == 0:
            continue  # 标题占位符已在 [标题] 行输出，避免重复
        if shape.has_text_frame:
            for para in shape.text_frame.paragraphs:
                text = para.text.strip()
                if text:
                    texts.append(text)
        if shape.has_table:
            for row in shape.table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                texts.append(" | ".join(cells))
    return texts


def detect_special_shapes(slide):
    """检测 OLE 公式对象与图片，返回 [(类型, 形状名, 说明)]。"""
    notes = []
    for shape in slide.shapes:
        st = shape.shape_type
        if st == MSO_SHAPE_TYPE.EMBEDDED_OLE_OBJECT:
            notes.append(("OLE公式", shape.name,
                          "MathType/嵌入公式对象，文本无法提取，须视觉核对后补入"))
        elif st in (MSO_SHAPE_TYPE.PICTURE, MSO_SHAPE_TYPE.LINKED_PICTURE):
            notes.append(("图片", shape.name, "内容需视觉识别（可能含公式截图/图表）"))
    return notes


def export_images(slide, outdir, page_no):
    """导出页面所有图片到 outdir，返回导出文件名列表。"""
    exported = []
    for shape in slide.shapes:
        st = shape.shape_type
        if st == MSO_SHAPE_TYPE.PICTURE and shape.image:
            try:
                ext = shape.image.ext or "png"
                blob = shape.image.blob
                fname = f"p{page_no:03d}_img{shape.shape_id}.{ext}"
                with open(os.path.join(outdir, fname), "wb") as f:
                    f.write(blob)
                exported.append(fname)
            except Exception:
                continue
    return exported


def main():
    parser = argparse.ArgumentParser(
        description="提取 PPTX 全部内容（文本/表格/公式/图片导出/页标题清单）")
    parser.add_argument("pptx_path", help="PPTX 文件路径")
    parser.add_argument("--max-chars", type=int, default=0,
                        help="单页最大字符数，0表示不限制（默认）")
    parser.add_argument("--images-dir", default=None,
                        help="图片导出目录（导出全部页面图片，供复习资料插图）")
    args = parser.parse_args()

    prs = Presentation(args.pptx_path)
    print(f"总页数: {len(prs.slides)}")
    print("=" * 60)

    image_dir = None
    if args.images_dir:
        image_dir = args.images_dir
        os.makedirs(image_dir, exist_ok=True)
        print(f"图片导出目录: {image_dir}")

    page_titles = []
    for i, slide in enumerate(prs.slides, 1):
        title = get_page_title(slide)
        page_titles.append((i, title))

        print(f"\n===== 第 {i} 页 =====")
        lines = [f"[标题] {title}"] if title != "(无标题)" else []

        lines.extend(extract_slide_text(slide))

        formulas = []
        for shape in slide.shapes:
            formulas.extend(extract_omml_formulas(shape))
        for f in formulas:
            lines.append(f"📐 公式: {f}")

        for kind, name, note in detect_special_shapes(slide):
            lines.append(f"[{kind}] {name}: {note}")

        if image_dir:
            exported = export_images(slide, image_dir, i)
            for fname in exported:
                lines.append(f"[图片已导出] {fname}")

        page_text = "\n".join(lines)
        if args.max_chars > 0 and len(page_text) > args.max_chars:
            page_text = page_text[:args.max_chars] + "\n...(已截断)"
        print(page_text if page_text else "(本页无文本内容)")

    # 页面标题清单：概念无遗漏对照表
    print("\n" + "=" * 60)
    print("页面标题清单（用于概念无遗漏对照）：")
    for i, t in page_titles:
        print(f"  第{i}页 | {t}")


if __name__ == "__main__":
    main()
