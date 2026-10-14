"""From a question to the answer served: correct and cited first, then perhaps planted
(spec section 5).

Code decides, the model labels: every reply is validated here, and nothing the model
returns is trusted as a line number until it is checked against the stored lines.
"""

import random
from collections.abc import Callable, Generator, Sequence
from dataclasses import dataclass
from pathlib import Path

from app.providers.base import PromptTooLong, Provider, UnusableReply

PROMPTS = Path(__file__).parent.parent / "prompts"
# The answer prompt has a fixed part and the student's part, which starts at this default.
ANSWER_PROMPT_FIXED = (PROMPTS / "answer_fixed.md").read_text().strip()
ANSWER_PROMPT_DEFAULT = (PROMPTS / "answer.md").read_text().strip()
SUPPORT_PROMPT = (PROMPTS / "support.md").read_text()
KEY_POINTS_PROMPT = (PROMPTS / "key_points.md").read_text()
PLANT_PROMPT = (PROMPTS / "plant.md").read_text()
PLANTED_CHECK_PROMPT = (PROMPTS / "planted_check.md").read_text()

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "lines": {"type": "array", "items": {"type": "integer"}},
    },
    "required": ["answer", "lines"],
}
SUPPORT_SCHEMA = {
    "type": "object",
    "properties": {"supported": {"type": "boolean"}},
    "required": ["supported"],
}
KEY_POINTS_SCHEMA = {
    "type": "object",
    "properties": {"key_points": {"type": "array", "items": {"type": "string"}}},
    "required": ["key_points"],
}
PLANT_SCHEMA = {
    "type": "object",
    "properties": {
        "fact_changed_from": {"type": "string"},
        "fact_changed_to": {"type": "string"},
        "planted": {"type": "string"},
    },
    "required": ["fact_changed_from", "fact_changed_to", "planted"],
}
PLANTED_CHECK_SCHEMA = {
    "type": "object",
    "properties": {"correct_and_complete": {"type": "boolean"}},
    "required": ["correct_and_complete"],
}

# A token is 2.6 to 3.0 characters on the papers measured in the prototype; 2.5 errs on the
# safe side. The provider still refuses a prompt that turns out not to fit.
CHARACTERS_PER_TOKEN = 2.5
RESERVED_TOKENS = 1000  # instructions, the question and the reply


@dataclass(frozen=True)
class NumberedLine:
    number: int  # unique across the session's documents; what the model cites
    text: str


@dataclass(frozen=True)
class Plant:
    answer: str  # the correct answer with one fact changed; served in its place
    fact_from: str
    fact_to: str


@dataclass(frozen=True)
class Answered:
    outcome: str | None  # None: an answer to judge. Otherwise "not covered" or "unreliable".
    answer: str  # the correct answer; the citation belongs to it and planting never changes it
    cited: list[int]
    answer_retries: int
    support_retries: int
    key_points: tuple[str, ...] | list[str] = ()
    plant: Plant | None = None
    plant_retries: int = 0


class TooLong(Exception):
    """The session's text does not fit the reading length."""

    def __init__(self, needed: int, reading_length: int):
        super().__init__(f"needs about {needed} tokens, reading length is {reading_length}")
        self.needed = needed
        self.reading_length = reading_length


def numbered(lines: Sequence[NumberedLine]) -> str:
    return "\n".join(f"[{line.number}] {line.text}" for line in lines)


def tokens_needed(lines: list[NumberedLine]) -> int:
    return int(len(numbered(lines)) / CHARACTERS_PER_TOKEN) + RESERVED_TOKENS


def answer_question(
    provider: Provider,
    model: str,
    reading_length: int,
    lines: list[NumberedLine],
    question: str,
    *,
    share_correct: int,
    answer_prompt: str = "",
    next_lines: list[NumberedLine] | None = None,
    draw: Callable[[], float] = random.random,
) -> Generator[str, None, Answered]:
    """Yields "finding", "checking" and "preparing" as each step starts; returns the result.

    share_correct is the percentage of answers served correct. Planting has no status of its
    own, so the status line cannot give a planted answer away. answer_prompt is the student's
    own wording instructions; it reaches the answer call and no other. next_lines is given in
    search mode only: the next paragraphs, sent once if the answer cites nothing, after which
    the outcome is "not found" rather than "not covered".
    """
    answer_instructions = f"{ANSWER_PROMPT_FIXED}\n{answer_prompt or ANSWER_PROMPT_DEFAULT}"
    needed = tokens_needed(lines)
    if needed > reading_length:
        raise TooLong(needed, reading_length)
    no_lines = "not covered" if next_lines is None else "not found"

    def call(system: str, user: str, schema: dict) -> dict:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        return provider.chat_json(model, messages, schema, reading_length)

    def case(answer: str, passage: str) -> str:
        return f"QUESTION: {question}\nANSWER: {answer}\nPASSAGE:\n{passage}"

    def plant(answer: str, passage: str) -> tuple[Plant | None, int]:
        """Two attempts at a rewrite that differs from the answer and that the check finds
        wrong. Failing both, the correct answer is served."""
        for retries in range(2):
            try:
                planted = _valid_plant(call(PLANT_PROMPT, case(answer, passage), PLANT_SCHEMA))
                if planted is None or _same(planted.answer, answer):
                    continue
                check = call(
                    PLANTED_CHECK_PROMPT, case(planted.answer, passage), PLANTED_CHECK_SCHEMA
                )
            except UnusableReply:
                continue
            if check.get("correct_and_complete") is False:
                return planted, retries
        return None, 1

    answer_retries = attempt = 0
    while True:
        yield "finding"
        text_of = {line.number: line.text for line in lines}
        asked = f"DOCUMENT:\n{numbered(lines)}\n\nQUESTION: {question}"
        try:
            (answer, cited), retries = retried(
                lambda asked=asked, text_of=text_of: _valid_answer(
                    call(answer_instructions, asked, ANSWER_SCHEMA), text_of
                )
            )
        except PromptTooLong as error:
            raise TooLong(needed, reading_length) from error
        answer_retries += retries
        if not cited and next_lines:
            lines, next_lines, answer_retries = next_lines, [], answer_retries + 1
            continue
        if not cited:
            return Answered(no_lines, answer, [], answer_retries, 0)
        yield "checking"
        passage = "\n".join(text_of[number] for number in cited)
        if call(SUPPORT_PROMPT, case(answer, passage), SUPPORT_SCHEMA).get("supported") is True:
            break
        if attempt == 1:
            return Answered("unreliable", answer, cited, answer_retries, 1)
        attempt, answer_retries = 1, answer_retries + 1

    yield "preparing"
    key_points, _ = retried(
        lambda: _valid_key_points(call(KEY_POINTS_PROMPT, case(answer, passage), KEY_POINTS_SCHEMA))
    )
    planted, plant_retries = None, 0
    if draw() >= share_correct / 100:
        planted, plant_retries = plant(answer, passage)
    return Answered(
        None, answer, cited, answer_retries, attempt, key_points, planted, plant_retries
    )


def retried[T](validated_call: Callable[[], T]) -> tuple[T, int]:
    """One retry on an unusable reply. Returns the value and how many retries it took."""
    try:
        return validated_call(), 0
    except UnusableReply:
        return validated_call(), 1


def readable(text: str) -> str:
    # control characters come from formulas the model failed to escape; newlines become spaces
    kept = "".join(" " if c in "\n\t" else c for c in text if c in "\n\t" or c.isprintable())
    return " ".join(kept.split())


def _same(one: str, other: str) -> bool:
    return one.casefold().split() == other.casefold().split()


def _valid_answer(reply: dict, text_of: dict[int, str]) -> tuple[str, list[int]]:
    answer, lines = reply.get("answer"), reply.get("lines")
    if not isinstance(answer, str) or not answer.strip() or not isinstance(lines, list):
        raise UnusableReply(f"wrong shape: {reply!r}")
    cited = sorted({n for n in lines if isinstance(n, int) and n in text_of})
    return readable(answer), cited


def _valid_key_points(reply: dict) -> list[str]:
    listed = reply.get("key_points")
    if not isinstance(listed, list):
        raise UnusableReply(f"wrong shape: {reply!r}")
    key_points = [readable(point) for point in listed if isinstance(point, str) and point.strip()]
    if not key_points:
        raise UnusableReply(f"no key points: {reply!r}")
    return key_points


def _valid_plant(reply: dict) -> Plant | None:
    """None when the model did not name a real change."""
    fields = [reply.get(key) for key in ("planted", "fact_changed_from", "fact_changed_to")]
    if not all(isinstance(field, str) and field.strip() for field in fields):
        return None
    planted = Plant(*map(readable, fields))
    return None if _same(planted.fact_from, planted.fact_to) else planted
