FROM node:24-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.8.22 /uv /bin/uv
WORKDIR /srv
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev
# The search step's embedding model (Embedder.MODEL in app/search.py), bundled so that nothing
# is downloaded while a student searches. Before the code, so a code change keeps this layer.
ENV FASTEMBED_CACHE_PATH=/srv/models
RUN uv run --frozen --no-dev python -c "from fastembed import TextEmbedding; \
    TextEmbedding('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')"
ENV HF_HUB_OFFLINE=1
COPY backend/app ./app
COPY --from=frontend /frontend/dist ./app/static
# Ollama runs on the student's machine, outside this container.
ENV OLLAMA_URL=http://host.docker.internal:11434 CT_DATA_DIR=/data
EXPOSE 8000
CMD ["uv", "run", "--frozen", "--no-dev", "uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
