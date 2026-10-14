"""The spec's acceptance check for the search step: on the twelve answerable questions of the
citation prototype, at a reading length of 8,192, the first batch sent holds the answer.

Uses the real bundled embedding model (downloaded on first run, about 240 MB) but no Ollama.
Skipped when the prototype papers are absent.
"""

import time

import pytest

from app.documents.extraction import extract
from app.rounds.pipeline import tokens_needed
from app.search import Embedder, search
from app.storage import Storage
from tests.test_live_citations import PAPERS, QUESTIONS

pytestmark = pytest.mark.skipif(not PAPERS.is_dir(), reason="prototype papers not downloaded")
READING_LENGTH = 8192


@pytest.fixture(scope="module")
def sessions(tmp_path_factory):
    storage = Storage(tmp_path_factory.mktemp("data"))
    embedder = Embedder()
    found = {}
    with storage.connect() as db:
        for session_id, name in enumerate(("attention", "bert"), 1):
            db.execute("INSERT INTO session (id, name) VALUES (?, ?)", (session_id, name))
            rows = [
                {"document_id": session_id, "page": line.page, "paragraph": line.paragraph,
                 "text": line.text}
                for line in extract(PAPERS / f"{name}.pdf").lines
            ]  # fmt: skip
            found[name] = (session_id, rows)
    return storage, embedder, found


@pytest.mark.parametrize(
    ("paper", "question", "expected"), [q for q in QUESTIONS if q[2] is not None]
)
def test_the_first_batch_holds_the_answer(sessions, paper, question, expected):
    storage, embedder, found = sessions
    session_id, rows = found[paper]
    with storage.connect() as db:
        first, second = search(db, session_id, rows, question, READING_LENGTH, embedder)
    assert tokens_needed(first) <= READING_LENGTH
    assert expected in " ".join(line.text for line in first)


def test_indexing_a_paper_takes_seconds(sessions):
    storage, embedder, found = sessions
    session_id, rows = found["bert"]
    embedder.query("load the model before timing")
    with storage.connect() as db:
        for table in ("paragraph_vector", "paragraph_text"):
            db.execute(f"DELETE FROM {table} WHERE session_id = ?", (session_id,))
        started = time.monotonic()
        search(db, session_id, rows, "warm", READING_LENGTH, embedder)
    assert time.monotonic() - started < 30
