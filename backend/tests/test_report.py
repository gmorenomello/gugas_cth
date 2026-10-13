import pytest

from app.providers.base import UnusableReply
from app.providers.fake import FakeProvider
from app.report import disputed, markdown, numbers, reading, write_prose
from tests.records import a_record, a_round, a_try

FAILED = a_try("Some.", ["missing"], "Incomplete.")
PROSE = {"strengths": ["You catch changed numbers."], "weaknesses": [], "reading": []}


def planted(verdict, **changes):
    return a_round("skipped", verdict, planted=True, **changes)


def test_judging_is_a_two_by_two_table():
    judging = numbers(
        [
            a_round(),
            a_round(),
            a_round("skipped", "wrong"),
            planted("wrong"),
            planted("incomplete"),
            planted("irrelevant"),
            planted("correct"),
        ]
    )["judging"]
    assert judging["correct_confirmed"] == 2
    assert judging["correct_doubted"] == 1
    assert judging["planted_caught"] == 3  # any verdict but "correct" catches a planted answer
    assert judging["planted_missed"] == 1


def test_errors_and_omissions_are_counted_separately():
    judging = numbers(
        [
            planted("wrong"),
            planted("correct"),
            planted("incomplete", plant_kind="omission"),
        ]
    )["judging"]
    assert judging["errors"] == {"caught": 1, "missed": 1}
    assert judging["omissions"] == {"caught": 1, "missed": 0}


def test_the_verdict_matches_the_kind_of_plant_when_it_names_it():
    judging = numbers(
        [
            planted("wrong"),  # an error called wrong
            planted("incomplete"),  # an error called incomplete
            planted("incomplete", plant_kind="omission"),
            planted("correct"),  # missed: not counted either way
        ]
    )["judging"]
    assert judging["kind_matched"] == 2
    assert judging["planted_caught"] == 3


def test_an_abandoned_round_counts_in_the_table_only_if_it_was_judged():
    judging = numbers([a_round("abandoned", None), a_round("abandoned", "wrong", planted=True)])[
        "judging"
    ]
    assert judging["planted_caught"] == 1
    assert judging["correct_confirmed"] + judging["correct_doubted"] == 0


def test_paraphrases_are_counted_by_how_they_ended():
    writing = numbers(
        [
            a_round("accepted", "wrong", tries=[a_try()]),
            a_round("accepted", "wrong", tries=[FAILED, a_try()]),
            a_round("accepted", "wrong", tries=[FAILED, a_try()]),
            a_round("accepted", "wrong", tries=[FAILED, FAILED, a_try()]),
            a_round("answer shown", "wrong", tries=[FAILED] * 3),
            a_round("skipped", "wrong"),
            a_round("disputed", "wrong", tries=[FAILED]),
            a_round(),  # confirmed: nothing to write
        ]
    )["writing"]
    assert writing == {
        "first_try": 1,
        "second_try": 2,
        "third_try": 1,
        "answer_shown": 1,
        "skipped": 1,
        "disputed": 1,
    }


def test_session_facts_count_what_was_asked_and_what_could_not_be_answered():
    facts = numbers(
        [
            a_round(),
            planted("wrong"),
            a_round("not covered"),
            a_round("not found"),
            a_round("unreliable"),
            a_round("abandoned", None, planted=True),
        ]
    )["session"]
    assert facts == {
        "rounds": 6,
        "completed": 2,
        "judged": 2,
        "planted": 2,
        "correct": 1,
        "not_covered": 1,
        "not_found": 1,
        "unreliable": 1,
        "abandoned": 1,
    }


def test_an_empty_session_has_numbers_that_are_all_zero():
    report = numbers([])
    assert report["session"]["rounds"] == 0
    assert set(report["writing"].values()) == {0}


def test_reading_lists_the_rounds_that_went_badly_worst_first():
    rounds = a_record(
        a_round(),  # fine
        a_round("accepted", "wrong", tries=[a_try()]),  # fine: accepted at once
        a_round("accepted", "wrong", tries=[FAILED, a_try()]),
        a_round("answer shown", "correct", planted=True, tries=[FAILED] * 3),
        a_round("skipped", "wrong"),
        a_round("not covered"),
    )["rounds"]
    items = reading(rounds)
    assert [item["round_id"] for item in items] == [4, 5, 3]
    assert items[0]["reasons"] == ["missed a planted answer", "needed 3 tries", "answer shown"]
    assert items[1]["reasons"] == ["asked to see the answer"]
    assert items[2]["reasons"] == ["needed 2 tries"]
    assert items[0]["passages"][0]["page"] == 1
    assert items[0]["question"] == "How long do cats sleep?"


def test_rounds_as_bad_as_each_other_are_listed_by_document_and_page():
    def on_page(page):
        citation = [{**a_round()["citation"][0], "page": page}]
        return a_round("skipped", "wrong", citation=citation)

    items = reading(a_record(on_page(3), on_page(1), on_page(2))["rounds"])
    assert [item["passages"][0]["page"] for item in items] == [1, 2, 3]


def test_disputed_rounds_are_listed_with_what_the_student_wrote():
    rounds = a_record(a_round(), a_round("disputed", "wrong", tries=[FAILED, a_try("Mine.")]))
    assert disputed(rounds["rounds"]) == [
        {
            "round_id": 2,
            "question": "How long do cats sleep?",
            "passages": a_round()["citation"],
            "text": "Mine.",
        }
    ]
    assert reading(rounds["rounds"])[0]["reasons"] == ["needed 2 tries"]


def five_rounds(*extra):
    return a_record(*[a_round()] * 5, *extra)


def test_the_model_writes_the_prose_from_the_numbers_and_a_summary_of_each_round():
    record = five_rounds(planted("correct"))
    notes = {**PROSE, "reading": ["Look at the number of hours."]}
    provider = FakeProvider("0.40.2", [notes])
    prose = write_prose(provider, "m", 8192, record, "Be brief.")
    assert prose == notes
    system, user = (message["content"] for message in provider.calls[0]["messages"])
    assert system.endswith("Be brief.")
    assert '"planted_missed": 1' in user
    assert "How long do cats sleep?" in user
    assert "missed a planted answer" in user


def test_prose_is_not_written_for_fewer_than_five_judged_rounds():
    provider = FakeProvider("0.40.2", [])
    record = a_record(*[a_round()] * 4, a_round("not covered"))
    assert write_prose(provider, "m", 8192, record, "") is None
    assert provider.calls == []


@pytest.mark.parametrize(
    "reply",
    [
        {"strengths": "good", "weaknesses": [], "reading": ["x"]},
        {"strengths": [], "weaknesses": [], "reading": []},  # one note per reading item
        {"strengths": [1], "weaknesses": [], "reading": ["x"]},
    ],
)
def test_a_malformed_report_is_retried_once_then_refused(reply):
    record = five_rounds(planted("correct"))
    good = {**PROSE, "reading": ["x"]}
    assert write_prose(FakeProvider("0.40.2", [reply, good]), "m", 8192, record, "") == good
    with pytest.raises(UnusableReply):
        write_prose(FakeProvider("0.40.2", [reply, reply]), "m", 8192, record, "")


def test_the_markdown_report_has_the_numbers_the_reading_and_the_prose():
    record = five_rounds(planted("correct"), a_round("disputed", "wrong", tries=[FAILED]))
    text = markdown(record, {**PROSE, "reading": ["Look at the hours."]})
    assert text.startswith("# Report: notes\n")
    assert "| Planted answers | 0 | 1 |" in text
    assert "- You catch changed numbers." in text
    assert "notes.pdf, page 1, paragraph 1, line 2" in text
    assert "Look at the hours." in text
    assert "## Disputed rounds" in text and "Some." in text


def test_the_markdown_report_says_when_there_is_too_little_to_conclude_from():
    text = markdown(a_record(a_round()), None)
    assert "too few to draw conclusions from" in text
    assert "## Strengths" not in text
