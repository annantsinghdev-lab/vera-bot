FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DB_PATH=/srv/data/vera.db

WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir fastapi "uvicorn[standard]"

COPY app ./app
COPY ui ./ui
COPY magicpin-ai-challenge/dataset ./magicpin-ai-challenge/dataset
COPY bot.py conversation_handlers.py ./
RUN mkdir -p /srv/data

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8080\")}/v1/healthz', timeout=4)" || exit 1

# One worker on purpose: state is in-process (SQLite only mirrors it for restarts).
# PORT is honoured for Railway/Render/Fly; defaults to 8080.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --timeout-keep-alive 75"]
