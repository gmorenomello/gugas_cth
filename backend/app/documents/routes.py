import json
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from app.documents.extraction import UnreadablePdf, extract
from app.storage import Storage


def documents_router(storage: Storage, fit: Callable) -> APIRouter:
    """fit(db, session_id) says whether the session's text fits the reading length."""
    router = APIRouter(prefix="/api")

    def session_view(db, session_id: int) -> dict:
        session = db.execute("SELECT id, name FROM session WHERE id = ?", (session_id,)).fetchone()
        if session is None:
            raise HTTPException(404, "No such session")
        documents = db.execute(
            "SELECT id, name, page_count, uncitable_pages FROM document"
            " WHERE session_id = ? ORDER BY id",
            (session_id,),
        ).fetchall()
        return {
            **dict(session),
            **fit(db, session_id),
            "documents": [
                {**dict(d), "uncitable_pages": json.loads(d["uncitable_pages"])} for d in documents
            ],
        }

    @router.post("/sessions", status_code=201)
    def start_session(files: list[UploadFile]):
        accepted, refused = [], []
        with tempfile.TemporaryDirectory() as scratch:
            for number, upload in enumerate(files):
                path = Path(scratch) / f"{number}.pdf"
                path.write_bytes(upload.file.read())
                try:
                    accepted.append((upload.filename, path, extract(path)))
                except UnreadablePdf as error:
                    refused.append({"name": upload.filename, "reason": error.reason})
            if not accepted:
                return JSONResponse({"refused": refused}, status_code=422)

            with storage.connect() as db:
                name = Path(accepted[0][0]).stem
                session_id = db.execute("INSERT INTO session (name) VALUES (?)", (name,)).lastrowid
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
                return {**session_view(db, session_id), "refused": refused}

    @router.get("/sessions")
    def list_sessions():
        with storage.connect() as db:
            rows = db.execute("SELECT id, name, created_at FROM session ORDER BY id DESC")
            return [dict(row) for row in rows]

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
