from typing import Any
from urllib.parse import urlparse

import anyio
import httpx
import pytest
from agent_contract_assertions import assert_agent_contract_response
from app.main import app


LEGAL_SOURCE_DOMAINS = {
    "gov.kr",
    "law.go.kr",
    "nts.go.kr",
    "hometax.go.kr",
    "mods.go.kr",
    "startbiz.go.kr",
    "pipc.go.kr",
    "privacy.go.kr",
    "ftc.go.kr",
    "fair.ftc.go.kr",
    "kipris.or.kr",
    "copyright.or.kr",
    "data.go.kr",
}


def test_takeout_cafe_orchestration_selects_registration_and_permit() -> None:
    response = api_request(
        "POST",
        "/api/agents/orchestrate",
        json={
            "project_id": "project_takeout_cafe",
            "message": "서울 마포구에서 테이크아웃 중심의 카페를 창업하려고 합니다. 먼저 어떤 검증을 해야 할까요?",
            "context": {},
        },
    )

    payload = response.json()
    assert response.status_code == 200
    legal_tasks = {
        task["agent_id"]
        for task in payload["tasks"]
        if task["manager_id"] == "legal_compliance"
    }
    assert {
        "legal_compliance_business_registration",
        "legal_compliance_permit_check",
    }.issubset(legal_tasks)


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


@pytest.mark.parametrize(
    ("agent_id", "inputs", "business_type", "region"),
    [
        (
            "legal_compliance_permit_check",
            {"has_store": True, "sells_alcohol": False},
            "cafe",
            "서울 마포구",
        ),
        (
            "legal_compliance_business_registration",
            {
                "founder_count": 1,
                "has_investors": False,
                "needs_limited_liability": False,
            },
            "ecommerce",
            None,
        ),
        (
            "legal_compliance_articles_shareholder_agreement",
            {
                "founder_count": 2,
                "equity_split": "50:50",
                "decision_rule_exists": True,
                "founder_exit_clause_exists": True,
            },
            None,
            None,
        ),
        (
            "legal_compliance_ip_check",
            {"brand_name": "테스트브랜드"},
            None,
            None,
        ),
        (
            "legal_compliance_contract_review",
            {
                "contract_type": "NDA",
                "contract_summary": "비밀정보 범위와 반환 의무가 있는 NDA",
                "termination_clause_exists": True,
                "liability_clause_exists": True,
            },
            None,
            None,
        ),
        (
            "legal_compliance_terms_policy",
            {
                "service_type": "saas",
                "refund_policy": "월 단위 환불",
                "subscription_enabled": False,
            },
            None,
            None,
        ),
        (
            "legal_compliance_privacy_pipa",
            {
                "collects_personal_data": True,
                "data_items": ["이름", "이메일"],
                "uses_third_party_processors": False,
                "stores_sensitive_data": False,
                "serves_children": False,
            },
            None,
            None,
        ),
    ],
)
def test_legal_agents_use_allowed_official_source_domains(
    agent_id: str,
    inputs: dict[str, Any],
    business_type: str | None,
    region: str | None,
) -> None:
    payload = _run_legal_agent(
        agent_id=agent_id,
        inputs=inputs,
        business_type=business_type,
        region=region,
    )

    assert payload["status"] == "completed"
    assert payload["evidence"]
    assert _all_finding_evidence_ids_resolve(payload)
    for evidence in payload["evidence"]:
        assert _is_allowed_source_url(evidence["source_url"])


@pytest.mark.parametrize(
    ("agent_id", "inputs", "business_type", "region", "expected_status"),
    [
        (
            "legal_compliance_terms_policy",
            {
                "service_type": "saas",
                "refund_policy": "월 단위 환불",
                "subscription_enabled": "false",
                "delivery_required": "false",
                "digital_content": "false",
            },
            None,
            None,
            "completed",
        ),
        (
            "legal_compliance_contract_review",
            {
                "contract_type": "NDA",
                "contract_summary": "비밀정보 반환 조항 포함",
                "termination_clause_exists": "true",
                "liability_clause_exists": "true",
            },
            None,
            None,
            "completed",
        ),
        (
            "legal_compliance_ip_check",
            {
                "brand_name": "테스트브랜드",
                "has_logo": "false",
                "technology_claim": "false",
                "outsourced_creative": "false",
            },
            None,
            None,
            "completed",
        ),
        (
            "legal_compliance_articles_shareholder_agreement",
            {
                "founder_count": "2",
                "equity_split": "50:50",
                "has_investors": "false",
                "vesting_needed": "false",
                "decision_rule_exists": "true",
                "founder_exit_clause_exists": "true",
            },
            None,
            None,
            "completed",
        ),
        (
            "legal_compliance_business_registration",
            {
                "founder_count": "1",
                "has_investors": "false",
                "needs_limited_liability": "false",
            },
            "ecommerce",
            None,
            "completed",
        ),
        (
            "legal_compliance_permit_check",
            {
                "has_store": "true",
                "sells_alcohol": "false",
                "stores_sensitive_data": "false",
            },
            "cafe",
            "서울 마포구",
            "completed",
        ),
        (
            "legal_compliance_privacy_pipa",
            {"collects_personal_data": "false"},
            None,
            None,
            "needs_more_input",
        ),
    ],
)
def test_legal_agents_parse_string_booleans_without_false_positive_high_risk(
    agent_id: str,
    inputs: dict[str, Any],
    business_type: str | None,
    region: str | None,
    expected_status: str,
) -> None:
    payload = _run_legal_agent(
        agent_id=agent_id,
        inputs=inputs,
        business_type=business_type,
        region=region,
    )

    assert payload["status"] == expected_status


@pytest.mark.parametrize(
    ("agent_id", "inputs", "business_type", "expected_status"),
    [
        (
            "legal_compliance_business_registration",
            {"founder_count": "abc", "has_investors": False},
            "saas",
            "completed",
        ),
        (
            "legal_compliance_articles_shareholder_agreement",
            {"founder_count": "abc", "has_investors": True},
            None,
            "needs_expert_review",
        ),
    ],
)
def test_legal_agents_do_not_fail_on_invalid_numeric_inputs(
    agent_id: str,
    inputs: dict[str, Any],
    business_type: str | None,
    expected_status: str,
) -> None:
    payload = _run_legal_agent(
        agent_id=agent_id,
        inputs=inputs,
        business_type=business_type,
    )

    assert payload["status"] == expected_status
    assert payload["status"] != "failed"


@pytest.mark.parametrize(
    ("agent_id", "inputs", "business_type", "region"),
    [
        (
            "legal_compliance_terms_policy",
            {
                "service_type": "saas",
                "refund_policy": "월 단위 환불",
                "subscription_enabled": True,
            },
            None,
            None,
        ),
        (
            "legal_compliance_terms_policy",
            {
                "service_type": "ecommerce",
                "refund_policy": "7일 이내",
                "delivery_required": True,
            },
            None,
            None,
        ),
        (
            "legal_compliance_contract_review",
            {
                "contract_type": "임대차",
                "contract_summary": "보증금 계약",
                "termination_clause_exists": False,
                "liability_clause_exists": True,
            },
            None,
            None,
        ),
        (
            "legal_compliance_contract_review",
            {
                "contract_type": "외주",
                "contract_summary": "개발 외주",
                "termination_clause_exists": True,
                "liability_clause_exists": False,
            },
            None,
            None,
        ),
        (
            "legal_compliance_contract_review",
            {
                "contract_type": "임대차",
                "termination_clause_exists": True,
                "liability_clause_exists": True,
                "deposit_or_fee": "보증금 3000만원",
            },
            None,
            None,
        ),
        (
            "legal_compliance_ip_check",
            {"brand_name": "테스트브랜드", "has_logo": True},
            None,
            None,
        ),
        (
            "legal_compliance_ip_check",
            {"brand_name": "테스트브랜드", "technology_claim": True},
            None,
            None,
        ),
        (
            "legal_compliance_ip_check",
            {"brand_name": "테스트브랜드", "uses_external_content": True},
            None,
            None,
        ),
        (
            "legal_compliance_articles_shareholder_agreement",
            {
                "founder_count": 2,
                "equity_split": "50:50",
                "decision_rule_exists": False,
                "founder_exit_clause_exists": True,
            },
            None,
            None,
        ),
        (
            "legal_compliance_articles_shareholder_agreement",
            {
                "founder_count": 2,
                "equity_split": "50:50",
                "decision_rule_exists": True,
                "founder_exit_clause_exists": False,
            },
            None,
            None,
        ),
        (
            "legal_compliance_articles_shareholder_agreement",
            {"founder_count": 2, "has_investors": True},
            None,
            None,
        ),
        (
            "legal_compliance_privacy_pipa",
            {
                "collects_personal_data": True,
                "data_items": ["이름", "건강정보"],
                "stores_sensitive_data": True,
            },
            None,
            None,
        ),
        (
            "legal_compliance_privacy_pipa",
            {
                "collects_personal_data": True,
                "data_items": ["이름", "보호자 연락처"],
                "serves_children": True,
            },
            None,
            None,
        ),
        (
            "legal_compliance_permit_check",
            {"sells_alcohol": True},
            "cafe",
            "서울 마포구",
        ),
        (
            "legal_compliance_permit_check",
            {"medical_or_healthcare_claims": True},
            "beauty",
            "서울 강남구",
        ),
    ],
)
def test_individual_high_risk_conditions_trigger_expert_review(
    agent_id: str,
    inputs: dict[str, Any],
    business_type: str | None,
    region: str | None,
) -> None:
    payload = _run_legal_agent(
        agent_id=agent_id,
        inputs=inputs,
        business_type=business_type,
        region=region,
    )

    assert payload["status"] == "needs_expert_review"
    assert payload["evidence"]
    assert any(action["owner"] == "expert" for action in payload["next_actions"])
    assert any(risk["level"] == "high" for risk in payload["risks"])
    assert _all_finding_evidence_ids_resolve(payload)


@pytest.mark.parametrize(
    ("agent_id", "inputs", "business_type", "region"),
    [
        (
            "legal_compliance_permit_check",
            {"has_store": True, "sells_alcohol": False},
            "cafe",
            "서울 마포구",
        ),
        (
            "legal_compliance_business_registration",
            {"founder_count": 1},
            "ecommerce",
            None,
        ),
        (
            "legal_compliance_privacy_pipa",
            {"collects_personal_data": True, "data_items": ["이름", "이메일"]},
            None,
            None,
        ),
        (
            "legal_compliance_terms_policy",
            {"service_type": "saas", "refund_policy": "월 단위 환불"},
            None,
            None,
        ),
        (
            "legal_compliance_contract_review",
            {
                "contract_type": "NDA",
                "contract_summary": "비밀정보 반환 조항 포함",
                "termination_clause_exists": True,
                "liability_clause_exists": True,
            },
            None,
            None,
        ),
        (
            "legal_compliance_ip_check",
            {"brand_name": "테스트브랜드"},
            None,
            None,
        ),
        (
            "legal_compliance_articles_shareholder_agreement",
            {
                "founder_count": 2,
                "equity_split": "50:50",
                "decision_rule_exists": True,
                "founder_exit_clause_exists": True,
            },
            None,
            None,
        ),
    ],
)
def test_legal_responses_include_non_advice_review_notice(
    agent_id: str,
    inputs: dict[str, Any],
    business_type: str | None,
    region: str | None,
) -> None:
    payload = _run_legal_agent(
        agent_id=agent_id,
        inputs=inputs,
        business_type=business_type,
        region=region,
    )

    reason = payload["confidence"]["reason"]
    assert "법률 자문이나 확정 판단이 아니라" in reason
    assert "최종 결정 전 관할기관 또는 분야별 전문가 확인" in reason


def _run_legal_agent(
    agent_id: str,
    inputs: dict[str, Any],
    business_type: str | None = None,
    region: str | None = None,
) -> dict[str, Any]:
    response = api_request(
        "POST",
        "/api/agents/run",
        json={
            "request_id": f"req_operational_{agent_id}",
            "business_type": business_type,
            "region": region,
            "manager_id": "legal_compliance",
            "agent_id": agent_id,
            "inputs": inputs,
        },
    )
    payload = response.json()

    assert response.status_code == 200
    assert_agent_contract_response(payload)
    return payload


def _all_finding_evidence_ids_resolve(payload: dict[str, Any]) -> bool:
    evidence_ids = {evidence["id"] for evidence in payload["evidence"]}
    return all(
        evidence_id in evidence_ids
        for finding in payload["findings"]
        for evidence_id in finding["evidence_ids"]
    )


def _is_allowed_source_url(source_url: str) -> bool:
    parsed = urlparse(source_url)
    hostname = parsed.hostname or ""
    if parsed.scheme != "https":
        return False
    return any(
        hostname == domain or hostname.endswith(f".{domain}")
        for domain in LEGAL_SOURCE_DOMAINS
    )
