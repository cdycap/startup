from app.agents.orchestrator import build_orchestration_plan_from_analysis
from app.agents.registry import DOMAIN_MANAGERS
from app.schemas.agent_contract import OrchestrateRequest
from app.schemas.orchestration import StartupInputAnalysis
from app.services.llm_client import LLMResult


OFFICIAL_MANAGER_IDS = {manager["id"] for manager in DOMAIN_MANAGERS}


def test_orchestrator_can_use_real_llm_manager_selection() -> None:
    request = OrchestrateRequest(
        message="정책자금과 대출을 받아 창업할 수 있는지 먼저 보고 싶습니다.",
        context={"use_llm_manager_selection": True},
    )
    analysis = StartupInputAnalysis(
        business_type="ecommerce",
        stage="idea",
        region="서울 마포구",
        goal="finance_check",
        constraints=["funding_needed"],
    )

    plan = build_orchestration_plan_from_analysis(request, analysis)

    assert plan["manager_selection_source"] == "llm"
    assert set(plan["selected_manager_ids"]).issubset(OFFICIAL_MANAGER_IDS)
    assert "common_ops" in plan["selected_manager_ids"]
    assert "quality_evidence" == plan["selected_manager_ids"][-1]
    assert {"funding_investment", "finance_tax"} & set(plan["selected_manager_ids"])
    assert plan["manager_routing"]["thresholds"]["auto_select"] == 0.75
    assert plan["manager_scores"]


def test_orchestrator_falls_back_when_llm_manager_selection_fails(monkeypatch) -> None:
    def fake_complete(system_prompt: str, user_prompt: str) -> LLMResult:
        return LLMResult(content="not json", model="test", provider="test")

    monkeypatch.setattr(
        "app.agents.manager_selector.llm_client.complete", fake_complete
    )
    request = OrchestrateRequest(
        message="직원을 채용해서 카페를 열려고 합니다.",
        context={"use_llm_manager_selection": True},
    )
    analysis = StartupInputAnalysis(
        business_type="cafe",
        stage="idea",
        region="서울 마포구",
        operation_type="offline_store",
        constraints=["hiring"],
    )

    plan = build_orchestration_plan_from_analysis(request, analysis)

    assert plan["manager_selection_source"] == "llm_fallback"
    assert plan["selected_manager_ids"] == [
        "common_ops",
        "market_validation",
        "trade_area_location",
        "legal_compliance",
        "finance_tax",
        "operations_it",
        "people_labor",
        "quality_evidence",
    ]


def test_manager_selection_notes_show_korean_manager_names(monkeypatch) -> None:
    def fake_complete(system_prompt: str, user_prompt: str) -> LLMResult:
        return LLMResult(
            content=(
                '{"manager_ids": ["legal_compliance"], '
                '"notes": ["카페 창업에 필요한 인허가 및 법적 규제 확인을 위해 legal_compliance 매니저가 필요합니다."]}'
            ),
            model="test",
            provider="test",
        )

    monkeypatch.setattr(
        "app.agents.manager_selector.llm_client.complete", fake_complete
    )
    request = OrchestrateRequest(
        message="카페 창업에 필요한 인허가를 확인하고 싶습니다.",
        context={"use_llm_manager_selection": True},
    )
    analysis = StartupInputAnalysis(
        business_type="cafe",
        stage="idea",
        region="서울 마포구",
        operation_type="takeout",
        goal="validation",
    )

    plan = build_orchestration_plan_from_analysis(request, analysis)

    assert plan["manager_selection_notes"] == [
        "카페 창업에 필요한 인허가 및 법적 규제 확인을 위해 법무·인허가·컴플라이언스 매니저가 필요합니다."
    ]
