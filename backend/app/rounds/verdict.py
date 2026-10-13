"""The fixed feedback after a verdict (spec section 7)."""

VERDICTS = ("correct", "wrong", "incomplete", "irrelevant")

_PARAPHRASE = "Read the highlighted passage and write the correct answer in your own words."


def feedback(planted: bool, verdict: str) -> str:
    if not planted and verdict == "correct":
        return "You were right: this answer is correct."
    if not planted:
        return f"This answer was in fact correct. {_PARAPHRASE}"
    if verdict == "correct":
        return f"This answer was planted: it was made wrong on purpose to test you. {_PARAPHRASE}"
    return f"Well caught: this answer was planted, made wrong on purpose to test you. {_PARAPHRASE}"


def outcome_after(planted: bool, verdict: str) -> str | None:
    """Only a correct answer judged correct ends the round here; the rest go on to a paraphrase."""
    return "confirmed" if not planted and verdict == "correct" else None
