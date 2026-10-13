# Whether vision OCR models can supply line positions

Type: research
Status: resolved

## Question

The owner asked whether Qwen Omni or GLM-OCR could do the PDF extraction instead of a text-layer library. For each: what does it output (plain text, markdown, layout with bounding boxes), does it give per-line or per-block coordinates, how accurate is its text against a PDF's own text layer, is it available through Ollama, and what hardware does it need? Could either make scanned PDFs usable while keeping citations that point at an exact, highlightable place on the page?

## Answer

Researched 2026-10-12 from primary sources; nothing was run locally. Full findings: [../research/13-ocr-models-for-positions.md](../research/13-ocr-models-for-positions.md)

- Neither model gives per-line boxes. Keep text-layer extraction for digital PDFs and keep refusing scanned PDFs in version one.
- "GLM-OCR" is one model (Zhipu / Z.ai, MIT, about 1B parameters, 2.2 GB, in the Ollama library). Its SDK returns Markdown plus JSON regions with a box each, but the boxes are paragraph, table or formula sized and come from a separate layout detector (PP-DocLayout-V3). A maintainer has said line and word boxes are not planned.
- GLM-OCR rewrites text (LaTeX, Markdown, merged blocks) and drops headers, footers, footnotes and page numbers by default. Through Ollama alone it returns text with no boxes; boxes need the SDK running beside it.
- "Qwen Omni" is ambiguous: a family of speech-and-video assistants. Only Qwen2.5-Omni (3B, 7B) and Qwen3-Omni-30B have published weights (Apache 2.0); 3.5 and 3.8 are cloud API only. None is in the official Ollama library, none has a document-layout output, and the smallest lists about 18 GB of GPU memory.
- Accuracy: GLM-OCR reports 94.62 on OmniDocBench v1.5 (text edit distance 0.040), self-reported. Qwen Omni publishes only question-answering scores (DocVQA 95.2 for 2.5-Omni-7B). Nobody publishes accuracy against a PDF's own text layer.
- Invented text: the GLM-OCR report says small models are prone to hallucination and that its layout stage reduces the risk; a user report on the vendor tracker shows a made-up table row produced identically on every run with default settings. For Qwen Omni this is a general concern, unverified.
- Scanned PDFs with GLM-OCR would be possible only as a weaker, labelled mode: paragraph-sized highlight over text that is a model's reading, which the support check cannot detect as wrong. That is a product decision for the owner, not for version one.
