from fastapi.testclient import TestClient
import pytest

from agent_contract_assertions import assert_agent_contract_response
from app.main import app
from app.services.llm_client import LLMResult


client = TestClient(app)


@pytest.fixture(autouse=True)
def enable_sample_provider_for_funding_tests(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.tools.funding_investment import grant_search_tool

    monkeypatch.setattr(
        grant_search_tool,
        "settings",
        grant_search_tool.settings.__class__(
            **{
                **grant_search_tool.settings.__dict__,
                "enable_sample_provider": True,
            }
        ),
    )


def test_funding_investment_registry_statuses() -> None:
    response = client.get("/api/agents/registry")

    payload = response.json()
    funding_agents = {
        agent["id"]: agent["implementation_status"]
        for agent in payload["subagents"]
        if agent["manager_id"] == "funding_investment"
    }

    assert response.status_code == 200
    assert funding_agents["funding_investment_grant_matching"] == "implemented"
    assert funding_agents["funding_investment_notice_monitoring"] == "implemented"
    assert funding_agents["funding_investment_policy_loan_guarantee"] == "implemented"
    assert funding_agents["funding_investment_local_grant"] == "implemented"
    assert funding_agents["funding_investment_rd_grant_navigation"] == "implemented"
    assert funding_agents["funding_investment_investor_pitch"] == "implemented"
    assert funding_agents["funding_investment_valuation_termsheet"] == "implemented"


def test_grant_matching_needs_more_input_when_core_fields_missing() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_001",
            "project_id": "project_001",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_grant_matching",
            "inputs": {},
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"


def test_grant_matching_returns_completed_results_with_valid_inputs() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_001b",
            "project_id": "project_001",
            "business_type": "카페",
            "region": "서울 마포구",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_grant_matching",
            "inputs": {
                "founder_type": "예비창업자",
                "business_item": "홍대 테이크아웃 특화 카페 창업",
                "target_region": "서울",
                "funding_needed_min": 30000000,
                "funding_needed_max": 70000000,
                "startup_stage_detail": "사업계획 수립 중",
                "preferred_support_types": ["사업화"],
                "industry_keywords": ["카페", "창업"],
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert payload["findings"]
    assert payload["evidence"]
    finding_titles = {finding["title"] for finding in payload["findings"]}
    assert "지원대상 일치" in finding_titles
    assert "제외대상 경고" in finding_titles
    assert "제출서류 많은 후보" in finding_titles


def test_notice_monitoring_returns_completed_results_with_valid_inputs() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_001c",
            "project_id": "project_001",
            "business_type": "SaaS",
            "region": "서울 강남구",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_notice_monitoring",
            "inputs": {
                "monitor_keywords": ["창업", "TIPS", "사업화"],
                "target_region": "전국",
                "target_agencies": ["K-Startup", "중소벤처기업부"],
                "support_categories": ["R&D", "사업화"],
                "alert_frequency": "weekly",
                "max_results": 5,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert payload["findings"]
    assert payload["evidence"]
    finding_titles = {finding["title"] for finding in payload["findings"]}
    assert "신규 공고" in finding_titles
    assert "중요 공고" in finding_titles
    assert "준비서류 많은 공고" in finding_titles


def test_policy_loan_returns_expert_review_with_minimum_fields() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_002",
            "project_id": "project_001",
            "business_type": "온라인 쇼핑몰",
            "stage": "open_ready",
            "region": "경기 성남시",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_policy_loan_guarantee",
            "inputs": {
                "founder_type": "개인사업자",
                "business_item": "친환경 생활용품 온라인 쇼핑몰",
                "loan_purpose": "운전자금",
                "funding_needed_amount": 50000000,
                "tax_arrears": False,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_expert_review"
    assert payload["evidence"]


def test_local_grant_returns_completed_results_with_valid_region() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_003",
            "project_id": "project_001",
            "business_type": "카페",
            "region": "서울 마포구",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_local_grant",
            "inputs": {
                "founder_type": "예비창업자",
                "business_item": "홍대 테이크아웃 특화 카페 창업",
                "target_region": "서울",
                "startup_stage_detail": "사업계획 수립 중",
                "preferred_support_types": ["사업화"],
                "industry_keywords": ["카페", "창업"],
                "search_limit": 5,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert payload["findings"]


def test_local_grant_needs_more_input_without_region() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_004",
            "project_id": "project_001",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_local_grant",
            "inputs": {
                "business_item": "지역 지원사업 탐색",
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"


def test_rd_grant_navigation_returns_completed_results_for_saas_signal() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_005",
            "project_id": "project_001",
            "business_type": "SaaS",
            "stage": "mvp",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_rd_grant_navigation",
            "active_playbooks": ["saas"],
            "inputs": {
                "business_item": "AI 업무 자동화 SaaS",
                "research_area": "AI RAG workflow automation",
                "industry_keywords": ["AI", "SaaS", "자동화"],
                "startup_stage_detail": "MVP",
                "support_categories": ["R&D"],
                "target_agencies": ["K-Startup"],
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert payload["findings"]


def test_rd_grant_navigation_needs_more_input_when_research_info_missing() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_006",
            "project_id": "project_001",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_rd_grant_navigation",
            "inputs": {
                "business_item": "기술 창업",
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"


def test_investor_pitch_returns_completed_results_with_valid_inputs() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_007",
            "project_id": "project_001",
            "business_type": "SaaS",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_investor_pitch",
            "active_playbooks": ["saas"],
            "inputs": {
                "business_item": "AI 업무 자동화 SaaS",
                "fundraising_stage": "Seed",
                "target_customer": "중소기업 운영팀",
                "traction_summary": "유료 파일럿 3곳 진행 중",
                "monthly_revenue": 5000000,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "completed"
    assert payload["findings"]
    assert payload["evidence"]


def test_investor_pitch_needs_more_input_when_core_fields_missing() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_008",
            "project_id": "project_001",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_investor_pitch",
            "inputs": {
                "business_item": "투자 유치 준비",
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"


def test_investor_pitch_includes_llm_comment_when_enabled(monkeypatch) -> None:
    from app.agents.subagents.funding_investment import common as funding_common

    monkeypatch.setattr(
        funding_common.llm_client,
        "complete",
        lambda **kwargs: LLMResult(
            content="문제-고객-지표 흐름으로 1분 피치를 구성하고, 유료 전환 근거를 먼저 제시하세요.",
            model="test-model",
            provider="test-provider",
        ),
    )

    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_007_llm",
            "project_id": "project_001",
            "business_type": "SaaS",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_investor_pitch",
            "active_playbooks": ["saas"],
            "inputs": {
                "use_llm": True,
                "business_item": "AI 업무 자동화 SaaS",
                "fundraising_stage": "Seed",
                "target_customer": "중소기업 운영팀",
                "traction_summary": "유료 파일럿 3곳 진행 중",
                "monthly_revenue": 5000000,
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert payload["status"] == "completed"
    assert any(finding["title"] == "LLM 피치 코멘트" for finding in payload["findings"])
    assert any(evidence["id"] == "ev_investor_llm" for evidence in payload["evidence"])


def test_valuation_termsheet_returns_expert_review_with_valid_inputs() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_009",
            "project_id": "project_001",
            "business_type": "SaaS",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_valuation_termsheet",
            "active_playbooks": ["saas"],
            "inputs": {
                "fundraising_stage": "Seed",
                "target_raise_amount": 1000000000,
                "pre_money_valuation": 4000000000,
                "current_founder_equity": 80,
                "option_pool_percent": 10,
                "liquidation_preference": "1x non-participating",
                "anti_dilution": "weighted average",
                "board_terms": "1 seat investor, 2 seats founders",
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_expert_review"
    assert payload["findings"]
    assert payload["evidence"]


def test_grant_matching_includes_llm_comment_when_enabled(monkeypatch) -> None:
    from app.agents.subagents.funding_investment import common as funding_common

    monkeypatch.setattr(
        funding_common.llm_client,
        "complete",
        lambda **kwargs: LLMResult(
            content="상위 후보 1건을 먼저 검토하고, 지원대상과 제출서류 적합성을 우선 확인하세요.",
            model="test-model",
            provider="test-provider",
        ),
    )

    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_001_llm",
            "project_id": "project_001",
            "business_type": "카페",
            "region": "서울 마포구",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_grant_matching",
            "inputs": {
                "use_llm": True,
                "founder_type": "예비창업자",
                "business_item": "홍대 테이크아웃 특화 카페 창업",
                "target_region": "서울",
                "funding_needed_min": 30000000,
                "funding_needed_max": 70000000,
                "startup_stage_detail": "사업계획 수립 중",
                "preferred_support_types": ["사업화"],
                "industry_keywords": ["카페", "창업"],
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert payload["status"] == "completed"
    assert any(finding["title"] == "LLM 추천 해설" for finding in payload["findings"])
    assert any(evidence["id"] == "ev_grant_llm" for evidence in payload["evidence"])


def test_rd_grant_navigation_includes_llm_comment_when_enabled(monkeypatch) -> None:
    from app.agents.subagents.funding_investment import common as funding_common

    monkeypatch.setattr(
        funding_common.llm_client,
        "complete",
        lambda **kwargs: LLMResult(
            content="기술형 신호가 뚜렷하므로 상위 R&D 후보부터 보고, 신청 전 연구개발 범위의 구체성을 점검하세요.",
            model="test-model",
            provider="test-provider",
        ),
    )

    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_005_llm",
            "project_id": "project_001",
            "business_type": "SaaS",
            "stage": "mvp",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_rd_grant_navigation",
            "active_playbooks": ["saas"],
            "inputs": {
                "use_llm": True,
                "business_item": "AI 업무 자동화 SaaS",
                "research_area": "AI RAG workflow automation",
                "industry_keywords": ["AI", "SaaS", "자동화"],
                "startup_stage_detail": "MVP",
                "support_categories": ["R&D"],
                "target_agencies": ["K-Startup"],
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert payload["status"] == "completed"
    assert any(finding["title"] == "LLM R&D 코멘트" for finding in payload["findings"])
    assert any(evidence["id"] == "ev_rd_llm" for evidence in payload["evidence"])


def test_valuation_termsheet_needs_more_input_without_core_fields() -> None:
    response = client.post(
        "/api/agents/run",
        json={
            "request_id": "req_funding_test_010",
            "project_id": "project_001",
            "manager_id": "funding_investment",
            "agent_id": "funding_investment_valuation_termsheet",
            "inputs": {
                "fundraising_stage": "Seed",
            },
        },
    )

    payload = response.json()
    assert response.status_code == 200
    assert_agent_contract_response(payload)
    assert payload["status"] == "needs_more_input"
