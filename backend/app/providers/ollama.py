import json
import re

import httpx

from app.providers.base import (
    DownloadFailed,
    ModelMissing,
    PromptTooLong,
    ProviderUnreachable,
    UnusableReply,
)


def parse_reply(content: str) -> dict:
    """The model's reply as a JSON object. Local Ollama enforces the shape asked for; Ollama
    Cloud does not, and its models often wrap the JSON in a Markdown code fence."""
    fenced = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", content or "", re.DOTALL)
    try:
        reply = json.loads(fenced[1] if fenced else content)
    except (json.JSONDecodeError, TypeError) as error:
        raise UnusableReply(str(content)[:500]) from error
    if not isinstance(reply, dict):
        raise UnusableReply(str(content)[:500])
    return reply


class OllamaProvider:
    def __init__(self, url: str, api_key: str = "", timeout: float = 600):
        self._timeout = timeout
        self.configure(url, api_key)

    def configure(self, address: str, api_key: str) -> None:
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.Client(base_url=address, timeout=self._timeout, headers=headers)

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            return self._client.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            raise ProviderUnreachable(str(error)) from error

    def _read(self, path: str) -> dict:
        response = self._request("GET", path)
        try:
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as error:  # something answers there, but not Ollama
            raise ProviderUnreachable(f"{path}: {response.text[:200]}") from error

    def version(self) -> str:
        return self._read("/api/version").get("version", "")

    def models(self) -> list[dict]:
        return [
            {
                "name": model["name"],
                "size": model.get("size"),
                "parameter_size": (model.get("details") or {}).get("parameter_size"),
                "context_length": (model.get("details") or {}).get("context_length"),
            }
            for model in self._read("/api/tags").get("models", [])
        ]

    def pull(self, model: str):
        try:
            with self._client.stream("POST", "/api/pull", json={"model": model}) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    event = json.loads(line) if line else {}
                    if "error" in event:  # Ollama reports a failed download inside an HTTP 200
                        raise DownloadFailed(event["error"])
                    yield event
        except (httpx.HTTPError, ValueError) as error:
            raise DownloadFailed(str(error)) from error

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
            content = response.json()["message"]["content"]
        except (ValueError, KeyError, TypeError) as error:
            raise UnusableReply(response.text[:500]) from error
        return parse_reply(content)
