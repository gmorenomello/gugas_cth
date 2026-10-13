import json

import datasets

from app.export import export
from app.rounds.verdict import feedback
from tests.records import a_record, a_round, a_try

FAILED = "Your answer is incomplete: something the question needs is missing."
EVERY_KIND = a_record(
    a_round(),
    a_round(
        "accepted", "wrong", planted=True, tries=[a_try("Some.", ["missing"], FAILED), a_try()]
    ),
    a_round("answer shown", "correct", planted=True, tries=[a_try("x", ["missing"], FAILED)] * 3),
    a_round("skipped", "incomplete"),
    a_round("disputed", "wrong", tries=[a_try("Sixteen.", ["missing"], FAILED)]),
    a_round("not covered"),
    a_round("unreliable"),
    a_round("abandoned", None),
    a_round("abandoned", "wrong", planted=True),
)


def roles(exported):
    return [message["role"] for message in exported["messages"]]


def messages_of(exported, number):
    entry = exported["rounds"][number - 1]
    return exported["messages"][entry["first_message"] : entry["last_message"] + 1]


def test_a_confirmed_round_is_a_question_an_answer_a_verdict_and_its_feedback():
    exported = export(a_record(a_round()))
    assert exported["messages"] == [
        {"role": "user", "content": "How long do cats sleep?"},
        {
            "role": "assistant",
            "content": "Sixteen hours.\n\n"
            'Citation: notes.pdf, page 1, paragraph 1, line 2: "A cat sleeps sixteen hours."',
        },
        {"role": "user", "content": "Verdict: correct"},
        {"role": "assistant", "content": feedback(False, "correct")},
    ]


def test_a_planted_answer_is_exported_as_it_was_served_and_flagged():
    exported = export(EVERY_KIND)
    assert messages_of(exported, 2)[1]["content"].startswith("Six hours.")
    assert exported["rounds"][1]["planted"] is True
    assert exported["rounds"][1]["correct_answer"] == "Sixteen hours."
    assert exported["rounds"][0]["planted"] is False


def test_each_try_is_a_message_followed_by_its_feedback():
    contents = [message["content"] for message in messages_of(export(EVERY_KIND), 2)]
    assert contents[4:] == ["Some.", FAILED, "Cats sleep sixteen hours a day.", "Accepted."]


def test_the_correct_answer_shown_at_the_end_is_part_of_the_last_message():
    exported = export(EVERY_KIND)
    assert messages_of(exported, 3)[-1]["content"] == f"{FAILED}\n\nCorrect answer: Sixteen hours."
    assert [message["content"] for message in messages_of(exported, 4)[-2:]] == [
        "Show me the answer.",
        "Correct answer: Sixteen hours.",
    ]
    assert [message["content"] for message in messages_of(exported, 5)[-2:]] == [
        "I think my answer was right.",
        "Correct answer: Sixteen hours.",
    ]


def test_a_question_with_no_answer_still_gets_a_reply():
    exported = export(EVERY_KIND)
    assert [message["role"] for message in messages_of(exported, 6)] == ["user", "assistant"]
    assert "do not answer" in messages_of(exported, 6)[1]["content"]
    assert "reliably" in messages_of(exported, 7)[1]["content"]


def test_messages_strictly_alternate_whatever_happened_in_a_round():
    exported = export(EVERY_KIND)
    assert roles(exported) == ["user", "assistant"] * (len(exported["messages"]) // 2)
    assert all(set(message) == {"role", "content"} for message in exported["messages"])
    assert exported["rounds"][-1]["last_message"] == len(exported["messages"]) - 1


def test_the_export_carries_the_fixed_settings_and_avoids_names_trainers_give_meaning_to():
    exported = export(EVERY_KIND)
    assert exported["share_correct"] == 60
    assert exported["own_words_threshold"] == 50
    assert exported["answer_prompt"] == "Answer in one or two sentences."
    assert exported["documents"] == [{"name": "notes.pdf", "page_count": 1}]
    assert exported["app_version"] == "0.6.0"
    reserved = {"prompt", "completion", "text", "tools", "images", "chat_template_kwargs"}
    assert not reserved & set(exported) and "conversations" not in exported


def test_every_round_entry_has_the_same_fields():
    exported = export(EVERY_KIND)
    assert len({frozenset(entry) for entry in exported["rounds"]}) == 1
    assert len({frozenset(t) for entry in exported["rounds"] for t in entry["tries"]}) == 1


def test_the_file_loads_with_the_hugging_face_loader(tmp_path):
    path = tmp_path / "session-7.jsonl"
    path.write_text(json.dumps(export(EVERY_KIND)) + "\n")
    loaded = datasets.load_dataset("json", data_files=str(path), split="train")
    assert len(loaded) == 1
    assert [m["role"] for m in loaded[0]["messages"]][:4] == ["user", "assistant"] * 2
    assert loaded[0]["rounds"][1]["planted"] is True
    assert loaded[0]["rounds"][5]["correct_answer"] is None
