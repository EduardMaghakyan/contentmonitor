import pytest

from content_moderator.config import Settings
from content_moderator.services.summarizer import ContentSafetySummary
from content_moderator.services.transcription import ContentSafetyLabel, TranscriptionResult
from content_moderator.services.visual_moderation import (
    FrameAnalysis,
    VisualModerationResult,
)


@pytest.fixture
def mock_settings() -> Settings:
    return Settings(
        assemblyai_api_key="test-key",
        sightengine_api_user="test-user",
        sightengine_api_secret="test-secret",
        anthropic_api_key="test-key",
    )


@pytest.fixture
def sample_transcription_result() -> TranscriptionResult:
    return TranscriptionResult(
        text="Hello everyone, welcome to my channel. Today we're reviewing this amazing product.",
        content_safety_labels=[
            ContentSafetyLabel(label="profanity", confidence=0.05, severity=0.0),
            ContentSafetyLabel(label="hate_speech", confidence=0.01, severity=0.0),
        ],
        duration_seconds=45.0,
    )


@pytest.fixture
def sample_visual_result() -> VisualModerationResult:
    return VisualModerationResult(
        frames=[
            FrameAnalysis(
                position_ms=0,
                nudity_score=0.02,
                violence_score=0.01,
                weapon_score=0.0,
                gore_score=0.0,
                offensive_score=0.03,
            ),
            FrameAnalysis(
                position_ms=5000,
                nudity_score=0.05,
                violence_score=0.02,
                weapon_score=0.0,
                gore_score=0.01,
                offensive_score=0.04,
            ),
        ],
        aggregate_scores={
            "adult_content": 0.05,
            "violence_weapons": 0.02,
            "racy_content": 0.04,
            "medical_gore": 0.01,
            "spoof_fake": 0.0,
        },
    )


@pytest.fixture
def sample_summary() -> ContentSafetySummary:
    return ContentSafetySummary(
        overall_assessment="Content appears safe for brand partnerships.",
        adult_content_score=95.0,
        violence_weapons_score=98.0,
        racy_content_score=96.0,
        medical_gore_score=99.0,
        spoof_fake_score=100.0,
        profanity_score=95.0,
        hate_speech_score=99.0,
        misinformation_score=92.0,
        brand_mentions_score=85.0,
        disclosure_compliance_score=80.0,
        political_content_score=95.0,
        key_risks=["Minor brand mention without disclosure"],
        recommendations=["Add sponsorship disclosure if applicable"],
        confidence=0.85,
    )


@pytest.fixture
def sample_sightengine_video_response() -> dict:
    return {
        "status": "success",
        "request": {"id": "req_test", "timestamp": 1000000},
        "media": {"id": "med_test", "uri": "video.mp4"},
        "data": {
            "frames": [
                {
                    "info": {"id": "frame_1", "position": 0},
                    "nudity": {
                        "sexual_activity": 0.01,
                        "sexual_display": 0.02,
                        "erotica": 0.01,
                        "none": 0.97,
                    },
                    "violence": {
                        "prob": 0.03,
                        "classes": {"physical_violence": 0.02, "firearm_threat": 0.01},
                    },
                    "weapon": {"classes": {"firearm": 0.01, "knife": 0.0, "firearm_toy": 0.0}},
                    "gore": {
                        "prob": 0.01,
                        "classes": {"very_bloody": 0.0, "slightly_bloody": 0.01},
                    },
                    "offensive": {"prob": 0.02},
                },
                {
                    "info": {"id": "frame_2", "position": 5000},
                    "nudity": {
                        "sexual_activity": 0.01,
                        "sexual_display": 0.01,
                        "erotica": 0.01,
                        "none": 0.98,
                    },
                    "violence": {
                        "prob": 0.01,
                        "classes": {"physical_violence": 0.01, "firearm_threat": 0.0},
                    },
                    "weapon": {"classes": {"firearm": 0.0, "knife": 0.0, "firearm_toy": 0.0}},
                    "gore": {
                        "prob": 0.0,
                        "classes": {"very_bloody": 0.0, "slightly_bloody": 0.0},
                    },
                    "offensive": {"prob": 0.01},
                },
            ]
        },
    }
