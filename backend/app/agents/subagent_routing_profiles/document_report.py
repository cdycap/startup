from app.agents.subagent_routing_profiles.types import SubagentRoutingProfile


PROFILE_OVERRIDES: dict[str, SubagentRoutingProfile] = {
    "document_report_business_plan_application": {
        "routing_order": 10,
        "keywords": ["사업계획서", "신청서", "지원사업", "제출", "계획서"],
        "goals": ["report", "funding_check"],
        "base_required": True,
    },
    "document_report_ir_pitch_deck": {
        "routing_order": 20,
        "keywords": ["IR", "피치", "덱", "투자", "발표자료"],
        "goals": ["report", "funding_check"],
    },
    "document_report_final_onepager_qa": {
        "routing_order": 30,
        "keywords": ["최종", "원페이지", "Q&A", "요약", "리포트"],
        "goals": ["report", "execution"],
    },
}
