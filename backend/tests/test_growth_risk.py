from typing import Any

from agent_contract_assertions import assert_agent_contract_response
from app.agents.domain_managers.growth_risk import GrowthRiskManager
from app.schemas.agent_contract import AgentRunRequest, AgentRunResponse


def test_kpi_performance_returns_contract_response() -> None:
    manager = GrowthRiskManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_growth_kpi_001",
            project_id="project_growth_001",
            business_type="saas",
            stage="growth",
            manager_id="growth_risk",
            agent_id="growth_risk_kpi_performance",
            inputs={
                "strategic_goal": "유료 전환율 개선",
                "north_star_metric": "주간 활성 유료 계정",
                "target_period": "월간",
                "has_baseline_metrics": True,
                "has_metric_owner": True,
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert payload["agent"] == "KPI·성과관리 에이전트"
    assert "KPI" in payload["summary"]
    assert payload["evidence"]
    assert _all_finding_evidence_ids_resolve(payload)


def test_kpi_performance_requires_growth_goal() -> None:
    manager = GrowthRiskManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_growth_kpi_missing",
            manager_id="growth_risk",
            agent_id="growth_risk_kpi_performance",
            inputs={},
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"
    assert "성장 목표" in payload["summary"]


def test_data_dashboard_returns_contract_response() -> None:
    manager = GrowthRiskManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_growth_dashboard_001",
            business_type="ecommerce",
            manager_id="growth_risk",
            agent_id="growth_risk_data_dashboard",
            inputs={
                "data_sources": ["GA4", "결제 데이터", "CRM"],
                "tracking_tool": "GA4",
                "dashboard_owner": "growth lead",
                "has_customer_events": True,
                "has_revenue_data": True,
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert payload["agent"] == "데이터스택·대시보드 에이전트"
    assert any("대시보드" in finding["title"] for finding in payload["findings"])
    assert any(risk["type"] == "data" for risk in payload["risks"])
    assert _all_finding_evidence_ids_resolve(payload)


def test_data_dashboard_requires_data_context() -> None:
    manager = GrowthRiskManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_growth_dashboard_missing",
            manager_id="growth_risk",
            agent_id="growth_risk_data_dashboard",
            inputs={},
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"
    assert "데이터" in payload["summary"]


def test_scale_crisis_returns_expert_review_for_high_risk_inputs() -> None:
    manager = GrowthRiskManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_growth_scale_high_risk",
            business_type="saas",
            manager_id="growth_risk",
            agent_id="growth_risk_scale_crisis",
            inputs={
                "growth_objective": "글로벌 확장",
                "expansion_target": "일본 시장",
                "crisis_signal": "매출 감소와 이탈 증가",
                "cash_runway_months": 2,
                "revenue_drop_percent": 25,
                "churn_rate_percent": 12,
                "has_process_owner": False,
                "has_unit_economics": False,
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_expert_review"
    assert payload["agent"] == "성장확장·위기관리 에이전트"
    assert any(risk["level"] == "high" for risk in payload["risks"])
    assert any(action["owner"] == "expert" for action in payload["next_actions"])
    assert any(
        evidence["id"] == "ev_growth_expert_review" for evidence in payload["evidence"]
    )
    assert _all_finding_evidence_ids_resolve(payload)


def test_scale_crisis_returns_completed_for_controlled_expansion() -> None:
    manager = GrowthRiskManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_growth_scale_completed",
            business_type="cafe",
            manager_id="growth_risk",
            agent_id="growth_risk_scale_crisis",
            inputs={
                "growth_objective": "2호점 확장",
                "expansion_target": "인근 상권 파일럿",
                "cash_runway_months": 8,
                "revenue_drop_percent": 0,
                "churn_rate_percent": 3,
                "has_process_owner": True,
                "has_unit_economics": True,
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert _all_finding_evidence_ids_resolve(payload)


def test_scale_crisis_requires_growth_or_crisis_context() -> None:
    manager = GrowthRiskManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_growth_scale_missing",
            manager_id="growth_risk",
            agent_id="growth_risk_scale_crisis",
            inputs={},
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"
    assert "확장" in payload["summary"]


def test_all_growth_subagents_return_contract_response() -> None:
    cases: list[tuple[str, str | None, dict[str, Any]]] = [
        (
            "growth_risk_kpi_performance",
            "saas",
            {"strategic_goal": "월 반복매출 증가"},
        ),
        (
            "growth_risk_data_dashboard",
            "cafe",
            {"data_sources": "POS, 예약, 리뷰", "tracking_tool": "스프레드시트"},
        ),
        (
            "growth_risk_scale_crisis",
            "ecommerce",
            {"growth_objective": "물류 자동화"},
        ),
    ]
    manager = GrowthRiskManager()

    for agent_id, business_type, inputs in cases:
        response = manager.run(
            AgentRunRequest(
                request_id=f"req_{agent_id}",
                manager_id="growth_risk",
                agent_id=agent_id,
                business_type=business_type,
                inputs=inputs,
            )
        )

        assert_agent_contract_response(_dump_response(response))


def test_manager_marks_all_growth_subagents_as_implemented() -> None:
    assert GrowthRiskManager.implemented_agent_ids == {
        "growth_risk_kpi_performance",
        "growth_risk_data_dashboard",
        "growth_risk_scale_crisis",
    }


def _dump_response(response: AgentRunResponse) -> dict[str, Any]:
    if hasattr(response, "model_dump"):
        return response.model_dump()
    return response.dict()


def _all_finding_evidence_ids_resolve(payload: dict[str, Any]) -> bool:
    evidence_ids = {evidence["id"] for evidence in payload["evidence"]}
    return all(
        evidence_id in evidence_ids
        for finding in payload["findings"]
        for evidence_id in finding["evidence_ids"]
    )
