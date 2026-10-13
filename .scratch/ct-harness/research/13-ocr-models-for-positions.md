# Research: can Qwen Omni or GLM-OCR supply line positions?

Ticket: [../issues/13-ocr-models-for-positions.md](../issues/13-ocr-models-for-positions.md)
Researched 2026-10-12 from primary sources (vendor model cards, repos, docs, technical report, Ollama library). Nothing was run locally; no model was tested on a real PDF.

How to read the evidence labels:

- **[raw]** read directly from the file or API response at the URL.
- **[summarised]** read through a page-summarising fetch tool; the wording may be paraphrased. Treat as slightly weaker.
- **[user report]** posted on the vendor's issue tracker by a user, not confirmed by a maintainer.
- **[unverified]** not established from a primary source.

## Short answer

- Neither model should replace text-layer extraction for ordinary digital PDFs.
- Neither model gives per-line boxes. GLM-OCR's pipeline gives region (paragraph, table, formula) boxes that come from a separate layout detector, not from the OCR model. Qwen Omni has no documented document-layout output at all.
- GLM-OCR could make scanned PDFs readable with a paragraph-sized highlight, but the text would be a model's reading of the page, not verified text, so it cannot meet "the cited text is what is really on the page". Keep refusing scanned PDFs in version one.

## Which models the names refer to

### "GLM-OCR": unambiguous

One model: `zai-org/GLM-OCR` from Zhipu AI / Z.ai, with an official SDK (`glmocr`).

- Model card: https://huggingface.co/zai-org/GLM-OCR [raw]
- Repo and SDK: https://github.com/zai-org/GLM-OCR [raw]
- Technical report: https://arxiv.org/abs/2603.10910 (v2, 16 Mar 2026) [raw]

### "Qwen Omni": ambiguous, a family

Alibaba's Qwen team uses "Omni" for its any-to-any models (text, image, audio, video in; text and speech out). Today the name covers:

| Generation | Models | Weights published? | Source |
|---|---|---|---|
| Qwen2.5-Omni | 3B, 7B (plus AWQ and GPTQ quantised 7B) | Yes | https://huggingface.co/api/models?author=Qwen&search=Omni [raw] |
| Qwen3-Omni | 30B-A3B Instruct, Thinking, Captioner | Yes | same listing [raw]; https://github.com/QwenLM/Qwen3-Omni |
| Qwen3.5-Omni | `qwen3.5-omni-plus`, `qwen3.5-omni-flash` | No weights in the Qwen Hugging Face organisation; documented only as Alibaba Cloud Model Studio API models | listing above [raw]; https://www.alibabacloud.com/help/en/model-studio/qwen-omni [summarised] |
| Qwen3.8-Omni | `qwen3.8-omni-flash` | Same: API only as far as the docs show | https://www.alibabacloud.com/help/en/model-studio/qwen-omni [summarised] |

The Hugging Face listing for the Qwen organisation returned exactly seven Omni repositories, all Qwen2.5-Omni or Qwen3-Omni. So "Qwen Omni, run locally" can only mean Qwen2.5-Omni (3B or 7B) or Qwen3-Omni-30B-A3B. The newer generations are cloud API only. Release dates of 3.5 and 3.8 are [unverified]; only secondary sources gave them.

These are speech-and-video assistants. The document-specialised Qwen line is Qwen-VL, a different family, which the owner did not ask about and which was not researched here.

## GLM-OCR

### What it is

- "A multimodal OCR model for complex document understanding": CogViT visual encoder, a connector, and a GLM-0.5B language decoder. It is generative: it writes the text token by token from the image. https://github.com/zai-org/GLM-OCR/blob/main/README.md [raw]
- Size: the card and report say 0.9B parameters (0.4B encoder + 0.5B decoder). https://arxiv.org/html/2603.10910 [raw]. The Hugging Face metadata for the published weights reports 1,325,258,240 parameters in BF16. https://huggingface.co/api/models/zai-org/GLM-OCR [raw]. The two figures disagree; the source of the difference is [unverified].
- The full system is two stages: PP-DocLayout-V3 (a separate PaddlePaddle layout detector) finds regions, then GLM-OCR recognises each cropped region in parallel. README, as above [raw].

### Output form

- The SDK returns Markdown and JSON (`output_format: both` by default). https://github.com/zai-org/GLM-OCR/blob/main/glmocr/config.yaml [raw]
- JSON is a list per page of regions with `index`, `label`, `content`, `bbox_2d`. Example: https://github.com/zai-org/GLM-OCR/blob/main/examples/result/paper/paper.json [raw]
- The content is rewritten, not transcribed character for character: formulas become LaTeX, tables become HTML or Markdown, bullets are reformatted, adjacent text blocks are merged (`enable_merge_text_blocks`, `enable_format_bullet_points`, `enable_merge_formula_numbers`, all on by default). `config.yaml` and `paper.json`, as above [raw]. In the example a plain sentence comes back as `Put $ Q= x_{1}^{2}+\cdots+x_{n}^{2} $`.
- Called on its own (for example `ollama run glm-ocr "Text Recognition: ./image.png"`) the model returns text only, with no boxes. It accepts three fixed prompts: `Text Recognition:`, `Table Recognition:`, `Formula Recognition:`. `config.yaml` [raw]; https://ollama.com/library/glm-ocr [raw]. (The Ollama page lists the third as "Figure Recognition".)

### Bounding boxes and granularity

- Boxes exist, at **region level only**: paragraph, title, table, formula, image and similar. `bbox_2d` is `[x1, y1, x2, y2]` normalised to 0-1000 of the page image, with an optional polygon. https://github.com/zai-org/GLM-OCR/blob/main/glmocr/layout/layout_detector.py and `glmocr/utils/image_utils.py` [raw]
- The boxes come from PP-DocLayout-V3, not from GLM-OCR. The technical report describes the layout stage as splitting the page into "semantically coherent regions (e.g., paragraphs, tables, formulas)". https://arxiv.org/html/2603.10910 [summarised]
- **No line or word boxes, and none planned.** A user asked for word-level and line-level boxes; a repo collaborator answered that the region boxes exist to split the page into pieces a small model can handle, that finer boxes would cost too much time, that this is "not in our model plans for now", and recommended a separate OCR tool or post-processing inside each region. https://github.com/zai-org/GLM-OCR/issues/151 [raw, translated from Chinese]
- By default the SDK **discards** these region types entirely: header, footer, page number, footnote, aside text, reference, header image, footer image (`label_task_mapping.abandon`). `config.yaml` [raw]. This is configurable, but it is the opposite of the decision in ticket 06 that headers, footnotes and captions count as paragraphs.

### Published accuracy

All figures are the vendor's own.

- OmniDocBench v1.5: overall 94.62, reported as first among the models compared. Text edit distance 0.040 (lower is better; PaddleOCR-VL-1.5 scores 0.035). Table TEDS 93.96. https://arxiv.org/html/2603.10910 [raw]
- Also stated in the report: 94.0 on OCRBench (Text), 96.5 on UniMERNet, 85.2 on PubTabNet. Same URL [raw]
- Speed: 1.86 pages per second for PDFs, 0.67 images per second, "single replica, single concurrency"; the hardware is not named. https://huggingface.co/zai-org/GLM-OCR [raw]
- **Accuracy against a PDF's own text layer: no source publishes this.** OmniDocBench scores are against human annotations of page images. A text edit distance of 0.040 is not zero, so the output differs from the reference on the benchmark; how it would compare with the text layer of the owner's PDFs is [unverified] and would need a test.

### Licence

- Model: MIT. SDK code: Apache 2.0. PP-DocLayout-V3: Apache 2.0. The README asks users to comply with both. https://github.com/zai-org/GLM-OCR/blob/main/README.md [raw]; https://huggingface.co/PaddlePaddle/PP-DocLayoutV3 [raw]
- All three are permissive. Compare PyMuPDF in ticket 02, which is AGPL.

### Ollama

- In the official library: `glm-ocr`, tags `latest` (2.2 GB), `bf16` (2.2 GB), `q8_0` (1.6 GB), text and image input. https://ollama.com/library/glm-ocr [raw]
- Ollama serves only the recognition model. To get boxes, the `glmocr` SDK must also run locally: it does the PDF-to-image step and the layout detection, and calls Ollama's `/api/generate` for each region (`api_mode: ollama_generate`). https://github.com/zai-org/GLM-OCR/blob/main/examples/ollama-deploy/README.md [raw]
- The vendor's own guidance: Ollama for testing, personal use and CPU-only; vLLM or SGLang for production "for better performance and stability". Same URL [raw]
- Known Ollama problems on the vendor tracker: the model repeats its output unless a stop sequence is set, attributed by a commenter to an end-of-text token not recognised in the Ollama build (https://github.com/zai-org/GLM-OCR/issues/220 [user report]); and on a 6 GB GPU through Ollama only the first line of a page was returned while CPU returned the full text, which a Zhipu member redirected to the Ollama community (https://github.com/zai-org/GLM-OCR/issues/194 [raw]).

### Hardware

- No minimum is published. The weights are about 2.2 GB. The layout detector can run on CPU (`--layout-device cpu`). README [raw]
- Apple Silicon: supported through mlx-vlm, macOS 14 or later, but it needs **two separate Python environments** because mlx-vlm and the SDK pin conflicting `transformers` versions. https://github.com/zai-org/GLM-OCR/blob/main/examples/mlx-deploy/README.md [raw]
- Real memory use and speed on the owner's machine are [unverified].

### Does it invent text?

Supported by primary sources for this model, in three strengths:

1. The vendor's report says small models "are highly susceptible to hallucinations and repetitive generation when processing documents with complex layouts", and presents the layout stage as something that "reduces hallucination risks". It reduces the risk; it does not claim to remove it. https://arxiv.org/html/2603.10910 section 2.1 [raw]
2. The report's limitations: layout errors propagate to recognition; reading order can be wrong on irregular multi-column pages; "As a generative model, GLM-OCR may exhibit minor stochastic variation in formatting behaviors, particularly in line breaks and whitespace handling ... strict formatting guarantees cannot be fully ensured"; quality degrades on low-resolution or distorted pages, dense tables, complex formulas, and under-represented languages. Same URL, sections 6.1 to 6.3 [raw]
3. A concrete case on the vendor's tracker: on a real invoice table, with the SDK's default settings and temperature 0, the output contained an extra row reading "missing in table" that is nowhere on the page. The commenter reports this as byte-identical across repeated runs on two engines (mlx-vlm and vLLM), and that lowering `repetition_penalty` from the default 1.1 to 1.05 removed it. The original poster of the same issue reports two real rows missing from the output. Open, no maintainer response seen. https://github.com/zai-org/GLM-OCR/issues/240 and https://github.com/zai-org/GLM-OCR/pull/244 [user report]

Item 3 is the important one for this product: a default-configured run produced fluent text that was not on the page, deterministically, so re-running would not catch it.

## Qwen Omni

### What it is

- Qwen3-Omni: a "natively end-to-end, omni-modal LLM" taking text, images, audio and video and returning text and speech. https://github.com/QwenLM/Qwen3-Omni [summarised]; https://huggingface.co/Qwen/Qwen3-Omni-30B-A3B-Instruct [raw]
- It is a general assistant, not a document parser. There is no PDF pipeline, no layout stage, no SDK that returns page structure.

### Output form

- Free text, whatever the prompt asks for. The official OCR cookbook shows it transcribing a handwritten card as plain lines and a formula as LaTeX. https://github.com/QwenLM/Qwen3-Omni/blob/main/cookbooks/ocr.ipynb [raw]
- No documented Markdown-with-layout or structured document output. Whether a prompt could make it emit one reliably is [unverified].

### Bounding boxes and granularity

- It can emit boxes for **objects** when asked: the grounding cookbook returns JSON such as `{"bbox_2d": [228, 825, 388, 967], "label": "bird"}`. https://github.com/QwenLM/Qwen3-Omni/blob/main/cookbooks/object_grounding.ipynb [raw]
- These boxes are text the model generates, not measurements. Nothing in the cards or cookbooks shows boxes for text lines, paragraphs or page layout. Per-line text boxes from Qwen Omni are [unverified] and undocumented.
- Qwen2.5-Omni publishes grounding scores for objects (RefCOCO val 90.5 for 7B), again not for text. https://huggingface.co/Qwen/Qwen2.5-Omni-7B [raw]

### Published accuracy

- Qwen2.5-Omni-7B: DocVQA test 95.2, TextVQA val 84.4, ChartQA 85.3, OCRBench_V2 (English) 57.8. Qwen2.5-Omni-3B: 93.3, 79.8, 82.8, 51.7. https://huggingface.co/Qwen/Qwen2.5-Omni-7B [raw]
- Qwen3-Omni: ChartQA test 86.8 (Instruct), 89.5 (Thinking); AI2D 85.2 and 86.1. No DocVQA or OCRBench figure on the page. https://github.com/QwenLM/Qwen3-Omni [summarised]
- These are question-answering benchmarks: can the model answer a question about a document image. None measures transcription fidelity or position accuracy. No OmniDocBench figure was found for any Qwen Omni model. Accuracy against a PDF text layer is [unverified].

### Licence

- Qwen2.5-Omni-7B and Qwen3-Omni-30B-A3B: Apache 2.0 (card metadata reads `license: other`, `license_name: apache-2.0`). https://huggingface.co/Qwen/Qwen2.5-Omni-7B and https://huggingface.co/Qwen/Qwen3-Omni-30B-A3B-Instruct [raw]
- Qwen3.5-Omni and Qwen3.8-Omni: no published weights found, so no open licence applies; they are paid API models. Their licence terms were not researched.

### Ollama

- Not in the official library. `ollama.com/library/qwen3-omni`, `/qwen2.5-omni` and `/qwen3.5-omni` all return 404. [raw]
- A library search for "omni" returns only user uploads with Omni in the name (for example an "abliterated" Qwen3-Omni 30B), none from Alibaba or Ollama. https://ollama.com/search?q=omni [summarised]. Whether those uploads work for images is [unverified]; they are not a sound base for a product.
- The Qwen3-Omni repo documents Transformers, vLLM and the DashScope API; it does not mention Ollama. https://github.com/QwenLM/Qwen3-Omni [summarised]

### Hardware

Vendor's "theoretical minimum" GPU memory, BF16, measured on short video input (no image-only figure is given):

| Model | 15 s video |
|---|---|
| Qwen2.5-Omni-3B | 18.38 GB |
| Qwen2.5-Omni-7B | 31.11 GB |
| Qwen3-Omni-30B-A3B-Thinking | 68.74 GB |
| Qwen3-Omni-30B-A3B-Instruct | 78.85 GB |

Sources: https://huggingface.co/Qwen/Qwen2.5-Omni-7B and https://huggingface.co/Qwen/Qwen3-Omni-30B-A3B-Instruct [raw]. The Qwen2.5 card adds that real use is "typically at least 1.2 times higher". Turning off speech output saves about 2 GB (2.5) or 10 GB (3). Memory for a single page image would be lower, by how much is [unverified].

### Does it invent text?

No primary source addresses transcription hallucination for Qwen Omni either way. As a general-purpose generative model the concern applies in principle: **general concern, unverified for these models.** The only related vendor statement found is prompt guidance in the API docs to "transcribe verbatim only when the content is clear enough", which concerns video description. https://www.alibabacloud.com/help/en/model-studio/qwen-omni [summarised]

## Comparison against what the product needs

| Need | Text layer (current plan) | GLM-OCR pipeline | Qwen Omni |
|---|---|---|---|
| Text is what the file contains | Yes, by construction | No: a model's reading, rewritten to Markdown/LaTeX | No: a model's reading |
| Box per line | Yes (ticket 02) | No, region only; maintainers decline to add | Not documented |
| Box per paragraph | Yes (heuristic grouping) | Yes, from the layout detector | Not documented |
| Headers, footnotes kept | Yes | Dropped by default | n/a |
| Same result every run | Yes | Vendor says formatting can vary | Unverified |
| Works on scanned pages | No | Yes | Yes, text only |
| Runs via Ollama | n/a | Recognition model yes; boxes need the SDK too | No official model |
| Fits a normal laptop | Yes | Probably (2.2 GB weights), unverified | 3B needs about 18 GB GPU memory; larger models far more |

## Judgment

### (a) Replace text-layer extraction for ordinary digital PDFs: no, for both

- A digital PDF already contains its exact characters and their positions. Reading them is lossless. Any vision model replaces that with a guess that is usually right. The guarantee in ticket 06 ("passages are verbatim text from the stored extraction") is only worth something if the stored extraction is the page; with OCR it becomes "verbatim from what a model thought the page said".
- GLM-OCR also fails the mechanics: no line boxes (the citation unit in tickets 02 and 06 is the line), text rewritten into Markdown and LaTeX, headers and footnotes dropped by default.
- Qwen Omni fails earlier: no layout output, no official Ollama model, and heavy hardware for a job a small library does instantly.
- There is no upside to trade against this for digital PDFs. The one real weakness of text-layer extraction found in ticket 02 (paragraph grouping and multi-column order are heuristic) is not fixed by these models with any guarantee; GLM-OCR's own report lists imperfect reading order on irregular multi-column pages as a limitation.

### (b) Add support for scanned PDFs: not Qwen Omni; GLM-OCR only as a visibly weaker mode, and not in version one

- Qwen Omni: no. It gives no usable positions, so there would be nothing to highlight.
- GLM-OCR: it would make a scanned PDF answerable and give a highlight the size of a paragraph, table or formula. That is a real capability, permissively licensed and small enough to be plausible locally. But it breaks both halves of the requirement:
  - **Exact place.** The highlight would be a block, not lines. "Page 4, paragraph 3" could be honoured; "lines 12 to 14" could not without a second tool to find lines inside each block, which the maintainers themselves point to.
  - **Text really on the page.** The vendor says the layout stage reduces hallucination, not that it removes it, and the tracker holds a reproducible case of an invented table row under default settings. The app's support check (ticket 06) compares the answer with the stored text, so it cannot notice that the stored text itself is wrong. The student would see a highlight over a real region whose real words differ from what the answer was built on.
- So ticket 02's conclusion stands: refuse scanned PDFs in version one. If the owner later wants them, the honest shape is a separate, labelled mode ("read by OCR, may contain reading errors, highlights whole paragraphs") in which the student checks the answer against the page image itself. That is a product decision, not a technical one.
- Not researched here: classical OCR engines that return word and line boxes (ticket 02 notes PyMuPDF has an OCR hook). If scanned support is ever wanted with line-level highlights, that is the direction to investigate first, since line boxes are what GLM-OCR's maintainers say it will not provide.

## What was not established

- No model was run. Every accuracy and speed figure is the vendor's.
- No measurement exists of either model against a PDF text layer.
- Memory and speed on the owner's hardware are unknown.
- The hallucination case for GLM-OCR is a user report, not acknowledged by the maintainers.
- Whether Qwen Omni can be prompted into returning text-line boxes was not tested and is not documented.
- Qwen-VL and dedicated Qwen OCR models were out of scope.
