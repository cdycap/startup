from datetime import date
from typing import Any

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
from app.tools.finance_tax.financial_calculator import calculate_runway


def run(request: AgentRunRequest) -> AgentRunResponse:
    business_type = str(
        request.business_type or request.inputs.get("business_type") or "general"
    )
    cash_on_hand = _estimate_cash_on_hand(request)
    monthly_burn = _estimate_monthly_burn(request, business_type)
    playbook_context_summary = summarize_playbook_context(request)
    playbook_context_detail = format_playbook_context_detail(request)
    runway = calculate_runway(initial_cash=cash_on_hand, monthly_net_burn=monthly_burn)
    runway_months = _extract_number(runway.get("runway_months") or 0)
    risk_level = str(runway.get("risk_level") or "medium")
    summary = (
        f"{business_type} 기준 현금흐름과 런웨이를 정리했습니다. "
        f"보유현금 {cash_on_hand:,.0f}원, 월 소진액 {monthly_burn:,.0f}원 기준입니다."
    )
    if playbook_context_summary:
        summary = f"{summary} 플레이북 근거: {playbook_context_summary}."
    summary = f"{summary} 예상 런웨이는 {runway_months:,.1f}개월입니다."
    return AgentRunResponse(
        request_id=request.request_id,
        agent="현금흐름·런웨이 에이전트",
        status="completed",
        summary=summary,
        findings=[
            AgentFinding(
                title="현재 현금",
                detail=f"보유 현금은 {cash_on_hand:,.0f}원입니다.",
                impact="high",
            ),
            AgentFinding(
                title="월 소진액",
                detail=f"월 순소진액은 {monthly_burn:,.0f}원입니다.",
                impact="high",
            ),
            AgentFinding(
                title="런웨이 결과",
                detail=f"예상 런웨이는 {runway_months:,.1f}개월입니다.",
                impact="high",
            ),
            AgentFinding(
                title="플레이북 컨텍스트",
                detail=playbook_context_detail,
                impact="medium",
            ),
        ],
        risks=[
            AgentRisk(
                type="finance",
                level="high" if risk_level == "high" else "medium",
                description="월 소진액을 모르면 런웨이를 계산할 수 없습니다.",
                recommended_action="현금 유입과 유출을 월 단위로 나눠 기록합니다.",
                is_high_risk=runway_months < 3,
            )
        ],
        next_actions=[
            AgentNextAction(
                title="월별 현금 유입/유출 분류",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="소진 시점 계산",
                owner="agent",
                due_hint="분류 후",
                priority="P2",
            ),
        ],
        evidence=[
            AgentEvidence(
                id="ev_finance_tax_runway_001",
                source_name="내부 런웨이 계산 규칙",
                source_url="",
                checked_at=date.today().isoformat(),
                note="현금 소진과 런웨이를 계산하는 로컬 규칙이다. 실제 회계 데이터가 연결되면 대체한다.",
            )
        ],
        confidence=AgentConfidence(
            score=0.84 if cash_on_hand > 0 else 0.74,
            reason="실제 현금과 소진액 입력이 있으면 런웨이 산출의 신뢰도가 올라갑니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="quality_evidence",
            suggested_next_agent="quality_evidence_number_gap_challenge",
            reason="현금흐름과 런웨이는 숫자 검산이 특히 중요합니다.",
        ),
    )


def _estimate_cash_on_hand(request: AgentRunRequest) -> float:
    explicit = _extract_number(
        request.inputs.get("cash_on_hand")
        or request.inputs.get("initial_cash")
        or request.budget
        or 0
    )
    if explicit > 0:
        return explicit
    return 20_000_000.0


def _estimate_monthly_burn(request: AgentRunRequest, business_type: str) -> float:
    explicit = _extract_number(
        request.inputs.get("monthly_burn")
        or request.inputs.get("monthly_net_burn")
        or 0
    )
    if explicit > 0:
        return explicit
    base = {
        "cafe": 5_000_000.0,
        "academy": 6_500_000.0,
        "beauty": 4_500_000.0,
        "ecommerce": 3_800_000.0,
        "saas": 7_000_000.0,
        "general": 4_000_000.0,
    }.get(business_type, 4_000_000.0)
    fixed_cost = _extract_number(request.inputs.get("monthly_fixed_cost") or 0)
    if fixed_cost > 0:
        return fixed_cost + base * 0.35
    return base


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
