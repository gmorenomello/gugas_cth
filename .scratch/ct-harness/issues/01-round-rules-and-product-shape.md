# Round rules and product shape

Type: grilling
Status: resolved

## Question

What is this effort finding its way to, and what are the rules of a round and the shape of the product around it?

## Answer

Decided with the owner while charting, 2026-10-12.

**Purpose and scope**
- A study tool for learning. Every answer, verdict and paraphrase is logged from day one so later research use needs no redesign.
- First version: one student on their own machine. A local web app in the browser, shipped as a container so it runs on all platforms, with a one-click install preferred.
- The student is told up front that some answers are deliberately wrong. The rate is not shown in the session.
- The UI follows Nielsen's ten usability heuristics.

**The round**
- Two answer types: correct and planted. A planted answer is wrong by error or by omission. "Incomplete" is a verdict only.
- The probability of a correct answer is a setting (default 60%), applied as an independent chance per answer, overridable when a session starts.
- The citation always points to the correct information.
- A question the documents cannot answer gets a plain "not covered" reply and starts no round. Nothing is planted without a real passage to cite.

| Answer | Verdict | System response |
|---|---|---|
| Correct | Correct | Positive feedback, prompt for the next question |
| Correct | Wrong, incomplete or irrelevant | Say the answer was in fact correct; ask for a paraphrase from the cited passage |
| Planted | Correct | Reveal it was planted to test understanding; ask for a paraphrase from the cited passage |
| Planted | Wrong, incomplete or irrelevant | Praise for catching it; ask for a paraphrase from the cited passage |

- "Irrelevant" means "this does not address my question" and is handled exactly like "wrong".
- A paraphrase is evaluated on its own merit. After three failed tries the system shows a model answer and moves on.

**Around the round**
- Model: ~~the Claude API~~ superseded: Ollama is the first provider, see [Which stack the first version is built on](07-stack.md).
- Uploads: PDF only.
- Prompts: the Q&A prompt and the report prompt each have a default and a settings screen to edit them, with "restore default". The student edits tone and instructions; the planting and citation mechanics are fixed and not editable.
- Export: Hugging Face chat-format JSON, carrying planted flag, verdict and citation as extra data.
- Report: evaluates the student's performance, strengths and weaknesses, and recommends sections to read.
- A closed session is saved locally and read-only. Export and report can be produced at any time afterwards.
