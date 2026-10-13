import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.providers.base import ModelMissing, ProviderUnreachable, UnusableReply
from app.providers.fake import FakeProvider
from tests import pdfs

NOTES = [
    pdfs.paragraphs(["Cats sleep a lot.", "A cat sleeps sixteen hours."], ["Dogs sleep less."])
]
GOOD = {"answer": "Sixteen hours.", "lines": [2]}
SUPPORTED = {"supported": True}
KEY_POINTS = {"key_points": ["A cat sleeps sixteen hours."]}
PLANT = {"fact_changed_from": "sixteen", "fact_changed_to": "six", "planted": "Six hours."}
WRONG = {"correct_and_complete": False}
CORRECT_ROUND = [GOOD, SUPPORTED, KEY_POINTS]
PLANTED_ROUND = [*CORRECT_ROUND, PLANT, WRONG]


@pytest.fixture
def app(tmp_path):
    """Returns start(replies) -> (client, session, provider)."""

    def start(replies, reading_length=8192, files=(("notes.pdf", NOTES),), share_correct=100):
        provider = FakeProvider(version="0.40.2", replies=replies)
        client = TestClient(
            create_app(
                provider,
                data_dir=tmp_path / "data",
                model="m",
                reading_length=reading_length,
                share_correct=share_correct,
            )
        )
        uploads = [
            (
                "files",
                (name, pdfs.write_pdf(tmp_path / name, pages).read_bytes(), "application/pdf"),
            )
            for name, pages in files
        ]
        return client, client.post("/api/sessions", files=uploads).json(), provider

    return start


def ask(client, session, question="How long do cats sleep?", request_id="r1"):
    response = client.post(
        f"/api/sessions/{session['id']}/questions",
        json={"question": question, "request_id": request_id},
    )
    return [json.loads(line) for line in response.text.splitlines()]


def rounds(client, session):
    return client.get(f"/api/sessions/{session['id']}/rounds").json()


def test_asking_reports_progress_then_the_round_with_its_citation(app):
    client, session, _ = app(CORRECT_ROUND)
    *progress, last = ask(client, session)
    assert progress == [{"status": "finding"}, {"status": "checking"}, {"status": "preparing"}]
    document = session["documents"][0]
    assert last["round"] == {
        "id": 1,
        "question": "How long do cats sleep?",
        "answer": "Sixteen hours.",
        "outcome": None,
        "verdict": None,
        "planted": None,
        "feedback": None,
        "tries": [],
        "correct_answer": None,
        "key_points": None,
        "citation": [
            {
                "document_id": document["id"],
                "document_name": "notes.pdf",
                "page": 1,
                "paragraph": 1,
                "line_from": 2,
                "line_to": 2,
                "text": "A cat sleeps sixteen hours.",
            }
        ],
    }
    assert rounds(client, session) == [last["round"]]


def test_cited_lines_are_grouped_into_passages_by_paragraph(app):
    client, session, _ = app([{"answer": "Both.", "lines": [1, 2, 3]}, SUPPORTED, KEY_POINTS])
    citation = ask(client, session)[-1]["round"]["citation"]
    assert [(p["paragraph"], p["line_from"], p["line_to"]) for p in citation] == [
        (1, 1, 2),
        (2, 3, 3),
    ]
    assert citation[0]["text"] == "Cats sleep a lot. A cat sleeps sixteen hours."


def test_lines_are_numbered_across_all_the_documents_of_a_session(app):
    files = (("a.pdf", NOTES), ("b.pdf", [pdfs.paragraphs(["Fish do not blink."])]))
    client, session, provider = app(
        [{"answer": "No.", "lines": [4]}, SUPPORTED, KEY_POINTS], files=files
    )
    passage = ask(client, session, "Do fish blink?")[-1]["round"]["citation"][0]
    assert (passage["document_name"], passage["page"], passage["line_from"]) == ("b.pdf", 1, 1)
    assert "[4] Fish do not blink." in provider.calls[0]["messages"][-1]["content"]


def test_a_question_the_documents_do_not_cover_is_recorded_with_that_outcome(app):
    client, session, _ = app([{"answer": "NOT COVERED", "lines": []}])
    last = ask(client, session, "Who won the cup?")[-1]["round"]
    assert (last["outcome"], last["citation"], last["answer"]) == ("not covered", [], None)
    assert rounds(client, session)[0]["outcome"] == "not covered"


def test_an_answer_that_cannot_be_supported_is_recorded_as_unreliable(app):
    no = {"supported": False}
    client, session, _ = app([GOOD, no, GOOD, no])
    last = ask(client, session)[-1]["round"]
    assert (last["outcome"], last["answer"], last["citation"]) == ("unreliable", None, [])


@pytest.mark.parametrize(
    ("failure", "event"),
    [
        (ProviderUnreachable("down"), {"error": "unreachable"}),
        (ModelMissing("m"), {"error": "model_missing", "model": "m"}),
        (UnusableReply("x"), {"error": "unusable_reply"}),
    ],
)
def test_a_failed_call_is_reported_and_creates_no_round(app, failure, event):
    client, session, _ = app([failure, failure])
    assert ask(client, session)[-1] == event
    assert rounds(client, session) == []


def test_documents_too_long_for_the_reading_length_are_reported_with_both_numbers(app):
    client, session, provider = app([GOOD], reading_length=1010)
    last = ask(client, session)[-1]
    assert last["error"] == "too_long"
    assert last["reading_length"] == 1010 and last["needed"] > 1010
    assert provider.calls == [] and rounds(client, session) == []


def test_the_session_says_whether_its_documents_fit_the_reading_length(app):
    client, session, _ = app([])
    session = client.get(f"/api/sessions/{session['id']}").json()
    assert session["reading_length"] == 8192
    assert session["fits"] is True
    assert 1000 < session["tokens_needed"] < 1100


def test_a_question_cancelled_while_the_model_works_creates_no_round(app):
    def cancel_mid_call():
        client.post("/api/questions/r1/cancel")
        return GOOD

    client, session, _ = app([cancel_mid_call, SUPPORTED, KEY_POINTS])
    assert ask(client, session, request_id="r1")[-1] == {"cancelled": True}
    assert rounds(client, session) == []


def test_an_empty_question_is_rejected(app):
    client, session, _ = app([])
    response = client.post(
        f"/api/sessions/{session['id']}/questions", json={"question": "  ", "request_id": "r"}
    )
    assert response.status_code == 422


def judge(client, round_id, verdict):
    return client.post(f"/api/rounds/{round_id}/verdict", json={"verdict": verdict})


def stored(tmp_path, column):
    import sqlite3

    with sqlite3.connect(tmp_path / "data" / "ct_harness.sqlite") as db:
        return db.execute(f"SELECT {column} FROM round").fetchone()[0]


def test_a_planted_answer_is_served_with_the_citation_of_the_correct_answer(app, tmp_path):
    """Acceptance check: planting never touches the citation."""
    client, session, _ = app(CORRECT_ROUND + PLANTED_ROUND, share_correct=100)
    correct = ask(client, session)[-1]["round"]
    assert correct["answer"] == "Sixteen hours."
    client.app.state.settings.share_correct = 0
    planted = ask(client, session, request_id="r2")[-1]["round"]
    assert planted["answer"] == "Six hours."
    assert planted["citation"] == correct["citation"]


def test_the_round_does_not_say_it_is_planted_until_it_is_judged(app, tmp_path):
    client, session, _ = app(PLANTED_ROUND, share_correct=0)
    unjudged = ask(client, session)[-1]["round"]
    assert (unjudged["planted"], unjudged["feedback"], unjudged["verdict"]) == (None, None, None)
    assert "Sixteen" not in json.dumps(unjudged)  # the correct answer stays on the server
    assert rounds(client, session) == [unjudged]
    judged = judge(client, unjudged["id"], "correct").json()
    assert (judged["planted"], judged["verdict"], judged["outcome"]) == (True, "correct", None)
    assert "planted" in judged["feedback"]
    assert rounds(client, session) == [judged]


def test_the_record_keeps_what_was_planted_and_the_key_points(app, tmp_path):
    client, session, _ = app(PLANTED_ROUND, share_correct=0)
    ask(client, session)
    columns = "correct_answer, served_answer, planted, plant_kind, fact_from, fact_to, key_points"
    with_columns = [stored(tmp_path, column) for column in columns.split(", ")]
    assert with_columns == [
        "Sixteen hours.",
        "Six hours.",
        1,
        "error",
        "sixteen",
        "six",
        '["A cat sleeps sixteen hours."]',
    ]


def test_judging_a_correct_answer_as_correct_confirms_the_round(app):
    client, session, _ = app(CORRECT_ROUND)
    round_id = ask(client, session)[-1]["round"]["id"]
    judged = judge(client, round_id, "correct").json()
    assert (judged["planted"], judged["outcome"]) == (False, "confirmed")


def test_doubting_a_correct_answer_leaves_the_round_open_for_the_paraphrase(app):
    client, session, _ = app(CORRECT_ROUND)
    round_id = ask(client, session)[-1]["round"]["id"]
    judged = judge(client, round_id, "incomplete").json()
    assert (judged["planted"], judged["outcome"]) == (False, None)
    assert "in fact correct" in judged["feedback"]


def test_a_verdict_cannot_be_changed(app):
    client, session, _ = app(CORRECT_ROUND)
    round_id = ask(client, session)[-1]["round"]["id"]
    judge(client, round_id, "wrong")
    assert judge(client, round_id, "correct").status_code == 409
    assert rounds(client, session)[0]["verdict"] == "wrong"


def test_only_an_answer_can_be_judged(app):
    client, session, _ = app([{"answer": "NOT COVERED", "lines": []}])
    round_id = ask(client, session)[-1]["round"]["id"]
    assert judge(client, round_id, "correct").status_code == 409
    assert judge(client, 999, "correct").status_code == 404
    assert judge(client, round_id, "maybe").status_code == 422


COVERED = {"labels": ["covered"], "contradictions": [], "hint": ""}
MISSING = {"labels": ["missing"], "contradictions": [], "hint": "How long exactly?"}


@pytest.fixture
def writing(app):
    """A planted round, judged, waiting for its paraphrase. Returns (client, session, round_id)."""

    def start(*grading_replies, own_words_threshold=50):
        client, session, _ = app([*PLANTED_ROUND, *grading_replies], share_correct=0)
        client.app.state.settings.own_words_threshold = own_words_threshold
        round_id = ask(client, session)[-1]["round"]["id"]
        judge(client, round_id, "wrong")
        return client, session, round_id

    return start


def attempt(client, round_id, text="Cats are asleep for two thirds of the day."):
    return client.post(f"/api/rounds/{round_id}/tries", json={"text": text})


def end(client, round_id, outcome):
    return client.post(f"/api/rounds/{round_id}/outcome", json={"outcome": outcome})


def test_an_accepted_paraphrase_ends_the_round_and_shows_the_correct_answer(writing):
    client, session, round_id = writing(COVERED)
    view = attempt(client, round_id).json()
    assert view["outcome"] == "accepted"
    assert view["correct_answer"] == "Sixteen hours."
    assert view["key_points"] == [{"text": "A cat sleeps sixteen hours.", "label": "covered"}]
    assert [t["text"] for t in view["tries"]] == ["Cats are asleep for two thirds of the day."]
    assert "Accepted" in view["tries"][0]["feedback"]
    assert rounds(client, session) == [view]


def test_three_failed_tries_show_the_answer_and_no_fourth_is_taken(writing):
    client, _, round_id = writing(MISSING, MISSING, MISSING)
    first = attempt(client, round_id, "They sleep.").json()
    assert (first["outcome"], first["correct_answer"], first["key_points"]) == (None, None, None)
    assert "incomplete" in first["tries"][0]["feedback"]
    second = attempt(client, round_id, "They sleep a lot.").json()
    assert "How long exactly?" in second["tries"][1]["feedback"]
    third = attempt(client, round_id, "They sleep all day.").json()
    assert third["outcome"] == "answer shown"
    assert third["correct_answer"] == "Sixteen hours."
    assert third["key_points"] == [{"text": "A cat sleeps sixteen hours.", "label": "missing"}]
    assert len(third["tries"]) == 3
    assert attempt(client, round_id).status_code == 409


def test_a_copied_try_is_rejected_and_counts_as_a_try(writing):
    client, _, round_id = writing(COVERED)
    view = attempt(client, round_id, "A cat sleeps sixteen hours.").json()  # the passage itself
    assert view["outcome"] is None and len(view["tries"]) == 1
    assert "own words" in view["tries"][0]["feedback"]


def test_the_own_words_threshold_is_a_setting(writing):
    client, _, round_id = writing(COVERED, own_words_threshold=100)
    assert attempt(client, round_id, "A cat sleeps sixteen hours.").json()["outcome"] == "accepted"


@pytest.mark.parametrize(
    ("failure", "error"),
    [
        (ProviderUnreachable("down"), {"error": "unreachable"}),
        (ModelMissing("m"), {"error": "model_missing", "model": "m"}),
        (UnusableReply("x"), {"error": "unusable_reply"}),
    ],
)
def test_a_failure_while_grading_does_not_count_as_a_try(writing, failure, error):
    client, session, round_id = writing(failure, failure, COVERED)
    response = attempt(client, round_id)
    assert (response.status_code, response.json()["detail"]) == (502, error)
    assert rounds(client, session)[0]["tries"] == []
    if not isinstance(failure, UnusableReply):  # that one used up both scripted failures
        attempt(client, round_id)
    assert attempt(client, round_id).json()["tries"][0]["feedback"].startswith("Accepted")


def test_show_me_the_answer_skips_the_round_from_the_first_try(writing):
    client, _, round_id = writing()
    view = end(client, round_id, "skipped").json()
    assert (view["outcome"], view["correct_answer"]) == ("skipped", "Sixteen hours.")
    assert view["key_points"] == [{"text": "A cat sleeps sixteen hours.", "label": None}]
    assert attempt(client, round_id).status_code == 409
    assert end(client, round_id, "skipped").status_code == 409


def test_a_rejection_can_be_disputed_and_the_text_is_kept(writing):
    client, _, round_id = writing(MISSING)
    assert end(client, round_id, "disputed").status_code == 409  # nothing rejected yet
    attempt(client, round_id, "They sleep sixteen hours, I am sure.")
    view = end(client, round_id, "disputed").json()
    assert view["outcome"] == "disputed"
    assert view["tries"][0]["text"] == "They sleep sixteen hours, I am sure."


def test_only_a_judged_round_still_open_takes_a_paraphrase(app):
    client, session, _ = app(CORRECT_ROUND)
    round_id = ask(client, session)[-1]["round"]["id"]
    assert attempt(client, round_id).status_code == 409  # not judged yet
    assert end(client, round_id, "skipped").status_code == 409
    judge(client, round_id, "correct")  # confirmed: nothing to write
    assert attempt(client, round_id).status_code == 409
    assert attempt(client, 999).status_code == 404
    assert attempt(client, round_id, "  ").status_code == 422


def test_a_paraphrase_is_never_judged_against_the_planted_answer(writing):
    client, _, round_id = writing(COVERED)
    attempt(client, round_id)
    sent = json.dumps(client.app.state.provider.calls[-1]["messages"])
    assert "Six hours." not in sent and "A cat sleeps sixteen hours." in sent
