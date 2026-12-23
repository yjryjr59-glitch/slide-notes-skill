# 把英文课件整理成能回查原页的中文笔记

[English](README.md) · [看两页示例课件](inputs/demo/conversion.pdf) · [读中文笔记](outputs/demo/notes.md) · [查看设计取舍](docs/product-decisions.md)

我用中文理解概念，做题时还需要认出英文术语。复习时，我最想知道的是，合上课件之后，单靠笔记能不能把题做出来。

这个 Skill 让能看图、运行 Python 的 AI 助手按知识点整理笔记。它保留图表、例题、辨析、自查题和公式表，并记录每一页的依据与疑问。

## 先看一个容易出错的地方

[第 2 页](outputs/demo/p02-img1.png)的数字都在图片里。[纯文本提取结果](outputs/demo/original-extract.txt)留下了问题，却漏掉了人数。

| 问题 | 计算 | 答案 |
| --- | --- | ---: |
| 访客中有多少人购买？ | 20 名买家 ÷ 200 名访客 | 10% |
| 开始结账的人中有多少人购买？ | 20 名买家 ÷ 50 名开始结账者 | 40% |

两项数据来自同一周。分母变了，不能据此断言改版让转化率提高了 30 个百分点。笔记把这段判断标作补充分析。

## 不用模型，先试检查器

下载仓库并解压，在含有 `demo.py` 的目录下用 Python 3.9 或更高版本运行。

```sh
python3 demo.py
```

程序先核验原笔记，再给临时副本逐个放入 7 个错误。它能找出页码错位、图片损坏、星级不一致和公式分隔符错误。算错比例、擅自下因果结论、公式漏掉分母，这三种错误仍能通过结构检查。原笔记不会被改动。

## 让 AI 生成一份新笔记

用能看图和运行 Python 的本地代理打开本项目，在新会话里发送下面这句提示。

> 请读取 skills/ppt-knowledge-extractor/SKILL.md，按技能要求处理 inputs/demo/。

新结果在 `outputs/demo/repeat-NN/`。已有笔记会保留。

| 文件 | 先看什么 |
| --- | --- |
| [outline.csv](outputs/demo/outline.csv) | 先看知识点、来源页和练习深度。★ 理解，★★ 应用，★★★ 独立解释。 |
| [notes.md](outputs/demo/notes.md) | 看例题能否逐步算出结果，原文和补充推理是否分开。 |
| [coverage.csv](outputs/demo/coverage.csv) | 看每页的依据。遇到 `review`，先解决后面的疑问。 |

换自己的材料时，把一份允许处理的 PPTX 或 PDF 放进 `inputs/my-topic/`，把提示中的路径换成这个目录。新 PDF 通常需要 PyMuPDF，PPTX 的增强提取依赖 python-pptx。导出 Word 还需要 python-docx 和 Pandoc 2.15 以上版本，缺少依赖时可直接使用 Markdown。

**隐私提醒**　脚本在本地处理文件。代理如何处理材料取决于你所选的服务，请先确认材料允许交给它。仓库默认忽略新放入的课件、笔记和重复运行结果。请勿用自己的课件覆盖已纳入版本管理的示例文件。

## 这个版本验证了什么

[独立会话生成的笔记](outputs/demo/isolated/notes.md)和原示例都算出了 10% 与 40%，也指出缺乏改版效果的对照证据。这次只测试了一个虚构案例，尚未测量同学的实际使用效果或节省的时间。[查看验证记录](docs/evaluation.md)
