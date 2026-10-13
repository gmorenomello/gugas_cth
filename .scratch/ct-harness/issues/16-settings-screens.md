# What the settings and prompt-editor screens contain

Type: grilling
Status: resolved

## Question

How are the settings laid out and guarded? Settings known so far: Ollama address and optional API key (with the off-machine notice), model for everything with per-job override, model download from the shipped list or by name, reading length beside the model's maximum, default probability, own-words threshold, the Q&A prompt and the report prompt with restore-default. Decide: grouping, which settings a student sees by default versus under "advanced", how the fixed (non-editable) part of each prompt is shown, how an edited prompt is validated, and what happens to open sessions when a setting changes.

## Answer

Decided with the owner, 2026-10-13.

**Sections**
- Connection: Ollama address, optional API key, a live status line (reachable or not, Ollama version), and the notice when the address is off the student's machine.
- Models: model picker, downloads, per-job overrides, reading length.
- Study: default share of correct answers, own-words threshold.
- Prompts: the Q&A prompt and the report prompt.

**Default versus advanced**
- Shown by default: the model, the probability, the two prompts.
- Under "Advanced" in their sections: address and key, per-job overrides, reading length, own-words threshold.

**Probability**
- A slider labelled "Share of correct answers", 0% to 100% in steps of 5, default 60%. Both ends are allowed.

**Prompts**
- The fixed part of each prompt is shown read-only and collapsed under "What the system always adds", next to the editable box.
- The student's Q&A prompt is used only in the call that produces the correct answer, which runs before planting is decided. It never reaches the planting, checking or grading calls, so it cannot reveal which answers are planted.
- The report prompt is used only in the report call.
- Feedback messages after a verdict are fixed text.
- Validation: a length limit; an empty box means the default. No test-run button. "Restore default" per prompt.

**Changing settings with a session open**
- Probability, prompts and threshold apply to new sessions only, and the screen says so.
- Model and reading length apply at once. The open session shows a notice if its mode switched between full text and search.

**First run and access**
- A two-step setup before the home screen: check the connection to Ollama, then pick or download a model.
- Afterwards settings open from a gear icon in the top bar, including during a session.

**Shipped model list**
- A small file in the app, updated with releases: DeepSeek V4 Flash as the default suggestion and gemma4 as the smaller option that passed the prototype, each with its download size. DeepSeek V4 Flash is untested on this pipeline.

**Reset**
- "Reset all settings" with a confirmation. It does not touch sessions.
