import pytest

from app.agents.runner import get_agent_implementation_status, run_agent
from app.agents.domain_managers import marketing_gtm as marketing_gtm_manager_module
from app.agents.domain_managers import operations_it as operations_it_manager_module
from app.agents.domain_managers.marketing_gtm import MarketingGtmManager
from app.agents.domain_managers.operations_it import OperationsItManager
from app.agents.domain_managers.people_labor import PeopleLaborManager
from app.agents.domain_managers import people_labor as people_labor_manager_module
from app.agents.subagents.marketing_gtm import (
    brand_identity as marketing_brand_identity,
)
from app.agents.subagents.marketing_gtm import (
    content_seo as marketing_content_seo,
)
from app.agents.subagents.marketing_gtm import growth_crm as marketing_growth_crm
from app.agents.subagents.marketing_gtm import (
    performance_marketing as marketing_performance_marketing,
)
from app.agents.subagents.marketing_gtm import strategy as marketing_gtm_strategy
from app.agents.subagents.operations_it import (
    inventory_supplier as operations_inventory_supplier,
)
from app.agents.subagents.operations_it import pos_kiosk_cs as operations_pos_kiosk_cs
from app.agents.subagents.operations_it import sop_process as operations_sop_process
from app.agents.subagents.people_labor import (
    contract_insurance,
    hr_compliance_classification,
    org_jd,
    recruiting_sourcing,
)
from app.schemas.agent_contract import AgentRunRequest
from agent_contract_assertions import assert_agent_contract_response


DOCUMENT_REPORT_CASES = [
    (
        "document_report_business_plan_application",
        {
            "document_type": "지원사업 신청서",
            "audience": "평가위원",
            "purpose": "초기창업패키지 신청",
            "key_evidence": ["고객 인터뷰", "시장 규모 가정", "MVP 실행계획"],
        },
    ),
    (
        "document_report_ir_pitch_deck",
        {
            "audience": "초기 투자자",
            "startup_stage": "seed",
            "traction": "파일럿 고객 3곳",
            "funding_goal": "제품 개발과 초기 영업",
        },
    ),
    (
        "document_report_final_onepager_qa",
        {
            "report_type": "상담 최종 요약",
            "audience": "창업자",
            "included_results": ["시장검증", "GTM", "운영 SOP"],
            "decision_context": "오픈 전 우선순위 결정",
        },
    ),
]

GROWTH_RISK_CASES = [
    (
        "growth_risk_kpi_performance",
        {
            "goal": "월 반복 매출 성장",
            "metric": "MRR",
            "current_value": 1000000,
            "target_value": 3000000,
            "review_cadence": "매주",
        },
    ),
    (
        "growth_risk_data_dashboard",
        {
            "data_sources": ["결제 데이터", "웹 분석", "CRM"],
            "metrics": ["MRR", "전환율", "이탈률"],
            "dashboard_owner": "대표",
            "refresh_cycle": "주 1회",
        },
    ),
    (
        "growth_risk_scale_crisis",
        {
            "scale_goal": "2호점 확장",
            "bottleneck": "운영 매뉴얼 미흡",
            "crisis_signal": "현금흐름 3개월 미만",
            "decision_rule": "월 BEP 3개월 연속 달성 후 확장",
        },
    ),
]

OPERATIONS_IT_CASES = [
    (
        "operations_it_sop_process",
        {
            "operation_type": "예약제 서비스",
            "opening_tasks": ["예약 확인", "공간 점검"],
            "closing_tasks": ["매출 확인", "청소"],
            "quality_check": "고객 응대와 청결 상태",
        },
    ),
    (
        "operations_it_inventory_supplier",
        {
            "inventory_items": ["원두", "우유", "컵"],
            "order_cycle": "주 2회",
            "suppliers": ["A 공급처", "B 공급처"],
            "waste_risk": "유통기한 임박 재고",
        },
    ),
    (
        "operations_it_pos_kiosk_cs",
        {
            "tools": ["POS", "예약 관리", "리뷰 관리"],
            "order_flow": "예약 후 현장 결제",
            "cs_channel": "카카오 채널",
            "review_process": "방문 다음 날 리뷰 요청",
        },
    ),
]

MARKETING_GTM_CASES = [
    (
        "marketing_gtm_strategy",
        {
            "target_customer": "초기 B2B 고객",
            "channel": "아웃바운드 세일즈",
            "offer": "업무 자동화 시간 절감",
        },
    ),
    (
        "marketing_gtm_brand_identity",
        {
            "brand_name": "FlowDesk",
            "target_customer": "소규모 운영팀",
            "tone": "신뢰감 있고 실용적인",
            "differentiation": "반복 업무를 빠르게 자동화",
        },
    ),
    (
        "marketing_gtm_performance_marketing",
        {
            "target_customer": "초기 B2B 고객",
            "channel": "검색 광고",
            "conversion_goal": "무료 상담 신청",
            "monthly_ad_budget": 1000000,
        },
    ),
    (
        "marketing_gtm_content_seo",
        {
            "target_customer": "소상공인 대표",
            "content_topic": "예약 업무 자동화",
            "keyword": "예약 관리 자동화",
            "cadence": "주 2회",
        },
    ),
    (
        "marketing_gtm_growth_crm",
        {
            "customer_segment": "무료 체험 사용자",
            "funnel_stage": "활성화",
            "crm_channel": "이메일",
            "retention_goal": "첫 7일 내 핵심 기능 사용",
        },
    ),
]

PEOPLE_LABOR_CASES = [
    (
        "people_labor_org_jd",
        {
            "founder_role": "대표가 직접 초기 운영",
            "planned_roles": ["운영 매니저", "파트타이머"],
        },
        "completed",
    ),
    (
        "people_labor_recruiting_sourcing",
        {
            "role": "파트타이머",
            "employment_type": "part_time",
            "required_skills": ["고객응대", "POS"],
        },
        "completed",
    ),
    (
        "people_labor_contract_insurance",
        {
            "employment_type": "part_time",
            "weekly_hours": 20,
            "hourly_wage": 12000,
        },
        "needs_expert_review",
    ),
    (
        "people_labor_hr_compliance_classification",
        {
            "worker_type": "freelancer",
            "fixed_schedule": True,
            "work_location_controlled": True,
            "uses_company_tools": True,
            "can_substitute": False,
        },
        "needs_expert_review",
    ),
]


@pytest.mark.parametrize(("agent_id", "inputs", "expected_status"), PEOPLE_LABOR_CASES)
def test_people_labor_subagents_return_contract_response(
    agent_id: str, inputs: dict, expected_status: str
) -> None:
    response = run_agent(
        AgentRunRequest(
            request_id=f"req_{agent_id}",
            project_id="project_001",
            business_type="cafe",
            stage="pre_open",
            manager_id="people_labor",
            agent_id=agent_id,
            inputs=inputs,
        )
    )

    payload = response.model_dump()
    assert_agent_contract_response(payload)
    assert payload["request_id"] == f"req_{agent_id}"
    assert payload["status"] == expected_status
    assert payload["summary"]
    assert payload["findings"]
    assert payload["risks"]
    assert payload["next_actions"]


@pytest.mark.parametrize(
    ("agent_id", "_inputs", "_expected_status"), PEOPLE_LABOR_CASES
)
def test_people_labor_subagents_are_registered_as_implemented(
    agent_id: str, _inputs: dict, _expected_status: str
) -> None:
    assert get_agent_implementation_status("people_labor", agent_id) == "implemented"


def test_people_labor_manager_discovers_subagent_manifests() -> None:
    manager = PeopleLaborManager()
    manifests = manager.list_subagent_manifests()
    manifest_ids = {manifest["agent_id"] for manifest in manifests}

    assert manifest_ids == manager.supported_agent_ids
    for manifest in manifests:
        assert manifest["name"]
        assert manifest["description"]
        assert manifest["use_when"]
        assert manifest["input_schema"]
        assert manifest["outputs"]
        assert manifest["handoff"]


def test_people_labor_manager_plans_subagents_by_rules() -> None:
    manager = PeopleLaborManager()

    plan = manager.plan_subagents_from_message(
        message="빵집 창업하려는데 사람은 몇 명 필요하고 알바 계약이랑 4대보험은 어떻게 해야 해?",
        inputs={"business_type": "빵집"},
    )

    assert plan["routing_mode"] == "rules"
    assert plan["selected_agents"] == [
        "people_labor_org_jd",
        "people_labor_recruiting_sourcing",
        "people_labor_contract_insurance",
    ]


def test_people_labor_manager_plans_subagents_by_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "routing profile" in user_prompt
            assert "description" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": (
                        '{"selected_agents": ['
                        '"people_labor_org_jd", '
                        '"people_labor_contract_insurance", '
                        '"not_allowed_agent"'
                        '], "reason": "필요 인력과 계약을 함께 묻고 있습니다.", '
                        '"confidence": 0.88}'
                    )
                },
            )()

    monkeypatch.setattr(people_labor_manager_module, "llm_client", FakeLLMClient())
    manager = PeopleLaborManager()

    plan = manager.plan_subagents_from_message(
        message="카페 창업인데 몇 명이 필요하고 계약은 어떻게 해야 해?",
        inputs={},
        use_llm=True,
    )

    assert plan["routing_mode"] == "llm"
    assert plan["selected_agents"] == [
        "people_labor_org_jd",
        "people_labor_contract_insurance",
    ]
    assert plan["confidence"] == 0.88


def test_people_labor_manager_falls_back_when_llm_plan_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            return type("FakeLLMResult", (), {"content": "not json"})()

    monkeypatch.setattr(people_labor_manager_module, "llm_client", FakeLLMClient())
    manager = PeopleLaborManager()

    plan = manager.plan_subagents_from_message(
        message="프리랜서로 계약해도 되는지 근로자성이 걱정돼",
        inputs={},
        use_llm=True,
    )

    assert plan["routing_mode"] == "rules_fallback"
    assert plan["selected_agents"] == ["people_labor_hr_compliance_classification"]
    assert "fallback" in str(plan["reason"])


def test_people_labor_manager_returns_empty_plan_for_unrelated_question() -> None:
    manager = PeopleLaborManager()

    plan = manager.plan_subagents_from_message(
        message="오늘 저녁 메뉴 추천해줘",
        inputs={
            "stage": "pre_open",
            "user_message": "오늘 저녁 메뉴 추천해줘",
            "use_llm": True,
        },
    )

    assert plan["routing_mode"] == "rules"
    assert plan["selected_agents"] == []
    assert plan["confidence"] == 0.0


def test_people_labor_manager_accepts_empty_llm_plan_for_unrelated_question(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "빈 배열" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": (
                        '{"selected_agents": [], '
                        '"reason": "인력·조직·노무 도메인 질문이 아닙니다.", '
                        '"confidence": 0.0}'
                    )
                },
            )()

    monkeypatch.setattr(people_labor_manager_module, "llm_client", FakeLLMClient())
    manager = PeopleLaborManager()

    plan = manager.plan_subagents_from_message(
        message="오늘 저녁 메뉴 추천해줘",
        inputs={"stage": "pre_open", "user_message": "오늘 저녁 메뉴 추천해줘"},
        use_llm=True,
    )

    assert plan["routing_mode"] == "llm"
    assert plan["selected_agents"] == []
    assert plan["confidence"] == 0.0


def test_people_labor_org_jd_returns_staffing_scenarios_for_bakery() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_org_jd_bakery",
            project_id="project_001",
            business_type="빵집",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_org_jd",
            inputs={
                "founder_role": "대표가 직접 제빵과 품질관리를 담당",
                "production_type": "직접 제조",
                "opening_hours": "주 6일, 08:00-20:00",
                "team_size": 1,
                "monthly_people_budget": 3500000,
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "외식·카페형" in payload["summary"]
    assert "최소 구성" in detail_text
    assert "권장 구성" in detail_text
    assert "확장 구성" in detail_text
    assert "매장·판매" in detail_text


def test_people_labor_org_jd_uses_explicit_startup_type_playbook() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_org_jd_saas",
            project_id="project_001",
            business_type="AI 기반 창업 컨설팅 SaaS",
            stage="idea",
            manager_id="people_labor",
            agent_id="people_labor_org_jd",
            inputs={
                "startup_type": "content_it",
                "founder_role": "대표가 고객 인터뷰와 초기 영업을 담당",
                "core_work": ["MVP 개발"],
                "team_size": 2,
                "monthly_people_budget": 6000000,
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "콘텐츠·IT형" in payload["summary"]
    assert "제품·기획 담당" in detail_text
    assert "개발 담당" in detail_text


def test_people_labor_org_jd_adds_ai_note_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "규칙 기반 인력 구성" in user_prompt
            assert "규칙 기반 JD 초안" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {"content": "대표는 품질 기준을 잡고 반복 응대는 첫 채용에서 위임하세요."},
            )()

    monkeypatch.setattr(org_jd, "llm_client", FakeLLMClient())

    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_org_jd_ai_note",
            project_id="project_001",
            business_type="베이커리 카페",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_org_jd",
            inputs={
                "use_llm": True,
                "founder_role": "대표가 제빵과 품질관리를 담당",
                "opening_hours": "주 6일 08:00-20:00",
                "team_size": 1,
                "monthly_people_budget": 3500000,
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "AI 조직설계·JD 보조 메모" in finding_titles
    assert "반복 응대" in detail_text


def test_people_labor_recruiting_sourcing_returns_channel_and_interview_plan_for_bakery() -> (
    None
):
    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_recruiting_bakery",
            project_id="project_001",
            business_type="빵집",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_recruiting_sourcing",
            inputs={
                "role": "판매·포장 파트타이머",
                "employment_type": "part_time",
                "region": "서울 마포구",
                "required_skills": ["고객응대", "포장", "POS"],
                "schedule": "평일 오후와 주말 피크타임",
                "compensation_range": "시급 12000원",
                "urgency": "오픈 3주 전",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    next_actions = "\n".join(action["title"] for action in payload["next_actions"])
    assert payload["status"] == "completed"
    assert "파트타임·현장 응대형" in payload["summary"]
    assert "채용 채널" in detail_text
    assert "공고 제목" in detail_text
    assert "면접 질문" in detail_text
    assert "근로계약·4대보험" in next_actions


def test_people_labor_recruiting_sourcing_classifies_video_editor_as_creative() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_recruiting_video_editor",
            project_id="project_001",
            business_type="유튜버",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_recruiting_sourcing",
            inputs={
                "role": "동영상편집",
                "employment_type": "part_time",
                "region": "서울 마포구",
                "required_skills": ["편집툴", "창의성", "센스"],
                "schedule": "평일 오후와 주말 피크타임",
                "compensation_range": "시급 22000원",
                "urgency": "업로드 24시간 전",
                "hiring_goal": "24시간 이내의 빠른 편집",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "콘텐츠·크리에이티브형" in payload["summary"]
    assert "포트폴리오" in detail_text
    assert "샘플 편집" in detail_text
    assert "POS" not in detail_text
    assert "매장 안내문" not in detail_text


def test_people_labor_recruiting_sourcing_uses_explicit_startup_type_playbook() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_recruiting_commerce_operator",
            project_id="project_001",
            business_type="반려동물용품 쇼핑몰",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_recruiting_sourcing",
            inputs={
                "startup_type": "online_commerce",
                "role": "운영·CS 담당",
                "employment_type": "full_time",
                "region": "서울 성동구",
                "required_skills": ["주문 처리", "CS", "반품 응대"],
                "schedule": "평일 10:00-19:00",
                "compensation_range": "월 260만원",
                "hiring_goal": "오픈 전 주문·배송 운영 안정화",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "커머스 운영형" in payload["summary"]
    assert "온라인 커머스형" in detail_text
    assert "주문·배송·반품" in detail_text
    assert "이커머스 운영·MD" in detail_text


def test_people_labor_recruiting_sourcing_adds_ai_note_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "채용 유형" in user_prompt
            assert "규칙 기반 공고 초안" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {"content": "첫 문장은 근무시간과 피크타임 역할을 명확히 써야 합니다."},
            )()

    monkeypatch.setattr(recruiting_sourcing, "llm_client", FakeLLMClient())

    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_recruiting_ai_note",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_recruiting_sourcing",
            inputs={
                "use_llm": True,
                "role": "카운터 파트타이머",
                "employment_type": "part_time",
                "region": "서울 마포구",
                "required_skills": ["고객응대", "POS"],
                "schedule": "평일 오후와 주말 피크타임",
                "compensation_range": "시급 12000원",
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "AI 채용 실행 보조 메모" in finding_titles
    assert "피크타임 역할" in detail_text


def test_people_labor_contract_insurance_reviews_part_time_labor_conditions() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_contract_part_time_detail",
            project_id="project_001",
            business_type="빵집",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_contract_insurance",
            inputs={
                "employment_type": "part_time",
                "weekly_hours": 20,
                "daily_hours": 5,
                "weekly_days": 4,
                "hourly_wage": 12000,
                "work_schedule": "월/수/금/토 13:00-18:00",
                "break_minutes": 30,
                "contract_period": "3개월",
                "business_employee_count": 2,
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    evidence_ids = {evidence["id"] for evidence in payload["evidence"]}
    assert payload["status"] == "needs_expert_review"
    assert "주휴수당" in detail_text
    assert "4대보험" in detail_text
    assert "30분" in detail_text
    assert "12,000원" in detail_text
    assert "ev_minimum_wage_2026" in evidence_ids
    assert "ev_easylaw_social_insurance" in evidence_ids


def test_people_labor_contract_insurance_flags_below_minimum_wage() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_contract_below_minimum_wage",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_contract_insurance",
            inputs={
                "employment_type": "part_time",
                "weekly_hours": 16,
                "daily_hours": 4,
                "hourly_wage": 10000,
                "break_minutes": 0,
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    risk_text = "\n".join(risk["description"] for risk in payload["risks"])
    assert payload["status"] == "needs_expert_review"
    assert "최저임금 10,320원보다 낮아" in detail_text
    assert "휴게시간 0분" in detail_text
    assert "최저임금" in risk_text


def test_people_labor_contract_insurance_uses_labor_rule_data() -> None:
    rules = contract_insurance._load_labor_rules()
    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_contract_rule_data",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_contract_insurance",
            inputs={
                "employment_type": "part_time",
                "weekly_hours": 14,
                "daily_hours": 3,
                "hourly_wage": rules["minimum_wage"]["hourly"],
                "break_minutes": 0,
                "insurance_status": "미신고",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    evidence_checked_at = {evidence["checked_at"] for evidence in payload["evidence"]}
    assert f"{rules['year']}년 최저임금" in detail_text
    assert rules["weekly_holiday"]["below_threshold_message"] in detail_text
    assert str(rules["checked_at"]) in evidence_checked_at


def test_people_labor_contract_insurance_adds_ai_source_review_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "공식 출처 발췌" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": "최신 기준 확인 결과: 공식 출처 기준으로 최저임금과 4대보험 확인이 필요합니다."
                },
            )()

    monkeypatch.setattr(
        contract_insurance,
        "_fetch_official_source_bundle",
        lambda: "[고용노동부]\n발췌: 2026년 최저임금 시간급 10,320원",
    )
    monkeypatch.setattr(contract_insurance, "llm_client", FakeLLMClient())

    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_contract_ai_review",
            project_id="project_001",
            business_type="빵집",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_contract_insurance",
            inputs={
                "use_llm": True,
                "employment_type": "part_time",
                "weekly_hours": 20,
                "daily_hours": 5,
                "hourly_wage": 12000,
                "break_minutes": 30,
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "needs_expert_review"
    assert "AI 공식 출처 검토 메모" in finding_titles
    assert "최신 기준 확인 결과" in detail_text


def test_people_labor_hr_compliance_flags_freelancer_worker_status_risk() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_hr_compliance_high_risk",
            project_id="project_001",
            business_type="유튜버",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_hr_compliance_classification",
            inputs={
                "worker_type": "freelancer",
                "role": "동영상 편집자",
                "contract_name": "프리랜서 용역계약",
                "fixed_schedule": True,
                "work_location_controlled": True,
                "uses_company_tools": True,
                "can_substitute": False,
                "exclusive_relationship": True,
                "payment_type": "monthly_fixed",
                "supervision_level": "high",
                "work_result_based": False,
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "needs_expert_review"
    assert "고정 근무시간" in detail_text
    assert "강한 지휘·감독" in detail_text
    assert "근로계약 전환" in detail_text
    assert "계약 명칭보다 실제" in detail_text


def test_people_labor_hr_compliance_recognizes_independent_business_signals() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_hr_compliance_low_risk",
            project_id="project_001",
            business_type="유튜버",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_hr_compliance_classification",
            inputs={
                "worker_type": "freelancer",
                "role": "동영상 편집자",
                "contract_name": "영상 편집 외주계약",
                "fixed_schedule": False,
                "work_location_controlled": False,
                "uses_company_tools": False,
                "uses_own_tools": True,
                "can_substitute": True,
                "exclusive_relationship": False,
                "payment_type": "project_based",
                "supervision_level": "low",
                "work_result_based": True,
                "has_multiple_clients": True,
                "sets_own_price": True,
                "bears_profit_loss": True,
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "성과물 중심 계약" in detail_text
    assert "복수 고객 보유" in detail_text
    assert "근로자성 리스크가 낮게" in detail_text


def test_people_labor_hr_compliance_uses_worker_status_rule_data() -> None:
    rules = hr_compliance_classification._load_worker_status_rules()
    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_hr_compliance_rule_data",
            project_id="project_001",
            business_type="콘텐츠 제작",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_hr_compliance_classification",
            inputs={
                "worker_type": "freelancer",
                "contract_name": "콘텐츠 제작 외주계약",
                "work_result_based": True,
                "can_substitute": True,
                "has_multiple_clients": True,
                "uses_own_tools": True,
                "sets_own_price": True,
                "bears_profit_loss": True,
                "payment_type": "project_based",
                "supervision_level": "low",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    evidence_checked_at = {evidence["checked_at"] for evidence in payload["evidence"]}
    assert rules["recommendations"]["low"] in detail_text
    assert rules["independence_signals"][0]["label"] in detail_text
    assert str(rules["checked_at"]) in evidence_checked_at


def test_people_labor_hr_compliance_adds_ai_source_review_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "공식 출처 발췌" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": "핵심 판단 기준: 계약 명칭보다 실제 지휘·감독과 종속성이 중요합니다."
                },
            )()

    monkeypatch.setattr(
        hr_compliance_classification,
        "_fetch_official_source_bundle",
        lambda: "[근로기준법]\n발췌: 근로자란 임금을 목적으로 근로를 제공하는 사람",
    )
    monkeypatch.setattr(
        hr_compliance_classification,
        "llm_client",
        FakeLLMClient(),
    )

    response = run_agent(
        AgentRunRequest(
            request_id="req_people_labor_hr_compliance_ai_review",
            project_id="project_001",
            business_type="유튜버",
            stage="pre_open",
            manager_id="people_labor",
            agent_id="people_labor_hr_compliance_classification",
            inputs={
                "use_llm": True,
                "worker_type": "freelancer",
                "fixed_schedule": True,
                "work_location_controlled": True,
                "uses_company_tools": True,
                "can_substitute": False,
                "payment_type": "monthly_fixed",
                "supervision_level": "high",
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "AI 공식 출처 검토 메모" in finding_titles
    assert "계약 명칭보다 실제" in detail_text


@pytest.mark.parametrize(("agent_id", "inputs"), MARKETING_GTM_CASES)
def test_marketing_gtm_subagents_return_contract_response(
    agent_id: str, inputs: dict
) -> None:
    response = run_agent(
        AgentRunRequest(
            request_id=f"req_{agent_id}",
            project_id="project_001",
            business_type="saas",
            stage="idea",
            manager_id="marketing_gtm",
            agent_id=agent_id,
            inputs=inputs,
        )
    )

    payload = response.model_dump()
    assert_agent_contract_response(payload)
    assert payload["request_id"] == f"req_{agent_id}"
    assert payload["status"] == "completed"
    assert payload["summary"]
    assert payload["findings"]
    assert payload["risks"]
    assert payload["next_actions"]


@pytest.mark.parametrize(("agent_id", "_inputs"), MARKETING_GTM_CASES)
def test_marketing_gtm_subagents_are_registered_as_implemented(
    agent_id: str, _inputs: dict
) -> None:
    assert get_agent_implementation_status("marketing_gtm", agent_id) == "implemented"


def test_marketing_gtm_manager_discovers_subagent_manifests() -> None:
    manager = MarketingGtmManager()
    manifests = manager.list_subagent_manifests()
    manifest_ids = {manifest["agent_id"] for manifest in manifests}

    assert manifest_ids == manager.supported_agent_ids
    for manifest in manifests:
        assert manifest["name"]
        assert manifest["description"]
        assert manifest["use_when"]
        assert manifest["routing_keywords"]
        assert manifest["input_schema"]
        assert manifest["outputs"]
        assert manifest["handoff"]


def test_marketing_gtm_manager_plans_subagents_by_rules() -> None:
    manager = MarketingGtmManager()

    plan = manager.plan_subagents_from_message(
        message="카페 오픈 전에 브랜드 메시지랑 인스타 콘텐츠, 광고, 재방문 쿠폰까지 계획하고 싶어",
        inputs={"business_type": "카페"},
    )

    assert plan["routing_mode"] == "rules"
    assert plan["selected_agents"] == [
        "marketing_gtm_strategy",
        "marketing_gtm_brand_identity",
        "marketing_gtm_performance_marketing",
        "marketing_gtm_content_seo",
        "marketing_gtm_growth_crm",
    ]


def test_marketing_gtm_manager_plans_subagents_by_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "routing profile" in user_prompt
            assert "description" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": (
                        '{"selected_agents": ['
                        '"marketing_gtm_strategy", '
                        '"marketing_gtm_content_seo", '
                        '"not_allowed_agent"'
                        '], "reason": "출시 전략과 콘텐츠가 필요합니다.", '
                        '"confidence": 0.86}'
                    )
                },
            )()

    monkeypatch.setattr(marketing_gtm_manager_module, "llm_client", FakeLLMClient())
    manager = MarketingGtmManager()

    plan = manager.plan_subagents_from_message(
        message="SaaS 출시 전략과 콘텐츠를 같이 잡고 싶어",
        inputs={},
        use_llm=True,
    )

    assert plan["routing_mode"] == "llm"
    assert plan["selected_agents"] == [
        "marketing_gtm_strategy",
        "marketing_gtm_content_seo",
    ]
    assert plan["confidence"] == 0.86


def test_marketing_gtm_manager_falls_back_when_llm_plan_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            return type("FakeLLMResult", (), {"content": "not json"})()

    monkeypatch.setattr(marketing_gtm_manager_module, "llm_client", FakeLLMClient())
    manager = MarketingGtmManager()

    plan = manager.plan_subagents_from_message(
        message="검색 광고 예산과 전환 목표를 잡고 싶어",
        inputs={},
        use_llm=True,
    )

    assert plan["routing_mode"] == "rules_fallback"
    assert plan["selected_agents"] == [
        "marketing_gtm_performance_marketing",
        "marketing_gtm_content_seo",
    ]
    assert "fallback" in str(plan["reason"])


def test_marketing_gtm_manager_routes_by_new_subagent_input_fields() -> None:
    manager = MarketingGtmManager()

    plan = manager.plan_subagents_from_message(
        inputs={
            "landing_page_status": "초안 있음",
            "retention_goal": "첫 구매 후 30일 내 재구매율 20%",
        }
    )

    assert plan["routing_mode"] == "rules"
    assert plan["selected_agents"] == [
        "marketing_gtm_performance_marketing",
        "marketing_gtm_growth_crm",
    ]


def test_marketing_gtm_manager_returns_empty_plan_for_unrelated_question() -> None:
    manager = MarketingGtmManager()

    plan = manager.plan_subagents_from_message(
        message="오늘 저녁 메뉴 추천해줘",
        inputs={
            "stage": "pre_open",
            "user_message": "오늘 저녁 메뉴 추천해줘",
            "use_llm": True,
        },
    )

    assert plan["routing_mode"] == "rules"
    assert plan["selected_agents"] == []
    assert plan["confidence"] == 0.0


def test_marketing_gtm_manager_accepts_empty_llm_plan_for_unrelated_question(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "빈 배열" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": (
                        '{"selected_agents": [], '
                        '"reason": "마케팅 도메인 질문이 아닙니다.", '
                        '"confidence": 0.0}'
                    )
                },
            )()

    monkeypatch.setattr(marketing_gtm_manager_module, "llm_client", FakeLLMClient())
    manager = MarketingGtmManager()

    plan = manager.plan_subagents_from_message(
        message="오늘 저녁 메뉴 추천해줘",
        inputs={"stage": "pre_open", "user_message": "오늘 저녁 메뉴 추천해줘"},
        use_llm=True,
    )

    assert plan["routing_mode"] == "llm"
    assert plan["selected_agents"] == []
    assert plan["confidence"] == 0.0


def test_marketing_gtm_strategy_classifies_local_offline_cafe() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_strategy_local_cafe",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_strategy",
            inputs={
                "target_customer": "근처 직장인과 주말 방문객",
                "channel": "인스타그램과 네이버 플레이스",
                "offer": "출근 전 빠르게 받을 수 있는 시그니처 커피와 디저트 세트",
                "launch_goal": "오픈 첫 달 단골 기반 만들기",
                "traction_goal": "네이버 플레이스 저장 100건과 쿠폰 사용 30건",
                "monthly_marketing_budget": 500000,
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "오프라인 로컬 매장형" in payload["summary"]
    assert "네이버 플레이스" in detail_text
    assert "오픈 전 콘텐츠" in detail_text
    assert "첫 실험" in detail_text
    assert payload["handoff"]["suggested_next_agent"] == "marketing_gtm_brand_identity"


def test_marketing_gtm_strategy_classifies_b2b_saas() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_strategy_b2b_saas",
            project_id="project_001",
            business_type="SaaS",
            stage="idea",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_strategy",
            inputs={
                "target_customer": "소규모 운영팀",
                "problem": "반복 업무에 시간이 많이 듦",
                "offer": "반복 업무 자동화로 주 5시간 절감",
                "channel": "아웃바운드 세일즈",
                "traction_goal": "파일럿 3곳 확보",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "B2B SaaS·업무도구형" in payload["summary"]
    assert "타깃 계정" in detail_text
    assert "데모" in detail_text
    assert "파일럿 3곳 확보" in detail_text
    assert payload["handoff"]["suggested_next_agent"] == "marketing_gtm_content_seo"


def test_marketing_gtm_strategy_adds_ai_note_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "GTM 유형" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {"content": "먼저 직장인 점심 고객의 첫 방문 전환을 검증하세요."},
            )()

    monkeypatch.setattr(marketing_gtm_strategy, "llm_client", FakeLLMClient())

    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_strategy_ai_note",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_strategy",
            inputs={
                "use_llm": True,
                "target_customer": "근처 직장인",
                "channel": "네이버 플레이스",
                "offer": "빠른 픽업 커피",
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "AI GTM 보조 메모" in finding_titles
    assert "첫 방문 전환" in detail_text


def test_marketing_gtm_brand_identity_builds_local_brand_message_hierarchy() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_brand_identity_local",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_brand_identity",
            inputs={
                "brand_name": "모닝브루",
                "target_customer": "출근 전 빠른 커피를 원하는 직장인",
                "problem": "아침 시간이 부족해 커피와 간식을 따로 사기 어렵다",
                "offer": "3분 안에 받을 수 있는 커피와 디저트 세트",
                "tone": "따뜻하지만 빠르고 실용적인",
                "differentiation": "픽업 동선과 대표 세트 메뉴가 명확함",
                "competitors": ["스타벅스", "동네 베이커리"],
                "brand_values": ["빠름", "신뢰", "따뜻함"],
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "로컬 경험·재방문형" in payload["summary"]
    assert "한 문장 소개" in [finding["title"] for finding in payload["findings"]]
    assert "메시지 계층" in [finding["title"] for finding in payload["findings"]]
    assert "3분 안에 받을 수 있는 커피와 디저트 세트" in detail_text
    assert "고객 문제" in detail_text
    assert "상표/IP 선행조사" in detail_text
    assert payload["handoff"]["suggested_next_manager"] == "legal_compliance"
    assert payload["handoff"]["suggested_next_agent"] == "legal_compliance_ip_check"


def test_marketing_gtm_brand_identity_builds_b2b_positioning() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_brand_identity_b2b",
            project_id="project_001",
            business_type="SaaS",
            stage="idea",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_brand_identity",
            inputs={
                "brand_name": "FlowDesk",
                "target_customer": "소규모 운영팀",
                "problem": "반복 업무에 시간이 많이 듦",
                "offer": "반복 업무 자동화로 주 5시간 절감",
                "differentiation": "도입 첫날 바로 쓰는 업무 템플릿",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    risk_text = "\n".join(risk["description"] for risk in payload["risks"])
    assert payload["status"] == "completed"
    assert "B2B 신뢰·성과형" in payload["summary"]
    assert "주 5시간 절감" in detail_text
    assert "파일럿 결과" in detail_text
    assert "상표권" in risk_text
    assert payload["confidence"]["score"] == 0.8


def test_marketing_gtm_brand_identity_suggests_names_for_billiards() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_brand_identity_billiards",
            project_id="project_001",
            business_type="당구장",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_brand_identity",
            inputs={
                "target_customer": "퇴근 후 가볍게 즐길 공간을 찾는 직장인",
                "offer": "쾌적한 테이블과 편한 예약 경험",
                "tone": "밝고 편안한",
                "differentiation": "초보자도 편하게 들어올 수 있는 깔끔한 분위기",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "로컬 경험·재방문형" in payload["summary"]
    assert "브랜드명 후보" in [finding["title"] for finding in payload["findings"]]
    assert "당구픽" in detail_text
    assert "당구모먼트" in detail_text
    assert "쾌적한 테이블과 편한 예약 경험" in detail_text
    assert "legal_compliance_ip_check" in detail_text


def test_marketing_gtm_strategy_classifies_reading_room_as_local_offline() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_strategy_reading_room",
            project_id="project_001",
            business_type="독서실",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_strategy",
            inputs={},
        )
    )

    payload = response.model_dump()
    assert payload["status"] == "completed"
    assert "오프라인 로컬 매장형" in payload["summary"]


def test_marketing_gtm_brand_identity_suggests_local_names_for_reading_room() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_brand_identity_reading_room",
            project_id="project_001",
            business_type="독서실",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_brand_identity",
            inputs={},
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "로컬 경험·재방문형" in payload["summary"]
    assert "독서픽" in detail_text
    assert "독서모먼트" in detail_text


def test_marketing_gtm_brand_identity_avoids_placeholder_copy_for_gacha_shop() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_brand_identity_gacha_shop",
            project_id="project_001",
            business_type="가챠숍",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_brand_identity",
            inputs={"brand_name": "브랜드명 미정"},
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "로컬 경험·재방문형" in payload["summary"]
    assert "가챠픽" in detail_text
    assert "타깃 고객 미정" not in detail_text
    assert "차별점 미정" not in detail_text
    assert "책임 범위" not in detail_text


def test_marketing_gtm_brand_identity_uses_llm_generation_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "placeholder" in system_prompt
            assert "가챠숍" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": (
                        '{"selected_name":"캡슐문",'
                        '"name_candidates":"캡슐문: 작은 문을 여는 느낌 / 픽토이: 고르는 재미 / 럭키캡: 운의 재미",'
                        '"positioning":"캡슐문은 캐릭터 굿즈를 가볍게 즐기는 고객에게 매번 다른 발견의 즐거움을 주는 브랜드입니다.",'
                        '"one_liner":"캡슐문은 오늘의 작은 행운을 뽑는 가챠 라이프스타일 숍입니다.",'
                        '"message_hierarchy":"1. 고객 문제: 새롭고 귀여운 굿즈를 부담 없이 찾고 싶다\\n2. 핵심 약속: 매번 다른 발견과 수집의 재미\\n3. 차별 근거: 보기 쉬운 진열과 테마 큐레이션\\n4. 신뢰 증거: 입고 소식과 리뷰\\n5. 행동 요청: 오늘의 캡슐 확인"}'
                    )
                },
            )()

    monkeypatch.setattr(marketing_brand_identity, "llm_client", FakeLLMClient())

    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_brand_identity_gacha_shop_llm",
            project_id="project_001",
            business_type="가챠숍",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_brand_identity",
            inputs={"brand_name": "브랜드명 미정", "use_llm": True},
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "캡슐문" in payload["summary"]
    assert "픽토이" in detail_text
    assert "작은 행운" in detail_text
    assert "타깃 고객 미정" not in detail_text


def test_marketing_gtm_brand_identity_llm_prompt_uses_user_message_business_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "코인노래방" in user_prompt
            assert "전문서비스 이름과 메시지를 만들지 마라" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": (
                        '{"selected_name":"코인싱",'
                        '"name_candidates":"코인싱: 짧고 직관적 / 싱포켓: 혼자 부르는 재미 / 오늘한곡: 즉흥 방문",'
                        '"positioning":"코인싱은 혼자 또는 친구와 짧게 노래하고 싶은 생활권 고객에게 부담 없는 노래 경험을 주는 브랜드입니다.",'
                        '"one_liner":"코인싱은 오늘 부르고 싶은 한 곡을 바로 시작하는 코인노래방입니다.",'
                        '"message_hierarchy":"1. 고객 문제: 노래방을 가볍게 즐길 곳이 필요하다\\n2. 핵심 약속: 짧고 편한 노래 경험\\n3. 차별 근거: 깨끗한 공간과 쉬운 이용\\n4. 신뢰 증거: 리뷰와 이용 안내\\n5. 행동 요청: 가까운 방 확인"}'
                    )
                },
            )()

    monkeypatch.setattr(marketing_brand_identity, "llm_client", FakeLLMClient())

    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_brand_identity_coin_karaoke_llm",
            project_id="project_001",
            business_type=None,
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_brand_identity",
            inputs={
                "user_message": "코인노래방을 하고 싶은데 이름이 뭐가 좋을까?",
                "brand_name": "브랜드명 미정",
                "use_llm": True,
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "코인싱" in payload["summary"]
    assert "코인노래방" in detail_text
    assert "Axiom" not in detail_text


def test_marketing_gtm_content_seo_uses_cafe_playbook_for_local_content() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_content_seo_cafe",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            active_playbooks=["cafe"],
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_content_seo",
            inputs={
                "target_customer": "근처 직장인",
                "content_topic": "출근 전 픽업 커피와 디저트 세트",
                "keyword": "마포역 테이크아웃 카페",
                "cadence": "주 3회",
                "channel": "네이버 플레이스와 인스타그램",
                "offer": "3분 안에 받을 수 있는 커피 세트",
                "conversion_goal": "네이버 플레이스 저장과 길찾기 클릭",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "로컬 매장 발견·방문형" in payload["summary"]
    assert "검색 의도 맵" in [finding["title"] for finding in payload["findings"]]
    assert "콘텐츠 캘린더" in [finding["title"] for finding in payload["findings"]]
    assert "근처 검색" in detail_text
    assert "네이버 플레이스 저장과 길찾기 클릭" in detail_text
    assert "적용 플레이북: `cafe`" in detail_text
    assert "상권분석 에이전트" in detail_text
    assert payload["handoff"]["suggested_next_agent"] == "marketing_gtm_growth_crm"


def test_marketing_gtm_content_seo_builds_academy_landing_message() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_content_seo_academy",
            project_id="project_001",
            business_type="학원",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_content_seo",
            inputs={
                "target_customer": "중학생 자녀를 둔 학부모",
                "content_topic": "중등 수학 내신 대비",
                "keyword": "마포 중등 수학학원",
                "cadence": "주 2회",
                "channel": "블로그와 네이버 플레이스",
                "offer": "4주 진단 수업으로 취약 단원을 찾는 프로그램",
                "conversion_goal": "무료 진단 상담 신청",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "교육 상담·신뢰형" in payload["summary"]
    assert "과목/대상 탐색" in detail_text
    assert "커리큘럼" in detail_text
    assert "무료 진단 상담 신청" in detail_text
    assert "적용 플레이북: `academy`" in detail_text
    assert "Growth & CRM 에이전트" in detail_text


def test_marketing_gtm_content_seo_adds_ai_note_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "Content & SEO 에이전트" in system_prompt
            assert "검색 의도" in user_prompt
            assert "랜딩 메시지" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {"content": "첫 제목은 출근 전 3분 픽업 커피 루틴으로 시작하세요."},
            )()

    monkeypatch.setattr(marketing_content_seo, "llm_client", FakeLLMClient())

    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_content_seo_ai_note",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            active_playbooks=["cafe"],
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_content_seo",
            inputs={
                "use_llm": True,
                "target_customer": "근처 직장인",
                "content_topic": "출근 전 픽업 커피",
                "keyword": "마포역 테이크아웃 카페",
                "cadence": "주 3회",
                "channel": "네이버 플레이스와 인스타그램",
                "offer": "3분 안에 받을 수 있는 커피 세트",
                "conversion_goal": "네이버 플레이스 저장",
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "AI 콘텐츠·SEO 보조 메모" in finding_titles
    assert "3분 픽업 커피" in detail_text


def test_marketing_gtm_performance_marketing_builds_local_ad_experiment() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_performance_local",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_performance_marketing",
            inputs={
                "target_customer": "근처 직장인",
                "channel": "네이버 플레이스 광고",
                "conversion_goal": "길찾기 클릭",
                "monthly_ad_budget": 600000,
                "target_cac": 15000,
                "average_order_value": 8000,
                "gross_margin_rate": 0.55,
                "landing_page_status": "네이버 플레이스 기본 정보 등록 완료",
                "tracking_events": ["플레이스 저장", "길찾기 클릭", "전화 클릭"],
                "experiment_duration_days": 14,
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "로컬 방문 전환형" in payload["summary"]
    assert "600,000원" in detail_text
    assert "학습비 300,000원" in detail_text
    assert "목표 CAC는 15,000원" in detail_text
    assert "월 최소 40건" in detail_text
    assert "플레이스 저장" in detail_text
    assert "길찾기 클릭" in detail_text
    assert "랜딩페이지 상태" in detail_text
    assert payload["handoff"]["suggested_next_agent"] == "marketing_gtm_content_seo"


def test_marketing_gtm_performance_marketing_builds_b2b_cac_and_events() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_performance_b2b",
            project_id="project_001",
            business_type="SaaS",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_performance_marketing",
            inputs={
                "target_customer": "소규모 운영팀 리더",
                "channel": "LinkedIn 데모 신청 광고",
                "conversion_goal": "데모 신청",
                "monthly_ad_budget": "120만원",
                "target_cac": "30000",
                "average_order_value": 300000,
                "gross_margin_rate": "70%",
                "landing_page_status": "데모 랜딩 초안 있음",
                "experiment_duration_days": 10,
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert payload["status"] == "completed"
    assert "B2B 리드 획득형" in payload["summary"]
    assert "1,200,000원" in detail_text
    assert "목표 CAC는 30,000원" in detail_text
    assert "월 최소 40건" in detail_text
    assert "허용 CAC는 약 210,000원" in detail_text
    assert "자료 다운로드/상담 신청/데모 신청" in detail_text
    assert "데모 CTA" in detail_text


def test_marketing_gtm_performance_marketing_adds_ai_note_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "Performance Marketing 에이전트" in system_prompt
            assert "규칙 기반 점검" in user_prompt
            assert "첫 실험" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {"content": "첫 소재는 점심 10분 픽업 메시지와 쿠폰 메시지를 비교하세요."},
            )()

    monkeypatch.setattr(
        marketing_performance_marketing, "llm_client", FakeLLMClient()
    )

    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_performance_ai_note",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_performance_marketing",
            inputs={
                "use_llm": True,
                "target_customer": "근처 직장인",
                "channel": "네이버 플레이스 광고",
                "conversion_goal": "길찾기 클릭",
                "monthly_ad_budget": 600000,
                "target_cac": 15000,
                "landing_page_status": "네이버 플레이스 기본 정보 등록 완료",
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "AI 퍼포먼스 마케팅 보조 메모" in finding_titles
    assert "쿠폰 메시지" in detail_text


def test_marketing_gtm_growth_crm_builds_local_revisit_review_loop() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_growth_crm_local",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_growth_crm",
            inputs={
                "customer_segment": "첫 방문 후 리뷰를 남기지 않은 고객",
                "funnel_stage": "첫 방문 이후 재방문",
                "crm_channel": "알림톡",
                "retention_goal": "14일 내 재방문율 20%",
                "review_goal": "사진 리뷰 30건",
                "coupon_offer": "7일 내 재방문 10% 쿠폰",
                "message_timing": "방문 다음 날 오전",
                "consent_status": "오프라인 주문 시 마케팅 수신 동의 수집 예정",
                "personal_data_used": ["휴대전화번호", "방문일", "쿠폰 사용 이력"],
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    risk_text = "\n".join(risk["description"] for risk in payload["risks"])
    assert payload["status"] == "completed"
    assert "로컬 재방문·리뷰형" in payload["summary"]
    assert "첫 방문 후 14일 내 재방문율" in detail_text
    assert "사진 리뷰 30건" in detail_text
    assert "7일 내 재방문 10% 쿠폰" in detail_text
    assert "휴대전화번호" in detail_text
    assert "legal_compliance_privacy_pipa" in detail_text
    assert "개인정보 수집·이용" in risk_text
    assert payload["handoff"]["suggested_next_manager"] == "legal_compliance"
    assert payload["handoff"]["suggested_next_agent"] == "legal_compliance_privacy_pipa"


def test_marketing_gtm_growth_crm_builds_saas_activation_email_flow() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_growth_crm_saas",
            project_id="project_001",
            business_type="SaaS",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_growth_crm",
            inputs={
                "customer_segment": "무료 체험 가입자",
                "funnel_stage": "온보딩과 핵심 기능 사용",
                "crm_channel": "이메일과 인앱 메시지",
                "retention_goal": "가입 후 7일 내 핵심 기능 사용률 50%",
                "review_goal": "활성 사용자 인터뷰 5건",
                "coupon_offer": "무료 체험 7일 연장",
                "message_timing": "가입 직후, D1, D7",
                "consent_status": "회원가입 약관과 마케팅 수신 동의 분리 예정",
                "personal_data_used": ["이메일", "로그인 기록", "기능 사용 이벤트"],
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    action_text = "\n".join(action["title"] for action in payload["next_actions"])
    assert payload["status"] == "completed"
    assert "SaaS 활성화·리텐션형" in payload["summary"]
    assert "가입 후 7일 내 핵심 기능 사용률" in detail_text
    assert "D1 핵심 행동 유도" in detail_text
    assert "무료 체험 7일 연장" in detail_text
    assert "마케팅 수신 동의" in detail_text
    assert "KPI·성과관리" in action_text
    assert payload["confidence"]["score"] == 0.8


def test_marketing_gtm_growth_crm_adds_ai_note_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "Growth & CRM 에이전트" in system_prompt
            assert "개인정보/PIPA handoff" in user_prompt
            assert "수신 동의" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {"content": "첫 메시지는 방문 다음 날 사진 리뷰와 7일 쿠폰을 분리해 보내세요."},
            )()

    monkeypatch.setattr(marketing_growth_crm, "llm_client", FakeLLMClient())

    response = run_agent(
        AgentRunRequest(
            request_id="req_marketing_gtm_growth_crm_ai_note",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="marketing_gtm",
            agent_id="marketing_gtm_growth_crm",
            inputs={
                "use_llm": True,
                "customer_segment": "첫 방문 고객",
                "funnel_stage": "첫 방문 이후 재방문",
                "crm_channel": "알림톡",
                "retention_goal": "14일 내 재방문율 20%",
                "review_goal": "사진 리뷰 30건",
                "coupon_offer": "7일 내 재방문 10% 쿠폰",
                "message_timing": "방문 다음 날 오전",
                "consent_status": "마케팅 수신 동의 수집 예정",
                "personal_data_used": ["휴대전화번호", "방문일"],
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "AI Growth·CRM 보조 메모" in finding_titles
    assert "7일 쿠폰" in detail_text


@pytest.mark.parametrize(("agent_id", "inputs"), OPERATIONS_IT_CASES)
def test_operations_it_subagents_return_contract_response(
    agent_id: str, inputs: dict
) -> None:
    response = run_agent(
        AgentRunRequest(
            request_id=f"req_{agent_id}",
            project_id="project_001",
            business_type="cafe",
            stage="pre_open",
            manager_id="operations_it",
            agent_id=agent_id,
            inputs=inputs,
        )
    )

    payload = response.model_dump()
    assert_agent_contract_response(payload)
    assert payload["request_id"] == f"req_{agent_id}"
    assert payload["status"] == "completed"
    assert payload["summary"]
    assert payload["findings"]
    assert payload["risks"]
    assert payload["next_actions"]


@pytest.mark.parametrize(("agent_id", "_inputs"), OPERATIONS_IT_CASES)
def test_operations_it_subagents_are_registered_as_implemented(
    agent_id: str, _inputs: dict
) -> None:
    assert get_agent_implementation_status("operations_it", agent_id) == "implemented"


def test_operations_it_manager_plans_subagents_by_rules() -> None:
    manager = OperationsItManager()

    plan = manager.plan_subagents_from_message(
        message="카페 오픈 전에 SOP 매뉴얼, 원두 재고 발주, POS 키오스크와 CS 리뷰 대응까지 정리하고 싶어",
        inputs={"business_type": "cafe"},
    )

    assert plan["routing_mode"] == "rules"
    assert plan["selected_agents"] == [
        "operations_it_sop_process",
        "operations_it_inventory_supplier",
        "operations_it_pos_kiosk_cs",
    ]


def test_operations_it_manager_routes_by_subagent_input_fields() -> None:
    manager = OperationsItManager()

    plan = manager.plan_subagents_from_message(
        inputs={
            "order_cycle": "주 2회",
            "review_process": "방문 다음 날 리뷰 요청",
        }
    )

    assert plan["routing_mode"] == "rules"
    assert plan["selected_agents"] == [
        "operations_it_inventory_supplier",
        "operations_it_pos_kiosk_cs",
    ]


def test_operations_it_manager_plans_subagents_by_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "routing profile" in user_prompt
            assert "description" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": (
                        '{"selected_agents": ['
                        '"operations_it_pos_kiosk_cs", '
                        '"operations_it_sop_process", '
                        '"not_allowed_agent"'
                        '], "reason": "도구와 SOP가 필요합니다.", '
                        '"confidence": 0.82}'
                    )
                },
            )()

    monkeypatch.setattr(operations_it_manager_module, "llm_client", FakeLLMClient())
    manager = OperationsItManager()

    plan = manager.plan_subagents_from_message(
        message="예약제 공방 운영에 맞는 예약 도구랑 SOP를 잡고 싶어",
        inputs={},
        use_llm=True,
    )

    assert plan["routing_mode"] == "llm"
    assert plan["selected_agents"] == [
        "operations_it_sop_process",
        "operations_it_pos_kiosk_cs",
    ]
    assert plan["confidence"] == 0.82


def test_operations_it_manager_falls_back_when_llm_plan_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            return type("FakeLLMResult", (), {"content": "not json"})()

    monkeypatch.setattr(operations_it_manager_module, "llm_client", FakeLLMClient())
    manager = OperationsItManager()

    plan = manager.plan_subagents_from_message(
        message="재고 발주 주기와 공급처 기준을 잡고 싶어",
        inputs={},
        use_llm=True,
    )

    assert plan["routing_mode"] == "rules_fallback"
    assert plan["selected_agents"] == ["operations_it_inventory_supplier"]
    assert "fallback" in str(plan["reason"])


def test_operations_it_manager_returns_empty_plan_for_unrelated_question() -> None:
    manager = OperationsItManager()

    plan = manager.plan_subagents_from_message(
        message="오늘 점심 메뉴 추천해줘",
        inputs={
            "stage": "pre_open",
            "user_message": "오늘 점심 메뉴 추천해줘",
            "use_llm": True,
        },
    )

    assert plan["routing_mode"] == "rules"
    assert plan["selected_agents"] == []
    assert plan["confidence"] == 0.0


def test_operations_it_sop_process_uses_food_cafe_playbook() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_operations_it_sop_process_food_cafe",
            project_id="project_001",
            business_type="베이커리 카페",
            stage="pre_open",
            manager_id="operations_it",
            agent_id="operations_it_sop_process",
            inputs={
                "operation_type": "매장과 포장 병행",
                "opening_tasks": ["쇼케이스 진열", "원두 세팅"],
                "closing_tasks": ["매출 마감", "냉장 재고 확인"],
                "quality_check": ["빵 진열 상태", "음료 맛"],
                "exception_flow": ["품절", "고객 클레임"],
                "owner": "점장",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "외식·카페형 운영 SOP" in detail_text
    assert "POS·배달앱·예약 채널 오픈" in detail_text
    assert "품절" in detail_text
    assert payload["handoff"]["suggested_next_agent"] == (
        "operations_it_inventory_supplier"
    )


def test_operations_it_sop_process_adds_ai_note_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "SOP" in system_prompt
            assert "재고·POS·CS" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": (
                        "오픈 전 체크리스트는 점장이 확인하고, 품절과 클레임은 즉시 기록합니다. "
                        "재고 기준과 POS 주문 흐름으로 바로 연결하세요."
                    )
                },
            )()

    monkeypatch.setattr(operations_sop_process, "llm_client", FakeLLMClient())

    response = run_agent(
        AgentRunRequest(
            request_id="req_operations_it_sop_process_ai_note",
            project_id="project_001",
            business_type="네일샵",
            stage="pre_open",
            manager_id="operations_it",
            agent_id="operations_it_sop_process",
            inputs={
                "operation_type": "예약제 서비스",
                "opening_tasks": ["예약 확인", "도구 소독"],
                "closing_tasks": ["고객 기록 정리"],
                "quality_check": "시술 완료 기준",
                "use_llm": True,
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "AI 운영 SOP 보조 메모" in finding_titles
    assert "오픈 전 체크리스트" in detail_text


def test_operations_it_inventory_supplier_uses_food_cafe_playbook() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_operations_it_inventory_supplier_food_cafe",
            project_id="project_001",
            business_type="베이커리 카페",
            stage="pre_open",
            manager_id="operations_it",
            agent_id="operations_it_inventory_supplier",
            inputs={
                "inventory_items": ["원두", "우유", "컵"],
                "order_cycle": "주 2회",
                "suppliers": ["A 공급처", "B 공급처"],
                "waste_risk": "유통기한 임박 재고",
                "lead_time": "2일",
                "minimum_stock": "원두 3kg",
                "reorder_point": "원두 5kg",
                "safety_stock": "원두 2kg",
            },
        )
    )

    payload = response.model_dump()
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "외식·카페형 발주·재고" in detail_text
    assert "신선재료는 2~3일 단위" in detail_text
    assert "리드타임" in detail_text
    assert payload["handoff"]["suggested_next_agent"] == "operations_it_pos_kiosk_cs"


def test_operations_it_inventory_supplier_adds_ai_note_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "발주·재고" in system_prompt
            assert "POS·IT 도구" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": (
                        "원두와 우유부터 기준표를 만들고, 안전재고는 리드타임 2일 기준으로 잡습니다. "
                        "입고·사용·폐기 기록은 POS 재고 흐름으로 넘기세요."
                    )
                },
            )()

    monkeypatch.setattr(
        operations_inventory_supplier, "llm_client", FakeLLMClient()
    )

    response = run_agent(
        AgentRunRequest(
            request_id="req_operations_it_inventory_supplier_ai_note",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="operations_it",
            agent_id="operations_it_inventory_supplier",
            inputs={
                "inventory_items": ["원두", "우유"],
                "order_cycle": "주 2회",
                "suppliers": ["A 공급처"],
                "lead_time": "2일",
                "use_llm": True,
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "AI 발주·재고 보조 메모" in finding_titles
    assert "원두와 우유" in detail_text


def test_operations_it_pos_kiosk_cs_uses_food_cafe_playbook() -> None:
    response = run_agent(
        AgentRunRequest(
            request_id="req_operations_it_pos_kiosk_cs_food_cafe",
            project_id="project_001",
            business_type="베이커리 카페",
            stage="pre_open",
            manager_id="operations_it",
            agent_id="operations_it_pos_kiosk_cs",
            inputs={
                "tools": ["POS", "키오스크", "카카오 채널"],
                "pos_type": "클라우드 POS",
                "kiosk_needed": "피크타임 셀프 주문 필요",
                "reservation_tool": "네이버 플레이스",
                "order_flow": "키오스크 주문 후 픽업",
                "cs_channel": "카카오 채널",
                "review_process": "방문 다음 날 리뷰 요청",
                "refund_policy": "제조 전 취소 가능, 제조 후 점장 승인",
                "escalation_owner": "점장",
                "customer_data": ["휴대전화번호", "주문 이력"],
                "access_roles": ["점장", "CS 담당"],
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "외식·카페형 POS·주문·CS" in detail_text
    assert "메뉴·옵션 동기화" in detail_text
    assert "리뷰 후속 기준" in detail_text
    assert "고객 연락처" in detail_text
    assert "데이터·권한·개인정보 점검" in finding_titles
    assert payload["handoff"]["suggested_next_agent"] == "operations_it_sop_process"


def test_operations_it_pos_kiosk_cs_adds_ai_note_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeLLMClient:
        def complete(self, system_prompt: str, user_prompt: str):  # noqa: ANN001
            assert "POS·키오스크" in system_prompt
            assert "개인정보/PIPA" in user_prompt
            return type(
                "FakeLLMResult",
                (),
                {
                    "content": (
                        "POS와 키오스크의 메뉴·옵션 동기화부터 확인하세요. "
                        "CS 기록과 고객 연락처 접근 권한은 개인정보/PIPA 검토로 넘기고 SOP에 마감 확인 항목으로 넣으세요."
                    )
                },
            )()

    monkeypatch.setattr(operations_pos_kiosk_cs, "llm_client", FakeLLMClient())

    response = run_agent(
        AgentRunRequest(
            request_id="req_operations_it_pos_kiosk_cs_ai_note",
            project_id="project_001",
            business_type="카페",
            stage="pre_open",
            manager_id="operations_it",
            agent_id="operations_it_pos_kiosk_cs",
            inputs={
                "tools": ["POS", "키오스크"],
                "order_flow": "키오스크 주문 후 현장 결제",
                "cs_channel": "카카오 채널",
                "review_process": "방문 다음 날 리뷰 요청",
                "access_roles": ["점장"],
                "use_llm": True,
            },
        )
    )

    payload = response.model_dump()
    finding_titles = [finding["title"] for finding in payload["findings"]]
    detail_text = "\n".join(finding["detail"] for finding in payload["findings"])
    assert "AI POS·CS 보조 메모" in finding_titles
    assert "메뉴·옵션 동기화" in detail_text


@pytest.mark.parametrize(("agent_id", "inputs"), GROWTH_RISK_CASES)
def test_growth_risk_subagents_return_contract_response(
    agent_id: str, inputs: dict
) -> None:
    response = run_agent(
        AgentRunRequest(
            request_id=f"req_{agent_id}",
            project_id="project_001",
            business_type="saas",
            stage="growth",
            manager_id="growth_risk",
            agent_id=agent_id,
            inputs=inputs,
        )
    )

    payload = response.model_dump()
    assert_agent_contract_response(payload)
    assert payload["request_id"] == f"req_{agent_id}"
    assert payload["status"] == "completed"
    assert payload["summary"]
    assert payload["findings"]
    assert payload["risks"]
    assert payload["next_actions"]


@pytest.mark.parametrize(("agent_id", "_inputs"), GROWTH_RISK_CASES)
def test_growth_risk_subagents_are_registered_as_implemented(
    agent_id: str, _inputs: dict
) -> None:
    assert get_agent_implementation_status("growth_risk", agent_id) == "implemented"


@pytest.mark.parametrize(("agent_id", "inputs"), DOCUMENT_REPORT_CASES)
def test_document_report_subagents_return_contract_response(
    agent_id: str, inputs: dict
) -> None:
    response = run_agent(
        AgentRunRequest(
            request_id=f"req_{agent_id}",
            project_id="project_001",
            business_type="saas",
            stage="idea",
            manager_id="document_report",
            agent_id=agent_id,
            inputs=inputs,
        )
    )

    payload = response.model_dump()
    assert_agent_contract_response(payload)
    assert payload["request_id"] == f"req_{agent_id}"
    assert payload["status"] == "completed"
    assert payload["summary"]
    assert payload["findings"]
    assert payload["risks"]
    assert payload["next_actions"]


@pytest.mark.parametrize(("agent_id", "_inputs"), DOCUMENT_REPORT_CASES)
def test_document_report_subagents_are_registered_as_implemented(
    agent_id: str, _inputs: dict
) -> None:
    assert get_agent_implementation_status("document_report", agent_id) == "implemented"
