from typing import Any

import anyio
import httpx
import pytest
from app.main import app
from agent_contract_assertions import assert_agent_contract_response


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


def test_health_endpoint() -> None:
    response = api_request("GET", "/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_orchestrator_builds_initial_market_validation_task() -> None:
    response = api_request(
        "POST",
        "/api/agents/orchestrate",
        json={
            "project_id": "project_001",
            "message": "홍대에서 카페 창업을 준비하고 있어요.",
            "context": {},
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert payload["business_type"] == "cafe"
    assert "사업아이템·시장검증 매니저" in payload["selected_managers"]
    assert {
        "manager_id": "market_validation",
        "agent_id": "market_validation_problem_discovery",
        "objective": "고객 문제와 아이템 가설을 검증 가능한 형태로 정리",
    } in payload["tasks"]


def test_registry_includes_implementation_status() -> None:
    response = api_request("GET", "/api/agents/registry")

    payload = response.json()
    market_agents = {
        agent["id"]: agent["implementation_status"]
        for agent in payload["subagents"]
        if agent["manager_id"] == "market_validation"
    }
    assert response.status_code == 200
    assert market_agents["market_validation_problem_discovery"] == "implemented"
    assert market_agents["market_validation_market_research"] == "stub"


def test_registry_marks_legal_compliance_agents_as_implemented() -> None:
    response = api_request("GET", "/api/agents/registry")

    payload = response.json()
    legal_agents = {
        agent["id"]: agent["implementation_status"]
        for agent in payload["subagents"]
        if agent["manager_id"] == "legal_compliance"
    }
    assert response.status_code == 200
    assert legal_agents == {
        "legal_compliance_business_registration": "implemented",
        "legal_compliance_articles_shareholder_agreement": "implemented",
        "legal_compliance_ip_check": "implemented",
        "legal_compliance_contract_review": "implemented",
        "legal_compliance_terms_policy": "implemented",
        "legal_compliance_privacy_pipa": "implemented",
        "legal_compliance_permit_check": "implemented",
    }


def test_registry_marks_growth_risk_agents_as_implemented() -> None:
    response = api_request("GET", "/api/agents/registry")

    payload = response.json()
    growth_agents = {
        agent["id"]: agent["implementation_status"]
        for agent in payload["subagents"]
        if agent["manager_id"] == "growth_risk"
    }
    assert response.status_code == 200
    assert growth_agents == {
        "growth_risk_kpi_performance": "implemented",
        "growth_risk_data_dashboard": "implemented",
        "growth_risk_scale_crisis": "implemented",
    }


def test_sample_market_validation_agent_returns_contract_response() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_001",
            "project_id": "project_001",
            "business_type": "cafe",
            "stage": "idea",
            "region": "서울 마포구",
            "budget": 50000000,
            "active_playbooks": ["cafe"],
            "manager_id": "market_validation",
            "agent_id": "market_validation_problem_discovery",
            "inputs": {
                "target_customer": "홍대 근처 직장인과 학생",
                "problem": "빠르게 살 수 있는 품질 좋은 테이크아웃 커피 선택지가 부족함",
            },
            "constraints": {
                "must_cite_sources": False,
                "needs_expert_review": False,
                "language": "ko",
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["request_id"] == "req_001"
    assert payload["status"] == "completed"
    assert payload["summary"]
    assert payload["findings"]
    assert payload["risks"]
    assert payload["next_actions"]
    assert payload["confidence"]["score"] > 0
    assert "handoff" in payload


def test_legal_compliance_permit_check_runs_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_legal_api_permit_001",
            "project_id": "project_001",
            "business_type": "cafe",
            "stage": "pre_open",
            "region": "서울 마포구",
            "active_playbooks": ["cafe"],
            "manager_id": "legal_compliance",
            "agent_id": "legal_compliance_permit_check",
            "inputs": {
                "business_category": "휴게음식점",
                "operation_type": "takeout",
                "has_store": True,
                "sells_alcohol": False,
            },
            "constraints": {
                "must_cite_sources": True,
                "needs_expert_review": False,
                "language": "ko",
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["request_id"] == "req_legal_api_permit_001"
    assert payload["status"] == "completed"
    assert payload["agent"] == "영업신고·인허가 체크 에이전트"
    assert payload["evidence"]
    assert all(evidence["source_url"] for evidence in payload["evidence"])
    assert "gov.kr" in payload["evidence"][0]["source_url"]
    assert _all_finding_evidence_ids_resolve(payload)


def test_growth_risk_kpi_performance_runs_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_growth_api_kpi_001",
            "project_id": "project_growth_001",
            "business_type": "saas",
            "stage": "growth",
            "manager_id": "growth_risk",
            "agent_id": "growth_risk_kpi_performance",
            "inputs": {
                "strategic_goal": "유료 전환율 개선",
                "north_star_metric": "주간 활성 유료 계정",
                "target_period": "월간",
                "has_baseline_metrics": True,
                "has_metric_owner": True,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["request_id"] == "req_growth_api_kpi_001"
    assert payload["status"] == "completed"
    assert payload["agent"] == "KPI·성과관리 에이전트"
    assert payload["evidence"]
    assert _all_finding_evidence_ids_resolve(payload)


def test_growth_risk_data_dashboard_runs_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_growth_api_dashboard_001",
            "business_type": "ecommerce",
            "manager_id": "growth_risk",
            "agent_id": "growth_risk_data_dashboard",
            "inputs": {
                "data_sources": ["GA4", "결제 데이터", "CRM"],
                "tracking_tool": "GA4",
                "dashboard_owner": "growth lead",
                "has_customer_events": True,
                "has_revenue_data": True,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["request_id"] == "req_growth_api_dashboard_001"
    assert payload["status"] == "completed"
    assert payload["agent"] == "데이터스택·대시보드 에이전트"
    assert any(risk["type"] == "data" for risk in payload["risks"])
    assert _all_finding_evidence_ids_resolve(payload)


def test_growth_risk_scale_crisis_high_risk_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_growth_api_scale_high_risk",
            "business_type": "saas",
            "manager_id": "growth_risk",
            "agent_id": "growth_risk_scale_crisis",
            "inputs": {
                "growth_objective": "글로벌 확장",
                "expansion_target": "일본 시장",
                "crisis_signal": "매출 감소와 이탈 증가",
                "cash_runway_months": 2,
                "revenue_drop_percent": 25,
                "churn_rate_percent": 12,
                "has_process_owner": False,
                "has_unit_economics": False,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["request_id"] == "req_growth_api_scale_high_risk"
    assert payload["status"] == "needs_expert_review"
    assert payload["agent"] == "성장확장·위기관리 에이전트"
    assert any(action["owner"] == "expert" for action in payload["next_actions"])
    assert any(
        evidence["id"] == "ev_growth_expert_review" for evidence in payload["evidence"]
    )
    assert _all_finding_evidence_ids_resolve(payload)


def test_legal_compliance_permit_check_requires_inputs_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_legal_api_missing",
            "manager_id": "legal_compliance",
            "agent_id": "legal_compliance_permit_check",
            "inputs": {},
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"
    assert "업종" in payload["summary"]
    assert "지역" in payload["summary"]


def test_legal_compliance_permit_check_high_risk_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_legal_api_high_risk",
            "business_type": "beauty",
            "region": "서울 강남구",
            "active_playbooks": ["beauty"],
            "manager_id": "legal_compliance",
            "agent_id": "legal_compliance_permit_check",
            "inputs": {
                "has_store": True,
                "medical_or_healthcare_claims": True,
                "stores_sensitive_data": True,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_expert_review"
    assert any(action["owner"] == "expert" for action in payload["next_actions"])
    assert any(risk["level"] == "high" for risk in payload["risks"])
    assert all(evidence["source_url"] for evidence in payload["evidence"])
    assert _all_finding_evidence_ids_resolve(payload)


def test_legal_compliance_business_registration_runs_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_legal_api_business_registration",
            "business_type": "ecommerce",
            "region": "서울 마포구",
            "manager_id": "legal_compliance",
            "agent_id": "legal_compliance_business_registration",
            "inputs": {
                "founder_count": 1,
                "has_investors": False,
                "needs_limited_liability": False,
                "business_code_candidate": "전자상거래 소매업",
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert payload["agent"] == "사업자등록·법인설립 에이전트"
    assert all(evidence["source_url"] for evidence in payload["evidence"])
    assert any(
        "nts.go.kr" in evidence["source_url"] for evidence in payload["evidence"]
    )
    assert any("kssc" in evidence["source_url"] for evidence in payload["evidence"])
    assert _all_finding_evidence_ids_resolve(payload)


def test_legal_compliance_business_registration_requires_business_type_through_api() -> (
    None
):
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_legal_api_business_registration_missing",
            "manager_id": "legal_compliance",
            "agent_id": "legal_compliance_business_registration",
            "inputs": {"founder_count": 1},
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"
    assert "업종" in payload["summary"]


def test_legal_compliance_business_registration_high_risk_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_legal_api_business_registration_high_risk",
            "business_type": "saas",
            "manager_id": "legal_compliance",
            "agent_id": "legal_compliance_business_registration",
            "inputs": {
                "founder_count": 2,
                "has_investors": True,
                "needs_limited_liability": True,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_expert_review"
    assert all(evidence["source_url"] for evidence in payload["evidence"])
    assert any(
        evidence["id"] == "ev_corporation_setup" for evidence in payload["evidence"]
    )
    assert _all_finding_evidence_ids_resolve(payload)


def test_legal_compliance_privacy_pipa_runs_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_legal_api_privacy_pipa",
            "business_type": "saas",
            "manager_id": "legal_compliance",
            "agent_id": "legal_compliance_privacy_pipa",
            "inputs": {
                "collects_personal_data": True,
                "data_items": ["이름", "이메일", "결제정보"],
                "uses_marketing_consent": True,
                "uses_third_party_processors": True,
                "stores_sensitive_data": False,
                "serves_children": False,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert payload["agent"] == "개인정보·PIPA 가드 에이전트"
    assert all(evidence["source_url"] for evidence in payload["evidence"])
    assert any(
        "pipc.go.kr" in evidence["source_url"] for evidence in payload["evidence"]
    )
    assert _all_finding_evidence_ids_resolve(payload)


def test_legal_compliance_privacy_pipa_requires_collection_input_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_legal_api_privacy_pipa_missing",
            "manager_id": "legal_compliance",
            "agent_id": "legal_compliance_privacy_pipa",
            "inputs": {"collects_personal_data": False},
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"
    assert "개인정보 처리 여부" in payload["findings"][0]["title"]


def test_legal_compliance_privacy_pipa_high_risk_through_api() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": "req_legal_api_privacy_pipa_high_risk",
            "business_type": "academy",
            "manager_id": "legal_compliance",
            "agent_id": "legal_compliance_privacy_pipa",
            "inputs": {
                "collects_personal_data": True,
                "data_items": ["이름", "보호자 연락처", "건강정보"],
                "stores_sensitive_data": True,
                "serves_children": True,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_expert_review"
    assert all(evidence["source_url"] for evidence in payload["evidence"])
    assert any(
        evidence["id"] == "ev_children_privacy" for evidence in payload["evidence"]
    )
    assert _all_finding_evidence_ids_resolve(payload)


@pytest.mark.parametrize(
    ("request_json", "expected_status", "source_fragment"),
    [
        (
            {
                "request_id": "req_legal_api_terms_policy",
                "business_type": "saas",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_terms_policy",
                "inputs": {
                    "service_type": "saas",
                    "refund_policy": "월 단위 환불",
                    "subscription_enabled": False,
                },
            },
            "completed",
            "law.go.kr",
        ),
        (
            {
                "request_id": "req_legal_api_terms_policy_missing",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_terms_policy",
                "inputs": {},
            },
            "needs_more_input",
            None,
        ),
        (
            {
                "request_id": "req_legal_api_terms_policy_high_risk",
                "business_type": "ecommerce",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_terms_policy",
                "inputs": {
                    "service_type": "ecommerce",
                    "subscription_enabled": True,
                    "delivery_required": True,
                    "digital_content": True,
                },
            },
            "needs_expert_review",
            "law.go.kr",
        ),
        (
            {
                "request_id": "req_legal_api_contract_review",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_contract_review",
                "inputs": {
                    "contract_type": "NDA",
                    "contract_summary": "비밀정보 범위와 반환 의무가 있는 NDA",
                    "termination_clause_exists": True,
                    "liability_clause_exists": True,
                },
            },
            "completed",
            "law.go.kr",
        ),
        (
            {
                "request_id": "req_legal_api_contract_review_missing",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_contract_review",
                "inputs": {},
            },
            "needs_more_input",
            None,
        ),
        (
            {
                "request_id": "req_legal_api_contract_review_high_risk",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_contract_review",
                "inputs": {
                    "contract_type": "임대차",
                    "deposit_or_fee": "보증금 3000만원",
                    "termination_clause_exists": False,
                    "liability_clause_exists": False,
                },
            },
            "needs_expert_review",
            "law.go.kr",
        ),
        (
            {
                "request_id": "req_legal_api_ip_check",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_ip_check",
                "inputs": {"brand_name": "테스트브랜드"},
            },
            "completed",
            "kipris.or.kr",
        ),
        (
            {
                "request_id": "req_legal_api_ip_check_missing",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_ip_check",
                "inputs": {},
            },
            "needs_more_input",
            None,
        ),
        (
            {
                "request_id": "req_legal_api_ip_check_high_risk",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_ip_check",
                "inputs": {
                    "brand_name": "테스트브랜드",
                    "has_logo": True,
                    "technology_claim": True,
                    "outsourced_creative": True,
                },
            },
            "needs_expert_review",
            "kipris.or.kr",
        ),
        (
            {
                "request_id": "req_legal_api_articles_shareholder",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_articles_shareholder_agreement",
                "inputs": {
                    "founder_count": 2,
                    "equity_split": "50:50",
                    "decision_rule_exists": True,
                    "founder_exit_clause_exists": True,
                },
            },
            "completed",
            "law.go.kr",
        ),
        (
            {
                "request_id": "req_legal_api_articles_shareholder_missing",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_articles_shareholder_agreement",
                "inputs": {"founder_count": 1},
            },
            "needs_more_input",
            None,
        ),
        (
            {
                "request_id": "req_legal_api_articles_shareholder_high_risk",
                "manager_id": "legal_compliance",
                "agent_id": "legal_compliance_articles_shareholder_agreement",
                "inputs": {
                    "founder_count": 2,
                    "has_investors": True,
                    "vesting_needed": True,
                    "stock_option_plan": True,
                },
            },
            "needs_expert_review",
            "law.go.kr",
        ),
    ],
)
def test_remaining_legal_compliance_agents_paths_through_api(
    request_json: dict[str, Any],
    expected_status: str,
    source_fragment: str | None,
) -> None:
    response = api_request("POST", "/api/agents/run", json=request_json)

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == expected_status
    if source_fragment:
        assert payload["evidence"]
        assert all(evidence["source_url"] for evidence in payload["evidence"])
        assert any(
            source_fragment in evidence["source_url"]
            for evidence in payload["evidence"]
        )
        assert _all_finding_evidence_ids_resolve(payload)
    if expected_status == "needs_expert_review":
        assert any(action["owner"] == "expert" for action in payload["next_actions"])


def test_unimplemented_registered_manager_returns_501() -> None:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "manager_id": "quality_evidence",
            "agent_id": "quality_evidence_source_freshness",
            "inputs": {},
        },
    )

    assert response.status_code == 501
    assert "[Agents API]" in response.json()["detail"]


def _all_finding_evidence_ids_resolve(payload: dict[str, Any]) -> bool:
    evidence_ids = {evidence["id"] for evidence in payload["evidence"]}
    return all(
        evidence_id in evidence_ids
        for finding in payload["findings"]
        for evidence_id in finding["evidence_ids"]
    )
