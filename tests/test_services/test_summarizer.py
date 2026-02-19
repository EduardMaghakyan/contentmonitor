from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from content_moderator.config import Settings
from content_moderator.services.summarizer import ContentSafetySummary, SummarizerService
from content_moderator.services.transcription import TranscriptionResult
from content_moderator.services.visual_moderation import VisualModerationResult


@pytest.fixture
def service(mock_settings: Settings) -> SummarizerService:
    return SummarizerService(mock_settings)


def _mock_parse_response(summary: ContentSafetySummary) -> MagicMock:
    response = MagicMock()
    response.parsed_output = summary
    response.stop_reason = "end_turn"
    return response


async def test_summarize_success(
    service: SummarizerService,
    sample_transcription_result: TranscriptionResult,
    sample_visual_result: VisualModerationResult,
    sample_summary: ContentSafetySummary,
) -> None:
    mock_response = _mock_parse_response(sample_summary)

    with patch.object(service._client.messages, "parse", new_callable=AsyncMock) as mock_parse:
        mock_parse.return_value = mock_response
        result = await service.summarize(
            "https://example.com/video.mp4",
            sample_transcription_result,
            sample_visual_result,
        )

    assert result.adult_content_score == 95.0
    assert result.confidence == 0.85
    assert len(result.key_risks) == 1
    mock_parse.assert_called_once()

    call_kwargs = mock_parse.call_args.kwargs
    assert call_kwargs["output_format"] is ContentSafetySummary


async def test_summarize_with_missing_transcript(
    service: SummarizerService,
    sample_visual_result: VisualModerationResult,
    sample_summary: ContentSafetySummary,
) -> None:
    mock_response = _mock_parse_response(sample_summary)

    with patch.object(service._client.messages, "parse", new_callable=AsyncMock) as mock_parse:
        mock_parse.return_value = mock_response
        result = await service.summarize(
            "https://example.com/video.mp4",
            None,
            sample_visual_result,
        )

    assert result is not None
    call_args = mock_parse.call_args
    prompt = call_args.kwargs["messages"][0]["content"]
    assert "Unavailable" in prompt


async def test_summarize_with_missing_visual(
    service: SummarizerService,
    sample_transcription_result: TranscriptionResult,
    sample_summary: ContentSafetySummary,
) -> None:
    mock_response = _mock_parse_response(sample_summary)

    with patch.object(service._client.messages, "parse", new_callable=AsyncMock) as mock_parse:
        mock_parse.return_value = mock_response
        result = await service.summarize(
            "https://example.com/video.mp4",
            sample_transcription_result,
            None,
        )

    assert result is not None
    call_args = mock_parse.call_args
    prompt = call_args.kwargs["messages"][0]["content"]
    assert "Unavailable" in prompt


async def test_summarize_raises_on_no_parsed_output(
    service: SummarizerService,
) -> None:
    response = MagicMock()
    response.parsed_output = None
    response.stop_reason = "refusal"

    with (
        patch.object(service._client.messages, "parse", new_callable=AsyncMock) as mock_parse,
        pytest.raises(RuntimeError, match="no parsed output"),
    ):
        mock_parse.return_value = response
        await service.summarize("https://example.com/video.mp4", None, None)
