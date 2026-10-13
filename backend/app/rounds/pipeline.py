"""From a question to a correct, cited answer (spec section 5, steps 1 to 4).

Code decides, the model labels: every reply is validated here, and nothing the model
returns is trusted as a line number until it is checked against the stored lines.
"""

from collections.abc import Generator
from dataclasses import dataclass
from pathlib import Path

from app.providers.base import PromptTooLong, Provider, UnusableReply

PROMPTS = Path(__file__).parent.parent / "prompts"
ANSWER_PROMPT = (PROMPTS / "answer.md").read_text()
SUPPORT_PROMPT = (PROMPTS / "support.md").read_text()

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

# A token is 2.6 to 3.0 characters on the papers measured in the prototype; 2.5 errs on the
# safe side. The provider still refuses a prompt that turns out not to fit.
CHARACTERS_PER_TOKEN = 2.5
RESERVED_TOKENS = 1000  # instructions, the question and the reply


@dataclass(frozen=True)
class NumberedLine:
    number: int  # unique across the session's documents; what the model cites
    text: str


@dataclass(frozen=True)
class Answered:
    outcome: str | None  # None: an answer to judge. Otherwise "not covered" or "unreliable".
    answer: str
    cited: list[int]
    answer_retries: int
    support_retries: int


class TooLong(Exception):
    """The session's text does not fit the reading length."""

    def __init__(self, needed: int, reading_length: int):
        super().__init__(f"needs about {needed} tokens, reading length is {reading_length}")
        self.needed = needed
        self.reading_length = reading_length


def numbered(lines: list[NumberedLine]) -> str:
    return "\n".join(f"[{line.number}] {line.text}" for line in lines)


def tokens_needed(lines: list[NumberedLine]) -> int:
    return int(len(numbered(lines)) / CHARACTERS_PER_TOKEN) + RESERVED_TOKENS


def answer_question(
    provider: Provider,
    model: str,
    reading_length: int,
    lines: list[NumberedLine],
    question: str,
) -> Generator[str, None, Answered]:
    """Yields "finding" and "checking" as each step starts; returns the result."""
    needed = tokens_needed(lines)
    if needed > reading_length:
        raise TooLong(needed, reading_length)
    text_of = {line.number: line.text for line in lines}
    document = numbered(lines)
    answer_calls = support_calls = 0

    def ask() -> tuple[str, list[int]]:
        nonlocal answer_calls
        messages = [
            {"role": "system", "content": ANSWER_PROMPT},
            {"role": "user", "content": f"DOCUMENT:\n{document}\n\nQUESTION: {question}"},
        ]
        for last_try in (False, True):
            answer_calls += 1
            try:
                reply = provider.chat_json(model, messages, ANSWER_SCHEMA, reading_length)
                return _valid_answer(reply, text_of)
            except UnusableReply:
                if last_try:
                    raise
            except PromptTooLong as error:
                raise TooLong(needed, reading_length) from error
        raise AssertionError("unreachable")

    def supported(answer: str, cited: list[int]) -> bool:
        nonlocal support_calls
        support_calls += 1
        passage = "\n".join(text_of[number] for number in cited)
        messages = [
            {"role": "system", "content": SUPPORT_PROMPT},
            {
                "role": "user",
                "content": f"QUESTION: {question}\nANSWER: {answer}\nPASSAGE:\n{passage}",
            },
        ]
        reply = provider.chat_json(model, messages, SUPPORT_SCHEMA, reading_length)
        return reply.get("supported") is True

    for _attempt in range(2):
        yield "finding"
        answer, cited = ask()
        if not cited:
            return Answered("not covered", answer, [], answer_calls - 1, max(support_calls - 1, 0))
        yield "checking"
        if supported(answer, cited):
            return Answered(None, answer, cited, answer_calls - 1, support_calls - 1)
    return Answered("unreliable", answer, cited, answer_calls - 1, support_calls - 1)


def _valid_answer(reply: dict, text_of: dict[int, str]) -> tuple[str, list[int]]:
    answer, lines = reply.get("answer"), reply.get("lines")
    if not isinstance(answer, str) or not answer.strip() or not isinstance(lines, list):
        raise UnusableReply(f"wrong shape: {reply!r}")
    cited = sorted({n for n in lines if isinstance(n, int) and n in text_of})
    # control characters come from formulas the model failed to escape; newlines become spaces
    readable = "".join(" " if c in "\n\t" else c for c in answer if c in "\n\t" or c.isprintable())
    return " ".join(readable.split()), cited
