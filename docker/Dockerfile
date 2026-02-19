FROM python:3.14-slim AS base

WORKDIR /app

COPY pyproject.toml uv.lock* ./
COPY src/ src/

RUN pip install --no-cache-dir uv && \
    uv pip install --system --no-cache .

EXPOSE 8000

CMD ["uvicorn", "content_moderator.app:app", "--host", "0.0.0.0", "--port", "8000"]
