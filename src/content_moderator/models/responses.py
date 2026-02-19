from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class SafetyStatus(StrEnum):
    SAFE = "safe"
    WARNING = "warning"
    UNSAFE = "unsafe"


VISUAL_THRESHOLDS = {"safe": 90.0, "warning": 70.0}
TEXT_THRESHOLDS = {"safe": 85.0, "warning": 70.0}
STRICT_THRESHOLDS = {"safe": 90.0, "warning": 70.0}

STRICT_CATEGORIES = {"hate_speech", "violence_weapons"}

VISUAL_WEIGHTS: dict[str, float] = {
    "adult_content": 2.0,
    "violence_weapons": 2.0,
    "racy_content": 1.0,
    "medical_gore": 1.0,
    "spoof_fake": 1.0,
}

TEXT_WEIGHTS: dict[str, float] = {
    "profanity": 1.0,
    "hate_speech": 2.0,
    "misinformation": 2.0,
    "brand_mentions": 1.0,
    "disclosure_compliance": 1.0,
    "political_content": 0.5,
}


def sightengine_to_safety(detection_score: float) -> float:
    return round((1.0 - max(0.0, min(1.0, detection_score))) * 100, 1)


def determine_status(
    score: float,
    category: str,
    *,
    is_visual: bool = True,
) -> SafetyStatus:
    if category in STRICT_CATEGORIES:
        thresholds = STRICT_THRESHOLDS
    elif is_visual:
        thresholds = VISUAL_THRESHOLDS
    else:
        thresholds = TEXT_THRESHOLDS

    if score >= thresholds["safe"]:
        return SafetyStatus.SAFE
    if score >= thresholds["warning"]:
        return SafetyStatus.WARNING
    return SafetyStatus.UNSAFE


def compute_weighted_score(scores: dict[str, float], weights: dict[str, float]) -> float:
    total_weight = 0.0
    weighted_sum = 0.0
    for category, score in scores.items():
        w = weights.get(category, 1.0)
        weighted_sum += score * w
        total_weight += w
    if total_weight == 0:
        return 0.0
    return round(weighted_sum / total_weight, 1)


class CategoryScore(BaseModel):
    category: str
    score: float = Field(..., ge=0.0, le=100.0, description="Safety percentage 0-100")
    status: SafetyStatus
    details: str | None = None


class VisualSafetyResult(BaseModel):
    overall_score: float = Field(..., ge=0.0, le=100.0)
    overall_status: SafetyStatus
    categories: list[CategoryScore]
    frames_analyzed: int


class TextSafetyResult(BaseModel):
    overall_score: float = Field(..., ge=0.0, le=100.0)
    overall_status: SafetyStatus
    categories: list[CategoryScore]
    transcript_preview: str | None = None


class AISummary(BaseModel):
    overall_assessment: str
    key_risks: list[str]
    recommendations: list[str]
    confidence: float = Field(..., ge=0.0, le=1.0)


class ServiceStatus(BaseModel):
    service: str
    success: bool
    error: str | None = None
    duration_ms: float


class AnalysisResponse(BaseModel):
    job_id: str
    video_url: str
    visual_safety: VisualSafetyResult | None = None
    text_safety: TextSafetyResult | None = None
    ai_summary: AISummary | None = None
    overall_score: float | None = Field(default=None, ge=0.0, le=100.0)
    overall_status: SafetyStatus | None = None
    service_statuses: list[ServiceStatus]
    analyzed_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
