"""What the student can adjust (spec section 9), kept in the database.

Model, reading length and address apply at once. The share of correct answers, the own-words
threshold and the answer prompt are copied into each session when it starts.
"""

import json
import re
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.providers.base import DownloadFailed, Provider, ProviderUnreachable
from app.rounds.pipeline import ANSWER_PROMPT_DEFAULT, ANSWER_PROMPT_FIXED, PROMPTS
from app.storage import Storage

REPORT_PROMPT_FIXED = (PROMPTS / "report_fixed.md").read_text().strip()
REPORT_PROMPT_DEFAULT = (PROMPTS / "report.md").read_text().strip()
PROMPT_DEFAULTS = {"answer_prompt": ANSWER_PROMPT_DEFAULT, "report_prompt": REPORT_PROMPT_DEFAULT}
PROMPT_LIMIT = 2000  # characters
SHIPPED_MODELS = json.loads((Path(__file__).parent / "models.json").read_text())
THIS_MACHINE = ("localhost", "127.0.0.1", "::1", "host.docker.internal")


@dataclass
class Settings:
    model: str
    reading_length: int
    share_correct: int  # percentage of answers served correct; the rest are planted
    # a try with a larger percentage of copied words is rejected
    own_words_threshold: int = 50
    answer_prompt: str = ""  # the student's part of the answer prompt; empty means the default
    report_prompt: str = ""  # the same for the report; read when a report is written
    address: str = "http://localhost:11434"
    api_key: str = ""


class Changes(BaseModel):
    model: str | None = Field(None, min_length=1, max_length=200)
    reading_length: int | None = Field(None, ge=2048, le=1_048_576)
    share_correct: int | None = Field(None, ge=0, le=100, multiple_of=5)
    own_words_threshold: int | None = Field(None, ge=0, le=100)
    answer_prompt: str | None = Field(None, max_length=PROMPT_LIMIT)
    report_prompt: str | None = Field(None, max_length=PROMPT_LIMIT)
    address: str | None = Field(None, pattern=r"^https?://[^\s/]+\S*$", max_length=500)
    api_key: str | None = Field(None, max_length=500)


class Download(BaseModel):
    name: str = Field(min_length=1, max_length=200)


def off_machine(address: str) -> bool:
    """Whether documents and questions sent to this address leave the student's computer."""
    return urlsplit(address).hostname not in THIS_MACHINE


def same_model(chosen: str, installed: str) -> bool:
    def full(name):
        return name if ":" in name else f"{name}:latest"

    return full(chosen) == full(installed)


def small(parameter_size: str | None) -> bool:
    """Below the 8B class, the smallest that passed the citation prototype."""
    match = re.fullmatch(r"([\d.]+)([MB])", parameter_size or "")
    if not match:
        return False
    return float(match[1]) * {"M": 0.001, "B": 1}[match[2]] < 8


def load(storage: Storage, defaults: Settings) -> Settings:
    with storage.connect() as db:
        stored = {
            row["name"]: json.loads(row["value"]) for row in db.execute("SELECT * FROM setting")
        }
    return replace(defaults, **{name: stored[name] for name in asdict(defaults) if name in stored})


def installed_models(provider: Provider) -> list[dict]:
    try:
        return provider.models()
    except ProviderUnreachable:
        return []


def settings_router(
    storage: Storage, provider: Provider, settings: Settings, defaults: Settings
) -> APIRouter:
    router = APIRouter(prefix="/api")

    def view() -> dict:
        return {
            **asdict(settings),
            "answer_prompt": settings.answer_prompt or ANSWER_PROMPT_DEFAULT,
            "answer_prompt_default": ANSWER_PROMPT_DEFAULT,
            "answer_prompt_fixed": ANSWER_PROMPT_FIXED,
            "report_prompt": settings.report_prompt or REPORT_PROMPT_DEFAULT,
            "report_prompt_default": REPORT_PROMPT_DEFAULT,
            "report_prompt_fixed": REPORT_PROMPT_FIXED,
            "prompt_limit": PROMPT_LIMIT,
            "off_machine": off_machine(settings.address),
        }

    def apply(values: dict) -> None:
        for name, value in values.items():
            setattr(settings, name, value)
        provider.configure(settings.address, settings.api_key)

    @router.get("/settings")
    def read_settings():
        return view()

    @router.put("/settings")
    def change_settings(changes: Changes):
        values = changes.model_dump(exclude_none=True)
        for name, default in PROMPT_DEFAULTS.items():
            if name in values:  # the default is stored as "no prompt of the student's own"
                prompt = values[name].strip()
                values[name] = "" if prompt == default else prompt
        with storage.connect() as db:
            db.executemany(
                "INSERT OR REPLACE INTO setting VALUES (?, ?)",
                [(name, json.dumps(value)) for name, value in values.items()],
            )
        apply(values)
        return view()

    @router.post("/settings/reset")
    def reset_settings():
        with storage.connect() as db:
            db.execute("DELETE FROM setting")
        apply(asdict(defaults))
        return view()

    @router.get("/models")
    def list_models():
        installed = [
            {**model, "small": small(model.get("parameter_size"))}
            for model in installed_models(provider)
        ]
        return {"installed": installed, "shipped": SHIPPED_MODELS}

    @router.post("/models/pull")
    def download_model(download: Download):
        def progress():
            try:
                for event in provider.pull(download.name):
                    total, completed = event.get("total"), event.get("completed", 0)
                    percent = completed * 100 // total if total else None
                    yield {"status": event.get("status", ""), "percent": percent}
                yield {"done": True}
            except (DownloadFailed, ProviderUnreachable) as error:
                storage.log(f"download of {download.name} failed: {error!r}")
                yield {"error": "download_failed"}

        stream = (json.dumps(event) + "\n" for event in progress())
        return StreamingResponse(stream, media_type="application/x-ndjson")

    @router.get("/log")
    def read_log():
        return PlainTextResponse(storage.read_log())

    return router
