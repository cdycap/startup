from typing import Any

from agent_contract_assertions import assert_agent_contract_response
from app.agents.domain_managers.growth_risk import GrowthRiskManager
from app.schemas.agent_contract import AgentRunRequest, AgentRunResponse


def test_growth_agents_parse_string_booleans_without_false_positive_high_risk() -> None:
    manager = GrowthRiskManager()

    kpi_payload = _run_growth_agent(
        manager,
        "growth_risk_kpi_performance",
        {
            "strategic_goal": "재방문율 개선",
            "has_baseline_metrics": "네",
            "has_metric_owner": "예",
        },
        business_type="cafe",
    )
    assert kpi_payload["status"] == "completed"
    assert all(risk["level"] != "high" for risk in kpi_payload["risks"])

    scale_payload = _run_growth_agent(
        manager,
        "growth_risk_scale_crisis",
        {
            "growth_objective": "2호점 검토",
            "has_process_owner": "있음",
            "has_unit_economics": "사용",
        },
        business_type="cafe",
    )
    assert scale_payload["status"] == "completed"


def test_growth_agents_do_not_fail_on_invalid_numeric_inputs() -> None:
    manager = GrowthRiskManager()
    payload = _run_growth_agent(
        manager,
        "growth_risk_scale_crisis",
        {
            "growth_objective": "자동화 확장",
            "cash_runway_months": "모름",
            "revenue_drop_percent": "확인 전",
            "churn_rate_percent": "없음",
            "has_unit_economics": True,
        },
        business_type="saas",
    )

    assert payload["status"] == "completed"
    assert_agent_contract_response(payload)


def test_growth_agents_attach_internal_evidence_sources() -> None:
    manager = GrowthRiskManager()
    cases: list[tuple[str, dict[str, Any], str]] = [
        (
            "growth_risk_kpi_performance",
            {"strategic_goal": "유료 전환율 개선"},
            "docs/agent-registry.md",
        ),
        (
            "growth_risk_data_dashboard",
            {"data_sources": ["POS"], "tracking_tool": "스프레드시트"},
            "docs/team-common-brief.md",
        ),
        (
            "growth_risk_scale_crisis",
            {"growth_objective": "2호점 확장", "has_unit_economics": True},
            "playbooks/saas.md",
        ),
    ]

    for agent_id, inputs, source_fragment in cases:
        payload = _run_growth_agent(
            manager,
            agent_id,
            inputs,
            business_type="saas",
        )
        assert payload["evidence"]
        assert any(
            source_fragment in evidence["source_url"]
            for evidence in payload["evidence"]
        )
        assert _all_finding_evidence_ids_resolve(payload)


def _run_growth_agent(
    manager: GrowthRiskManager,
    agent_id: str,
    inputs: dict[str, Any],
    business_type: str | None = None,
) -> dict[str, Any]:
    response = manager.run(
        AgentRunRequest(
            request_id=f"req_{agent_id}_operational",
            manager_id="growth_risk",
            agent_id=agent_id,
            business_type=business_type,
            inputs=inputs,
        )
    )
    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    return payload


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
