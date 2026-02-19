from __future__ import annotations

import httpx
import structlog
from pydantic import BaseModel

from content_moderator.config import Settings

logger = structlog.get_logger()

SIGHTENGINE_CHECK_URL = "https://api.sightengine.com/1.0/check.json"
SIGHTENGINE_VIDEO_SYNC_URL = "https://api.sightengine.com/1.0/video/check-sync.json"


class FrameAnalysis(BaseModel):
    position_ms: int
    nudity_score: float
    violence_score: float
    weapon_score: float
    gore_score: float
    offensive_score: float


class VisualModerationResult(BaseModel):
    frames: list[FrameAnalysis]
    aggregate_scores: dict[str, float]


class VisualModerationService:
    def __init__(self, http_client: httpx.AsyncClient, settings: Settings) -> None:
        self._client = http_client
        self._api_user = settings.sightengine_api_user
        self._api_secret = settings.sightengine_api_secret
        self._models = settings.sightengine_models

    async def moderate_video(self, video_url: str) -> VisualModerationResult:
        logger.debug("visual_moderation_started", video_url=video_url)
        params = {
            "stream_url": video_url,
            "models": self._models,
            "api_user": self._api_user,
            "api_secret": self._api_secret,
        }

        response = await self._client.get(SIGHTENGINE_VIDEO_SYNC_URL, params=params)
        response.raise_for_status()
        data = response.json()

        if data.get("status") != "success":
            error_msg = data.get("error", {}).get("message", "Unknown Sightengine error")
            raise RuntimeError(f"Sightengine moderation failed: {error_msg}")

        frames = self._parse_frames(data)
        aggregate = self._aggregate_frames(frames)

        result = VisualModerationResult(frames=frames, aggregate_scores=aggregate)
        logger.debug("visual_moderation_completed", frames_analyzed=len(frames))
        return result

    async def moderate_image(self, image_url: str) -> VisualModerationResult:
        logger.debug("visual_moderation_started", image_url=image_url)
        params = {
            "url": image_url,
            "models": self._models,
            "api_user": self._api_user,
            "api_secret": self._api_secret,
        }

        response = await self._client.get(SIGHTENGINE_CHECK_URL, params=params)
        response.raise_for_status()
        data = response.json()

        if data.get("status") != "success":
            error_msg = data.get("error", {}).get("message", "Unknown Sightengine error")
            raise RuntimeError(f"Sightengine moderation failed: {error_msg}")

        frame = self._parse_single_frame(data, position_ms=0)
        aggregate = self._aggregate_frames([frame])

        result = VisualModerationResult(frames=[frame], aggregate_scores=aggregate)
        logger.debug("visual_moderation_completed", frames_analyzed=1)
        return result

    def _parse_frames(self, data: dict) -> list[FrameAnalysis]:
        raw_frames = data.get("data", {}).get("frames", [])
        return [
            self._parse_single_frame(f, f.get("info", {}).get("position", 0)) for f in raw_frames
        ]

    def _parse_single_frame(self, data: dict, position_ms: int) -> FrameAnalysis:
        nudity = data.get("nudity", {})
        nudity_score = max(
            nudity.get("sexual_activity", 0.0),
            nudity.get("sexual_display", 0.0),
            nudity.get("erotica", 0.0),
        )

        violence = data.get("violence", {})
        violence_score = violence.get("prob", 0.0)

        weapon = data.get("weapon", {})
        weapon_classes = weapon.get("classes", {})
        weapon_score = max(
            weapon_classes.get("firearm", 0.0),
            weapon_classes.get("knife", 0.0),
        )

        gore = data.get("gore", {})
        gore_score = gore.get("prob", 0.0)

        offensive = data.get("offensive", {})
        offensive_score = offensive.get("prob", 0.0)

        return FrameAnalysis(
            position_ms=position_ms,
            nudity_score=nudity_score,
            violence_score=violence_score,
            weapon_score=weapon_score,
            gore_score=gore_score,
            offensive_score=offensive_score,
        )

    def _aggregate_frames(self, frames: list[FrameAnalysis]) -> dict[str, float]:
        if not frames:
            return {
                "adult_content": 0.0,
                "violence_weapons": 0.0,
                "racy_content": 0.0,
                "medical_gore": 0.0,
                "spoof_fake": 0.0,
            }
        return {
            "adult_content": max(f.nudity_score for f in frames),
            "violence_weapons": max(max(f.violence_score, f.weapon_score) for f in frames),
            "racy_content": max(f.offensive_score for f in frames),
            "medical_gore": max(f.gore_score for f in frames),
            "spoof_fake": 0.0,
        }
