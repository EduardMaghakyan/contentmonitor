from __future__ import annotations

from typing import Protocol

from content_moderator.services.summarizer import ContentSafetySummary
from content_moderator.services.transcription import TranscriptionResult
from content_moderator.services.visual_moderation import VisualModerationResult


class Transcriber(Protocol):
    async def transcribe(self, video_url: str) -> TranscriptionResult: ...


class VisualModerator(Protocol):
    async def moderate_video(self, video_url: str) -> VisualModerationResult: ...


class Summarizer(Protocol):
    async def summarize(
        self,
        video_url: str,
        transcript: TranscriptionResult | None,
        visual_moderation: VisualModerationResult | None,
    ) -> ContentSafetySummary: ...
