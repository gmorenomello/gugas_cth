# What the report measures and says

Type: grilling
Status: resolved
Blocked by: 08

## Question

What does the end-of-session report contain? Decide: which facts it draws on (verdict accuracy on correct vs planted answers, tries per paraphrase, topics), how strengths and weaknesses are derived, how recommended sections are chosen, and which parts are computed by code versus written by the model under the editable report prompt.

## Answer

Decided with the owner, 2026-10-12.

**Numbers versus prose**
- Code computes every number from the recorded rounds. The model receives the numbers plus a summary of each round and writes only the prose. It cannot change a number.

**Numbers**
- Judging answers: planted answers caught and missed, correct answers confirmed and wrongly doubted, as a two-by-two table, with errors and omissions counted separately.
- Any verdict other than "correct" on a planted answer counts as caught. Separately, how often the verdict matched the kind of plant (incomplete for an omission, wrong for an error).
- Paraphrasing: accepted on the first, second and third try; answer shown; skipped; disputed.
- Session facts: rounds completed, questions the documents did not cover, how many answers were planted and how many correct.

**Prose (model, under the editable report prompt)**
- Strengths and weaknesses, grouped into topics the model forms from the questions while writing. No topic field is stored per round.
- One sentence per recommended-reading item on what to look for.
- Under five rounds the numbers are shown with a plain statement that there is too little to draw conclusions from, and no strengths or weaknesses are written.

**Recommended reading**
- Chosen by code: the passages from rounds with a missed planted answer, more than one try, answer shown or skipped. Listed by document and page, worst first, each opening the viewer at the highlight.

**Disputed rounds**
- Counted as neither success nor failure. Listed on their own with the question, the passage and the student's text.

**The report prompt**
- Editable: tone, language, audience and emphasis. Fixed: the numbers supplied and the three required sections (strengths, weaknesses, recommended reading).
- Default language is the one the student asked their questions in.

**Availability and format**
- Only after the session is closed, since it reveals how many answers were planted.
- Shown in the app, downloadable as Markdown, printable to PDF from the browser.
- Can be regenerated after editing the prompt. The numbers stay the same; the newest prose replaces the old.
