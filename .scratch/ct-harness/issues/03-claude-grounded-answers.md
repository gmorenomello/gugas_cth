# What the Claude API offers for grounded answers

Type: research
Status: resolved

## Question

What does the Claude API provide for answering questions over uploaded PDFs with citations: the Citations feature (what location granularity it returns for PDFs and for plain text), PDF support limits (pages, size), prompt caching for repeated questions over the same documents, and structured outputs? Which current model fits answer generation, planted-answer generation and paraphrase grading, and what is the rough cost per round for a 50-page document?

## Answer

> Largely superseded: the owner chose Ollama as the first provider ([Which stack the first version is built on](07-stack.md)). Kept for a later Claude provider.

Researched 2026-10-12 against Anthropic's official docs. Full findings, sources and arithmetic: [../research/03-claude-grounded-answers.md](../research/03-claude-grounded-answers.md).

- **Citation granularity:** a PDF sent as a PDF is cited by page number only. Plain text is cited by character offsets. A "custom content" document is cited by the index of the blocks we supply, with no further chunking.
- **So for line-level citations:** extract the PDF text locally, send it as custom content (one block per sentence or line), and map the returned block index to page / paragraph / line with our own table. The API guarantees the pointer is valid; it does not guarantee the model picked the best passage.
- **PDF limits:** 32 MB and 600 pages per request, no encryption. Scanned PDFs and images cannot be cited at all.
- **Prompt caching:** the document block is cacheable; reads cost 5% of input price on Claude Opus 5.5 and Claude Sonnet 5.5. Use the 1-hour TTL, and never toggle citations between calls, since that invalidates the cache.
- **Structured outputs cannot be combined with Citations** (the API returns a 400). The answer call is therefore free text plus citations; planting, grading and the report are separate calls with JSON schemas and no documents.
- **Planting:** generate the correct cited answer first, then rewrite it into the wrong variant in a second call. The original citation is kept, so it always points at the correct passage.
- **Models:** `claude-opus-5-5` for answers, planting and the report; `claude-sonnet-5-5` for paraphrase grading. Model id per job should be a setting. These fits are judgments, not yet tested.
- **Cost, 50 pages (about 112,500 tokens as text), Opus 5.5:** about $0.06 per round with caching versus $0.49 without; about $2.20 versus $9.90 for 20 rounds. Sonnet 5.5 for everything is half of that.
- **Open, needs a prototype:** sentence versus line blocks, how reliably the model cites the right block, and "not covered" detection from an empty citation list.
