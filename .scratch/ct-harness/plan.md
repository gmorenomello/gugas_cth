# CT_Harness: development plan

Written 2026-10-13. Builds the first version described in [spec.md](spec.md) in nine sprints. Section numbers below refer to the spec. Sprint lengths are not estimated; each sprint is sized as one coherent, demonstrable step.

## How every sprint is run

### Test-driven development

- Red, green, refactor: write one failing test, make it pass with the least code, then tidy. No production code without a failing test that asked for it.
- Test behaviour through public seams, not internals: the HTTP API, the provider interface, and what the student sees on screen. A refactor that keeps behaviour must not break a test.
- Logic that code decides (the planted draw, line-number validation, the accept decision, the own-words check, every report number, the export mapping) is written as pure functions and tested without a model, a database or a browser.
- The model is never called in ordinary tests. A fake provider returns scripted replies, including malformed ones. Randomness (the planted draw) is injected so tests fix it.
- Four layers, smallest that proves the point:
  - **Unit:** pure logic. `uv run pytest`
  - **API:** FastAPI routes against a temporary SQLite file and the fake provider.
  - **Component:** React components with Vitest and Testing Library, queried by role and label, the way a student finds them.
  - **End to end:** one Playwright smoke test per sprint, driving the built container with the fake provider through that sprint's student goal.
- **Live tests** call a real Ollama (gemma4) and are marked so they stay out of the normal run: `uv run pytest -m live`. They are run before every sprint demo. They cover what a fake cannot: the truncation guard, real JSON replies, real citations.

### Continuous integration and delivery

- Trunk-based: short-lived branches, small pull requests, merged only when the pipeline is green. `main` always starts and passes its tests.
- On every push, GitHub Actions runs: `ruff check`, `ruff format --check`, backend tests, ESLint, frontend tests, the image build, and the end-to-end smoke test against that image.
- On every merge to `main`, the image is built for Intel and ARM and published to GitHub's container registry under a moving `edge` tag. Each sprint ends with a version tag (`v0.1` … `v1.0`) that the launcher installs.
- The install path is therefore exercised from the first sprint: every sprint demo starts by double-clicking the launcher, never by running the code from the repository.
- Database changes ship as migrations that run at start-up, so an upgrade never loses a student's sessions. An upgrade test (install the previous tag, create a session, install the new tag, session still opens) runs from Sprint 2 onward.

### Clean code

- Names come from [CONTEXT.md](../../CONTEXT.md): `Session`, `Round`, `Passage`, `Verdict`, `Try`, `Outcome`. No synonyms in code, API or UI text.
- Modules follow the domain, not the framework: documents, rounds, grading, search, report, export, providers, settings. Each exposes a small interface and hides its storage.
- One abstraction is planned and no others: the provider interface. Anything else is added only when a second real case exists.
- Code decides, the model labels (spec section 5 and 7). No module lets a model reply change control flow without validation.
- Prompts live in versioned files, one per call, never inline strings. The fixed part and the student-editable part are separate files.
- Type hints throughout the backend; TypeScript in strict mode in the frontend. Formatting and linting are automatic and enforced by the pipeline, so reviews are about design.
- Small functions, early returns, no commented-out code, no TODO without an issue. Errors the student can meet are typed and mapped to the messages in spec section 13; nothing is swallowed.

### User-centred development

- Every sprint has a **student goal**: one sentence saying what a student can do at the end that they could not do before. The demo is that sentence performed through the installed build.
- Each new screen is checked against Nielsen's ten heuristics before it is called done, using the gaps already listed in the round-screen ticket as the starting checklist.
- Accessibility is built in, not added: every control reachable and operable by keyboard, visible focus, labelled inputs, contrast that passes WCAG AA. An automated axe check runs inside the end-to-end test.
- **Usability sessions** with two or three real students at the end of Sprints 3, 5 and 8: they are given the sprint's task, think aloud, and are not helped. What they stumble on becomes the first items of the next sprint, ahead of new features.
- Failure messages are written with the feature they belong to, in the same sprint, following the pattern in spec section 13. They are not left for a hardening phase.
- UI text is plain language, reviewed for the words a student would use.

### Definition of done

A sprint item is done when: its tests were written first and pass; the pipeline is green; the behaviour is reachable through the installed build; its failure messages exist; the heuristic and keyboard checks pass; and the spec is updated if the build taught us something the spec has wrong.

## Sprints

### Sprint 0: Walking skeleton and the install path

**Student goal:** I double-click one file and my browser opens CT_Harness, telling me whether it can reach Ollama.

- Repository, licence, layout (`backend/`, `frontend/`, `launchers/`), the pipeline described above.
- Image build for Intel and ARM; compose file with the port on the student's machine only and one named volume; the macOS launcher.
- FastAPI app with a health route; React and Material UI shell served from the same container.
- Provider interface with the fake provider and the Ollama provider. First-run step one: connection check, version check with the hard block below 0.40.2 (spec 4, 13).
- **Tests first:** the provider contract (the same tests run against fake and, live, against Ollama); the version gate; a live test that an oversized prompt is refused, not truncated.
- **Risk retired:** the container reaching Ollama on the host (macOS here; Windows and Linux in Sprint 8).

### Sprint 1: Documents

**Student goal:** I upload my PDFs and can read them in the app, with line numbers, and move between documents and pages.

- Upload, extraction with pdfminer.six, the stored lines with page, paragraph, line and box (spec 3).
- The viewer: PDF.js, document switcher, page navigation, zoom, and a highlight drawn from stored boxes.
- Problem PDFs refused or warned with their own reason (spec 13).
- **Tests first:** extraction against small fixture PDFs generated in the test suite with known lines and positions (single column, two columns, a margin watermark, an image-only page, a password-protected file); the box-to-screen conversion, including a rotated page.
- **Risk retired:** extraction quality beyond the two papers of the prototype. If pdfminer.six fails the fixtures, stop and take the PyMuPDF and AGPL question to the owner.

### Sprint 2: One correct round

**Student goal:** I ask a question and get an answer with its passage highlighted in my document, or a clear "not covered".

- Token counting and the full-text decision; the answer call with numbered lines; JSON validation with one retry; rejection of line numbers that do not exist; the support check; the "not covered" and "unreliable" outcomes (spec 5, steps 1 to 4).
- The round screen in layout D: Ask step, status line, answer, citation, highlight (spec 8).
- The session and round record begins, with migrations (spec 10).
- Slow-call notice and Cancel; a failure before the answer creates no round (spec 13).
- **Tests first:** the pipeline against scripted fake replies (good, malformed, invented line numbers, no lines, unsupported); the record written for each outcome. Live: the twelve prototype questions still cite the right lines on gemma4.

### Sprint 3: Planting and the verdict

**Student goal:** I judge each answer, and the app tells me whether I was right, including when the answer was planted to test me.

- The key-points call; the draw from the session's probability; the planting call that names the fact it changes; rejection of an unchanged rewrite; the planted check and the fallback to the correct answer (spec 5, steps 5 to 8).
- Judge step: select then Confirm, keys 1 to 4 and Enter, the four fixed feedback messages, the standing notice (spec 7, 8).
- **Tests first:** the draw with injected randomness at 0%, 60% and 100%; the acceptance check that a planted answer's citation is identical to its source answer's; the feedback table as a parameterised test over all eight answer and verdict pairs.
- **Usability session 1:** can a student who has never seen it complete a round and say, in their own words, what "planted" means?

### Sprint 4: The paraphrase

**Student goal:** I write the answer in my own words and get feedback that helps me fix it, without ever being stuck.

- The labelling call; the accept decision in code; the own-words check with its threshold setting; escalating feedback; the answer shown with key points marked; "Show me the answer" and "I think my answer was right"; all nine outcomes (spec 7).
- A failure during grading does not count as a try (spec 13).
- **Tests first:** the accept decision over label combinations; the own-words check on copied, lightly edited, translated and honest paraphrases; the three-try sequence as a state test.
- **Risk retired:** the own-words threshold default, calibrated on a small set of real paraphrases collected in usability session 1.

### Sprint 5: Sessions and settings

**Student goal:** I can start, leave, resume and close sessions, choose my model and adjust how the app behaves.

- Home screen, new-session flow with the preparation progress and the token message, resume, the final Close, the read-only replay, Delete (spec 8).
- Settings in four sections with the Advanced fold, the model picker and downloads, the shipped model list, the prompt editor with the fixed part shown, frozen-per-session settings, Reset (spec 9). First-run step two.
- The Help page and the first-session introduction.
- Remaining failure states: Ollama lost mid-session, model missing, download failed, cannot save (spec 13).
- **Tests first:** the acceptance check that an edited Q&A prompt never appears in a planting, checking or grading call; settings fixed at session start are unaffected by later changes; the upgrade test.
- **Usability session 2:** the whole flow from first run to a closed session, unaided.

### Sprint 6: Export and report

**Student goal:** When I close a session I can see how I did and what to re-read, and take my session with me as a file.

- The export mapping and file (spec 11). The report: numbers and recommended reading by code, prose by the model, the under-five-rounds case, disputed rounds, regeneration, Markdown download, print styling (spec 12).
- **Tests first:** every report number as a pure function over hand-built records; the export loaded with the Hugging Face `datasets` loader and checked for strict alternation; regenerated reports keep identical numbers.

### Sprint 7: Search mode

**Student goal:** I can use documents that are too long for my model, and the app tells me honestly when it only searched part of them.

- The keyword index, the bundled embedding model, the merged ranking, filling 70% of the reading length, the retry and the "not found" outcome, the mode label and the notice when a session's mode switches (spec 6).
- **Tests first:** ranking and budget-filling as pure functions; the acceptance check that the twelve prototype questions put the right paragraph in what is sent at a reading length of 8,192.
- **Risk retired:** the search step itself, and the bundled model's effect on image size and indexing time, both measured and written into the spec. If the image grows unreasonably, stop and take the options to the owner.

### Sprint 8: Simple install and release

**Student goal:** With Docker and Ollama installed, I download one file, double-click it, and I am asking my first question a few minutes later.

- Launchers for Windows and Linux; the Linux host connection; signing or documented workarounds for macOS and Windows warnings.
- An install guide of one page, with screenshots, covering the two prerequisites.
- Clean-machine tests on macOS, Windows and Linux: fresh install, upgrade from the previous tag with sessions intact, uninstall.
- DeepSeek V4 Flash run through the live tests, and the shipped model list finalised from the result.
- A full accessibility pass and a full heuristic review of every screen.
- **Usability session 3, on install:** a student who has never seen the project installs it from the guide alone. Measured: time from download to first question, and every point where they hesitated.
- Version 1.0 tagged and published.

## What "simple install" will and will not mean

- From Sprint 0 the only supported way to run the app is the launcher, so the install is tested by every demo, not built at the end.
- The student never builds anything: the image is prebuilt, and the launcher pulls it, starts it and opens the browser.
- The app sets itself up: first run checks Ollama and offers a model download, and no file needs editing by hand.
- It cannot remove the two prerequisites. A student with nothing installed must install Docker and Ollama first, and on Windows the Docker install can need administrator rights and a restart. The install guide says this plainly on its first line.

## Local-only for now

Decided by the owner 2026-10-13: the git repository stays local. Until that changes:

- `./check.sh` is the pipeline. It runs the same steps as `.github/workflows/ci.yml`, plus the end-to-end test, and is run before every commit.
- No image is published. The launcher starts an image built on this machine, so the "student never builds anything" part of the install cannot be exercised yet.
- Still open, and needed before Sprint 8 at the latest: where the repository and image are hosted, and the licence.

## Order and dependencies

Sprints run in order. 0 to 4 build one complete round; 5 and 6 build what surrounds it; 7 is the least proven part and is placed late because everything before it works without it on documents that fit; 8 is hardening, not first construction, of the install.
