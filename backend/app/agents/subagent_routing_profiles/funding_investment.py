from app.agents.subagent_routing_profiles.types import SubagentRoutingProfile


PROFILE_OVERRIDES: dict[str, SubagentRoutingProfile] = {
    "funding_investment_grant_matching": {
        "routing_order": 10,
        "keywords": ["지원금", "지원사업", "정책자금", "정부지원", "매칭"],
        "goals": ["funding_check", "finance_check"],
        "constraints": ["funding_needed"],
        "risk_level": "high",
        "base_required": True,
    },
    "funding_investment_notice_monitoring": {
        "routing_order": 20,
        "keywords": ["공고", "모니터링", "알림", "지원사업", "마감"],
        "goals": ["funding_check", "execution"],
        "constraints": ["funding_needed"],
    },
    "funding_investment_policy_loan_guarantee": {
        "routing_order": 30,
        "keywords": ["대출", "보증", "정책자금", "운전자금", "시설자금"],
        "goals": ["funding_check", "finance_check"],
        "constraints": ["funding_needed"],
        "risk_level": "high",
    },
    "funding_investment_rd_grant_navigation": {
        "routing_order": 40,
        "keywords": ["R&D", "기술개발", "연구개발", "과제", "정부과제"],
        "business_types": ["saas", "ecommerce"],
        "goals": ["funding_check", "technical_check"],
    },
    "funding_investment_local_grant": {
        "routing_order": 50,
        "keywords": ["지역", "지자체", "로컬", "소상공인", "지원금"],
        "goals": ["funding_check"],
    },
    "funding_investment_investor_pitch": {
        "routing_order": 60,
        "keywords": ["투자", "투자자", "피치", "IR", "시드"],
        "goals": ["funding_check", "growth"],
    },
    "funding_investment_valuation_termsheet": {
        "routing_order": 70,
        "keywords": ["밸류에이션", "텀시트", "지분", "투자조건"],
        "goals": ["funding_check", "risk_check"],
        "risk_level": "high",
    },
}
