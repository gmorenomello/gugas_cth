# 03 — What the Claude API offers for grounded answers

Researched 2026-10-12 against Anthropic's official docs (platform.claude.com) and the `claude-api` skill bundled with Claude Code (model table cached 2026-10-06). Where the two disagree, the docs page wins and the disagreement is noted. Anything labelled **UNVERIFIED** was not confirmed from a primary source and needs a prototype or a further docs check before it is relied on.

Source keys used below:

- [CIT] https://platform.claude.com/docs/en/build-with-claude/citations
- [PDF] https://platform.claude.com/docs/en/build-with-claude/pdf-support
- [VIS] https://platform.claude.com/docs/en/build-with-claude/vision
- [CACHE] https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- [SO] https://platform.claude.com/docs/en/build-with-claude/structured-outputs
- [PRICE] https://platform.claude.com/docs/en/about-claude/pricing
- [MODELS] https://platform.claude.com/docs/en/about-claude/models/overview
- [SKILL] `claude-api` skill shipped with Claude Code (Anthropic-authored, cached 2026-10-06); not a web page

## 1. Recommendation

1. **Do not send the PDF itself for the answer call. Extract the text locally, split it into blocks, and send it as a Citations "custom content" document.** The API then cites by block index, and our own block table turns that index into document / page / paragraph / line. This is the only documented route to finer-than-page precision for a PDF.
2. **One block per sentence (or per line), each stored locally with its page, paragraph and line range.** Prototype both; see caveat C1.
3. **Cache the document block with a 1-hour TTL** and keep `citations.enabled` constant on every call that carries the documents.
4. **Split the round into calls**, because Citations and structured outputs cannot share a request:
   - *Answer call* (documents + Citations, free text): the correct answer with citations. No citations returned → "not covered", no round.
   - *Planting call* (no documents, structured output): rewrite the correct answer into a wrong-by-error or wrong-by-omission variant. The citation from the answer call is kept as is, so it always points at the correct passage.
   - *Grading call* (cited passage + paraphrase only, structured output): verdict and feedback.
   - *Report call* (session log, no documents).
5. **Models:** `claude-opus-5-5` for the answer, planting and report calls; `claude-sonnet-5-5` for paraphrase grading. Make the model id a setting per job. `claude-sonnet-5-5` for everything halves the cost and is the first thing to evaluate if cost matters.
6. **Expected cost** for a 50-page document, recommended mix: about **$0.06 per round with caching, $0.49 without**; about $2.20 versus $9.90 for a 20-round session (arithmetic in section 7).

## 2. Citations: what location comes back

Citations is GA on the Claude API and supported by all active models [CIT]. It is switched on per document with `citations: {enabled: true}`; it "must be enabled on all or none of the documents within a request" [CIT].

| Document type | How it is chunked | Location returned | Indexing |
|---|---|---|---|
| Plain text (`source.type: "text"`) | Sentences, automatically | `char_location`: `start_char_index`, `end_char_index` | 0-indexed, end exclusive |
| PDF (`application/pdf`) | Sentences, automatically | `page_location`: `start_page_number`, `end_page_number` | 1-indexed, end exclusive |
| Custom content (`source.type: "content"`) | None: "Your provided content blocks are used as-is and no further chunking is done" | `content_block_location`: `start_block_index`, `end_block_index` | 0-indexed, end exclusive |

All rows from [CIT]. Every citation also carries `cited_text`, `document_index` (0-indexed across all document blocks in the request) and `document_title` [CIT].

**What this means for line-level precision**

- **A PDF sent as a PDF gives page numbers only.** There is no paragraph, line or character offset in `page_location` [CIT]. The `cited_text` string is returned, so a line could be recovered by searching for that string in our own extraction, but that depends on the API's text extraction matching ours character for character. **UNVERIFIED**, and fragile; not recommended.
- **Plain text gives character offsets** into the exact string we sent, so offsets map deterministically to our own page/paragraph/line table. Workable, but the chunking is the API's sentence splitter, which we do not control.
- **Custom content gives block indices into the list we sent.** We decide what a block is and keep the table `(document_index, block_index) → (page, paragraph, line range)`. The docs position it for exactly this: "If you need more control over citation granularity ... use custom content documents instead" [CIT]. This is the recommended route.
- **Pointer validity is guaranteed; choice of passage is not.** "citations are guaranteed to contain valid pointers to the provided documents" because the API, not the model, extracts `cited_text` [CIT]. That guarantees the cited block exists and its text is verbatim. It does not guarantee the model cited the best or the complete passage. See caveat C2.

**Other Citations facts**

- Text only: "Image citations are not yet possible", and scanned PDFs with no extractable text "are not citable" [CIT]. Figures, charts and scanned pages cannot be cited by any route.
- `title` and `context` are passed to the model but are never cited from; `context` is the place for metadata [CIT].
- Cost: enabling citations adds "a slight increase in input tokens"; `cited_text` "does not count toward output tokens", nor toward input tokens when passed back in later turns [CIT].
- The response is a list of `text` blocks, some carrying a `citations` array. When streaming, citations arrive as `citations_delta` events [CIT].
- Works with prompt caching, token counting and batch processing [CIT].
- **UNVERIFIED:** any cap on the number of blocks in a custom content document, and the per-block token overhead. A 50-page document is roughly 1,000 sentence blocks or 2,000 line blocks. Measure with the token counting endpoint.
- **UNVERIFIED:** whether custom content blocks may be images as well as text. Only text blocks appear in the docs example read for this ticket.
- Not investigated: `search_result` content blocks, which [CIT] mentions as another citable input.

## 3. PDF support limits

From [PDF] unless stated:

- Request size: 32 MB (lower on some cloud platforms). Pages: 600 per request, or 100 "when the request's context window is under 1M tokens". Both limits cover the whole request.
- Standard PDFs only; no passwords or encryption.
- A PDF can be sent as base64, by URL, or by `file_id` from the Files API.
- Processing: each page is converted to an image, and the extracted text is supplied alongside it. Token cost: "Each page typically uses 1,500–3,000 tokens per page" for text, plus image tokens per page; no PDF surcharge.
- Image tokens are `⌈width/28⌉ × ⌈height/28⌉`, capped at 4,784 per image on Claude 4.7 and later models (1,568 on older ones) [VIS]. The resolution at which PDF pages are rendered is not documented, so image tokens per page are **UNVERIFIED**.
- "Dense PDFs ... can fill the context window before reaching the page limit" and large PDFs can fail before the page limit even through the Files API.
- PDFs can be cached with prompt caching.

With the recommended design these limits matter only if the PDF is also sent natively (for example a fallback for scanned pages, which then cannot be cited). The text-only route is bounded by the context window, 1M tokens on all four current models [MODELS].

## 4. Prompt caching

From [CACHE] unless stated:

- A cache is a prefix match in the order `tools → system → messages`. Mark the end of the shared part with `cache_control: {type: "ephemeral"}`; up to 4 breakpoints. Documents in user turns are cacheable.
- Lifetime: 5 minutes by default, 1 hour with `"ttl": "1h"`. A hit refreshes the timer at no charge. The lifetime runs from the start of the request.
- Price multipliers on base input price: 5-minute write 1.25x, 1-hour write 2x, read 0.1x; read is 0.05x on Claude Opus 5.5 and Claude Sonnet 5.5, and 0.025x on Claude Fable 5.1.
- Minimum cacheable prefix: 512 tokens on all four current models. Shorter prefixes are silently not cached.
- **Toggling citations invalidates the system and message caches** ("Enabling/disabling citations modifies the system prompt"). So does adding or removing images, changing thinking parameters or effort.
- Caches are isolated per workspace on the Claude API.
- Check `usage.cache_read_input_tokens` and `usage.cache_creation_input_tokens` to confirm hits.
- Caches are model-scoped: two models over the same documents write two caches [SKILL]. In the recommended design only the answer call carries the documents, so there is one cache.

**For this product:** put the documents first, breakpoint on the last document block, the question after it. A student reads, judges and paraphrases between questions, so gaps over 5 minutes are normal; use the 1-hour TTL. If a gap exceeds an hour the next question pays a fresh write.

## 5. Structured outputs, and combining them with Citations

- JSON outputs are GA: `output_config: {format: {type: "json_schema", schema: {...}}}`. The older `output_format` parameter is deprecated [SO]. Supported on all four current models [SO].
- Schema limits include no recursive schemas, no numeric or string-length constraints, and `additionalProperties` must be `false` [SO].
- A `refusal` or `max_tokens` stop can yield output that does not match the schema; check `stop_reason` before parsing [SO].
- **They cannot be combined with Citations.** "If you enable citations on any user-provided document ... and also include the `output_config.format` parameter ... the API returns a 400 error" [CIT]; the same is stated in [SO].
- **UNVERIFIED:** whether strict tool use (`strict: true` on a tool) can run in the same request as Citations. The documented 400 names only `output_config.format`. Not needed by the recommended design.
- Forcing a specific tool with `tool_choice` returns a 400 on Claude Opus 5.5 and Claude Sonnet 5.5, so "force a tool call to get JSON" is not an alternative on those models [SKILL].

**Consequence:** the answer call returns free text plus citations, and our code reads the citation blocks directly (they are already structured). Everything that needs a schema (planted variant, verdict, report fields) runs in calls that carry no citation-enabled documents.

## 6. Models

Current lineup, from [MODELS] and [PRICE] (USD per million tokens):

| Model | API id | Input | Output | 5m write | 1h write | Cache read | Context | Docs' positioning |
|---|---|---|---|---|---|---|---|---|
| Claude Fable 5.1 | `claude-fable-5-1` | $10 | $50 | $12.50 | $20 | $0.25 | 1M | Demanding reasoning, long-horizon agentic work |
| Claude Opus 5.5 | `claude-opus-5-5` | $4 | $20 | $5 | $8 | $0.20 | 1M | "start with Claude Opus 5.5 for most workloads" |
| Claude Sonnet 5.5 | `claude-sonnet-5-5` | $2 | $10 | $2.50 | $4 | $0.10 | 1M | Best combination of speed and intelligence |
| Claude Haiku 5.5, prompt ≤ 100K tokens | `claude-haiku-5-5` | $0.10 | $0.50 | $0.125 | $0.20 | $0.01 | 1M | High-volume classification, extraction, routing |
| Claude Haiku 5.5, prompt > 100K tokens | same | $0.50 | $2.50 | $0.625 | $1 | $0.05 | | |

- Haiku 5.5's 100K threshold counts all input tokens, cache reads included, and is applied per request [PRICE]. A 50-page document sits right around it.
- Discrepancy: [SKILL] lists Sonnet 5.5 cache reads at $0.20; [PRICE] and [CACHE] say $0.10 (0.05x). The docs figure is used here.
- Batch API is 50% off [PRICE] but asynchronous, so it does not suit an interactive round.

**Fit per job.** These are judgments from the docs' positioning, not benchmark results; treat as **UNVERIFIED** until tested on real course PDFs.

| Job | Suggested model | Why |
|---|---|---|
| Answer generation with citations | `claude-opus-5-5` | Correctness and the right passage are the product; this is the docs' default starting model. With caching the document cost is small. |
| Planted-answer generation | `claude-opus-5-5` | Must be wrong in a controlled, plausible way and stay consistent with the kept citation. Small call, so the stronger model costs little. |
| Paraphrase grading | `claude-sonnet-5-5` | Short inputs, needs judgment on meaning rather than wording. `claude-haiku-5-5` is worth testing; its prompt here is far below 100K. |
| End-of-session report | `claude-opus-5-5` | One call per session over the session log. |

API behaviour to plan for on these models, from [SKILL] (not re-checked on a docs page):

- Thinking cannot be switched off on Opus 5.5 or (except via `between_tools`) Sonnet 5.5. Thinking tokens are billed as output. Control depth with `output_config.effort`; the default is `medium` on Opus 5.5 and `high` on Sonnet 5.5.
- Safety classifiers can return `stop_reason: "refusal"` with HTTP 200. Check it before reading content.
- No assistant-message prefill; no forced `tool_choice`.
- **UNVERIFIED:** any interaction between thinking and Citations. Not stated in the pages read.

## 7. Cost per round, 50-page document

**Assumptions** (all to be replaced by measured `usage` numbers):

- Document as text-only custom content: 50 pages × 2,250 tokens (midpoint of the docs' 1,500–3,000 per page [PDF]) = **112,500 tokens**. Block overhead ignored (**UNVERIFIED**).
- Answer call: 1,100 tokens of system prompt and question after the cache breakpoint; 1,000 output tokens including thinking.
- Side calls per round, no documents: 0.4 planting calls (1,000 in / 500 out) + 1.5 grading calls (800 in / 300 out) = 1,600 in / 650 out.
- Session: 20 rounds, 1-hour TTL, no gap over an hour, so 1 cache write and 19 reads.

**Answer call, Claude Opus 5.5** ($4 in, $20 out, $8 1h write, $0.20 read):

- No caching: (112,500 + 1,100) × $4/M + 1,000 × $20/M = $0.4544 + $0.0200 = **$0.474**
- Cache hit: 112,500 × $0.20/M + 1,100 × $4/M + 1,000 × $20/M = $0.0225 + $0.0044 + $0.0200 = **$0.047**
- First call, 1h write: 112,500 × $8/M + $0.0044 + $0.0200 = **$0.924** (5m write: $0.587)

**Side calls:** on Opus 5.5, 1,600 × $4/M + 650 × $20/M = $0.019. In the recommended mix (planting on Opus, grading on Sonnet) it is $0.0056 + $0.0069 = $0.013.

**Per round and per session, one model for every call:**

| Model | Round, no cache | Round, cache hit | 20 rounds, no cache | 20 rounds, 1h cache |
|---|---|---|---|---|
| Claude Opus 5.5 | $0.494 | $0.066 | $9.88 | $2.20 |
| Claude Sonnet 5.5 | $0.247 | $0.033 | $4.94 | $1.10 |
| Claude Haiku 5.5 (>100K tier) | $0.062 | $0.011 | $1.23 | $0.33 |

Session formula with caching: `first call with write + 19 × cache-hit call + 20 × side calls`. For Opus 5.5: $0.924 + 19 × $0.047 + 20 × $0.019 = $2.20.

Recommended mix (Opus + Sonnet grading): about $0.060 per cached round, $0.487 uncached; essentially the Opus row.

**Sensitivities**

- Caching cuts the document cost by 95% on Opus 5.5 and Sonnet 5.5 once warm. The 1-hour write costs two uncached reads, so caching pays off from the third question in an hour.
- Sending the PDF natively instead adds image tokens per page. At an assumed 4,000 tokens per page in total (**UNVERIFIED**) the document is about 200,000 tokens and every document-related figure above grows by about 1.8x.
- On Haiku 5.5 a document under 100K tokens would cost a fifth of the row above. Do not design around that edge.
- Add one report call per session: roughly 20,000 in / 2,000 out on Opus 5.5 = $0.08 + $0.04 = $0.12.
- Several documents in one session scale the document term linearly.

## 8. Caveats

- **C1. Block granularity is a design choice the docs do not settle.** Line blocks give the citation the line directly but cut sentences in half, which may hurt what the model chooses to cite. Sentence blocks read naturally and map to a line range. Which cites more reliably is **UNVERIFIED**; prototype both on a real PDF.
- **C2. "Exactly right" has two parts.** The pointer is guaranteed valid by the API. That the cited block is the passage that actually supports the answer is model behaviour, with no documented guarantee. Plan a check: for example a verification pass, or showing the cited text so the student sees what was cited.
- **C3. Page, paragraph and line come from our own PDF text extraction**, not from the API. Multi-column layouts, headers and footers, hyphenation and tables decide whether "line 7" means what the student sees. That belongs to the PDF-extraction ticket.
- **C4. Scanned or image-only PDFs cannot be cited** [CIT]. Either reject them at upload or run OCR locally first.
- **C5. "Not covered" detection rests on the model returning no citations** plus a prompt instruction. The docs do not promise the model always cites when it could, or never answers without citing. **UNVERIFIED**; needs testing.
- **C6. Token counts are estimates.** The current tokenizer produces about 30% more tokens than earlier ones [PRICE]. Use the token counting endpoint on a real document before fixing budgets.
- **C7. Prices and model ids are as published on 2026-10-12** and change with new model releases; keep them in configuration.
