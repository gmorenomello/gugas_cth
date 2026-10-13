# Does the model cite the right lines

Type: prototype
Status: resolved

## Question

On two or three real PDFs and two or three Ollama models of different sizes, does the pipeline decided in [How the citation stays right when the answer is planted](06-citation-guarantee.md) and [Which stack the first version is built on](07-stack.md) hold up? Build a throwaway script and measure:

- how often the returned line numbers are the right ones, and how often the JSON is malformed;
- how often the support check catches a bad citation, and how often a planted rewrite is caught as still-correct;
- whether an empty line list reliably means "not covered";
- that an oversized prompt is refused, not truncated, and from which Ollama version;
- real token counts per page, to confirm the 8,192 default reading length;
- pdfminer.six against PyMuPDF on the same PDFs (lines, paragraphs, boxes);
- that a container reaches a host-native Ollama on macOS, Windows and Linux;
- how reliably a model draws key points and labels a paraphrase against them, on a few hand-written good, incomplete and wrong paraphrases;
- a sensible default for the own-words threshold;
- which model is the smallest that is good enough, to become the recommended model.

Needs Ollama installed with the test models pulled.

## Answer

Prototype run and decided with the owner, 2026-10-12. Scripts, logs and raw results: [../prototypes/11-cites-the-right-lines/](../prototypes/11-cites-the-right-lines/) (`extract.py`, `run.py`, `replant.py`, `results_*.json`).

**What was run**
- Ollama 0.40.2 on a 128 GB Mac. Models `gemma4:latest` (8B) and `qwen3.5:2b` (2B). Two public papers (arXiv 1706.03762, single column, 15 pages; arXiv 1810.04805, two columns, 16 pages), extracted with pdfminer.six, full text sent as one numbered line per line.
- 12 answerable and 4 unanswerable simple factual questions, one run each. A small sample.

| Check | gemma4 (8B) | qwen3.5 (2B) |
|---|---|---|
| Valid JSON reply | 16 of 16 | 15 of 16 |
| Cited exactly the right line | 12 of 12 | 9 of 12 |
| Said "not covered" when it was not | 4 of 4 | 4 of 4 |
| Support check passed its own citation | 12 of 12 | 7 of 11 |
| Support check rejected random lines | 12 of 12 | 11 of 11 |
| Paraphrase grading matched intent | 8 of 8 | 6 of 8 |

**Findings**
- Planting: a plain "make it wrong" prompt returned the answer unchanged 5 times in 12 (gemma4) and 9 in 11 (qwen). A prompt that makes the model name the fact it changes, and what to, changed every answer on both. The planted check then caught 12 of 12 (gemma4) and 8 of 11 (qwen). One of gemma4's 12 was garbled. Only error plants were produced this way.
- Truncation: by default an 18,181-token prompt with a 2,048 reading length returned HTTP 200 having read 1,027 tokens. With top-level `shift: false` or `truncate: false` the request is refused with HTTP 400.
- Tokens per page: about 935 (single column) and 1,715 (two columns), including line numbers.
- pdfminer.six needs `LAParams(detect_vertical=True)` and horizontal boxes only, or a margin watermark becomes dozens of one-character lines. It kept visual lines whole. PyMuPDF split single visual lines into several. Only one page of each paper was inspected.
- Answer calls averaged 35 to 52 seconds though the first took 6 to 8; switching reading length between calls probably reloads the model (not confirmed).

**Decisions**
- The planting call must name the fact it changes and what it changes it to; code rejects a rewrite identical to the original. Omission plants stay in the design, marked unproven.
- Default suggested model: DeepSeek V4 Flash (owner's choice). It was not part of this prototype. The app warns below an 8B-class model.
- Default reading length stays 8,192. The session screen states how many tokens the documents need and offers raising the reading length or continuing in search mode.
- Every call in a session uses the same reading length.
- Minimum Ollama version: 0.40.2.
- pdfminer.six is confirmed as the extractor.

**Carried into the spec as risks to check during the build**
- The container reaching a host-native Ollama on macOS, Windows and Linux (the Docker daemon was not running; other systems not available).
- The own-words threshold default.
- Omission plants.
- Lines versus sentences as the unit; larger and harder question sets; DeepSeek V4 Flash on this pipeline.
