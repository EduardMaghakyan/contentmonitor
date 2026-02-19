from unittest.mock import AsyncMock

import pytest

from content_moderator.models.responses import (
    SafetyStatus,
    compute_weighted_score,
    determine_status,
)
from content_moderator.services.orchestrator import OrchestratorService
from content_moderator.services.summarizer import ContentSafetySummary
from content_moderator.services.transcription import TranscriptionResult
from content_moderator.services.visual_moderation import VisualModerationResult

VIDEO_URL = "https://example.com/video.mp4"


@pytest.fixture
def mock_transcription() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def mock_visual() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def mock_summarizer() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def orchestrator(
    mock_transcription: AsyncMock,
    mock_visual: AsyncMock,
    mock_summarizer: AsyncMock,
) -> OrchestratorService:
    return OrchestratorService(mock_transcription, mock_visual, mock_summarizer)


async def test_all_services_succeed(
    orchestrator: OrchestratorService,
    mock_transcription: AsyncMock,
    mock_visual: AsyncMock,
    mock_summarizer: AsyncMock,
    sample_transcription_result: TranscriptionResult,
    sample_visual_result: VisualModerationResult,
    sample_summary: ContentSafetySummary,
) -> None:
    mock_transcription.transcribe.return_value = sample_transcription_result
    mock_visual.moderate_video.return_value = sample_visual_result
    mock_summarizer.summarize.return_value = sample_summary

    result = await orchestrator.analyze(VIDEO_URL)

    assert result.visual_safety is not None
    assert result.text_safety is not None
    assert result.ai_summary is not None
    assert result.overall_score is not None
    assert all(s.success for s in result.service_statuses)


async def test_transcription_fails_partial_result(
    orchestrator: OrchestratorService,
    mock_transcription: AsyncMock,
    mock_visual: AsyncMock,
    mock_summarizer: AsyncMock,
    sample_visual_result: VisualModerationResult,
    sample_summary: ContentSafetySummary,
) -> None:
    mock_transcription.transcribe.side_effect = RuntimeError("API down")
    mock_visual.moderate_video.return_value = sample_visual_result
    mock_summarizer.summarize.return_value = sample_summary

    result = await orchestrator.analyze(VIDEO_URL)

    assert result.visual_safety is not None
    assert result.text_safety is not None
    assert result.ai_summary is not None
    statuses = {s.service: s.success for s in result.service_statuses}
    assert statuses["assemblyai"] is False
    assert statuses["sightengine"] is True


async def test_visual_fails_partial_result(
    orchestrator: OrchestratorService,
    mock_transcription: AsyncMock,
    mock_visual: AsyncMock,
    mock_summarizer: AsyncMock,
    sample_transcription_result: TranscriptionResult,
    sample_summary: ContentSafetySummary,
) -> None:
    mock_transcription.transcribe.return_value = sample_transcription_result
    mock_visual.moderate_video.side_effect = RuntimeError("Sightengine down")
    mock_summarizer.summarize.return_value = sample_summary

    result = await orchestrator.analyze(VIDEO_URL)

    assert result.visual_safety is not None
    assert result.text_safety is not None
    statuses = {s.service: s.success for s in result.service_statuses}
    assert statuses["sightengine"] is False
    assert statuses["assemblyai"] is True


async def test_all_services_fail(
    orchestrator: OrchestratorService,
    mock_transcription: AsyncMock,
    mock_visual: AsyncMock,
    mock_summarizer: AsyncMock,
) -> None:
    mock_transcription.transcribe.side_effect = RuntimeError("down")
    mock_visual.moderate_video.side_effect = RuntimeError("down")
    mock_summarizer.summarize.side_effect = RuntimeError("down")

    result = await orchestrator.analyze(VIDEO_URL)

    assert result.visual_safety is None
    assert result.text_safety is None
    assert result.ai_summary is None
    assert result.overall_score is None
    assert all(not s.success for s in result.service_statuses)


def test_determine_status_visual_safe() -> None:
    assert determine_status(95.0, "adult_content", is_visual=True) == SafetyStatus.SAFE


def test_determine_status_visual_warning() -> None:
    assert determine_status(80.0, "racy_content", is_visual=True) == SafetyStatus.WARNING


def test_determine_status_visual_unsafe() -> None:
    assert determine_status(60.0, "medical_gore", is_visual=True) == SafetyStatus.UNSAFE


def test_determine_status_text_thresholds() -> None:
    assert determine_status(90.0, "profanity", is_visual=False) == SafetyStatus.SAFE
    assert determine_status(80.0, "profanity", is_visual=False) == SafetyStatus.WARNING
    assert determine_status(60.0, "profanity", is_visual=False) == SafetyStatus.UNSAFE


def test_determine_status_strict_categories() -> None:
    assert determine_status(89.0, "hate_speech", is_visual=False) == SafetyStatus.WARNING
    assert determine_status(91.0, "violence_weapons", is_visual=False) == SafetyStatus.SAFE


def test_determine_status_boundary_values() -> None:
    assert determine_status(90.0, "adult_content", is_visual=True) == SafetyStatus.SAFE
    assert determine_status(89.9, "adult_content", is_visual=True) == SafetyStatus.WARNING
    assert determine_status(70.0, "adult_content", is_visual=True) == SafetyStatus.WARNING
    assert determine_status(69.9, "adult_content", is_visual=True) == SafetyStatus.UNSAFE


def test_compute_weighted_score() -> None:
    scores = {"a": 90.0, "b": 80.0}
    weights = {"a": 2.0, "b": 1.0}
    # (90*2 + 80*1) / (2+1) = 260/3 = 86.7
    assert compute_weighted_score(scores, weights) == 86.7


def test_compute_weighted_score_empty() -> None:
    assert compute_weighted_score({}, {}) == 0.0
