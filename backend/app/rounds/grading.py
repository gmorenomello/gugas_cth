"""Judging a paraphrase (spec section 7): the model labels each key point, code decides."""

import re
from dataclasses import dataclass

from app.providers.base import Provider, UnusableReply
from app.rounds.pipeline import PROMPTS, readable, retried

GRADE_PROMPT = (PROMPTS / "grade.md").read_text()
LABELS = ("covered", "missing", "contradicted")
GRADE_SCHEMA = {
    "type": "object",
    "properties": {
        "labels": {"type": "array", "items": {"type": "string", "enum": list(LABELS)}},
        "contradictions": {"type": "array", "items": {"type": "string"}},
        "hint": {"type": "string"},
    },
    "required": ["labels", "contradictions", "hint"],
}
MAX_TRIES = 3
# Words in a row that count as copying. Shorter matches are terms and short phrases.
RUN = 5

_PROBLEM = {
    "incomplete": "Your answer is incomplete: something the question needs is missing.",
    "incorrect": "Part of your answer contradicts the passage.",
    "copied": "Your answer is too close to the original wording. Say it in your own words, as you"
    " would explain it to a classmate.",
}


@dataclass(frozen=True)
class Labelled:
    labels: list[str]  # one per key point
    contradicts: bool  # the try says something else the passage contradicts
    hint: str  # a question pointing at the gap, or ""


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def copied_share(written: str, sources: list[str]) -> float:
    """The share of the words written that sit in a run of RUN or more words taken from a source.

    ponytail: exact word runs only, so reordering or swapping every fifth word gets through;
    the default threshold is a guess until it is tried on real paraphrases.
    """
    words = _words(written)
    runs = {
        tuple(source[start : start + RUN])
        for source in map(_words, sources)
        for start in range(len(source) - RUN + 1)
    }
    copied: set[int] = set()
    for start in range(len(words) - RUN + 1):
        if tuple(words[start : start + RUN]) in runs:
            copied.update(range(start, start + RUN))
    return len(copied) / len(words) if words else 0.0


def kind_of(labels: list[str], contradicts: bool, copied: bool) -> str:
    """accepted, or what is wrong with the try: incorrect, incomplete or copied."""
    if contradicts or "contradicted" in labels:
        return "incorrect"
    if "missing" in labels:
        return "incomplete"
    return "copied" if copied else "accepted"


def outcome_after_try(kind: str, number: int) -> str | None:
    if kind == "accepted":
        return "accepted"
    return "answer shown" if number >= MAX_TRIES else None


def feedback(kind: str, number: int, hint: str) -> str:
    """Escalates: the kind of problem, then the gap as a question, then the answer."""
    if kind == "accepted":
        return "Accepted: that is correct, and in your own words."
    problem = _PROBLEM[kind]
    if number >= MAX_TRIES:
        return f"{problem} That was your last try, so here is the correct answer."
    if kind == "copied":
        return problem
    if number == 1:
        return f"{problem} Read the highlighted passage again."
    return f"{problem} {hint or 'Compare your answer with the passage line by line.'}"


def label(
    provider: Provider,
    model: str,
    reading_length: int,
    question: str,
    passage: str,
    key_points: list[str],
    written: str,
) -> Labelled:
    listed = "\n".join(f"{number}. {point}" for number, point in enumerate(key_points, 1))
    messages = [
        {"role": "system", "content": GRADE_PROMPT},
        {
            "role": "user",
            "content": f"QUESTION: {question}\nPASSAGE:\n{passage}\nKEY POINTS:\n{listed}\n"
            f"STUDENT ANSWER: {written}",
        },
    ]

    def labelled() -> Labelled:
        reply = provider.chat_json(model, messages, GRADE_SCHEMA, reading_length)
        labels, contradictions, hint = (
            reply.get("labels"),
            reply.get("contradictions") or [],
            reply.get("hint") or "",
        )
        well_formed = (
            isinstance(labels, list)
            and len(labels) == len(key_points)
            and all(label in LABELS for label in labels)
            and isinstance(contradictions, list)
            and isinstance(hint, str)
        )
        if not well_formed:
            raise UnusableReply(f"wrong shape: {reply!r}")
        hint = readable(hint)
        return Labelled(
            labels,
            any(isinstance(claim, str) and claim.strip() for claim in contradictions),
            hint if hint.endswith("?") else "",
        )

    return retried(labelled)[0]
