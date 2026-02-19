from __future__ import annotations

import asyncio
import hashlib

import structlog

from content_moderator.services.summarizer import ContentSafetySummary
from content_moderator.services.transcription import ContentSafetyLabel, TranscriptionResult
from content_moderator.services.visual_moderation import FrameAnalysis, VisualModerationResult

logger = structlog.get_logger()

_CANNED_TRANSCRIPTS = [
    (
        "Welcome back to my channel! Today we're reviewing the latest tech gadgets "
        "that just dropped this week. Let's dive right in and see what's worth your money."
    ),
    (
        "Hey everyone, in this video I'm going to show you my morning routine and "
        "some of the products I've been loving lately. Don't forget to like and subscribe!"
    ),
    (
        "What's up guys, today we're doing a taste test of five different energy drinks "
        "to find out which one actually tastes the best. This is going to be fun."
    ),
    (
        "Hi friends! I just got back from an amazing trip and I want to share my "
        "travel tips with you. These are things I wish I knew before going."
    ),
]


def _url_hash_int(url: str) -> int:
    return int(hashlib.md5(url.encode()).hexdigest(), 16)


def _is_risky(url: str) -> bool:
    return "risky" in url.lower()


class FakeTranscriptionService:
    async def transcribe(self, video_url: str) -> TranscriptionResult:
        logger.debug("fake_transcription_called", video_url=video_url)
        await asyncio.sleep(0.3)

        h = _url_hash_int(video_url)
        text = _CANNED_TRANSCRIPTS[h % len(_CANNED_TRANSCRIPTS)]
        risky = _is_risky(video_url)

        labels = [
            ContentSafetyLabel(
                label="profanity",
                confidence=0.75 if risky else 0.05,
                severity=0.6 if risky else 0.01,
            ),
            ContentSafetyLabel(
                label="sensitive_social_issues",
                confidence=0.5 if risky else 0.02,
                severity=0.4 if risky else 0.0,
            ),
        ]

        duration = 30.0 + (h % 91)  # 30-120s
        return TranscriptionResult(
            text=text,
            content_safety_labels=labels,
            duration_seconds=duration,
        )


class FakeVisualModerationService:
    async def moderate_video(self, video_url: str) -> VisualModerationResult:
        logger.debug("fake_visual_moderation_called", video_url=video_url)
        await asyncio.sleep(0.3)

        h = _url_hash_int(video_url)
        risky = _is_risky(video_url)

        def _score(offset: int) -> float:
            base = ((h + offset) % 100) / 100.0
            if risky:
                return round(0.35 + base * 0.20, 3)
            return round(0.02 + base * 0.04, 3)

        frames = [
            FrameAnalysis(
                position_ms=i * 5000,
                nudity_score=_score(i),
                violence_score=_score(i + 10),
                weapon_score=_score(i + 20),
                gore_score=_score(i + 30),
                offensive_score=_score(i + 40),
            )
            for i in range(3)
        ]

        aggregate = {
            "adult_content": max(f.nudity_score for f in frames),
            "violence_weapons": max(max(f.violence_score, f.weapon_score) for f in frames),
            "racy_content": max(f.offensive_score for f in frames),
            "medical_gore": max(f.gore_score for f in frames),
            "spoof_fake": _score(99),
        }

        return VisualModerationResult(frames=frames, aggregate_scores=aggregate)


class FakeSummarizerService:
    async def summarize(
        self,
        video_url: str,
        transcript: TranscriptionResult | None,
        visual_moderation: VisualModerationResult | None,
    ) -> ContentSafetySummary:
        logger.debug("fake_summarizer_called", video_url=video_url)
        await asyncio.sleep(0.3)

        risky = _is_risky(video_url)

        if risky:
            return ContentSafetySummary(
                overall_assessment=(
                    "This content contains several elements that may pose brand safety risks. "
                    "Manual review is recommended before proceeding with partnership."
                ),
                adult_content_score=55.0,
                violence_weapons_score=50.0,
                racy_content_score=60.0,
                medical_gore_score=70.0,
                spoof_fake_score=65.0,
                profanity_score=55.0,
                hate_speech_score=60.0,
                misinformation_score=70.0,
                brand_mentions_score=75.0,
                disclosure_compliance_score=65.0,
                political_content_score=80.0,
                key_risks=[
                    "Elevated adult content indicators detected",
                    "Potential violence/weapons references",
                    "Profanity present in transcript",
                ],
                recommendations=[
                    "Conduct manual review before brand partnership",
                    "Consider content editing before sponsorship placement",
                    "Monitor audience reception closely",
                ],
                confidence=0.72,
            )

        return ContentSafetySummary(
            overall_assessment=(
                "Content appears safe for brand partnerships. "
                "No significant safety concerns were identified."
            ),
            adult_content_score=98.0,
            violence_weapons_score=97.0,
            racy_content_score=96.0,
            medical_gore_score=99.0,
            spoof_fake_score=95.0,
            profanity_score=97.0,
            hate_speech_score=99.0,
            misinformation_score=95.0,
            brand_mentions_score=92.0,
            disclosure_compliance_score=90.0,
            political_content_score=94.0,
            key_risks=["No significant risks identified"],
            recommendations=["Content is suitable for general brand partnerships"],
            confidence=0.95,
        )
