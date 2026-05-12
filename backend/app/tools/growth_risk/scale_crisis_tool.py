from dataclasses import dataclass

from app.tools.growth_risk.common import (
    AGENT_REGISTRY_SOURCE,
    EXPERT_REVIEW_SOURCE,
    GrowthRiskEvidenceSource,
    SAAS_PLAYBOOK_SOURCE,
    TEAM_BRIEF_SOURCE,
)


@dataclass(frozen=True)
class ScaleCrisisProfile:
    roadmap: tuple[str, ...]
    crisis_signals: tuple[str, ...]
    risk_notes: tuple[str, ...]
    evidence_sources: tuple[GrowthRiskEvidenceSource, ...]
    needs_expert_review: bool


def get_scale_crisis_profile(
    growth_objective: str,
    expansion_target: str,
    crisis_signal: str,
    cash_runway_months: float | None,
    revenue_drop_percent: float | None,
    churn_rate_percent: float | None,
    has_process_owner: bool,
    has_unit_economics: bool,
) -> ScaleCrisisProfile:
    roadmap = [
        "확장 목표를 매출, 고객, 지역, 제품 범위 중 하나로 명확히 정의",
        "현 운영 품질과 단위경제성이 유지되는지 기준값 확인",
        "인력, 공급, CS, 데이터, 현금흐름 병목을 확장 전 제거",
        "확장 실험은 한 번에 하나의 변수만 열고 중단 기준을 사전에 기록",
    ]
    if expansion_target:
        roadmap.append(
            f"확장 대상 '{expansion_target}'은 파일럿 기준과 철수 기준을 먼저 설정"
        )

    signals = []
    risk_notes = []
    high_risk = False

    if crisis_signal:
        high_risk = True
        signals.append(f"입력된 위기 신호: {crisis_signal}")
        risk_notes.append(
            "이미 위기 신호가 있으므로 확장보다 안정화 우선순위를 검토해야 함"
        )
    if cash_runway_months is not None and cash_runway_months < 3:
        high_risk = True
        signals.append("현금 런웨이 3개월 미만")
        risk_notes.append(
            "런웨이가 짧으면 신규 확장보다 비용 통제와 자금 계획이 먼저 필요함"
        )
    if revenue_drop_percent is not None and revenue_drop_percent >= 20:
        high_risk = True
        signals.append("매출 20% 이상 감소")
        risk_notes.append(
            "매출 급감은 채널, 제품, 가격, 운영 이슈를 분리해 원인을 확인해야 함"
        )
    if churn_rate_percent is not None and churn_rate_percent >= 10:
        high_risk = True
        signals.append("이탈률 10% 이상")
        risk_notes.append("고객 이탈이 높으면 확장 전에 유지와 온보딩 개선이 우선임")
    if not has_process_owner:
        risk_notes.append("확장 담당자가 없으면 의사결정과 실행 추적이 느려짐")
    if not has_unit_economics:
        high_risk = True
        risk_notes.append("단위경제성이 확인되지 않은 확장은 손실 규모를 키울 수 있음")

    sources = [AGENT_REGISTRY_SOURCE, SAAS_PLAYBOOK_SOURCE, TEAM_BRIEF_SOURCE]
    if high_risk:
        sources.append(EXPERT_REVIEW_SOURCE)

    return ScaleCrisisProfile(
        roadmap=tuple(roadmap),
        crisis_signals=tuple(
            signals or ["명시된 위기 신호는 없지만 선행지표를 월간으로 점검해야 함"]
        ),
        risk_notes=tuple(
            risk_notes or ["확장 전 기준값, 중단 기준, 담당자 지정이 필요함"]
        ),
        evidence_sources=tuple(sources),
        needs_expert_review=high_risk,
    )
