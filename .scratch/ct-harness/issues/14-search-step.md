# How the search step picks paragraphs

Type: grilling
Status: resolved
Blocked by: 11

## Question

When a session's text does not fit the model's reading length, how are the paragraphs to send chosen? Decide: the unit that is indexed (paragraph or a window of lines), the embedding model and whether keyword matching is combined with it, how many paragraphs and how many neighbours are sent, how the false "not covered" risk is reduced and how it is worded to the student, and when the index is built.

## Answer

Decided with the owner, 2026-10-13. None of this was prototyped; it is a design to prove during the build.

**What is searched**
- The paragraph, as the extractor found it. Very short blocks such as headings are attached to the paragraph that follows, for searching only; their own numbers do not change.

**How paragraphs are matched**
- Keyword matching and meaning-based matching, with their rankings merged.
- Keyword: the full-text index built into SQLite.
- Meaning: an embedding model bundled inside the app container, run on the processor. It is the only embedding path: Ollama embeddings are not used, there is no embedding setting and no download prompt. This amends [Which stack the first version is built on](07-stack.md), which had a separate Ollama embedding model downloaded on first need.
- Vectors are stored in the same SQLite file and compared directly. No vector database.
- The bundled model must be small and multilingual; the exact model is chosen during the build. Its effect on image size and indexing time is unmeasured.

**When**
- Both indexes are built at upload, for every session.
- Full-text or search mode is decided per session by comparing the documents' token count with the reading length, and recomputed when the model or reading length changes.

**How much is sent**
- Paragraphs are taken from the top of the ranking, each with one neighbour on either side, until about 70% of the reading length is used. They are sent in document order with their original line numbers, so citations work as in full-text mode.

**A possible miss**
- In search mode an empty citation triggers one retry with the next batch of ranked paragraphs.
- If that also finds nothing, the reply is "I couldn't find this in the parts I searched", with a suggestion to rephrase or raise the reading length. It is recorded separately from a true "not covered".

**Acceptance check for the spec**
- On the twelve answerable questions from [Does the model cite the right lines](11-cites-the-right-lines.md), with the reading length at 8,192, the search step must put the right paragraph in what is sent.
