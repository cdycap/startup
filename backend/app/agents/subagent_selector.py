from typing import Any

from app.agents.manager_routing_profiles import RoutingStatus
from app.agents.subagent_routing_profiles import (
    SUBAGENT_CANDIDATE_THRESHOLD,
    SUBAGENT_AUTO_SELECT_THRESHOLD,
    SUBAGENT_ROUTING_PROFILES,
    SubagentRoutingProfile,
)
from app.schemas.agent_contract import OrchestrateRequest


def select_subagents(
    manager_id: str,
    request: OrchestrateRequest,
    context: dict[str, Any],
    supported_agent_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    supported = supported_agent_ids or {
        agent_id
        for agent_id, profile in SUBAGENT_ROUTING_PROFILES.items()
        if profile.get("manager_id") == manager_id
    }
    selected: list[dict[str, Any]] = []

    for profile in SUBAGENT_ROUTING_PROFILES.values():
        if profile.get("manager_id") != manager_id:
            continue
        agent_id = str(profile["agent_id"])
        if agent_id not in supported:
            continue

        score, matched_signals = _score_profile(profile, request, context)
        status = _select_status(profile, score, matched_signals)
        if status == "excluded":
            continue
        selected.append(
            {
                "agent_id": agent_id,
                "objective": str(profile["objective"]),
                "reason": _build_reason(profile, matched_signals),
                "selection_status": status,
                "routing_score": round(score, 3),
                "routing_order": int(profile.get("routing_order", 1000)),
                "matched_signals": matched_signals,
            }
        )

    return _dedupe(sorted(selected, key=lambda item: int(item["routing_order"])))


def _score_profile(
    profile: SubagentRoutingProfile,
    request: OrchestrateRequest,
    context: dict[str, Any],
) -> tuple[float, list[str]]:
    message = request.message.lower()
    business_type = _context_value(context, "business_type")
    operation_type = _context_value(context, "operation_type")
    stage = _context_value(context, "stage")
    goal = _context_value(context, "goal")
    constraints = _context_list(context, "constraints")

    matched_signals: list[str] = []
    score = 0.0

    keyword_hits = [
        keyword
        for keyword in profile.get("keywords", [])
        if keyword and keyword.lower() in message
    ]
    if keyword_hits:
        score += min(len(keyword_hits) / 2, 1.0) * 0.35
        matched_signals.append(f"keyword:{', '.join(keyword_hits[:3])}")

    if business_type and business_type in profile.get("business_types", []):
        score += 0.20
        matched_signals.append(f"business_type:{business_type}")

    if operation_type and operation_type in profile.get("operation_types", []):
        score += 0.15
        matched_signals.append(f"operation_type:{operation_type}")

    if stage and stage in profile.get("stages", []):
        score += 0.15
        matched_signals.append(f"stage:{stage}")

    if goal and goal in profile.get("goals", []):
        score += 0.10
        matched_signals.append(f"goal:{goal}")

    constraint_hits = [
        constraint
        for constraint in constraints
        if constraint in profile.get("constraints", [])
    ]
    if constraint_hits:
        score += 0.05
        matched_signals.append(f"constraint:{', '.join(constraint_hits)}")

    if profile.get("base_required"):
        score = max(score, SUBAGENT_AUTO_SELECT_THRESHOLD)
        matched_signals.append("base_required")

    return min(score, 1.0), matched_signals


def _select_status(
    profile: SubagentRoutingProfile, score: float, matched_signals: list[str]
) -> RoutingStatus:
    if profile.get("base_required"):
        return "auto_selected"
    if score >= SUBAGENT_AUTO_SELECT_THRESHOLD:
        return "auto_selected"
    if score >= SUBAGENT_CANDIDATE_THRESHOLD:
        return "candidate"
    return "excluded"


def _build_reason(profile: SubagentRoutingProfile, matched_signals: list[str]) -> str:
    reason = str(profile.get("reason") or "")
    if not matched_signals:
        return reason
    return f"{reason} 선택 근거: {'; '.join(matched_signals)}"


def _context_value(context: dict[str, Any], key: str) -> str:
    value = context.get(key)
    if value is None and isinstance(context.get("input_analysis"), dict):
        value = context["input_analysis"].get(key)
    return str(value or "")


def _context_list(context: dict[str, Any], key: str) -> list[str]:
    value = context.get(key)
    if value is None and isinstance(context.get("input_analysis"), dict):
        value = context["input_analysis"].get(key)
    if isinstance(value, list):
        return [str(item) for item in value]
    return []


def _dedupe(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        agent_id = str(item["agent_id"])
        if agent_id in seen:
            continue
        seen.add(agent_id)
        selected.append(item)
    return selected
