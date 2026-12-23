# Slide notes you can check

An agent skill for turning English lecture slides into Chinese study notes with English terminology, worked examples and a trail back to each source page.

[中文使用指南](README.zh-CN.md) · [Product decisions](docs/product-decisions.md) · [Test results](docs/evaluation.md) · [Skill instructions](skills/ppt-knowledge-extractor/SKILL.md)

I built this for my own business analytics revision. An early text extractor counted all four slides in a deck and captured **none of the 32 prices** in a table embedded as an image. The agent recovered the numbers by looking at the image separately. I wanted a way to tell when that extra step was needed and to check the result myself.

## What the agent has to notice

The [second slide](outputs/demo/p02-img1.png) of this synthetic example puts three counts inside a picture. The [text extraction](outputs/demo/original-extract.txt) preserves the question and loses those counts. The guide has to read the picture, choose a denominator and explain what the two percentages mean.

![20 of 200 visitors bought, as did 20 of 50 people who started checkout. These are different groups in the same week.](docs/conversion.svg)

> “来访的人里有多少购买了？”问的是访客转化率（visitor conversion）。“开始结账的人里有多少购买了？”问的是结账转化率（checkout conversion）。

[See the original PDF](inputs/demo/conversion.pdf) · [Read the guide](outputs/demo/notes.md) · [Trace the evidence](outputs/demo/coverage.csv)

## See what slips through

Run this from the repository root with Python 3.9 or newer. No network, AI model or extra packages are needed.

```sh
python3 demo.py
```

The demo changes one thing at a time in temporary copies. The checker catches four structural errors. **Three content errors pass**, including a calculation that says 20 divided by 50 is 10%. I use the checker to find missing evidence and inconsistencies. I still check calculations and assumptions against the source.

## Generate a new guide

Open the repository in a fresh session of a local agent that can view images and run Python. Give it this prompt.

> Use the skill in skills/ppt-knowledge-extractor/ on inputs/demo/.

Look in the new `outputs/demo/repeat-NN/` folder. The agent writes a ranked outline, Chinese notes and a page-by-page coverage log. Stars indicate practice depth. Any `review` row names a question to resolve before relying on the guide.

For your own material, put one permitted PPTX or PDF in `inputs/my-topic/` and change the prompt accordingly. A new PDF requires PyMuPDF or verified page images. The optional PowerPoint extractor uses python-pptx. Word export requires python-docx and Pandoc 2.15+. [Setup and limits](docs/evaluation.md#running-on-your-own-material)

## What I contributed

I set the study priorities, challenged a missing formula and questioned an assumption I could not trace to the slides. I developed the original skill with Doubao. Codex helped with the scripts, source checks, calculations, synthetic demo and documentation. The [decision log](docs/product-decisions.md) separates my feedback from the agents’ work.

The evidence covers my own study workflow and a small synthetic example. I have no measured time savings, learning outcomes or independent student trials.
