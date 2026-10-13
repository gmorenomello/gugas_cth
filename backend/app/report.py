"""The end-of-session report (spec section 12). Code computes every number and chooses the
recommended reading; the model writes only the prose and cannot change a number."""

import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from app.export import export, session_record, where
from app.providers.base import PromptTooLong, Provider, UnusableReply
from app.rounds.pipeline import (
    CHARACTERS_PER_TOKEN,
    RESERVED_TOKENS,
    TooLong,
    readable,
    retried,
)
from app.rounds.routes import MODEL_FAILURES, failure
from app.settings import REPORT_PROMPT_DEFAULT, REPORT_PROMPT_FIXED, Settings
from app.storage import Storage, now

REPORT_SCHEMA = {
    "type": "object",
    "properties": {
        name: {"type": "array", "items": {"type": "string"}}
        for name in ("strengths", "weaknesses", "reading")
    },
    "required": ["strengths", "weaknesses", "reading"],
}
MIN_ROUNDS = 5  # judged rounds below which nothing is concluded
COMPLETED = ("confirmed", "accepted", "answer shown", "skipped", "disputed")
TRY_NAMES = ("first_try", "second_try", "third_try")


def numbers(rounds: list[dict]) -> dict:
    judged = [r for r in rounds if r["verdict"]]
    planted = [r for r in judged if r["planted"]]
    caught = [r for r in planted if r["verdict"] != "correct"]
    honest = [r for r in judged if not r["planted"]]

    def by_kind(kind: str) -> dict:
        of_kind = [r for r in planted if r["plant_kind"] == kind]
        hits = sum(r["verdict"] != "correct" for r in of_kind)
        return {"caught": hits, "missed": len(of_kind) - hits}

    def ended(outcome: str) -> int:
        return sum(r["outcome"] == outcome for r in rounds)

    named = {"error": "wrong", "omission": "incomplete"}
    return {
        "judging": {
            "planted_caught": len(caught),
            "planted_missed": len(planted) - len(caught),
            "correct_confirmed": sum(r["verdict"] == "correct" for r in honest),
            "correct_doubted": sum(r["verdict"] != "correct" for r in honest),
            "errors": by_kind("error"),
            "omissions": by_kind("omission"),
            # caught, and with the verdict that names the kind of plant
            "kind_matched": sum(r["verdict"] == named.get(r["plant_kind"]) for r in caught),
        },
        "writing": {
            **{
                name: sum(r["outcome"] == "accepted" and len(r["tries"]) == tries for r in rounds)
                for tries, name in enumerate(TRY_NAMES, 1)
            },
            "answer_shown": ended("answer shown"),
            "skipped": ended("skipped"),
            "disputed": ended("disputed"),
        },
        "session": {
            "rounds": len(rounds),
            "completed": sum(r["outcome"] in COMPLETED for r in rounds),
            "judged": len(judged),
            "planted": sum(r["planted"] for r in rounds if r["served_answer"] is not None),
            "correct": sum(not r["planted"] for r in rounds if r["served_answer"] is not None),
            "not_covered": ended("not covered"),
            "not_found": ended("not found"),
            "unreliable": ended("unreliable"),
            "abandoned": ended("abandoned"),
        },
    }


def _trouble(round_: dict) -> tuple[int, list[str]]:
    """How badly a round went, and why, in words the student reads."""
    score, reasons = 0, []
    if round_["planted"] and round_["verdict"] == "correct":
        score, reasons = 3, ["missed a planted answer"]
    if len(round_["tries"]) > 1:
        score += len(round_["tries"]) - 1
        reasons.append(f"needed {len(round_['tries'])} tries")
    if round_["outcome"] == "answer shown":
        score += 3
        reasons.append("answer shown")
    if round_["outcome"] == "skipped":
        score += 2
        reasons.append("asked to see the answer")
    return score, reasons


def reading(rounds: list[dict]) -> list[dict]:
    """The passages worth reading again: worst round first, then by document and page."""
    items = []
    for round_ in rounds:
        score, reasons = _trouble(round_)
        if not reasons or not round_["citation"]:
            continue
        first = round_["citation"][0]
        items.append(
            (
                (-score, first["document_id"], first["page"], first["line_from"]),
                {
                    "round_id": round_["id"],
                    "question": round_["question"],
                    "reasons": reasons,
                    "passages": round_["citation"],
                },
            )
        )
    return [item for _, item in sorted(items, key=lambda scored: scored[0])]


def disputed(rounds: list[dict]) -> list[dict]:
    """Neither success nor failure: listed on their own, with what the student wrote."""
    return [
        {
            "round_id": r["id"],
            "question": r["question"],
            "passages": r["citation"],
            "text": r["tries"][-1]["text"] if r["tries"] else "",
        }
        for r in rounds
        if r["outcome"] == "disputed"
    ]


def _summary(number: int, round_: dict) -> str:
    if round_["served_answer"] is None:
        return f'{number}. "{round_["question"]}": {round_["outcome"]}'
    served = f"planted ({round_['plant_kind']})" if round_["planted"] else "correct"
    return (
        f'{number}. "{round_["question"]}": the answer was {served}; verdict'
        f" {round_['verdict'] or 'none'}; {len(round_['tries'])} tries; outcome {round_['outcome']}"
    )


def write_prose(
    provider: Provider, model: str, reading_length: int, record: dict, report_prompt: str
) -> dict | None:
    """Strengths, weaknesses and one note per reading item. None when there are too few judged
    rounds to conclude anything, in which case the model is not called."""
    rounds = record["rounds"]
    counted, items = numbers(rounds), reading(rounds)
    if counted["session"]["judged"] < MIN_ROUNDS:
        return None
    listed = "\n".join(
        f'{n}. "{item["question"]}" ({", ".join(item["reasons"])}). Passage: '
        + " ".join(passage["text"] for passage in item["passages"])
        for n, item in enumerate(items, 1)
    )
    user = (
        f"NUMBERS:\n{json.dumps(counted)}\n\nROUNDS:\n"
        + "\n".join(_summary(n, round_) for n, round_ in enumerate(rounds, 1))
        + f"\n\nREADING ({len(items)} items):\n{listed or 'none'}"
    )
    messages = [
        {
            "role": "system",
            "content": f"{REPORT_PROMPT_FIXED}\n{report_prompt or REPORT_PROMPT_DEFAULT}",
        },
        {"role": "user", "content": user},
    ]
    needed = int(sum(len(m["content"]) for m in messages) / CHARACTERS_PER_TOKEN) + RESERVED_TOKENS

    def written() -> dict:
        reply = provider.chat_json(model, messages, REPORT_SCHEMA, reading_length)
        prose = {name: reply.get(name) for name in REPORT_SCHEMA["required"]}
        well_formed = all(
            isinstance(lines, list) and all(isinstance(line, str) for line in lines)
            for lines in prose.values()
        )
        if not well_formed or len(prose["reading"]) != len(items):
            raise UnusableReply(f"wrong shape: {reply!r}")
        return {
            name: [readable(line) for line in lines if line.strip() or name == "reading"]
            for name, lines in prose.items()
        }

    try:
        return retried(written)[0]
    except PromptTooLong as error:
        raise TooLong(needed, reading_length) from error


def _bullets(lines: list[str]) -> str:
    return "\n".join(f"- {line}" for line in lines) or "- Nothing stood out."


def markdown(record: dict, prose: dict | None) -> str:
    rounds, name = record["rounds"], record["session"]["name"]
    counted = numbers(rounds)
    judging, writing, facts = counted["judging"], counted["writing"], counted["session"]
    parts = [
        f"# Report: {name}",
        "## Judging the answers",
        "| | You were right | You were wrong |\n|---|---|---|\n"
        f"| Planted answers | {judging['planted_caught']} | {judging['planted_missed']} |\n"
        f"| Correct answers | {judging['correct_confirmed']} | {judging['correct_doubted']} |",
        f"Of the {judging['planted_caught']} planted answers you caught, your verdict named the"
        f" kind of mistake in {judging['kind_matched']}.",
        "## Writing the answer in your own words",
        f"- Accepted on the first try: {writing['first_try']}\n"
        f"- Accepted on the second try: {writing['second_try']}\n"
        f"- Accepted on the third try: {writing['third_try']}\n"
        f"- Answer shown after three tries: {writing['answer_shown']}\n"
        f"- Asked to see the answer: {writing['skipped']}\n"
        f"- Disputed: {writing['disputed']}",
        "## The session",
        f"- Rounds: {facts['rounds']}, of which {facts['completed']} completed\n"
        f"- Answers that were planted: {facts['planted']}; correct: {facts['correct']}\n"
        f"- Questions your documents did not cover: {facts['not_covered']}\n"
        f"- Questions with no reliable answer: {facts['unreliable'] + facts['not_found']}\n"
        f"- Rounds abandoned: {facts['abandoned']}",
    ]
    if prose:
        parts += ["## Strengths", _bullets(prose["strengths"])]
        parts += ["## Weaknesses", _bullets(prose["weaknesses"])]
    else:
        parts.append(
            f"You judged {facts['judged']} answers, which is too few to draw conclusions from."
            f" Strengths and weaknesses are written from {MIN_ROUNDS} judged answers on."
        )
    items = reading(rounds)
    if items:
        notes = prose["reading"] if prose else [""] * len(items)
        parts.append("## Recommended reading")
        parts.append(
            "\n".join(
                f"- **{where(item['passages'][0])}** ({', '.join(item['reasons'])})."
                f' Question: "{item["question"]}" {note}'.rstrip()
                for item, note in zip(items, notes, strict=True)
            )
        )
    argued = disputed(rounds)
    if argued:
        parts.append("## Disputed rounds")
        parts.append(
            "\n".join(
                f'- "{item["question"]}" ({where(item["passages"][0])}).'
                f' You wrote: "{item["text"]}"'
                for item in argued
            )
        )
    return "\n\n".join(parts) + "\n"


def report_router(storage: Storage, provider: Provider, settings: Settings) -> APIRouter:
    router = APIRouter(prefix="/api/sessions/{session_id}")

    def closed_record(db, session_id: int) -> dict:
        record = session_record(db, session_id)
        if not record:
            raise HTTPException(404, "No such session")
        if not record["session"]["closed_at"]:
            # both reveal which answers were planted
            raise HTTPException(409, "Close the session first")
        return record

    def stored_prose(db, session_id: int):
        return db.execute("SELECT * FROM report WHERE session_id = ?", (session_id,)).fetchone()

    def view(record: dict, stored) -> dict:
        rounds = record["rounds"]
        counted = numbers(rounds)
        return {
            "numbers": counted,
            "reading": reading(rounds),
            "disputed": disputed(rounds),
            "enough": counted["session"]["judged"] >= MIN_ROUNDS,
            "min_rounds": MIN_ROUNDS,
            "prose": json.loads(stored["prose"]) if stored else None,
            "written_at": stored["written_at"] if stored else None,
        }

    def attachment(body: str, media_type: str, filename: str) -> Response:
        headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
        return Response(body, media_type=media_type, headers=headers)

    @router.get("/export")
    def download_export(session_id: int):
        with storage.connect() as db:
            record = closed_record(db, session_id)
        line = json.dumps(export(record), ensure_ascii=False) + "\n"
        return attachment(line, "application/jsonl", f"session-{session_id}.jsonl")

    @router.get("/report")
    def read_report(session_id: int):
        with storage.connect() as db:
            return view(closed_record(db, session_id), stored_prose(db, session_id))

    @router.post("/report")
    def write_report(session_id: int):
        """Writes the prose, or writes it again. The numbers are computed afresh from the
        record every time, so they cannot differ between two versions."""
        with storage.connect() as db:
            record = closed_record(db, session_id)
        try:
            prose = write_prose(
                provider, settings.model, settings.reading_length, record, settings.report_prompt
            )
        except MODEL_FAILURES as error:
            storage.log(f"model call failed: {error!r}")
            raise HTTPException(502, failure(error, settings)) from error
        with storage.connect() as db:
            if prose:
                db.execute(
                    "INSERT OR REPLACE INTO report VALUES (?, ?, ?, ?, ?)",
                    (
                        session_id,
                        json.dumps(prose),
                        settings.report_prompt or REPORT_PROMPT_DEFAULT,
                        settings.model,
                        now(),
                    ),
                )
            return view(record, stored_prose(db, session_id))

    @router.get("/report.md")
    def download_report(session_id: int):
        with storage.connect() as db:
            record = closed_record(db, session_id)
            stored = stored_prose(db, session_id)
        text = markdown(record, json.loads(stored["prose"]) if stored else None)
        return attachment(text, "text/markdown; charset=utf-8", f"report-{session_id}.md")

    return router
