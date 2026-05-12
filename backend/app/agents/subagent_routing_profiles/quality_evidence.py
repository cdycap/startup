from app.agents.subagent_routing_profiles.types import SubagentRoutingProfile


PROFILE_OVERRIDES: dict[str, SubagentRoutingProfile] = {
    "quality_evidence_source_freshness": {
        "routing_order": 10,
        "keywords": ["출처", "근거", "최신성", "자료", "검증"],
        "goals": ["validation", "risk_check", "report"],
        "base_required": True,
    },
    "quality_evidence_risk_scoring": {
        "routing_order": 20,
        "keywords": ["리스크", "위험", "점수", "우선순위"],
        "goals": ["risk_check", "validation"],
    },
    "quality_evidence_number_gap_challenge": {
        "routing_order": 30,
        "keywords": ["숫자", "검산", "누락", "반박", "가정"],
        "goals": ["validation", "risk_check", "report"],
    },
}
