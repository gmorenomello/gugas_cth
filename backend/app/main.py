import json
import os
import sqlite3
from dataclasses import replace
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.documents.routes import documents_router
from app.providers.base import MINIMUM_VERSION, Provider, ProviderUnreachable, meets_minimum
from app.providers.fake import ScriptedProvider
from app.providers.ollama import OllamaProvider
from app.report import report_router
from app.rounds.routes import fit, index_if_searched, rounds_router
from app.search import Embedder
from app.settings import Settings, installed_models, load, same_model, settings_router
from app.storage import Storage

STATIC = Path(__file__).parent / "static"


def provider_from_environment(address: str) -> Provider:
    scripted = os.environ.get("CT_FAKE_REPLIES")
    if scripted:  # the end-to-end test: a JSON list of replies, picked by the shape asked for
        return ScriptedProvider(json.loads(scripted))
    return OllamaProvider(address)


def create_app(
    provider: Provider | None = None,
    data_dir: Path | None = None,
    model: str | None = None,
    reading_length: int | None = None,
    share_correct: int | None = None,
    embedder: Embedder | None = None,
) -> FastAPI:
    storage = Storage(data_dir or Path(os.environ.get("CT_DATA_DIR", "data")))
    # The defaults, which the environment can move; what the student saves in the settings
    # screen is stored and wins over them.
    defaults = Settings(
        model=model or os.environ.get("CT_MODEL", "gemma4:latest"),
        reading_length=reading_length or int(os.environ.get("CT_READING_LENGTH", "8192")),
        share_correct=(
            int(os.environ.get("CT_SHARE_CORRECT", "60"))
            if share_correct is None
            else share_correct
        ),
        own_words_threshold=int(os.environ.get("CT_OWN_WORDS_THRESHOLD", "50")),
        address=os.environ.get("OLLAMA_URL", "http://localhost:11434"),
    )
    settings = load(storage, replace(defaults))
    provider = provider or provider_from_environment(settings.address)
    provider.configure(settings.address, settings.api_key)
    app = FastAPI(title="CT_Harness")
    app.state.settings, app.state.provider = settings, provider
    embedder = embedder or Embedder()
    app.include_router(
        documents_router(
            storage,
            lambda db, id: fit(db, id, settings),
            lambda db, id: index_if_searched(db, id, settings, embedder),
            settings,
        )
    )
    app.include_router(rounds_router(storage, provider, settings, embedder))
    app.include_router(settings_router(storage, provider, settings, defaults))
    app.include_router(report_router(storage, provider, settings))

    @app.exception_handler(sqlite3.OperationalError)
    def cannot_save(request, error):
        """Disk full, or the data volume is not writable (spec section 13)."""
        storage.log(f"could not save: {error!r}")
        return JSONResponse({"detail": {"error": "cannot_save"}}, status_code=507)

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
            "model": settings.model,
            "model_installed": any(
                same_model(settings.model, installed["name"])
                for installed in installed_models(provider)
            ),
        }

    if STATIC.is_dir():
        app.mount("/", StaticFiles(directory=STATIC, html=True), name="frontend")
    return app
