"""The provider interface: the one seam between CT_Harness and a model backend."""

import re
from collections.abc import Iterator
from typing import Protocol

# Oldest Ollama on which refusing an oversized prompt (instead of silently cutting it) is proven.
MINIMUM_VERSION = "0.40.2"


class ProviderUnreachable(Exception):
    """The model backend did not answer."""


class PromptTooLong(Exception):
    """The prompt does not fit the reading length. Never sent truncated."""


class UnusableReply(Exception):
    """The model answered, but not with the JSON it was asked for."""


class ModelMissing(Exception):
    """The chosen model is not installed on the provider."""


class DownloadFailed(Exception):
    """A model download stopped before it finished."""


class Provider(Protocol):
    def configure(self, address: str, api_key: str) -> None: ...

    def version(self) -> str: ...

    def models(self) -> list[dict]:
        """The installed models: name, size in bytes, parameter_size and context_length."""

    def pull(self, model: str) -> Iterator[dict]:
        """Downloads a model, yielding status with total and completed bytes when known."""

    def chat_json(
        self, model: str, messages: list[dict], schema: dict, reading_length: int
    ) -> dict: ...


def meets_minimum(version: str, minimum: str = MINIMUM_VERSION) -> bool:
    match = re.match(r"(\d+)\.(\d+)\.(\d+)", version or "")
    if not match:
        return False
    return tuple(map(int, match.groups())) >= tuple(map(int, minimum.split(".")))
