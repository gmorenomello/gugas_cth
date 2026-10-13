# What the round screen looks like

Type: prototype
Status: resolved

## Question

How should the main screen behave during a round: question box, answer, citation, the source passage view, the four verdict buttons, the paraphrase box and its feedback? Make a rough clickable mock with canned data and check it against Nielsen's ten heuristics.

## Answer

Prototyped and decided with the owner, 2026-10-13. Mock: [../prototypes/10-round-screen/round-screen-PROTOTYPE.html](../prototypes/10-round-screen/round-screen-PROTOTYPE.html) (open in a browser; layout D is the chosen one, A to C are the rejected alternatives). The mock is plain HTML with canned data, not Material UI.

**Layout (variant D, "Document with steps")**
- The document stays on the left for the whole session. The cited passage is highlighted on the page, with line numbers in the margin, and the citation text scrolls to it.
- A panel on the right shows one step at a time under a step bar: Ask, Judge, Read and write, Done.
- Finished rounds collapse into small labels showing their outcome. "Next question" clears the highlight and returns to Ask.
- Above both: the session name, the full-text or search mode label, the round count, Help and Close session, and a standing notice that some answers are deliberately wrong.

**Behaviour**
- The passage is highlighted as soon as the answer appears, before the verdict, so the student can check the answer against the source.
- While the calls run, a status line names the current step ("Finding the passage", "Checking the passage supports the answer").
- Judge: four verdict buttons. Read and write: the feedback, a text box, the try counter ("Try 2 of 3"), "Show me the answer" always, and "I think my answer was right" after a rejection.
- After three failed tries or a skip: the correct answer with each key point marked covered or missed, and a "Got it" button.
- A question that is not covered shows a plain message and goes straight back to Ask.
- The highlight is the system's only. Students marking passages themselves is out of scope.

**Checked against Nielsen's heuristics**
- Covered by the mock: visibility of system status (status line, step bar, try counter, mode label); match with the real world (plain verdict words); user control (skip and dispute); consistency (one panel, same step order every round); recognition over recall (passage and citation stay visible while writing); minimalist design (one step shown at a time); error recovery wording (feedback says what kind of problem and what to do).
- Not covered, to settle in the spec: a verdict cannot be undone once clicked (error prevention); Help is a stub (help and documentation); no keyboard shortcuts for the verdicts (flexibility); failure states such as Ollama unreachable are not drawn.
- The visual rendering was judged by the owner only; no accessibility check was done.
