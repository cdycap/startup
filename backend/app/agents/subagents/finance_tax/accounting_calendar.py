from app.schemas.agent_contract import (
    AgentConfidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
)


def run(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="세무·회계·인증 일정 에이전트",
        status="completed",
        summary="세무 일정과 신고 점검 항목을 정리했습니다.",
        findings=[
            AgentFinding(
                title="정기 신고 항목",
                detail="부가세, 원천세, 법인세, 지방세 등 신고 일정을 분리해서 관리해야 합니다.",
                impact="high",
            ),
            AgentFinding(
                title="증빙 관리",
                detail="세액공제, 보험료 공제, 비용처리는 신고보다 먼저 증빙 정리가 필요합니다.",
                impact="medium",
            ),
        ],
        risks=[
            AgentRisk(
                type="tax",
                level="high",
                description="세무 일정 누락은 가산세와 증빙 불인정으로 이어질 수 있습니다.",
                recommended_action="신고 주기와 마감일을 캘린더로 고정합니다.",
            )
        ],
        next_actions=[
            AgentNextAction(
                title="신고 캘린더 작성",
                owner="user",
                due_hint="이번 달",
                priority="P1",
            ),
            AgentNextAction(
                title="증빙 보관 규칙 정리",
                owner="agent",
                due_hint="캘린더 작성 후",
                priority="P2",
            ),
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.82,
            reason="세무 일정은 일반 원칙으로 안내할 수 있으나 실제 업종별 일정은 추가 확인이 필요합니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="quality_evidence",
            suggested_next_agent="quality_evidence_source_freshness",
            reason="세법과 신고 일정은 최신 출처 확인이 필요합니다.",
        ),
    )
