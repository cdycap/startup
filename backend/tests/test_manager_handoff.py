"""매니저 의존성 그래프와 wave 실행 정책 단위 테스트.

LLM 호출이 필요 없도록 모듈 단위로만 검증한다.
"""

from __future__ import annotations

import pytest

from app.agents.manager_dependency_graph import (
    MANAGER_DEPENDENCIES,
    ManagerDependencyError,
    compute_manager_waves,
    expand_with_upstream_dependencies,
    get_upstream_managers,
)
from app.agents.orchestration_engine import (
    _build_agent_inputs,
    _build_handoff_context,
)
from app.schemas.agent_contract import (
    AgentConfidence,
    AgentFinding,
    AgentHandoff,
    AgentRunResponse,
)
from app.schemas.orchestration import (
    OrchestrationRunRequest,
    OrchestrationRunStep,
    StartupInputAnalysis,
)


# ---------------------------------------------------------------------------
# manager_dependency_graph
# ---------------------------------------------------------------------------


def test_default_dependency_graph_is_empty() -> None:
    assert MANAGER_DEPENDENCIES == {}, (
        "기본 의존성 그래프는 비어 있어야 한다 (현재 동작과 동일성 보장)."
    )


def test_compute_waves_with_no_dependencies_groups_all_into_one_wave() -> None:
    selected = ["common_ops", "market_validation", "trade_area_location"]
    waves = compute_manager_waves(selected)
    assert waves == [selected]


def test_compute_waves_respects_explicit_dependencies() -> None:
    deps = {
        "trade_area_location": ["market_validation"],
        "finance_tax": ["trade_area_location"],
    }
    selected = [
        "common_ops",
        "market_validation",
        "trade_area_location",
        "finance_tax",
    ]
    waves = compute_manager_waves(selected, dependencies=deps)
    assert waves == [
        ["common_ops", "market_validation"],
        ["trade_area_location"],
        ["finance_tax"],
    ]


def test_compute_waves_ignores_unselected_upstream() -> None:
    deps = {"trade_area_location": ["market_validation"]}
    selected = ["common_ops", "trade_area_location"]
    waves = compute_manager_waves(selected, dependencies=deps)
    assert waves == [selected], (
        "선택되지 않은 매니저에 대한 의존성은 wave 분리에 영향을 주면 안 된다."
    )


def test_compute_waves_returns_empty_list_for_empty_input() -> None:
    assert compute_manager_waves([]) == []


def test_get_upstream_managers_with_default_graph_returns_empty() -> None:
    assert get_upstream_managers("trade_area_location") == []


def test_cycle_detection_raises() -> None:
    deps = {
        "market_validation": ["trade_area_location"],
        "trade_area_location": ["market_validation"],
    }
    with pytest.raises(ManagerDependencyError):
        compute_manager_waves(
            ["market_validation", "trade_area_location"], dependencies=deps
        )


# ---------------------------------------------------------------------------
# expand_with_upstream_dependencies
# ---------------------------------------------------------------------------


def test_expand_returns_input_when_no_dependencies() -> None:
    selected = ["common_ops", "market_validation"]
    expanded, reasons = expand_with_upstream_dependencies(selected)
    assert expanded == selected
    assert reasons == {}


def test_expand_pulls_in_direct_upstream() -> None:
    deps = {"trade_area_location": ["market_validation"]}
    expanded, reasons = expand_with_upstream_dependencies(
        ["trade_area_location"], dependencies=deps
    )
    assert expanded == ["trade_area_location", "market_validation"]
    assert reasons == {"market_validation": ["trade_area_location"]}


def test_expand_pulls_in_transitive_upstream() -> None:
    deps = {
        "finance_tax": ["trade_area_location"],
        "trade_area_location": ["market_validation"],
    }
    expanded, reasons = expand_with_upstream_dependencies(
        ["finance_tax"], dependencies=deps
    )
    assert "trade_area_location" in expanded
    assert "market_validation" in expanded
    assert reasons["trade_area_location"] == ["finance_tax"]
    assert reasons["market_validation"] == ["trade_area_location"]


def test_expand_does_not_duplicate_already_selected() -> None:
    deps = {"trade_area_location": ["market_validation"]}
    expanded, reasons = expand_with_upstream_dependencies(
        ["market_validation", "trade_area_location"], dependencies=deps
    )
    assert expanded == ["market_validation", "trade_area_location"]
    assert reasons == {}


def test_expand_records_multiple_downstream_for_shared_upstream() -> None:
    deps = {
        "trade_area_location": ["market_validation"],
        "marketing_gtm": ["market_validation"],
    }
    expanded, reasons = expand_with_upstream_dependencies(
        ["trade_area_location", "marketing_gtm"], dependencies=deps
    )
    assert "market_validation" in expanded
    assert reasons["market_validation"] == ["trade_area_location", "marketing_gtm"]


def test_expand_skips_unknown_upstream_ids() -> None:
    deps = {"trade_area_location": ["nonexistent_manager"]}
    expanded, reasons = expand_with_upstream_dependencies(
        ["trade_area_location"], dependencies=deps
    )
    assert expanded == ["trade_area_location"]
    assert reasons == {}


# ---------------------------------------------------------------------------
# _build_handoff_context / _build_agent_inputs
# ---------------------------------------------------------------------------


def _make_completed_step(
    manager_id: str,
    agent_id: str,
    summary: str,
    next_manager: str = "",
    next_agent: str = "",
) -> OrchestrationRunStep:
    response = AgentRunResponse(
        request_id=f"req_{agent_id}",
        agent=agent_id,
        status="completed",
        summary=summary,
        findings=[
            AgentFinding(
                title="핵심 발견",
                detail="단위 테스트용 발견 항목",
                impact="medium",
            )
        ],
        confidence=AgentConfidence(score=0.8, reason="테스트 데이터"),
        handoff=AgentHandoff(
            suggested_next_manager=next_manager,
            suggested_next_agent=next_agent,
            reason="테스트 핸드오프" if next_manager or next_agent else "",
        ),
    )
    return OrchestrationRunStep(
        order=1,
        manager_id=manager_id,
        agent_id=agent_id,
        objective="테스트 목적",
        reason="테스트 사유",
        implementation_status="implemented",
        execution_status="completed",
        result=response,
    )


def test_build_handoff_context_returns_empty_when_no_upstream() -> None:
    context = _build_handoff_context("market_validation", {})
    assert context == {
        "previous_manager_results": {},
        "upstream_handoffs": [],
    }


def test_build_handoff_context_collects_upstream_results(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.agents.orchestration_engine.get_upstream_managers",
        lambda manager_id: ["market_validation"]
        if manager_id == "trade_area_location"
        else [],
    )

    upstream_step = _make_completed_step(
        manager_id="market_validation",
        agent_id="market_validation_problem_discovery",
        summary="고객 문제 가설을 정리했습니다.",
        next_manager="trade_area_location",
        next_agent="trade_area_demand_check",
    )
    context = _build_handoff_context(
        "trade_area_location",
        {"market_validation": [upstream_step]},
    )

    previous = context["previous_manager_results"]
    assert "market_validation" in previous
    assert previous["market_validation"][0]["agent_id"] == (
        "market_validation_problem_discovery"
    )
    assert previous["market_validation"][0]["summary"] == (
        "고객 문제 가설을 정리했습니다."
    )

    handoffs = context["upstream_handoffs"]
    assert len(handoffs) == 1
    assert handoffs[0]["from_manager_id"] == "market_validation"
    assert handoffs[0]["suggested_next_manager"] == "trade_area_location"


def test_build_agent_inputs_omits_handoff_keys_when_no_upstream() -> None:
    request = OrchestrationRunRequest(
        project_id="proj_001", message="테스트 메시지", context={}
    )
    analysis = StartupInputAnalysis(business_type="cafe", region="서울 마포구")
    step = OrchestrationRunStep(
        order=1,
        manager_id="common_ops",
        agent_id="common_ops_onboarding",
        objective="기본 정보 정리",
        reason="첫 매니저",
        implementation_status="implemented",
        execution_status="planned",
    )

    inputs = _build_agent_inputs(request, analysis, step, completed_results={})

    assert "previous_manager_results" not in inputs
    assert "upstream_handoffs" not in inputs


# ---------------------------------------------------------------------------
# orchestrator._apply_manager_overrides_and_expansion
# ---------------------------------------------------------------------------


def _make_baseline_selection(
    manager_ids: list[str],
    candidate_ids: list[str] | None = None,
    excluded_ids: list[str] | None = None,
):
    from app.agents.manager_selector import ManagerSelectionResult

    candidate_ids = candidate_ids or []
    excluded_ids = excluded_ids or []
    score_entries = [
        {"manager_id": manager_id, "status": "auto_selected"}
        for manager_id in manager_ids
    ] + [
        {"manager_id": manager_id, "status": "candidate"}
        for manager_id in candidate_ids
    ] + [
        {"manager_id": manager_id, "status": "excluded"}
        for manager_id in excluded_ids
    ]
    return ManagerSelectionResult(
        manager_ids=list(manager_ids),
        source="rules",
        notes=[],
        candidate_manager_ids=list(candidate_ids),
        excluded_manager_ids=list(excluded_ids),
        manager_scores=score_entries,
        routing={
            "auto_selected_manager_ids": list(manager_ids),
            "candidate_manager_ids": list(candidate_ids),
            "excluded_manager_ids": list(excluded_ids),
        },
    )


def test_apply_overrides_replaces_selection(monkeypatch) -> None:
    from app.agents import orchestrator

    monkeypatch.setattr(
        orchestrator,
        "get_upstream_managers",
        lambda manager_id: [],
    )
    base = _make_baseline_selection(
        manager_ids=["common_ops", "market_validation", "quality_evidence"],
        candidate_ids=["marketing_gtm"],
        excluded_ids=["legal_compliance"],
    )

    result = orchestrator._apply_manager_overrides_and_expansion(
        base, ["common_ops", "marketing_gtm", "quality_evidence"]
    )

    assert result.manager_ids == [
        "common_ops",
        "marketing_gtm",
        "quality_evidence",
    ]
    assert result.user_selected_manager_ids == result.manager_ids
    assert result.routing["user_overridden"] is True
    assert "marketing_gtm" not in result.candidate_manager_ids


def test_apply_overrides_warns_about_unmet_upstream(monkeypatch) -> None:
    from app.agents import orchestrator

    monkeypatch.setattr(
        orchestrator,
        "get_upstream_managers",
        lambda manager_id: ["market_validation"]
        if manager_id == "trade_area_location"
        else [],
    )
    base = _make_baseline_selection(
        manager_ids=["common_ops", "market_validation", "quality_evidence"],
        candidate_ids=["trade_area_location"],
    )

    result = orchestrator._apply_manager_overrides_and_expansion(
        base, ["common_ops", "trade_area_location", "quality_evidence"]
    )

    assert "market_validation" not in result.manager_ids
    assert any("upstream 미선택" in note for note in result.notes)
    unmet = result.routing["unmet_upstream_managers"]
    assert unmet == {"trade_area_location": ["market_validation"]}


def test_apply_no_overrides_auto_includes_upstream(monkeypatch) -> None:
    from app.agents import orchestrator

    def fake_expand(manager_ids):
        if "trade_area_location" in manager_ids and "market_validation" not in manager_ids:
            return (
                [*manager_ids, "market_validation"],
                {"market_validation": ["trade_area_location"]},
            )
        return list(manager_ids), {}

    monkeypatch.setattr(
        orchestrator, "expand_with_upstream_dependencies", fake_expand
    )
    base = _make_baseline_selection(
        manager_ids=["common_ops", "trade_area_location", "quality_evidence"],
        candidate_ids=["market_validation"],
    )

    result = orchestrator._apply_manager_overrides_and_expansion(base, None)

    assert "market_validation" in result.manager_ids
    assert "market_validation" in result.auto_included_manager_ids
    assert result.inclusion_reasons.get("market_validation") == [
        "trade_area_location"
    ]
    assert "market_validation" not in result.candidate_manager_ids
    assert result.routing["user_overridden"] is False


def test_apply_no_overrides_with_empty_graph_keeps_selection(monkeypatch) -> None:
    """기본 빈 의존성 그래프에서는 입력 그대로 유지되어야 한다."""
    from app.agents import orchestrator

    base = _make_baseline_selection(
        manager_ids=["common_ops", "market_validation", "quality_evidence"],
        candidate_ids=["marketing_gtm"],
    )

    result = orchestrator._apply_manager_overrides_and_expansion(base, None)

    assert result.manager_ids == [
        "common_ops",
        "market_validation",
        "quality_evidence",
    ]
    assert result.auto_included_manager_ids == []
    assert result.user_selected_manager_ids == result.manager_ids


def test_build_agent_inputs_injects_upstream_when_dependency_exists(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "app.agents.orchestration_engine.get_upstream_managers",
        lambda manager_id: ["market_validation"]
        if manager_id == "trade_area_location"
        else [],
    )

    request = OrchestrationRunRequest(
        project_id="proj_001", message="테스트 메시지", context={}
    )
    analysis = StartupInputAnalysis(business_type="cafe", region="서울 마포구")
    step = OrchestrationRunStep(
        order=2,
        manager_id="trade_area_location",
        agent_id="trade_area_demand_check",
        objective="상권 분석",
        reason="문제 가설 후 상권 검토",
        implementation_status="implemented",
        execution_status="planned",
    )
    upstream_step = _make_completed_step(
        manager_id="market_validation",
        agent_id="market_validation_problem_discovery",
        summary="고객 문제 가설 정리",
        next_manager="trade_area_location",
    )

    inputs = _build_agent_inputs(
        request,
        analysis,
        step,
        completed_results={"market_validation": [upstream_step]},
    )

    assert "previous_manager_results" in inputs
    assert "market_validation" in inputs["previous_manager_results"]
    assert len(inputs["upstream_handoffs"]) == 1
