# What is recorded for each round

Type: grilling
Status: resolved

## Question

What exactly is stored for a session and for each round, so that the export, the report and a read-only reopened session all read from the same record? Decide the fields (question, correct answer, served answer, planted flag and kind, citation passages, key points, verdict, each try with its labels and feedback, outcome, timestamps, the models, prompts and probability in force, full-text or search mode), what is stored for questions that were not covered or could not be answered reliably, and how the record maps onto the export shape decided in [The exact shape of the Hugging Face chat JSON format](05-hf-chat-format.md).

## Answer

Decided with the owner, 2026-10-13.

**One record**
- One stored record per session: the session, its rounds, and each round's tries. The export, the report and a reopened read-only session are all produced from it. Nothing is stored twice.
- No student name or other personal field is stored.
- A student can delete a session, which removes its record and its documents, after a confirmation.

**Session**
- Fixed at session start and stored: the probability, both prompts, the own-words threshold, the document names and page counts, the app version.
- May change mid-session, so stamped on every round: the model (per job), the reading length, full-text or search mode.

**Round**
- The question, the correct answer, the served answer.
- Planted or not, the kind (error or omission), the fact changed from and to.
- The citation's passages (document, page, paragraph, line range) with their stored text.
- The key points.
- The verdict.
- Each try: the text, the label per key point, whether it was flagged as copied, the feedback shown.
- The outcome.
- A timestamp for each step.
- Counts of internal retries (answer, support check, planting). Raw model replies are not stored.

**Outcomes** (extends the five from [How a paraphrase is judged](08-paraphrase-evaluation.md))
- confirmed, accepted, answer shown, skipped, disputed
- not covered: the documents do not answer the question
- not found: search mode found nothing after its retry
- unreliable: the support check failed twice
- abandoned: the session was closed mid-round (allowed, after a confirmation)
- The last four are counted in the report under session facts, not as performance.

**Export mapping** (shape from [The exact shape of the Hugging Face chat JSON format](05-hf-chat-format.md))
- `messages`, strictly alternating, per round: the question (user); the answer followed by its citation as text (assistant); the verdict as a short line such as "Verdict: wrong" (user); the feedback plus the paraphrase request as one message (assistant); then each try (user) and its feedback (assistant).
- `rounds`: one entry per round carrying everything listed under Round, pointing at messages by position, with fixed types and null for missing values.
- Top-level fields: the session's fixed settings, document names and page counts, app version.
- Left out of `messages`: the standing "some answers are wrong" notice and the prompts.
- Document text: only the cited passages, never the whole documents.
