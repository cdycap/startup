from typing import Any

import pytest
from agent_contract_assertions import assert_agent_contract_response
from app.agents.domain_managers.legal_compliance import LegalComplianceManager
from app.agents.subagents.legal_compliance import (
    business_registration,
    ip_check,
    permit_check,
)
from app.schemas.agent_contract import AgentRunRequest, AgentRunResponse
from app.tools.legal_compliance.business_code_tool import (
    BusinessRegistrationStatusCheck,
)
from app.tools.legal_compliance.permit_check_tool import LocalPermitLookup
from app.tools.legal_compliance.ip_check_tool import TrademarkLookup


FULL_LEGAL_CAFE_MESSAGE = """
서울 마포구 연남동에서 “연남브루”라는 카페를 창업하려고 합니다.
창업자는 2명이고 지분은 60:40으로 나눌 예정입니다. 초기 투자자도 1명 검토 중이라
개인사업자와 법인 중 어떤 형태가 맞는지, 정관과 주주간계약에서 어떤 조항을 봐야 하는지 알고 싶습니다.
매장은 임대차계약을 앞두고 있고, 보증금 5천만 원/월세 350만 원 조건입니다.
인테리어 업체 계약과 원두 공급계약도 체결할 예정이라 계약서 리스크를 같이 점검하고 싶습니다.
카페에서는 커피, 디저트, 테이크아웃, 배달 판매를 하고, 추후 와인이나 맥주 판매도 검토하고 있습니다.
브랜드명 “연남브루”와 로고를 사용할 예정인데 상표 등록 가능성과 유사 상표 리스크도 확인하고 싶습니다.
온라인 예약, 멤버십 적립, 쿠폰 발송, 네이버/자체 주문 페이지를 운영할 계획이라
개인정보 처리방침, 마케팅 수신동의, 이용약관, 환불/취소 정책도 필요합니다.
""".strip()


def test_permit_check_returns_contract_response_for_cafe() -> None:
    manager = LegalComplianceManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_legal_permit_001",
            project_id="project_001",
            business_type="cafe",
            stage="pre_open",
            region="서울 마포구",
            active_playbooks=["cafe"],
            manager_id="legal_compliance",
            agent_id="legal_compliance_permit_check",
            inputs={
                "business_category": "휴게음식점",
                "operation_type": "takeout",
                "has_store": True,
                "sells_alcohol": False,
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert "영업신고" in payload["summary"] or "인허가" in payload["summary"]
    assert any("위생교육" in finding["detail"] for finding in payload["findings"])
    assert any(action["priority"] == "P0" for action in payload["next_actions"])
    assert payload["evidence"]


def test_permit_check_requires_business_type_and_region() -> None:
    manager = LegalComplianceManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_legal_permit_missing",
            manager_id="legal_compliance",
            agent_id="legal_compliance_permit_check",
            inputs={},
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"
    assert "업종" in payload["summary"]
    assert "지역" in payload["summary"]


def test_permit_check_marks_high_risk_inputs_for_expert_review() -> None:
    manager = LegalComplianceManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_legal_permit_high_risk",
            business_type="beauty",
            region="서울 강남구",
            active_playbooks=["beauty"],
            manager_id="legal_compliance",
            agent_id="legal_compliance_permit_check",
            inputs={
                "has_store": True,
                "medical_or_healthcare_claims": True,
                "stores_sensitive_data": True,
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_expert_review"
    assert any(action["owner"] == "expert" for action in payload["next_actions"])
    assert any(risk["level"] == "high" for risk in payload["risks"])


def test_terms_policy_returns_contract_response() -> None:
    manager = LegalComplianceManager()
    response = manager.run(
        AgentRunRequest(
            request_id="req_legal_terms_stub",
            business_type="saas",
            region="서울",
            manager_id="legal_compliance",
            agent_id="legal_compliance_terms_policy",
            inputs={"subscription_enabled": True},
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_expert_review"
    assert payload["agent"] == "약관 에이전트"
    assert payload["evidence"]
    assert all(evidence["source_url"] for evidence in payload["evidence"])
    assert _all_finding_evidence_ids_resolve(payload)


def test_remaining_legal_subagents_attach_official_evidence() -> None:
    cases: list[tuple[str, dict[str, Any], str]] = [
        (
            "legal_compliance_terms_policy",
            {"service_type": "ecommerce", "refund_policy": "7일 이내"},
            "law.go.kr",
        ),
        (
            "legal_compliance_contract_review",
            {
                "contract_type": "임대차",
                "contract_summary": "보증금 없는 1년 임대차",
                "termination_clause_exists": True,
                "liability_clause_exists": True,
            },
            "law.go.kr",
        ),
        (
            "legal_compliance_ip_check",
            {"brand_name": "테스트브랜드"},
            "kipris.or.kr",
        ),
        (
            "legal_compliance_articles_shareholder_agreement",
            {
                "founder_count": 2,
                "equity_split": "50:50",
                "decision_rule_exists": True,
                "founder_exit_clause_exists": True,
            },
            "law.go.kr",
        ),
    ]
    manager = LegalComplianceManager()

    for agent_id, inputs, source_fragment in cases:
        response = manager.run(
            AgentRunRequest(
                request_id=f"req_{agent_id}_evidence",
                manager_id="legal_compliance",
                agent_id=agent_id,
                inputs=inputs,
            )
        )
        payload = _dump_response(response)

        assert_agent_contract_response(payload)
        assert payload["status"] in {"completed", "needs_expert_review"}
        assert payload["evidence"]
        assert all(evidence["source_url"] for evidence in payload["evidence"])
        assert any(
            source_fragment in evidence["source_url"]
            for evidence in payload["evidence"]
        )
        assert _all_finding_evidence_ids_resolve(payload)


def test_ip_check_uses_trademark_lookup_when_requested(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_lookup(query: str) -> TrademarkLookup:
        assert query == "테스트브랜드"
        return TrademarkLookup(
            query=query,
            checked=True,
            total_count=1,
            representative_name="테스트브랜드",
            representative_status="등록",
            detail=(
                "테스트브랜드 상표 실시간 조회에서 1건이 확인되었습니다. "
                "동일·유사 상표와 지정상품 충돌 가능성을 검토해야 합니다."
            ),
        )

    monkeypatch.setattr(ip_check, "lookup_trademark", fake_lookup)
    manager = LegalComplianceManager()

    response = manager.run(
        AgentRunRequest(
            request_id="req_ip_trademark_lookup",
            manager_id="legal_compliance",
            agent_id="legal_compliance_ip_check",
            inputs={
                "brand_name": "테스트브랜드",
                "verify_trademark_search": True,
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_expert_review"
    assert any(
        finding["title"] == "KIPRIS 상표 실시간 조회" for finding in payload["findings"]
    )
    assert any(
        evidence["id"] == "ev_kipris_trademark_api" for evidence in payload["evidence"]
    )
    assert any(
        action["title"] == "KIPRIS 상표 조회 결과 재확인"
        for action in payload["next_actions"]
    )
    assert _all_finding_evidence_ids_resolve(payload)


def test_all_legal_subagents_return_contract_response() -> None:
    cases: list[tuple[str, str | None, str | None, dict[str, Any]]] = [
        (
            "legal_compliance_business_registration",
            "cafe",
            None,
            {"founder_count": 1},
        ),
        (
            "legal_compliance_articles_shareholder_agreement",
            None,
            None,
            {"founder_count": 2, "equity_split": "50:50"},
        ),
        (
            "legal_compliance_ip_check",
            None,
            None,
            {"brand_name": "테스트브랜드"},
        ),
        (
            "legal_compliance_contract_review",
            None,
            None,
            {"contract_type": "임대차"},
        ),
        (
            "legal_compliance_terms_policy",
            "ecommerce",
            None,
            {"refund_policy": "7일 이내"},
        ),
        (
            "legal_compliance_privacy_pipa",
            None,
            None,
            {
                "collects_personal_data": True,
                "data_items": ["이름", "연락처"],
            },
        ),
        (
            "legal_compliance_permit_check",
            "cafe",
            "서울 마포구",
            {},
        ),
    ]
    manager = LegalComplianceManager()

    for agent_id, business_type, region, inputs in cases:
        response = manager.run(
            AgentRunRequest(
                request_id=f"req_{agent_id}",
                manager_id="legal_compliance",
                agent_id=agent_id,
                business_type=business_type,
                region=region,
                inputs=inputs,
            )
        )

        assert_agent_contract_response(_dump_response(response))


def test_legal_manager_enriches_subagent_inputs_from_original_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_lookup(service: str, query: str) -> LocalPermitLookup:
        assert service == "rest_cafes"
        assert query == "연남브루"
        return LocalPermitLookup(
            service=service,
            query=query,
            checked=True,
            total_count=0,
            matched_name=None,
            status_name=None,
            detail="연남브루로 조회된 기존 영업신고 데이터가 없습니다.",
        )

    monkeypatch.setattr(permit_check, "lookup_local_permit", fake_lookup)
    manager = LegalComplianceManager()
    common_inputs = {
        "original_message": FULL_LEGAL_CAFE_MESSAGE,
        "operation_type": "takeout",
    }
    agent_ids = [
        "legal_compliance_business_registration",
        "legal_compliance_articles_shareholder_agreement",
        "legal_compliance_ip_check",
        "legal_compliance_contract_review",
        "legal_compliance_terms_policy",
        "legal_compliance_privacy_pipa",
        "legal_compliance_permit_check",
    ]

    payloads = {
        agent_id: _dump_response(
            manager.run(
                AgentRunRequest(
                    request_id=f"req_enriched_{agent_id}",
                    manager_id="legal_compliance",
                    agent_id=agent_id,
                    business_type="cafe",
                    stage="pre_open",
                    region="서울 마포구 연남동",
                    active_playbooks=["cafe"],
                    inputs=common_inputs,
                )
            )
        )
        for agent_id in agent_ids
    }

    assert all(
        payload["status"] != "needs_more_input" for payload in payloads.values()
    )
    assert (
        payloads["legal_compliance_business_registration"]["status"]
        == "needs_expert_review"
    )
    assert (
        payloads["legal_compliance_articles_shareholder_agreement"]["status"]
        == "needs_expert_review"
    )
    assert "연남브루" in payloads["legal_compliance_ip_check"]["summary"]
    assert "상가 임대차" in payloads["legal_compliance_contract_review"]["summary"]
    assert payloads["legal_compliance_privacy_pipa"]["status"] == "completed"
    assert payloads["legal_compliance_permit_check"]["status"] == "needs_expert_review"
    assert any(
        "주류 판매" in finding["detail"]
        for finding in payloads["legal_compliance_permit_check"]["findings"]
    )


def test_business_registration_attaches_nts_status_lookup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_lookup(number: str) -> BusinessRegistrationStatusCheck:
        assert number == "123-45-67890"
        return BusinessRegistrationStatusCheck(
            business_number="1234567890",
            checked=True,
            is_registered=True,
            status_name="계속사업자",
            tax_type="부가가치세 일반과세자",
            detail="국세청 상태조회 결과 영업상태: 계속사업자, 과세유형: 부가가치세 일반과세자입니다.",
        )

    monkeypatch.setattr(
        business_registration,
        "lookup_business_registration_status",
        fake_lookup,
    )
    manager = LegalComplianceManager()

    response = manager.run(
        AgentRunRequest(
            request_id="req_business_status_lookup",
            manager_id="legal_compliance",
            agent_id="legal_compliance_business_registration",
            business_type="ecommerce",
            inputs={
                "founder_count": 1,
                "business_registration_number": "123-45-67890",
            },
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert any(
        finding["title"] == "국세청 사업자등록 상태조회"
        for finding in payload["findings"]
    )
    assert any(
        evidence["id"] == "ev_business_status_api"
        and "data.go.kr" in evidence["source_url"]
        for evidence in payload["evidence"]
    )
    assert _all_finding_evidence_ids_resolve(payload)


def test_permit_check_attaches_ecommerce_localdata_lookup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_lookup(name: str) -> LocalPermitLookup:
        assert name == "테스트상점"
        return LocalPermitLookup(
            service="ecommerce_businesses",
            query="테스트상점",
            checked=True,
            total_count=1,
            matched_name="테스트상점",
            status_name="영업/정상",
            detail="통신판매업 조회서비스에서 1건이 조회되었습니다. 대표 조회 사업장명: 테스트상점 영업상태: 영업/정상",
        )

    def fake_lookup_wrapper(service_path: str, name: str) -> LocalPermitLookup:
        assert service_path == "ecommerce_businesses"
        return fake_lookup(name)

    monkeypatch.setattr(permit_check, "lookup_local_permit", fake_lookup_wrapper)
    manager = LegalComplianceManager()

    response = manager.run(
        AgentRunRequest(
            request_id="req_ecommerce_permit_lookup",
            manager_id="legal_compliance",
            agent_id="legal_compliance_permit_check",
            business_type="ecommerce",
            region="서울 마포구",
            inputs={"business_name": "테스트상점"},
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert any(
        finding["title"] == "통신판매업 인허가 조회" for finding in payload["findings"]
    )
    assert any(
        evidence["id"] == "ev_localdata_ecommerce"
        and "data.go.kr" in evidence["source_url"]
        for evidence in payload["evidence"]
    )
    assert _all_finding_evidence_ids_resolve(payload)


def test_permit_check_requires_follow_up_for_inactive_localdata_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_lookup(service_path: str, name: str) -> LocalPermitLookup:
        assert service_path == "rest_cafes"
        assert name == "테스트카페"
        return LocalPermitLookup(
            service=service_path,
            query=name,
            checked=True,
            total_count=1,
            matched_name="테스트카페",
            status_name="폐업",
            detail=(
                "휴게음식점 조회서비스에서 1건이 조회되었습니다. "
                "대표 조회 사업장명: 테스트카페 영업상태: 폐업 "
                "정상영업 상태가 아니므로 영업 개시 전 재신고 또는 신규 신고 필요 여부를 관할 지자체에서 확인해야 합니다."
            ),
        )

    monkeypatch.setattr(permit_check, "lookup_local_permit", fake_lookup)
    manager = LegalComplianceManager()

    response = manager.run(
        AgentRunRequest(
            request_id="req_inactive_localdata_status",
            manager_id="legal_compliance",
            agent_id="legal_compliance_permit_check",
            business_type="cafe",
            region="서울 마포구",
            inputs={"store_name": "테스트카페"},
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_expert_review"
    assert any("폐업" in risk["description"] for risk in payload["risks"])
    assert any(
        action["title"] == "인허가 조회 결과 재확인"
        for action in payload["next_actions"]
    )
    assert any(evidence["id"] == "ev_expert_review" for evidence in payload["evidence"])
    assert _all_finding_evidence_ids_resolve(payload)


@pytest.mark.parametrize(
    ("business_type", "expected_service", "expected_title", "expected_evidence_id"),
    [
        (
            "cafe",
            "rest_cafes",
            "휴게음식점 인허가 조회",
            "ev_localdata_rest_cafes",
        ),
        (
            "beauty",
            "beauty_salons",
            "미용업 인허가 조회",
            "ev_localdata_beauty_salons",
        ),
    ],
)
def test_permit_check_attaches_food_and_beauty_localdata_lookup(
    monkeypatch: pytest.MonkeyPatch,
    business_type: str,
    expected_service: str,
    expected_title: str,
    expected_evidence_id: str,
) -> None:
    def fake_lookup(service_path: str, name: str) -> LocalPermitLookup:
        assert service_path == expected_service
        assert name == "테스트매장"
        return LocalPermitLookup(
            service=service_path,
            query=name,
            checked=True,
            total_count=1,
            matched_name="테스트매장",
            status_name="영업/정상",
            detail="조회서비스에서 1건이 조회되었습니다.",
        )

    monkeypatch.setattr(permit_check, "lookup_local_permit", fake_lookup)
    manager = LegalComplianceManager()

    response = manager.run(
        AgentRunRequest(
            request_id=f"req_{expected_service}_lookup",
            manager_id="legal_compliance",
            agent_id="legal_compliance_permit_check",
            business_type=business_type,
            region="서울 마포구",
            inputs={"store_name": "테스트매장"},
        )
    )

    payload = _dump_response(response)
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert any(finding["title"] == expected_title for finding in payload["findings"])
    assert any(
        evidence["id"] == expected_evidence_id
        and "data.go.kr" in evidence["source_url"]
        for evidence in payload["evidence"]
    )
    assert _all_finding_evidence_ids_resolve(payload)


def test_manager_marks_all_legal_subagents_as_implemented() -> None:
    assert LegalComplianceManager.implemented_agent_ids == {
        "legal_compliance_business_registration",
        "legal_compliance_articles_shareholder_agreement",
        "legal_compliance_ip_check",
        "legal_compliance_contract_review",
        "legal_compliance_terms_policy",
        "legal_compliance_privacy_pipa",
        "legal_compliance_permit_check",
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
