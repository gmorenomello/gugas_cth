"""The sixteen questions of the citation prototype in search mode: at a reading length of 8,192
neither paper fits, so only the paragraphs found are sent (about eight minutes).

Run with: uv run pytest -m live tests/test_live_search.py
"""

import os

import pytest

from app.documents.extraction import extract
from app.providers.ollama import OllamaProvider
from app.rounds.pipeline import NumberedLine, answer_question, tokens_needed
from app.search import Embedder, search
from app.storage import Storage
from tests.test_live_citations import MODEL, PAPERS, QUESTIONS

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not PAPERS.is_dir(), reason="prototype papers not downloaded"),
]
READING_LENGTH = 8192


@pytest.fixture(scope="module")
def sessions(tmp_path_factory):
    storage = Storage(tmp_path_factory.mktemp("data"))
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
    return storage, Embedder(), found


@pytest.mark.parametrize(("paper", "question", "expected"), QUESTIONS)
def test_searched_answers_cite_the_right_lines(sessions, paper, question, expected):
    storage, embedder, found = sessions
    session_id, rows = found[paper]
    everything = [NumberedLine(n, row["text"]) for n, row in enumerate(rows, 1)]
    assert tokens_needed(everything) > READING_LENGTH
    with storage.connect() as db:
        first, second = search(db, session_id, rows, question, READING_LENGTH, embedder)
    provider = OllamaProvider(os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    steps = answer_question(
        provider, MODEL, READING_LENGTH, first, question, share_correct=100, next_lines=second
    )
    try:
        while True:
            next(steps)
    except StopIteration as finished:
        result = finished.value
    if expected is None:
        assert result.outcome == "not found"
        return
    cited_text = " ".join(rows[number - 1]["text"] for number in result.cited)
    assert result.outcome is None, f"{result.outcome}: {result.answer}"
    assert expected in cited_text, f"answered {result.answer!r}, cited {cited_text!r}"
