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
from app.tools.legal_compliance.privacy_compliance_tool import (
    PrivacyComplianceProfile,
    PrivacyEvidenceSource,
    get_privacy_compliance_profile,
)


def run_privacy_pipa(request: AgentRunRequest) -> AgentRunResponse:
    collects_data = as_bool(request.inputs.get("collects_personal_data", False))
    data_items = request.inputs.get("data_items", [])
    uses_processors = as_bool(request.inputs.get("uses_third_party_processors", False))
    stores_sensitive = as_bool(request.inputs.get("stores_sensitive_data", False))
    serves_children = as_bool(request.inputs.get("serves_children", False))
    uses_marketing_consent = as_bool(
        request.inputs.get("uses_marketing_consent", False)
    )

    if not collects_data:
        return _no_personal_data_response(request)

    high_risk = stores_sensitive or serves_children
    profile = get_privacy_compliance_profile(
        data_items=data_items if isinstance(data_items, list) else [data_items],
        uses_processors=uses_processors,
        stores_sensitive=stores_sensitive,
        serves_children=serves_children,
        uses_marketing_consent=uses_marketing_consent,
    )
    status: AgentStatus = "needs_expert_review" if high_risk else "completed"
    processor_note = (
        " 처리위탁 업체가 있어 위탁 고지와 계약 확인이 필요합니다."
        if uses_processors
        else ""
    )
    items_text = ", ".join(map(str, data_items)) if data_items else "수집 항목 미정"

    return AgentRunResponse(
        request_id=request.request_id,
        agent="개인정보·PIPA 가드 에이전트",
        status=status,
        summary=f"개인정보 수집 항목과 동의·보관·위탁 리스크를 점검했습니다.{processor_note}",
        findings=[
            AgentFinding(
                title="수집 항목 최소화",
                detail=f"현재 수집 예정 항목은 {items_text}입니다. 목적별 최소 수집인지 확인합니다.",
                impact="high",
                evidence_ids=["ev_pipa"],
            ),
            AgentFinding(
                title="동의와 처리방침",
                detail="수집 목적, 보관기간, 제3자 제공, 처리위탁, 파기 기준을 분리해 고지해야 합니다.",
                impact="high",
                evidence_ids=["ev_privacy_policy"],
            ),
            AgentFinding(
                title="필수 점검 항목",
                detail=", ".join(profile.required_checks),
                impact="high" if high_risk else "medium",
                evidence_ids=_risk_evidence_ids(profile),
            ),
        ],
        risks=[
            AgentRisk(
                type="legal",
                level="high" if high_risk else "medium",
                description=", ".join(profile.risk_notes),
                recommended_action="서비스 출시 전 개인정보 처리방침과 동의 문구를 전문가에게 검토받습니다.",
            )
        ],
        next_actions=_privacy_next_actions(high_risk),
        evidence=_privacy_evidence(profile),
        confidence=AgentConfidence(
            score=0.72 if high_risk else 0.8,
            reason=legal_confidence_reason(
                (
                    "입력값과 개인정보보호위원회·개인정보 포털 공식 안내 URL을 연결한 사전 점검입니다. "
                    "실제 개인정보 흐름, 동의 화면, 위탁계약은 출시 전 재확인해야 합니다."
                ),
                needs_expert_review=high_risk,
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="quality_evidence",
            suggested_next_agent="quality_evidence_source_freshness",
            reason="개인정보보호법 기준은 최신 공식 출처 확인이 필요합니다.",
        ),
    )


def _risk_evidence_ids(profile: PrivacyComplianceProfile) -> list[str]:
    evidence_ids = {"ev_pipa", "ev_privacy_policy", "ev_privacy_portal"}
    profile_ids = {source.id for source in profile.evidence_sources}
    if "ev_processor" in profile_ids:
        evidence_ids.add("ev_processor")
    if "ev_children_privacy" in profile_ids:
        evidence_ids.add("ev_children_privacy")
    return sorted(evidence_ids)


def _privacy_next_actions(needs_expert_review: bool) -> list[AgentNextAction]:
    actions = [
        AgentNextAction(
            title="개인정보 흐름도 작성",
            owner="user",
            due_hint="서비스 출시 전",
            priority="P0",
        ),
        AgentNextAction(
            title="처리방침과 동의 문구 초안 점검",
            owner="agent",
            due_hint="회원가입 또는 예약 기능 전",
            priority="P1",
        ),
    ]
    if needs_expert_review:
        actions.append(
            AgentNextAction(
                title="개인정보 고위험 항목 전문가 검토",
                owner="expert",
                due_hint="서비스 출시 전",
                priority="P0",
            )
        )
    return actions


def _privacy_evidence(profile: PrivacyComplianceProfile) -> list[AgentEvidence]:
    checked_at = date.today().isoformat()
    return [
        _to_agent_evidence(source, checked_at) for source in profile.evidence_sources
    ]


def _to_agent_evidence(source: PrivacyEvidenceSource, checked_at: str) -> AgentEvidence:
    return AgentEvidence(
        id=source.id,
        source_name=source.source_name,
        source_url=source.source_url,
        checked_at=checked_at,
        note=source.note,
    )


def _no_personal_data_response(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="개인정보·PIPA 가드 에이전트",
        status="needs_more_input",
        summary="개인정보 처리 여부가 없거나 수집하지 않는 것으로 입력되었습니다.",
        findings=[
            AgentFinding(
                title="개인정보 처리 여부 확인",
                detail="예약, 결제, 회원가입, 상담 신청, 마케팅 발송이 있으면 개인정보 처리에 해당할 수 있습니다.",
                impact="medium",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="개인정보 수집 여부 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P1",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.4,
            reason="개인정보 처리 여부가 명확하지 않아 상세 점검을 보류했습니다.",
        ),
        handoff=AgentHandoff(),
    )
