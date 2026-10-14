import json
import shutil
import sqlite3
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

from fastapi import APIRouter, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from app import VERSION
from app.documents.extraction import UnreadablePdf, extract
from app.rounds.pipeline import ANSWER_PROMPT_DEFAULT
from app.settings import Settings
from app.storage import Storage, now


def documents_router(
    storage: Storage, fit: Callable, index: Callable, settings: Settings
) -> APIRouter:
    """fit(db, session_id) says whether the session's text fits the reading length;
    index(db, session_id) builds the search step's indexes if it does not."""
    router = APIRouter(prefix="/api")

    def session_view(db, session_id: int) -> dict:
        session = db.execute(
            "SELECT id, name, closed_at IS NOT NULL AS closed FROM session WHERE id = ?",
            (session_id,),
        ).fetchone()
        if session is None:
            raise HTTPException(404, "No such session")
        documents = db.execute(
            "SELECT id, name, page_count, uncitable_pages FROM document"
            " WHERE session_id = ? ORDER BY id",
            (session_id,),
        ).fetchall()
        return {
            **dict(session),
            "closed": bool(session["closed"]),
            **fit(db, session_id),
            "documents": [
                {**dict(d), "uncitable_pages": json.loads(d["uncitable_pages"])} for d in documents
            ],
        }

    def prepare(
        scratch: Path, names: list[str], name: str, share_correct: int | None
    ) -> Iterator[dict]:
        """Reads each uploaded file in turn, saying so, then stores the ones that can be used."""
        accepted, refused = [], []
        try:
            for number, filename in enumerate(names):
                yield {"document": filename, "status": "reading"}
                path = scratch / f"{number}.pdf"
                try:
                    accepted.append((filename, path, extract(path)))
                    yield {"document": filename, "status": "ready"}
                except UnreadablePdf as error:
                    refused.append({"name": filename, "reason": error.reason})
                    yield {"document": filename, "status": "refused", "reason": error.reason}
            if not accepted:
                yield {"session": None, "refused": refused}
                return
            try:
                view = store(accepted, name.strip() or Path(accepted[0][0]).stem, share_correct)
                if not view["fits"]:  # the student still sees "Preparing your documents"
                    with storage.connect() as db:
                        index(db, view["id"])
            except (sqlite3.OperationalError, OSError) as error:
                storage.log(f"could not save a new session: {error!r}")
                yield {"error": "cannot_save"}
                return
            yield {"session": view, "refused": refused}
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def store(accepted: list, name: str, share_correct: int | None) -> dict:
        with storage.connect() as db:
            # what the session fixes for its whole life (spec section 9)
            session_id = db.execute(
                "INSERT INTO session (name, share_correct, own_words_threshold, answer_prompt,"
                " app_version) VALUES (?, ?, ?, ?, ?)",
                (
                    name,
                    settings.share_correct if share_correct is None else share_correct,
                    settings.own_words_threshold,
                    settings.answer_prompt or ANSWER_PROMPT_DEFAULT,
                    VERSION,
                ),
            ).lastrowid
            for filename, path, extraction in accepted:
                document_id = db.execute(
                    "INSERT INTO document (session_id, name, page_count, uncitable_pages)"
                    " VALUES (?, ?, ?, ?)",
                    (
                        session_id,
                        filename,
                        extraction.page_count,
                        json.dumps(extraction.uncitable_pages),
                    ),
                ).lastrowid
                db.executemany(
                    "INSERT INTO line VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [
                        (document_id, ln.page, ln.paragraph, ln.line, ln.text,
                         ln.box.left, ln.box.top, ln.box.width, ln.box.height)
                        for ln in extraction.lines
                    ],
                )  # fmt: skip
                # not Path.replace: the scratch folder and the data volume are different disks
                shutil.move(path, storage.file_of(document_id))
            return session_view(db, session_id)

    @router.post("/sessions")
    def start_session(
        files: list[UploadFile],
        name: str = Form("", max_length=200),
        share_correct: int | None = Form(None, ge=0, le=100),
    ):
        # The uploads are closed when this function returns, before the stream is read,
        # so they are copied out first.
        scratch = Path(tempfile.mkdtemp())
        for number, upload in enumerate(files):
            (scratch / f"{number}.pdf").write_bytes(upload.file.read())
        names = [upload.filename or f"document {n + 1}" for n, upload in enumerate(files)]
        events = prepare(scratch, names, name, share_correct)
        stream = (json.dumps(event) + "\n" for event in events)
        return StreamingResponse(stream, media_type="application/x-ndjson")

    @router.get("/sessions")
    def list_sessions():
        with storage.connect() as db:
            rows = db.execute(
                "SELECT id, name, created_at, closed_at IS NOT NULL AS closed,"
                " (SELECT COUNT(*) FROM round WHERE session_id = session.id) AS rounds"
                " FROM session ORDER BY id DESC"
            ).fetchall()
            names = db.execute("SELECT session_id, name FROM document ORDER BY id").fetchall()
        return [
            {
                **dict(row),
                "closed": bool(row["closed"]),
                "documents": [d["name"] for d in names if d["session_id"] == row["id"]],
            }
            for row in rows
        ]

    @router.post("/sessions/{session_id}/close")
    def close_session(session_id: int):
        """Final: the session becomes a read-only replay. A round still under way is abandoned."""
        with storage.connect() as db:
            db.execute(
                "UPDATE session SET closed_at = ? WHERE id = ? AND closed_at IS NULL",
                (now(), session_id),
            )
            db.execute(
                "UPDATE round SET outcome = 'abandoned', ended_at = ?"
                " WHERE session_id = ? AND outcome IS NULL",
                (now(), session_id),
            )
            return session_view(db, session_id)

    @router.delete("/sessions/{session_id}", status_code=204)
    def delete_session(session_id: int):
        with storage.connect() as db:
            documents = [
                row["id"]
                for row in db.execute("SELECT id FROM document WHERE session_id = ?", (session_id,))
            ]
            if not db.execute("DELETE FROM session WHERE id = ?", (session_id,)).rowcount:
                raise HTTPException(404, "No such session")
            db.execute("DELETE FROM paragraph_text WHERE session_id = ?", (session_id,))
        for document_id in documents:
            storage.file_of(document_id).unlink(missing_ok=True)

    @router.get("/sessions/{session_id}")
    def read_session(session_id: int):
        with storage.connect() as db:
            return session_view(db, session_id)

    @router.get("/documents/{document_id}/lines")
    def read_lines(document_id: int, page: int):
        with storage.connect() as db:
            if not db.execute("SELECT 1 FROM document WHERE id = ?", (document_id,)).fetchone():
                raise HTTPException(404, "No such document")
            rows = db.execute(
                "SELECT * FROM line WHERE document_id = ? AND page = ? ORDER BY line",
                (document_id, page),
            ).fetchall()
        return [
            {
                "paragraph": row["paragraph"],
                "line": row["line"],
                "text": row["text"],
                "box": {side: row[f"box_{side}"] for side in ("left", "top", "width", "height")},
            }
            for row in rows
        ]

    @router.get("/documents/{document_id}/file")
    def read_file(document_id: int):
        path = storage.file_of(document_id)
        if not path.is_file():
            raise HTTPException(404, "No such document")
        return FileResponse(path, media_type="application/pdf")

    return router
