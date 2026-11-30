FROM python:3.12.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       libgomp1 \
       tesseract-ocr \
       tesseract-ocr-fra \
       tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY mcp_server ./mcp_server
COPY app ./app
COPY prompts ./prompts
COPY corpus ./corpus
COPY scripts ./scripts

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/data/sqlite /app/logs /app/.cache/huggingface \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000 8501 8765
