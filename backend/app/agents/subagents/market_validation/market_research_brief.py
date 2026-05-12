from typing import Any

from app.schemas.agent_contract import AgentFinding, AgentNextAction
from app.tools.market_validation.seoul_sales_csv import SalesMarketSummary


def build_manager_brief(
    summary: SalesMarketSummary,
    local_interpretation: Any | None,
) -> AgentFinding:
    derived = summary.derived
    totals = summary.totals
    demand_signal = _demand_signal(totals.get("sales_amount", 0.0))
    local_note = (
        f" 세부 입지 가설은 {local_interpretation.requested_region} 내부 구역별로 "
        "분리해 경쟁·MVP 단계에 넘깁니다."
        if local_interpretation is not None
        else ""
    )
    recommendation_note = _recommendation_note(summary)
    detail = (
        f"매니저 전달 요약: {summary.requested_region} / "
        f"{', '.join(summary.business_keywords)} / 기준 {summary.latest_period}. "
        f"수요 신호는 {demand_signal}이며, 가장 강한 시간대는 "
        f"{derived.get('top_time_slot', '')}, 고객 연령 신호는 "
        f"{derived.get('top_age_group', '')}, 추정 객단가는 "
        f"{derived.get('average_ticket', 0):,.0f}원입니다. "
        f"다음 단계에서는 이 신호를 고객군, 경쟁 대체재, MVP 메뉴·가격 검증 입력으로 사용합니다."
        f"{recommendation_note}{local_note}"
    )
    return AgentFinding(
        title="매니저 전달 브리핑",
        detail=detail,
        impact="high",
        evidence_ids=["ev_seoul_sales_csv"],
    )


def build_manager_handoff_action(summary: SalesMarketSummary) -> AgentNextAction:
    return AgentNextAction(
        title=(
            f"{summary.requested_region} 시장 신호를 경쟁·MVP 검증 입력으로 전달"
        ),
        owner="agent",
        due_hint="시장조사 완료 직후",
        priority="P1",
    )


def _demand_signal(sales_amount: float) -> str:
    if sales_amount >= 100_000_000_000:
        return "매우 큼"
    if sales_amount >= 10_000_000_000:
        return "큼"
    if sales_amount >= 1_000_000_000:
        return "중간 이상"
    if sales_amount > 0:
        return "초기 확인 필요"
    return "판단 보류"


def _recommendation_note(summary: SalesMarketSummary) -> str:
    recommendations = getattr(summary, "recommendations", [])
    if not recommendations:
        return ""
    top = recommendations[0]
    return (
        f" 행정동·업종 매트릭스의 1순위 후보는 "
        f"{top.admin_dong_name} {top.recommended_item}입니다."
    )
