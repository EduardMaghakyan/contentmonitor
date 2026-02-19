from __future__ import annotations

import json

import structlog
from anthropic import AsyncAnthropic
from pydantic import BaseModel, Field

from content_moderator.config import Settings
from content_moderator.services.transcription import TranscriptionResult
from content_moderator.services.visual_moderation import VisualModerationResult

logger = structlog.get_logger()

SYSTEM_PROMPT = """\
You are a brand safety analyst evaluating social media creator content for brand partnerships.

You will receive:
1. A transcript of the video's audio (may be unavailable)
2. Visual moderation scores from automated analysis (may be unavailable)
3. The video URL for context

Produce a comprehensive safety assessment. Rules:
- Base scores on evidence provided. Do not fabricate content.
- If transcript is unavailable, score text categories at 50 and note the limitation.
- If visual data is unavailable, score visual categories at 50 and note the limitation.
- Be conservative: when uncertain, score lower (safer to flag than to miss).
- Adult Content and Violence/Hate Speech should use the strictest scoring.
- Scores are 0-100 where 100 = completely safe.
"""


class ContentSafetySummary(BaseModel):
    overall_assessment: str = Field(description="1-2 sentence overall safety assessment")

    adult_content_score: float = Field(ge=0, le=100)
    violence_weapons_score: float = Field(ge=0, le=100)
    racy_content_score: float = Field(ge=0, le=100)
    medical_gore_score: float = Field(ge=0, le=100)
    spoof_fake_score: float = Field(ge=0, le=100)

    profanity_score: float = Field(ge=0, le=100)
    hate_speech_score: float = Field(ge=0, le=100)
    misinformation_score: float = Field(ge=0, le=100)
    brand_mentions_score: float = Field(ge=0, le=100)
    disclosure_compliance_score: float = Field(ge=0, le=100)
    political_content_score: float = Field(ge=0, le=100)

    key_risks: list[str] = Field(description="List of identified risks")
    recommendations: list[str] = Field(description="Actionable recommendations")
    confidence: float = Field(ge=0, le=1, description="AI confidence in assessment")


class SummarizerService:
    def __init__(self, settings: Settings) -> None:
        self._client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        self._model = settings.claude_model
        self._max_tokens = settings.claude_max_tokens

    async def summarize(
        self,
        video_url: str,
        transcript: TranscriptionResult | None,
        visual_moderation: VisualModerationResult | None,
    ) -> ContentSafetySummary:
        logger.debug("summarization_started", video_url=video_url)
        prompt = self._build_prompt(video_url, transcript, visual_moderation)

        response = await self._client.messages.parse(
            model=self._model,
            max_tokens=self._max_tokens,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
            output_format=ContentSafetySummary,
        )

        if response.parsed_output is None:
            raise RuntimeError(
                f"Claude returned no parsed output (stop_reason={response.stop_reason})"
            )

        logger.debug("summarization_completed", confidence=response.parsed_output.confidence)
        return response.parsed_output

    def _build_prompt(
        self,
        video_url: str,
        transcript: TranscriptionResult | None,
        visual_moderation: VisualModerationResult | None,
    ) -> str:
        parts = [
            "Analyze the following creator content for brand-safety compliance.",
            f"\n## Video URL\n{video_url}",
        ]

        if transcript:
            preview = transcript.text[:2000] if transcript.text else "(empty transcript)"
            parts.append(f"\n## Audio Transcript\n{preview}")
            if transcript.content_safety_labels:
                labels_data = [
                    {
                        "label": lbl.label,
                        "confidence": lbl.confidence,
                        "severity": lbl.severity,
                    }
                    for lbl in transcript.content_safety_labels
                ]
                parts.append(
                    f"\n## AssemblyAI Content Safety Labels\n{json.dumps(labels_data, indent=2)}"
                )
        else:
            parts.append("\n## Audio Transcript\n*Unavailable - transcription service failed*")

        if visual_moderation:
            parts.append(
                "\n## Visual Moderation Scores (0-1, higher = more problematic)\n"
                f"{json.dumps(visual_moderation.aggregate_scores, indent=2)}"
            )
        else:
            parts.append(
                "\n## Visual Moderation Scores\n*Unavailable - visual moderation service failed*"
            )

        return "\n".join(parts)
