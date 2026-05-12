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


DEFAULT_COST_SPLIT: dict[str, dict[str, float]] = {
    "cafe": {
        "보증금": 0.25,
        "인테리어": 0.30,
        "장비": 0.20,
        "초기재고": 0.15,
        "개업 준비비": 0.10,
    },
    "academy": {
        "보증금": 0.30,
        "인테리어": 0.28,
        "장비": 0.16,
        "교재/비품": 0.12,
        "개업 준비비": 0.14,
    },
    "beauty": {
        "보증금": 0.24,
        "인테리어": 0.32,
        "장비": 0.18,
        "소모품": 0.16,
        "개업 준비비": 0.10,
    },
    "ecommerce": {
        "보증금": 0.12,
        "촬영/상세페이지": 0.08,
        "장비": 0.15,
        "초기재고": 0.40,
        "물류/포장": 0.25,
    },
    "saas": {
        "보증금": 0.05,
        "개발/장비": 0.30,
        "인증/보안": 0.15,
        "마케팅": 0.20,
        "운영예비비": 0.30,
    },
    "general": {
        "보증금": 0.20,
        "인테리어": 0.25,
        "장비": 0.20,
        "초기재고": 0.20,
        "개업 준비비": 0.15,
    },
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    business_type = request.business_type or request.inputs.get(
        "business_type", "미정 업종"
    )
    budget = _extract_number(request.budget or request.inputs.get("budget") or 0)
    playbook_context_summary = summarize_playbook_context(request)
    playbook_context_detail = format_playbook_context_detail(request)
    cost_items = _normalize_cost_items(request.inputs.get("initial_cost_items"))
    estimated_items = _estimate_cost_items(business_type, budget)
    explicit_total = sum(item["amount"] for item in cost_items)
    estimated_total = sum(item["amount"] for item in estimated_items)
    budget_gap = budget - max(explicit_total, estimated_total)
    summary = f"{business_type} 창업의 초기비용 항목과 예산 적합도를 분해했습니다."
    if budget:
        summary = f"{summary} 입력 예산 {budget:,.0f}원 기준으로 검토했습니다."
    if playbook_context_summary:
        summary = f"{summary} 플레이북 근거: {playbook_context_summary}."

    findings = [
        AgentFinding(
            title="초기비용 범주",
            detail=_format_cost_items(cost_items or estimated_items),
            impact="high",
        ),
        AgentFinding(
            title="예산 적합도",
            detail=_format_budget_note(
                budget, explicit_total, estimated_total, budget_gap
            ),
            impact="medium" if budget_gap >= 0 else "high",
        ),
        AgentFinding(
            title="플레이북 컨텍스트",
            detail=playbook_context_detail,
            impact="medium",
        ),
    ]

    risks = [
        AgentRisk(
            type="finance",
            level="high" if budget_gap < 0 else "medium",
            description="초기투자 항목과 운영비가 섞이면 실제 필요자금이 과소추정될 수 있습니다.",
            recommended_action="개업비와 운영비를 분리해 항목별 금액을 다시 적습니다.",
            is_high_risk=budget_gap < 0,
        )
    ]

    return AgentRunResponse(
        request_id=request.request_id,
        agent="초기비용 산정 에이전트",
        status="completed",
        summary=summary,
        findings=findings,
        risks=risks,
        next_actions=[
            AgentNextAction(
                title="초기비용 명세서 작성",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="월 고정비와 BEP 연결",
                owner="agent",
                due_hint="명세서 작성 후",
                priority="P2",
            ),
        ],
        evidence=[
            AgentEvidence(
                id="ev_finance_tax_initial_cost_001",
                source_name="내부 초기비용 분해 규칙",
                source_url="",
                checked_at=date.today().isoformat(),
                note="예산 배분과 항목 분해를 위한 로컬 규칙이다. 실제 견적은 공급사/현장 데이터로 교체한다.",
            )
        ],
        confidence=AgentConfidence(
            score=0.82 if budget else 0.76,
            reason="입력 예산이 있으면 항목별 배분을 더 구체적으로 볼 수 있습니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="finance_tax",
            suggested_next_agent="finance_tax_bep_analysis",
            reason="초기비용 이후에는 손익분기점과 월 고정비를 연결해야 합니다.",
        ),
    )


def _normalize_cost_items(raw_items: Any) -> list[dict[str, Any]]:
    if raw_items is None:
        return []
    if isinstance(raw_items, dict):
        normalized = []
        for name, amount in raw_items.items():
            normalized.append({"name": str(name), "amount": _extract_number(amount)})
        return normalized
    if isinstance(raw_items, list):
        normalized = []
        for item in raw_items:
            if isinstance(item, dict):
                normalized.append(
                    {
                        "name": str(
                            item.get("name")
                            or item.get("label")
                            or item.get("category")
                            or "항목"
                        ),
                        "amount": _extract_number(
                            item.get("amount") or item.get("value") or 0
                        ),
                    }
                )
            else:
                normalized.append({"name": str(item), "amount": 0.0})
        return normalized
    if isinstance(raw_items, str):
        return [
            {"name": item.strip(), "amount": 0.0}
            for item in raw_items.split(",")
            if item.strip()
        ]
    return []


def _estimate_cost_items(business_type: str, budget: float) -> list[dict[str, Any]]:
    split = DEFAULT_COST_SPLIT.get(business_type, DEFAULT_COST_SPLIT["general"])
    base = budget if budget > 0 else 20_000_000
    return [
        {"name": name, "amount": round(base * ratio, 0)}
        for name, ratio in split.items()
    ]


def _format_cost_items(items: list[dict[str, Any]]) -> str:
    return ", ".join(f"{item['name']} {float(item['amount']):,.0f}원" for item in items)


def _format_budget_note(
    budget: float, explicit_total: float, estimated_total: float, budget_gap: float
) -> str:
    if budget <= 0:
        return "예산이 입력되지 않아 업종 기본 배분으로 초기비용을 추정했습니다."
    if explicit_total > 0:
        return f"입력 항목 합계 {explicit_total:,.0f}원, 예산 대비 잔액 {budget_gap:,.0f}원입니다."
    return f"업종 추정치 {estimated_total:,.0f}원 기준으로 예산 대비 잔액 {budget_gap:,.0f}원입니다."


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
