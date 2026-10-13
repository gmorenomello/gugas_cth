# Ollama as the model backend: capabilities and constraints

Researched 2026-10-12 for ticket [12](../issues/12-ollama-capabilities.md).

**Sources.** Ollama's official docs (docs.ollama.com, whose source is `ollama/ollama/docs` on GitHub), the Ollama source code at `main` on 2026-10-12 (commit `c1c5362`, latest release v0.40.3), ollama.com model cards, pricing and privacy pages, and Docker's docs. No blogs other than one Ollama-authored post. Nothing was run: every claim is from reading, none from testing.

**Markers.** `[doc]` = stated in official documentation. `[source]` = not in the docs, read from Ollama's source code (behaviour can change between releases without notice). `[estimate]` = my arithmetic, not a published figure. `[unverified]` = no primary source found.

Short doc URLs below: `D/` = `https://docs.ollama.com/`, `G/` = `https://github.com/ollama/ollama/blob/main/`.

---

## 1. HTTP API for model management

Base URL of a local server: `http://localhost:11434/api`. No authentication locally. [doc] D/api/introduction, D/api/authentication

| Need | Endpoint | Request | Response fields |
|---|---|---|---|
| List installed models | `GET /api/tags` | none | `models[]` with `name`, `model`, `modified_at`, `size` (bytes), `digest`, `details{parent_model, format, family, families, parameter_size, quantization_level}` |
| Model details | `POST /api/show` | `model`, optional `verbose` | `modelfile`, `parameters`, `template`, `license`, `modified_at`, `details{...}`, `model_info{...}`, `capabilities[]` |
| Download | `POST /api/pull` | `model`, optional `stream` (default true), `insecure` | NDJSON stream of status objects (below) |
| Delete | `DELETE /api/delete` | `model` | `200` on success, `404` if the model does not exist |
| Loaded models | `GET /api/ps` | none | `models[]` with `name`, `model`, `size`, `digest`, `details`, `expires_at`, `size_vram`, `context_length` |
| Server version | `GET /api/version` | none | `version` |

Source for the whole table: [doc] G/docs/api.md and G/docs/openapi.yaml (rendered at D/api).

**Pull progress.** [doc] G/docs/api.md "Pull a Model"
- Stream order: `{"status":"pulling manifest"}`, then repeated `{"status":"pulling <digest>","digest":"...","total":<bytes>,"completed":<bytes>}`, then `verifying sha256 digest`, `writing manifest`, `removing any unused layers`, `success`.
- "Until any of the download is completed, the `completed` key may not be included." A model has several layers, each with its own `total`, so a single progress bar must sum across digests.
- "Cancelled pulls are resumed from where they left off, and multiple calls will share the same download progress."
- Errors mid-stream arrive as an `{"error": "..."}` line with the HTTP status already sent as 200. [doc] D/api/errors

**Discovering context size and capabilities.** [doc] G/docs/api.md "Show Model Information", G/docs/openapi.yaml
- Maximum (trained) context: `model_info["<architecture>.context_length"]`, where `<architecture>` is `model_info["general.architecture"]`. Doc examples: `"llama.context_length": 8192`, `gemma4.context_length: 131072`.
- Parameter size: `details.parameter_size` (e.g. `"8.0B"`), quantization in `details.quantization_level`.
- `capabilities` is a string list. Doc examples show `completion`, `vision`, `thinking`. The full set in source is `completion`, `tools`, `insert`, `vision`, `embedding`, `thinking`, `image`, `audio`, `decision`. [source] G/types/model/capability.go
- A `num_ctx` baked into the model's Modelfile shows up in the `parameters` string (doc example: `"temperature 0.7\nnum_ctx 2048"`).
- The context actually allocated for a loaded model is `context_length` in `GET /api/ps`. [doc] G/docs/openapi.yaml (`Ps.context_length`)

**No catalogue endpoint on a local server.** The local API lists installed models only. The docs describe no endpoint for browsing the downloadable library; `https://ollama.com/api/tags` lists cloud models, not the download library. [doc] D/cloud. The app therefore needs its own short curated list of recommended models, plus a free-text model name field. Whether an unofficial library listing API exists is [unverified].

---

## 2. Structured output

- `format` on `/api/chat` and `/api/generate` accepts `"json"` or a JSON schema. "The model will generate a response that matches the schema." [doc] G/docs/api.md "Structured outputs"
- "Structured outputs let you enforce a JSON schema on model responses so you can reliably extract structured data." [doc] D/capabilities/structured-outputs
- Documented tips: pass the schema with Pydantic/Zod and validate the response; "Lower the temperature (e.g., set it to `0`) for more deterministic completions"; "It is ideal to also pass the JSON schema as a string in the prompt to ground the model's response." [doc] same page
- **Limit: "Ollama's Cloud currently does not support structured outputs."** [doc] same page
- Works through the OpenAI-compatible API "via `response_format`". [doc] same page. The handler accepts `type: "json_schema"` and forwards its schema as `format`. [source] G/openai/openai.go
- The docs give no numeric reliability claim, no list of supported JSON Schema keywords, and say nothing on what happens when generation stops at the token limit mid-object. Treat as: the shape is constrained, the content is not, and output cut off by `num_predict` or the context limit can be invalid JSON. [unverified beyond the quotes above]
- The constraint guarantees valid line-number *fields*, not that the numbers exist in the document or support the answer. The support check in ticket 06 is still required.

---

## 3. Context length (the main risk)

**Default.** The docs disagree with each other:
- D/context-length: defaults by VRAM, "< 24 GiB VRAM: 4k context", "24-48 GiB VRAM: 32k context", ">= 48 GiB VRAM: 256k context". [doc]
- D/faq: "By default, Ollama uses a context window size of 4096 tokens." [doc]
- D/modelfile: `num_ctx` "(Default: 2048)". [doc, stale]
- Source settles it: VRAM tiers of 4096 / 32768 / 262144, with thresholds at 23 and 47 GiB. [source] G/server/routes.go (`defaultNumCtx`)

**A typical student laptop therefore gets 4,096 tokens unless the app asks for more.**

**Setting it.**
- Per request on the native API: `"options": {"num_ctx": N}`. [doc] D/faq
- Globally: `OLLAMA_CONTEXT_LENGTH=N ollama serve`, or the slider in the Ollama app settings. [doc] D/context-length, D/faq
- Baked into a model: `PARAMETER num_ctx N` in a Modelfile. [doc] D/modelfile
- The OpenAI-compatible API cannot set it: "The OpenAI API does not have a way of setting the context size for a model." The documented workaround is a Modelfile-derived model. [doc] D/api/openai-compatibility
- Precedence: request `num_ctx`, then the model's Modelfile `num_ctx`, then `OLLAMA_CONTEXT_LENGTH`, then the VRAM tier. [source] G/server/routes.go (`usesAutomaticNumCtx`)
- A `num_ctx` above the model's trained context is clamped down to the trained value. [source] G/server/sched.go (`effectiveContext`)
- Memory grows with context: "Setting a larger context length will increase the amount of memory required to run a model." "Required RAM will scale by `OLLAMA_NUM_PARALLEL` * `OLLAMA_CONTEXT_LENGTH`." [doc] D/context-length, D/faq
- Changing `num_ctx` between requests means a different loaded configuration; whether this always forces a model reload is [unverified]. Use one fixed value per session.

**What happens when the prompt is too long.** The documentation does not describe this for `/api/chat` or `/api/generate`. Only embeddings are documented (`truncate`, section 4). Everything below is [source], from G/api/types.go, G/server/prompt.go and G/llm/llama_server.go:
1. `/api/chat` and `/api/generate` accept two undocumented booleans, `truncate` and `shift`. Both default to true (shift defaults to false only for the `deepseek2` model family).
2. With `truncate` true, whole messages are dropped from the start of the history until the prompt fits, always keeping system messages and the last message. Logged at debug level only.
3. If the prompt still does not fit (our case: one message holding the whole document), the prompt tokens are cut: the first `num_keep` tokens are kept, then tokens after that are discarded from the front until the rest fits in roughly half of the context. The tail (the question) survives, the start and middle of the document are lost. The server logs a warning, `truncating input prompt`; **the HTTP response is a normal 200 with no error and no flag.**
4. With `shift: false` the server instead returns HTTP 400: "the prompt is longer than the context length currently available to the model; shorten the prompt, adjust the context length in settings, or use a model with a longer context length".
5. With `truncate: false` the prompt is passed on whole. What the runner then returns is [unverified].

**Detection available to the app.** The final chat response carries `prompt_eval_count` (input tokens evaluated) and `done_reason`. [doc] G/docs/openapi.yaml (`ChatResponse`). `prompt_eval_cached_count` is also present, so whether `prompt_eval_count` includes cached tokens must be confirmed by test before using it as a truncation check. [unverified]

**No documented tokenize endpoint.** The published API has no token-counting call, so the app cannot count exactly before sending. [doc, by absence] G/docs/openapi.yaml path list

---

## 4. Embeddings

- `POST /api/embed` with `model`, `input` (string or list), optional `truncate` (default true: "truncates the end of each input to fit within context length. Returns error if `false` and context length is exceeded"), `dimensions`, `keep_alive`, `options`. Response has `embeddings` (list of vectors). [doc] G/docs/api.md "Generate Embeddings", D/capabilities/embeddings
- "The `/api/embed` endpoint returns L2-normalized (unit-length) vectors." "Use the same embedding model for both indexing and querying." [doc] D/capabilities/embeddings
- Models the docs recommend: `embeddinggemma`, `qwen3-embedding`, `all-minilm`. [doc] same page
- Library card figures: `embeddinggemma:300m` 622 MB, 2K context, 100+ languages. [doc] https://ollama.com/library/embeddinggemma
- Other embedding models listed in the library: `embeddinggemma-2`, `nomic-embed-text`, `nomic-embed-text-v2-moe`, `mxbai-embed-large`, `bge-m3`, `snowflake-arctic-embed`/`-embed2`, `paraphrase-multilingual`, `granite-embedding`, `bge-large`. [doc] https://ollama.com/search?c=embedding
- The first version sends full text and needs no embeddings (ticket 06). This matters only if retrieval is added later.

---

## 5. Where Ollama must run

### GPU inside a container

| Host | Ollama in a container with GPU? | Source |
|---|---|---|
| macOS (Apple Silicon) | **No.** "GPU acceleration is not available for Docker Desktop in macOS due to the lack of GPU passthrough and emulation." | [doc] D/faq |
| Windows | NVIDIA only, via Docker Desktop on WSL 2: `--gpus` "is only available on Windows with the WSL 2 backend", prerequisite "A Windows machine with an NVIDIA GPU". Ollama: "can be configured with GPU acceleration in Linux or Windows (with WSL2). This requires the nvidia-container-toolkit." | [doc] https://docs.docker.com/desktop/features/gpu/ , D/faq |
| Windows, AMD or Intel GPU | Not documented by Docker or Ollama for containers. | [unverified] |
| Linux, NVIDIA | Yes, Docker Engine plus the NVIDIA Container Toolkit, `docker run --gpus=all ... ollama/ollama`. | [doc] D/docker |
| Linux, AMD | Yes, `ollama/ollama:rocm` with `--device /dev/kfd --device /dev/dri`. SELinux hosts may need `setsebool container_use_devices=1`. | [doc] D/docker, D/gpu |
| Linux, Docker Desktop | Runs containers in a VM. Docker's GPU page lists GPU passthrough only for Windows WSL 2, so assume none. | [doc] https://docs.docker.com/desktop/setup/install/linux/ , GPU page above |

**What Ollama recommends on macOS:** "please run Ollama as a standalone application outside of Docker containers", because "Docker Desktop does not support GPUs". (Ollama blog, 2023-10-05, https://ollama.com/blog/ollama-is-now-available-as-an-official-docker-image ; the FAQ line above is the current statement of the same fact.)

**Native Ollama GPU support.** [doc] D/macos, D/windows, D/gpu
- macOS: Sonoma (14) or newer; "Apple M series (CPU and GPU support) or x86 (CPU only)"; Metal.
- Windows: 10 22H2 or newer, Home or Pro; "native Windows application, including NVIDIA and AMD Radeon GPU support"; installs without Administrator; needs at least 4 GB for the install.
- Linux: NVIDIA (compute capability 5.0+, driver 550+), AMD (ROCm v7), Vulkan.

**Conclusion.** One arrangement works on all three OSes with GPU: Ollama installed natively on the host, the app container calling it. A bundled Ollama container is CPU-only on every Mac and on any Windows machine without an NVIDIA GPU.

### Reaching a host Ollama from the app container

- **macOS and Windows (Docker Desktop):** use `http://host.docker.internal:11434`. "To connect to services running on your host, use the special DNS name" `host.docker.internal`, which "Resolves to the internal IP address of your host". [doc] https://docs.docker.com/desktop/features/networking/networking-how-tos/
- **Linux (Docker Engine):** the name is not built in. Add `--add-host host.docker.internal=host-gateway` (compose: `extra_hosts: ["host.docker.internal:host-gateway"]`); "special `host-gateway` value that resolves to the internal IP address of the host". [doc] https://docs.docker.com/reference/cli/docker/container/run/ . Alternative: `--network host`, supported on "Docker Engine on Linux" and Docker Desktop 4.34+ (opt-in setting). [doc] https://docs.docker.com/engine/network/drivers/host/
- **Binding.** "Ollama binds 127.0.0.1 port 11434 by default. Change the bind address with the `OLLAMA_HOST` environment variable." Set per OS with `launchctl setenv` (macOS), a systemd override (Linux), or user environment variables (Windows). [doc] D/faq
- On Linux Engine, `host-gateway` is the Docker bridge address, not loopback, so an Ollama bound to 127.0.0.1 is not reachable from a bridged container; it needs `OLLAMA_HOST=0.0.0.0` (or the bridge address), or the container must use host networking. [estimate, from the two docs above; test it]
- Whether Docker Desktop's `host.docker.internal` reaches a host service bound only to 127.0.0.1 is not stated in Docker's docs. [unverified; test on macOS and Windows]
- **Security.** "The local API at `http://localhost:11434` does not require authentication." [doc] D/api/authentication. Binding to `0.0.0.0` therefore exposes an unauthenticated API (run any model, pull, delete) to everyone on the same network, which on a campus network is a real exposure. Prefer arrangements that keep the default loopback binding. Cross-origin browser requests are limited by `OLLAMA_ORIGINS` (default allows `127.0.0.1` and `0.0.0.0`), which does not protect against non-browser clients. [doc] D/faq

---

## 6. Hardware

Download sizes and context windows are from the model cards. **No current Ollama doc or model card states a RAM or VRAM requirement**, with one exception (gpt-oss). The "memory needed" column is my estimate: file size plus working memory, at the default 4K context. It rises with context length.

| Model tag | Download size [doc] | Max context [doc] | Capabilities [doc] | Memory needed, 4K context [estimate] | Typical fit [estimate] |
|---|---|---|---|---|---|
| `llama3.2:3b` | 2.0 GB | 128K | tools | ~4 GB | 8 GB laptop |
| `qwen3.5:4b` | 3.3–4.0 GB | 256K | vision, tools, thinking | ~5–6 GB | 8 GB laptop, tight |
| `gemma4:e4b` (default `gemma4`) | 6.6–9.5 GB | 128K | vision, tools, thinking, audio | ~8–11 GB | 16 GB laptop |
| `qwen3.5:9b` (default `qwen3.5`) | 6.6–7.6 GB | 256K | vision, tools, thinking | ~8–10 GB | 16 GB laptop |
| `gemma4:12b` | 7.7–8.0 GB | 256K | as above | ~10 GB | 16 GB laptop |
| `gpt-oss:20b` | 14 GB | 128K | tools, thinking | card: "systems with as little as 16GB memory" [doc] | 16 GB minimum, 24 GB comfortable |
| `qwen3.5:27b` | 17–20 GB | 256K | vision, tools, thinking | ~20–24 GB | 32 GB machine or 24 GB GPU |
| `gemma4:31b` | 19–20 GB | 256K | as above | ~22–26 GB | 32 GB machine or 24 GB GPU |

Sources: https://ollama.com/library/llama3.2 , https://ollama.com/library/qwen3.5/tags , https://ollama.com/library/gemma4/tags , https://ollama.com/library/gpt-oss . Size ranges cover the quantization variants a tag can resolve to.

- One documented data point for context cost: the docs' own `ollama ps` example shows `gemma4:latest` at `9.6 GB`, `100% GPU`, context `131072`. [doc] D/context-length. That is an illustration, not a specification.
- The context window on a card is the model's maximum, not what a laptop can afford. Ollama picks 4K under 24 GiB VRAM precisely because larger contexts cost memory. [doc] D/context-length
- Apple Silicon shares one memory pool between system and GPU; a Windows or Linux laptop with a 4–8 GB discrete GPU offloads the rest to CPU, which is slower ("avoid offloading the model to CPU"). [doc for the quote] D/context-length
- Document size budget: [estimate] a text-heavy PDF page is very roughly 500–800 tokens, and numbered-line framing adds more. A 4K context holds only a few pages; a 30-page chapter needs roughly 32K; a 200-page book exceeds 128K. Speed of processing a 32K prompt on a laptop is [unverified] and is the thing to measure first.

---

## 7. OpenAI-compatible endpoint

- Base URL `http://localhost:11434/v1/`; the client "requires an API key value, but Ollama ignores it". [doc] D/api/openai-compatibility
- Endpoints: `/v1/chat/completions`, `/v1/completions`, `/v1/models`, `/v1/models/{model}`, `/v1/embeddings`, `/v1/responses` (non-stateful only). [doc] same page
- `/v1/chat/completions` supports `response_format`, `tools`, `stream`, `seed`, `temperature`, `max_tokens`, `stop`, `reasoning_effort`. Not supported: `tool_choice`, `logit_bias`, `user`, `n`, image URLs. [doc] same page
- An Anthropic-compatible `/v1/messages` endpoint also exists. [doc] D/api/introduction
- **Gaps that matter here:** no way to set context size per request (section 3), and no pull, delete or show. Model management must use the native API regardless.

---

## 8. Ollama Cloud

**What it is.** Two routes to Ollama-hosted models. [doc] D/cloud, D/api/introduction
1. **Direct hosted API** at `https://ollama.com/api` (native) and `https://ollama.com/v1` (OpenAI-compatible). "No Ollama installation or local server is required."
2. **Through the local Ollama app or server** after sign-in. Cloud models are addressed with a `cloud` tag (`gemma4:cloud`, `gpt-oss:120b-cloud`) on the normal local API. "Cloud models do not need to be downloaded."

**Authentication.** [doc] D/api/authentication
- Direct: an API key from ollama.com/settings/keys in `Authorization: Bearer`. "API keys do not expire."
- Via local server: the student runs `ollama signin` (or signs in through the app); "Ollama then authenticates cloud requests for you", and the app calls `http://localhost:11434` with no key. The app never handles a credential in this route.

**Same API, with differences.** [doc] unless marked
- `/api/chat` works with the same request shape. D/cloud
- Model listing: `GET https://ollama.com/api/tags`. Model names differ by route: direct uses the listed name (`gemma4:31b`), local uses the cloud tag (`gemma4:cloud`). D/cloud
- **Structured output is not supported: "Ollama's Cloud currently does not support structured outputs."** D/capabilities/structured-outputs. This removes the JSON-schema guarantee for line-number citations on cloud models; the app would have to prompt for JSON and validate and retry itself.
- "Creating or deleting models requires a local Ollama server." Pull does not apply. D/api/introduction
- Cloud `/v1/responses` is stateless only, no built-in web search. D/api/openai-compatibility
- Embeddings on cloud: not mentioned either way. [unverified]
- Extra cloud-only endpoints: `GET /api/usage` (requests, tokens, USD by hour or day) and `GET /api/balance` (included and purchased credit). D/api/cloud-usage, D/api/balance
- Extra error codes: `429` rate limit, `502` "when a cloud model cannot be reached". D/api/errors
- Models are retired on a schedule: "Switch models before the retirement date." D/cloud

**Context lengths.** "Cloud models are set to their maximum context length by default." [doc] D/context-length. Card figures: `gemma4:cloud` 256K, `gpt-oss:120b-cloud` 128K. [doc] model cards above. No 4K default trap on cloud, but what happens above the maximum is undocumented. [unverified]

**Pricing and limits.** [doc] https://ollama.com/pricing (fetched 2026-10-12; check before relying on it)
- Usage is "measured in tokens at each model's rates", per million input, cached-input and output tokens. Per-model rates were not captured here.
- Free: $0, starter credits, starter models only, 1 concurrent request; "Add credits to unlock all models."
- Pro: $20/month, $60 of usage credits a month, 3 concurrent requests. Max: $100/month, $300 credits, 10 concurrent. Team: $500/month, $1,000 shared credits.
- Included usage resets monthly and does not roll over. When the request queue is full, requests are rejected.
- Whether the free starter credits cover a realistic study session with full-document prompts is [unverified]; each question re-sends the whole document, and a planted round makes up to four or more calls.

**Data handling for prompts (student documents).** [doc]
- "When using cloud-hosted models, we process your prompts and responses to provide the service but do not store or log that content and never train on it." D/faq
- "this content is not stored beyond the time required to fulfill the request"; "We do not use your inputs or outputs to train any AI models." https://ollama.com/privacy (last updated March 2026)
- Third parties include "cloud infrastructure providers, model inference providers"; "Data may be transferred to and processed in the United States". Privacy policy.
- Pricing FAQ: models hosted primarily in the United States with possible routing to Europe; partners must have "no logging, no training, and zero data retention policies". https://ollama.com/pricing
- An account is required, and "limited usage metadata" without prompt content is collected. D/faq
- Local-only can be enforced: `OLLAMA_NO_CLOUD=1` or `"disable_ollama_cloud": true` in `~/.ollama/server.json`. D/faq
- These are vendor statements, not a data processing agreement. Whether they satisfy a university's rules (and GDPR for EU students, given US processing) is not something the docs settle. [unverified]

**A remote self-hosted Ollama.** The API is the same server at a different base URL: the official libraries take a host setting and work "with either a local server or the hosted API". [doc] D/api/introduction. So a single configurable base URL covers local, host-from-container and a lab or department server, with full model management and structured output. The catch is that the server has no built-in authentication for its local API (section 5); the documented way to expose it is behind a reverse proxy such as Nginx. [doc] D/faq "How can I use Ollama with a proxy server?". Adding an auth header for such a proxy is an app-side feature. Whether the Ollama server can itself require a key from clients (`OLLAMA_AUTH` appears in source) is [unverified].

---

## What this means for the app

1. **Ollama runs on the host, not in our container.** It is the only arrangement with GPU on Mac, and Ollama says so. The install becomes two installs (Docker and Ollama), which weakens the "install Docker once" line agreed in ticket 04. A bundled CPU-only Ollama container is possible as a slow fallback but should not be the default.
2. **The app container needs a configurable Ollama base URL**, defaulting to `http://host.docker.internal:11434`, with `extra_hosts: host.docker.internal:host-gateway` in the compose file for Linux. The same setting later serves a remote server or the cloud.
3. **Avoid telling students to set `OLLAMA_HOST=0.0.0.0`** where possible. On Linux prefer host networking for the app container, or bind Ollama to the Docker bridge address. Test whether Docker Desktop reaches a loopback-bound Ollama on Mac and Windows before writing install steps.
4. **Always send `options.num_ctx` explicitly.** Without it a laptop silently gets 4,096 tokens and the document is cut from the front with a 200 response. This is the single most dangerous behaviour for a tool whose promise is correct citations.
5. **Make overflow a hard error.** Send `shift: false` so an oversized prompt returns HTTP 400 instead of being trimmed. These flags are undocumented, so pin a minimum Ollama version, check `/api/version`, and cover this with a test that sends an oversized prompt and expects a refusal. As a second guard, compare `prompt_eval_count` with the expected size once its cache semantics are confirmed.
6. **The upload size limit depends on the chosen model and the machine**, not on one constant. Read the trained maximum from `/api/show`, cap it by what the machine can hold, and refuse documents that will not fit. This replaces the single fixed limit assumed in ticket 06.
7. **Use the native API, not the OpenAI-compatible one, for the Ollama provider.** Only the native API sets `num_ctx` per request and manages models. Keep the provider interface small (chat with schema, list, show, pull, delete, capability flags) so an OpenAI-style provider can be added later behind it.
8. **Ticket 06's pipeline needs rework for Ollama.** It relied on the Claude citations feature and prompt caching, neither of which exists here. Citations become line numbers returned in a JSON-schema response and verified by code against the stored extraction; the support check stays.
9. **Model catalogue is ours to curate.** There is no local endpoint for browsing downloadable models. Ship a short list (small, medium, large) with sizes, and use `capabilities` and `context_length` from `/api/show` to warn about unsuitable models.
10. **Cloud is a real option for weak hardware but is a different product decision.** It needs an account, costs money past starter credits, sends documents to US-hosted servers, and loses schema-constrained output. Signing in through the local Ollama keeps keys out of the app. Decide it explicitly with the owner; do not treat it as the same code path with a different URL.
11. **Realistic expectation for a student laptop:** an 8 GB machine runs a 3–4B model on a few pages; a 16 GB machine runs a 9–12B model on a chapter. Whether models of that size cite the right lines reliably is untested and belongs in the prototype ticket.

## Not verified

- Everything in section 3 marked [source]: read from code at one commit, never run.
- Runner behaviour with `truncate: false`; whether `prompt_eval_count` includes cached tokens; whether changing `num_ctx` reloads the model.
- Docker Desktop `host.docker.internal` against a loopback-bound host service; Linux bridge reachability.
- AMD and Intel GPU passthrough to containers on Windows.
- All RAM figures except the gpt-oss "16GB" line; all tokens-per-page figures; inference speed on laptops.
- Cloud: embeddings support, per-model rates, size of free credits, behaviour above maximum context, suitability under university or GDPR rules.
- Reliability of schema-constrained output and of small models at citing lines.
