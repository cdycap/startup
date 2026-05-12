import json
from dataclasses import dataclass, field
from typing import Any, Literal

from app.agents.manager_routing_profiles import (
    AUTO_SELECT_THRESHOLD,
    CANDIDATE_THRESHOLD,
    HIGH_RISK_CONSTRAINTS,
    MANAGER_ROUTING_PROFILES,
    SCORE_WEIGHTS,
    ManagerRoutingProfile,
    RoutingStatus,
)
from app.agents.registry import DOMAIN_MANAGERS
from app.schemas.agent_contract import OrchestrateRequest
from app.schemas.orchestration import StartupInputAnalysis
from app.services.llm_client import LLMClientError, llm_client


ManagerSelectionSource = Literal["llm", "llm_fallback", "rules"]


@dataclass(frozen=True)
class ManagerSelectionResult:
    manager_ids: list[str]
    source: ManagerSelectionSource
    notes: list[str]
    candidate_manager_ids: list[str] = field(default_factory=list)
    excluded_manager_ids: list[str] = field(default_factory=list)
    auto_included_manager_ids: list[str] = field(default_factory=list)
    inclusion_reasons: dict[str, list[str]] = field(default_factory=dict)
    user_selected_manager_ids: list[str] = field(default_factory=list)
    manager_scores: list[dict[str, Any]] = field(default_factory=list)
    routing: dict[str, Any] = field(default_factory=dict)


_MANAGER_IDS = {manager["id"] for manager in DOMAIN_MANAGERS}
_MANAGER_NAMES = {manager["id"]: manager["name"] for manager in DOMAIN_MANAGERS}
_MANAGER_ORDER = [manager["id"] for manager in DOMAIN_MANAGERS]


def select_managers(
    request: OrchestrateRequest,
    analysis: StartupInputAnalysis,
    rule_manager_ids: list[str],
) -> ManagerSelectionResult:
    if request.context.get("use_llm_manager_selection") is False:
        scored = _score_managers(
            request=request,
            analysis=analysis,
            rule_manager_ids=rule_manager_ids,
            llm_scores={},
        )
        return _build_result(
            manager_ids=rule_manager_ids,
            source="rules",
            notes=[
                "context.use_llm_manager_selection=false; rule-based selection used."
            ],
            scored=scored,
        )

    try:
        provider_override = _resolve_provider_override(request.context)
        result = llm_client.complete(
            system_prompt=_build_system_prompt(),
            user_prompt=_build_user_prompt(request, analysis, rule_manager_ids),
            provider=provider_override,
        )
        data = _extract_json_object(result.content)
        llm_scores, llm_notes = _extract_llm_scores(data)
        if not llm_scores:
            raise ValueError("LLM response did not include valid manager scores")

        scored = _score_managers(
            request=request,
            analysis=analysis,
            rule_manager_ids=rule_manager_ids,
            llm_scores=llm_scores,
        )
        selected_manager_ids = _manager_ids_by_status(scored, "auto_selected")
        notes = _humanize_manager_ids([*_extract_notes(data), *llm_notes])
        if not notes:
            notes = _build_selection_notes(scored)
        return _build_result(
            manager_ids=selected_manager_ids,
            source="llm",
            notes=notes,
            scored=scored,
        )
    except (LLMClientError, ValueError, TypeError, json.JSONDecodeError) as exc:
        scored = _score_managers(
            request=request,
            analysis=analysis,
            rule_manager_ids=rule_manager_ids,
            llm_scores={},
        )
        return _build_result(
            manager_ids=rule_manager_ids,
            source="llm_fallback",
            notes=[f"LLM manager selection failed; rule fallback used: {exc}"],
            scored=scored,
        )


def _build_system_prompt() -> str:
    return (
        "You are the domain manager selector for a startup-support AI system. "
        "Score only domain manager IDs from the official registry. "
        "Do not choose subagents. Return JSON only. "
        "In notes, use Korean domain manager names, not manager IDs."
    )


def _build_user_prompt(
    request: OrchestrateRequest,
    analysis: StartupInputAnalysis,
    rule_manager_ids: list[str],
) -> str:
    payload = {
        "user_message": request.message,
        "input_analysis": analysis.model_dump(),
        "context": request.context,
        "rule_fallback_manager_ids": rule_manager_ids,
        "available_domain_managers": DOMAIN_MANAGERS,
        "manager_routing_profiles": MANAGER_ROUTING_PROFILES,
        "scoring_policy": {
            "weights": SCORE_WEIGHTS,
            "auto_select_threshold": AUTO_SELECT_THRESHOLD,
            "candidate_threshold": CANDIDATE_THRESHOLD,
        },
        "required_output": {
            "manager_scores": [
                {
                    "manager_id": "official_manager_id",
                    "score": "0.0_to_1.0",
                    "reason": "short reason in Korean",
                }
            ],
            "notes": ["short overall reason in Korean"],
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _score_managers(
    request: OrchestrateRequest,
    analysis: StartupInputAnalysis,
    rule_manager_ids: list[str],
    llm_scores: dict[str, float],
) -> list[dict[str, Any]]:
    rule_manager_set = set(rule_manager_ids)
    scored: list[dict[str, Any]] = []
    for manager_id in _MANAGER_ORDER:
        profile = MANAGER_ROUTING_PROFILES[manager_id]
        rule_score, rule_signals = _rule_score(
            manager_id, profile, request, analysis, rule_manager_set
        )
        profile_score, profile_signals = _profile_score(profile, request, analysis)
        llm_score = llm_scores.get(manager_id, 0.0)
        risk_score, risk_signals = _risk_score(
            manager_id, profile, request, analysis, rule_manager_set
        )
        final_score = (
            rule_score * SCORE_WEIGHTS["rule"]
            + profile_score * SCORE_WEIGHTS["profile"]
            + llm_score * SCORE_WEIGHTS["llm"]
            + risk_score * SCORE_WEIGHTS["risk"]
        )

        if manager_id in rule_manager_set:
            final_score = max(final_score, AUTO_SELECT_THRESHOLD + 0.03)
        if profile.get("base_required") or profile.get("final_required"):
            final_score = max(final_score, 1.0)

        status = _status_for_score(profile, final_score, risk_score)
        scored.append(
            {
                "manager_id": manager_id,
                "manager_name": _MANAGER_NAMES[manager_id],
                "status": status,
                "score": round(min(final_score, 1.0), 3),
                "score_parts": {
                    "rule": round(rule_score, 3),
                    "profile": round(profile_score, 3),
                    "llm": round(llm_score, 3),
                    "risk": round(risk_score, 3),
                },
                "matched_signals": [
                    *rule_signals,
                    *profile_signals,
                    *risk_signals,
                ],
                "risk_level": profile.get("risk_level", "medium"),
                "default_priority": profile.get("default_priority", "P1"),
            }
        )
    return scored


def _rule_score(
    manager_id: str,
    profile: ManagerRoutingProfile,
    request: OrchestrateRequest,
    analysis: StartupInputAnalysis,
    rule_manager_ids: set[str],
) -> tuple[float, list[str]]:
    if manager_id in rule_manager_ids:
        return 1.0, ["rule:selected"]

    matched_keywords = _matched_keywords(request.message, profile.get("keywords", []))
    if matched_keywords:
        return 0.8, [f"rule_keyword:{', '.join(matched_keywords[:3])}"]

    if analysis.goal and analysis.goal in profile.get("goals", []):
        return 0.5, [f"rule_goal:{analysis.goal}"]

    matched_constraints = [
        constraint
        for constraint in analysis.constraints
        if constraint in profile.get("constraints", [])
    ]
    if matched_constraints:
        return 0.5, [f"rule_constraint:{', '.join(matched_constraints)}"]

    return 0.0, []


def _profile_score(
    profile: ManagerRoutingProfile,
    request: OrchestrateRequest,
    analysis: StartupInputAnalysis,
) -> tuple[float, list[str]]:
    score = 0.0
    signals: list[str] = []

    matched_keywords = _matched_keywords(request.message, profile.get("keywords", []))
    if matched_keywords:
        score += min(len(matched_keywords) / 3, 1.0) * 0.35
        signals.append(f"profile_keyword:{', '.join(matched_keywords[:3])}")

    if analysis.business_type in profile.get("business_types", []):
        score += 0.20
        signals.append(f"business_type:{analysis.business_type}")

    if analysis.operation_type and analysis.operation_type in profile.get(
        "operation_types", []
    ):
        score += 0.15
        signals.append(f"operation_type:{analysis.operation_type}")

    if analysis.stage in profile.get("stages", []):
        score += 0.15
        signals.append(f"stage:{analysis.stage}")

    if analysis.goal and analysis.goal in profile.get("goals", []):
        score += 0.10
        signals.append(f"goal:{analysis.goal}")

    matched_constraints = [
        constraint
        for constraint in analysis.constraints
        if constraint in profile.get("constraints", [])
    ]
    if matched_constraints:
        score += 0.05
        signals.append(f"constraint:{', '.join(matched_constraints)}")

    return min(score, 1.0), signals


def _risk_score(
    manager_id: str,
    profile: ManagerRoutingProfile,
    request: OrchestrateRequest,
    analysis: StartupInputAnalysis,
    rule_manager_ids: set[str],
) -> tuple[float, list[str]]:
    if profile.get("risk_level") != "high":
        return 0.0, []

    matched_constraints = HIGH_RISK_CONSTRAINTS & set(analysis.constraints)
    if matched_constraints:
        return 1.0, [f"risk_constraint:{', '.join(sorted(matched_constraints))}"]

    matched_keywords = _matched_keywords(request.message, profile.get("keywords", []))
    if matched_keywords:
        return 0.8, [f"risk_keyword:{', '.join(matched_keywords[:3])}"]

    if manager_id in rule_manager_ids:
        return 0.7, ["risk_rule:selected"]

    if analysis.goal and analysis.goal in profile.get("goals", []):
        return 0.6, [f"risk_goal:{analysis.goal}"]

    return 0.0, []


def _status_for_score(
    profile: ManagerRoutingProfile, score: float, risk_score: float
) -> RoutingStatus:
    if profile.get("base_required") or profile.get("final_required"):
        return "auto_selected"
    if score >= AUTO_SELECT_THRESHOLD:
        return "auto_selected"
    if score >= CANDIDATE_THRESHOLD:
        return "candidate"
    if profile.get("candidate_when_risk_matched") and risk_score > 0:
        return "candidate"
    return "excluded"


def _build_result(
    manager_ids: list[str],
    source: ManagerSelectionSource,
    notes: list[str],
    scored: list[dict[str, Any]],
) -> ManagerSelectionResult:
    selected = _normalize_manager_ids(manager_ids)
    candidate_manager_ids = [
        manager_id
        for manager_id in _manager_ids_by_status(scored, "candidate")
        if manager_id not in selected
    ]
    excluded_manager_ids = [
        manager_id
        for manager_id in _manager_ids_by_status(scored, "excluded")
        if manager_id not in selected
    ]
    return ManagerSelectionResult(
        manager_ids=selected,
        source=source,
        notes=notes[:8],
        candidate_manager_ids=candidate_manager_ids,
        excluded_manager_ids=excluded_manager_ids,
        manager_scores=scored,
        routing={
            "auto_selected_manager_ids": selected,
            "candidate_manager_ids": candidate_manager_ids,
            "excluded_manager_ids": excluded_manager_ids,
            "thresholds": {
                "auto_select": AUTO_SELECT_THRESHOLD,
                "candidate": CANDIDATE_THRESHOLD,
            },
            "weights": SCORE_WEIGHTS,
        },
    )


def _manager_ids_by_status(
    scored: list[dict[str, Any]], status: RoutingStatus
) -> list[str]:
    return _normalize_manager_ids(
        [str(item["manager_id"]) for item in scored if item.get("status") == status]
    )


def _extract_json_object(content: str) -> dict[str, Any]:
    start = content.find("{")
    end = content.rfind("}")
    if start < 0 or end < start:
        raise ValueError("LLM response does not contain a JSON object")
    data = json.loads(content[start : end + 1])
    if not isinstance(data, dict):
        raise TypeError("LLM JSON response must be an object")
    return data


def _extract_llm_scores(data: dict[str, Any]) -> tuple[dict[str, float], list[str]]:
    scores: dict[str, float] = {}
    notes: list[str] = []

    raw_scores = data.get("manager_scores") or data.get("scores") or []
    if isinstance(raw_scores, list):
        for item in raw_scores:
            if not isinstance(item, dict):
                continue
            manager_id = item.get("manager_id") or item.get("id")
            if not isinstance(manager_id, str) or manager_id not in _MANAGER_IDS:
                continue
            scores[manager_id] = max(
                scores.get(manager_id, 0.0), _coerce_score(item.get("score"))
            )
            reason = item.get("reason")
            if isinstance(reason, str) and reason:
                notes.append(reason)

    for manager_id in _normalize_manager_ids(_extract_manager_ids(data)):
        scores.setdefault(manager_id, 0.9)

    return scores, notes[:8]


def _coerce_score(value: object) -> float:
    if isinstance(value, bool):
        return 0.0
    if isinstance(value, int | float):
        score = float(value)
    elif isinstance(value, str):
        try:
            score = float(value)
        except ValueError:
            return 0.0
    else:
        return 0.0
    if score > 1:
        score = score / 100
    return max(0.0, min(score, 1.0))


def _extract_manager_ids(data: dict[str, Any]) -> list[str]:
    raw_items = (
        data.get("manager_ids")
        or data.get("selected_manager_ids")
        or data.get("managers")
        or []
    )
    if isinstance(raw_items, str):
        raw_items = [raw_items]
    if not isinstance(raw_items, list):
        return []

    manager_ids: list[str] = []
    for item in raw_items:
        if isinstance(item, str):
            manager_ids.append(item)
            continue
        if isinstance(item, dict):
            value = item.get("manager_id") or item.get("id")
            if isinstance(value, str):
                manager_ids.append(value)
    return manager_ids


def _normalize_manager_ids(manager_ids: list[str]) -> list[str]:
    unique_ids: list[str] = []
    seen: set[str] = set()
    for manager_id in ["common_ops", *manager_ids, "quality_evidence"]:
        if manager_id not in _MANAGER_IDS or manager_id in seen:
            continue
        seen.add(manager_id)
        unique_ids.append(manager_id)

    if "quality_evidence" in unique_ids:
        unique_ids = [
            manager_id for manager_id in unique_ids if manager_id != "quality_evidence"
        ] + ["quality_evidence"]
    return unique_ids


def _extract_notes(data: dict[str, Any]) -> list[str]:
    raw_notes = data.get("notes") or data.get("reasons") or []
    if isinstance(raw_notes, str):
        return [raw_notes]
    if not isinstance(raw_notes, list):
        return []
    return [note for note in raw_notes if isinstance(note, str)][:5]


def _build_selection_notes(scored: list[dict[str, Any]]) -> list[str]:
    notes = []
    for item in scored:
        if item.get("status") != "auto_selected":
            continue
        signals = item.get("matched_signals") or []
        signal_text = f" ({'; '.join(signals[:2])})" if signals else ""
        notes.append(
            f"{item['manager_name']} 자동 선택: score={item['score']}{signal_text}"
        )
    return notes


def _humanize_manager_ids(notes: list[str]) -> list[str]:
    return [_humanize_manager_id_text(note) for note in notes if note][:8]


def _humanize_manager_id_text(text: str) -> str:
    humanized = text
    for manager_id, manager_name in _MANAGER_NAMES.items():
        humanized = humanized.replace(f"{manager_id} 매니저", manager_name)
        humanized = humanized.replace(manager_id, manager_name)
    return humanized


def _matched_keywords(message: str, keywords: list[str]) -> list[str]:
    lowered = message.lower()
    return [keyword for keyword in keywords if keyword and keyword.lower() in lowered]


def _resolve_provider_override(context: dict) -> str | None:
    raw = context.get("llm_provider")
    if isinstance(raw, str) and raw.strip():
        return raw.strip().lower()
    return None
