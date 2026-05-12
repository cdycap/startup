from fastapi import APIRouter

from app.agents.orchestrator import build_orchestration_plan
from app.agents.orchestration_engine import run_orchestration
from app.agents.registry import DOMAIN_MANAGERS, SUBAGENTS
from app.agents.runner import (
    get_agent_implementation_status,
    get_manager_implementation_status,
)
from app.agents.runner import run_agent as run_domain_agent
from app.schemas.agent_contract import (
    AgentRunRequest,
    AgentRunResponse,
    OrchestrateRequest,
)
from app.schemas.orchestration import OrchestrationRunRequest, OrchestrationRunResponse

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("/registry")
def get_registry() -> dict[str, list[dict[str, str]]]:
    domain_managers = [
        {
            **manager,
            "implementation_status": get_manager_implementation_status(manager["id"]),
        }
        for manager in DOMAIN_MANAGERS
    ]
    subagents = [
        {
            **agent,
            "implementation_status": get_agent_implementation_status(
                agent["manager_id"], agent["id"]
            ),
        }
        for agent in SUBAGENTS
    ]
    return {"domain_managers": domain_managers, "subagents": subagents}


@router.post("/orchestrate")
def orchestrate(request: OrchestrateRequest) -> dict:
    return build_orchestration_plan(request)


@router.post("/orchestration/run", response_model=OrchestrationRunResponse)
def run_orchestration_flow(
    request: OrchestrationRunRequest,
) -> OrchestrationRunResponse:
    return run_orchestration(request)


@router.post("/run", response_model=AgentRunResponse)
def run_agent(request: AgentRunRequest) -> AgentRunResponse:
    return run_domain_agent(request)
