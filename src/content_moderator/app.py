from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import structlog
from fastapi import FastAPI
from opentelemetry import metrics, trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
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

    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(
        BatchSpanProcessor(
            OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint, insecure=True)
        )
    )
    trace.set_tracer_provider(tracer_provider)

    metric_reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=settings.otel_exporter_otlp_endpoint, insecure=True)
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)

    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(
            OTLPLogExporter(endpoint=settings.otel_exporter_otlp_endpoint, insecure=True)
        )
    )
    set_logger_provider(logger_provider)
    otel_handler = LoggingHandler(logger_provider=logger_provider)
    logging.getLogger().addHandler(otel_handler)

    HTTPXClientInstrumentor().instrument()


def _setup_logging(settings: Settings) -> None:
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
    ]

    structlog.configure(
        processors=shared_processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    root_logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))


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
