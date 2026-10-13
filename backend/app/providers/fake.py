"""A scripted provider for tests. Never calls a model."""

from app.providers.base import PromptTooLong, ProviderUnreachable


class FakeProvider:
    def __init__(self, version: str | None, replies=None, tokens_per_word=1):
        """replies are handed out in order; an exception is raised instead,
        and a function is called for its reply (to act in the middle of a call)."""
        self._version = version
        self._replies = iter(replies or [])
        self._tokens_per_word = tokens_per_word
        self.calls: list[dict] = []

    def version(self) -> str:
        if self._version is None:
            raise ProviderUnreachable("fake provider is switched off")
        return self._version

    def chat_json(self, model, messages, schema, reading_length) -> dict:
        self.calls.append({"model": model, "messages": messages, "reading_length": reading_length})
        words = sum(len(m["content"].split()) for m in messages)
        if words * self._tokens_per_word > reading_length:
            raise PromptTooLong(f"{words} words do not fit {reading_length}")
        reply = next(self._replies)
        if callable(reply):
            reply = reply()
        if isinstance(reply, Exception):
            raise reply
        return reply
