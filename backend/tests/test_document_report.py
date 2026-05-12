from typing import Any

from agent_contract_assertions import assert_agent_contract_response
from app.agents.domain_managers.document_report import DocumentReportManager
from app.schemas.agent_contract import AgentRunRequest, AgentRunResponse


def test_business_plan_application_returns_contract_response() -> None:
    manager = DocumentReportManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_document_business_plan_001",
            business_type="saas",
            manager_id="document_report",
            agent_id="document_report_business_plan_application",
            inputs={
                "business_name": "재고AI",
                "problem": "소상공인이 재고 과부족을 예측하기 어렵다",
                "solution": "판매 데이터를 기반으로 발주량을 추천하는 SaaS",
                "target_customer": "소규모 카페",
                "revenue_model": "월 구독",
                "grant_name": "초기창업패키지",
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert payload["agent"] == "사업계획서·지원사업 신청서 에이전트"
    assert payload["evidence"]
    assert _all_finding_evidence_ids_resolve(payload)


def test_business_plan_application_requires_basic_inputs() -> None:
    manager = DocumentReportManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_document_business_plan_missing",
            manager_id="document_report",
            agent_id="document_report_business_plan_application",
            inputs={},
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"
    assert "사업계획서" in payload["summary"]


def test_ir_pitch_deck_returns_contract_response() -> None:
    manager = DocumentReportManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_document_ir_001",
            business_type="saas",
            manager_id="document_report",
            agent_id="document_report_ir_pitch_deck",
            inputs={
                "business_name": "재고AI",
                "problem": "재고 예측 실패로 폐기와 품절이 반복된다",
                "solution": "POS 데이터를 기반으로 발주량을 추천한다",
                "target_customer": "카페와 소형 식음료 매장",
                "traction": "파일럿 5곳",
                "investment_ask": "3억 원",
                "use_of_funds": "제품 고도화와 세일즈",
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert payload["agent"] == "IR Deck·Pitch 자료 에이전트"
    assert any("슬라이드" in finding["title"] for finding in payload["findings"])
    assert any(risk["type"] == "finance" for risk in payload["risks"])
    assert _all_finding_evidence_ids_resolve(payload)


def test_ir_pitch_deck_requires_basic_inputs() -> None:
    manager = DocumentReportManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_document_ir_missing",
            manager_id="document_report",
            agent_id="document_report_ir_pitch_deck",
            inputs={},
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"
    assert "IR" in payload["summary"]


def test_final_onepager_qa_returns_expert_review_for_high_risk_domains() -> None:
    manager = DocumentReportManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_document_final_high_risk",
            business_type="ecommerce",
            manager_id="document_report",
            agent_id="document_report_final_onepager_qa",
            inputs={
                "session_summary": "온라인 판매 MVP와 초기 마케팅 계획을 정리했다",
                "key_findings": ["타깃 고객은 소형 카페", "구독형 재고 추천 모델"],
                "next_actions": ["사업자 등록 확인", "개인정보 처리방침 검토"],
                "unresolved_risks": ["통신판매 신고", "개인정보 수집 동의"],
                "high_risk_domains": ["legal", "privacy"],
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_expert_review"
    assert payload["agent"] == "최종 리포트·원페이지·Q&A 에이전트"
    assert any(action["owner"] == "expert" for action in payload["next_actions"])
    assert any(
        evidence["id"] == "ev_document_expert_review"
        for evidence in payload["evidence"]
    )
    assert _all_finding_evidence_ids_resolve(payload)


def test_final_onepager_qa_returns_completed_without_high_risk_domains() -> None:
    manager = DocumentReportManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_document_final_completed",
            manager_id="document_report",
            agent_id="document_report_final_onepager_qa",
            inputs={
                "session_summary": "카페 창업 준비 현황과 다음 액션을 정리했다",
                "key_findings": ["입지 후보 2곳", "초기 메뉴 검증 필요"],
                "next_actions": ["고객 인터뷰", "예산 검산"],
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert _all_finding_evidence_ids_resolve(payload)


def test_all_document_report_subagents_return_contract_response() -> None:
    cases: list[tuple[str, str | None, dict[str, Any]]] = [
        (
            "document_report_business_plan_application",
            "saas",
            {"business_name": "재고AI", "problem": "재고 관리 문제"},
        ),
        (
            "document_report_ir_pitch_deck",
            "saas",
            {"business_name": "재고AI", "solution": "AI 발주 추천"},
        ),
        (
            "document_report_final_onepager_qa",
            "cafe",
            {"session_summary": "카페 창업 상담 결과"},
        ),
    ]
    manager = DocumentReportManager()

    for agent_id, business_type, inputs in cases:
        response = manager.run(
            AgentRunRequest(
                request_id=f"req_{agent_id}",
                manager_id="document_report",
                agent_id=agent_id,
                business_type=business_type,
                inputs=inputs,
            )
        )

        assert_agent_contract_response(_dump_response(response))


def test_manager_marks_all_document_report_subagents_as_implemented() -> None:
    assert DocumentReportManager.implemented_agent_ids == {
        "document_report_business_plan_application",
        "document_report_ir_pitch_deck",
        "document_report_final_onepager_qa",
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
