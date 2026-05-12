from typing import Any

from app.agents.subagents.trade_area_location.common import (
    TRADE_AREA_ANALYSIS,
    as_dict,
    as_list,
    evidence_ids,
    input_evidence,
)
from app.schemas.agent_contract import (
    AgentConfidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
)


def run_site_risk_check(request: AgentRunRequest) -> AgentRunResponse:
    site = as_dict(request.inputs.get("candidate_site"))
    field_notes = as_list(request.inputs.get("field_notes"))
    open_topics = _open_topics(site=site, field_notes=field_notes)
    evidence = input_evidence(request.inputs)

    return AgentRunResponse(
        request_id=request.request_id,
        agent="부동산 리스크·현장체크 에이전트",
        status="completed",
        summary=_summary(site=site, open_topics=open_topics),
        findings=_findings(
            site=site,
            field_notes=field_notes,
            open_topics=open_topics,
            evidence_ids_value=evidence_ids(evidence),
        ),
        risks=_risks(site=site, field_notes=field_notes, open_topics=open_topics),
        next_actions=_next_actions(site=site, open_topics=open_topics),
        evidence=evidence,
        confidence=AgentConfidence(
            score=_confidence_score(site=site, field_notes=field_notes),
            reason=_confidence_reason(site=site, field_notes=field_notes),
        ),
        handoff=_handoff(open_topics=open_topics),
    )


def _summary(*, site: dict[str, Any], open_topics: list[str]) -> str:
    if not site:
        return "후보 점포 정보가 없어 일반 현장체크 항목부터 정리해야 합니다."
    if open_topics:
        return f"현장 방문 전 확인할 남은 주제는 {', '.join(open_topics)}입니다."
    return "주요 현장체크 항목이 입력되어 상권·입지 판단에 재반영할 수 있습니다."


def _open_topics(*, site: dict[str, Any], field_notes: list[Any]) -> list[str]:
    if not site:
        return ["candidate_site", "utilities", "contract_terms", "field_notes"]

    topics = []
    if not site.get("utilities"):
        topics.append("utilities")
    if not site.get("pedestrian_flow") or not site.get("entrance_access"):
        topics.append("access_flow")
    if not site.get("visibility") or not site.get("signage"):
        topics.append("visibility_signage")
    if not site.get("restoration_clause") or not site.get("permitted_use"):
        topics.append("contract_terms")
    if not field_notes:
        topics.append("field_notes")
    return topics


def _findings(
    *,
    site: dict[str, Any],
    field_notes: list[Any],
    open_topics: list[str],
    evidence_ids_value: list[str],
) -> list[AgentFinding]:
    return [
        AgentFinding(
            title="현장 기록 상태",
            detail=(
                f"현장 기록 {len(field_notes)}건이 입력되었습니다."
                if field_notes
                else "사진, 시간대별 메모, 주변 환경 기록이 아직 없습니다."
            ),
            impact="low" if field_notes else "medium",
            evidence_ids=evidence_ids_value,
        ),
        AgentFinding(
            title="설비 확인",
            detail=(
                "설비 상태가 입력되었습니다."
                if site.get("utilities")
                else "전기, 수도, 배기, 냉난방 가능 용량 확인이 필요합니다."
            ),
            impact="high" if "utilities" in open_topics else "low",
            evidence_ids=evidence_ids_value,
        ),
        AgentFinding(
            title="동선·가시성 확인",
            detail=_flow_visibility_detail(site),
            impact="medium"
            if "access_flow" in open_topics or "visibility_signage" in open_topics
            else "low",
            evidence_ids=evidence_ids_value,
        ),
        AgentFinding(
            title="계약 전 질문",
            detail=_contract_question_detail(site),
            impact="high" if "contract_terms" in open_topics else "medium",
            evidence_ids=evidence_ids_value,
        ),
    ]


def _flow_visibility_detail(site: dict[str, Any]) -> str:
    available = []
    if site.get("pedestrian_flow"):
        available.append("보행 동선")
    if site.get("entrance_access"):
        available.append("입구 접근성")
    if site.get("visibility"):
        available.append("가시성")
    if site.get("signage"):
        available.append("간판 조건")
    if available:
        return f"확인된 항목: {', '.join(available)}"
    return "보행 동선, 입구 접근성, 가시성, 간판 조건 확인이 필요합니다."


def _contract_question_detail(site: dict[str, Any]) -> str:
    checked = []
    if site.get("restoration_clause"):
        checked.append("원상복구")
    if site.get("renewal_terms"):
        checked.append("갱신조건")
    if site.get("permitted_use"):
        checked.append("허용용도")
    if checked:
        return f"계약 전 확인된 항목: {', '.join(checked)}"
    return "원상복구, 갱신조건, 허용용도, 관리비 포함 범위 질문이 필요합니다."


def _risks(
    *,
    site: dict[str, Any],
    field_notes: list[Any],
    open_topics: list[str],
) -> list[AgentRisk]:
    if not site:
        return [
            AgentRisk(
                type="data",
                level="high",
                description="후보 점포 정보가 없어 현장 체크리스트를 일반형으로만 만들 수 있습니다.",
                recommended_action="후보 점포 주소와 기본 조건을 입력한 뒤 현장체크를 다시 실행하세요.",
            )
        ]

    risks = []
    if "utilities" in open_topics:
        risks.append(
            AgentRisk(
                type="operation",
                level="high",
                description="설비 확인이 없으면 공사비, 인허가, 오픈 일정 리스크가 커집니다.",
                recommended_action="시공업체와 전기·수도·배기·냉난방 용량을 현장에서 확인하세요.",
            )
        )
    if "contract_terms" in open_topics:
        risks.append(
            AgentRisk(
                type="legal",
                level="medium",
                description="계약 특약 조항을 확인하지 않아 서명 전 법률 검토가 필요합니다.",
                recommended_action="원상복구, 갱신조건, 허용용도, 관리비 범위를 서면으로 확인하세요.",
            )
        )
    if "access_flow" in open_topics or "visibility_signage" in open_topics:
        risks.append(
            AgentRisk(
                type="market",
                level="medium",
                description="동선·가시성 확인이 부족하면 실제 유입 가능성 판단이 흔들립니다.",
                recommended_action="평일/주말 시간대별 보행 흐름과 간판 시야를 사진으로 기록하세요.",
            )
        )
    if "field_notes" in open_topics:
        risks.append(
            AgentRisk(
                type="data",
                level="medium",
                description="현장 사진과 시간대별 메모가 없어 재검토 근거가 약합니다.",
                recommended_action="전면, 입구, 설비, 주변 공실, 시간대별 유동을 사진과 메모로 남기세요.",
            )
        )
    if not field_notes and not risks:
        risks.append(
            AgentRisk(
                type="data",
                level="low",
                description="현장 기록을 추가하면 판단 근거를 더 명확히 남길 수 있습니다.",
                recommended_action="2차 방문 전 사진과 메모 템플릿을 준비하세요.",
            )
        )
    return risks


def _next_actions(
    *, site: dict[str, Any], open_topics: list[str]
) -> list[AgentNextAction]:
    actions = []
    if not site:
        actions.append(
            AgentNextAction(
                title="후보 점포 기본정보 입력",
                owner="user",
                due_hint="현장 방문 전",
                priority="P0",
            )
        )
    if "utilities" in open_topics:
        actions.append(
            AgentNextAction(
                title="시공업체 설비 확인 질문 작성",
                owner="agent",
                due_hint="현장 방문 전",
                priority="P0",
            )
        )
    if "contract_terms" in open_topics:
        actions.append(
            AgentNextAction(
                title="임대인·중개사 계약 전 질문 정리",
                owner="agent",
                due_hint="계약 협의 전",
                priority="P0",
            )
        )
    if "access_flow" in open_topics or "visibility_signage" in open_topics:
        actions.append(
            AgentNextAction(
                title="보행 동선·간판 시야 현장 사진 확보",
                owner="user",
                due_hint="현장 방문 중",
                priority="P1",
            )
        )
    actions.append(
        AgentNextAction(
            title="현장 방문 결과를 상권·입지 판단에 재반영",
            owner="agent",
            due_hint="현장 방문 후",
            priority="P2",
        )
    )
    return actions


def _confidence_score(*, site: dict[str, Any], field_notes: list[Any]) -> float:
    if not site:
        return 0.3
    score = 0.45
    if site.get("utilities"):
        score += 0.15
    if site.get("restoration_clause") and site.get("permitted_use"):
        score += 0.15
    if site.get("pedestrian_flow") and site.get("visibility"):
        score += 0.1
    if field_notes:
        score += 0.15
    return min(score, 0.85)


def _confidence_reason(*, site: dict[str, Any], field_notes: list[Any]) -> str:
    if not site:
        return "후보 점포 정보가 없어 일반 체크리스트 수준으로만 판단했습니다."
    if field_notes:
        return "점포 정보와 현장 기록이 있어 체크리스트 우선순위를 구체화했습니다."
    return "점포 정보는 있으나 현장 기록이 없어 확인 질문 중심으로 판단했습니다."


def _handoff(*, open_topics: list[str]) -> AgentHandoff:
    if "contract_terms" in open_topics:
        return AgentHandoff(
            suggested_next_manager="legal_compliance",
            suggested_next_agent="legal_compliance_contract_review",
            reason="계약 전 특약 조항 확인과 전문가 검토가 필요합니다.",
        )
    if "utilities" in open_topics:
        return AgentHandoff(
            suggested_next_manager="operations_it",
            suggested_next_agent="operations_it_sop_process",
            reason="설비와 운영 동선 리스크를 오픈 준비 절차에 반영해야 합니다.",
        )
    return AgentHandoff(
        suggested_next_manager="trade_area_location",
        suggested_next_agent=TRADE_AREA_ANALYSIS,
        reason="현장 확인 결과를 상권과 입지 종합 판단에 다시 반영할 차례입니다.",
    )
