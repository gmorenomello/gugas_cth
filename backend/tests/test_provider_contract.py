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


@pytest.mark.live
def test_ollama_lists_its_installed_models_with_their_size():
    provider = OllamaProvider(os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    chosen = next(model for model in provider.models() if model["name"] == LIVE_MODEL)
    assert chosen["size"] > 1_000_000 and chosen["context_length"] >= 2048
    assert chosen["parameter_size"].endswith("B")


@pytest.mark.live
def test_ollama_says_when_a_download_fails():
    from app.providers.base import DownloadFailed

    provider = OllamaProvider(os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    with pytest.raises(DownloadFailed):
        list(provider.pull("ct-harness-no-such-model"))


def test_something_that_is_not_ollama_counts_as_unreachable():
    import http.server
    import threading

    server = http.server.HTTPServer(("127.0.0.1", 0), http.server.SimpleHTTPRequestHandler)
    threading.Thread(target=server.handle_request, daemon=True).start()
    with pytest.raises(ProviderUnreachable):
        OllamaProvider(f"http://127.0.0.1:{server.server_port}").version()
    server.server_close()


@pytest.mark.parametrize(
    "content",
    [
        '{"supported": true}',
        '```json\n{"supported": true}\n```',
        ' ```\n{"supported": true}\n``` \n',
    ],
)
def test_a_reply_wrapped_in_a_code_fence_is_still_read(content):
    """Ollama Cloud does not enforce the reply shape, and its models often add a fence."""
    from app.providers.ollama import parse_reply

    assert parse_reply(content) == {"supported": True}


@pytest.mark.parametrize("content", ["# Repetition", "[1, 2]", "```json\nnot json\n```"])
def test_a_reply_that_is_not_a_json_object_is_unusable(content):
    from app.providers.base import UnusableReply
    from app.providers.ollama import parse_reply

    with pytest.raises(UnusableReply):
        parse_reply(content)
