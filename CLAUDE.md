# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Status

Sprints 0 to 7 of `.scratch/ct-harness/plan.md` are built. One complete round: upload PDFs, read them with line numbers, ask a question, get an answer with its passage highlighted (or "not covered" / "not found" / "unreliable"), judge it (part of the answers are planted), then write the correct answer in your own words in up to three tries, with "Show me the answer" and "I think my answer was right" as ways out. Around it: a two-step first run (connection, model), the home screen and new-session flow, leaving and resuming, a final Close that turns a session into a read-only replay with its report and its export, Delete, Settings and Help. Documents too long for the reading length are searched instead of read in full. Still missing: the install (8), and from sprint 5 the per-job model overrides. Read `.scratch/ct-harness/spec.md` and the plan before adding features, and follow the plan's working rules (a failing test first).

Settings are stored in the database and edited in the Settings screen. The environment only moves their defaults (what "Reset all settings" returns to): `CT_MODEL` (default `gemma4:latest`), `CT_READING_LENGTH` (8192), `CT_SHARE_CORRECT` (60, percent), `CT_OWN_WORDS_THRESHOLD` (50, percent; an untested guess) and `OLLAMA_URL`.

## Commands

Backend, from `backend/`:

- `uv run pytest`, or `uv run pytest tests/test_file.py::test_name` for one test. These use the fake provider and never call a model.
- `uv run pytest -m live` runs the tests that call a real Ollama (set `CT_LIVE_MODEL` to change the model, default `gemma4:latest`).
- `uv run ruff check .` and `uv run ruff format .`
- `uv run uvicorn app.main:create_app --factory --reload` runs the API on port 8000, storing data in `backend/data/`.

Frontend, from `frontend/`:

- `npm test`, or `npx vitest run src/File.test.tsx -t "test name"` for one test.
- `npm run lint` and `npm run build`
- `npm run dev` serves the UI and proxies `/api` to port 8000.

Whole app, from the root:

- `./check.sh` runs the whole pipeline locally (lint, tests, build, container, end-to-end). The end-to-end test runs against its own copy of the app on port 8322 with an empty data volume, so it never touches real sessions. Run it before every commit; `LIVE=1 ./check.sh` adds the live tests. The repository is local only for now, so this replaces the GitHub pipeline.
- `npm run e2e` in `frontend/` runs the Playwright tests against whatever `CT_HARNESS_URL` points at (default port 8321, which is the real app: prefer `./check.sh`).
- `docker compose up -d --build` builds and starts it at http://127.0.0.1:8321. `launchers/CT_Harness.command` is what a student double-clicks.

## What this is

CT_Harness is a self-study tool. A student uploads PDFs and asks questions; each answer carries a citation that is always right, but the answer itself is deliberately wrong (planted) part of the time. The student judges the answer and then restates the correct one in their own words until it is accepted.

## Architecture

Python and FastAPI backend, React with Material UI frontend, SQLite, shipped as one Docker image. Ollama is the model provider, running natively on the host and reached from the container; providers sit behind one module so others can be added.

Rules that span the whole codebase:

- **One extraction feeds everything.** PDF text is extracted once at upload and every line is stored with page, paragraph, line and box. The model input, the citation and the on-screen highlight all read from that store, so they cannot disagree.
- **The citation is never touched by planting.** The correct, cited answer is produced and checked first; a planted answer is a rewrite of it that keeps the same citation.
- **Code decides, the model labels.** Code draws planted or not, validates cited line numbers, decides whether a paraphrase is accepted, and computes every number in the report. The model only produces text and labels.
- **Never let Ollama truncate.** Every call states the reading length and sends the flag that refuses an oversized prompt; by default Ollama cuts the prompt silently and still answers.
- **The student's editable prompt reaches only the answer call**, so it cannot reveal which answers are planted.

## Code layout

- `backend/app/providers/`: the provider interface (`base.py`), the Ollama provider and the fake used by tests.
- `backend/app/documents/`: `extraction.py` turns a PDF into numbered lines with boxes; `routes.py` holds the session and document routes.
- `backend/app/rounds/`: `pipeline.py` is the answer pipeline (answer, support check, key points, draw, planting, planted check), a generator that yields a status as each step starts and returns the result; `routes.py` streams those statuses to the browser as one JSON object per line, stores the round, and takes the verdict, the tries and the two ways out; `verdict.py` holds the fixed feedback table; `grading.py` judges a paraphrase (the labelling call, the own-words check, the accept decision and the escalating feedback, all but the call as pure functions). Prompts are files in `backend/app/prompts/`, one per call.
- `backend/app/settings.py`: the settings, their validation and routes, the model list and downloads. `backend/app/models.json` is the list of models the app suggests.
- `backend/app/search.py`: the search step. Paragraphs, the merged ranking and the two batches are pure functions; `build_index` and `ranking` hold the FTS5 table (`paragraph_text`) and the vectors (`paragraph_vector`). `Embedder` is the bundled model, loaded on first use; tests pass `tests/fakes.py`'s `FakeEmbedder` to `create_app`. The route decides the mode for every question (`tokens_needed` against the reading length) and passes the second batch to `answer_question` as `next_lines`, which is what turns an empty citation into "not found" instead of "not covered".
- `backend/app/export.py`: `session_record` reads everything stored about a session, withholding nothing, and `export` maps it to the Hugging Face chat file. `backend/app/report.py`: the report's numbers, recommended reading and Markdown as pure functions over that record, the one model call that writes the prose, and the export and report routes. Both are refused until the session is closed.
- `backend/app/storage.py`: the SQLite file and its migrations. Migrations are append-only and run at start-up. Also the technical log (`storage.log`), which is where failures go; they never enter a session's record.
- `backend/tests/pdfs.py`: generates the fixture PDFs; add a fixture here when extraction meets a new layout.
- `frontend/src/`: `App` gates everything behind `FirstRun` until Ollama answers and the chosen model is installed, and opens `Settings` and `Help` as dialogs over the page so nothing typed is lost. `Home` lists sessions and holds `NewSession`. `Models` (pick and download) is shared by `FirstRun` and `Settings`. `Report` is shown above the viewer of a closed session and prints alone. `RoundPanel` shows one step at a time (Ask, Judge, Read and write, Done), with the last two steps in `Paraphrase.tsx`. `SessionView` owns what the viewer shows, so a citation in `RoundPanel` can move the document and highlight a passage. `DocumentViewer` (controls, line numbers, highlight) takes the page renderer as a prop so tests run without a canvas; `PdfPage` is the PDF.js renderer.
- Line boxes are stored as fractions of the page as shown on screen, from the top-left corner, so the viewer positions overlays in percentages and needs no PDF coordinate maths.

- The model cites lines by one number that runs across all of a session's documents (the line's position in reading order); `routes.py` maps it back to document, page and line.
- `round_view` in `routes.py` is the only place a round is turned into what the browser gets. It withholds `planted` and the feedback until the round has a verdict, and the correct answer and key points until the paraphrase is over; keep it that way.
- Planting has no status of its own in the stream, so the status line cannot reveal a planted answer.
- Model, reading length and Ollama address apply at once. The share of correct answers, the own-words threshold and the answer prompt are copied into the `session` row when it starts and read from there, never from the live settings; keep it that way, or a setting changed mid-session rewrites the experiment.
- The answer prompt is two files: `prompts/answer_fixed.md` (the rules, never editable) and `prompts/answer.md` (the default of the student's part). Only `answer_question`'s answer call may receive the student's part; a test checks that no other call does.
- The report's numbers are computed from the record on every request and never stored; only the prose is. The report prompt, like the answer prompt, is two files (`report_fixed.md`, `report.md`), but it is read from the live settings when a report is written.
- An export's `messages` are built as (student, system) pairs so they always alternate; keep every new kind of step a pair.
- Starting a session and downloading a model are streamed like a question is: one JSON object per line.
- Closing a session sets every unfinished round to "abandoned"; that outcome is what stops a closed session's rounds from being judged or written, so `round_view` may reveal everything about them.
- Never `yield` inside a `with storage.connect()` block in a streamed route: the generator can resume on another thread, and SQLite refuses a connection used across threads. It fails only under concurrent requests.
- The image contains a scripted provider: setting `CT_FAKE_REPLIES` to a JSON list makes the app answer each call with the next reply of the shape that call asks for. Only `check.sh` uses it, for the end-to-end test, with `CT_SHARE_CORRECT=0` so every answer there is planted.
- `tests/test_live_grading.py` grades nine real paraphrases (about a minute); run it after changing `grade.md`.
- `tests/test_live_report.py` has a real model write two reports (about forty seconds); run it after changing `report_fixed.md`.
- `paragraph_text` is a virtual table and has no foreign key: deleting a session deletes its rows by hand.
- `tests/test_search_papers.py` is the spec's search acceptance check. It runs in the normal suite (no Ollama) but uses the real embedding model, which fastembed downloads on first run (about 240 MB); the image bundles it at build time.
- `tests/test_live_search.py` asks the sixteen questions again in search mode (about eight minutes); run it after changing the search step.
- `tests/test_live_citations.py` asks sixteen real questions of a real model and plants six answers (about eight minutes). Run it after changing a prompt or the pipeline.

## Where things are

- `CONTEXT.md`: the domain vocabulary (Session, Round, Answer, Planted answer, Citation, Passage, Verdict, Paraphrase, Key point, Try, Outcome, Report, Export). Use these terms in code and UI text.
- `.scratch/ct-harness/plan.md`: the development plan: nine sprints, each with a student goal, plus the working rules (tests first, pipeline, clean code, usability checks, definition of done). Follow it.
- `.scratch/ct-harness/spec.md`: the spec, with acceptance checks and a list of risks that are still unproven.
- `.scratch/ct-harness/issues/`: one file per decision, holding the detail and reasoning behind each spec section.
- `.scratch/ct-harness/research/`: sourced research behind the decisions.
- `.scratch/ct-harness/prototypes/`: throwaway prototypes. Not production code; do not build on them.
