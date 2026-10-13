# 05 — The Hugging Face chat JSON format

Researched 2026-10-12. Sources are official Hugging Face docs and source only. Claims marked **[tested]** were run locally against `datasets` 3.5.0 and `transformers` 4.46.3 (older than the current docs: datasets 4.8.4, transformers 5.19, TRL 1.15). Claims marked **[unverified]** have no primary source behind them.

## 1. There is no single "Hugging Face chat format" spec

There is no standalone specification. What exists is one in-memory convention plus a few dataset-column conventions built on it.

**The message list (the real common denominator).** `apply_chat_template` takes "a list of dictionaries with `role` and `content` keys". "The common roles are" `user`, `assistant`, `system` — a list of common roles, not a closed enum.
Source: https://huggingface.co/docs/transformers/en/chat_templating

- Other roles and keys exist per template: `tool` role with `name`, assistant `tool_calls`, `developer` role and `thinking` key (Harmony), `reasoning_content` (Qwen).
  Sources: https://huggingface.co/docs/transformers/en/chat_templating_writing , https://huggingface.co/docs/trl/en/dataset_formats
- `content` is a string for text chats; for vision it is a list of `{"type": ...}` dicts.
  Source: https://huggingface.co/docs/trl/en/dataset_formats
- `system` is not universal: "Some models support `system` role as well."
  Source: https://huggingface.co/docs/autotrain/en/tasks/llm_finetuning

**Dataset-column conventions wrapping that list:**

| Convention | Shape | Where defined |
|---|---|---|
| `messages` (TRL "conversational language modeling") | `{"messages": [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]}` | https://huggingface.co/docs/trl/en/sft_trainer , https://huggingface.co/docs/trl/en/dataset_formats |
| `prompt` / `completion` (TRL conversational prompt-completion) | two message lists | same |
| ShareGPT-style `conversations` with `from` / `value` | accepted by SFTTrainer, auto-converted: `from`→`role`, `value`→`content`, `conversations`→`messages` | TRL source, `is_conversational_from_value` and `maybe_convert_to_chatml`: https://github.com/huggingface/trl/blob/main/trl/data_utils.py |
| AutoTrain | a column (default name `text`, remappable via `column_mapping`) holding the role/content list | https://huggingface.co/docs/autotrain/en/tasks/llm_finetuning |
| transformers docs example | column called `chat` — the name is arbitrary at that level | https://huggingface.co/docs/transformers/en/chat_templating |

`messages` with `role`/`content` is the one that TRL's SFTTrainer consumes with zero conversion ("the trainer will automatically apply the chat template"), so it is the right target. TRL detects it by a supported key (`messages`, `prompt`, `completion`, `chosen`, `rejected`) whose value is a list whose first element is a dict containing `role` (`is_conversational` in the TRL source above).

The Hub dataset viewer (Data Studio) docs define no chat format. They only list supported file formats and a trace viewer for agent JSONL traces. Whether the viewer renders a `messages` column specially is **[unverified]**.
Sources: https://huggingface.co/docs/hub/en/datasets-viewer , https://huggingface.co/docs/hub/en/datasets-adding

## 2. JSON vs JSONL, per line or per file

- `load_dataset("json", data_files=...)` loads both. The docs: "the most efficient format is to have multiple JSON objects; each line represents an individual row of data" (JSON Lines). A nested wrapper needs `field="data"`.
  Source: https://huggingface.co/docs/datasets/en/loading
- The Hub lists "JSON Lines, JSON (.jsonl, .json)" and says "prefer JSON Lines for nested data".
  Source: https://huggingface.co/docs/hub/en/datasets-adding
- AutoTrain: "JSONL is the preferred format", and it is required when `--chat-template` does the formatting.
  Source: https://huggingface.co/docs/autotrain/en/tasks/llm_finetuning
- So: **one conversation = one row = one JSON object on one line**. A file with a single such line is both valid JSON and valid JSONL.
- **[tested]** All of these load as expected: JSONL, a top-level JSON array of row objects, a single top-level object (compact or pretty-printed, one row), and a wrapper object with `field=`. The single-object and pretty-printed cases rely on the loader's documented "fallback" path, so JSONL is the safe choice.

## 3. Are extra keys tolerated?

**Extra top-level keys (extra columns): yes.**
- `datasets` infers them as ordinary columns. **[tested]** with strings, a list of structs and nested structs.
- TRL's own formats put extra columns next to `messages` (`tools`, `images`).
  Source: https://huggingface.co/docs/trl/en/dataset_formats
- SFTTrainer's tokenize step reads only specific keys and returns only `input_ids` / masks; the Trainer then drops non-signature columns (`remove_unused_columns` defaults to `True`).
  Sources: https://github.com/huggingface/trl/blob/main/trl/trainer/sft_trainer.py (`tokenize_fn`, `_set_signature_columns_if_needed`), https://huggingface.co/docs/trl/en/sft_trainer (SFTConfig signature)
- **Reserved names — do not use for our metadata.** SFTTrainer gives these top-level keys meaning: `prompt` (checked before `messages`, so its presence switches the row to prompt-completion mode), `completion`, `text`, `tools`, `chat_template_kwargs`, `image`, `images`, `conversations`, `input_ids`, `labels`, `assistant_masks`, `completion_mask`. Also `chosen` / `rejected` / `label` for other trainers.
  Source: same `sft_trainer.py` and `data_utils.py`; https://huggingface.co/docs/trl/en/dataset_formats

**Extra per-message keys: tolerated, but with costs.**
- Templates: a chat template is a Jinja program that reads whatever it references on each message; unreferenced keys are simply not rendered. **[tested]** a ChatML template renders byte-identical output with and without extra keys (including `None` values and a nested dict).
  Source for the mechanism: https://huggingface.co/docs/transformers/en/chat_templating_writing
- But templates do read some non-standard keys (`tool_calls`, `name`, `thinking`, `reasoning_content`), so an extra key could collide with one a model's template uses. Sources as in section 1.
- `datasets`: a list of message dicts becomes a list of one struct type. **[tested]** keys present on only some messages (or only some rows) are unioned, and every other message gets that key with `None`. So `planted` on assistant answers would appear as `planted: None` on every user message after loading. This also changes the `messages` feature type away from the plain `{role, content}` struct.
- **[tested]** A key whose JSON type differs between rows (string in one, object in another) fails the load with `DatasetGenerationError`. Missing keys and nulls are fine; polymorphic values are not. This applies to top-level metadata as well. (The current TRL docs mention `Json()` / `on_mixed_types="use_json"` in `datasets` ≥ 4.7 as the escape hatch for arbitrary JSON; not tested here. Source: https://huggingface.co/docs/trl/en/dataset_formats)
- Strict third-party validators rejecting unknown message keys: **[unverified]**, outside the Hugging Face sources.

**Role order matters more than extra keys.** Templates can call `raise_exception(msg)` (documented) and some use it to enforce strict user/assistant alternation. **[tested]** with an alternation-enforcing template: a leading `system` message and two consecutive `assistant` messages both raise `TemplateError`. The pipeline docs also say "most models don't support multiple consecutive assistant messages". Which specific models enforce this is **[unverified]** here.
Sources: https://huggingface.co/docs/transformers/en/chat_templating_writing , https://huggingface.co/docs/transformers/en/chat_templating

## 4. Recommendation for our export

**File:** `session-<id>.jsonl`, UTF-8, exactly one line: one JSON object for the session. Concatenating exports from several sessions gives a multi-row dataset with no conversion.

**Shape:**
- `messages`: plain `[{role, content}]` only, roles `user` and `assistant` only, strictly alternating, starting with `user`. No extra keys on messages.
- All metadata in sibling top-level keys: scalar session fields plus a `rounds` list, each round pointing at its messages by index.
- Every key always present with a fixed type; use `null` or `[]` when there is no value. No key from the reserved list above.

Example (pretty-printed here; written on one line in the file):

```json
{
  "messages": [
    {"role": "user", "content": "What does the mitochondrion do?"},
    {"role": "assistant", "content": "It stores the cell's DNA."},
    {"role": "user", "content": "Verdict: wrong"},
    {"role": "assistant", "content": "Well caught, that answer was planted. Paraphrase the cited passage."},
    {"role": "user", "content": "It makes most of the cell's ATP."},
    {"role": "assistant", "content": "Correct."}
  ],
  "session_id": "2026-10-12T14-03-11",
  "schema_version": 1,
  "source_document": "cell-biology.pdf",
  "correct_probability": 0.6,
  "rounds": [
    {
      "question_index": 0,
      "answer_index": 1,
      "planted": true,
      "plant_kind": "error",
      "verdict": "wrong",
      "citation": {"page": 12, "quote": "Mitochondria produce most of the cell's ATP."},
      "paraphrases": [
        {"attempt_index": 4, "grading_index": 5, "passed": true}
      ],
      "model_answer_shown": false
    }
  ]
}
```

Loads with `load_dataset("json", data_files="session-*.jsonl")`; `ds[0]["messages"]` goes straight into `tokenizer.apply_chat_template` or `SFTTrainer`. **[tested]** this shape, including a second row with `citation: null` and `paraphrases: []`.

**Why not per-message keys:** they work, but they null-pad every message, change the `messages` struct type, and risk colliding with keys templates read. A sibling `rounds` list keeps `messages` identical to the documented shape and still carries everything.

## 5. Consequences for the app design

- **Alternation.** The round must serialize to strictly alternating turns. Two points in the round rules produce back-to-back system output: the feedback plus the paraphrase request, and the third failed grading plus the model answer. Each pair must be one assistant message. A "not covered" reply is a normal user/assistant pair with no entry in `rounds`.
- **Verdict as a user turn.** The verdict is a button click, not typed text, but it must appear as a `user` message to keep alternation; the canonical value lives in `rounds[].verdict`.
- **System prompt.** Keep the Q&A prompt out of `messages` (not every template accepts `system`, and it contains the planting mechanics); if wanted, store it as a top-level string such as `qa_prompt`. This is a design choice, not something the sources dictate.
- **Planted answers are in `messages` verbatim.** Anyone fine-tuning on the raw export trains on deliberately wrong answers. The flag to filter on is `rounds[].planted`; the docs for the export should say so.
- **Type discipline.** `citation` is always an object or `null`, `page` always an integer, and so on. One polymorphic field breaks loading of the combined dataset on the tested version.
