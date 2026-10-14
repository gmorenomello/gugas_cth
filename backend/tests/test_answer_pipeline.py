import pytest

from app.providers.base import PromptTooLong, UnusableReply
from app.providers.fake import FakeProvider
from app.rounds.pipeline import NumberedLine, TooLong, answer_question

LINES = [
    NumberedLine(1, "Cats sleep for most of the day."),
    NumberedLine(2, "A typical cat sleeps sixteen hours."),
    NumberedLine(3, "Dogs sleep less than cats."),
]
GOOD = {"answer": "About sixteen hours.", "lines": [2]}
SUPPORTED = {"supported": True}
UNSUPPORTED = {"supported": False}
KEY_POINTS = {"key_points": ["A cat sleeps sixteen hours."]}


def run(*replies, lines=LINES, reading_length=8192, next_lines=None):
    provider = FakeProvider(version="0.40.2", replies=list(replies))
    steps = answer_question(
        provider,
        "any-model",
        reading_length,
        lines,
        "How long do cats sleep?",
        share_correct=100,
        next_lines=next_lines,
    )
    statuses = []
    try:
        while True:
            statuses.append(next(steps))
    except StopIteration as finished:
        result = finished.value
    return result, statuses, provider


def test_a_supported_answer_comes_back_with_the_lines_it_rests_on():
    result, statuses, _ = run(GOOD, SUPPORTED, KEY_POINTS)
    assert (result.outcome, result.answer, result.cited) == (None, "About sixteen hours.", [2])
    assert (result.answer_retries, result.support_retries) == (0, 0)
    assert statuses == ["finding", "checking", "preparing"]


def test_the_model_is_sent_every_line_with_its_number_and_the_question(tmp_path):
    _, _, provider = run(GOOD, SUPPORTED, KEY_POINTS)
    answer_call, support_call, _ = provider.calls
    assert "[2] A typical cat sleeps sixteen hours." in answer_call["messages"][-1]["content"]
    assert "How long do cats sleep?" in answer_call["messages"][-1]["content"]
    # the support check sees only the cited text and the answer, not the whole document
    assert "A typical cat sleeps sixteen hours." in support_call["messages"][-1]["content"]
    assert "Dogs sleep less" not in support_call["messages"][-1]["content"]
    assert {call["reading_length"] for call in provider.calls} == {8192}


def test_line_numbers_that_do_not_exist_are_dropped():
    result, _, _ = run({"answer": "Sixteen hours.", "lines": [2, 99, 0, -1]}, SUPPORTED, KEY_POINTS)
    assert result.cited == [2]


@pytest.mark.parametrize("lines", [[], [99], None])
def test_an_answer_resting_on_no_real_line_means_not_covered(lines):
    result, statuses, provider = run({"answer": "Something.", "lines": lines or []})
    assert (result.outcome, result.cited) == ("not covered", [])
    assert len(provider.calls) == 1  # nothing to check
    assert statuses == ["finding"]


@pytest.mark.parametrize(
    "bad",
    [
        {"answer": "No lines key."},
        {"lines": [2]},
        {"answer": "", "lines": [2]},
        {"answer": 5, "lines": "2"},
    ],
)
def test_a_malformed_reply_is_retried_once(bad):
    result, _, _ = run(bad, GOOD, SUPPORTED, KEY_POINTS)
    assert (result.answer, result.answer_retries) == ("About sixteen hours.", 1)


def test_a_reply_that_is_not_json_is_retried_once():
    result, _, _ = run(UnusableReply("not json"), GOOD, SUPPORTED, KEY_POINTS)
    assert result.answer_retries == 1


def test_two_malformed_replies_fail_the_question():
    with pytest.raises(UnusableReply):
        run({"nonsense": True}, {"nonsense": True})


def test_an_unsupported_answer_is_asked_again_once():
    better = {"answer": "Sixteen hours a day.", "lines": [2]}
    result, statuses, _ = run(
        {"answer": "Ten hours.", "lines": [3]}, UNSUPPORTED, better, SUPPORTED, KEY_POINTS
    )
    assert (result.outcome, result.answer) == (None, "Sixteen hours a day.")
    assert (result.answer_retries, result.support_retries) == (1, 1)
    assert statuses == ["finding", "checking", "finding", "checking", "preparing"]


def test_an_answer_unsupported_twice_is_unreliable():
    result, _, _ = run(GOOD, UNSUPPORTED, GOOD, UNSUPPORTED)
    assert result.outcome == "unreliable"


def test_documents_that_do_not_fit_are_never_sent():
    long_lines = [NumberedLine(n, "word " * 40) for n in range(1, 400)]
    with pytest.raises(TooLong) as error:
        run(GOOD, lines=long_lines, reading_length=8192)
    assert error.value.reading_length == 8192
    assert error.value.needed > 8192


def test_a_prompt_the_provider_refuses_as_too_long_is_reported_the_same_way():
    with pytest.raises(TooLong):
        run(PromptTooLong("refused"))


def test_stray_control_characters_in_the_answer_are_removed():
    # A model writing "\\beta" inside JSON without escaping it produces a backspace then "eta".
    result, _, _ = run(
        {"answer": "Adam with \x08eta = 0.9\nand so on.", "lines": [2]}, SUPPORTED, KEY_POINTS
    )
    assert result.answer == "Adam with eta = 0.9 and so on."


def test_in_search_mode_an_empty_citation_tries_the_next_paragraphs_once():
    first, second = LINES[:1], LINES[1:]
    result, statuses, provider = run(
        {"answer": "Not here.", "lines": []}, GOOD, SUPPORTED, KEY_POINTS,
        lines=first, next_lines=second,
    )  # fmt: skip
    assert (result.outcome, result.cited, result.answer_retries) == (None, [2], 1)
    assert statuses == ["finding", "finding", "checking", "preparing"]
    asked_first, asked_again = (call["messages"][-1]["content"] for call in provider.calls[:2])
    assert "[2]" not in asked_first and "[1]" not in asked_again and "[2]" in asked_again


def test_in_search_mode_a_line_not_sent_cannot_be_cited():
    result, _, _ = run(
        {"answer": "Sixteen.", "lines": [2]}, {"answer": "Sixteen.", "lines": [1]},
        lines=LINES[:1], next_lines=LINES[1:],
    )  # fmt: skip
    assert (result.outcome, result.cited) == ("not found", [])


def test_in_search_mode_nothing_found_twice_is_not_found():
    result, _, provider = run(
        {"answer": "No.", "lines": []}, {"answer": "No.", "lines": []},
        lines=LINES[:1], next_lines=LINES[1:],
    )  # fmt: skip
    assert (result.outcome, len(provider.calls)) == ("not found", 2)
