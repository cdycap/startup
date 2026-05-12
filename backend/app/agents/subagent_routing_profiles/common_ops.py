from app.agents.subagent_routing_profiles.types import SubagentRoutingProfile


PROFILE_OVERRIDES: dict[str, SubagentRoutingProfile] = {
    "common_ops_onboarding_diagnosis": {
        "routing_order": 10,
        "objective": "창업 프로젝트 기본 상태와 누락 정보를 진단",
        "reason": "초기 입력이 부족하거나 여러 도메인을 호출하기 전에 기본 맥락을 정리해야 합니다.",
        "keywords": ["온보딩", "진단", "기본정보", "누락", "정리"],
        "base_required": True,
    },
    "common_ops_profile_memory": {
        "routing_order": 20,
        "keywords": ["프로필", "메모리", "회사정보", "세션", "기억"],
        "goals": ["setup", "execution"],
    },
    "common_ops_document_knowledge_base": {
        "routing_order": 30,
        "keywords": ["문서", "자료", "지식베이스", "파일", "정리"],
        "goals": ["report", "execution"],
    },
    "common_ops_execution_tracker": {
        "routing_order": 40,
        "objective": "도메인별 실행 항목과 담당자를 추적",
        "reason": "여러 매니저가 만든 후속 작업을 한곳에서 관리해야 합니다.",
        "keywords": ["실행", "트래커", "일정", "담당", "진행"],
        "stages": ["pre_open", "launch", "growth"],
    },
    "common_ops_expert_escalation": {
        "routing_order": 50,
        "keywords": ["전문가", "상담", "검토", "에스컬레이션", "연결"],
        "constraints": ["expert_review"],
        "risk_level": "high",
    },
}
