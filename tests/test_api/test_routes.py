from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from content_moderator.api.dependencies import get_orchestrator
from content_moderator.api.routes import health_router, router
from content_moderator.models.responses import (
    AISummary,
    AnalysisResponse,
    CategoryScore,
    SafetyStatus,
    ServiceStatus,
    TextSafetyResult,
    VisualSafetyResult,
)


@pytest.fixture
def mock_orchestrator() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def app(mock_orchestrator: AsyncMock) -> FastAPI:
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.include_router(health_router)
    app.dependency_overrides[get_orchestrator] = lambda: mock_orchestrator
    return app


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


@pytest.fixture
def sample_analysis_response() -> AnalysisResponse:
    return AnalysisResponse(
        job_id="test-job-123",
        video_url="https://example.com/video.mp4",
        visual_safety=VisualSafetyResult(
            overall_score=95.0,
            overall_status=SafetyStatus.SAFE,
            categories=[
                CategoryScore(category="adult_content", score=95.0, status=SafetyStatus.SAFE),
            ],
            frames_analyzed=2,
        ),
        text_safety=TextSafetyResult(
            overall_score=90.0,
            overall_status=SafetyStatus.SAFE,
            categories=[
                CategoryScore(category="profanity", score=95.0, status=SafetyStatus.SAFE),
            ],
            transcript_preview="Hello everyone...",
        ),
        ai_summary=AISummary(
            overall_assessment="Content is safe.",
            key_risks=[],
            recommendations=[],
            confidence=0.9,
        ),
        overall_score=92.5,
        overall_status=SafetyStatus.SAFE,
        service_statuses=[
            ServiceStatus(service="assemblyai", success=True, duration_ms=1000.0),
            ServiceStatus(service="sightengine", success=True, duration_ms=2000.0),
            ServiceStatus(service="anthropic", success=True, duration_ms=500.0),
        ],
    )


def test_health_check(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_analyze_success(
    client: TestClient,
    mock_orchestrator: AsyncMock,
    sample_analysis_response: AnalysisResponse,
) -> None:
    mock_orchestrator.analyze.return_value = sample_analysis_response

    response = client.post(
        "/api/v1/analyze",
        json={"video_url": "https://example.com/video.mp4"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["job_id"] == "test-job-123"
    assert data["overall_score"] == 92.5
    assert data["overall_status"] == "safe"
    assert data["visual_safety"]["overall_score"] == 95.0
    assert data["text_safety"]["overall_score"] == 90.0
    assert len(data["service_statuses"]) == 3

    mock_orchestrator.analyze.assert_called_once_with("https://example.com/video.mp4")


def test_analyze_invalid_url(client: TestClient) -> None:
    response = client.post(
        "/api/v1/analyze",
        json={"video_url": "not-a-valid-url"},
    )
    assert response.status_code == 422


def test_analyze_missing_url(client: TestClient) -> None:
    response = client.post("/api/v1/analyze", json={})
    assert response.status_code == 422
