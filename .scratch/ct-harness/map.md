# CT_Harness map

Label: wayfinder:map

## Destination

A build-ready spec for a single-student, local first version of CT_Harness: stack chosen, the round fully defined, and export, report, editable prompts, settings and the containerized one-click install all specified. Nothing left to decide before a build session starts.

## Notes

- Domain: a self-study tool that plants wrong answers with always-correct citations. Vocabulary is in [CONTEXT.md](../../CONTEXT.md); use it.
- Planning only: tickets resolve decisions, they do not build the app.
- Every UI decision is checked against Nielsen's ten usability heuristics.
- Must run in a container on macOS, Windows and Linux; one-click install preferred.
- Research findings live in `.scratch/ct-harness/research/`.
- Skills: `/grilling` and `/domain-modeling` for grilling tickets, `/prototype` for prototype tickets.

## Decisions so far

- [Round rules and product shape](issues/01-round-rules-and-product-shape.md) — two answer types, four-verdict table, three paraphrase tries, local containerized web app, PDF only, Claude API, editable prompts with fixed mechanics.
- [The exact shape of the Hugging Face chat JSON format](issues/05-hf-chat-format.md) — one-line JSONL per session; `messages` stays plain role/content, metadata in a sibling `rounds` list; constrains turn order (verdict is a user turn, feedback plus paraphrase request is one assistant message).
- [What the Claude API offers for grounded answers](issues/03-claude-grounded-answers.md) — send locally extracted text as custom-content blocks and map cited block indexes to page/paragraph/line ourselves; citations and structured outputs need separate calls; cache the document; about $0.06 per cached round on a 50-page document (estimate).
- [How a containerized app gets a one-click install](issues/04-one-click-container-install.md) — prebuilt multi-arch image plus compose file and a double-click launcher per OS; true one-click is not possible without Docker already installed; key entered on a first-run screen, data in one named volume.
- [How page, paragraph and line are located in a PDF](issues/02-pdf-positions.md) — extract once at upload and store every line with page, paragraph, line and box; that one extraction feeds the model, the citation and the highlight; PDF.js viewer; scanned PDFs refused; paragraph and line numbers are the app's labels, not facts.
- [How the citation stays right when the answer is planted](issues/06-citation-guarantee.md) — correct cited answer first, support check, code draws planted, rewrite keeps the citation, planted check with fallback to correct; citation is a list of line-range passages; lines numbered down the page; full text sent, no retrieval.
- [Whether vision OCR models can supply line positions](issues/13-ocr-models-for-positions.md) — no: neither Qwen Omni nor GLM-OCR gives line boxes, and their text is a reading, not the page's own characters; keep text-layer extraction and keep refusing scanned PDFs in version one.
- [What Ollama offers as the model backend](issues/12-ollama-capabilities.md) — Ollama must run natively on the host for GPU on all three systems (two installs); default context is 4,096 tokens and overflow is cut silently unless `num_ctx` and `shift: false` are sent; Ollama Cloud lacks structured output; no endpoint to browse downloadable models.
- [Which stack the first version is built on](issues/07-stack.md) — Ollama on the host behind a provider module; line numbers as validated JSON; full text or a search step, never silent truncation; pdfminer.six; FastAPI, React with Material UI, SQLite; two installs then double-click.
- [How a paraphrase is judged](issues/08-paraphrase-evaluation.md) — fixed key points per round; the model labels, code decides; own-words check by code; feedback escalates over three tries; skip and dispute are allowed; five round outcomes.
- [What the report measures and says](issues/09-report-contents.md) — code computes the numbers and picks the recommended passages, the model writes only the prose; available after closing; under five rounds no conclusions; disputed rounds listed separately.
- [Does the model cite the right lines](issues/11-cites-the-right-lines.md) — an 8B model passed every step and a 2B model did not; planting needs a name-the-changed-fact prompt; truncation guard proven on Ollama 0.40.2; a page costs 935 to 1,715 tokens; pdfminer.six confirmed; default model DeepSeek V4 Flash (untested).
- [What the round screen looks like](issues/10-round-screen.md) — document on the left with the cited passage highlighted, a one-step-at-a-time panel on the right (Ask, Judge, Read and write, Done); passage shown before the verdict; mock linked from the ticket.
- [How the search step picks paragraphs](issues/14-search-step.md) — keyword plus meaning-based matching over paragraphs, with an embedding model bundled in the container; indexes built at upload; fill 70% of the reading length; one retry, then "couldn't find this in the parts I searched".
- [What is recorded for each round](issues/15-round-record.md) — one record per session feeds export, report and reopening; settings fixed at start, model and reading length stamped per round; nine outcomes; export mapping to alternating messages plus a `rounds` list; no personal data.
- [What the settings and prompt-editor screens contain](issues/16-settings-screens.md) — four sections with an Advanced fold; 0 to 100% slider; the student's prompt only reaches the correct-answer call; frozen settings apply to new sessions; two-step first run.
- [What the home screen and the rest of the round screen do](issues/17-screens-outside-the-round.md) — session list and new-session flow; sessions resumable until a final Close; read-only replay; verdict is select then Confirm; keyboard shortcuts; Help page; viewer switches documents and pages freely, no text search.
- [How failures are shown](issues/18-failure-states.md) — what happened, why, what to do, one button; hard block on an old Ollama; typed text is never lost; a failure before the answer creates no round; failures go to a local log, not the record.
- [Assemble the spec](issues/19-assemble-the-spec.md) — the destination: [spec.md](spec.md).

## Not yet specified

Nothing. Every remaining question is a ticket.

## Out of scope

- Accounts, hosting, class pilots and any multi-user use.
- Research-instrument analytics beyond logging the raw events.
- Upload formats other than PDF.
- Providers other than Ollama (the module boundary is built, the providers are not).
- Scanned PDFs and OCR.
- Students highlighting passages themselves.
- Building the app.
