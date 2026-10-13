"""Judging a paraphrase: the model labels, code decides (spec section 7)."""

import pytest

from app.providers.base import UnusableReply
from app.providers.fake import FakeProvider
from app.rounds.grading import copied_share, feedback, kind_of, label, outcome_after_try

PASSAGE = "A typical cat sleeps sixteen hours a day and hunts mostly at night."
ANSWER = "Cats sleep about sixteen hours every day."


@pytest.mark.parametrize(
    ("written", "low", "high"),
    [
        (PASSAGE, 1.0, 1.0),  # pasted
        (ANSWER, 1.0, 1.0),  # the system's answer, pasted
        ("A typical cat sleeps sixteen hours a day and hunts mainly at night.", 0.7, 0.8),
        ("Cats spend roughly two thirds of each day asleep, and they hunt after dark.", 0.0, 0.0),
        ("Um gato dorme dezesseis horas por dia e caça principalmente à noite.", 0.0, 0.0),
        ("sixteen hours a day", 0.0, 0.0),  # a short phrase is allowed
        ("", 0.0, 0.0),
    ],
)
def test_the_share_of_a_try_copied_word_for_word(written, low, high):
    assert low <= copied_share(written, [PASSAGE, ANSWER]) <= high


def test_copying_is_spotted_whatever_the_capitals_and_punctuation():
    assert copied_share("a TYPICAL cat, sleeps sixteen... hours a day!", [PASSAGE]) == 1.0


@pytest.mark.parametrize(
    ("labels", "contradicts", "copied", "kind"),
    [
        (["covered", "covered"], False, False, "accepted"),
        (["covered", "missing"], False, False, "incomplete"),
        (["covered", "contradicted"], False, False, "incorrect"),
        (["missing", "contradicted"], False, False, "incorrect"),
        (["covered", "covered"], True, False, "incorrect"),  # wrong on something else
        (["covered", "covered"], False, True, "copied"),
        (["covered", "missing"], False, True, "incomplete"),
        (["covered", "contradicted"], True, True, "incorrect"),
    ],
)
def test_code_decides_from_the_labels(labels, contradicts, copied, kind):
    assert kind_of(labels, contradicts, copied) == kind


@pytest.mark.parametrize(
    ("kind", "number", "outcome"),
    [
        ("accepted", 1, "accepted"),
        ("accepted", 3, "accepted"),
        ("incomplete", 1, None),
        ("copied", 2, None),
        ("incorrect", 3, "answer shown"),
    ],
)
def test_three_failed_tries_end_the_round(kind, number, outcome):
    assert outcome_after_try(kind, number) == outcome


def test_feedback_escalates_and_never_gives_the_answer_before_the_third_try():
    hint = "What does the passage say about when cats hunt?"
    first = feedback("incomplete", 1, hint)
    second = feedback("incomplete", 2, hint)
    third = feedback("incomplete", 3, hint)
    assert "incomplete" in first and "passage" in first and hint not in first
    assert hint in second
    assert "correct answer" in third
    assert "contradicts" in feedback("incorrect", 1, "")
    assert "own words" in feedback("copied", 1, "") and "own words" in feedback("copied", 2, hint)
    assert feedback("incomplete", 2, "") != feedback("incomplete", 1, "")  # still escalates
    assert "Accepted" in feedback("accepted", 2, hint)


GOOD = {"labels": ["covered", "missing"], "contradictions": [], "hint": "When do cats hunt?"}


def grade(*replies):
    provider = FakeProvider(version="0.40.2", replies=list(replies))
    points = ["A cat sleeps sixteen hours.", "Cats hunt at night."]
    return label(provider, "m", 8192, "How do cats live?", PASSAGE, points, "They sleep."), provider


def test_the_model_labels_each_key_point():
    labelled, provider = grade(GOOD)
    assert (labelled.labels, labelled.contradicts) == (["covered", "missing"], False)
    assert labelled.hint == "When do cats hunt?"
    sent = provider.calls[0]["messages"][-1]["content"]
    assert "1. A cat sleeps sixteen hours." in sent and "2. Cats hunt at night." in sent
    assert PASSAGE in sent and "They sleep." in sent


def test_a_listed_contradiction_is_kept_and_a_hint_that_is_not_a_question_is_dropped():
    labelled, _ = grade({**GOOD, "contradictions": ["Cats hunt at noon."], "hint": "At night."})
    assert (labelled.contradicts, labelled.hint) == (True, "")


@pytest.mark.parametrize(
    "bad",
    [
        {"labels": ["covered"]},  # one label short
        {"labels": ["covered", "fine"]},
        {"labels": "covered"},
        {},
    ],
)
def test_malformed_labels_are_asked_for_again_once(bad):
    labelled, _ = grade(bad, GOOD)
    assert labelled.labels == ["covered", "missing"]
    with pytest.raises(UnusableReply):
        grade(bad, bad)
