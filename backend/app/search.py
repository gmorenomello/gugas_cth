"""The search step (spec section 6): when a session's text does not fit the reading length,
only the paragraphs that best match the question are sent, with their original line numbers.

Two rankings are merged: keyword matching (SQLite's full-text index) and meaning (a small
multilingual embedding model bundled with the app, run on the processor). The ranking and the
batches are pure functions; the index is the only part that touches the database.
"""

import re
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from app.rounds.pipeline import CHARACTERS_PER_TOKEN, RESERVED_TOKENS, NumberedLine, numbered

SHARE_SENT = 0.7  # of the reading length, leaving room for the instructions and the reply
HEADING = 60  # characters; a shorter block is searched with the paragraph that follows it
MERGE_K = 60  # reciprocal rank fusion's usual constant


@dataclass(frozen=True)
class Paragraph:
    document_id: int
    lines: tuple[NumberedLine, ...]

    @property
    def text(self) -> str:
        return " ".join(line.text for line in self.lines)


def paragraphs(rows: list) -> list[Paragraph]:
    """The session's lines (in reading order, numbered from 1) as the paragraphs searched."""
    blocks: dict[tuple, list[NumberedLine]] = {}
    for number, row in enumerate(rows, 1):
        key = (row["document_id"], row["page"], row["paragraph"])
        blocks.setdefault(key, []).append(NumberedLine(number, row["text"]))
    found: list[Paragraph] = []
    waiting: Paragraph | None = None  # a heading, until the paragraph it belongs to
    for (document_id, _, _), lines in blocks.items():
        block = Paragraph(document_id, tuple(lines))
        if waiting and waiting.document_id == document_id:
            block = Paragraph(document_id, waiting.lines + block.lines)
        elif waiting:
            found.append(waiting)
        waiting = block if len(block.text) < HEADING else None
        if not waiting:
            found.append(block)
    return found + ([waiting] if waiting else [])


def merged(*rankings: list[int]) -> list[int]:
    """Reciprocal rank fusion: a paragraph near the top of both rankings comes first."""
    score: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for rank, index in enumerate(ranking):
            score[index] += 1 / (MERGE_K + rank)
    return sorted(score, key=lambda index: -score[index])


def budget(reading_length: int) -> int:
    return min(int(reading_length * SHARE_SENT), reading_length - RESERVED_TOKENS)


def batches(
    found: list[Paragraph], ranking: list[int], budget: int
) -> tuple[list[NumberedLine], list[NumberedLine]]:
    """The first batch is sent; the second only when the first gave no answer. Each takes the
    best-ranked paragraphs not yet sent, with one neighbour on either side from the same
    document, while they fit the budget, and is sent in document order."""
    sent: set[int] = set()
    result = []
    for _ in range(2):
        batch: set[int] = set()
        used = 0.0
        for index in ranking:
            if index in sent or index in batch:
                continue
            with_neighbours = {
                near
                for near in (index - 1, index, index + 1)
                if 0 <= near < len(found)
                and near not in sent | batch
                and found[near].document_id == found[index].document_id
            }
            for group in (with_neighbours, {index}):  # alone, if its neighbours do not fit
                cost = sum(len(numbered(found[i].lines)) for i in group) / CHARACTERS_PER_TOKEN
                if used + cost <= budget:
                    batch |= group
                    used += cost
                    break
        sent |= batch
        result.append(sorted((line for i in batch for line in found[i].lines), key=_number))
    return result[0], result[1]


def _number(line: NumberedLine) -> int:
    return line.number


class Embedder:
    """The bundled model. Loaded on first use; the image downloads it when it is built."""

    MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    def __init__(self):
        self._model = None

    def _loaded(self):
        if self._model is None:
            from fastembed import TextEmbedding  # ponytail: slow import, only when searching

            self._model = TextEmbedding(self.MODEL)
        return self._model

    def passages(self, texts: list[str]) -> np.ndarray:
        return np.array(list(self._loaded().passage_embed(texts)), dtype=np.float32)

    def query(self, text: str) -> np.ndarray:
        return np.array(next(iter(self._loaded().query_embed(text))), dtype=np.float32)


def build_index(db, session_id: int, found: list[Paragraph], embedder: Embedder) -> None:
    """Both indexes of a session, once. Positions are the paragraphs' places in `found`."""
    if db.execute("SELECT 1 FROM paragraph_vector WHERE session_id = ?", (session_id,)).fetchone():
        return
    texts = [paragraph.text for paragraph in found]
    db.executemany(
        "INSERT INTO paragraph_text (text, session_id, position) VALUES (?, ?, ?)",
        [(text, session_id, position) for position, text in enumerate(texts)],
    )
    db.executemany(
        "INSERT INTO paragraph_vector VALUES (?, ?, ?)",
        [
            (session_id, position, vector.tobytes())
            for position, vector in enumerate(embedder.passages(texts))
        ],
    )


def ranking(db, session_id: int, question: str, embedder: Embedder) -> list[int]:
    return merged(
        _by_keyword(db, session_id, question), _by_meaning(db, session_id, question, embedder)
    )


def _by_keyword(db, session_id: int, question: str) -> list[int]:
    words = re.findall(r"\w+", question.casefold())
    if not words:
        return []
    rows = db.execute(
        "SELECT position FROM paragraph_text WHERE paragraph_text MATCH ? AND session_id = ?"
        " ORDER BY bm25(paragraph_text)",
        (" OR ".join(f'"{word}"' for word in words), session_id),
    )
    return [row["position"] for row in rows]


def _by_meaning(db, session_id: int, question: str, embedder: Embedder) -> list[int]:
    rows = db.execute(
        "SELECT position, vector FROM paragraph_vector WHERE session_id = ? ORDER BY position",
        (session_id,),
    ).fetchall()
    vectors = np.array([np.frombuffer(row["vector"], dtype=np.float32) for row in rows])
    asked = embedder.query(question)
    similarity = vectors @ asked / (np.linalg.norm(vectors, axis=1) * np.linalg.norm(asked) + 1e-9)
    return [rows[i]["position"] for i in np.argsort(-similarity)]


def search(
    db, session_id: int, rows: list, question: str, reading_length: int, embedder: Embedder
) -> tuple[list[NumberedLine], list[NumberedLine]]:
    """The two batches for a question, building the session's index first if it has none."""
    found = paragraphs(rows)
    build_index(db, session_id, found, embedder)
    return batches(found, ranking(db, session_id, question, embedder), budget(reading_length))
