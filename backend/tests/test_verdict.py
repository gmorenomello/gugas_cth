import pytest

from app.rounds.verdict import VERDICTS, feedback, outcome_after

DOUBTS = ("wrong", "incomplete", "irrelevant")


@pytest.mark.parametrize(
    ("planted", "verdict", "says", "outcome"),
    [
        (False, "correct", "You were right", "confirmed"),
        *[(False, doubt, "in fact correct", None) for doubt in DOUBTS],
        (True, "correct", "This answer was planted", None),
        *[(True, doubt, "Well caught", None) for doubt in DOUBTS],
    ],
)
def test_the_feedback_table(planted, verdict, says, outcome):
    assert says in feedback(planted, verdict)
    assert outcome_after(planted, verdict) == outcome
    # every case but the confirmed one asks for a paraphrase
    assert ("in your own words" in feedback(planted, verdict)) == (outcome is None)


def test_there_are_four_verdicts():
    assert VERDICTS == ("correct", "wrong", "incomplete", "irrelevant")
