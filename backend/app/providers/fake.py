"""A scripted provider for tests. Never calls a model."""

import itertools

from app.providers.base import DownloadFailed, PromptTooLong, ProviderUnreachable


class FakeProvider:
    def __init__(self, version: str | None, replies=None, tokens_per_word=1, models=(), pulls=()):
        """replies are handed out in order; an exception is raised instead,
        and a function is called for its reply (to act in the middle of a call).
        pulls is the progress of every download; an exception in it makes the download fail."""
        self._version = version
        self._models, self._pulls = list(models), pulls
        self.configured: tuple[str, str] | None = None
        self._replies = iter(replies or [])
        self._tokens_per_word = tokens_per_word
        self.calls: list[dict] = []

    def version(self) -> str:
        if self._version is None:
            raise ProviderUnreachable("fake provider is switched off")
        return self._version

    def configure(self, address, api_key) -> None:
        self.configured = (address, api_key)

    def models(self) -> list[dict]:
        self.version()
        return self._models

    def pull(self, model):
        for event in self._pulls:
            if isinstance(event, DownloadFailed):
                raise event
            yield event
        self._models.append({"name": model})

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


class ScriptedProvider:
    """For the end-to-end test: each call gets the next scripted reply of the shape it asks
    for, round and round, so the script does not depend on how many calls a round makes."""

    def __init__(self, replies: list[dict]):
        by_shape: dict[frozenset, list[dict]] = {}
        for reply in replies:
            by_shape.setdefault(frozenset(reply), []).append(reply)
        self._replies = {shape: itertools.cycle(same) for shape, same in by_shape.items()}

    def configure(self, address, api_key) -> None:
        pass

    def version(self) -> str:
        return "0.40.2"

    def models(self) -> list[dict]:
        return [{"name": "gemma4:latest", "size": 9_600_000_000, "parameter_size": "8.0B",
                 "context_length": 131072}]  # fmt: skip

    def pull(self, model):
        yield {"status": "success"}

    def chat_json(self, model, messages, schema, reading_length) -> dict:
        return next(self._replies[frozenset(schema["required"])])
