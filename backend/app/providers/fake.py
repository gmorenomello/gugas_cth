"""A scripted provider for tests. Never calls a model."""

from app.providers.base import PromptTooLong, ProviderUnreachable


class FakeProvider:
    def __init__(self, version: str | None, replies: list[dict] | None = None, tokens_per_word=1):
        self._version = version
        self._replies = list(replies or [])
        self._tokens_per_word = tokens_per_word

    def version(self) -> str:
        if self._version is None:
            raise ProviderUnreachable("fake provider is switched off")
        return self._version

    def chat_json(self, model, messages, schema, reading_length) -> dict:
        words = sum(len(m["content"].split()) for m in messages)
        if words * self._tokens_per_word > reading_length:
            raise PromptTooLong(f"{words} words do not fit {reading_length}")
        return self._replies.pop(0)
