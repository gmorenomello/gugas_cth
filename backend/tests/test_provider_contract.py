"""One contract, run against the fake provider always and against a real Ollama with -m live."""

import os

import pytest

from app.providers.base import PromptTooLong, ProviderUnreachable, meets_minimum
from app.providers.fake import FakeProvider
from app.providers.ollama import OllamaProvider

LIVE_MODEL = os.environ.get("CT_LIVE_MODEL", "gemma4:latest")
SCHEMA = {"type": "object", "properties": {"title": {"type": "string"}}, "required": ["title"]}


@pytest.fixture(
    params=[
        pytest.param("fake", id="fake"),
        pytest.param("ollama", id="ollama", marks=pytest.mark.live),
    ]
)
def provider(request):
    if request.param == "fake":
        return FakeProvider(version="0.40.2", replies=[{"title": "A"}], tokens_per_word=1)
    return OllamaProvider(os.environ.get("OLLAMA_URL", "http://localhost:11434"))


def ask(provider, text, reading_length):
    messages = [{"role": "user", "content": text + "\n\nGive this text a title."}]
    return provider.chat_json(LIVE_MODEL, messages, SCHEMA, reading_length)


def test_reports_a_supported_version(provider):
    assert meets_minimum(provider.version())


def test_returns_the_reply_as_a_dict(provider):
    assert isinstance(ask(provider, "Cats sleep most of the day.", 2048)["title"], str)


def test_refuses_a_prompt_longer_than_the_reading_length(provider):
    # Ollama's default is to cut the prompt silently and still answer. We must get an error.
    with pytest.raises(PromptTooLong):
        ask(provider, "word " * 6000, 2048)


def test_unreachable_provider_says_so():
    with pytest.raises(ProviderUnreachable):
        OllamaProvider("http://127.0.0.1:9").version()


def test_the_scripted_provider_answers_by_the_shape_asked_for():
    from app.providers.fake import ScriptedProvider

    provider = ScriptedProvider([{"a": 1}, {"b": 1, "c": 1}, {"a": 2}])

    def ask(*required):
        return provider.chat_json("m", [], {"required": list(required)}, 8192)

    assert [ask("a"), ask("c", "b"), ask("a"), ask("a")] == [
        {"a": 1},
        {"b": 1, "c": 1},
        {"a": 2},
        {"a": 1},
    ]
