"""The one SQLite file and the PDFs beside it. Migrations run when the app starts."""

import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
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
    """
    CREATE TABLE round (
        id INTEGER PRIMARY KEY,
        session_id INTEGER NOT NULL REFERENCES session(id) ON DELETE CASCADE,
        question TEXT NOT NULL,
        correct_answer TEXT,
        served_answer TEXT,
        planted INTEGER NOT NULL DEFAULT 0,
        outcome TEXT,
        model TEXT NOT NULL,
        reading_length INTEGER NOT NULL,
        mode TEXT NOT NULL,
        answer_retries INTEGER NOT NULL,
        support_retries INTEGER NOT NULL,
        asked_at TEXT NOT NULL,
        answered_at TEXT NOT NULL
    );
    CREATE TABLE passage (
        round_id INTEGER NOT NULL REFERENCES round(id) ON DELETE CASCADE,
        position INTEGER NOT NULL,
        document_id INTEGER NOT NULL REFERENCES document(id),
        page INTEGER NOT NULL,
        paragraph INTEGER NOT NULL,
        line_from INTEGER NOT NULL,
        line_to INTEGER NOT NULL,
        text TEXT NOT NULL,
        PRIMARY KEY (round_id, position)
    ) WITHOUT ROWID;
    """,
    """
    ALTER TABLE round ADD COLUMN key_points TEXT NOT NULL DEFAULT '[]';
    ALTER TABLE round ADD COLUMN plant_kind TEXT;
    ALTER TABLE round ADD COLUMN fact_from TEXT;
    ALTER TABLE round ADD COLUMN fact_to TEXT;
    ALTER TABLE round ADD COLUMN plant_retries INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE round ADD COLUMN verdict TEXT;
    ALTER TABLE round ADD COLUMN judged_at TEXT;
    """,
    """
    CREATE TABLE try (
        round_id INTEGER NOT NULL REFERENCES round(id) ON DELETE CASCADE,
        number INTEGER NOT NULL,
        text TEXT NOT NULL,
        labels TEXT NOT NULL,
        copied INTEGER NOT NULL,
        feedback TEXT NOT NULL,
        submitted_at TEXT NOT NULL,
        PRIMARY KEY (round_id, number)
    ) WITHOUT ROWID;
    ALTER TABLE round ADD COLUMN ended_at TEXT;
    """,
    """
    ALTER TABLE session ADD COLUMN closed_at TEXT;
    ALTER TABLE session ADD COLUMN share_correct INTEGER NOT NULL DEFAULT 60;
    ALTER TABLE session ADD COLUMN own_words_threshold INTEGER NOT NULL DEFAULT 50;
    ALTER TABLE session ADD COLUMN answer_prompt TEXT NOT NULL DEFAULT '';
    ALTER TABLE session ADD COLUMN app_version TEXT NOT NULL DEFAULT '';
    CREATE TABLE setting (name TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
    """,
    # Only the prose is stored: the report's numbers are computed from the rounds every time.
    """
    CREATE TABLE report (
        session_id INTEGER PRIMARY KEY REFERENCES session(id) ON DELETE CASCADE,
        prose TEXT NOT NULL,
        prompt TEXT NOT NULL,
        model TEXT NOT NULL,
        written_at TEXT NOT NULL
    );
    """,
    # The search step's two indexes, one row per paragraph searched. A virtual table has no
    # foreign keys, so deleting a session deletes its paragraph_text rows by hand.
    """
    CREATE VIRTUAL TABLE paragraph_text USING fts5(
        text, session_id UNINDEXED, position UNINDEXED, tokenize = 'unicode61 remove_diacritics 2'
    );
    CREATE TABLE paragraph_vector (
        session_id INTEGER NOT NULL REFERENCES session(id) ON DELETE CASCADE,
        position INTEGER NOT NULL,
        vector BLOB NOT NULL,
        PRIMARY KEY (session_id, position)
    ) WITHOUT ROWID;
    """,
]


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Storage:
    def __init__(self, data_dir: Path):
        self.files = data_dir / "documents"
        self.files.mkdir(parents=True, exist_ok=True)
        self._database = data_dir / "ct_harness.sqlite"
        self._log = data_dir / "ct_harness.log"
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

    def log(self, message: str) -> None:
        """Technical failures go here, never into a session's record (spec section 13)."""
        try:
            with self._log.open("a") as log:
                log.write(f"{now()} {message}\n")
        except OSError:
            pass  # a full disk must not turn a reported failure into a crash

    def read_log(self, lines: int = 200) -> str:
        # ponytail: reads the whole file; rotate it if a log ever grows past a few megabytes
        if not self._log.is_file():
            return ""
        return "\n".join(self._log.read_text().splitlines()[-lines:])
