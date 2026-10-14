import json
import sqlite3
from collections.abc import Iterator
from itertools import groupby
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, field_validator

from app.providers.base import ModelMissing, Provider, ProviderUnreachable, UnusableReply
from app.rounds import grading
from app.rounds.pipeline import NumberedLine, TooLong, answer_question, tokens_needed
from app.rounds.verdict import feedback, outcome_after
from app.search import Embedder, build_index, paragraphs, search
from app.settings import Settings
from app.storage import Storage, now


class Judgement(BaseModel):
    verdict: Literal["correct", "wrong", "incomplete", "irrelevant"]


class Paraphrase(BaseModel):
    text: str

    @field_validator("text")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the paraphrase is empty")
        return value.strip()


class Ending(BaseModel):
    outcome: Literal["skipped", "disputed"]


# Outcomes after which the correct answer and the key points are shown. A round is abandoned
# only by closing its session, and a closed session has nothing left to protect.
ANSWER_REVEALED = ("accepted", "answer shown", "skipped", "disputed", "abandoned")


def failure(error: Exception, settings: "Settings") -> dict:
    """A failed model call as the browser is told about it (spec section 13)."""
    match error:
        case TooLong():
            return {
                "error": "too_long",
                "needed": error.needed,
                "reading_length": error.reading_length,
            }
        case ProviderUnreachable():
            return {"error": "unreachable"}
        case ModelMissing():
            return {"error": "model_missing", "model": settings.model}
        case _:
            return {"error": "unusable_reply"}


MODEL_FAILURES = (TooLong, ProviderUnreachable, ModelMissing, UnusableReply)


def key_points_of(round_row) -> list[str]:
    # rounds from before key points existed are judged against their correct answer
    return json.loads(round_row["key_points"]) or [round_row["correct_answer"]]


class Question(BaseModel):
    question: str
    request_id: str  # chosen by the browser, so it can cancel a question still being answered

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the question is empty")
        return value.strip()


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


def index_if_searched(db, session_id: int, settings: Settings, embedder: Embedder) -> None:
    """Built when a session starts too long to read in full; otherwise at its first search."""
    if not fit(db, session_id, settings)["fits"]:
        build_index(db, session_id, paragraphs(session_lines(db, session_id)), embedder)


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
    feedback, and the correct answer only when the paraphrase is over."""
    verdict = round_row["verdict"]
    planted = bool(round_row["planted"])
    tries = db.execute(
        "SELECT * FROM try WHERE round_id = ? ORDER BY number", (round_row["id"],)
    ).fetchall()
    revealed = round_row["outcome"] in ANSWER_REVEALED
    points = key_points_of(round_row) if revealed else []
    # each key point with its label in the last try, if there was one
    labels = json.loads(tries[-1]["labels"]) if tries else [None] * len(points)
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
        "mode": round_row["mode"],
        "answer": round_row["served_answer"],
        "outcome": round_row["outcome"],
        "verdict": verdict,
        "planted": planted if verdict or round_row["outcome"] == "abandoned" else None,
        "feedback": feedback(planted, verdict) if verdict else None,
        "tries": [{"text": row["text"], "feedback": row["feedback"]} for row in tries],
        "correct_answer": round_row["correct_answer"] if revealed else None,
        "key_points": [
            {"text": point, "label": label} for point, label in zip(points, labels, strict=False)
        ]
        if revealed
        else None,
        "citation": [{field: passage[field] for field in fields} for passage in citation],
    }


def rounds_router(
    storage: Storage, provider: Provider, settings: Settings, embedder: Embedder
) -> APIRouter:
    router = APIRouter(prefix="/api")
    cancelled: set[str] = set()

    def fail(error: Exception) -> dict:
        storage.log(f"model call failed: {error!r}")
        return failure(error, settings)

    def answer(session_id: int, question: Question) -> Iterator[dict]:
        asked_at = now()
        with storage.connect() as db:
            rows = session_lines(db, session_id)
            session = db.execute("SELECT * FROM session WHERE id = ?", (session_id,)).fetchone()
        lines = [NumberedLine(number, row["text"]) for number, row in enumerate(rows, 1)]
        # Full text when it fits, decided again for every question: the model or the reading
        # length may have changed since the last one.
        next_lines, mode = None, "full text"
        if tokens_needed(lines) > settings.reading_length:
            yield {"status": "searching"}
            with storage.connect() as db:
                lines, next_lines = search(
                    db, session_id, rows, question.question, settings.reading_length, embedder
                )
            mode = "search"
        steps = answer_question(
            provider,
            settings.model,
            settings.reading_length,
            lines,
            question.question,
            share_correct=session["share_correct"],
            answer_prompt=session["answer_prompt"],
            next_lines=next_lines,
        )
        try:
            while True:
                yield {"status": next(steps)}
        except StopIteration as finished:
            result = finished.value
        except MODEL_FAILURES as error:
            yield fail(error)
            return

        if question.request_id in cancelled:
            cancelled.discard(question.request_id)
            yield {"cancelled": True}
            return
        usable = result.outcome is None
        cited = passages([rows[number - 1] for number in result.cited]) if usable else []
        try:
            view = store(session_id, question.question, result, cited, asked_at, mode)
        except sqlite3.OperationalError as error:  # disk full, or the volume is not writable
            storage.log(f"could not save a round: {error!r}")
            yield {"error": "cannot_save"}
            return
        # Not inside a connection: a streamed generator can resume on another thread, and a
        # SQLite connection must be closed by the thread that opened it.
        yield {"round": view}

    def store(
        session_id: int, asked: str, result, cited: list[dict], asked_at: str, mode: str
    ) -> dict:
        usable, plant = result.outcome is None, result.plant
        with storage.connect() as db:
            round_id = db.execute(
                "INSERT INTO round (session_id, question, correct_answer, served_answer, planted,"
                " plant_kind, fact_from, fact_to, key_points, plant_retries, outcome,"
                " model, reading_length, mode, answer_retries, support_retries, asked_at,"
                " answered_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    session_id,
                    asked,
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
                    mode,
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
            return round_view(db, stored)

    @router.post("/sessions/{session_id}/questions")
    def ask(session_id: int, question: Question):
        with storage.connect() as db:
            session = db.execute(
                "SELECT closed_at FROM session WHERE id = ?", (session_id,)
            ).fetchone()
        if not session:
            raise HTTPException(404, "No such session")
        if session["closed_at"]:
            raise HTTPException(409, "This session is closed")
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
                " AND verdict IS NULL AND outcome IS NULL AND served_answer IS NOT NULL",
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

    @router.post("/rounds/{round_id}/tries")
    def try_paraphrase(round_id: int, paraphrase: Paraphrase):
        with storage.connect() as db:
            row = db.execute("SELECT * FROM round WHERE id = ?", (round_id,)).fetchone()
            if not row:
                raise HTTPException(404, "No such round")
            if not row["verdict"] or row["outcome"]:
                raise HTTPException(409, "This round is not waiting for a paraphrase")
            cited = [
                passage["text"]
                for passage in db.execute(
                    "SELECT text FROM passage WHERE round_id = ? ORDER BY position", (round_id,)
                )
            ]
            number = db.execute(
                "SELECT COUNT(*) FROM try WHERE round_id = ?", (round_id,)
            ).fetchone()[0] + 1  # fmt: skip
            threshold = db.execute(
                "SELECT own_words_threshold FROM session WHERE id = ?", (row["session_id"],)
            ).fetchone()[0]
        try:
            # judged against the correct answer's key points; the served answer is never sent
            labelled = grading.label(
                provider,
                settings.model,
                settings.reading_length,
                row["question"],
                "\n".join(cited),
                key_points_of(row),
                paraphrase.text,
            )
        except MODEL_FAILURES as error:  # no try is recorded, so it does not count
            raise HTTPException(502, fail(error)) from error
        sources = [*cited, row["correct_answer"], row["served_answer"]]
        share = grading.copied_share(paraphrase.text, sources)
        copied = share * 100 > threshold
        kind = grading.kind_of(labelled.labels, labelled.contradicts, copied)
        outcome = grading.outcome_after_try(kind, number)
        with storage.connect() as db:
            try:
                db.execute(
                    "INSERT INTO try VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        round_id,
                        number,
                        paraphrase.text,
                        json.dumps(labelled.labels),
                        copied,
                        grading.feedback(kind, number, labelled.hint),
                        now(),
                    ),
                )
            except sqlite3.IntegrityError as error:  # the same try sent twice at once
                raise HTTPException(409, "This try was already submitted") from error
            if outcome:
                db.execute(
                    "UPDATE round SET outcome = ?, ended_at = ? WHERE id = ?",
                    (outcome, now(), round_id),
                )
            stored = db.execute("SELECT * FROM round WHERE id = ?", (round_id,)).fetchone()
            return round_view(db, stored)

    @router.post("/rounds/{round_id}/outcome")
    def end_round(round_id: int, ending: Ending):
        """The two ways out of a paraphrase: "Show me the answer" and "I think my answer was
        right" (which needs a rejected try to disagree with)."""
        needs_a_try = (
            " AND EXISTS (SELECT 1 FROM try WHERE round_id = round.id)"
            if ending.outcome == "disputed"
            else ""
        )
        with storage.connect() as db:
            if not db.execute("SELECT 1 FROM round WHERE id = ?", (round_id,)).fetchone():
                raise HTTPException(404, "No such round")
            ended = db.execute(
                "UPDATE round SET outcome = ?, ended_at = ? WHERE id = ?"
                " AND verdict IS NOT NULL AND outcome IS NULL" + needs_a_try,
                (ending.outcome, now(), round_id),
            ).rowcount
            if not ended:
                raise HTTPException(409, "This round cannot be ended this way")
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
