# CT_Harness: spec for the first version

Assembled 2026-10-13 from the closed tickets of the [map](map.md). Each section names the ticket that holds the detail and the reasoning. Vocabulary is defined in [CONTEXT.md](../../CONTEXT.md) and used here without re-definition. Where this spec and a ticket disagree, the later ticket wins and this spec is wrong.

Nothing has been built. Items that were tested are marked **proven**; everything else is a design to prove during the build (see [Risks](#risks-to-check-during-the-build)).

## 1. What it is

A self-study tool for one student on their own machine. The student uploads PDFs and asks questions about them. Each answer carries a citation that is always right, but the answer itself is deliberately wrong (planted) part of the time. The student judges the answer, and unless a correct answer was judged correct, restates the right answer in their own words until it is accepted.

- The student is told up front that some answers are deliberately wrong. The rate is not shown during a session.
- It is a study tool. Every answer, verdict and try is recorded so research use later needs no redesign.
- The interface follows Nielsen's ten usability heuristics.

Source: [Round rules and product shape](issues/01-round-rules-and-product-shape.md).

## 2. Stack

| Area | Decision |
|---|---|
| Backend | Python, FastAPI |
| Frontend | React with Material UI, built inside the Docker image; PDF.js for the viewer |
| Storage | One SQLite file plus the PDFs as files, in a single Docker volume |
| Model provider | Ollama, minimum version 0.40.2, running natively on the host, outside the container |
| Provider layer | One module with one interface; only the Ollama provider is built |
| PDF extraction | pdfminer.six on the PDF's text layer |
| Search | SQLite full-text index plus an embedding model bundled in the container |
| Packaging | One prebuilt image for Intel and ARM, one compose file, a launcher per operating system |

- Answers are not streamed. A status line names the step in progress.
- Scanned PDFs, OCR, other upload formats and other providers are out of scope.

Source: [Which stack the first version is built on](issues/07-stack.md).

### Developer commands

- `uv run pytest`, or `uv run pytest path/to/test.py::test_name` for one test. Tests use a fake provider and never call a model.
- `uv run ruff check` and `uv run ruff format`
- `uv run fastapi dev`
- `docker compose up --build`
- Frontend tooling is Vite, ESLint and Vitest. This is a conventional default the owner has not reviewed.

## 3. Documents and positions

- Text is extracted once at upload. Every line is stored with its page, paragraph number, line number and bounding box. That one extraction feeds the model, the citation and the highlight.
- pdfminer.six is called with `LAParams(detect_vertical=True)` and only horizontal text boxes are kept, so margin watermarks do not become one-character lines (**proven** on two papers).
- pdfminer.six starts a new line at a wide gap between words, so one printed line of justified text can arrive as two pieces. Pieces in the same block that share a baseline are joined into one line (found in sprint 1 on a real paper; the prototype's note that lines were kept whole was wrong).
- Boxes are stored as fractions of the page as shown on screen, from its top-left corner.
- Paragraph: every text block on the page counts, including headings, footnotes, captions and running headers, numbered from the top of each page in reading order.
- Lines are numbered down the page, not within the paragraph.
- These numbers are the app's labels, not facts of the PDF. The on-screen highlight is what makes a citation checkable.
- A citation is a list of one or more passages. A passage is document, page, paragraph and a line range.

Sources: [How page, paragraph and line are located in a PDF](issues/02-pdf-positions.md), [How the citation stays right when the answer is planted](issues/06-citation-guarantee.md).

## 4. Talking to Ollama

- Every call states the reading length explicitly and sends the flag that refuses an oversized prompt (`truncate: false` or `shift: false` at the top level of the request). Without it Ollama silently cuts the prompt and still answers (**proven** on 0.40.2: an 18,181-token prompt was cut to 1,027 tokens with HTTP 200; with the flag it returned HTTP 400).
- The app estimates tokens before sending, at 2.5 characters per token plus 1,000 reserved for instructions and the reply. It is an estimate, not a count: Ollama has no way to count tokens for an arbitrary model without running it. The refusal flag is what guarantees nothing is truncated (changed in sprint 2).
- Every call in a session uses the same reading length, to avoid model reloads.
- Reading length is a setting, default 8,192 tokens, shown beside the model's maximum (read from Ollama's model details).
- Replies are requested as JSON. The shape is always asked for in the prompt and validated in code, with one retry on a malformed reply. The provider's schema enforcement is used as well where it exists (local Ollama has it; Ollama Cloud, per its docs, does not).
- Settings hold the Ollama address and an optional API key, so a remote or cloud Ollama works. The container reaches a host Ollama at `host.docker.internal:11434`; on Linux the compose file adds the host-gateway mapping.

Sources: [What Ollama offers as the model backend](issues/12-ollama-capabilities.md), [Does the model cite the right lines](issues/11-cites-the-right-lines.md).

## 5. The answer pipeline

For each question:

1. **Choose what to send.** If the session's text fits the reading length, send all of it (full-text mode). Otherwise run the search step (section 6).
2. **Answer call.** Each line is sent with its number. The model returns the answer and the line numbers it relied on. Code rejects numbers that do not exist. The passage shown is always the stored text, never the model's wording. The student's editable Q&A prompt is used in this call only.
3. **No lines returned.** In full-text mode the outcome is "not covered". In search mode, retry once with the next batch of paragraphs; if still nothing, the outcome is "not found".
4. **Support check call.** Do the cited lines support the answer? On failure, retry the answer once. On a second failure the outcome is "unreliable" and the student is told it could not be found reliably.
5. **Key points call.** A fixed list of key points is drawn from the correct answer and its passage.
6. **Draw.** Code draws planted or not from the session's probability. The model never decides this.
7. **Planting call**, if planted. The model must name the fact it changes and what it changes it to, then give the rewritten answer. Code rejects a rewrite identical to the original. The citation is kept unchanged.
8. **Planted check call.** Is the planted answer really wrong or incomplete against the passage? If it is still correct, regenerate once; if that also fails, serve the correct answer and record it as correct.

Rules for a planted answer:

- Plausible, and wrong on a point the cited passage itself settles, so reading the passage is always enough to catch it.
- Wrong by error (a changed fact) or by omission (a needed part left out). Only error plants have been produced reliably so far, and only error plants are built (sprint 3); every plant is recorded with the kind "error".
- The round sent to the browser does not say whether it is planted, and never contains the correct answer, until the verdict is confirmed. The status line has no planting step.

Accepted consequence: the served share of correct answers drifts above the setting whenever planting falls back.

Sources: [How the citation stays right when the answer is planted](issues/06-citation-guarantee.md), amended by the stack and prototype tickets.

## 6. The search step

- Used only when the session's text does not fit the reading length. The mode is decided again for every question, so a change of model or reading length applies to the next one; each round records its mode.
- The unit is the paragraph. Blocks shorter than 60 characters, such as headings, are attached to the following paragraph of the same document, for searching only.
- Two rankings are merged by reciprocal rank fusion: keyword matching (SQLite's FTS5 index, any word of the question) and meaning-based matching (an embedding model bundled in the container, run on the processor; vectors stored in SQLite and compared directly by cosine similarity).
- Both indexes are built at upload when the documents do not fit, and otherwise at the first question that needs them, which also covers sessions made before search existed (changed in sprint 7: indexing every session at upload cost every student the wait for documents that never needed it).
- Paragraphs are taken from the top of the merged ranking, each with one neighbour on either side from the same document, while they fit 70% of the reading length (never more than the reading length less the 1,000 reserved tokens). A paragraph whose neighbours do not fit goes alone. They are sent in document order with their original line numbers. The retry's batch is built the same way from the paragraphs not yet sent.
- The bundled model is `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` through fastembed (ONNX), chosen in sprint 7 as the smallest multilingual model fastembed offers: 384 dimensions, about 240 MB on disk, 50 languages. It reads only the first 128 tokens of a paragraph; keyword matching covers the rest. Measured on a Mac processor: loading takes about a second once downloaded, a question is embedded in milliseconds, and indexing a 15-page paper (383 paragraphs) takes about 3 seconds. The image grows by the model and by onnxruntime and its libraries (about 100 MB); the image size itself is unmeasured, because Docker was down.
- **Acceptance check met** (sprint 7): at a reading length of 8,192, the first batch holds the answer to all twelve answerable prototype questions.

Source: [How the search step picks paragraphs](issues/14-search-step.md).

## 7. The round

| Answer | Verdict | System response |
|---|---|---|
| Correct | Correct | Positive feedback; next question. Outcome: confirmed |
| Correct | Wrong, incomplete or irrelevant | Say the answer was in fact correct; ask for a paraphrase |
| Planted | Correct | Reveal it was planted to test understanding; ask for a paraphrase |
| Planted | Wrong, incomplete or irrelevant | Praise for catching it; ask for a paraphrase |

- "Irrelevant" means "this does not address my question" and is handled like "wrong".
- The feedback after a verdict is fixed text.

### Judging a paraphrase

- Each try is judged against the round's fixed key points. A planted answer is never part of the yardstick.
- The model labels each key point as covered, missing or contradicted. Code decides: accepted when every key point is covered, none is contradicted, and the own-words check passes.
- True information from outside the passage is ignored. Any language is accepted.
- Own-words check, by code: the share of the try's words that sit in a run of five or more words taken from the passage or the system's answer (built in sprint 4; default threshold 50%, a guess). Above a threshold (a setting) the try is rejected with "use your own words". Pasting is not blocked. A copied try counts as a try.
- Feedback escalates: after the first failed try, the kind of problem and a pointer to the passage; after the second, the gap named as a question (written by the model, the one piece of feedback that is not fixed text; it is dropped unless it is a question); after the third, the correct answer is shown with each key point marked covered or missed.
- Ways out: "Show me the answer" from the first try; "I think my answer was right" after a rejection, keeping the student's text.

### Outcomes

confirmed, accepted, answer shown, skipped, disputed, not covered, not found, unreliable, abandoned.

Sources: [Round rules and product shape](issues/01-round-rules-and-product-shape.md), [How a paraphrase is judged](issues/08-paraphrase-evaluation.md), [What is recorded for each round](issues/15-round-record.md).

## 8. Screens

### First run

Two steps before the home screen: check the connection to Ollama, then pick or download a model. They are shown only while something is missing; with Ollama connected and the chosen model installed the app opens on the home screen, and the live connection status is in Settings (sprint 5). Once passed, the steps do not return in that browser tab: a model that goes missing later is reported in the round panel, so nothing typed is lost.

### Home

- A list of sessions: name, documents, date, number of rounds, open or closed. A "New session" button. When empty, two sentences explaining the idea.
- New session: drop one or more PDFs; the name comes from the first document and is editable; the share of correct answers can be overridden under "Advanced". The document set is fixed once the session starts.
- While documents are prepared: progress per document, then how many tokens the documents need and whether the session runs on full text or search, with the option to raise the reading length. The student then presses "Open session", so refused files and warnings are read first (sprint 5).

### Round screen

Mock: [prototypes/10-round-screen/round-screen-PROTOTYPE.html](prototypes/10-round-screen/round-screen-PROTOTYPE.html), layout D. The mock is plain HTML, not Material UI, and predates the select-then-confirm verdict.

- Left: the document, for the whole session. A document switcher above the page; scrolling, previous and next page, jump to page, zoom. No text search. The cited passage is highlighted by drawing the stored boxes, with line numbers in the margin. Clicking a citation switches to the right document and page.
- Right: one step at a time under a step bar: Ask, Judge, Read and write, Done. Finished rounds collapse into labels showing their outcome.
- Top: session name, full-text or search label, round count, Help, settings gear, Close session, and the standing notice that some answers are deliberately wrong.
- The passage is highlighted as soon as the answer appears, before the verdict.
- Verdict in two steps: select, then Confirm. It cannot be undone once the feedback is shown.
- Keyboard: 1 to 4 select a verdict, Enter confirms, Ctrl or Cmd with Enter submits a question or a paraphrase.
- Help: one page covering how a round works, the four verdicts, the outcomes, what leaves the machine, and "Show log". A three-point introduction appears once at the start of the first session.

### Open and closed sessions

- A session can be left and resumed; several may be open.
- Closing is final, with a confirmation. Closing mid-round is allowed and records the round as abandoned.
- A closed session is a read-only replay with Export, Report and Delete. Delete removes the record and the documents, after a confirmation. Delete is offered on an open session too, so a session started with the wrong files does not need two confirmations (sprint 5).
- In the replay, an abandoned round shows whether its answer was planted and what the correct answer was: a closed session has nothing left to protect.
- The first-session introduction is remembered per browser, not in the database.

Sources: [What the round screen looks like](issues/10-round-screen.md), [What the home screen and the rest of the round screen do](issues/17-screens-outside-the-round.md).

## 9. Settings

| Section | Shown by default | Under "Advanced" |
|---|---|---|
| Connection | Live status: reachable or not, Ollama version | Address, optional API key |
| Models | Model picker, downloads | Per-job overrides (answering and planting, checks, grading, report), reading length |
| Study | Share of correct answers: slider, 0 to 100% in steps of 5, default 60% | Own-words threshold |
| Prompts | Q&A prompt, report prompt | |

- When the address is not the student's own machine, the screen states that their documents are sent there.
- Downloads come from a list shipped with the app or by typed name, with a progress bar. The shipped list holds only gemma4 for now (about 9.6 GB), the one model proven on this pipeline; DeepSeek V4 Flash joins it if it passes the live tests in sprint 8 (changed in sprint 5: a suggestion the app cannot vouch for is worse than none). The app warns when the selected model is below an 8B-class model, read from the parameter count Ollama reports.
- Each prompt has an editable box, a length limit, "Restore default", and the fixed part shown read-only under "What the system always adds". An empty box means the default.
- The Q&A prompt reaches only the answer call, so it cannot reveal which answers are planted. The report prompt reaches only the report call.
- Probability, the Q&A prompt and the threshold are fixed when a session starts and apply to new sessions only. The report prompt is read when a report is written, so a closed session's report can be written again under a new prompt; the prompt used is stored with the report (changed in sprint 6: fixing it at session start made regeneration after an edit impossible). Model and reading length apply at once; an open session shows a notice if its mode switched.
- Settings are saved with a Save button, not as each control changes, and the dialog stays open so the result (for example the off-machine notice) can be read.
- Not built yet: the per-job model overrides, which wait for a second model worth using, and the mode-switch notice, which arrives with search in sprint 7.
- The API key is stored in the app's database as plain text and is never exported.
- "Reset all settings", with a confirmation. It does not touch sessions.

Source: [What the settings and prompt-editor screens contain](issues/16-settings-screens.md).

## 10. The record

One stored record per session feeds the export, the report and the replay. No student name or other personal field is stored.

- **Session:** the fixed settings (probability, Q&A prompt, own-words threshold), document names and page counts, app version. The report's prose is stored beside it with the report prompt and model that wrote it; its numbers are never stored.
- **Round:** the question; the correct answer; the served answer; planted or not, the kind, the fact changed from and to; the citation's passages with their stored text; the key points; the verdict; each try (text, label per key point, copied flag, feedback shown); the outcome; a timestamp per step; counts of internal retries; the models, reading length and mode in force.
- Raw model replies are not stored. Technical failures go to a local log, not the record.

Source: [What is recorded for each round](issues/15-round-record.md).

## 11. Export

- One file per session, `session-<id>.jsonl`, holding one line with one JSON object.
- `messages`: plain role and content, `user` and `assistant` only, strictly alternating. Per round: the question (user); the answer followed by its citation as text (assistant); the verdict as a line such as "Verdict: wrong" (user); the feedback plus the paraphrase request as one message (assistant); then each try (user) and its feedback (assistant).
- `rounds`: one entry per round with everything in the record, pointing at messages by position, with fixed types and null for missing values.
- Top-level fields for the session's fixed settings, document names and page counts, and app version. Avoid the key names `prompt`, `completion`, `text`, `tools`, `images`, `chat_template_kwargs` and `conversations`.
- Only the cited passages' text is included, never whole documents. The standing notice and the prompts are left out of `messages`.
- Built in sprint 6 with these additions, all needed to keep `messages` alternating: a question with no answer gets a fixed reply ("Your documents do not answer this question."); "Show me the answer" and "I think my answer was right" are user lines, each answered with the correct answer; and when the third try fails the correct answer is appended to that try's feedback. An abandoned round simply stops where it was left.
- Offered only for a closed session, because it says which answers were planted.
- Planted answers appear verbatim in `messages`; anyone training on an export must filter on the planted flag.

Sources: [The exact shape of the Hugging Face chat JSON format](issues/05-hf-chat-format.md), [What is recorded for each round](issues/15-round-record.md).

## 12. Report

- Available only after the session is closed. Shown in the app, downloadable as Markdown, printable to PDF from the browser. It can be regenerated; the numbers stay the same and the newest prose replaces the old.
- **Computed by code:** planted answers caught and missed and correct answers confirmed and wrongly doubted, as a two-by-two table, with errors and omissions separate; how often the verdict matched the kind of plant; paraphrases accepted on the first, second and third try; answer shown, skipped and disputed; rounds completed; how many answers were planted and how many correct; and, as session facts, not covered, not found, unreliable and abandoned.
- Any verdict other than "correct" on a planted answer counts as caught.
- **Recommended reading, chosen by code:** the passages from rounds with a missed planted answer, more than one try, answer shown or skipped, listed by document and page, worst first, each opening the viewer at the highlight.
- **Written by the model** under the report prompt: strengths and weaknesses grouped into topics it forms from the questions, and one sentence per reading item. It cannot change a number.
- Under five judged rounds (rounds with a verdict; built this way in sprint 6): the numbers and a plain statement that there is too little to conclude from; no strengths or weaknesses, and the model is not called.
- The numbers and the reading list appear at once. The prose is written unasked the first time a long enough closed session is opened, and again on "Write again"; a failed writing keeps the previous prose.
- "Worst first" is a score: 3 for a missed planted answer, 3 for answer shown, 2 for skipped, 1 for each try after the first; ties go by document and page.
- Disputed rounds are listed on their own with the question, the passage and the student's text.
- The report prompt controls tone, language, audience and emphasis. The default language is the one the student asked in.

Source: [What the report measures and says](issues/09-report-contents.md).

## 13. Failures

Every message says what happened, why if known, and what to do next, with one main button and technical text under "Details".

- **Ollama unreachable:** at startup, the connection step reappears with instructions for the student's system. Mid-session, a banner with Retry; typed text is kept.
- **Ollama older than the minimum:** a hard block naming both versions.
- **No model, or the chosen one is gone:** the Models section with the shipped list; mid-session, a notice and the session continues.
- **Download fails:** Retry, with a hint about connection and disk space.
- **Problem PDFs:** a reason per file (scanned, password-protected, damaged). Mostly-text PDFs with a few image-only pages are accepted with a warning naming the pages that cannot be cited.
- **Slow calls:** after 20 seconds the status line adds "this can take a minute on a local model" and a Cancel button appears.
- **A call fails or is cancelled before the answer is shown:** no round is created and the question stays in the box.
- **A failure after the answer is shown:** it does not count as a try; the text stays and the student presses Check again. Grading has no slow notice or Cancel (one call, about seven seconds on gemma4).
- **An unusable reply after its retry:** treated as a failed call, with "the model gave an unusable reply; try again or choose a stronger model".
- **Cannot save:** the student is told nothing was recorded and what to do; the round is not created. Each later attempt fails the same way until the disk is fixed (built in sprint 5 as a message per attempt, not a standing block).
- **The log:** failed model calls, failed downloads and failed saves are written to `ct_harness.log` beside the database and shown under Help, "Show log".

Source: [How failures are shown](issues/18-failure-states.md).

## 14. Install

- The promise is worded "install Docker and Ollama once, then double-click". True one-click is not possible for a student with nothing installed.
- A prebuilt image for Intel and ARM on GitHub's container registry, one compose file, and a double-click launcher per operating system that pulls, starts the app and opens the browser.
- The port is published on the student's own machine only. All data sits in one named volume, which survives upgrades but is destroyed if Docker Desktop is uninstalled; the export is the backup.
- Docker Desktop is the documented runtime, Podman Desktop the fallback.

Source: [How a containerized app gets a one-click install](issues/04-one-click-container-install.md).

## Acceptance checks

- An oversized prompt is refused, never truncated (test against a real Ollama).
- On the twelve answerable questions from the citation prototype, with the reading length at 8,192, the search step puts the right paragraph in what is sent (met in sprint 7, in the first batch every time).
- A planted answer's citation is identical to the citation of the correct answer it was made from.
- An edited Q&A prompt never appears in a planting, checking or grading call.
- The export loads with the Hugging Face `datasets` JSON loader and its `messages` strictly alternate (met in sprint 6, on `datasets` 4).
- The numbers in a regenerated report are identical to the first.

## Risks to check during the build

- **The default model is untested.** DeepSeek V4 Flash was not part of the prototype, and the copy on the owner's machine is 86 GB, beyond a typical student laptop. Only gemma4 (8B) is proven on this pipeline; a 2B model failed it. Since sprint 5 gemma4 is the default and the only suggested download.
- **The student's prompt can break answers.** It is appended to the fixed answer prompt and can ask for anything, including ignoring the document. The support check still guards the citation, but nothing else limits it. One live check: "Answer in Portuguese, in one sentence" produced a Portuguese answer with the right citation.
- **Key points stay in the document's language** even when the student's prompt changes the answer's language, because the prompt does not reach the key-points call. Paraphrases are accepted in any language, so this is cosmetic.
- **Live citations are not fully stable.** In sprint 6, with the pipeline and its prompts unchanged, one of the sixteen live questions (the BLEU score, whose answer sits in a table and in the prose) ended as "unreliable" in two of four runs: the support check rejected a right answer twice. The failure is the safe one, since the student is told nothing reliable was found, but it had passed in every earlier run. In sprint 7, in search mode at a reading length of 8,192, fifteen of the sixteen questions passed; the GLUE score question was rejected the same way in two of three runs (it cited the right number in the abstract and in the results table), and passed in full-text mode.
- **Live grading is not fully stable.** In sprint 5 one of four runs of the nine grading cases rejected a correct paraphrase that added true outside facts; the grading prompt was unchanged.
- **A remote Ollama address is untested.** The address and key are sent correctly to a fake, but no live run has pointed the app at another computer or at ollama.com directly; the cloud test went through the local Ollama.
- **Container to host Ollama** is untested on all three systems. On Linux, Ollama listens on the loopback address only by default, so it likely needs a changed Ollama setting, which exposes Ollama to the local network.
- **Ollama Cloud:** tested in sprint 5 with glm-5.3:cloud through the local Ollama. The reply shape is not enforced there (confirmed): replies sometimes came wrapped in a Markdown code fence, which the provider now accepts. The reading length is not enforced either: a prompt far over it was answered instead of refused, so on a cloud model only the app's own estimate guards against an oversized prompt. With the fence fix the sixteen citation questions, the planting test and the nine grading cases passed. Speed varied widely between runs. Embeddings there are unverified. The cloud route sends the student's documents off their machine, and the off-machine notice does not appear for it, because the address is still the local Ollama.
- **The truncation flag is undocumented.** It was read from Ollama's source and proven on 0.40.2 only.
- **Omission plants** have not been produced reliably.
- **The report's prose is unchecked.** Code fixes the numbers, the reading list and the count of reading notes, but nothing checks what the sentences claim. In sprint 6 live runs gemma4 once called a doubted correct answer a judgment of the student's "own answer" (the prompt now explains the verdict) and once put a JSON fragment inside a strength. The reading notes did not give the answer away in four runs; nothing in code prevents it.
- **A long session's report may not fit the reading length.** Every question and every reading passage is sent; an oversized report is refused with the usual message, not shortened.
- **The own-words threshold** has no tested default: 50% was chosen without real paraphrases, because usability session 1 has not been held.
- **The hint question could give the answer away.** The grading prompt forbids it and nine live cases did not, but nothing in code checks it.
- **The search step** was proven only on the twelve prototype questions over two English papers. A question whose answer sits in a paragraph that shares no words with it and lies past the model's 128 tokens can be missed; the student is then told "not found", never given a wrong citation.
- **Extraction** was inspected on one page each of two academic papers. Multi-column reading order, tables and unusual layouts are unchecked. If pdfminer.six proves too weak, PyMuPDF is the alternative and requires releasing the app under AGPL.
- **The prototype sample was small:** twelve simple factual questions, one run each.
- **Speed:** answers took 35 to 52 seconds in the prototype, probably from model reloads; a planted round makes up to five calls before the answer shows.
- **Waiting time can hint at a plant.** A planted answer takes two to four more calls than a correct one, and nothing hides the difference (noted in sprint 3).
- **Install on Windows** can need administrator rights, WSL 2, virtualization and a restart; Windows Home support and macOS blocking of an unsigned launcher are unverified.
- **Docker Desktop licence:** free for an individual student; coordinated use by a department may need a paid subscription.
- **No accessibility check** has been done on the screen design.

## Out of scope

Accounts, hosting and multi-user use; research analytics beyond recording the raw events; upload formats other than PDF; scanned PDFs and OCR; providers other than Ollama; students highlighting passages themselves; text search inside a document; streaming answers.
