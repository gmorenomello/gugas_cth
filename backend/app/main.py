import itertools
import json
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.documents.routes import documents_router
from app.providers.base import MINIMUM_VERSION, Provider, ProviderUnreachable, meets_minimum
from app.providers.fake import FakeProvider
from app.providers.ollama import OllamaProvider
from app.rounds.routes import Settings, fit, rounds_router
from app.storage import Storage

STATIC = Path(__file__).parent / "static"


def provider_from_environment() -> Provider:
    scripted = os.environ.get("CT_FAKE_REPLIES")
    if scripted:  # the end-to-end test: a JSON list of replies, handed out in a loop
        return FakeProvider(version="0.40.2", replies=itertools.cycle(json.loads(scripted)))
    return OllamaProvider(os.environ.get("OLLAMA_URL", "http://localhost:11434"))


def create_app(
    provider: Provider | None = None,
    data_dir: Path | None = None,
    model: str | None = None,
    reading_length: int | None = None,
    share_correct: int | None = None,
) -> FastAPI:
    provider = provider or provider_from_environment()
    storage = Storage(data_dir or Path(os.environ.get("CT_DATA_DIR", "data")))
    app = FastAPI(title="CT_Harness")
    # Until the settings screen exists (sprint 5) these come from the environment.
    settings = Settings(
        model=model or os.environ.get("CT_MODEL", "gemma4:latest"),
        reading_length=reading_length or int(os.environ.get("CT_READING_LENGTH", "8192")),
        share_correct=(
            int(os.environ.get("CT_SHARE_CORRECT", "60"))
            if share_correct is None
            else share_correct
        ),
    )
    app.state.settings = settings
    app.include_router(documents_router(storage, lambda db, id: fit(db, id, settings)))
    app.include_router(rounds_router(storage, provider, settings))

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/connection")
    def connection():
        try:
            version = provider.version()
        except ProviderUnreachable:
            version = None
        return {
            "reachable": version is not None,
            "version": version,
            "supported": version is not None and meets_minimum(version),
            "minimum_version": MINIMUM_VERSION,
        }

    if STATIC.is_dir():
        app.mount("/", StaticFiles(directory=STATIC, html=True), name="frontend")
    return app
