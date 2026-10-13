import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.documents.routes import documents_router
from app.providers.base import MINIMUM_VERSION, Provider, ProviderUnreachable, meets_minimum
from app.providers.ollama import OllamaProvider
from app.storage import Storage

STATIC = Path(__file__).parent / "static"


def create_app(provider: Provider | None = None, data_dir: Path | None = None) -> FastAPI:
    provider = provider or OllamaProvider(os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    storage = Storage(data_dir or Path(os.environ.get("CT_DATA_DIR", "data")))
    app = FastAPI(title="CT_Harness")
    app.include_router(documents_router(storage))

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
