from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from typing import Any

from app.agents.input_analyzer import analyze_input
from app.agents.manager_dependency_graph import (
    MANAGER_DEPENDENCIES,
    expand_with_upstream_dependencies,
    get_upstream_managers,
)
from app.agents.manager_selector import ManagerSelectionResult, select_managers
from app.agents.registry import DOMAIN_MANAGERS
from app.agents.runner import (
    get_agent_implementation_status,
    get_manager_implementation_status,
    plan_manager_subagents,
)
from app.schemas.agent_contract import OrchestrateRequest
from app.schemas.orchestration import StartupInputAnalysis


_MANAGER_NAMES = {manager["id"]: manager["name"] for manager in DOMAIN_MANAGERS}

_MANAGER_REASONS = {
    "common_ops": "창업 단계와 기본 정보를 정리하고 이후 도메인 호출 기준을 맞춥니다.",
    "market_validation": "고객 문제, 수요, 검증 가설을 먼저 확인해야 합니다.",
    "trade_area_location": "오프라인 매장은 상권, 입지, 유동인구가 초기 성패에 직접 영향을 줍니다.",
    "legal_compliance": "식음료 매장이나 온라인 서비스는 신고, 인허가, 계약, 정책 확인이 필요합니다.",
    "funding_investment": "정책자금이나 투자 필요성이 있는 경우 자금 조달 가능성을 확인합니다.",
    "finance_tax": "초기비용, 손익분기점, 현금흐름을 검증해야 합니다.",
    "people_labor": "채용이나 노무 이슈가 있는 경우 인력 운영 리스크를 확인합니다.",
    "marketing_gtm": "초기 고객 확보와 출시 채널을 검토해야 합니다.",
    "operations_it": "매장 운영, 주문, 재고, CS, IT 도구 흐름을 준비해야 합니다.",
    "growth_risk": "확장이나 위기관리 조건이 있는 경우 성장 리스크를 점검합니다.",
    "document_report": "검증 결과를 사업계획서나 보고서 산출물로 정리할 수 있습니다.",
    "quality_evidence": "결론에 포함된 출처, 최신성, 리스크를 최종 점검합니다.",
}

_MAX_MANAGER_PLAN_WORKERS = 8


def build_orchestration_plan(request: OrchestrateRequest) -> dict[str, Any]:
    analysis = analyze_input(request)
    return build_orchestration_plan_from_analysis(request, analysis)


def build_orchestration_plan_from_analysis(
    request: OrchestrateRequest, analysis: StartupInputAnalysis
) -> dict[str, Any]:
    required_missing_fields = _get_missing_required_fields(analysis)
    if required_missing_fields:
        return _build_required_input_plan(request, analysis, required_missing_fields)

    context = {
        **request.context,
        **analysis.model_dump(),
        "input_analysis": analysis.model_dump(),
    }
    rule_selected_managers = _select_managers_by_rules(analysis)
    manager_selection = select_managers(request, analysis, rule_selected_managers)
    manager_selection = _apply_manager_overrides_and_expansion(
        manager_selection, request.manager_id_overrides
    )
    selected_managers = manager_selection.manager_ids
    manager_plans = _build_manager_plans(selected_managers, request, context)
    tasks = [
        {
            "manager_id": manager_plan["manager_id"],
            "agent_id": subagent["agent_id"],
            "objective": subagent["objective"],
        }
        for manager_plan in manager_plans
        for subagent in manager_plan["selected_subagents"]
    ]
    return {
        "plan_id": "plan_stub",
        "project_id": request.project_id,
        "business_type": analysis.business_type,
        "stage": analysis.stage,
        "region": analysis.region,
        "budget": analysis.budget,
        "operation_type": analysis.operation_type,
        "goal": analysis.goal,
        "input_analysis": analysis.model_dump(),
        "active_playbooks": []
        if analysis.business_type == "general"
        else [analysis.business_type],
        "selected_managers": [
            _MANAGER_NAMES[manager_id] for manager_id in selected_managers
        ],
        "selected_manager_ids": selected_managers,
        "manager_selection_source": manager_selection.source,
        "manager_selection_notes": manager_selection.notes,
        "rule_selected_manager_ids": rule_selected_managers,
        "candidate_manager_ids": manager_selection.candidate_manager_ids,
        "excluded_manager_ids": manager_selection.excluded_manager_ids,
        "auto_included_manager_ids": manager_selection.auto_included_manager_ids,
        "inclusion_reasons": manager_selection.inclusion_reasons,
        "user_selected_manager_ids": manager_selection.user_selected_manager_ids,
        "manager_scores": manager_selection.manager_scores,
        "manager_routing": manager_selection.routing,
        "manager_plans": manager_plans,
        "tasks": tasks,
    }


def _apply_manager_overrides_and_expansion(
    manager_selection: ManagerSelectionResult,
    manager_id_overrides: list[str] | None,
) -> ManagerSelectionResult:
    """사용자 override가 있으면 그대로 사용하고, 없으면 upstream을 자동 확장."""
    valid_manager_ids = {
        str(profile["manager_id"]) for profile in manager_selection.manager_scores
    }

    if manager_id_overrides is not None:
        respected_overrides = _dedupe(
            [
                manager_id
                for manager_id in manager_id_overrides
                if manager_id in valid_manager_ids
            ]
        )
        unmet_upstreams = _find_unmet_upstreams(respected_overrides)
        notes = list(manager_selection.notes)
        if unmet_upstreams:
            for downstream, missing in unmet_upstreams.items():
                notes.append(
                    f"[handoff] {downstream}의 upstream 미선택: {', '.join(missing)} "
                    "(이 매니저는 이전 매니저 결과 없이 실행됩니다)"
                )
        selected_set = set(respected_overrides)
        candidate_manager_ids = [
            manager_id
            for manager_id in manager_selection.candidate_manager_ids
            if manager_id not in selected_set
        ]
        excluded_manager_ids = [
            manager_id
            for manager_id in manager_selection.excluded_manager_ids
            if manager_id not in selected_set
        ]
        return replace(
            manager_selection,
            manager_ids=respected_overrides,
            notes=notes[:8],
            candidate_manager_ids=candidate_manager_ids,
            excluded_manager_ids=excluded_manager_ids,
            auto_included_manager_ids=[],
            inclusion_reasons={},
            user_selected_manager_ids=respected_overrides,
            routing={
                **manager_selection.routing,
                "auto_selected_manager_ids": respected_overrides,
                "candidate_manager_ids": candidate_manager_ids,
                "excluded_manager_ids": excluded_manager_ids,
                "user_overridden": True,
                "unmet_upstream_managers": unmet_upstreams,
            },
        )

    base_selected_set = set(manager_selection.manager_ids)
    expanded_ids, inclusion_reasons = expand_with_upstream_dependencies(
        manager_selection.manager_ids
    )
    auto_included = [
        manager_id
        for manager_id in expanded_ids
        if manager_id not in base_selected_set
    ]
    expanded_set = set(expanded_ids)
    candidate_manager_ids = [
        manager_id
        for manager_id in manager_selection.candidate_manager_ids
        if manager_id not in expanded_set
    ]
    excluded_manager_ids = [
        manager_id
        for manager_id in manager_selection.excluded_manager_ids
        if manager_id not in expanded_set
    ]
    notes = list(manager_selection.notes)
    if auto_included:
        for upstream in auto_included:
            downstream_list = inclusion_reasons.get(upstream, [])
            notes.append(
                f"[handoff] {upstream} 자동 추가: "
                f"{', '.join(downstream_list)}이(가) 의존"
            )
    return replace(
        manager_selection,
        manager_ids=expanded_ids,
        notes=notes[:8],
        candidate_manager_ids=candidate_manager_ids,
        excluded_manager_ids=excluded_manager_ids,
        auto_included_manager_ids=auto_included,
        inclusion_reasons=inclusion_reasons,
        user_selected_manager_ids=list(manager_selection.manager_ids),
        routing={
            **manager_selection.routing,
            "auto_selected_manager_ids": expanded_ids,
            "candidate_manager_ids": candidate_manager_ids,
            "excluded_manager_ids": excluded_manager_ids,
            "auto_included_manager_ids": auto_included,
            "inclusion_reasons": inclusion_reasons,
            "user_overridden": False,
        },
    )


def _find_unmet_upstreams(selected_manager_ids: list[str]) -> dict[str, list[str]]:
    selected_set = set(selected_manager_ids)
    unmet: dict[str, list[str]] = {}
    for manager_id in selected_manager_ids:
        upstreams = get_upstream_managers(manager_id)
        missing = [upstream for upstream in upstreams if upstream not in selected_set]
        if missing:
            unmet[manager_id] = missing
    return unmet


def _get_missing_required_fields(analysis: StartupInputAnalysis) -> list[str]:
    required_fields = {"business_type", "region"}
    return [
        field_name
        for field_name in ["business_type", "region"]
        if field_name in required_fields and field_name in analysis.missing_fields
    ]


def _build_required_input_plan(
    request: OrchestrateRequest,
    analysis: StartupInputAnalysis,
    missing_fields: list[str],
) -> dict[str, Any]:
    required_input_message = _build_required_input_message(missing_fields)
    return {
        "plan_id": "needs_required_input",
        "project_id": request.project_id,
        "business_type": analysis.business_type,
        "stage": analysis.stage,
        "region": analysis.region,
        "budget": analysis.budget,
        "operation_type": analysis.operation_type,
        "goal": analysis.goal,
        "input_analysis": analysis.model_dump(),
        "active_playbooks": [],
        "selected_managers": [],
        "selected_manager_ids": [],
        "manager_selection_source": "required_input",
        "manager_selection_notes": [required_input_message],
        "rule_selected_manager_ids": [],
        "candidate_manager_ids": [],
        "excluded_manager_ids": [],
        "auto_included_manager_ids": [],
        "inclusion_reasons": {},
        "user_selected_manager_ids": [],
        "manager_scores": {},
        "manager_routing": {},
        "manager_plans": [],
        "tasks": [],
        "requires_input": True,
        "missing_required_fields": missing_fields,
        "required_input_message": required_input_message,
    }


def _build_required_input_message(missing_fields: list[str]) -> str:
    if missing_fields == ["business_type"]:
        return "창업 종목을 구체적으로 알려주세요. 예: 카페, 온라인 쇼핑몰, SaaS 앱, 학원, 뷰티샵"
    if missing_fields == ["region"]:
        return "창업 예정 지역을 구체적으로 알려주세요. 예: 서울 마포구, 부산 해운대구, 경기 성남시"
    return (
        "정확한 창업 상담을 위해 창업 종목과 지역을 먼저 알려주세요. "
        "예: 서울 마포구에서 테이크아웃 카페를 준비 중입니다."
    )


def _select_managers_by_rules(analysis: StartupInputAnalysis) -> list[str]:
    selected = ["common_ops", "market_validation"]
    if analysis.business_type in {
        "cafe",
        "academy",
        "beauty",
        "restaurant",
        "fitness",
    } or analysis.operation_type in {"offline_store", "takeout"}:
        selected.extend(
            ["trade_area_location", "legal_compliance", "finance_tax", "operations_it"]
        )
    if (
        analysis.business_type in {"ecommerce", "saas"}
        or analysis.operation_type == "online"
    ):
        selected.extend(["legal_compliance", "marketing_gtm", "document_report"])
    if analysis.stage == "growth":
        selected.append("growth_risk")
    if "hiring" in analysis.constraints:
        selected.append("people_labor")
    if "funding_needed" in analysis.constraints:
        selected.append("funding_investment")
    if analysis.goal in {"finance_check", "location_check"}:
        selected.append(
            "finance_tax" if analysis.goal == "finance_check" else "trade_area_location"
        )
    selected.append("quality_evidence")
    return _dedupe(selected)


def _build_manager_plan(
    manager_id: str, request: OrchestrateRequest, context: dict[str, Any]
) -> dict[str, Any]:
    manager_status = get_manager_implementation_status(manager_id)
    planned_subagents = plan_manager_subagents(manager_id, request, context)
    selected_subagents = [
        {
            **subagent,
            "manager_id": manager_id,
            "implementation_status": get_agent_implementation_status(
                manager_id, subagent["agent_id"]
            ),
        }
        for subagent in planned_subagents
    ]
    return {
        "manager_id": manager_id,
        "manager_name": _MANAGER_NAMES[manager_id],
        "reason": _MANAGER_REASONS[manager_id],
        "implementation_status": manager_status,
        "selected_subagents": selected_subagents,
    }


def _build_manager_plans(
    manager_ids: list[str], request: OrchestrateRequest, context: dict[str, Any]
) -> list[dict[str, Any]]:
    if not manager_ids:
        return []

    worker_count = min(len(manager_ids), _MAX_MANAGER_PLAN_WORKERS)

    def build(manager_id: str) -> dict[str, Any]:
        return _build_manager_plan(manager_id, request, dict(context))

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        return list(executor.map(build, manager_ids))


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    unique_items = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        unique_items.append(item)
    return unique_items
