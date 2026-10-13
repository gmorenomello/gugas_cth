"""The one SQLite file and the PDFs beside it. Migrations run when the app starts."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

# Append only. A student's existing data is upgraded by running the ones it has not seen.
MIGRATIONS = [
    """
    CREATE TABLE session (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE document (
        id INTEGER PRIMARY KEY,
        session_id INTEGER NOT NULL REFERENCES session(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        page_count INTEGER NOT NULL,
        uncitable_pages TEXT NOT NULL
    );
    CREATE TABLE line (
        document_id INTEGER NOT NULL REFERENCES document(id) ON DELETE CASCADE,
        page INTEGER NOT NULL,
        paragraph INTEGER NOT NULL,
        line INTEGER NOT NULL,
        text TEXT NOT NULL,
        box_left REAL NOT NULL,
        box_top REAL NOT NULL,
        box_width REAL NOT NULL,
        box_height REAL NOT NULL,
        PRIMARY KEY (document_id, page, line)
    ) WITHOUT ROWID;
    """,
]


class Storage:
    def __init__(self, data_dir: Path):
        self.files = data_dir / "documents"
        self.files.mkdir(parents=True, exist_ok=True)
        self._database = data_dir / "ct_harness.sqlite"
        with self.connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            for number, migration in enumerate(MIGRATIONS[version:], version + 1):
                db.executescript(migration)
                db.execute(f"PRAGMA user_version = {number}")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self._database)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:  # commits, or rolls back if the block raises
                yield db
        finally:
            db.close()

    def file_of(self, document_id: int) -> Path:
        return self.files / f"{document_id}.pdf"
