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
from app.tools.legal_compliance.ip_check_tool import (
    IPCheckProfile,
    IPEvidenceSource,
    TrademarkLookup,
    expert_review_source,
    get_ip_check_profile,
    kipris_trademark_api_source,
    lookup_trademark,
)


def run_ip_check(request: AgentRunRequest) -> AgentRunResponse:
    brand_name = str(request.inputs.get("brand_name") or "").strip()
    product_name = str(request.inputs.get("product_name") or "").strip()
    has_logo = as_bool(request.inputs.get("has_logo", False))
    technology_claim = as_bool(request.inputs.get("technology_claim", False))
    uses_external_content = as_bool(request.inputs.get("uses_external_content", False))
    outsourced_creative = as_bool(request.inputs.get("outsourced_creative", False))
    verify_trademark_search = as_bool(
        request.inputs.get("verify_trademark_search", False)
    )

    if not brand_name and not product_name:
        return _needs_ip_target(request)

    target = brand_name or product_name
    profile = get_ip_check_profile(
        has_logo=has_logo,
        technology_claim=technology_claim,
        uses_external_content=uses_external_content,
        outsourced_creative=outsourced_creative,
    )
    trademark_lookup = (
        lookup_trademark(target) if verify_trademark_search and target else None
    )
    needs_expert_review = profile.needs_expert_review or (
        trademark_lookup.needs_follow_up if trademark_lookup else False
    )
    status: AgentStatus = "needs_expert_review" if needs_expert_review else "completed"

    return AgentRunResponse(
        request_id=request.request_id,
        agent="IP 체크 에이전트",
        status=status,
        summary=f"{target}의 상표·저작권·기술권리 확인 필요 항목을 정리했습니다.",
        findings=_ip_findings(profile, trademark_lookup),
        risks=_ip_risks(profile, trademark_lookup),
        next_actions=_ip_next_actions(needs_expert_review, trademark_lookup),
        evidence=_ip_evidence(profile, needs_expert_review, trademark_lookup),
        confidence=AgentConfidence(
            score=0.68 if needs_expert_review else 0.78,
            reason=legal_confidence_reason(
                (
                    "입력값과 KIPRIS·국가법령정보센터 공식 URL을 연결한 사전 점검입니다. "
                    "동일·유사 판단, 등록 가능성, 특허성 판단은 실제 검색과 전문가 검토가 필요합니다."
                ),
                needs_expert_review=needs_expert_review,
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="legal_compliance",
            suggested_next_agent="legal_compliance_contract_review",
            reason="외주 제작물이 있으면 계약서의 권리 귀속 조항을 확인해야 합니다.",
        ),
    )


def _ip_findings(
    profile: IPCheckProfile,
    trademark_lookup: TrademarkLookup | None,
) -> list[AgentFinding]:
    findings = [
        AgentFinding(
            title="상표 선행조사",
            detail="브랜드명, 상품명, 로고는 사용 전 동일·유사 상표 검색이 필요합니다.",
            impact="high",
            evidence_ids=["ev_kipris", "ev_trademark"],
        ),
        AgentFinding(
            title="권리 귀속 확인",
            detail=", ".join(profile.required_checks),
            impact="high" if profile.needs_expert_review else "medium",
            evidence_ids=_ip_evidence_ids(profile),
        ),
    ]
    if trademark_lookup:
        findings.append(
            AgentFinding(
                title="KIPRIS 상표 실시간 조회",
                detail=trademark_lookup.detail,
                impact="high" if trademark_lookup.needs_follow_up else "medium",
                evidence_ids=["ev_kipris_trademark_api"],
            )
        )
    return findings


def _ip_risks(
    profile: IPCheckProfile,
    trademark_lookup: TrademarkLookup | None,
) -> list[AgentRisk]:
    risks = [
        AgentRisk(
            type="legal",
            level="high" if profile.needs_expert_review else "medium",
            description=", ".join(profile.risk_notes),
            recommended_action="상표 선행조사 후 출원 필요성을 변리사와 검토합니다.",
        )
    ]
    if trademark_lookup and trademark_lookup.needs_follow_up:
        risks.append(
            AgentRisk(
                type="legal",
                level="high",
                description=trademark_lookup.detail,
                recommended_action="동일·유사 상표, 지정상품, 출원상태를 KIPRIS와 변리사 검토로 재확인합니다.",
            )
        )
    return risks


def _ip_evidence_ids(profile: IPCheckProfile) -> list[str]:
    ids = {"ev_kipris", "ev_trademark"}
    profile_ids = {source.id for source in profile.evidence_sources}
    for evidence_id in [
        "ev_patent",
        "ev_trade_secret",
        "ev_copyright",
        "ev_copyright_center",
    ]:
        if evidence_id in profile_ids:
            ids.add(evidence_id)
    return sorted(ids)


def _ip_next_actions(
    needs_expert_review: bool,
    trademark_lookup: TrademarkLookup | None,
) -> list[AgentNextAction]:
    actions = [
        AgentNextAction(
            title="상표 선행조사",
            owner="user",
            due_hint="브랜드 공개 전",
            priority="P0",
        ),
        AgentNextAction(
            title="외주 산출물 권리 귀속 확인",
            owner="user",
            due_hint="디자인·개발 계약 전",
            priority="P1",
        ),
    ]
    if trademark_lookup and trademark_lookup.needs_follow_up:
        actions.append(
            AgentNextAction(
                title="KIPRIS 상표 조회 결과 재확인",
                owner="user",
                due_hint="브랜드 공개 전",
                priority="P0",
            )
        )
    if needs_expert_review:
        actions.append(
            AgentNextAction(
                title="변리사 또는 저작권 전문가 검토",
                owner="expert",
                due_hint="브랜드 공개 또는 기술 공개 전",
                priority="P0",
            )
        )
    return actions


def _ip_evidence(
    profile: IPCheckProfile,
    needs_expert_review: bool,
    trademark_lookup: TrademarkLookup | None,
) -> list[AgentEvidence]:
    checked_at = date.today().isoformat()
    sources = list(profile.evidence_sources)
    if trademark_lookup:
        sources.append(kipris_trademark_api_source())
    if needs_expert_review:
        sources.append(expert_review_source())
    return [_to_agent_evidence(source, checked_at) for source in sources]


def _to_agent_evidence(source: IPEvidenceSource, checked_at: str) -> AgentEvidence:
    return AgentEvidence(
        id=source.id,
        source_name=source.source_name,
        source_url=source.source_url,
        checked_at=checked_at,
        note=source.note,
    )


def _needs_ip_target(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="IP 체크 에이전트",
        status="needs_more_input",
        summary="IP 체크를 위해 브랜드명 또는 상품명이 필요합니다.",
        findings=[
            AgentFinding(
                title="검토 대상 입력 필요",
                detail="브랜드명, 상품명, 로고, 기술 아이디어 중 검토할 대상을 입력합니다.",
                impact="high",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="브랜드명 또는 상품명 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P0",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(score=0.35, reason="검토 대상이 없습니다."),
        handoff=AgentHandoff(),
    )
