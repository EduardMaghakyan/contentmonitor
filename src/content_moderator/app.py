from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import structlog
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from content_moderator.api.routes import health_router, router
from content_moderator.config import Settings
from content_moderator.services.fakes import (
    FakeSummarizerService,
    FakeTranscriptionService,
    FakeVisualModerationService,
)
from content_moderator.services.orchestrator import OrchestratorService
from content_moderator.services.summarizer import SummarizerService
from content_moderator.services.transcription import TranscriptionService
from content_moderator.services.visual_moderation import VisualModerationService

logger = structlog.get_logger()


def _setup_telemetry(settings: Settings) -> None:
    resource = Resource.create({"service.name": settings.otel_service_name})
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint, insecure=True)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    HTTPXClientInstrumentor().instrument()


def _setup_logging(settings: Settings) -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
    )
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    _setup_logging(settings)
    _setup_telemetry(settings)

    http_client: httpx.AsyncClient | None = None
    app.state.settings = settings

    if settings.use_fake_services:
        logger.info("using_fake_services")
        app.state.orchestrator = OrchestratorService(
            transcription=FakeTranscriptionService(),
            visual_moderation=FakeVisualModerationService(),
            summarizer=FakeSummarizerService(),
        )
    else:
        http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.sightengine_timeout),
            transport=httpx.AsyncHTTPTransport(retries=2),
        )
        app.state.http_client = http_client
        app.state.orchestrator = OrchestratorService(
            transcription=TranscriptionService(settings),
            visual_moderation=VisualModerationService(http_client, settings),
            summarizer=SummarizerService(settings),
        )

    logger.info("application_started")
    yield

    if http_client:
        await http_client.aclose()
    logger.info("application_stopped")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Content Moderator",
        description="AI-powered content moderation pipeline for brand safety analysis",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.include_router(router, prefix="/api/v1")
    app.include_router(health_router)
    FastAPIInstrumentor.instrument_app(app)
    return app


app = create_app()
