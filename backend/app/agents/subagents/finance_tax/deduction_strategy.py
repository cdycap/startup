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


def run(request: AgentRunRequest) -> AgentRunResponse:
    business_type = request.business_type or request.inputs.get(
        "business_type", "general"
    )
    investment_amount = _extract_number(
        request.inputs.get("investment_amount") or request.budget or 0
    )
    hire_count = int(_extract_number(request.inputs.get("new_hire_count") or 0))
    deduction_targets = _normalize_list(
        request.inputs.get("deduction_targets") or request.inputs.get("targets")
    )
    deduction_profile = _classify_targets(deduction_targets)
    tax_related = investment_amount > 0 or bool(deduction_profile["tax"])
    labor_related = hire_count > 0 or bool(deduction_profile["labor"])
    insurance_related = bool(deduction_profile["insurance"])
    playbook_context_summary = summarize_playbook_context(request)
    playbook_context_detail = format_playbook_context_detail(request)

    categories = _build_categories(
        tax_related=tax_related,
        labor_related=labor_related,
        insurance_related=insurance_related,
    )

    summary = f"{business_type} 기준 공제·절세 후보를 {', '.join(categories)} 축으로 정리했습니다."
    if deduction_targets:
        summary = (
            f"{summary} 입력 항목 {len(deduction_targets)}건을 기준으로 분류했습니다."
        )
    if playbook_context_summary:
        summary = f"{summary} 플레이북 근거: {playbook_context_summary}."

    findings = [
        AgentFinding(
            title="세무 공제 후보",
            detail=_build_tax_note(investment_amount, deduction_profile["tax"]),
            impact="high" if tax_related else "medium",
        ),
        AgentFinding(
            title="노무 공제 후보",
            detail=_build_labor_note(hire_count, deduction_profile["labor"]),
            impact="high" if labor_related else "medium",
        ),
        AgentFinding(
            title="보험 공제 후보",
            detail=_build_insurance_note(deduction_profile["insurance"]),
            impact="high" if insurance_related else "medium",
        ),
        AgentFinding(
            title="우선 검토 순서",
            detail=_build_priority_note(categories, deduction_profile),
            impact="medium",
        ),
        AgentFinding(
            title="플레이북 컨텍스트",
            detail=playbook_context_detail,
            impact="medium",
        ),
    ]

    needs_expert_review = bool(
        request.constraints.needs_expert_review
        or request.inputs.get("high_risk")
        or tax_related
        or insurance_related
    )

    risks = [
        AgentRisk(
            type="tax",
            level="high" if tax_related else "medium",
            description="세액공제와 비용처리는 적용 요건, 지출 시점, 증빙에 따라 결론이 달라집니다.",
            recommended_action="공제 대상, 금액, 시점, 증빙을 분리해 최신 규정과 대조합니다.",
            is_high_risk=tax_related,
        ),
        AgentRisk(
            type="people",
            level="high" if labor_related else "medium",
            description="4대보험과 인건비 공제는 고용형태, 급여 구조, 계약 구분을 함께 봐야 합니다.",
            recommended_action="근로계약, 급여, 보험 적용 대상을 먼저 고정합니다.",
            is_high_risk=labor_related,
        ),
    ]
    if insurance_related:
        risks.append(
            AgentRisk(
                type="legal",
                level="high",
                description="보험료 공제는 계약, 세무 처리, 면책 조항을 함께 확인해야 합니다.",
                recommended_action="보험 약관과 세무상 공제 가능 여부를 함께 검토합니다.",
                is_high_risk=True,
            )
        )

    handoff = AgentHandoff(
        suggested_next_manager="common_ops"
        if needs_expert_review
        else "quality_evidence",
        suggested_next_agent="common_ops_expert_escalation"
        if needs_expert_review
        else "quality_evidence_number_gap_challenge",
        reason="세무 공제와 보험료 공제는 전문가 검토와 숫자 검산이 필요합니다.",
    )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="세무 최적화 에이전트",
        status="needs_expert_review" if needs_expert_review else "completed",
        summary=summary,
        findings=findings,
        risks=risks,
        next_actions=[
            AgentNextAction(
                title="공제 대상 항목별 증빙 정리",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="세무·노무·보험 항목 분리표 작성",
                owner="agent",
                due_hint="증빙 정리 후",
                priority="P2",
            ),
            AgentNextAction(
                title="최신 규정과 숫자 검산",
                owner="agent",
                due_hint="분리표 작성 후",
                priority="P2",
            ),
        ],
        evidence=[
            AgentEvidence(
                id="ev_finance_tax_deduction_001",
                source_name="내부 절세 분류 규칙",
                source_url="",
                checked_at=date.today().isoformat(),
                note="세액공제, 보험료 공제, 비용처리는 세무·노무·보험 항목을 분리해 본다.",
            )
        ],
        confidence=AgentConfidence(
            score=0.76,
            reason="공제 후보 분류는 가능하지만 최종 적용 여부는 최신 세법 확인이 필요합니다.",
        ),
        handoff=handoff,
    )


def _build_categories(
    tax_related: bool, labor_related: bool, insurance_related: bool
) -> list[str]:
    categories: list[str] = []
    if tax_related:
        categories.append("세무")
    if labor_related:
        categories.append("노무")
    if insurance_related:
        categories.append("보험")
    if not categories:
        categories.append("일반")
    return categories


def _classify_targets(targets: list[str]) -> dict[str, list[str]]:
    classified: dict[str, list[str]] = {
        "tax": [],
        "labor": [],
        "insurance": [],
        "other": [],
    }
    for target in targets:
        lowered = target.lower()
        matched = False
        is_labor = any(
            keyword in target
            for keyword in ["4대보험", "인건비", "급여", "노무", "채용"]
        )
        if is_labor:
            classified["labor"].append(target)
            matched = True
        is_insurance = "4대보험" not in target and any(
            keyword in target
            for keyword in ["보험", "보험료", "배상", "화재", "면책", "보장"]
        )
        if is_insurance:
            classified["insurance"].append(target)
            matched = True
        if (
            any(keyword in target for keyword in ["세액", "감면", "세금", "절세"])
            or "deduct" in lowered
            or (
                "공제" in target
                and not any(
                    keyword in target
                    for keyword in [
                        "4대보험",
                        "인건비",
                        "급여",
                        "노무",
                        "채용",
                        "보험",
                        "보험료",
                    ]
                )
            )
        ):
            classified["tax"].append(target)
            matched = True
        if not matched:
            classified["other"].append(target)
    return classified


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


def _normalize_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [str(value).strip()]


def _build_tax_note(investment_amount: float, tax_targets: list[str]) -> str:
    if tax_targets and investment_amount > 0:
        return f"투자액 {investment_amount:,.0f}원을 기준으로 세액공제, 감면, 비용처리 가능성을 우선 확인합니다."
    if tax_targets:
        return (
            f"{', '.join(tax_targets)} 항목은 적용 요건과 증빙을 먼저 확인해야 합니다."
        )
    if investment_amount > 0:
        return f"투자액 {investment_amount:,.0f}원을 기준으로 세무 공제 가능성을 확인합니다."
    return "세무 공제 후보가 입력되지 않았습니다."


def _build_labor_note(hire_count: int, labor_targets: list[str]) -> str:
    if labor_targets and hire_count > 0:
        return f"신규 채용 {hire_count}명 기준으로 4대보험, 인건비, 급여 공제를 함께 봅니다."
    if labor_targets:
        return f"{', '.join(labor_targets)} 항목은 고용형태와 급여 구조를 함께 확인해야 합니다."
    if hire_count > 0:
        return f"신규 채용 {hire_count}명 기준으로 4대보험 적용 여부를 봅니다."
    return "노무 공제 후보가 입력되지 않았습니다."


def _build_insurance_note(insurance_targets: list[str]) -> str:
    if insurance_targets:
        return f"{', '.join(insurance_targets)} 기준으로 보험료 공제, 비용처리, 약관 검토를 함께 점검합니다."
    return "보험 관련 공제 후보가 입력되지 않았습니다."


def _build_priority_note(categories: list[str], profile: dict[str, list[str]]) -> str:
    order: list[str] = []
    if profile["tax"]:
        order.append("세무")
    if profile["insurance"]:
        order.append("보험")
    if profile["labor"]:
        order.append("노무")
    if profile["other"]:
        order.append("기타")
    if not order:
        order = categories
    return f"우선 검토 순서는 {', '.join(order)}입니다."
