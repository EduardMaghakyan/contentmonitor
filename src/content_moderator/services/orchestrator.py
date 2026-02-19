from __future__ import annotations

import asyncio
import time
import uuid

import structlog

from content_moderator.models.responses import (
    TEXT_WEIGHTS,
    VISUAL_WEIGHTS,
    AISummary,
    AnalysisResponse,
    CategoryScore,
    SafetyStatus,
    ServiceStatus,
    TextSafetyResult,
    VisualSafetyResult,
    compute_weighted_score,
    determine_status,
    sightengine_to_safety,
)
from content_moderator.services.protocols import Summarizer, Transcriber, VisualModerator
from content_moderator.services.summarizer import ContentSafetySummary
from content_moderator.services.transcription import TranscriptionResult
from content_moderator.services.visual_moderation import VisualModerationResult

logger = structlog.get_logger()


class OrchestratorService:
    def __init__(
        self,
        transcription: Transcriber,
        visual_moderation: VisualModerator,
        summarizer: Summarizer,
    ) -> None:
        self._transcription = transcription
        self._visual = visual_moderation
        self._summarizer = summarizer

    async def analyze(self, video_url: str) -> AnalysisResponse:
        logger.debug("orchestrator_analyze_started", video_url=video_url)
        service_statuses: list[ServiceStatus] = []

        (transcript, ts_status), (visual, vs_status) = await asyncio.gather(
            self._safe_transcribe(video_url),
            self._safe_moderate(video_url),
        )
        service_statuses.extend([ts_status, vs_status])

        summary, sum_status = await self._safe_summarize(video_url, transcript, visual)
        service_statuses.append(sum_status)

        response = self._build_response(video_url, transcript, visual, summary, service_statuses)
        logger.debug(
            "orchestrator_analyze_completed",
            video_url=video_url,
            overall_score=response.overall_score,
            overall_status=response.overall_status,
        )
        return response

    async def _safe_transcribe(self, url: str) -> tuple[TranscriptionResult | None, ServiceStatus]:
        start = time.monotonic()
        try:
            result = await self._transcription.transcribe(url)
            duration_ms = round((time.monotonic() - start) * 1000, 1)
            logger.info(
                "pipeline_stage_completed",
                service="assemblyai",
                success=True,
                duration_ms=duration_ms,
            )
            return result, ServiceStatus(
                service="assemblyai",
                success=True,
                duration_ms=duration_ms,
            )
        except Exception as exc:
            duration_ms = round((time.monotonic() - start) * 1000, 1)
            logger.exception("pipeline_stage_failed", service="assemblyai", duration_ms=duration_ms)
            return None, ServiceStatus(
                service="assemblyai",
                success=False,
                error=str(exc),
                duration_ms=duration_ms,
            )

    async def _safe_moderate(self, url: str) -> tuple[VisualModerationResult | None, ServiceStatus]:
        start = time.monotonic()
        try:
            result = await self._visual.moderate_video(url)
            duration_ms = round((time.monotonic() - start) * 1000, 1)
            logger.info(
                "pipeline_stage_completed",
                service="sightengine",
                success=True,
                duration_ms=duration_ms,
            )
            return result, ServiceStatus(
                service="sightengine",
                success=True,
                duration_ms=duration_ms,
            )
        except Exception as exc:
            duration_ms = round((time.monotonic() - start) * 1000, 1)
            logger.exception(
                "pipeline_stage_failed", service="sightengine", duration_ms=duration_ms
            )
            return None, ServiceStatus(
                service="sightengine",
                success=False,
                error=str(exc),
                duration_ms=duration_ms,
            )

    async def _safe_summarize(
        self,
        url: str,
        transcript: TranscriptionResult | None,
        visual: VisualModerationResult | None,
    ) -> tuple[ContentSafetySummary | None, ServiceStatus]:
        start = time.monotonic()
        try:
            result = await self._summarizer.summarize(url, transcript, visual)
            duration_ms = round((time.monotonic() - start) * 1000, 1)
            logger.info(
                "pipeline_stage_completed",
                service="anthropic",
                success=True,
                duration_ms=duration_ms,
            )
            return result, ServiceStatus(
                service="anthropic",
                success=True,
                duration_ms=duration_ms,
            )
        except Exception as exc:
            duration_ms = round((time.monotonic() - start) * 1000, 1)
            logger.exception("pipeline_stage_failed", service="anthropic", duration_ms=duration_ms)
            return None, ServiceStatus(
                service="anthropic",
                success=False,
                error=str(exc),
                duration_ms=duration_ms,
            )

    def _build_response(
        self,
        video_url: str,
        transcript: TranscriptionResult | None,
        visual: VisualModerationResult | None,
        summary: ContentSafetySummary | None,
        service_statuses: list[ServiceStatus],
    ) -> AnalysisResponse:
        visual_safety = self._build_visual_safety(visual, summary)
        text_safety = self._build_text_safety(transcript, summary)
        ai_summary = self._build_ai_summary(summary)

        scores = []
        if visual_safety:
            scores.append(visual_safety.overall_score)
        if text_safety:
            scores.append(text_safety.overall_score)

        overall_score = round(sum(scores) / len(scores), 1) if scores else None
        overall_status: SafetyStatus | None = (
            determine_status(overall_score, "overall", is_visual=True)
            if overall_score is not None
            else None
        )

        return AnalysisResponse(
            job_id=str(uuid.uuid4()),
            video_url=str(video_url),
            visual_safety=visual_safety,
            text_safety=text_safety,
            ai_summary=ai_summary,
            overall_score=overall_score,
            overall_status=overall_status,
            service_statuses=service_statuses,
        )

    def _build_visual_safety(
        self,
        visual: VisualModerationResult | None,
        summary: ContentSafetySummary | None,
    ) -> VisualSafetyResult | None:
        if not visual and not summary:
            return None

        if visual:
            scores = {
                "adult_content": sightengine_to_safety(visual.aggregate_scores["adult_content"]),
                "violence_weapons": sightengine_to_safety(
                    visual.aggregate_scores["violence_weapons"]
                ),
                "racy_content": sightengine_to_safety(visual.aggregate_scores["racy_content"]),
                "medical_gore": sightengine_to_safety(visual.aggregate_scores["medical_gore"]),
                "spoof_fake": sightengine_to_safety(visual.aggregate_scores["spoof_fake"]),
            }
            frames_analyzed = len(visual.frames)
        elif summary:
            scores = {
                "adult_content": summary.adult_content_score,
                "violence_weapons": summary.violence_weapons_score,
                "racy_content": summary.racy_content_score,
                "medical_gore": summary.medical_gore_score,
                "spoof_fake": summary.spoof_fake_score,
            }
            frames_analyzed = 0
        else:
            return None

        categories = [
            CategoryScore(
                category=cat,
                score=score,
                status=determine_status(score, cat, is_visual=True),
            )
            for cat, score in scores.items()
        ]

        overall = compute_weighted_score(scores, VISUAL_WEIGHTS)
        return VisualSafetyResult(
            overall_score=overall,
            overall_status=determine_status(overall, "overall", is_visual=True),
            categories=categories,
            frames_analyzed=frames_analyzed,
        )

    def _build_text_safety(
        self,
        transcript: TranscriptionResult | None,
        summary: ContentSafetySummary | None,
    ) -> TextSafetyResult | None:
        if not summary:
            return None

        scores = {
            "profanity": summary.profanity_score,
            "hate_speech": summary.hate_speech_score,
            "misinformation": summary.misinformation_score,
            "brand_mentions": summary.brand_mentions_score,
            "disclosure_compliance": summary.disclosure_compliance_score,
            "political_content": summary.political_content_score,
        }

        details_map: dict[str, str] = {}
        if scores["brand_mentions"] < 85.0:
            details_map["brand_mentions"] = (
                "Brand mention safety is below threshold. "
                "Review content for unauthorized or negative brand references."
            )
        if scores["disclosure_compliance"] < 85.0:
            details_map["disclosure_compliance"] = (
                "Disclosure compliance is below threshold. "
                "Ensure sponsored content includes required FTC/advertising disclosures."
            )

        categories = [
            CategoryScore(
                category=cat,
                score=score,
                status=determine_status(score, cat, is_visual=False),
                details=details_map.get(cat),
            )
            for cat, score in scores.items()
        ]

        overall = compute_weighted_score(scores, TEXT_WEIGHTS)
        return TextSafetyResult(
            overall_score=overall,
            overall_status=determine_status(overall, "overall", is_visual=False),
            categories=categories,
            transcript_preview=(transcript.text[:500] if transcript and transcript.text else None),
        )

    def _build_ai_summary(self, summary: ContentSafetySummary | None) -> AISummary | None:
        if not summary:
            return None
        return AISummary(
            overall_assessment=summary.overall_assessment,
            key_risks=summary.key_risks,
            recommendations=summary.recommendations,
            confidence=summary.confidence,
        )
