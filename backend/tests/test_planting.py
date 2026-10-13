"""Key points, the draw and planting (spec section 5, steps 5 to 8)."""

import pytest

from app.providers.base import UnusableReply
from app.providers.fake import FakeProvider
from app.rounds.pipeline import NumberedLine, Plant, answer_question

LINES = [
    NumberedLine(1, "Cats sleep for most of the day."),
    NumberedLine(2, "A typical cat sleeps sixteen hours."),
]
GOOD = {"answer": "About sixteen hours.", "lines": [2]}
SUPPORTED = {"supported": True}
KEY_POINTS = {"key_points": ["A cat sleeps sixteen hours.", " "]}
PLANT = {"fact_changed_from": "sixteen", "fact_changed_to": "six", "planted": "About six hours."}
SAME = {
    "fact_changed_from": "sixteen",
    "fact_changed_to": "six",
    "planted": "about  sixteen hours.",
}
WRONG = {"correct_and_complete": False}
STILL_CORRECT = {"correct_and_complete": True}


def run(*replies, share_correct=0, draw=lambda: 0.5):
    provider = FakeProvider(version="0.40.2", replies=[GOOD, SUPPORTED, *replies])
    steps = answer_question(
        provider,
        "m",
        8192,
        LINES,
        "How long do cats sleep?",
        share_correct=share_correct,
        draw=draw,
    )
    try:
        while True:
            next(steps)
    except StopIteration as finished:
        return finished.value, provider


@pytest.mark.parametrize(
    ("share_correct", "drawn", "planted"),
    [
        (0, 0.0, True),
        (0, 0.999, True),
        (60, 0.59, False),
        (60, 0.6, True),
        (60, 0.99, True),
        (100, 0.0, False),
        (100, 0.999, False),
    ],
)
def test_code_draws_planted_or_not_from_the_share_of_correct_answers(share_correct, drawn, planted):
    result, _ = run(KEY_POINTS, PLANT, WRONG, share_correct=share_correct, draw=lambda: drawn)
    assert (result.plant is not None) == planted


def test_key_points_are_drawn_from_the_correct_answer_and_its_passage():
    result, provider = run(KEY_POINTS, share_correct=100)
    assert result.key_points == ["A cat sleeps sixteen hours."]
    sent = provider.calls[2]["messages"][-1]["content"]
    assert "About sixteen hours." in sent and "A typical cat sleeps sixteen hours." in sent
    assert "Cats sleep for most" not in sent  # only the cited passage


@pytest.mark.parametrize("bad", [{"key_points": []}, {"key_points": "one"}, {}])
def test_malformed_key_points_are_asked_for_again_once(bad):
    result, _ = run(bad, KEY_POINTS, share_correct=100)
    assert result.key_points == ["A cat sleeps sixteen hours."]
    with pytest.raises(UnusableReply):
        run(bad, bad, share_correct=100)


def test_a_planted_answer_names_the_fact_it_changes_and_keeps_the_cited_lines():
    result, provider = run(KEY_POINTS, PLANT, WRONG)
    assert result.plant == Plant("About six hours.", "sixteen", "six")
    assert (result.answer, result.cited, result.plant_retries) == ("About sixteen hours.", [2], 0)
    # the planted check judges the rewrite, against the passage
    check = provider.calls[4]["messages"][-1]["content"]
    assert "About six hours." in check and "A typical cat sleeps sixteen hours." in check


@pytest.mark.parametrize(
    "failed_attempt",
    [
        [SAME],  # a rewrite identical to the original
        [{"fact_changed_from": "six", "fact_changed_to": "six", "planted": "About 16 hours."}],
        [{"planted": ""}],
        [UnusableReply("not json")],
        [PLANT, STILL_CORRECT],  # the check finds the rewrite still correct
        [PLANT, {}],
    ],
)
def test_a_failed_planting_is_tried_again_once_then_the_correct_answer_is_served(failed_attempt):
    result, _ = run(KEY_POINTS, *failed_attempt, PLANT, WRONG)
    assert (result.plant.answer, result.plant_retries) == ("About six hours.", 1)
    result, _ = run(KEY_POINTS, *failed_attempt, *failed_attempt)
    assert (result.plant, result.plant_retries) == (None, 1)


def test_nothing_is_planted_on_a_question_the_documents_do_not_cover():
    provider = FakeProvider(version="0.40.2", replies=[{"answer": "NOT COVERED", "lines": []}])
    steps = answer_question(provider, "m", 8192, LINES, "Who won?", share_correct=0)
    with pytest.raises(StopIteration) as finished:
        while True:
            next(steps)
    assert (finished.value.value.outcome, finished.value.value.plant) == ("not covered", None)
