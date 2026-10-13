# What Ollama offers as the model backend

Type: research
Status: resolved

## Question

The owner wants Ollama as the first model provider, with the app listing installed models, selecting one, and downloading new ones. What does Ollama provide for this: the HTTP API for listing, pulling (with progress) and deleting models; structured (JSON-schema) output; how context length is set and discovered per model, and its default; embeddings; and model metadata that tells the app a model's context size and capabilities? Where must Ollama run when the app itself is in a container: can a containerized Ollama use the GPU on macOS (Apple Silicon), Windows and Linux, and how does an app container reach an Ollama running on the host on each OS? What are the hardware needs of models large enough for grounded question answering over documents?

## Answer

Researched 2026-10-12 from Ollama's docs and source, model cards and Docker's docs. Nothing was run. Full findings: [../research/12-ollama-capabilities.md](../research/12-ollama-capabilities.md)

- Model management is covered by the native API: `GET /api/tags` (installed), `POST /api/show` (trained context in `model_info["<arch>.context_length"]`, `details.parameter_size`, `capabilities`), `POST /api/pull` (streamed `total`/`completed` per layer, resumable), `DELETE /api/delete`, `GET /api/ps` (allocated `context_length`). There is no endpoint for browsing downloadable models, so the app ships its own short list.
- Structured output: `format` takes a JSON schema on `/api/chat`. The docs call it reliable but give no guarantee or limits; advice is temperature 0 and repeating the schema in the prompt. It constrains shape, not truth, so the support check stays.
- Context length is the main risk. The default is 4,096 tokens on any machine under 24 GiB VRAM. An oversized prompt is not rejected: the front of the document is cut and the response is a normal 200. This is undocumented and read from source. The app must always send `options.num_ctx` and `shift: false` (which turns overflow into HTTP 400), and test that it does.
- Ollama must run natively on the host. A containerized Ollama has no GPU on macOS (Ollama's FAQ says so, and Ollama's Docker announcement tells Mac users to run it outside Docker), GPU only with NVIDIA on Windows via WSL 2, and GPU on Linux with NVIDIA or AMD under Docker Engine. This makes the install two installs, Docker and Ollama.
- The container reaches the host at `host.docker.internal:11434` (built in on Docker Desktop; on Linux add `host.docker.internal:host-gateway`). Ollama binds to 127.0.0.1 and has no authentication, so setting `OLLAMA_HOST=0.0.0.0` exposes it to the local network. Loopback reachability from Docker Desktop is untested.
- Hardware: model cards give download size and maximum context but no RAM figures. Estimate: 8 GB runs a 3–4B model (2–4 GB), 16 GB runs a 9–12B model (7–8 GB), 20B and up needs 16–32 GB. Maximum context (128K–256K) is not affordable on a laptop; plan for a few pages to a chapter.
- An OpenAI-compatible `/v1` exists (chat, models, embeddings, `response_format`) but cannot set context size per request or manage models. Use the native API for Ollama and keep the provider interface small for later providers. Embeddings are at `POST /api/embed` and are not needed in the first version.
- Ollama Cloud: hosted models via `https://ollama.com/api` with an API key, or via the local Ollama after `ollama signin` using `:cloud` model tags. Same chat API and maximum context by default, but structured output is not supported, it needs an account and paid credits beyond a free starter tier, and documents are processed on US-hosted servers (stated: not stored, logged or trained on). A remote self-hosted Ollama works through the same base-URL setting but has no built-in authentication.
- Consequence for ticket 06: its pipeline assumed Claude's citations and caching. With Ollama, citations become schema-constrained line numbers verified by code, and the upload limit depends on the model and machine.
