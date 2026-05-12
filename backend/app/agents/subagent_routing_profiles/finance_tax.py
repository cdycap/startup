from app.agents.subagent_routing_profiles.types import SubagentRoutingProfile


PROFILE_OVERRIDES: dict[str, SubagentRoutingProfile] = {
    "finance_tax_initial_cost": {
        "routing_order": 10,
        "keywords": ["초기비용", "비용", "예산", "투자비", "인테리어"],
        "goals": ["finance_check"],
        "risk_level": "high",
        "base_required": True,
    },
    "finance_tax_bep_analysis": {
        "routing_order": 20,
        "keywords": ["손익분기", "BEP", "손익", "매출", "마진"],
        "goals": ["finance_check", "pricing_check"],
        "risk_level": "high",
    },
    "finance_tax_cashflow_runway": {
        "routing_order": 30,
        "keywords": ["현금흐름", "런웨이", "고정비", "운영비"],
        "goals": ["finance_check", "risk_check"],
        "risk_level": "high",
    },
    "finance_tax_accounting_calendar": {
        "routing_order": 40,
        "keywords": ["세무", "회계", "부가세", "신고", "인증", "일정"],
        "goals": ["finance_check", "risk_check"],
        "constraints": ["tax_review"],
        "risk_level": "high",
    },
}
