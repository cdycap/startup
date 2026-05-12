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
from app.agents.subagents.legal_compliance.input_utils import as_bool
from app.agents.subagents.legal_compliance.review_notice import legal_confidence_reason
from app.tools.legal_compliance.contract_review_tool import (
    ContractEvidenceSource,
    ContractReviewProfile,
    expert_review_source,
    get_contract_review_profile,
)


def run_contract_review(request: AgentRunRequest) -> AgentRunResponse:
    contract_type = str(request.inputs.get("contract_type") or "").strip()
    has_termination = as_bool(request.inputs.get("termination_clause_exists", False))
    has_liability = as_bool(request.inputs.get("liability_clause_exists", False))
    deposit_or_fee = request.inputs.get("deposit_or_fee")
    has_contract_text = bool(
        request.inputs.get("contract_text") or request.inputs.get("contract_summary")
    )
    verify_law_references = as_bool(request.inputs.get("verify_law_references", False))

    if not contract_type:
        return _needs_contract_type(request)

    missing = []
    if not has_termination:
        missing.append("해지 조항")
    if not has_liability:
        missing.append("손해배상·책임 제한 조항")

    profile = get_contract_review_profile(
        contract_type=contract_type,
        has_contract_text=has_contract_text,
        missing_clauses=missing,
        deposit_or_fee=deposit_or_fee,
        verify_law_references=verify_law_references,
    )
    status: AgentStatus = (
        "needs_expert_review" if profile.needs_expert_review else "completed"
    )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="계약서 에이전트",
        status=status,
        summary=f"{contract_type} 계약의 핵심 위험 조항을 점검했습니다.",
        findings=[
            AgentFinding(
                title="핵심 조항 확인",
                detail=", ".join(profile.required_checks),
                impact="high",
                evidence_ids=["ev_contract_civil", "ev_contract_type"],
            ),
            AgentFinding(
                title="누락 의심 조항",
                detail=", ".join(missing)
                if missing
                else "주요 조항 누락 입력은 없습니다.",
                impact="high" if missing else "medium",
                evidence_ids=["ev_contract_civil", "ev_standard_contract"],
            ),
            AgentFinding(
                title="원문 검토 필요성",
                detail=(
                    "계약서 원문 또는 요약이 있어 1차 조항 점검을 진행했습니다."
                    if has_contract_text
                    else "계약서 원문 또는 요약이 없어 고위험 항목으로 분류했습니다."
                ),
                impact="high" if not has_contract_text else "medium",
                evidence_ids=["ev_contract_civil"],
            ),
        ],
        risks=[
            AgentRisk(
                type="legal",
                level="high" if profile.needs_expert_review else "medium",
                description=", ".join(profile.risk_notes),
                recommended_action="서명 전 계약서 원문을 전문가에게 검토받습니다.",
            )
        ],
        next_actions=_contract_next_actions(profile.needs_expert_review),
        evidence=_contract_evidence(profile),
        confidence=AgentConfidence(
            score=0.66 if profile.needs_expert_review else 0.78,
            reason=legal_confidence_reason(
                (
                    "계약 유형과 조항 입력값을 국가법령정보센터·공정거래위원회 공식 출처에 연결한 사전 점검입니다. "
                    "원문 문구의 효력과 협상안은 서명 전 전문가 검토가 필요합니다."
                ),
                needs_expert_review=profile.needs_expert_review,
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="quality_evidence",
            suggested_next_agent="quality_evidence_risk_scoring",
            reason="계약 리스크는 중요도와 영향도 점수화가 필요합니다.",
        ),
    )


def _contract_next_actions(needs_expert_review: bool) -> list[AgentNextAction]:
    actions = [
        AgentNextAction(
            title="계약서 원문과 부속합의 수집",
            owner="user",
            due_hint="서명 전",
            priority="P0",
        ),
        AgentNextAction(
            title="위험 조항 체크리스트 작성",
            owner="agent",
            due_hint="검토 요청 전",
            priority="P1",
        ),
    ]
    if needs_expert_review:
        actions.append(
            AgentNextAction(
                title="서명 전 법률 전문가 검토",
                owner="expert",
                due_hint="서명 또는 계약금 지급 전",
                priority="P0",
            )
        )
    return actions


def _contract_evidence(profile: ContractReviewProfile) -> list[AgentEvidence]:
    checked_at = date.today().isoformat()
    sources = list(profile.evidence_sources)
    if profile.needs_expert_review:
        sources.append(expert_review_source())
    return [_to_agent_evidence(source, checked_at) for source in sources]


def _to_agent_evidence(
    source: ContractEvidenceSource, checked_at: str
) -> AgentEvidence:
    return AgentEvidence(
        id=source.id,
        source_name=source.source_name,
        source_url=source.source_url,
        checked_at=checked_at,
        note=source.note,
    )


def _needs_contract_type(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="계약서 에이전트",
        status="needs_more_input",
        summary="계약서 점검을 위해 계약 유형이 필요합니다.",
        findings=[
            AgentFinding(
                title="계약 유형 입력 필요",
                detail="임대차, 외주, 용역, 공급, NDA 등 계약 유형을 입력해야 합니다.",
                impact="high",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="계약 유형과 계약 목적 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P0",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(score=0.35, reason="계약 유형이 없습니다."),
        handoff=AgentHandoff(),
    )
