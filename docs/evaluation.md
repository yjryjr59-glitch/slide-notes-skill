# How to check the example

The public input is a two-page synthetic PDF. It deliberately separates the definitions on the first page from the counts embedded as an image on the second. The two archived guides use the same source. They are two attempts at one task.

## 1. Compare the source and answers

[Page 1](../inputs/demo/conversion-pages/01.png) · [Page 2](../inputs/demo/conversion-pages/02.png) · [Saved guide](../outputs/demo/notes.md) · [Isolated run](../outputs/demo/isolated/notes.md)

| Review question | Evidence | Observed result |
| --- | --- | --- |
| Did text extraction keep the numbers? | [Original text capture](../outputs/demo/original-extract.txt) | It kept the question, but lost all three table counts. |
| Did the guides use the right groups? | [Guide A coverage](../outputs/demo/coverage.csv) and [guide B coverage](../outputs/demo/isolated/coverage.csv) | Both used 20 buyers, 200 visitors and 50 checkout starters. |
| Do the calculations agree with the image? | Recalculate the rates from slide 2 using the definitions on slide 1. | Both report 20/200 = 10% and 20/50 = 40%. |
| Do the guides claim a redesign effect? | Read the explanations under the second topic. | Both say the deck lacks a comparison of versions. |

The [example-specific tests](../tests/test_examples.py) compare the saved calculations with manually specified counts read from the image. This check is separate from the general skill. The skill has no answer key for a new deck.

### What was independent?

The first guide was prepared with AI assistance for the demonstration. For the second, a separate Codex agent received only the skill folder and synthetic inputs in a clean working directory. It had no saved answer or prior conversation. The agent received this task prompt.

> Use the skill in skills/ppt-knowledge-extractor/ on inputs/demo/.

The new run produced [a different outline](../outputs/demo/isolated/outline.csv) and four display equations, compared with two in the first guide. It used the supplied page views because its Python environment lacked the optional renderer. It retained Markdown when Word export was unavailable. This run exposed inconsistent fallback advice. The public version now gives one instruction to keep Markdown if the Word dependencies are missing. A separate export check with the dependencies installed succeeded.

This is an agent reuse check on one input. There are no independent student outcomes or repeated trials across different decks.

## 2. Find the limits of the checker

From the repository root, run the following with Python 3.9 or newer.

```sh
python3 demo.py --verbose
```

The script verifies the unmodified guide first. It then copies the files to a temporary directory, introduces each error separately and runs the same checker each time. Nothing is sent to a model. The expected outcomes below are regression checks on the example.

| Deliberate change | What the checker does | Why |
| --- | --- | --- |
| Relabel page 2 as page 3 | Flags the change | Page IDs must match the source order. |
| Damage the saved page image | Flags the change | Its bytes differ from the supplied page view. |
| Lower a star rating only in a heading | Flags the change | Headings must match the outline. |
| Remove an opening math delimiter | Flags the change | Display blocks must have paired delimiters. |
| Write 20/50 = 10% | Misses the error | The general checker does no arithmetic. |
| Credit a redesign for the rate difference | Misses the error | The wording requires a judgment about evidence. |
| Remove the denominator from a valid formula | Misses the error | A syntactically valid formula can describe the wrong quantity. |

The mix of errors was chosen to illustrate boundaries. **Four flags out of seven is not an estimate of detection accuracy.** A clean structural check still calls for a reader to inspect the figures, recalculate examples and question causal explanations.

## 3. Reproduce the offline checks

```sh
python3 -m unittest discover -s tests -v
python3 skills/ppt-knowledge-extractor/scripts/audit.py check inputs/demo outputs/demo
python3 skills/ppt-knowledge-extractor/scripts/audit.py check inputs/demo outputs/demo/isolated
```

The tests exercise both archived guides, repeated preparation, stale or missing PDF page views, changed images, the Word fallback and a small synthetic PowerPoint indexing fixture. The PowerPoint test covers text, a native table, an embedded image and a complex object requiring review. It does not evaluate a complete PowerPoint lecture.

## Running on your own material

Use a working copy and a local agent that can view images, read files and run Python. Keep the `skills/` folder in place. From the project root, put one permitted file into `inputs/my-topic/` and ask the agent to use the skill on that folder.

| Task | Requirements |
| --- | --- |
| Verify the sample | Python 3.9+ standard library. The PDF and the supplied views have a matching manifest. |
| Read a new PDF | PyMuPDF, or a separately verified set of rendered pages and a matching manifest. |
| Index a PPTX | Built-in text, table and embedded image indexing. Install python-pptx for the additional extraction pass. Complex objects may need slide views. |
| Export Word | python-docx and Pandoc 2.15+. Keep Markdown if either is unavailable. |

To inspect a deck before generation, run `python3 skills/ppt-knowledge-extractor/scripts/audit.py prepare inputs/my-topic`. This command indexes the file and prints the output path. An agent is still needed to interpret the pages and write the notes. Each repeat gets a separate directory.

**Privacy.** The scripts work on local files. Check your chosen agent's data handling before using private materials. New input and output folders are ignored by Git. Never replace tracked sample files with personal material. Check the staged paths before sharing changes.
