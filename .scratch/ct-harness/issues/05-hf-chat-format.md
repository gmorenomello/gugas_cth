# The exact shape of the Hugging Face chat JSON format

Type: research
Status: resolved

## Question

What exactly is the Hugging Face chat format for a conversation file (messages list with role/content, JSON vs JSONL, the wrapping key), as defined by the datasets / transformers chat-template docs? Are extra per-message fields (planted flag, verdict, citation) tolerated by the loaders and chat templates, or must metadata live in a sibling top-level field?

## Answer

Researched 2026-10-12 against the Hugging Face docs and source, plus local tests on `datasets` 3.5.0 / `transformers` 4.46.3.

- There is no single spec. The common denominator is a list of `{"role", "content"}` dicts (roles `user`, `assistant`, often `system`). The dataset convention that TRL's SFTTrainer takes with no conversion is a `messages` column; ShareGPT-style `conversations` with `from`/`value` is a second convention that TRL auto-converts.
- JSON and JSONL both load; JSONL (one conversation per line) is what the datasets, Hub and AutoTrain docs prefer.
- Extra top-level keys are fine: they become ordinary columns and trainers drop them. Avoid names TRL gives meaning to (`prompt`, `completion`, `text`, `tools`, `images`, `chat_template_kwargs`, `conversations`).
- Extra per-message keys do not break templates or loading, but `datasets` pads every message with those keys as `None`, and they can collide with keys templates read. A value whose type varies between rows fails the load.
- Decision: export `session-<id>.jsonl` with one line holding one object. `messages` stays plain role/content, `user` and `assistant` only, strictly alternating. Planted flag, verdict, citation and paraphrase grading live in a sibling top-level `rounds` list that points at messages by index, with fixed types and `null` for missing values.
- Design consequence: some chat templates reject consecutive assistant turns or a `system` turn, so feedback plus paraphrase request (and failed grading plus model answer) must each be one assistant message, the verdict click becomes a user turn, and the Q&A prompt stays out of `messages`.
- Planted wrong answers sit in `messages` verbatim; anyone training on the export must filter on `rounds[].planted`.

Findings, sources and example: [../research/05-hf-chat-format.md](../research/05-hf-chat-format.md)
