from datetime import date
from typing import Any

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
from app.tools.legal_compliance.permit_check_tool import (
    LocalPermitLookup,
    PermitEvidenceSource,
    PermitProfile,
    expert_review_source,
    get_permit_profile,
    localdata_permit_source,
    lookup_local_permit,
)


def run_permit_check(request: AgentRunRequest) -> AgentRunResponse:
    business_type = _business_type(request)
    region = request.region or request.inputs.get("region")

    if not business_type or not region:
        return _needs_permit_input(request, business_type, region)

    profile = get_permit_profile(business_type)
    high_risk_reasons = _high_risk_reasons(request.inputs)
    local_lookup = _local_permit_lookup(profile, request.inputs)
    needs_expert_review = bool(high_risk_reasons) or (
        local_lookup.needs_follow_up if local_lookup else False
    )
    status: AgentStatus = "needs_expert_review" if needs_expert_review else "completed"
    expert_note = (
        " 고위험 또는 조회 확인 항목이 있어 제출 전 전문가 또는 관할기관 확인이 필요합니다."
        if needs_expert_review
        else ""
    )

    findings = _permit_findings(
        profile, request.inputs, high_risk_reasons, local_lookup
    )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="영업신고·인허가 체크 에이전트",
        status=status,
        summary=(
            f"{business_type} 창업의 영업신고·인허가 확인 항목을 "
            f"{region} 기준으로 정리했습니다.{expert_note}"
        ),
        findings=findings,
        risks=_permit_risks(profile, high_risk_reasons, local_lookup),
        next_actions=_permit_next_actions(profile, needs_expert_review, local_lookup),
        evidence=_permit_evidence(profile, needs_expert_review, local_lookup),
        confidence=AgentConfidence(
            score=0.72 if needs_expert_review else 0.8,
            reason=legal_confidence_reason(
                (
                    "업종 플레이북, 입력값, 공식 민원·법령 안내 URL을 연결한 사전 체크입니다. "
                    "일부 인허가 항목은 행정안전부 localdata 조회 결과를 함께 반영합니다."
                ),
                needs_expert_review=needs_expert_review,
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="quality_evidence",
            suggested_next_agent="quality_evidence_source_freshness",
            reason="인허가와 법무 항목은 공식 출처와 최신성 확인이 필요합니다.",
        ),
    )


def _local_permit_lookup(
    profile: PermitProfile, inputs: dict[str, Any]
) -> LocalPermitLookup | None:
    service_path = _localdata_service_path(profile)
    if not service_path:
        return None
    business_name = (
        inputs.get("business_name")
        or inputs.get("store_name")
        or inputs.get("company_name")
        or inputs.get("brand_name")
    )
    if not business_name:
        return None
    return lookup_local_permit(service_path, str(business_name))


def _localdata_service_path(profile: PermitProfile) -> str | None:
    service_paths = {
        "ecommerce": "ecommerce_businesses",
        "food_service": "rest_cafes",
        "beauty": "beauty_salons",
    }
    return service_paths.get(profile.category)


def _permit_findings(
    profile: PermitProfile,
    inputs: dict[str, Any],
    high_risk_reasons: list[str],
    local_lookup: LocalPermitLookup | None,
) -> list[AgentFinding]:
    findings = [
        AgentFinding(
            title="업종별 인허가 확인 항목",
            detail=", ".join(profile.check_items),
            impact="high",
            evidence_ids=["ev_permit_authority"],
        ),
        AgentFinding(
            title="운영 방식 기준 추가 확인",
            detail=_operation_detail(inputs),
            impact="medium",
            evidence_ids=["ev_local_authority"],
        ),
    ]
    if high_risk_reasons:
        findings.append(
            AgentFinding(
                title="전문가 검토 필요 항목",
                detail=", ".join(high_risk_reasons),
                impact="high",
                evidence_ids=["ev_expert_review"],
            )
        )
    if local_lookup:
        findings.append(
            AgentFinding(
                title=_local_lookup_title(local_lookup),
                detail=local_lookup.detail,
                impact="high" if local_lookup.needs_follow_up else "medium",
                evidence_ids=[_local_lookup_evidence_id(local_lookup)],
            )
        )
    return findings


def _needs_permit_input(
    request: AgentRunRequest, business_type: str, region: object
) -> AgentRunResponse:
    missing = []
    if not business_type:
        missing.append("업종")
    if not region:
        missing.append("지역")

    return AgentRunResponse(
        request_id=request.request_id,
        agent="영업신고·인허가 체크 에이전트",
        status="needs_more_input",
        summary=f"인허가 체크를 위해 {', '.join(missing)} 정보가 필요합니다.",
        findings=[
            AgentFinding(
                title="필수 입력 누락",
                detail="업종과 지역이 있어야 관할기관과 업종별 신고 항목을 좁힐 수 있습니다.",
                impact="high",
            )
        ],
        risks=[
            AgentRisk(
                type="legal",
                level="medium",
                description="업종이나 지역 없이 인허가 항목을 확정하면 잘못된 신고 안내가 될 수 있습니다.",
                recommended_action="업종, 지역, 점포 여부, 판매 품목, 운영 방식을 입력합니다.",
            )
        ],
        next_actions=[
            AgentNextAction(
                title="업종과 지역 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P0",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.35,
            reason="필수 입력이 부족해 업종별 인허가 체크리스트를 만들 수 없습니다.",
        ),
        handoff=AgentHandoff(),
    )


def _business_type(request: AgentRunRequest) -> str:
    value = request.business_type or request.inputs.get("business_type") or ""
    return str(value).strip()


def _operation_detail(inputs: dict[str, Any]) -> str:
    details = []
    if as_bool(inputs.get("has_store")):
        details.append("점포가 있어 시설 기준과 관할기관 신고 여부를 확인해야 합니다")
    if as_bool(inputs.get("sells_alcohol")):
        details.append("주류 판매가 있어 일반음식점 여부와 추가 규제 확인이 필요합니다")
    if as_bool(inputs.get("handles_personal_data")):
        details.append(
            "개인정보를 처리하므로 개인정보 처리방침과 동의 항목을 확인해야 합니다"
        )
    if as_bool(inputs.get("has_employees")):
        details.append("직원을 둘 예정이므로 근로계약과 4대보험 확인이 필요합니다")
    if not details:
        details.append(
            "운영 방식 세부 입력이 적어 기본 업종 체크리스트 중심으로 정리했습니다"
        )
    return " ".join(details)


def _high_risk_reasons(inputs: dict[str, Any]) -> list[str]:
    reasons = []
    if as_bool(inputs.get("sells_alcohol")):
        reasons.append("주류 판매 여부")
    if as_bool(inputs.get("stores_sensitive_data")):
        reasons.append("민감정보 처리")
    if as_bool(inputs.get("serves_children")):
        reasons.append("아동 또는 미성년자 대상 서비스")
    if as_bool(inputs.get("medical_or_healthcare_claims")):
        reasons.append("의료행위 또는 건강 효능 표현 가능성")
    if as_bool(inputs.get("franchise_or_license")):
        reasons.append("가맹계약 또는 브랜드 라이선스")
    return reasons


def _permit_risks(
    profile: PermitProfile,
    high_risk_reasons: list[str],
    local_lookup: LocalPermitLookup | None,
) -> list[AgentRisk]:
    risks = [
        AgentRisk(
            type="legal",
            level="high",
            description=", ".join(profile.primary_risks),
            recommended_action="영업 개시 전 관할기관에서 업종별 신고·허가 요건을 확인합니다.",
        )
    ]
    if high_risk_reasons:
        risks.append(
            AgentRisk(
                type="legal",
                level="high",
                description="고위험 항목: " + ", ".join(high_risk_reasons),
                recommended_action="신고, 계약, 표시 문구를 확정하기 전 전문가 검토를 받습니다.",
            )
        )
    if local_lookup and local_lookup.needs_follow_up:
        risks.append(
            AgentRisk(
                type="legal",
                level="high",
                description=local_lookup.detail,
                recommended_action="업종별 신고 여부를 관할 지자체 또는 정부24/공공데이터 조회 결과로 재확인합니다.",
            )
        )
    return risks


def _permit_next_actions(
    profile: PermitProfile,
    needs_expert_review: bool,
    local_lookup: LocalPermitLookup | None,
) -> list[AgentNextAction]:
    actions = [
        AgentNextAction(
            title="관할기관 신고·허가 요건 확인",
            owner="user",
            due_hint="영업 개시 전",
            priority="P0",
        ),
        AgentNextAction(
            title="필수 준비 항목 체크리스트 작성",
            owner="agent",
            due_hint=", ".join(profile.check_items[:2]),
            priority="P1",
        ),
    ]
    if needs_expert_review:
        actions.append(
            AgentNextAction(
                title="법무 또는 인허가 전문가 검토",
                owner="expert",
                due_hint="계약·신고 제출 전",
                priority="P0",
            )
        )
    if local_lookup and local_lookup.needs_follow_up:
        actions.append(
            AgentNextAction(
                title="인허가 조회 결과 재확인",
                owner="user",
                due_hint="영업 개시 전",
                priority="P0",
            )
        )
    return actions


def _permit_evidence(
    profile: PermitProfile,
    needs_expert_review: bool,
    local_lookup: LocalPermitLookup | None,
) -> list[AgentEvidence]:
    checked_at = date.today().isoformat()
    sources = list(profile.evidence_sources)
    if local_lookup:
        sources.append(localdata_permit_source(local_lookup.service))
    if needs_expert_review:
        sources.append(expert_review_source())
    return [_to_agent_evidence(source, checked_at) for source in sources]


def _to_agent_evidence(source: PermitEvidenceSource, checked_at: str) -> AgentEvidence:
    return AgentEvidence(
        id=source.id,
        source_name=source.source_name,
        source_url=source.source_url,
        checked_at=checked_at,
        note=source.note,
    )


def _local_lookup_title(local_lookup: LocalPermitLookup) -> str:
    titles = {
        "ecommerce_businesses": "통신판매업 인허가 조회",
        "rest_cafes": "휴게음식점 인허가 조회",
        "beauty_salons": "미용업 인허가 조회",
    }
    return titles.get(local_lookup.service, "인허가 조회")


def _local_lookup_evidence_id(local_lookup: LocalPermitLookup) -> str:
    evidence_ids = {
        "ecommerce_businesses": "ev_localdata_ecommerce",
        "rest_cafes": "ev_localdata_rest_cafes",
        "beauty_salons": "ev_localdata_beauty_salons",
    }
    return evidence_ids.get(local_lookup.service, "ev_local_authority")
