from datetime import date
from typing import Any

from typing import Literal

from app.playbooks.runtime import (
    format_playbook_context_detail,
    summarize_playbook_context,
)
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
from app.tools.finance_tax.financial_calculator import calculate_bep


DEFAULT_MARGIN_PROFILE = {
    "cafe": {
        "fixed_cost_ratio": 0.28,
        "variable_cost_rate": 0.38,
        "average_order_value": 15000,
    },
    "academy": {
        "fixed_cost_ratio": 0.24,
        "variable_cost_rate": 0.22,
        "average_order_value": 180000,
    },
    "beauty": {
        "fixed_cost_ratio": 0.26,
        "variable_cost_rate": 0.28,
        "average_order_value": 70000,
    },
    "ecommerce": {
        "fixed_cost_ratio": 0.18,
        "variable_cost_rate": 0.46,
        "average_order_value": 45000,
    },
    "saas": {
        "fixed_cost_ratio": 0.22,
        "variable_cost_rate": 0.16,
        "average_order_value": 90000,
    },
    "general": {
        "fixed_cost_ratio": 0.2,
        "variable_cost_rate": 0.3,
        "average_order_value": 30000,
    },
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    business_type = str(
        request.business_type or request.inputs.get("business_type") or "general"
    )
    monthly_fixed_cost = _estimate_fixed_cost(request, business_type)
    average_order_value = _estimate_average_order_value(request, business_type)
    variable_cost_rate = _estimate_variable_cost_rate(request, business_type)
    daily_customers = _extract_number(request.inputs.get("daily_customers") or 0)
    monthly_customers = _extract_number(request.inputs.get("monthly_customers") or 0)
    playbook_context_summary = summarize_playbook_context(request)
    playbook_context_detail = format_playbook_context_detail(request)

    bep = calculate_bep(
        monthly_fixed_cost=monthly_fixed_cost,
        average_order_value=average_order_value,
        variable_cost_rate=variable_cost_rate,
    )
    monthly_bep_units = bep["monthly_bep_units"]
    monthly_bep_sales = bep["monthly_bep_sales"]
    daily_bep_units = monthly_bep_units / 30 if monthly_bep_units else 0.0
    coverage_ratio = (
        monthly_customers / monthly_bep_units if monthly_bep_units > 0 else 0.0
    )

    summary = (
        f"{business_type} 기준 손익분기점(BEP) 분석을 정리했습니다. "
        f"월 고정비 {monthly_fixed_cost:,.0f}원, BEP 매출 {monthly_bep_sales:,.0f}원 기준입니다."
    )
    if playbook_context_summary:
        summary = f"{summary} 플레이북 근거: {playbook_context_summary}."
    if monthly_customers > 0:
        summary = f"{summary} 월 고객수 {monthly_customers:,.0f}명도 반영했습니다."
    if daily_customers > 0:
        summary = f"{summary} 일 고객수 {daily_customers:,.0f}명도 반영했습니다."

    findings = [
        AgentFinding(
            title="고정비 확인",
            detail=f"월 고정비는 {monthly_fixed_cost:,.0f}원입니다.",
            impact="high",
        ),
        AgentFinding(
            title="단가 확인",
            detail=f"객단가 또는 평균 주문금액은 {average_order_value:,.0f}원입니다.",
            impact="medium",
        ),
        AgentFinding(
            title="BEP 결과",
            detail=(
                f"월 BEP 판매량 {monthly_bep_units:,.1f}건, "
                f"일 BEP 판매량 {daily_bep_units:,.1f}건, "
                f"월 BEP 매출 {monthly_bep_sales:,.0f}원입니다."
            ),
            impact="high",
        ),
        AgentFinding(
            title="커버리지",
            detail=(
                f"월 고객수 {monthly_customers:,.0f}명 기준 커버리지 {coverage_ratio:,.2f}배입니다."
                if monthly_customers > 0
                else "월 고객수 입력이 없어 커버리지를 추정하지 못했습니다."
            ),
            impact="medium",
        ),
        AgentFinding(
            title="플레이북 컨텍스트",
            detail=playbook_context_detail,
            impact="medium",
        ),
    ]

    risk_level: Literal["low", "medium", "high"] = (
        "high" if monthly_bep_units > 0 and coverage_ratio < 1 else "medium"
    )
    risks = [
        AgentRisk(
            type="finance",
            level=risk_level,
            description="고정비와 객단가가 불명확하면 BEP 추정이 의미를 잃습니다.",
            recommended_action="고정비, 변동비, 객단가, 회전율을 분리해 다시 계산합니다.",
            is_high_risk=coverage_ratio > 0 and coverage_ratio < 1,
        )
    ]

    return AgentRunResponse(
        request_id=request.request_id,
        agent="손익분기점·BEP 에이전트",
        status="completed",
        summary=summary,
        findings=findings,
        risks=risks,
        next_actions=[
            AgentNextAction(
                title="고정비/변동비 목록 확정",
                owner="user",
                due_hint="다음 입력",
                priority="P1",
            ),
            AgentNextAction(
                title="BEP 계산식 정리",
                owner="agent",
                due_hint="목록 확정 후",
                priority="P2",
            ),
        ],
        evidence=[
            AgentEvidence(
                id="ev_finance_tax_bep_001",
                source_name="내부 BEP 계산 규칙",
                source_url="",
                checked_at=date.today().isoformat(),
                note="업종 기본 객단가/변동비율을 통해 BEP를 산출하는 로컬 규칙이다.",
            )
        ],
        confidence=AgentConfidence(
            score=0.84 if monthly_fixed_cost > 0 else 0.76,
            reason="수치 입력이 있을수록 BEP 해석이 더 정확해집니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="finance_tax",
            suggested_next_agent="finance_tax_cashflow_runway",
            reason="BEP 다음에는 월별 현금흐름과 런웨이를 확인하는 것이 자연스럽습니다.",
        ),
    )


def _estimate_fixed_cost(request: AgentRunRequest, business_type: str) -> float:
    explicit = _extract_number(request.inputs.get("monthly_fixed_cost") or 0)
    if explicit > 0:
        return explicit
    items = request.inputs.get("fixed_cost_items")
    if isinstance(items, dict):
        total = sum(_extract_number(value) for value in items.values())
        if total > 0:
            return total
    base_budget = _extract_number(request.budget or request.inputs.get("budget") or 0)
    if base_budget > 0:
        ratio = DEFAULT_MARGIN_PROFILE.get(
            business_type, DEFAULT_MARGIN_PROFILE["general"]
        )["fixed_cost_ratio"]
        return round(base_budget * ratio, 0)
    return 3_000_000.0


def _estimate_average_order_value(
    request: AgentRunRequest, business_type: str
) -> float:
    explicit = _extract_number(request.inputs.get("average_order_value") or 0)
    if explicit > 0:
        return explicit
    return DEFAULT_MARGIN_PROFILE.get(business_type, DEFAULT_MARGIN_PROFILE["general"])[
        "average_order_value"
    ]


def _estimate_variable_cost_rate(request: AgentRunRequest, business_type: str) -> float:
    explicit = _extract_number(request.inputs.get("variable_cost_rate") or 0)
    if explicit > 0:
        return min(explicit, 0.95)
    return DEFAULT_MARGIN_PROFILE.get(business_type, DEFAULT_MARGIN_PROFILE["general"])[
        "variable_cost_rate"
    ]


def _extract_number(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace(",", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return 0.0
    return 0.0
