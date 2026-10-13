import json

from app.providers.base import ProviderUnreachable
from app.report import REPORT_PROMPT_DEFAULT, REPORT_PROMPT_FIXED
from tests.test_rounds_api import CORRECT_ROUND, PLANTED_ROUND, app, ask  # noqa: F401

PROSE = {"strengths": ["You read closely."], "weaknesses": [], "reading": []}


def play(client, session, rounds, verdict="correct"):
    """Asks and judges that many questions, then closes the session."""
    for number in range(rounds):
        round_id = ask(client, session, request_id=f"r{number}")[-1]["round"]["id"]
        client.post(f"/api/rounds/{round_id}/verdict", json={"verdict": verdict})
    client.post(f"/api/sessions/{session['id']}/close")
    return f"/api/sessions/{session['id']}"


def test_export_and_report_wait_for_the_session_to_be_closed(app):  # noqa: F811
    client, session, _ = app(CORRECT_ROUND)
    ask(client, session)
    for path in ("export", "report", "report.md"):
        assert client.get(f"/api/sessions/{session['id']}/{path}").status_code == 409
        assert client.get(f"/api/sessions/999/{path}").status_code == 404
    assert client.post(f"/api/sessions/{session['id']}/report").status_code == 409


def test_the_export_is_one_line_of_alternating_messages_with_the_planted_flag(app):  # noqa: F811
    client, session, _ = app(PLANTED_ROUND, share_correct=0)
    url = play(client, session, 1, verdict="wrong")
    response = client.get(f"{url}/export")
    assert f'filename="session-{session["id"]}.jsonl"' in response.headers["content-disposition"]
    (line,) = response.text.splitlines()
    exported = json.loads(line)
    assert [m["role"] for m in exported["messages"]] == ["user", "assistant"] * 2
    assert exported["messages"][1]["content"].startswith("Six hours.")
    (entry,) = exported["rounds"]
    assert entry["planted"] is True and entry["fact_to"] == "six"
    assert entry["outcome"] == "abandoned" and entry["verdict"] == "wrong"
    assert entry["citation"][0]["text"] == "A cat sleeps sixteen hours."
    assert entry["model"] == "m" and entry["mode"] == "full text"
    assert exported["share_correct"] == 0 and exported["app_version"]
    assert exported["documents"] == [{"name": "notes.pdf", "page_count": 1}]


def test_the_report_has_its_numbers_before_any_model_call(app):  # noqa: F811
    client, session, provider = app(CORRECT_ROUND * 2)
    url = play(client, session, 2)
    calls = len(provider.calls)
    report = client.get(f"{url}/report").json()
    assert report["numbers"]["judging"]["correct_confirmed"] == 2
    assert report["numbers"]["session"]["rounds"] == 2
    assert report["prose"] is None and report["enough"] is False
    assert len(provider.calls) == calls


def test_a_short_session_gets_no_prose_and_no_model_call(app):  # noqa: F811
    client, session, provider = app(CORRECT_ROUND * 4)
    url = play(client, session, 4)
    calls = len(provider.calls)
    report = client.post(f"{url}/report").json()
    assert report["prose"] is None and report["min_rounds"] == 5
    assert len(provider.calls) == calls


def test_writing_the_report_again_keeps_the_numbers_and_replaces_the_prose(app):  # noqa: F811
    again = {**PROSE, "strengths": ["You are careful."]}
    client, session, provider = app([*CORRECT_ROUND * 5, PROSE, again])
    url = play(client, session, 5)
    first = client.post(f"{url}/report").json()
    assert first["prose"] == PROSE and first["enough"] is True and first["written_at"]
    assert client.get(f"{url}/report").json() == first
    second = client.post(f"{url}/report").json()
    assert second["prose"] == again
    assert second["numbers"] == first["numbers"]
    assert second["reading"] == first["reading"]


def test_the_report_prompt_is_read_when_the_report_is_written_and_reaches_no_other_call(app):  # noqa: F811
    client, session, provider = app([*CORRECT_ROUND * 5, PROSE, PROSE])
    client.put("/api/settings", json={"report_prompt": "Write as a pirate."})
    url = play(client, session, 5)
    client.post(f"{url}/report")
    client.put("/api/settings", json={"report_prompt": "Write in French."})
    client.post(f"{url}/report")
    systems = [call["messages"][0]["content"] for call in provider.calls]
    assert systems[-2] == f"{REPORT_PROMPT_FIXED}\nWrite as a pirate."
    assert systems[-1] == f"{REPORT_PROMPT_FIXED}\nWrite in French."
    assert not any("pirate" in system for system in systems[:-2])


def test_the_default_report_prompt_is_used_and_shown_until_it_is_changed(app):  # noqa: F811
    client, session, provider = app([*CORRECT_ROUND * 5, PROSE])
    settings = client.get("/api/settings").json()
    assert settings["report_prompt"] == REPORT_PROMPT_DEFAULT
    assert settings["report_prompt_default"] == REPORT_PROMPT_DEFAULT
    assert settings["report_prompt_fixed"] == REPORT_PROMPT_FIXED
    client.post(f"{play(client, session, 5)}/report")
    assert provider.calls[-1]["messages"][0]["content"].endswith(REPORT_PROMPT_DEFAULT)


def test_a_failed_report_keeps_the_one_already_written_and_is_logged(app):  # noqa: F811
    client, session, _ = app([*CORRECT_ROUND * 5, PROSE, ProviderUnreachable("down")])
    url = play(client, session, 5)
    client.post(f"{url}/report")
    failed = client.post(f"{url}/report")
    assert failed.status_code == 502
    assert failed.json()["detail"] == {"error": "unreachable"}
    assert client.get(f"{url}/report").json()["prose"] == PROSE
    assert "model call failed" in client.get("/api/log").text


def test_the_report_downloads_as_markdown(app):  # noqa: F811
    client, session, _ = app([*CORRECT_ROUND * 5, PROSE])
    url = play(client, session, 5)
    client.post(f"{url}/report")
    response = client.get(f"{url}/report.md")
    assert response.headers["content-type"].startswith("text/markdown")
    assert f'filename="report-{session["id"]}.md"' in response.headers["content-disposition"]
    assert response.text.startswith("# Report: notes\n")
    assert "| Correct answers | 5 | 0 |" in response.text
    assert "- You read closely." in response.text


def test_deleting_a_session_deletes_its_report(app):  # noqa: F811
    client, session, _ = app([*CORRECT_ROUND * 5, PROSE])
    url = play(client, session, 5)
    client.post(f"{url}/report")
    assert client.delete(url).status_code == 204
    assert client.get(f"{url}/report").status_code == 404
