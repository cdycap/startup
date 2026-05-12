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
from app.tools.legal_compliance.terms_policy_tool import (
    TermsPolicyEvidenceSource,
    TermsPolicyProfile,
    expert_review_source,
    get_terms_policy_profile,
)


def run_terms_policy(request: AgentRunRequest) -> AgentRunResponse:
    service_type = str(
        request.inputs.get("service_type") or request.business_type or ""
    ).strip()
    refund_policy = request.inputs.get("refund_policy")
    subscription_enabled = as_bool(request.inputs.get("subscription_enabled", False))
    delivery_required = as_bool(request.inputs.get("delivery_required", False))
    marketplace_enabled = as_bool(request.inputs.get("marketplace_enabled", False))
    digital_content = as_bool(request.inputs.get("digital_content", False))
    verify_law_references = as_bool(request.inputs.get("verify_law_references", False))

    if not service_type:
        return _needs_service_type(request)

    profile = get_terms_policy_profile(
        service_type=service_type,
        refund_policy=refund_policy,
        subscription_enabled=subscription_enabled,
        delivery_required=delivery_required,
        marketplace_enabled=marketplace_enabled,
        digital_content=digital_content,
        verify_law_references=verify_law_references,
    )
    status: AgentStatus = (
        "needs_expert_review" if profile.needs_expert_review else "completed"
    )
    risk_note = (
        " 고위험 정책 항목이 있어 공개 전 전문가 검토가 필요합니다."
        if profile.needs_expert_review
        else ""
    )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="약관 에이전트",
        status=status,
        summary=f"{service_type} 서비스에 필요한 약관·정책 항목을 정리했습니다.{risk_note}",
        findings=[
            AgentFinding(
                title="필수 정책 항목",
                detail=", ".join(profile.policy_items),
                impact="high",
                evidence_ids=["ev_standard_terms", "ev_terms_regulation"],
            ),
            AgentFinding(
                title="환불정책 점검",
                detail=(
                    str(refund_policy)
                    if refund_policy
                    else "환불정책이 입력되지 않아 고위험 항목으로 분류했습니다."
                ),
                impact="high" if not refund_policy else "medium",
                evidence_ids=["ev_consumer_policy"],
            ),
            AgentFinding(
                title="판매 방식별 고지",
                detail=", ".join(profile.risk_notes),
                impact="high" if profile.needs_expert_review else "medium",
                evidence_ids=_risk_evidence_ids(profile),
            ),
        ],
        risks=[
            AgentRisk(
                type="legal",
                level="high" if profile.needs_expert_review else "medium",
                description=", ".join(profile.risk_notes),
                recommended_action="결제 또는 판매 시작 전 약관, 환불, 청약철회 고지 문구를 검토합니다.",
            )
        ],
        next_actions=_terms_next_actions(profile.needs_expert_review),
        evidence=_terms_evidence(profile),
        confidence=AgentConfidence(
            score=0.72 if profile.needs_expert_review else 0.8,
            reason=legal_confidence_reason(
                (
                    "입력값과 공정거래위원회·국가법령정보센터 공식 안내 URL을 연결한 사전 점검입니다. "
                    "실제 약관 문안과 환불 제한 사유는 서비스 운영 방식 기준으로 재확인해야 합니다."
                ),
                needs_expert_review=profile.needs_expert_review,
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="document_report",
            suggested_next_agent="document_report_final_onepager_qa",
            reason="정책 항목이 확정되면 문서 초안 생성으로 넘길 수 있습니다.",
        ),
    )


def _risk_evidence_ids(profile: TermsPolicyProfile) -> list[str]:
    ids = {"ev_consumer_policy", "ev_standard_terms", "ev_terms_regulation"}
    profile_ids = {source.id for source in profile.evidence_sources}
    if "ev_ecommerce_act" in profile_ids:
        ids.add("ev_ecommerce_act")
    if "ev_ecommerce_rule" in profile_ids:
        ids.add("ev_ecommerce_rule")
    return sorted(ids)


def _terms_next_actions(needs_expert_review: bool) -> list[AgentNextAction]:
    actions = [
        AgentNextAction(
            title="약관·환불정책 초안 작성",
            owner="agent",
            due_hint="서비스 공개 전",
            priority="P1",
        ),
        AgentNextAction(
            title="소비자 고지 항목 확인",
            owner="user",
            due_hint="판매 시작 전",
            priority="P0",
        ),
    ]
    if needs_expert_review:
        actions.append(
            AgentNextAction(
                title="약관과 환불 제한 사유 전문가 검토",
                owner="expert",
                due_hint="결제 또는 판매 공개 전",
                priority="P0",
            )
        )
    return actions


def _terms_evidence(profile: TermsPolicyProfile) -> list[AgentEvidence]:
    checked_at = date.today().isoformat()
    sources = list(profile.evidence_sources)
    if profile.needs_expert_review:
        sources.append(expert_review_source())
    return [_to_agent_evidence(source, checked_at) for source in sources]


def _to_agent_evidence(
    source: TermsPolicyEvidenceSource, checked_at: str
) -> AgentEvidence:
    evidence_id = (
        "ev_consumer_policy" if source.id == "ev_consumer_dispute" else source.id
    )
    return AgentEvidence(
        id=evidence_id,
        source_name=source.source_name,
        source_url=source.source_url,
        checked_at=checked_at,
        note=source.note,
    )


def _needs_service_type(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="약관 에이전트",
        status="needs_more_input",
        summary="약관 점검을 위해 서비스 유형 또는 판매 방식이 필요합니다.",
        findings=[
            AgentFinding(
                title="서비스 유형 입력 필요",
                detail="온라인 판매, 구독, 예약, 오프라인 서비스 등 운영 방식이 필요합니다.",
                impact="high",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="서비스 유형과 환불정책 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P0",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(score=0.35, reason="서비스 유형이 없습니다."),
        handoff=AgentHandoff(),
    )
