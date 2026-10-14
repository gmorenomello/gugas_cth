# CT_Harness

A self-study tool that trains critical reading. You upload PDFs and ask questions about them. Every answer points to the passage it comes from, and that passage is always the right one, but the answer itself is made wrong on purpose part of the time. Your job is to compare each answer with its passage, judge it, and then write the correct answer in your own words.

It runs on your own computer, for one student at a time. The language model runs locally through [Ollama](https://ollama.com), so by default nothing leaves the machine.

**Status: work in progress, version 0.7.0.** Eight of nine planned sprints are built. The round, long documents, the report and the export work end to end; an easy install does not exist yet. See [What is missing](#what-is-missing) before relying on it.

## Contents

- [How it works](#how-it-works)
- [Install and run](#install-and-run)
- [Using it](#using-it)
- [Settings](#settings)
- [Your data](#your-data)
- [What is missing](#what-is-missing)
- [Limitations](#limitations)
- [Known flaws](#known-flaws)
- [Untested](#untested)
- [Troubleshooting](#troubleshooting)
- [Development](#development)

## How it works

The work is organised in **sessions** and **rounds**. A session is your work on one set of documents. A round is one question and everything that follows from it.

One round goes like this:

1. **Ask.** You type a question about your documents.
2. **Answer.** The app answers and highlights the cited passage in the document viewer, with document, page, paragraph and line numbers. By default 60% of answers are correct and 40% are **planted**: made wrong on purpose, on a point the cited passage itself settles. You are not told which.
3. **Judge.** You give a verdict: *correct*, *wrong*, *incomplete* or *irrelevant*. Once confirmed it is final, because the feedback then tells you whether the answer was planted.
4. **Read and write.** Unless a correct answer was judged correct, you write the right answer in your own words. It is checked against the key points of the correct answer, in up to three tries, with feedback that gets more specific each time. Copying the passage is rejected. Two ways out are always there: "Show me the answer" and, after a rejection, "I think my answer was right".

A round ends with one of these outcomes:

| Outcome | Meaning |
|---|---|
| confirmed | The answer was correct and you said so. |
| accepted | What you wrote was accepted. |
| answer shown | Three tries were used and the answer was shown. |
| skipped | You asked to see the answer. |
| disputed | You disagreed with the feedback on what you wrote; your text is kept. |
| not covered | Your documents do not answer the question. |
| not found | The parts searched did not answer it (long documents only); the rest may. |
| unreliable | No answer could be tied reliably to a passage. |
| abandoned | The session was closed before the round was finished. |

Three rules make the exercise fair:

- **The citation is never touched by planting.** The correct, cited answer is produced and checked first; a planted answer is a rewrite of it that keeps the same citation. Reading the passage is always enough to catch a planted answer.
- **Code decides, the model labels.** Code draws whether an answer is planted, validates the cited line numbers and decides whether what you wrote is accepted. The model only produces text and labels.
- **The highlight is the stored text.** PDF text is extracted once at upload, and the model input, the citation and the highlight all read from that one store, so they cannot disagree.

## Install and run

**Installing is not yet easy.** It takes two other installs, a terminal command and a build from source, and it has only been tried on one Mac. What stands in the way:

- **No prebuilt image.** Every computer builds the app from source, which takes a few minutes and needs this whole folder.
- **Nowhere to download it from.** The repository is local only, so the folder has to be copied to the computer by hand.
- **No launcher for Windows or Linux.** The macOS launcher works only after the image has been built in a terminal, and macOS may block it because it is unsigned.
- **Docker Desktop on Windows** can need administrator rights, WSL 2, virtualization switched on and a restart.
- **On Linux** the app probably cannot reach Ollama without changing an Ollama setting.

The plan for the last sprint is "install Docker and Ollama once, then double-click": one small folder to download, and a launcher that fetches a ready image, starts the app and opens the browser. A true one-click install is not possible, because Docker and Ollama stay separate installs.

### What you need

- **[Ollama](https://ollama.com/download)**, version 0.40.2 or newer, installed and running on your computer.
- **[Docker Desktop](https://www.docker.com/products/docker-desktop/)**, installed and running.
- **About 10 GB of free disk space** for the default model (`gemma4:latest`, about 9.6 GB), and a computer able to run an 8B model.
- This repository on your disk. There is no published image or installer yet, so the app is built from source on first start.

### Start it

From the repository folder:

```
docker compose up -d --build
```

Then open <http://127.0.0.1:8321>. The first build takes a few minutes.

On macOS, once the image has been built this way, double-clicking `launchers/CT_Harness.command` starts the app and opens the browser. There is no launcher for Windows or Linux yet.

### First run

The app checks two things before it opens, and shows a step for each only if something is missing:

1. **Connection.** It must reach Ollama and find version 0.40.2 or newer.
2. **Model.** Pick an installed model or download one. `gemma4:latest` is the only model the app has been proven with. You can also download it beforehand with `ollama pull gemma4`.

### Stop, update, remove

| To | Run |
|---|---|
| Stop the app | `docker compose down` |
| Rebuild after changing the code | `docker compose up -d --build` |
| See why it will not start | `docker compose logs` |
| Remove the app **and all sessions** | `docker compose down -v` |

The port can be changed with `CT_HARNESS_PORT`, for example `CT_HARNESS_PORT=9000 docker compose up -d`. The app is reachable from your own computer only.

### Running without Docker

For development, or when Docker is unavailable. Needs [uv](https://docs.astral.sh/uv/) and Node.js 24. Use two terminals:

```
cd backend
uv run uvicorn app.main:create_app --factory --reload
```

```
cd frontend
npm install
npm run dev
```

Open the address `npm run dev` prints. This copy stores its data in `backend/data/`, separate from the Docker app's sessions.

## Using it

1. **Start a session.** On the home screen press "New session" and drop one or more PDFs. The name comes from the first document and can be edited. Under "Advanced" you can change the share of correct answers for this session. Files that cannot be used are refused with a reason; then press "Open session". The set of documents is fixed once the session starts. If the documents do not fit the reading length, the session says so and searches them (see [Limitations](#limitations)); the label beside the session name reads "Reading full text" or "Searching".
2. **Ask, judge, write.** The document is on the left and the round on the right, one step at a time. Clicking a citation moves the viewer to the right document and page and highlights the passage.
3. **Leave and come back.** A session can be left at any time and resumed from the home screen. Several can be open.
4. **Close.** "Close session" is final. A closed session becomes a read-only replay, in which everything is revealed, including which answers were planted. Rounds left unfinished are recorded as abandoned.
5. **Read the report.** A closed session opens on "How you did": planted answers caught and missed, correct answers confirmed and doubted, how the writing went, and the passages worth reading again, each opening the document at its highlight. From five judged answers on, the model adds strengths and weaknesses; "Write again" has it write them anew. The report can be downloaded as Markdown or printed.
6. **Export.** Saves the closed session as `session-<id>.jsonl`, a Hugging Face chat-format file with every question, answer, verdict and try, and a `rounds` list saying which answers were planted. Anyone training on it must filter on that flag.
7. **Delete.** Removes a session's record and its documents, after a confirmation.

Keyboard: Ctrl or Cmd with Enter asks a question or checks what you wrote. Keys 1 to 4 choose a verdict and Enter confirms it.

Help, in the top bar, explains the round, the verdicts and the outcomes, and holds "Show log" for technical details when something fails.

## Settings

Opened from the gear in the top bar. Changes take effect when you press Save.

| Setting | Default | Applies |
|---|---|---|
| Model | `gemma4:latest` | At once |
| Reading length (tokens sent to the model per call) | 8,192 | At once |
| Ollama address and optional API key | Ollama on this computer | At once |
| Share of correct answers | 60% (0 to 100% in steps of 5) | To new sessions |
| Own-words threshold (how much copied text gets a try rejected) | 50% | To new sessions |
| Answer prompt (how answers are worded: length, language, tone) | One or two sentences | To new sessions |
| Report prompt (tone, language and emphasis of the report) | The language of your questions, direct and encouraging | The next time a report is written |

The share, the threshold and the answer prompt are fixed when a session starts, so changing them mid-session does not alter a session in progress.

The answer prompt changes only the wording of answers. It is sent to the answering call alone, never to the planting, checking or grading calls, so it cannot be used to reveal which answers are planted. The fixed rules are shown read-only under it.

"Reset all settings" returns everything to the defaults without touching sessions. The defaults themselves can be moved with environment variables: `CT_MODEL`, `CT_READING_LENGTH`, `CT_SHARE_CORRECT`, `CT_OWN_WORDS_THRESHOLD` and `OLLAMA_URL`.

## Your data

- Documents, questions, answers, verdicts and tries are stored on your computer, in one SQLite file plus the PDFs, inside the Docker volume `ct_harness_data`.
- They are sent only to Ollama. If you set an Ollama address on another computer, your documents and questions go there, and Settings says so.
- **Ollama cloud models are the exception to that warning.** A model such as `glm-5.3:cloud` is reached through your local Ollama, so the app shows no warning, yet your documents are sent to Ollama's servers.
- No name or other personal field is stored.
- The API key, if you set one, is stored as plain text in the database.
- **The export is the only backup**, and it cannot be loaded back into the app. The volume survives rebuilds and upgrades, but is destroyed by `docker compose down -v` and by uninstalling Docker Desktop. An export holds the cited passages, not the documents.

## What is missing

Planned and not built:

- **Install for students** (sprint 8). No prebuilt image, no Windows or Linux launcher, no signed macOS launcher. Today the app is built from source.
- **A model per job.** One model does everything; using a different one for answering, checking and grading is not built.
- **Planting by omission.** Every planted answer changes a fact. Answers that are wrong by leaving something out are not produced.
- **A licence and a public home.** The repository is local only and has no licence yet.

Out of scope for the first version: accounts and multi-user use, hosting, formats other than PDF, scanned PDFs and OCR, providers other than Ollama, text search inside a document, streamed answers.

## Limitations

- **PDFs need a text layer.** Scanned, password-protected and damaged files are refused. A mostly-text PDF with a few image-only pages is accepted, with a warning naming the pages that cannot be cited.
- **Paragraph and line numbers are the app's own labels**, counted from the top of each page (headings, footnotes, captions and running headers included). They are not facts of the PDF; the highlight is what makes a citation checkable.
- **It is slow.** Answers are not streamed. A correct answer takes three model calls and a planted one two to four more, so expect tens of seconds per question on a laptop.
- **Long documents are searched, not read.** When a session's documents do not fit the reading length, each question is answered from the paragraphs that match it best (by its words and by meaning), filling 70% of the reading length; if those give no answer, the next best are tried once. An answer elsewhere in the documents can be missed, and the round then ends as "not found". Raising the reading length in Settings, up to the model's maximum, reads more at once or all of it. The search was checked on sixteen questions over two English papers only: fifteen were answered and cited right on gemma4, and one correct answer was sometimes rejected as unreliable.
- **Only one model is proven.** `gemma4` (8B) passes the test questions; a 2B model failed them. The app warns when the chosen model is below the 8B class.
- **The served share of correct answers can be higher than the setting.** When a planted answer cannot be made reliably wrong, the correct answer is served instead.
- **One student, one computer.** There are no accounts, and the app listens on the local machine only.
- **The interface is in English.** Questions and what you write can be in any language, and the answer prompt can ask for answers in another language.

## Known flaws

- **Grading is not fully stable.** In one of four test runs the model rejected a correct text that added true facts from outside the passage. "I think my answer was right" is the way out, and records the round as disputed.
- **Waiting time can give a planted answer away.** A planted answer takes more model calls than a correct one, and nothing hides the difference.
- **The answer prompt can break answers.** It can ask for anything, including ignoring the document. The citation is still checked, but nothing else limits it.
- **Key points stay in the document's language** even when the answer prompt changes the language of answers.
- **The report's sentences are not checked.** Its numbers and reading list are computed by code and cannot be wrong in that way, but the strengths, weaknesses and reading notes are the model's and can misdescribe what happened.
- **A very long session's report may be refused** for not fitting the reading length; raise it in Settings and press "Try again".
- **The own-words threshold is a guess.** 50% was chosen without real student texts.
- **The hint after a second failed try could give the answer away.** The prompt forbids it and the test cases did not, but no code checks it.
- **Ollama cloud models skip two safeguards.** The cloud does not enforce the reply format (handled) or the reading length: an oversized prompt is answered there instead of refused, so only the app's own estimate guards against a truncated document. And, as said under [Your data](#your-data), no off-machine warning is shown.
- **The safeguard against truncation rests on an undocumented Ollama flag**, read from Ollama's source and checked on versions 0.40.2 and 0.40.3 only.
- **Extraction is lightly tested.** It was checked on a few academic papers. Multi-column reading order, tables and unusual layouts may produce wrong line order or numbering.
- **The current container build is unverified.** The last four commits passed all tests outside Docker, but the image has not been rebuilt and tested since. Sprint 7 adds a model download to the build (about 240 MB), which has never run.

## Untested

- Windows and Linux. All work so far was on macOS. On Linux, Ollama listens on the loopback address only by default, so the container probably cannot reach it without changing an Ollama setting.
- An Ollama running on another computer, or ollama.com used directly with an API key.
- Any model other than `gemma4:latest` and, for the automated tests only, `glm-5.3:cloud`.
- Use by real students. No usability session has been held.
- Podman as a replacement for Docker Desktop.

## Troubleshooting

| What you see | What to do |
|---|---|
| Nothing at <http://127.0.0.1:8321> | Check that Docker Desktop is running, then run `docker compose up -d --build`. |
| The connection step says Ollama cannot be reached | Start Ollama. Check it with `ollama --version`. |
| Ollama is older than the minimum | Update Ollama to 0.40.2 or newer. |
| "The model … is not installed" | Open Settings, then choose or download a model. The session stays as it is. |
| "I could not find this in the parts of your documents I searched" | Ask it another way, using the words of your documents, or raise the reading length in Settings. |
| "These documents need about … tokens" (a report) | Raise the reading length in Settings, up to the model's maximum, then press "Try again". |
| "The model gave an unusable reply" | Try again. If it keeps happening, the model is too weak for this task. |
| "Could not save to its disk" | Free disk space and restart the app. Nothing was recorded for that attempt. |
| Anything else | Help, then "Show log", has the technical details. |

## Development

- `CLAUDE.md` has the commands, the architecture and the rules the code must keep.
- `CONTEXT.md` defines the vocabulary used in the code and the interface.
- `.scratch/ct-harness/spec.md` is the specification, with acceptance checks and the full list of unproven risks; `.scratch/ct-harness/plan.md` is the sprint plan.
- `./check.sh` runs everything (lint, tests, build, container, end-to-end tests) and is run before every commit. `LIVE=1 ./check.sh` adds the tests that call a real model.

Built with Python and FastAPI, SQLite, pdfminer.six, React, Material UI and PDF.js, shipped as one Docker image.
