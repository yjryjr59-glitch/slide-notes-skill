#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
提取 PDF 文件内容：每页文本 + 页面渲染图 + 图片对象导出（供公式/图表视觉核对与插图）。

用法:
    python3 extract_pdf.py <pdf文件路径> [--outdir DIR] [--dpi 150] [--export-images]

输出:
    - 每页文本（公式在文本层时可直接读取）；
    - 全部页面渲染 PNG（默认输出到 <pdf名>_page_imgs/），公式/图表以图片或
      扫描形式存在时，须用 Read 打开渲染图视觉读取；
    - --export-images 时，把页面内嵌的图片对象提取到 <outdir>/embedded/ 目录，
      供复习资料插图使用。
"""

import argparse
import os
import sys

try:
    import fitz  # PyMuPDF
except ImportError:
    print("错误: 未安装 PyMuPDF，请先运行: pip install pymupdf", file=sys.stderr)
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="提取 PDF 全部内容（文本+渲染图+图片导出）")
    parser.add_argument("pdf_path", help="PDF 文件路径")
    parser.add_argument("--outdir", default=None,
                        help="渲染图输出目录（默认: <pdf名>_page_imgs）")
    parser.add_argument("--dpi", type=int, default=150, help="渲染分辨率，默认150")
    parser.add_argument("--export-images", action="store_true",
                        help="同时导出页面内嵌图片对象到 <outdir>/embedded/")
    args = parser.parse_args()

    doc = fitz.open(args.pdf_path)
    outdir = args.outdir or (os.path.splitext(args.pdf_path)[0] + "_page_imgs")
    os.makedirs(outdir, exist_ok=True)
    emb_dir = os.path.join(outdir, "embedded")
    if args.export_images:
        os.makedirs(emb_dir, exist_ok=True)

    print(f"总页数: {doc.page_count}")
    print(f"渲染图目录: {outdir}")
    if args.export_images:
        print(f"图片对象导出目录: {emb_dir}")
    print("=" * 60)

    for i, page in enumerate(doc, 1):
        text = page.get_text().strip()
        imgs = page.get_images(full=True)

        pix = page.get_pixmap(dpi=args.dpi)
        img_path = os.path.join(outdir, f"page_{i:03d}.png")
        pix.save(img_path)

        print(f"\n===== 第 {i} 页 =====")
        print(text if text else "(本页无文本，请查看渲染图)")

        if imgs:
            print(f"[提示] 本页含 {len(imgs)} 个图片对象，公式/图表可能以图片存在，"
                  f"请 Read 渲染图核对: {img_path}")
            if args.export_images:
                for j, img_info in enumerate(imgs, 1):
                    try:
                        xref = img_info[0]
                        ext = doc.extract_image(xref)["ext"]
                        blob = doc.extract_image(xref)["image"]
                        fname = f"p{i:03d}_img{j:02d}.{ext}"
                        with open(os.path.join(emb_dir, fname), "wb") as f:
                            f.write(blob)
                        print(f"[图片已导出] {fname}")
                    except Exception:
                        continue
        else:
            print(f"(渲染图: {img_path})")


if __name__ == "__main__":
    main()
