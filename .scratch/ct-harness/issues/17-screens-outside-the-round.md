# What the home screen and the rest of the round screen do

Type: grilling
Status: resolved

## Question

Decide the home screen and session list: starting a session (upload, per-session probability override, the indexing wait), listing sessions, reopening a closed one read-only, export, report and delete. Also settle the round screen leftovers from [What the round screen looks like](10-round-screen.md): whether a verdict can be undone, what Help contains, and keyboard shortcuts.

## Answer

Decided with the owner, 2026-10-13.

**Home screen**
- A list of sessions: name, documents, date, number of rounds, open or closed. A "New session" button. When empty, two sentences explaining the idea.

**Starting a session**
- Drop one or more PDFs. The name is taken from the first document and is editable. The share of correct answers can be overridden under "Advanced".
- The set of documents is fixed once the session starts.
- While documents are prepared: progress per document (reading, indexing). When done, the screen states how many tokens the documents need and whether the session runs on full text or search.
- A scanned PDF is refused here with the reason; the other documents remain usable.

**Open and closed**
- A student can leave a session and resume it later, and may have several open.
- Closing is a separate, final step with a confirmation. It makes the session read-only and unlocks the report.
- A closed session is a read-only replay: every round with its outcome, and the document with the highlight for the selected round. Export, Report and Delete are here.

**Round screen additions** (to [What the round screen looks like](10-round-screen.md))
- Verdict in two steps: select, then Confirm. A verdict cannot be undone once its feedback is shown, because the feedback reveals whether the answer was planted.
- Keyboard: 1 to 4 select a verdict, Enter confirms, Ctrl or Cmd with Enter submits a question or a paraphrase.
- Help: one page from the top bar covering how a round works, the four verdicts, the outcomes, and what leaves the machine. A three-point introduction appears once at the start of the first session and can be dismissed.

**Document viewer**
- A document switcher above the page. The student can switch documents and move around inside one freely at any time: scrolling, previous and next page, jump to a page, zoom.
- Clicking a citation switches to the right document and page.
- Searching for text inside a document is left out of the first version.
