from app.agents.subagent_routing_profiles.types import SubagentRoutingProfile


PROFILE_OVERRIDES: dict[str, SubagentRoutingProfile] = {
    "growth_risk_kpi_performance": {
        "routing_order": 10,
        "keywords": ["KPI", "성과", "지표", "목표", "관리"],
        "stages": ["launch", "growth"],
        "goals": ["growth", "execution"],
        "base_required": True,
    },
    "growth_risk_data_dashboard": {
        "routing_order": 20,
        "keywords": ["데이터", "대시보드", "지표", "분석", "리포트"],
        "stages": ["launch", "growth"],
        "goals": ["growth", "execution", "report"],
    },
    "growth_risk_scale_crisis": {
        "routing_order": 30,
        "keywords": ["확장", "스케일", "2호점", "위기", "리스크"],
        "stages": ["growth"],
        "goals": ["growth", "risk_check"],
        "risk_level": "high",
    },
}
