# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Status

Sprint 0 of `.scratch/ct-harness/plan.md` is built: the container starts, serves the React shell and reports whether it reaches Ollama on the host. Nothing after that exists yet. Read `.scratch/ct-harness/spec.md` and the plan before adding features, and follow the plan's working rules (a failing test first).

## Commands

Backend, from `backend/`:

- `uv run pytest`, or `uv run pytest tests/test_file.py::test_name` for one test. These use the fake provider and never call a model.
- `uv run pytest -m live` runs the tests that call a real Ollama (set `CT_LIVE_MODEL` to change the model, default `gemma4:latest`).
- `uv run ruff check .` and `uv run ruff format .`
- `uv run fastapi dev app/main.py` runs the API on port 8000.

Frontend, from `frontend/`:

- `npm test`, or `npx vitest run src/File.test.tsx -t "test name"` for one test.
- `npm run lint` and `npm run build`
- `npm run dev` serves the UI and proxies `/api` to port 8000.

Whole app, from the root:

- `./check.sh` runs the whole pipeline locally (lint, tests, build, container, end-to-end). Run it before every commit; `LIVE=1 ./check.sh` adds the live tests. The repository is local only for now, so this replaces the GitHub pipeline.
- `npm run e2e` in `frontend/` runs the Playwright tests against the running container.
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

## Where things are

- `CONTEXT.md`: the domain vocabulary (Session, Round, Answer, Planted answer, Citation, Passage, Verdict, Paraphrase, Key point, Try, Outcome, Report, Export). Use these terms in code and UI text.
- `.scratch/ct-harness/plan.md`: the development plan: nine sprints, each with a student goal, plus the working rules (tests first, pipeline, clean code, usability checks, definition of done). Follow it.
- `.scratch/ct-harness/spec.md`: the spec, with acceptance checks and a list of risks that are still unproven.
- `.scratch/ct-harness/issues/`: one file per decision, holding the detail and reasoning behind each spec section.
- `.scratch/ct-harness/research/`: sourced research behind the decisions.
- `.scratch/ct-harness/prototypes/`: throwaway prototypes. Not production code; do not build on them.
