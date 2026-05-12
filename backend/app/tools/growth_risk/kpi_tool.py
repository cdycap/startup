from dataclasses import dataclass

from app.tools.growth_risk.common import (
    AGENT_REGISTRY_SOURCE,
    GrowthRiskEvidenceSource,
    SAAS_PLAYBOOK_SOURCE,
    TEAM_BRIEF_SOURCE,
)


@dataclass(frozen=True)
class KpiPerformanceProfile:
    north_star_metric: str
    kpi_tree: tuple[str, ...]
    review_cycle: str
    risk_notes: tuple[str, ...]
    evidence_sources: tuple[GrowthRiskEvidenceSource, ...]


def get_kpi_performance_profile(
    business_type: str,
    strategic_goal: str,
    north_star_metric: str,
    target_period: str,
    has_baseline: bool,
    has_metric_owner: bool,
) -> KpiPerformanceProfile:
    metric = north_star_metric or _default_north_star_metric(business_type)
    period = target_period or "월간"
    kpi_tree = [
        f"북극성 지표: {metric}",
        "획득 지표: 유입 채널별 신규 리드 또는 신규 고객",
        "활성 지표: 첫 핵심 행동 완료율과 재방문율",
        "수익 지표: 객단가, 전환율, 반복 구매 또는 구독 유지",
        "운영 지표: 처리 시간, 품질 이슈, 고객 문의 해결 속도",
    ]
    risk_notes = [
        "지표가 너무 많으면 월간 의사결정 기준이 흐려짐",
    ]

    if not has_baseline:
        risk_notes.append("현재 기준값이 없으면 목표 달성 여부를 판단하기 어려움")
    if not has_metric_owner:
        risk_notes.append("지표별 담당자가 없으면 점검 회의가 실행으로 이어지기 어려움")

    return KpiPerformanceProfile(
        north_star_metric=metric,
        kpi_tree=tuple(kpi_tree),
        review_cycle=f"{period} 점검 회의에서 목표, 실제값, 차이, 다음 실험을 함께 기록",
        risk_notes=tuple(risk_notes),
        evidence_sources=(
            AGENT_REGISTRY_SOURCE,
            SAAS_PLAYBOOK_SOURCE,
            TEAM_BRIEF_SOURCE,
        ),
    )


def _default_north_star_metric(business_type: str) -> str:
    normalized = business_type.lower()
    if any(keyword in normalized for keyword in ["saas", "app", "ai"]):
        return "주간 활성 계정 또는 핵심 기능을 완료한 활성 고객 수"
    if any(keyword in normalized for keyword in ["cafe", "beauty", "academy"]):
        return "재방문 고객 수와 월 반복 매출"
    if any(keyword in normalized for keyword in ["ecommerce", "commerce"]):
        return "재구매 고객 수와 주문 전환 매출"
    return "반복적으로 가치를 얻는 활성 고객 수"
