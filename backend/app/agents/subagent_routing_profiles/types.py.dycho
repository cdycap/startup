from typing import TypedDict

from app.agents.manager_routing_profiles import RoutingPriority, RoutingRiskLevel


class SubagentRoutingProfile(TypedDict, total=False):
    manager_id: str
    agent_id: str
    display_name: str
    objective: str
    reason: str
    keywords: list[str]
    business_types: list[str]
    operation_types: list[str]
    stages: list[str]
    goals: list[str]
    constraints: list[str]
    risk_level: RoutingRiskLevel
    default_priority: RoutingPriority
    base_required: bool
    routing_order: int
