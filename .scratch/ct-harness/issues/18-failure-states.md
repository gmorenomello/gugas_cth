# How failures are shown

Type: grilling
Status: resolved

## Question

What does the student see, and what can they do, when: Ollama is unreachable or too old; no model is installed or the chosen one is missing; a download fails; a PDF is scanned, encrypted or unreadable; a call takes very long or fails mid-round; the reply is malformed after its retry; the disk is full. Decide the wording pattern, which failures are recoverable in place, and what is recorded.

## Answer

Decided with the owner, 2026-10-13.

**Wording pattern**
- Every failure message says what happened, why if known, and what to do next, in plain words, with one main button. Technical text sits under a "Details" fold.

**Cases**
- Ollama unreachable at startup: the first-run connection step reappears with instructions for the student's system, including the extra Linux setting.
- Ollama unreachable mid-session: a banner in the round panel with Retry. Whatever the student had typed is kept.
- Ollama too old: a hard block naming the version found and the version required. No "continue anyway".
- No model, or the chosen one is gone: the student is taken to the Models section with the shipped list. Mid-session, a notice asks them to pick another and the session continues.
- A download fails: a message with Retry and a hint to check the connection and free disk space. No promise that the download resumes.
- Problem PDFs: each file gets its own reason (scanned with no text, password-protected, damaged). A mostly-text PDF with a few image-only pages is accepted with a warning naming the pages that cannot be cited.
- Slow calls: after 20 seconds the status line adds "this can take a minute on a local model" and a Cancel button appears.
- A call that fails or is cancelled before the answer is shown creates no round; the question stays in the box.
- A failure after the answer is shown (for example during grading) does not count as a try and offers Retry.
- An unusable reply after its retry: handled like a failed call, with "the model gave an unusable reply; try again or choose a stronger model".
- Cannot save (disk full, volume not writable): further rounds are blocked with a clear message until fixed. Nothing is dropped silently.

**What is recorded**
- Failures go to a local technical log, reachable from Help as "Show log". They are not part of the session record or the export.
