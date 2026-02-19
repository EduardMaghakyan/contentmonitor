import httpx
import pytest
import respx

from content_moderator.config import Settings
from content_moderator.models.responses import sightengine_to_safety
from content_moderator.services.visual_moderation import (
    SIGHTENGINE_VIDEO_SYNC_URL,
    VisualModerationService,
)


@pytest.fixture
def http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient()


@pytest.fixture
def service(http_client: httpx.AsyncClient, mock_settings: Settings) -> VisualModerationService:
    return VisualModerationService(http_client, mock_settings)


@respx.mock
async def test_moderate_video_success(
    service: VisualModerationService,
    sample_sightengine_video_response: dict,
) -> None:
    respx.get(SIGHTENGINE_VIDEO_SYNC_URL).mock(
        return_value=httpx.Response(200, json=sample_sightengine_video_response)
    )

    result = await service.moderate_video("https://example.com/video.mp4")

    assert len(result.frames) == 2
    assert result.frames[0].position_ms == 0
    assert result.frames[1].position_ms == 5000
    assert result.aggregate_scores["adult_content"] == 0.02
    assert result.aggregate_scores["violence_weapons"] == 0.03


@respx.mock
async def test_moderate_video_api_error(service: VisualModerationService) -> None:
    error_response = {
        "status": "failure",
        "error": {"type": "credentials_error", "code": 1, "message": "Invalid credentials"},
    }
    respx.get(SIGHTENGINE_VIDEO_SYNC_URL).mock(
        return_value=httpx.Response(200, json=error_response)
    )

    with pytest.raises(RuntimeError, match="Sightengine moderation failed"):
        await service.moderate_video("https://example.com/video.mp4")


@respx.mock
async def test_moderate_video_http_error(service: VisualModerationService) -> None:
    respx.get(SIGHTENGINE_VIDEO_SYNC_URL).mock(return_value=httpx.Response(500))

    with pytest.raises(httpx.HTTPStatusError):
        await service.moderate_video("https://example.com/video.mp4")


def test_sightengine_to_safety_conversion() -> None:
    assert sightengine_to_safety(0.0) == 100.0
    assert sightengine_to_safety(1.0) == 0.0
    assert sightengine_to_safety(0.5) == 50.0
    assert sightengine_to_safety(0.1) == 90.0
    assert sightengine_to_safety(-0.1) == 100.0
    assert sightengine_to_safety(1.5) == 0.0
