# Okaeri on Cloud Run.  Build: docker build -t okaeri .
# Run:   docker run -p 8080:8080 --env-file ~/ideas/.env -e PERXONA_AVATAR_ID=... okaeri
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUTF8=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    OKAERI_ENV_FILE=/nonexistent

RUN useradd --create-home app
WORKDIR /app

# Dependencies first, so a code-only change reuses this layer.
COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY okaeri ./okaeri
COPY web ./web
COPY tests ./tests
COPY pyproject.toml ./
RUN mkdir -p data && chown -R app:app /app
USER app

# Cloud Run sets PORT (8080 by default). Data (SQLite, voice notes, ledger) lives in /app/data: ephemeral on
# Cloud Run, which suits a demo; mount a volume for anything longer.
EXPOSE 8080
CMD exec uvicorn --factory okaeri.app:create --host 0.0.0.0 --port ${PORT:-8080}
