from typing import Any

from app.agents.subagents.trade_area_location.common import (
    LEASE_TERMS,
    SITE_RISK_CHECK,
    as_dict,
    as_list,
    evidence_ids,
    input_evidence,
    missing_fields,
    number,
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

GROUND_FLOOR_VALUES = {"1F", "1층", "ground", "Ground", "GROUND"}
MIN_FRONT_WIDTH_M = 3.0
MIN_AREA_M2 = 20.0


def run_store_evaluation(request: AgentRunRequest) -> AgentRunResponse:
    site = as_dict(request.inputs.get("candidate_site"))
    field_notes = as_list(request.inputs.get("field_notes"))
    missing = missing_fields(
        site,
        [
            "address",
            "floor",
            "area_m2",
            "front_width_m",
            "visibility",
            "parking",
            "pedestrian_flow",
            "entrance_access",
            "layout",
            "utilities",
        ],
    )
    site_quality = _site_quality(site)
    evidence = input_evidence(request.inputs)
    if not site:
        risks = [
            AgentRisk(
                type="data",
                level="high",
                description="후보 점포 정보가 없어 입지 평가를 진행하기 어렵습니다.",
                recommended_action="주소, 층수, 면적, 가시성, 임대 조건을 먼저 입력하세요.",
            )
        ]
        score = 0.25
    else:
        risks = _risks(site, missing)
        score = min(
            0.85, 0.35 + min(len(site) / 12, 0.35) + (0.15 if field_notes else 0)
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="입지·점포 평가 에이전트",
        status="completed",
        summary=(
            f"후보 점포는 층수({_value(site, 'floor')})와 가시성({_value(site, 'visibility')})을 기준으로 "
            f"{site_quality} 수준의 현장 검토가 필요합니다."
        ),
        findings=[
            AgentFinding(
                title="점포 기본 조건",
                detail=(
                    f"층수는 {_value(site, 'floor')}, 면적은 {_value(site, 'area_m2')}, "
                    f"전면 폭은 {_value(site, 'front_width_m')}로 입력되었습니다."
                ),
                impact="low" if site_quality == "양호" else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="가시성·간판",
                detail=_visibility_detail(site),
                impact="low"
                if site.get("visibility") and site.get("signage")
                else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="접근성·동선",
                detail=_access_detail(site),
                impact="low"
                if site.get("pedestrian_flow") and site.get("entrance_access")
                else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="공간·설비",
                detail=_layout_utility_detail(site),
                impact="low"
                if site.get("layout") and site.get("utilities")
                else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="현장 기록",
                detail=(
                    f"현장 기록 {len(field_notes)}건이 입력되었습니다."
                    if field_notes
                    else "사진, 메모, 시간대별 관찰 기록이 아직 없습니다."
                ),
                impact="low" if field_notes else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
        ],
        risks=risks,
        next_actions=_next_actions(
            site=site,
            missing=missing,
            field_notes=field_notes,
        ),
        evidence=evidence,
        confidence=AgentConfidence(
            score=score,
            reason=(
                "후보 점포 정보가 없어 입력 보강이 먼저 필요합니다."
                if not site
                else (
                    "점포 정보와 현장 기록이 있어 1차 입지 평가 신뢰도를 높일 수 있습니다."
                    if field_notes
                    else "점포 기본 정보는 있으나 사진과 현장 메모가 없어 보수적으로 판단했습니다."
                )
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="trade_area_location",
            suggested_next_agent=LEASE_TERMS
            if site.get("monthly_rent") or site.get("premium")
            else SITE_RISK_CHECK,
            reason=(
                "점포 조건과 함께 임대료, 보증금, 권리금 부담을 검토해야 합니다."
                if site.get("monthly_rent") or site.get("premium")
                else "입지 평가 입력을 바탕으로 현장 체크리스트를 보강해야 합니다."
            ),
        ),
    )


def _site_quality(site: dict[str, Any]) -> str:
    if not site:
        return "낮은 신뢰도"
    positive_signals = 0
    if str(site.get("floor")) in GROUND_FLOOR_VALUES:
        positive_signals += 1
    if number(site.get("front_width_m")) >= MIN_FRONT_WIDTH_M:
        positive_signals += 1
    if site.get("visibility"):
        positive_signals += 1
    if site.get("pedestrian_flow"):
        positive_signals += 1
    if site.get("utilities"):
        positive_signals += 1
    if positive_signals >= 4:
        return "양호"
    if positive_signals >= 2:
        return "보통"
    return "주의"


def _visibility_detail(site: dict[str, Any]) -> str:
    visibility = site.get("visibility")
    signage = site.get("signage")
    if visibility and signage:
        return f"가시성 메모와 간판 조건이 입력되었습니다: {visibility} / {signage}"
    return "가시성과 간판 설치 가능 여부를 함께 확인해야 합니다."


def _access_detail(site: dict[str, Any]) -> str:
    parts = []
    if site.get("pedestrian_flow"):
        parts.append("보행 동선 입력")
    if site.get("entrance_access"):
        parts.append("입구 접근성 입력")
    if site.get("parking"):
        parts.append("주차 정보 입력")
    if parts:
        return ", ".join(parts) + " 상태입니다."
    return "보행 동선, 입구 접근성, 주차 정보를 추가로 확인해야 합니다."


def _layout_utility_detail(site: dict[str, Any]) -> str:
    layout = site.get("layout")
    utilities = site.get("utilities")
    if layout and utilities:
        return "공간 구성과 설비 상태가 모두 입력되었습니다."
    if layout:
        return "공간 구성은 입력되었지만 전기·수도·배기 등 설비 확인이 필요합니다."
    if utilities:
        return "설비 상태는 입력되었지만 좌석·대기·작업 동선 확인이 필요합니다."
    return "공간 구성과 설비 상태가 모두 부족합니다."


def _next_actions(
    *, site: dict[str, Any], missing: list[str], field_notes: list[Any]
) -> list[AgentNextAction]:
    actions = []
    if missing:
        actions.append(
            AgentNextAction(
                title="누락된 점포 정보 보강",
                owner="user",
                due_hint="다음 현장 방문",
                priority="P0",
            )
        )
    if not field_notes:
        actions.append(
            AgentNextAction(
                title="점포 전면·입구·보행 동선·설비 사진 확보",
                owner="user",
                due_hint="현장 방문 시",
                priority="P0",
            )
        )
    if site.get("monthly_rent") or site.get("premium"):
        actions.append(
            AgentNextAction(
                title="임대료·권리금·계약조건 에이전트로 비용 리스크 검토",
                owner="agent",
                due_hint="계약 협의 전",
                priority="P1",
            )
        )
    actions.append(
        AgentNextAction(
            title="현장 체크리스트로 재방문 질문 정리",
            owner="agent",
            due_hint="2차 방문 전",
            priority="P2",
        )
    )
    return actions


def _risks(site: dict[str, Any], missing: list[str]) -> list[AgentRisk]:
    risks = []
    if missing:
        risks.append(
            AgentRisk(
                type="data",
                level="medium",
                description=f"점포 평가 권장 입력이 부족합니다: {', '.join(missing)}",
                recommended_action="현장 방문 시 누락 항목을 사진과 메모로 보강하세요.",
            )
        )
    if str(site.get("floor")) not in GROUND_FLOOR_VALUES:
        risks.append(
            AgentRisk(
                type="operation",
                level="medium",
                description="1층이 아니거나 층수 정보가 불명확하면 유입률과 가시성이 낮아질 수 있습니다.",
                recommended_action="계단, 엘리베이터, 간판 시야, 목적 방문 가능성을 확인하세요.",
            )
        )
    if 0 < number(site.get("area_m2")) < MIN_AREA_M2:
        risks.append(
            AgentRisk(
                type="operation",
                level="medium",
                description="면적이 작아 좌석, 대기, 작업 동선이 충돌할 수 있습니다.",
                recommended_action="좌석 수, 카운터 위치, 대기 공간을 도면 수준으로 확인하세요.",
            )
        )
    if not site.get("utilities"):
        risks.append(
            AgentRisk(
                type="operation",
                level="high",
                description="전기, 수도, 배기, 냉난방 등 설비 확인이 없으면 공사비가 커질 수 있습니다.",
                recommended_action="시공업체와 현장 설비 용량, 배기 가능 여부를 확인하세요.",
            )
        )
    return risks


def _value(values: dict[str, Any], key: str) -> object:
    return values.get(key) or "미입력"
