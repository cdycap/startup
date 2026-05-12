from datetime import date

from app.schemas.agent_contract import (
    AgentConfidence,
    AgentEvidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
    AgentStatus,
)
from app.agents.subagents.legal_compliance.input_utils import as_bool, as_positive_int
from app.agents.subagents.legal_compliance.review_notice import legal_confidence_reason
from app.tools.legal_compliance.articles_shareholder_tool import (
    ArticlesShareholderEvidenceSource,
    ArticlesShareholderProfile,
    expert_review_source,
    get_articles_shareholder_profile,
)


def run_articles_shareholder_agreement(
    request: AgentRunRequest,
) -> AgentRunResponse:
    founder_count = as_positive_int(request.inputs.get("founder_count", 1), default=1)
    equity_split = request.inputs.get("equity_split")
    has_investors = as_bool(request.inputs.get("has_investors", False))
    vesting_needed = as_bool(request.inputs.get("vesting_needed", False))
    decision_rule_exists = as_bool(request.inputs.get("decision_rule_exists", False))
    founder_exit_clause_exists = as_bool(
        request.inputs.get("founder_exit_clause_exists", False)
    )
    stock_option_plan = as_bool(request.inputs.get("stock_option_plan", False))
    verify_law_references = as_bool(request.inputs.get("verify_law_references", False))

    if founder_count < 2 and not has_investors:
        return _single_founder_response(request)

    profile = get_articles_shareholder_profile(
        equity_split=equity_split,
        has_investors=has_investors,
        vesting_needed=vesting_needed,
        decision_rule_exists=decision_rule_exists,
        founder_exit_clause_exists=founder_exit_clause_exists,
        stock_option_plan=stock_option_plan,
        verify_law_references=verify_law_references,
    )
    status: AgentStatus = (
        "needs_expert_review" if profile.needs_expert_review else "completed"
    )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="정관·주주계약 에이전트",
        status=status,
        summary="동업자·투자자 관계에서 필요한 정관과 주주계약 체크 항목을 정리했습니다.",
        findings=[
            AgentFinding(
                title="지분과 의사결정",
                detail=", ".join(profile.required_checks),
                impact="high",
                evidence_ids=["ev_commercial_act", "ev_startbiz"],
            ),
            AgentFinding(
                title="퇴사와 지분 처리",
                detail="창업자 이탈, 지분 양도 제한, 베스팅, 동반매도·우선매수권을 검토합니다.",
                impact="high",
                evidence_ids=_shareholder_evidence_ids(profile),
            ),
        ],
        risks=[
            AgentRisk(
                type="legal",
                level="high" if profile.needs_expert_review else "medium",
                description=", ".join(profile.risk_notes),
                recommended_action="법인 설립 또는 투자 전 정관과 주주계약을 전문가에게 검토받습니다.",
            )
        ],
        next_actions=_shareholder_next_actions(profile.needs_expert_review),
        evidence=_shareholder_evidence(profile),
        confidence=AgentConfidence(
            score=0.66 if profile.needs_expert_review else 0.78,
            reason=legal_confidence_reason(
                (
                    "입력값과 상법·온라인 법인설립시스템 공식 안내 URL을 연결한 사전 점검입니다. "
                    "정관과 주주간계약 문안, 투자자 권리 조항은 법률 전문가 검토가 필요합니다."
                ),
                needs_expert_review=profile.needs_expert_review,
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="funding_investment",
            suggested_next_agent="funding_investment_valuation_termsheet",
            reason="투자 조건이 있으면 밸류에이션과 텀시트 리스크도 함께 확인해야 합니다.",
        ),
    )


def _shareholder_evidence_ids(profile: ArticlesShareholderProfile) -> list[str]:
    ids = {"ev_commercial_act", "ev_startbiz_caution"}
    profile_ids = {source.id for source in profile.evidence_sources}
    if "ev_venture_investment" in profile_ids:
        ids.add("ev_venture_investment")
    if "ev_startbiz_manual" in profile_ids:
        ids.add("ev_startbiz_manual")
    return sorted(ids)


def _shareholder_next_actions(needs_expert_review: bool) -> list[AgentNextAction]:
    actions = [
        AgentNextAction(
            title="창업자별 역할과 지분율 정리",
            owner="user",
            due_hint="법인 설립 전",
            priority="P0",
        ),
        AgentNextAction(
            title="주주계약 핵심 조건 목록 작성",
            owner="agent",
            due_hint="투자 협의 전",
            priority="P1",
        ),
    ]
    if needs_expert_review:
        actions.append(
            AgentNextAction(
                title="정관과 주주간계약 전문가 검토",
                owner="expert",
                due_hint="법인 설립 또는 투자계약 전",
                priority="P0",
            )
        )
    return actions


def _shareholder_evidence(
    profile: ArticlesShareholderProfile,
) -> list[AgentEvidence]:
    checked_at = date.today().isoformat()
    sources = list(profile.evidence_sources)
    if profile.needs_expert_review:
        sources.append(expert_review_source())
    return [_to_agent_evidence(source, checked_at) for source in sources]


def _to_agent_evidence(
    source: ArticlesShareholderEvidenceSource, checked_at: str
) -> AgentEvidence:
    return AgentEvidence(
        id=source.id,
        source_name=source.source_name,
        source_url=source.source_url,
        checked_at=checked_at,
        note=source.note,
    )


def _single_founder_response(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="정관·주주계약 에이전트",
        status="needs_more_input",
        summary="단독 창업으로 입력되어 주주계약 검토 범위가 제한적입니다.",
        findings=[
            AgentFinding(
                title="공동창업 또는 투자 여부 확인",
                detail="공동창업자, 투자자, 스톡옵션 계획이 있으면 정관과 주주계약 검토가 필요합니다.",
                impact="medium",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="공동창업자와 투자자 여부 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P1",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.42,
            reason="공동창업 또는 투자 관련 입력이 없어 상세 검토를 보류했습니다.",
        ),
        handoff=AgentHandoff(),
    )
