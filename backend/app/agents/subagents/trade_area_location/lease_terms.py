from typing import Any

from app.agents.subagents.trade_area_location.common import (
    SITE_RISK_CHECK,
    as_dict,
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

HIGH_MONTHLY_RENT = 3_000_000
HIGH_PREMIUM = 30_000_000
HIGH_DEPOSIT = 50_000_000
SHORT_LEASE_MONTHS = 24
RECOMMENDED_TERMS = [
    "monthly_rent",
    "deposit",
    "maintenance_fee",
    "lease_term_months",
    "restoration_clause",
    "renewal_terms",
    "permitted_use",
]


def run_lease_terms(request: AgentRunRequest) -> AgentRunResponse:
    site = as_dict(request.inputs.get("candidate_site"))
    terms = _lease_terms(site)
    missing = missing_fields(site, RECOMMENDED_TERMS)
    high_cost = _has_high_cost_signal(terms)
    evidence = input_evidence(request.inputs)

    return AgentRunResponse(
        request_id=request.request_id,
        agent="임대료·권리금·계약조건 에이전트",
        status="completed",
        summary=_summary(site=site, terms=terms, high_cost=high_cost),
        findings=_findings(
            site=site,
            terms=terms,
            missing=missing,
            high_cost=high_cost,
            evidence_ids_value=evidence_ids(evidence),
        ),
        risks=_risks(site=site, terms=terms, missing=missing, high_cost=high_cost),
        next_actions=_next_actions(site=site, missing=missing, high_cost=high_cost),
        evidence=evidence,
        confidence=AgentConfidence(
            score=_confidence_score(site=site, missing=missing),
            reason=_confidence_reason(site=site, missing=missing),
        ),
        handoff=_handoff(high_cost=high_cost),
    )


def _lease_terms(site: dict[str, Any]) -> dict[str, float]:
    return {
        "monthly_rent": number(site.get("monthly_rent")),
        "premium": number(site.get("premium")),
        "deposit": number(site.get("deposit")),
        "maintenance_fee": number(site.get("maintenance_fee")),
        "lease_term_months": number(site.get("lease_term_months")),
    }


def _has_high_cost_signal(terms: dict[str, float]) -> bool:
    return (
        terms["monthly_rent"] >= HIGH_MONTHLY_RENT
        or terms["premium"] >= HIGH_PREMIUM
        or terms["deposit"] >= HIGH_DEPOSIT
    )


def _summary(*, site: dict[str, Any], terms: dict[str, float], high_cost: bool) -> str:
    if not site:
        return "임대 조건 정보가 없어 비용·계약 리스크를 판단하기 어렵습니다."
    signal = (
        "높은 고정비 신호가 있습니다" if high_cost else "고정비는 1차 검토 범위입니다"
    )
    return (
        f"월세 {terms['monthly_rent']:,.0f}원, 보증금 {terms['deposit']:,.0f}원, "
        f"권리금 {terms['premium']:,.0f}원 기준으로 검토했습니다. {signal}."
    )


def _findings(
    *,
    site: dict[str, Any],
    terms: dict[str, float],
    missing: list[str],
    high_cost: bool,
    evidence_ids_value: list[str],
) -> list[AgentFinding]:
    return [
        AgentFinding(
            title="고정비 구조",
            detail=(
                f"월세 {terms['monthly_rent']:,.0f}원, 관리비 "
                f"{terms['maintenance_fee']:,.0f}원, 보증금 "
                f"{terms['deposit']:,.0f}원이 입력되었습니다."
            ),
            impact="high" if high_cost else "medium",
            evidence_ids=evidence_ids_value,
        ),
        AgentFinding(
            title="권리금 회수 리스크",
            detail=_premium_detail(terms["premium"]),
            impact="high" if terms["premium"] >= HIGH_PREMIUM else "medium",
            evidence_ids=evidence_ids_value,
        ),
        AgentFinding(
            title="계약 기간",
            detail=_lease_period_detail(terms["lease_term_months"]),
            impact="medium"
            if 0 < terms["lease_term_months"] < SHORT_LEASE_MONTHS
            else "low",
            evidence_ids=evidence_ids_value,
        ),
        AgentFinding(
            title="특약·용도 조항",
            detail=_legal_terms_detail(site),
            impact="high" if missing else "low",
            evidence_ids=evidence_ids_value,
        ),
    ]


def _premium_detail(premium: float) -> str:
    if not premium:
        return "권리금 정보가 없어 초기 투자 회수 리스크 판단이 제한됩니다."
    return (
        f"권리금 {premium:,.0f}원이 입력되었습니다. 회수 가능성은 입지 지속성, "
        "계약 기간, 양도 가능성 확인이 필요합니다."
    )


def _lease_period_detail(lease_term_months: float) -> str:
    if not lease_term_months:
        return "계약 기간 정보가 없어 투자 회수 기간과 갱신 전략을 판단하기 어렵습니다."
    if lease_term_months < SHORT_LEASE_MONTHS:
        return (
            f"계약 기간이 {lease_term_months:,.0f}개월로 짧아 초기 투자 회수 전 "
            "재협상 리스크가 있습니다."
        )
    return f"계약 기간은 {lease_term_months:,.0f}개월로 입력되었습니다."


def _legal_terms_detail(site: dict[str, Any]) -> str:
    present_terms = [
        label
        for field, label in [
            ("restoration_clause", "원상복구"),
            ("renewal_terms", "갱신조건"),
            ("permitted_use", "허용용도"),
        ]
        if site.get(field)
    ]
    if present_terms:
        return f"확인된 계약 항목: {', '.join(present_terms)}"
    return "원상복구, 갱신조건, 허용용도 조항 확인이 필요합니다."


def _risks(
    *,
    site: dict[str, Any],
    terms: dict[str, float],
    missing: list[str],
    high_cost: bool,
) -> list[AgentRisk]:
    if not site:
        return [
            AgentRisk(
                type="data",
                level="high",
                description="임대 조건 정보가 없어 비용·계약 리스크 검토가 어렵습니다.",
                recommended_action="월세, 보증금, 관리비, 계약기간을 먼저 입력하세요.",
            )
        ]

    risks = [
        AgentRisk(
            type="finance",
            level="high" if high_cost else "medium",
            description="임대료와 권리금 부담은 BEP와 투자 회수기간에 직접 영향을 줍니다.",
            recommended_action="재무·세무·수익 매니저에서 BEP 산정과 함께 검토하세요.",
        ),
        AgentRisk(
            type="legal",
            level="medium",
            description="임대차 계약, 원상복구, 권리금 회수 가능성은 법률 검토 대상입니다.",
            recommended_action="계약 전 계약서 조항을 전문가에게 확인하세요.",
        ),
    ]
    if missing:
        risks.append(
            AgentRisk(
                type="data",
                level="medium",
                description=f"계약조건 권장 입력이 부족합니다: {', '.join(missing)}",
                recommended_action="중개사와 임대인에게 누락 조건을 서면으로 확인하세요.",
            )
        )
    if terms["monthly_rent"] >= HIGH_MONTHLY_RENT:
        risks.append(
            AgentRisk(
                type="finance",
                level="high",
                description="월세가 높은 편이므로 목표 매출과 고정비 부담 검토가 필요합니다.",
                recommended_action="월세 대비 목표 매출 배수와 BEP를 별도로 계산하세요.",
            )
        )
    if terms["premium"] >= HIGH_PREMIUM:
        risks.append(
            AgentRisk(
                type="finance",
                level="high",
                description="권리금이 커서 회수기간과 양도 가능성 리스크가 큽니다.",
                recommended_action="권리금 산정 근거와 회수 가능성을 전문가와 확인하세요.",
            )
        )
    if terms["deposit"] >= HIGH_DEPOSIT:
        risks.append(
            AgentRisk(
                type="finance",
                level="medium",
                description="보증금이 커 초기 현금흐름과 예비비에 부담이 될 수 있습니다.",
                recommended_action="초기비용 산정과 현금흐름 분석에 보증금을 반영하세요.",
            )
        )
    if 0 < terms["lease_term_months"] < SHORT_LEASE_MONTHS:
        risks.append(
            AgentRisk(
                type="legal",
                level="medium",
                description="계약 기간이 짧아 투자 회수 전 갱신·퇴거 리스크가 있습니다.",
                recommended_action="갱신 조건과 중도해지 조항을 계약서에 명확히 반영하세요.",
            )
        )
    return risks


def _next_actions(
    *, site: dict[str, Any], missing: list[str], high_cost: bool
) -> list[AgentNextAction]:
    actions = []
    if missing:
        actions.append(
            AgentNextAction(
                title="누락된 임대 조건 서면 확인",
                owner="user",
                due_hint="계약 협의 전",
                priority="P0",
            )
        )
    actions.extend(
        [
            AgentNextAction(
                title="월 고정비 기준 BEP 계산 요청",
                owner="agent",
                due_hint="계약 전",
                priority="P0" if high_cost else "P1",
            ),
            AgentNextAction(
                title="원상복구·갱신·허용용도 조항 전문가 검토",
                owner="expert",
                due_hint="계약서 서명 전",
                priority="P0",
            ),
        ]
    )
    if site.get("premium"):
        actions.append(
            AgentNextAction(
                title="권리금 산정 근거와 회수 가능성 확인",
                owner="expert",
                due_hint="계약 전",
                priority="P1",
            )
        )
    return actions


def _confidence_score(*, site: dict[str, Any], missing: list[str]) -> float:
    if not site:
        return 0.25
    score = 0.78 - (len(missing) * 0.05)
    return max(0.35, min(score, 0.82))


def _confidence_reason(*, site: dict[str, Any], missing: list[str]) -> str:
    if not site:
        return "임대 조건 정보가 없어 입력 보강이 먼저 필요합니다."
    if missing:
        return "일부 임대 조건이 비어 있어 비용·계약 리스크를 보수적으로 판단했습니다."
    return "주요 임대 조건이 입력되어 1차 비용·계약 리스크 판단이 가능합니다."


def _handoff(*, high_cost: bool) -> AgentHandoff:
    if high_cost:
        return AgentHandoff(
            suggested_next_manager="finance_tax",
            suggested_next_agent="finance_tax_bep_analysis",
            reason="월세, 보증금, 권리금 부담이 커 BEP와 회수기간 검토가 필요합니다.",
        )
    return AgentHandoff(
        suggested_next_manager="trade_area_location",
        suggested_next_agent=SITE_RISK_CHECK,
        reason="임대 조건을 현장·계약 체크리스트로 보강해야 합니다.",
    )
