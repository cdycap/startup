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
)
from app.agents.subagents.legal_compliance.input_utils import as_bool, as_positive_int
from app.agents.subagents.legal_compliance.review_notice import legal_confidence_reason
from app.tools.legal_compliance.business_code_tool import (
    BusinessRegistrationEvidenceSource,
    BusinessRegistrationProfile,
    BusinessRegistrationStatusCheck,
    business_status_evidence_source,
    corporation_caution_evidence_source,
    corporation_evidence_source,
    get_business_registration_profile,
    lookup_business_registration_status,
)


def run_business_registration(request: AgentRunRequest) -> AgentRunResponse:
    founder_count = as_positive_int(request.inputs.get("founder_count", 1), default=1)
    has_investors = as_bool(request.inputs.get("has_investors", False))
    needs_limited_liability = as_bool(
        request.inputs.get("needs_limited_liability", False)
    )
    business_type = request.business_type or request.inputs.get("business_type")
    business_code_candidate = request.inputs.get("business_code_candidate")
    business_registration_number = request.inputs.get("business_registration_number")

    if not business_type:
        return _needs_business_type(request)

    profile = get_business_registration_profile(
        business_type=str(business_type),
        founder_count=founder_count,
        has_investors=has_investors,
        needs_limited_liability=needs_limited_liability,
        business_code_candidate=(
            str(business_code_candidate) if business_code_candidate else None
        ),
    )
    status_check = _business_status_check(business_registration_number)
    needs_expert_review = profile.needs_expert_review or (
        status_check.needs_follow_up if status_check else False
    )
    return AgentRunResponse(
        request_id=request.request_id,
        agent="사업자등록·법인설립 에이전트",
        status="needs_expert_review" if needs_expert_review else "completed",
        summary=(
            f"{business_type} 창업의 사업자등록 준비와 "
            f"{profile.entity_hint} 항목을 정리했습니다."
        ),
        findings=_business_registration_findings(profile, status_check),
        risks=_business_registration_risks(profile, status_check),
        next_actions=[
            AgentNextAction(
                title="업종코드 후보 확인",
                owner="user",
                due_hint="사업자등록 전",
                priority="P0",
            ),
            AgentNextAction(
                title="개인사업자와 법인 선택 기준 정리",
                owner="agent",
                due_hint="등록 방식 결정 전",
                priority="P1",
            ),
        ]
        + _business_status_next_actions(status_check),
        evidence=_business_registration_evidence(profile, status_check),
        confidence=AgentConfidence(
            score=0.72 if needs_expert_review else 0.8,
            reason=legal_confidence_reason(
                (
                    "입력값과 국세청·통계청·홈택스 공식 안내 URL을 연결한 사전 체크입니다. "
                    "업종코드와 세무 효과는 사업 내용과 관할 세무서 기준으로 재확인해야 합니다."
                ),
                needs_expert_review=needs_expert_review,
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="finance_tax",
            suggested_next_agent="finance_tax_accounting_calendar",
            reason="사업자 형태 결정 후 세무·회계 신고 일정을 확인해야 합니다.",
        ),
    )


def _business_status_check(
    business_registration_number: object,
) -> BusinessRegistrationStatusCheck | None:
    if not business_registration_number:
        return None
    return lookup_business_registration_status(str(business_registration_number))


def _business_registration_findings(
    profile: BusinessRegistrationProfile,
    status_check: BusinessRegistrationStatusCheck | None,
) -> list[AgentFinding]:
    findings = [
        AgentFinding(
            title="사업자 형태 검토",
            detail=(
                "대표자 수, 투자 계획, 책임 제한 필요성을 기준으로 "
                f"{profile.entity_hint}가 필요합니다."
            ),
            impact="high",
            evidence_ids=_entity_evidence_ids(profile),
        ),
        AgentFinding(
            title="등록 전 준비 항목",
            detail=", ".join(profile.registration_items) + "를 확인합니다.",
            impact="medium",
            evidence_ids=["ev_business_registration", "ev_business_code"],
        ),
    ]
    if status_check:
        findings.append(
            AgentFinding(
                title="국세청 사업자등록 상태조회",
                detail=status_check.detail,
                impact="high" if status_check.needs_follow_up else "medium",
                evidence_ids=["ev_business_status_api"],
            )
        )
    return findings


def _business_registration_risks(
    profile: BusinessRegistrationProfile,
    status_check: BusinessRegistrationStatusCheck | None,
) -> list[AgentRisk]:
    risks = [
        AgentRisk(
            type="legal",
            level="high" if profile.needs_expert_review else "medium",
            description=", ".join(profile.entity_risks),
            recommended_action="업종코드와 사업자 형태를 세무사 또는 법무 전문가와 확인합니다.",
        )
    ]
    if status_check and status_check.needs_follow_up:
        risks.append(
            AgentRisk(
                type="tax",
                level="high",
                description=status_check.detail,
                recommended_action="사업자등록번호를 재확인하고 국세청 홈택스 또는 세무 전문가에게 상태를 확인합니다.",
            )
        )
    return risks


def _business_status_next_actions(
    status_check: BusinessRegistrationStatusCheck | None,
) -> list[AgentNextAction]:
    if not status_check or not status_check.needs_follow_up:
        return []
    return [
        AgentNextAction(
            title="사업자등록번호 상태 재확인",
            owner="user",
            due_hint="사업자등록 상태 판단 전",
            priority="P0",
        ),
        AgentNextAction(
            title="세무 전문가 검토",
            owner="expert",
            due_hint="상태조회 결과 불일치 해소 전",
            priority="P1",
        ),
    ]


def _entity_evidence_ids(profile: BusinessRegistrationProfile) -> list[str]:
    if profile.needs_expert_review:
        return ["ev_business_registration", "ev_corporation_setup"]
    return ["ev_business_registration"]


def _business_registration_evidence(
    profile: BusinessRegistrationProfile,
    status_check: BusinessRegistrationStatusCheck | None,
) -> list[AgentEvidence]:
    checked_at = date.today().isoformat()
    sources = list(profile.evidence_sources)
    if status_check:
        sources.append(business_status_evidence_source())
    if profile.needs_expert_review:
        sources.extend(
            [corporation_evidence_source(), corporation_caution_evidence_source()]
        )
    return [_to_agent_evidence(source, checked_at) for source in sources]


def _to_agent_evidence(
    source: BusinessRegistrationEvidenceSource, checked_at: str
) -> AgentEvidence:
    return AgentEvidence(
        id=source.id,
        source_name=source.source_name,
        source_url=source.source_url,
        checked_at=checked_at,
        note=source.note,
    )


def _needs_business_type(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="사업자등록·법인설립 에이전트",
        status="needs_more_input",
        summary="사업자등록 체크를 위해 업종 정보가 필요합니다.",
        findings=[
            AgentFinding(
                title="업종 입력 필요",
                detail="사업자등록, 업종코드, 인허가 여부는 업종에 따라 달라집니다.",
                impact="high",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="업종과 수익모델 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P0",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(score=0.35, reason="필수 업종 정보가 없습니다."),
        handoff=AgentHandoff(),
    )
