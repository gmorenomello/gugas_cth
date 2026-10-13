# CT_Harness

A self-study tool where a student questions their own documents and must judge answers that are sometimes deliberately wrong, then restate the correct answer in their own words.

## Language

**Session**:
One student's work on one set of documents, from uploading them to closing the chat for that set.
_Avoid_: Chat, conversation, notebook

**Round**:
One question and everything that follows from it, ending in an outcome.
_Avoid_: Turn, exchange

**Answer**:
The system's reply to a question, either correct or planted.
_Avoid_: Response, reply

**Planted answer**:
An answer made wrong on purpose to test the student.
_Avoid_: Wrong answer, false answer, hallucination

**Citation**:
The list of one or more passages attached to an answer, always pointing to the correct information.
_Avoid_: Reference, source link

**Passage**:
A run of consecutive lines in one document, identified by document, page, paragraph and line range.
_Avoid_: Excerpt, chunk, snippet

**Verdict**:
The student's judgment of an answer: correct, wrong, incomplete or irrelevant.
_Avoid_: Rating, feedback, evaluation

**Paraphrase**:
The student's own-words answer, written after reading the cited passage.
_Avoid_: Rewrite, student answer

**Key point**:
One fact a paraphrase must state to be accepted, fixed for the round when the answer is produced.
_Avoid_: Criterion, rubric item

**Try**:
One submitted paraphrase.
_Avoid_: Attempt, submission

**Outcome**:
How a round ended: confirmed, accepted, answer shown, skipped, disputed, not covered, not found, unreliable or abandoned.
_Avoid_: Result, status, score

**Report**:
An end-of-session evaluation of the student's performance, with strengths, weaknesses and recommended sections to read.
_Avoid_: Summary, assessment

**Export**:
The session's conversation saved as a Hugging Face chat-format JSON file.
_Avoid_: Download, transcript
