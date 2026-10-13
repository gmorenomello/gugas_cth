import json

import httpx

from app.providers.base import ModelMissing, PromptTooLong, ProviderUnreachable, UnusableReply


class OllamaProvider:
    def __init__(self, url: str, timeout: float = 600):
        self._client = httpx.Client(base_url=url, timeout=timeout)

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            return self._client.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            raise ProviderUnreachable(str(error)) from error

    def version(self) -> str:
        return self._request("GET", "/api/version").json()["version"]

    def chat_json(self, model, messages, schema, reading_length) -> dict:
        body = {
            "model": model,
            "messages": messages,
            "format": schema,
            "stream": False,
            "options": {"num_ctx": reading_length},
            # Without these Ollama cuts an oversized prompt and answers anyway (HTTP 200).
            "truncate": False,
            "shift": False,
        }
        response = self._request("POST", "/api/chat", json=body)
        if response.status_code == 400 and "context" in response.text:
            raise PromptTooLong(response.text)
        if response.status_code == 404:
            raise ModelMissing(model)
        response.raise_for_status()
        try:
            return json.loads(response.json()["message"]["content"])
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise UnusableReply(response.text[:500]) from error
