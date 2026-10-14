import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.providers.base import ModelMissing, ProviderUnreachable, UnusableReply
from app.providers.fake import FakeProvider
from tests import pdfs
from tests.fakes import FakeEmbedder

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

    def start(
        replies,
        reading_length=8192,
        files=(("notes.pdf", NOTES),),
        share_correct=100,
        session_share=None,  # the share chosen for this one session when it starts
    ):
        provider = FakeProvider(version="0.40.2", replies=replies)
        client = TestClient(
            create_app(
                provider,
                embedder=FakeEmbedder(),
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
        fields = {} if session_share is None else {"share_correct": session_share}
        started = client.post("/api/sessions", files=uploads, data=fields)
        return client, json.loads(started.text.splitlines()[-1])["session"], provider

    return start


def again(client, tmp_path):
    """A second session on the same notes, taking the settings as they are now."""
    files = [("files", ("notes.pdf", (tmp_path / "notes.pdf").read_bytes(), "application/pdf"))]
    return json.loads(client.post("/api/sessions", files=files).text.splitlines()[-1])["session"]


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
        "mode": "full text",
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


# Twelve pages of five paragraphs: too long for a reading length of 2,048, so searched.
FILLER = "is a paragraph about something else entirely, written to make the notes long."
LONG_NOTES = [
    pdfs.paragraphs(*[[f"Paragraph {page}.{n} {FILLER}"] * 2 for n in range(5)])
    for page in range(11)
] + [pdfs.paragraphs(["A cat sleeps sixteen hours a day, most of it in the afternoon."])]
SEARCHED = {"reading_length": 2048, "files": (("long.pdf", LONG_NOTES),)}
CAT_LINE = 111  # the last line of the long notes


def test_documents_too_long_for_the_reading_length_are_searched(app):
    client, session, provider = app([{**GOOD, "lines": [CAT_LINE]}, *CORRECT_ROUND[1:]], **SEARCHED)
    assert session["fits"] is False
    events = ask(client, session)
    assert events[0] == {"status": "searching"}
    round_ = events[-1]["round"]
    assert round_["mode"] == "search" and round_["citation"][0]["page"] == 12
    sent = provider.calls[0]["messages"][-1]["content"]
    assert "sixteen hours" in sent and sent.count("Paragraph") < 110
    assert rounds(client, session)[0]["mode"] == "search"


def test_a_session_that_fits_reads_the_full_text(app):
    client, session, _ = app(CORRECT_ROUND)
    events = ask(client, session)
    assert {"status": "searching"} not in events
    assert events[-1]["round"]["mode"] == "full text"


def test_nothing_found_in_both_batches_is_not_found(app):
    nothing = {"answer": "No.", "lines": []}
    client, session, _ = app([nothing, nothing], **SEARCHED)
    assert ask(client, session)[-1]["round"]["outcome"] == "not found"


def test_a_long_session_is_indexed_when_it_starts_and_unindexed_when_deleted(app, tmp_path):
    client, session, _ = app([], **SEARCHED)
    db = sqlite3.connect(tmp_path / "data" / "ct_harness.sqlite")
    count = "SELECT COUNT(*) FROM paragraph_text WHERE session_id = ?"
    assert db.execute(count, (session["id"],)).fetchone()[0] > 0
    client.delete(f"/api/sessions/{session['id']}")
    assert db.execute(count, (session["id"],)).fetchone()[0] == 0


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
    client.put("/api/settings", json={"share_correct": 0})
    always_planted = again(client, tmp_path)
    planted = ask(client, always_planted, request_id="r2")[-1]["round"]
    assert planted["answer"] == "Six hours."
    place = ("page", "paragraph", "line_from", "line_to", "text")
    assert [[p[k] for k in place] for p in planted["citation"]] == [
        [p[k] for k in place] for p in correct["citation"]
    ]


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
def writing(app, tmp_path):
    """A planted round, judged, waiting for its paraphrase. Returns (client, session, round_id)."""

    def start(*grading_replies, own_words_threshold=50):
        client, session, _ = app([*PLANTED_ROUND, *grading_replies], share_correct=0)
        if own_words_threshold != 50:  # fixed when a session starts, so start another
            client.put("/api/settings", json={"own_words_threshold": own_words_threshold})
            session = again(client, tmp_path)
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


# Sprint 5: what a session fixes when it starts, closing, and failures that are not the model's.


def test_an_edited_answer_prompt_reaches_the_answer_call_and_no_other(app, tmp_path):
    """Acceptance check: the student's prompt cannot reveal or change what is planted."""
    client, _, provider = app([*PLANTED_ROUND, MISSING], share_correct=0)
    client.put("/api/settings", json={"answer_prompt": "Answer like a PIRATE-MARKER."})
    session = again(client, tmp_path)
    round_id = ask(client, session)[-1]["round"]["id"]
    judge(client, round_id, "wrong")
    attempt(client, round_id)
    sent = [json.dumps(call["messages"]) for call in provider.calls]
    assert len(sent) == 6  # answer, support, key points, plant, planted check, grading
    assert "PIRATE-MARKER" in sent[0]
    assert not any("PIRATE-MARKER" in other for other in sent[1:])


def test_what_a_session_fixed_at_its_start_ignores_later_changes(app):
    client, session, provider = app(CORRECT_ROUND, share_correct=100)
    client.put("/api/settings", json={"share_correct": 0, "answer_prompt": "LATER-MARKER"})
    served = ask(client, session)[-1]["round"]
    assert served["answer"] == "Sixteen hours."  # still never planted
    assert "LATER-MARKER" not in json.dumps(provider.calls[0]["messages"])


def test_the_model_and_reading_length_apply_at_once(app):
    client, session, provider = app(CORRECT_ROUND)
    client.put("/api/settings", json={"model": "other:1b", "reading_length": 4096})
    ask(client, session)
    assert (provider.calls[0]["model"], provider.calls[0]["reading_length"]) == ("other:1b", 4096)


def test_the_share_of_correct_answers_can_be_set_for_one_session(app):
    client, session, _ = app(PLANTED_ROUND, share_correct=100, session_share=0)
    assert ask(client, session)[-1]["round"]["answer"] == "Six hours."
    assert client.get("/api/settings").json()["share_correct"] == 100


def test_closing_a_session_abandons_unfinished_rounds_and_takes_no_more_questions(app):
    client, session, _ = app(CORRECT_ROUND * 2 + PLANTED_ROUND, share_correct=100)
    finished = ask(client, session)[-1]["round"]["id"]
    judge(client, finished, "correct")
    unjudged = ask(client, session, request_id="r2")[-1]["round"]["id"]
    client.post(f"/api/sessions/{session['id']}/close")
    first, second = rounds(client, session)
    assert (first["outcome"], second["outcome"]) == ("confirmed", "abandoned")
    # nothing is left to protect in a closed session: the replay shows what the answer was
    assert (second["planted"], second["correct_answer"]) == (False, "Sixteen hours.")
    assert (
        client.post(f"/api/rounds/{unjudged}/verdict", json={"verdict": "wrong"}).status_code == 409
    )
    asked = client.post(
        f"/api/sessions/{session['id']}/questions", json={"question": "q", "request_id": "r3"}
    )
    assert asked.status_code == 409


def test_a_failed_model_call_is_written_to_the_log_and_not_to_the_record(app):
    client, session, _ = app([ProviderUnreachable("connection refused by test")])
    ask(client, session)
    assert "connection refused by test" in client.get("/api/log").text
    assert rounds(client, session) == []


def test_when_the_round_cannot_be_saved_the_student_is_told(app, tmp_path):
    database = tmp_path / "data" / "ct_harness.sqlite"

    def disk_goes_read_only():
        database.chmod(0o444)
        return KEY_POINTS

    client, session, _ = app([GOOD, SUPPORTED, disk_goes_read_only])
    try:
        assert ask(client, session)[-1] == {"error": "cannot_save"}
        refused = client.put("/api/settings", json={"share_correct": 5})
        assert (refused.status_code, refused.json()["detail"]) == (507, {"error": "cannot_save"})
    finally:
        database.chmod(0o644)
    assert rounds(client, session) == []
