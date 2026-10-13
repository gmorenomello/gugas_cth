# Which stack the first version is built on

Type: grilling
Status: resolved
Blocked by: 02, 03, 04

## Question

Which backend language and framework, frontend approach, and local storage does the first version use, given the PDF library, the Claude API features and the container install route chosen by the research? Include the build, lint and test commands that go into CLAUDE.md.

Raised by the PDF research: PyMuPDF (best extraction, AGPL for the whole shipped app) or pdfminer.six (MIT, no OCR).

## Answer

Decided with the owner, 2026-10-12, over three rounds. Research used: [02](02-pdf-positions.md), [04](04-one-click-container-install.md), [12](12-ollama-capabilities.md), [13](13-ocr-models-for-positions.md).

**Model provider**
- Ollama is the first provider, replacing the Claude API chosen while charting. The provider layer is a module with one interface so other providers can be added later; only Ollama is built in the first version.
- Ollama runs natively on the student's machine, outside the container (the only arrangement with a GPU on macOS, Windows and Linux). The app container reaches it over the host address. The Linux connection needs an extra setting and is untested.
- Settings: Ollama address and an optional API key, so a remote or cloud Ollama works. When the address is not the student's own machine, the settings screen states that their documents are sent there.
- A minimum Ollama version is required (fixed after the prototype).

**Citations, provider-neutral** (amends the pipeline in [06](06-citation-guarantee.md))
- Every line is sent with its number. The model returns the answer plus the line numbers it relied on, as JSON. The JSON shape is always asked for in the prompt and validated in code, with one retry on a malformed reply; the provider's schema enforcement is used as an extra where it exists (local Ollama has it, Ollama Cloud does not).
- Code rejects line numbers that do not exist. The passage shown is always the stored text, never the model's wording. The support check and planted check stay as decided.

**Reading length and long documents**
- The app counts tokens itself, always sends the reading length explicitly and sends the flag that refuses oversized prompts, so nothing is truncated silently. This flag is undocumented and unexecuted; a test must prove an oversized prompt is refused.
- Reading length is a setting, default 8,192 tokens, shown beside the model's maximum.
- If the session's text fits, the full text is sent. If not, a search step picks the most relevant paragraphs and sends them with their neighbours. The screen says which mode a session is in. No upload is refused for size. Known risk: a missed paragraph gives a false "not covered".
- ~~The search step uses a separate small embedding model, offered for download when first needed.~~ Superseded: the embedding model is bundled in the container, see [How the search step picks paragraphs](14-search-step.md).

**Models**
- One model for everything by default, with an optional override per job (answering, checks, grading, report).
- The settings screen lists installed models, and downloads from a short recommended list shipped with the app or by typed name, with a progress bar.
- Quality depends on the model. The app shows a recommended model and warns when the selected one is below it; the recommendation comes from the prototype.

**PDF extraction**
- pdfminer.six on the PDF's own text layer (MIT). Switch to PyMuPDF only if the prototype shows clearly worse extraction and the owner accepts AGPL for the whole app.
- Vision OCR models (Qwen Omni, GLM-OCR) are not used. Scanned PDFs stay refused in the first version.

**Application**
- Backend: Python, FastAPI.
- Frontend: React with Material UI, built inside the Docker image. PDF.js for the viewer, with highlight boxes drawn from the stored positions.
- Storage: one SQLite file (sessions, rounds, settings, extracted lines) and the PDFs as files, in a single Docker volume.
- No streaming of answers; a status line shows progress while the calls run.

**Install**
- Prebuilt image for Intel and ARM on GitHub's container registry, one compose file, a double-click launcher per operating system, port published on the student's own machine only. Docker Desktop is the documented runtime, Podman Desktop the fallback.
- The promise is worded "install Docker and Ollama once, then double-click".

**Developer commands**
- Backend: `uv` for dependencies, `ruff` for lint and format, `pytest` with a fake provider so tests never call a model.
  - `uv run pytest`, `uv run pytest path/to/test.py::test_name`
  - `uv run ruff check`, `uv run ruff format`
  - `uv run fastapi dev`
- Container: `docker compose up --build`
- Frontend tooling (Vite, ESLint, Vitest) is a conventional default that was not discussed with the owner.
