from __future__ import annotations

import asyncio
import logging
from typing import Any

import assemblyai as aai
from pydantic import BaseModel

from content_moderator.config import Settings

logger = logging.getLogger(__name__)


class ContentSafetyLabel(BaseModel):
    label: str
    confidence: float
    severity: float


class TranscriptionResult(BaseModel):
    text: str
    content_safety_labels: list[ContentSafetyLabel]
    duration_seconds: float | None = None


class TranscriptionService:
    def __init__(self, settings: Settings) -> None:
        aai.settings.api_key = settings.assemblyai_api_key
        self._config = aai.TranscriptionConfig(content_safety=True)
        self._transcriber = aai.Transcriber(config=self._config)

    async def transcribe(self, video_url: str) -> TranscriptionResult:
        transcript = await asyncio.to_thread(self._transcriber.transcribe, video_url)

        if transcript.status == aai.TranscriptStatus.error:
            raise RuntimeError(f"Transcription failed: {transcript.error}")

        labels = self._extract_safety_labels(transcript)

        return TranscriptionResult(
            text=transcript.text or "",
            content_safety_labels=labels,
            duration_seconds=transcript.audio_duration,
        )

    def _extract_safety_labels(self, transcript: Any) -> list[ContentSafetyLabel]:
        labels: list[ContentSafetyLabel] = []

        safety = getattr(transcript, "content_safety_labels", None)
        if not safety:
            return labels

        summary: dict[str, float] = getattr(safety, "summary", None) or {}
        severity_scores: dict[str, Any] = getattr(safety, "severity_score_summary", None) or {}

        for label_str, confidence in summary.items():
            severity = 0.0
            if label_str in severity_scores:
                scores = severity_scores[label_str]
                severity = getattr(scores, "high", 0.0) or 0.0

            labels.append(
                ContentSafetyLabel(
                    label=label_str,
                    confidence=confidence,
                    severity=severity,
                )
            )

        return labels
