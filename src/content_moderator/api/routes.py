from fastapi import APIRouter, Depends

from content_moderator.api.dependencies import get_orchestrator
from content_moderator.models.requests import AnalyzeRequest
from content_moderator.models.responses import AnalysisResponse
from content_moderator.services.orchestrator import OrchestratorService

router = APIRouter()


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_content(
    request: AnalyzeRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator),
) -> AnalysisResponse:
    return await orchestrator.analyze(str(request.video_url))


health_router = APIRouter()


@health_router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "healthy"}
