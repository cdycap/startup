from app.agents.subagents.trade_area_location.common import (
    STORE_EVALUATION,
    TRADE_AREA_ANALYSIS,
    as_dict,
    as_list,
    competition_level,
    evidence_ids,
    input_evidence,
    numeric_values,
)
from app.schemas.agent_contract import (
    AgentConfidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
    ImpactLevel,
)


def run_competition_foot_traffic(request: AgentRunRequest) -> AgentRunResponse:
    inputs = request.inputs
    competitors = as_list(inputs.get("competitors"))
    counts_by_radius = as_dict(inputs.get("competitor_counts_by_radius"))
    footfall = as_dict(inputs.get("footfall"))
    nearby_facilities = as_list(inputs.get("nearby_facilities"))
    customer_area = as_dict(inputs.get("customer_area"))
    trade_area_data = as_dict(inputs.get("trade_area_data"))
    highest_count = max([len(competitors), *numeric_values(counts_by_radius)] or [0])
    density_level = competition_level(highest_count)
    footfall_quality = _footfall_quality(footfall)
    evidence = input_evidence(inputs)

    return AgentRunResponse(
        request_id=request.request_id,
        agent="경쟁밀도·유동인구·고객권역 에이전트",
        status="completed",
        summary="경쟁밀도와 유동인구는 반경·시간대·고객권역을 나눠 봐야 합니다.",
        findings=[
            AgentFinding(
                title="반경별 경쟁밀도",
                detail=_competition_detail(
                    competitors=competitors,
                    counts_by_radius=counts_by_radius,
                    density_level=density_level,
                ),
                impact=density_level,
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="시간대별 유동",
                detail=_footfall_detail(footfall_quality),
                impact="low" if footfall_quality == "segmented" else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="배후수요 신호",
                detail=(
                    f"입력된 배후시설은 {len(nearby_facilities)}개입니다."
                    if nearby_facilities
                    else "학교, 오피스, 주거단지 같은 배후시설 정보가 부족합니다."
                ),
                impact="medium" if nearby_facilities else "high",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="고객권역",
                detail="고객권역 정보가 입력되었습니다."
                if customer_area
                else "도보권, 생활권, 차량권 구분이 필요합니다.",
                impact="low" if customer_area else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="조회 데이터 상태",
                detail=(
                    "외부 상권 조회 데이터가 제공되었습니다."
                    if trade_area_data
                    else "외부 상권 조회 데이터가 아직 없습니다."
                ),
                impact="low" if trade_area_data else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
        ],
        risks=_risks(
            density_level=density_level,
            competitors=competitors,
            counts_by_radius=counts_by_radius,
            footfall=footfall,
            customer_area=customer_area,
            trade_area_data=trade_area_data,
        ),
        next_actions=_next_actions(
            counts_by_radius=counts_by_radius,
            footfall=footfall,
            customer_area=customer_area,
            trade_area_data=trade_area_data,
        ),
        evidence=evidence,
        confidence=AgentConfidence(
            score=min(
                0.85,
                0.3
                + (0.1 if competitors else 0)
                + (0.15 if counts_by_radius else 0)
                + (0.15 if footfall else 0)
                + (0.1 if customer_area else 0)
                + (0.15 if trade_area_data else 0),
            ),
            reason="경쟁점, 반경별 수, 유동, 고객권역, 외부 데이터 확보 여부를 기준으로 판단했습니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="trade_area_location",
            suggested_next_agent=STORE_EVALUATION
            if footfall and customer_area and trade_area_data
            else TRADE_AREA_ANALYSIS,
            reason=(
                "경쟁·유동 해석이 가능하므로 후보 점포 단위 평가로 넘어갈 수 있습니다."
                if footfall and customer_area and trade_area_data
                else "경쟁·유동·고객권역 보강 결과를 상권 종합 판단에 다시 반영해야 합니다."
            ),
        ),
    )


def _risks(
    *,
    density_level: ImpactLevel,
    competitors: list[object],
    counts_by_radius: dict[str, object],
    footfall: dict[str, object],
    customer_area: dict[str, object],
    trade_area_data: dict[str, object],
) -> list[AgentRisk]:
    risks = []
    if density_level == "high":
        risks.append(
            AgentRisk(
                type="market",
                level="high",
                description="경쟁밀도가 높아 가격, 메뉴, 리뷰, 회전율 차별화가 필요합니다.",
                recommended_action="핵심 경쟁점의 가격대, 대표 메뉴, 피크타임 점유를 비교하세요.",
            )
        )
    if not counts_by_radius:
        risks.append(
            AgentRisk(
                type="data",
                level="medium",
                description="반경별 경쟁점 수가 없어 과밀 판단이 거칠 수 있습니다.",
                recommended_action="300m, 500m, 1000m 반경별 경쟁점 수를 분리하세요.",
            )
        )
    if not footfall:
        risks.append(
            AgentRisk(
                type="data",
                level="medium",
                description="시간대별 유동인구가 없어 수요의 질을 판단하기 어렵습니다.",
                recommended_action="평일/주말, 출근/점심/퇴근/저녁 시간대를 분리해 관찰하세요.",
            )
        )
    if not customer_area:
        risks.append(
            AgentRisk(
                type="market",
                level="medium",
                description="고객권역이 불명확하면 실제 방문 가능 고객을 과대평가할 수 있습니다.",
                recommended_action="도보 5분, 10분, 차량권, 배달권을 구분해 정리하세요.",
            )
        )
    if not competitors and not trade_area_data:
        risks.append(
            AgentRisk(
                type="data",
                level="high",
                description="경쟁점 목록과 외부 조회 데이터가 모두 없어 비교 근거가 약합니다.",
                recommended_action="지도 검색 또는 상권 API로 업소 목록을 먼저 확보하세요.",
            )
        )
    return risks


def _next_actions(
    *,
    counts_by_radius: dict[str, object],
    footfall: dict[str, object],
    customer_area: dict[str, object],
    trade_area_data: dict[str, object],
) -> list[AgentNextAction]:
    actions = []
    if not counts_by_radius:
        actions.append(
            AgentNextAction(
                title="300m/500m/1000m 반경별 경쟁점 수 정리",
                owner="agent",
                due_hint="상권 후보 비교 전",
                priority="P0",
            )
        )
    if not footfall:
        actions.append(
            AgentNextAction(
                title="평일·주말·피크타임 유동 관찰",
                owner="user",
                due_hint="현장 방문 시",
                priority="P0",
            )
        )
    if not customer_area:
        actions.append(
            AgentNextAction(
                title="도보권·생활권·차량권 고객권역 구분",
                owner="agent",
                due_hint="입지 평가 전",
                priority="P1",
            )
        )
    if not trade_area_data:
        actions.append(
            AgentNextAction(
                title="상권 조회 도구 연결 후 업소·유동 데이터 보강",
                owner="agent",
                due_hint="도구 연동 시",
                priority="P2",
            )
        )
    return actions or [
        AgentNextAction(
            title="후보 점포 단위 입지 평가로 이동",
            owner="agent",
            due_hint="경쟁·유동 해석 후",
            priority="P1",
        )
    ]


def _footfall_quality(footfall: dict[str, object]) -> str:
    if not footfall:
        return "missing"
    if len(footfall) >= 4:
        return "segmented"
    return "partial"


def _competition_detail(
    *,
    competitors: list[object],
    counts_by_radius: dict[str, object],
    density_level: ImpactLevel,
) -> str:
    if counts_by_radius:
        radius_summary = ", ".join(
            f"{radius}: {count}" for radius, count in counts_by_radius.items()
        )
        return f"반경별 경쟁점 수가 입력되었습니다({radius_summary}). 최고 경쟁밀도는 {density_level}입니다."
    return (
        f"경쟁점 목록 {len(competitors)}개만 입력되었습니다. "
        "300m, 500m, 1000m 반경별 수를 나눠야 과밀 여부가 선명해집니다."
    )


def _footfall_detail(footfall_quality: str) -> str:
    if footfall_quality == "segmented":
        return "시간대별 유동 정보가 충분히 분리되어 있습니다."
    if footfall_quality == "partial":
        return "유동 정보가 일부만 있어 평일/주말과 피크타임 분리가 더 필요합니다."
    return "유동인구 데이터가 아직 없어 실제 구매 전환 가능성 판단이 제한됩니다."
