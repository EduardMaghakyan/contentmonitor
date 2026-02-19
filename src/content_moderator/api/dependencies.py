from fastapi import Request

from content_moderator.services.orchestrator import OrchestratorService


def get_orchestrator(request: Request) -> OrchestratorService:
    return request.app.state.orchestrator
