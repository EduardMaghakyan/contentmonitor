# Content Moderator

AI-powered content moderation pipeline for brand safety analysis of social media creator videos.

Integrates three AI services concurrently:
- **AssemblyAI** — Audio transcription with content safety labels
- **Sightengine** — Visual content moderation (nudity, violence, gore, weapons)
- **Claude AI** — Structured safety summarization via constrained decoding

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for diagrams and design decisions.

## Quick Start

### Prerequisites

- Python 3.14+
- [uv](https://docs.astral.sh/uv/) package manager
- API keys for AssemblyAI, Sightengine, and Anthropic (optional — see [Running without API Keys](#running-without-api-keys))

### Setup

```bash
# Install dependencies
uv sync

# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Run the server
uv run uvicorn content_moderator.app:app --reload
```

The API is available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

### Running without API Keys

Set `USE_FAKE_SERVICES=true` to swap in fake service implementations that require no external API keys:

```bash
USE_FAKE_SERVICES=true uv run uvicorn content_moderator.app:app --reload
```

Fake services return deterministic, URL-seeded responses. Include `risky` in the video URL to trigger elevated risk scores:

```bash
# Safe response
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{"video_url": "https://example.com/safe.mp4"}'

# Elevated risk response
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{"video_url": "https://example.com/risky-video.mp4"}'
```

### Usage

```bash
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{"video_url": "https://example.com/video.mp4"}'
```

## Development

### Tests

```bash
uv run pytest -v
```

### Linting & Type Checking

```bash
uv run ruff check src/ tests/
uv run ruff format src/ tests/
uv run ty check src/
```

## Docker

Run the full stack with observability (Prometheus, Grafana, Tempo, Loki):

```bash
docker compose up --build
```

To run without API keys, set `USE_FAKE_SERVICES=true` in your `.env` file:

```bash
echo "USE_FAKE_SERVICES=true" >> .env
docker compose up --build
```

- **API**: http://localhost:8000
- **Grafana**: http://localhost:3000 (admin/admin)
- **Prometheus**: http://localhost:9090

### Load Generator

A [Locust](https://locust.io/)-based traffic generator (inspired by the [Google microservices-demo](https://github.com/GoogleCloudPlatform/microservices-demo/tree/main/src/loadgenerator)) that sends requests to the content moderator API so the observability dashboards populate with realistic data.

```bash
docker compose --profile load up --build
```

This starts 10 virtual users that continuously hit `/api/v1/analyze` (with both safe and risky URLs) and `/health`. Fake services are enabled automatically — no API keys needed.

Locust runs in headless mode (no web UI). Observe traffic via Grafana at http://localhost:3000.

## Infrastructure

Terraform configs in `infra/terraform/` provision:
- **Primary**: ECS Fargate + ALB
- **Alternative**: Lambda + API Gateway
- **Shared**: VPC, DynamoDB, S3, ECR, Secrets Manager

```bash
cd infra/terraform
terraform init
terraform plan
```

## Project Structure

```
src/content_moderator/
├── app.py                 # FastAPI factory + lifespan + OTel
├── config.py              # Pydantic Settings (env-based)
├── api/
│   ├── routes.py          # POST /analyze, GET /health
│   └── dependencies.py    # DI
├── services/
│   ├── orchestrator.py    # Concurrent execution + scoring
│   ├── transcription.py   # AssemblyAI integration
│   ├── visual_moderation.py # Sightengine integration
│   ├── summarizer.py      # Claude structured output
│   └── fakes.py           # Fake services for local dev (no API keys)
└── models/
    ├── requests.py        # Input validation
    └── responses.py       # Output models + scoring logic
```
