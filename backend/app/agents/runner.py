from typing import Any

from fastapi import HTTPException

from app.agents.base import DomainAgent
from app.agents.domain_managers.document_report import DocumentReportManager
from app.agents.domain_managers.growth_risk import GrowthRiskManager
from app.agents.domain_managers.legal_compliance import LegalComplianceManager
from app.agents.domain_managers.market_validation import MarketValidationManager
from app.agents.domain_managers.marketing_gtm import MarketingGtmManager
from app.agents.domain_managers.operations_it import OperationsItManager
from app.agents.domain_managers.people_labor import PeopleLaborManager
from app.agents.domain_managers.finance_tax import FinanceTaxManager
from app.agents.domain_managers.trade_area_location import TradeAreaLocationManager
from app.agents.domain_managers.funding_investment import FundingInvestmentManager
from app.agents.registry import DOMAIN_MANAGERS, SUBAGENTS
from app.schemas.agent_contract import (
    AgentRunRequest,
    AgentRunResponse,
    OrchestrateRequest,
)


_MANAGERS: dict[str, DomainAgent] = {
    MarketValidationManager.manager_id: MarketValidationManager(),
    FinanceTaxManager.manager_id: FinanceTaxManager(),
    LegalComplianceManager.manager_id: LegalComplianceManager(),
    PeopleLaborManager.manager_id: PeopleLaborManager(),
    MarketingGtmManager.manager_id: MarketingGtmManager(),
    OperationsItManager.manager_id: OperationsItManager(), 
    FundingInvestmentManager.manager_id: FundingInvestmentManager(),
    GrowthRiskManager.manager_id: GrowthRiskManager(),
    DocumentReportManager.manager_id: DocumentReportManager(),
    TradeAreaLocationManager.manager_id: TradeAreaLocationManager(),
}


def get_agent_implementation_status(manager_id: str, agent_id: str) -> str:
    manager = _MANAGERS.get(manager_id)
    if manager is None:
        return "not_implemented"
    if agent_id in manager.implemented_agent_ids:
        return "implemented"
    if agent_id in manager.supported_agent_ids:
        return "stub"
    return "not_implemented"


def get_manager_implementation_status(manager_id: str) -> str:
    if manager_id in _MANAGERS:
        return "implemented"
    if _manager_exists(manager_id):
        return "not_implemented"
    return "unknown"


def plan_manager_subagents(
    manager_id: str, request: OrchestrateRequest, context: dict[str, Any]
) -> list[dict[str, Any]]:
    manager = _MANAGERS.get(manager_id)
    if manager is None:
        return []
    return manager.plan_subagents(request, context)


def run_agent(request: AgentRunRequest) -> AgentRunResponse:
    if not _manager_exists(request.manager_id):
        raise HTTPException(
            status_code=404,
            detail=f"[Agents API] Unknown manager_id: {request.manager_id}",
        )
    if not _agent_exists(request.manager_id, request.agent_id):
        raise HTTPException(
            status_code=404, detail=f"[Agents API] Unknown agent_id: {request.agent_id}"
        )

    manager = _MANAGERS.get(request.manager_id)
    if manager is None:
        raise HTTPException(
            status_code=501,
            detail=f"[Agents API] Manager is registered but not implemented: {request.manager_id}",
        )
    if request.agent_id not in manager.supported_agent_ids:
        raise HTTPException(
            status_code=501,
            detail=f"[Agents API] Agent is registered but not implemented: {request.agent_id}",
        )
    return manager.run(request)


def _manager_exists(manager_id: str) -> bool:
    return any(manager["id"] == manager_id for manager in DOMAIN_MANAGERS)


def _agent_exists(manager_id: str, agent_id: str) -> bool:
    return any(
        agent["manager_id"] == manager_id and agent["id"] == agent_id
        for agent in SUBAGENTS
    )
