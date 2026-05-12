from typing import Any

import anyio
import httpx
from agent_contract_assertions import assert_agent_contract_response
from app.main import app


def api_request(
    method: str, url: str, json: dict[str, Any] | None = None
) -> httpx.Response:
    async def _request() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as client:
            response = await client.request(method, url, json=json)
            await response.aread()
            return response

    return anyio.run(_request)


def test_registry_marks_document_report_agents_as_implemented() -> None:
    response = api_request("GET", "/api/agents/registry")

    payload = response.json()
    document_agents = {
        agent["id"]: agent["implementation_status"]
        for agent in payload["subagents"]
        if agent["manager_id"] == "document_report"
    }
    assert response.status_code == 200
    assert document_agents == {
        "document_report_business_plan_application": "implemented",
        "document_report_ir_pitch_deck": "implemented",
        "document_report_final_onepager_qa": "implemented",
    }


def test_document_report_business_plan_application_runs_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_document_api_business_plan",
            "business_type": "saas",
            "manager_id": "document_report",
            "agent_id": "document_report_business_plan_application",
            "inputs": {
                "business_name": "재고AI",
                "problem": "소상공인이 재고 과부족을 예측하기 어렵다",
                "solution": "판매 데이터를 기반으로 발주량을 추천하는 SaaS",
                "target_customer": "소규모 카페",
                "revenue_model": "월 구독",
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["request_id"] == "req_document_api_business_plan"
    assert payload["status"] == "completed"
    assert payload["agent"] == "사업계획서·지원사업 신청서 에이전트"
    assert payload["evidence"]
    assert _all_finding_evidence_ids_resolve(payload)


def test_document_report_ir_pitch_deck_runs_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_document_api_ir",
            "business_type": "saas",
            "manager_id": "document_report",
            "agent_id": "document_report_ir_pitch_deck",
            "inputs": {
                "business_name": "재고AI",
                "problem": "재고 예측 실패로 폐기와 품절이 반복된다",
                "solution": "POS 데이터를 기반으로 발주량을 추천한다",
                "traction": "파일럿 5곳",
                "investment_ask": "3억 원",
                "use_of_funds": "제품 고도화와 세일즈",
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["request_id"] == "req_document_api_ir"
    assert payload["status"] == "completed"
    assert payload["agent"] == "IR Deck·Pitch 자료 에이전트"
    assert _all_finding_evidence_ids_resolve(payload)


def test_document_report_final_onepager_qa_high_risk_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_document_api_final_high_risk",
            "business_type": "ecommerce",
            "manager_id": "document_report",
            "agent_id": "document_report_final_onepager_qa",
            "inputs": {
                "session_summary": "온라인 판매 MVP와 초기 마케팅 계획을 정리했다",
                "key_findings": ["타깃 고객은 소형 카페", "구독형 재고 추천 모델"],
                "next_actions": ["사업자 등록 확인", "개인정보 처리방침 검토"],
                "unresolved_risks": ["통신판매 신고", "개인정보 수집 동의"],
                "high_risk_domains": ["legal", "privacy"],
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["request_id"] == "req_document_api_final_high_risk"
    assert payload["status"] == "needs_expert_review"
    assert payload["agent"] == "최종 리포트·원페이지·Q&A 에이전트"
    assert any(action["owner"] == "expert" for action in payload["next_actions"])
    assert any(
        evidence["id"] == "ev_document_expert_review"
        for evidence in payload["evidence"]
    )
    assert _all_finding_evidence_ids_resolve(payload)


def test_document_report_agent_requires_inputs_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_document_api_missing",
            "manager_id": "document_report",
            "agent_id": "document_report_business_plan_application",
            "inputs": {},
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["request_id"] == "req_document_api_missing"
    assert payload["status"] == "needs_more_input"


def _all_finding_evidence_ids_resolve(payload: dict[str, Any]) -> bool:
    evidence_ids = {evidence["id"] for evidence in payload["evidence"]}
    return all(
        evidence_id in evidence_ids
        for finding in payload["findings"]
        for evidence_id in finding["evidence_ids"]
    )
