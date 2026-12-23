# From User Feedback to Product Decisions

I wanted to study from Chinese explanations and still recognize the English terms in a question. The hardest part was deciding when I could put the slides away. A readable summary could leave out exactly what I needed to solve the next problem.

## 1. I could follow the explanation but could not do the calculation

**What I noticed.** In a guide on confidence intervals, the instructions referred to a degrees-of-freedom formula I could not find. I also had trouble locating the explanation of standard error.

**What changed.** I asked for a visual pass over formulas and figures. The agent now compares symbols with the page image, explains the variables in context and closes the guide with a formula sheet. If it cannot read a symbol, it marks the page for review.

**What I can verify.** The [sample guide](../outputs/demo/notes.md) includes both denominators. The original complaint explains the design choice. I have no record confirming that the first confidence-interval guide was fully repaired. A well-formatted formula can still be wrong.

## 2. Counting slides gave me false confidence

**What happened.** In a four-slide regression example, a text extractor found every slide and zero of the 32 price observations in an image table. The first agent inspected the image separately and recovered the values. Both the earlier and later guides had the right rounded predictions.

**What changed.** I wanted that recovery step to be visible. The skill keeps the extracted text and the figures, asks for a separate recalculation and links every slide to a topic and a specific check. An unknown unit stays open.

**What to inspect.** In the public example, compare [the text layer](../outputs/demo/original-extract.txt) with [slide 2](../outputs/demo/p02-img1.png). The buyer count is missing from the text. The [coverage row](../outputs/demo/coverage.csv) records where it was found and how it was used. Preserving the image gives a reader something to check. It does not transcribe the image automatically.

## 3. A plausible explanation became a supposed rule

**What I challenged.** My notes said a particular response would last forever after a breach in a pricing game. I went back to the slide and could not find a duration.

**What changed.** I asked the agent to separate what the source states from its own reasoning. Added calculations and interpretations carry a visible “补充” label. A conflict or missing premise goes into the review log.

**What happened next.** In a fresh session on the pricing example, the agent treated the duration as an assumption and kept the issue open. That is one documented case. In this repository, the equivalent question is whether a difference between two conversion rates establishes a redesign effect. The [second guide](../outputs/demo/isolated/notes.md) explains why it does not.

## 4. A rewrite lost my study priorities

**What I wanted to keep.** My earlier workflow already had a topic outline and stars. One rewrite dropped them. Restoring the format also raised a question about what the stars should promise.

**What changed.** I use stars for practice depth. One means I can define a term, two means I can apply it, and three means I can explain the reasoning and limitations. The agent saves the [outline](../outputs/demo/outline.csv) first. The checker compares its IDs, headings and stars with the contents and body.

**What can fail.** Changing just one heading's priority causes a reproducible error in [the demo](../demo.py). A consistent but poorly chosen priority still needs a student's judgment.

## Evidence and limits

These are retrospective notes from my own study records and archived runs. I identified the problems, chose the cases and set the review priorities. Doubao assisted with the original workflow. Codex helped revise the instructions, implement checks, run examples and verify numerical evidence. The agents performed the detailed recalculations.

The original decks, private conversations and course submissions are excluded. The synthetic example makes the failure pattern reproducible without distributing those materials. It cannot independently verify the historical results.

**Next decision.** Would another student catch more mistakes with page links? I would compare two matched sets of notes with and without the evidence links, rotate the order across readers and record missed errors, false alarms and time to verify. No student trial has been run.
