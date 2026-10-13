import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import groupby
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, field_validator

from app.providers.base import ModelMissing, Provider, ProviderUnreachable, UnusableReply
from app.rounds.pipeline import NumberedLine, TooLong, answer_question, tokens_needed
from app.rounds.verdict import feedback, outcome_after
from app.storage import Storage


@dataclass
class Settings:
    model: str
    reading_length: int
    share_correct: int  # percentage of answers served correct; the rest are planted


class Judgement(BaseModel):
    verdict: Literal["correct", "wrong", "incomplete", "irrelevant"]


class Question(BaseModel):
    question: str
    request_id: str  # chosen by the browser, so it can cancel a question still being answered

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the question is empty")
        return value.strip()


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def session_lines(db, session_id: int) -> list:
    """Every line of the session in reading order. Its position, from 1, is the number cited."""
    return db.execute(
        "SELECT line.*, document.name AS document_name FROM line"
        " JOIN document ON document.id = line.document_id"
        " WHERE document.session_id = ? ORDER BY document.id, line.page, line.line",
        (session_id,),
    ).fetchall()


def fit(db, session_id: int, settings: Settings) -> dict:
    lines = [NumberedLine(n, row["text"]) for n, row in enumerate(session_lines(db, session_id), 1)]
    needed = tokens_needed(lines)
    return {
        "tokens_needed": needed,
        "reading_length": settings.reading_length,
        "fits": needed <= settings.reading_length,
    }


def passages(rows: list) -> list[dict]:
    """Group cited lines into passages: consecutive lines of one paragraph."""
    result = []
    by_paragraph = groupby(rows, key=lambda r: (r["document_id"], r["page"], r["paragraph"]))
    for _, paragraph_rows in by_paragraph:
        run: list = []
        for row in paragraph_rows:
            if run and row["line"] != run[-1]["line"] + 1:
                result.append(run)
                run = []
            run.append(row)
        result.append(run)
    return [
        {
            "document_id": run[0]["document_id"],
            "document_name": run[0]["document_name"],
            "page": run[0]["page"],
            "paragraph": run[0]["paragraph"],
            "line_from": run[0]["line"],
            "line_to": run[-1]["line"],
            "text": " ".join(row["text"] for row in run),
        }
        for run in result
    ]


def round_view(db, round_row) -> dict:
    """What the student may see. Whether the answer was planted is told only with the verdict's
    feedback, and the correct answer is not sent at all."""
    verdict = round_row["verdict"]
    planted = bool(round_row["planted"])
    citation = db.execute(
        "SELECT passage.*, document.name AS document_name FROM passage"
        " JOIN document ON document.id = passage.document_id"
        " WHERE round_id = ? ORDER BY position",
        (round_row["id"],),
    ).fetchall()
    fields = ("document_id", "document_name", "page", "paragraph", "line_from", "line_to", "text")
    return {
        "id": round_row["id"],
        "question": round_row["question"],
        "answer": round_row["served_answer"],
        "outcome": round_row["outcome"],
        "verdict": verdict,
        "planted": planted if verdict else None,
        "feedback": feedback(planted, verdict) if verdict else None,
        "citation": [{field: passage[field] for field in fields} for passage in citation],
    }


def rounds_router(storage: Storage, provider: Provider, settings: Settings) -> APIRouter:
    router = APIRouter(prefix="/api")
    cancelled: set[str] = set()

    def answer(session_id: int, question: Question) -> Iterator[dict]:
        asked_at = now()
        with storage.connect() as db:
            rows = session_lines(db, session_id)
        lines = [NumberedLine(number, row["text"]) for number, row in enumerate(rows, 1)]
        steps = answer_question(
            provider,
            settings.model,
            settings.reading_length,
            lines,
            question.question,
            share_correct=settings.share_correct,
        )
        try:
            while True:
                yield {"status": next(steps)}
        except StopIteration as finished:
            result = finished.value
        except TooLong as error:
            yield {
                "error": "too_long",
                "needed": error.needed,
                "reading_length": error.reading_length,
            }
            return
        except ProviderUnreachable:
            yield {"error": "unreachable"}
            return
        except ModelMissing:
            yield {"error": "model_missing", "model": settings.model}
            return
        except UnusableReply:
            yield {"error": "unusable_reply"}
            return

        if question.request_id in cancelled:
            cancelled.discard(question.request_id)
            yield {"cancelled": True}
            return
        usable, plant = result.outcome is None, result.plant
        cited = passages([rows[number - 1] for number in result.cited]) if usable else []
        with storage.connect() as db:
            round_id = db.execute(
                "INSERT INTO round (session_id, question, correct_answer, served_answer, planted,"
                " plant_kind, fact_from, fact_to, key_points, plant_retries, outcome,"
                " model, reading_length, mode, answer_retries, support_retries, asked_at,"
                " answered_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'full text', ?, ?, ?, ?)",
                (
                    session_id,
                    question.question,
                    result.answer if usable else None,
                    (plant.answer if plant else result.answer) if usable else None,
                    plant is not None,
                    "error" if plant else None,  # omission plants are not produced yet
                    plant.fact_from if plant else None,
                    plant.fact_to if plant else None,
                    json.dumps(list(result.key_points)),
                    result.plant_retries,
                    result.outcome,
                    settings.model,
                    settings.reading_length,
                    result.answer_retries,
                    result.support_retries,
                    asked_at,
                    now(),
                ),
            ).lastrowid
            db.executemany(
                "INSERT INTO passage VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (round_id, position, p["document_id"], p["page"], p["paragraph"],
                     p["line_from"], p["line_to"], p["text"])
                    for position, p in enumerate(cited)
                ],
            )  # fmt: skip
            stored = db.execute("SELECT * FROM round WHERE id = ?", (round_id,)).fetchone()
            yield {"round": round_view(db, stored)}

    @router.post("/sessions/{session_id}/questions")
    def ask(session_id: int, question: Question):
        with storage.connect() as db:
            if not db.execute("SELECT 1 FROM session WHERE id = ?", (session_id,)).fetchone():
                raise HTTPException(404, "No such session")
        stream = (json.dumps(event) + "\n" for event in answer(session_id, question))
        return StreamingResponse(stream, media_type="application/x-ndjson")

    @router.post("/questions/{request_id}/cancel", status_code=204)
    def cancel(request_id: str):
        cancelled.add(request_id)

    @router.post("/rounds/{round_id}/verdict")
    def judge(round_id: int, judgement: Judgement):
        with storage.connect() as db:
            row = db.execute("SELECT planted FROM round WHERE id = ?", (round_id,)).fetchone()
            if not row:
                raise HTTPException(404, "No such round")
            judged = db.execute(
                "UPDATE round SET verdict = ?, judged_at = ?, outcome = ? WHERE id = ?"
                " AND verdict IS NULL AND served_answer IS NOT NULL",
                (
                    judgement.verdict,
                    now(),
                    outcome_after(bool(row["planted"]), judgement.verdict),
                    round_id,
                ),
            ).rowcount
            if not judged:
                raise HTTPException(409, "This round has no answer to judge, or is already judged")
            stored = db.execute("SELECT * FROM round WHERE id = ?", (round_id,)).fetchone()
            return round_view(db, stored)

    @router.get("/sessions/{session_id}/rounds")
    def list_rounds(session_id: int):
        with storage.connect() as db:
            rows = db.execute(
                "SELECT * FROM round WHERE session_id = ? ORDER BY id", (session_id,)
            ).fetchall()
            return [round_view(db, row) for row in rows]

    return router
