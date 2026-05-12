from app.agents.registry import SUBAGENTS
from app.agents.subagent_routing_profiles import (
    common_ops,
    document_report,
    finance_tax,
    funding_investment,
    growth_risk,
    legal_compliance,
    market_validation,
    marketing_gtm,
    operations_it,
    people_labor,
    quality_evidence,
    trade_area_location,
)
from app.agents.subagent_routing_profiles.types import SubagentRoutingProfile


SUBAGENT_AUTO_SELECT_THRESHOLD = 0.70
SUBAGENT_CANDIDATE_THRESHOLD = 0.35

SUBAGENT_ROUTING_PROFILE_MODULES = {
    "common_ops": "app.agents.subagent_routing_profiles.common_ops",
    "market_validation": "app.agents.subagent_routing_profiles.market_validation",
    "trade_area_location": "app.agents.subagent_routing_profiles.trade_area_location",
    "legal_compliance": "app.agents.subagent_routing_profiles.legal_compliance",
    "funding_investment": "app.agents.subagent_routing_profiles.funding_investment",
    "finance_tax": "app.agents.subagent_routing_profiles.finance_tax",
    "people_labor": "app.agents.subagent_routing_profiles.people_labor",
    "marketing_gtm": "app.agents.subagent_routing_profiles.marketing_gtm",
    "operations_it": "app.agents.subagent_routing_profiles.operations_it",
    "growth_risk": "app.agents.subagent_routing_profiles.growth_risk",
    "document_report": "app.agents.subagent_routing_profiles.document_report",
    "quality_evidence": "app.agents.subagent_routing_profiles.quality_evidence",
}

_PROFILE_MODULES = (
    ("common_ops", common_ops.PROFILE_OVERRIDES),
    ("market_validation", market_validation.PROFILE_OVERRIDES),
    ("trade_area_location", trade_area_location.PROFILE_OVERRIDES),
    ("legal_compliance", legal_compliance.PROFILE_OVERRIDES),
    ("funding_investment", funding_investment.PROFILE_OVERRIDES),
    ("finance_tax", finance_tax.PROFILE_OVERRIDES),
    ("people_labor", people_labor.PROFILE_OVERRIDES),
    ("marketing_gtm", marketing_gtm.PROFILE_OVERRIDES),
    ("operations_it", operations_it.PROFILE_OVERRIDES),
    ("growth_risk", growth_risk.PROFILE_OVERRIDES),
    ("document_report", document_report.PROFILE_OVERRIDES),
    ("quality_evidence", quality_evidence.PROFILE_OVERRIDES),
)


def _build_profiles() -> dict[str, SubagentRoutingProfile]:
    overrides = _merge_overrides()
    profiles: dict[str, SubagentRoutingProfile] = {}
    for subagent in SUBAGENTS:
        agent_id = subagent["id"]
        manager_id = subagent["manager_id"]
        display_name = subagent["name"]
        default_profile: SubagentRoutingProfile = {
            "manager_id": manager_id,
            "agent_id": agent_id,
            "display_name": display_name,
            "objective": f"{display_name} 작업 수행",
            "reason": f"{display_name} 기준으로 사용자 입력을 검토합니다.",
            "keywords": _default_keywords(agent_id, display_name),
            "risk_level": "medium",
            "default_priority": "P1",
        }
        default_profile.update(overrides.get(agent_id, {}))
        default_profile["manager_id"] = manager_id
        default_profile["agent_id"] = agent_id
        default_profile["display_name"] = display_name
        profiles[agent_id] = default_profile
    return profiles


def _merge_overrides() -> dict[str, SubagentRoutingProfile]:
    registry_manager_by_agent = {
        subagent["id"]: subagent["manager_id"] for subagent in SUBAGENTS
    }
    overrides: dict[str, SubagentRoutingProfile] = {}
    for manager_id, manager_overrides in _PROFILE_MODULES:
        for agent_id, profile in manager_overrides.items():
            if agent_id not in registry_manager_by_agent:
                raise ValueError(f"Unknown subagent routing profile ID: {agent_id}")
            if registry_manager_by_agent[agent_id] != manager_id:
                raise ValueError(
                    f"{agent_id} belongs to {registry_manager_by_agent[agent_id]}, "
                    f"not {manager_id}"
                )
            if agent_id in overrides:
                raise ValueError(f"Duplicate subagent routing profile ID: {agent_id}")
            overrides[agent_id] = profile
    return overrides


def _default_keywords(agent_id: str, display_name: str) -> list[str]:
    tokens = [
        token
        for token in agent_id.replace("-", "_").split("_")
        if len(token) > 2 and token not in {"and", "the"}
    ]
    return [display_name, *tokens]


SUBAGENT_ROUTING_PROFILES = _build_profiles()

__all__ = [
    "SUBAGENT_AUTO_SELECT_THRESHOLD",
    "SUBAGENT_CANDIDATE_THRESHOLD",
    "SUBAGENT_ROUTING_PROFILE_MODULES",
    "SUBAGENT_ROUTING_PROFILES",
    "SubagentRoutingProfile",
]
