# How the citation stays right when the answer is planted

Type: grilling
Status: resolved
Blocked by: 02, 03

## Question

What is the answer pipeline that guarantees the citation always points to the correct information, even for a planted answer? Decide: how the passage is found, whether the citation is computed by code or by the model, how a planted answer is derived (from the correct answer, by error or by omission), how the system confirms the planted answer is actually wrong, and how documents too long for one request are handled.

Raised by the PDF research: what counts as a paragraph (headings, footnotes, columns), and whether lines are numbered within the paragraph or down the page.

## Answer

Decided with the owner, 2026-10-12.

**What the guarantee is**
- The citation is right when its passages are verbatim text from the stored extraction and a check call has confirmed they support the correct answer. The on-screen highlight is the proof shown to the student.
- A citation is a list of one or more passages. A passage is a run of consecutive lines in one document: document, page, paragraph, lines from-to.

**Positions**
- Text is extracted once at upload and every line is stored with page, paragraph number, line number and box. That one extraction feeds the model, the citation and the highlight.
- Paragraph: every text block on the page counts (headings, footnotes, captions, running headers included), numbered from the top of each page in reading order.
- Lines are numbered down the page, not within the paragraph.

> Amended by [Which stack the first version is built on](07-stack.md): the provider is Ollama, so step 1 returns line numbers as validated JSON instead of using a citation feature, nothing is cached, and documents that do not fit are handled by a search step instead of being refused.

**Pipeline per question**
1. Answer call: the session's full document text, sent as one block per line, cached, with citations on. Free-text answer plus cited line blocks.
2. No citations returned: reply "not covered" and start no round.
3. Support check call: do the cited lines support the answer? On failure retry the answer once; on a second failure tell the student it could not be found reliably and start no round.
4. Code draws planted or not from the probability setting. The model never decides this.
5. If planted: a rewrite call turns the correct answer into a planted one. The model picks error or omission, whichever suits the answer; a one-fact answer cannot be planted by omission. The original citation is kept unchanged.
6. Planted check call: is the planted answer really wrong or incomplete against the passage? If it is still correct, regenerate once; if that also fails, serve the correct answer and log it as correct.

**Rules for a planted answer**
- Plausible, and wrong on a point the cited passage itself settles, so reading the passage is always enough to catch it. Never wrong on something only outside knowledge would reveal.
- The log records planted or correct, and error or omission.

**Long documents**
- The full text is sent on every question. Uploads over a stated size limit are refused with a clear message. No retrieval step in the first version. The limit is fixed in the stack ticket.

**Accepted consequences**
- The served ratio of correct answers drifts slightly above the setting, because a failed planting falls back to the correct answer.
- Lines as the block unit, and the reliability of the support check, are untested. See the prototype ticket "Does the model cite the right lines".
