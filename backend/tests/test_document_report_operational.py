from typing import Any

from agent_contract_assertions import assert_agent_contract_response
from app.agents.domain_managers.document_report import DocumentReportManager
from app.schemas.agent_contract import AgentRunRequest, AgentRunResponse


def test_document_report_agents_parse_string_lists() -> None:
    manager = DocumentReportManager()
    payload = _run_document_agent(
        manager,
        "document_report_business_plan_application",
        {
            "business_name": "재고AI",
            "problem": "재고 예측 문제",
            "required_sections": "문제정의, 해결방안, 예산계획",
        },
        business_type="saas",
    )

    assert payload["status"] == "completed"
    assert any("문제정의" in finding["detail"] for finding in payload["findings"])


def test_document_report_final_report_uses_string_high_risk_domains() -> None:
    manager = DocumentReportManager()
    payload = _run_document_agent(
        manager,
        "document_report_final_onepager_qa",
        {
            "session_summary": "지원사업 제출 전 점검",
            "key_findings": "시장검증 필요, 예산 보강",
            "next_actions": "사업계획서 보완, 법무 확인",
            "high_risk_domains": "legal, finance",
        },
        business_type="saas",
    )

    assert payload["status"] == "needs_expert_review"
    assert any(action["owner"] == "expert" for action in payload["next_actions"])


def test_document_report_agents_attach_internal_evidence_sources() -> None:
    manager = DocumentReportManager()
    cases: list[tuple[str, dict[str, Any], str]] = [
        (
            "document_report_business_plan_application",
            {"business_name": "재고AI", "problem": "재고 관리 문제"},
            "docs/agent-registry.md",
        ),
        (
            "document_report_ir_pitch_deck",
            {"business_name": "재고AI", "solution": "AI 발주 추천"},
            "playbooks/saas.md",
        ),
        (
            "document_report_final_onepager_qa",
            {"session_summary": "상담 결과 요약"},
            "docs/team-common-brief.md",
        ),
    ]

    for agent_id, inputs, source_fragment in cases:
        payload = _run_document_agent(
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


def _run_document_agent(
    manager: DocumentReportManager,
    agent_id: str,
    inputs: dict[str, Any],
    business_type: str | None = None,
) -> dict[str, Any]:
    response = manager.run(
        AgentRunRequest(
            request_id=f"req_{agent_id}_operational",
            manager_id="document_report",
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
