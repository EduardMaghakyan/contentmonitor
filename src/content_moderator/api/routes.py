import structlog
from fastapi import APIRouter, Depends

from content_moderator.api.dependencies import get_orchestrator
from content_moderator.models.requests import AnalyzeRequest
from content_moderator.models.responses import AnalysisResponse
from content_moderator.services.orchestrator import OrchestratorService

logger = structlog.get_logger()

router = APIRouter()


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_content(
    request: AnalyzeRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator),
) -> AnalysisResponse:
    video_url = str(request.video_url)
    logger.info("analyze_request_received", video_url=video_url)
    response = await orchestrator.analyze(video_url)
    logger.info(
        "analyze_request_completed",
        job_id=response.job_id,
        overall_status=response.overall_status,
    )
    return response


health_router = APIRouter()


@health_router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "healthy"}
