from unittest.mock import MagicMock, patch

import assemblyai as aai
import pytest

from content_moderator.config import Settings
from content_moderator.services.transcription import TranscriptionService


@pytest.fixture
def service(mock_settings: Settings) -> TranscriptionService:
    return TranscriptionService(mock_settings)


def _make_transcript(
    text: str = "Hello world",
    status: aai.TranscriptStatus = aai.TranscriptStatus.completed,
    error: str | None = None,
    audio_duration: float | None = 30.0,
) -> MagicMock:
    transcript = MagicMock(spec=aai.Transcript)
    transcript.text = text
    transcript.status = status
    transcript.error = error
    transcript.audio_duration = audio_duration

    safety = MagicMock()
    safety.summary = {"profanity": 0.1, "hate_speech": 0.02}

    severity_profanity = MagicMock()
    severity_profanity.high = 0.05
    severity_hate = MagicMock()
    severity_hate.high = 0.01
    safety.severity_score_summary = {
        "profanity": severity_profanity,
        "hate_speech": severity_hate,
    }

    transcript.content_safety_labels = safety
    return transcript


async def test_transcribe_success(service: TranscriptionService) -> None:
    mock_transcript = _make_transcript()

    with patch.object(service._transcriber, "transcribe", return_value=mock_transcript):
        result = await service.transcribe("https://example.com/video.mp4")

    assert result.text == "Hello world"
    assert len(result.content_safety_labels) == 2
    assert result.content_safety_labels[0].label == "profanity"
    assert result.content_safety_labels[0].confidence == 0.1
    assert result.duration_seconds == 30.0


async def test_transcribe_error_raises(service: TranscriptionService) -> None:
    mock_transcript = _make_transcript(
        status=aai.TranscriptStatus.error,
        error="Bad audio format",
    )

    with (
        patch.object(service._transcriber, "transcribe", return_value=mock_transcript),
        pytest.raises(RuntimeError, match="Transcription failed"),
    ):
        await service.transcribe("https://example.com/bad.mp4")


async def test_transcribe_no_safety_labels(service: TranscriptionService) -> None:
    mock_transcript = _make_transcript()
    mock_transcript.content_safety_labels = None

    with patch.object(service._transcriber, "transcribe", return_value=mock_transcript):
        result = await service.transcribe("https://example.com/video.mp4")

    assert result.text == "Hello world"
    assert result.content_safety_labels == []
