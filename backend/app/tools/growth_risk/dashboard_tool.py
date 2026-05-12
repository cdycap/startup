from dataclasses import dataclass

from app.tools.growth_risk.common import (
    AGENT_REGISTRY_SOURCE,
    GrowthRiskEvidenceSource,
    SAAS_PLAYBOOK_SOURCE,
    TEAM_BRIEF_SOURCE,
)


@dataclass(frozen=True)
class DataDashboardProfile:
    dashboard_sections: tuple[str, ...]
    event_plan: tuple[str, ...]
    risk_notes: tuple[str, ...]
    evidence_sources: tuple[GrowthRiskEvidenceSource, ...]


def get_data_dashboard_profile(
    business_type: str,
    data_sources: list[str],
    tracking_tool: str,
    dashboard_owner: str,
    has_customer_events: bool,
    has_revenue_data: bool,
) -> DataDashboardProfile:
    sections = [
        "매출: 일/주/월 매출, 객단가, 반복 매출, 환불",
        "고객: 신규, 활성, 재방문, 이탈, 세그먼트",
        "마케팅: 채널별 유입, 전환율, CAC, 캠페인 비용",
        "운영: 처리량, 병목, 재고 또는 CS, 품질 이슈",
    ]
    events = [
        "방문 또는 유입",
        "회원가입 또는 문의",
        "첫 구매 또는 첫 핵심 기능 사용",
        "반복 구매, 구독 유지 또는 재방문",
        "이탈, 환불, 불만 접수",
    ]
    risks = []

    if not data_sources:
        risks.append("데이터 소스가 없으면 대시보드가 수기 보고서로 끝날 수 있음")
    if not tracking_tool:
        risks.append("수집 도구가 없으면 지표 정의와 실제 데이터가 불일치할 수 있음")
    if not dashboard_owner:
        risks.append("대시보드 담당자가 없으면 갱신 주기와 개선 액션이 끊길 수 있음")
    if not has_customer_events:
        risks.append("고객 행동 이벤트가 없으면 퍼널 병목을 찾기 어려움")
    if not has_revenue_data:
        risks.append("매출 데이터가 연결되지 않으면 성장 지표와 손익 판단이 분리됨")

    if _is_offline_business(business_type):
        sections.append("현장 운영: 예약, 방문, 노쇼, 재고, 근무 편성")
    if _is_saas_business(business_type):
        sections.append("제품 사용: 활성 계정, 기능 사용, 온보딩 완료, 구독 유지")

    return DataDashboardProfile(
        dashboard_sections=tuple(sections),
        event_plan=tuple(events),
        risk_notes=tuple(risks or ["초기 대시보드는 핵심 지표 5개 이내로 시작해야 함"]),
        evidence_sources=(
            AGENT_REGISTRY_SOURCE,
            SAAS_PLAYBOOK_SOURCE,
            TEAM_BRIEF_SOURCE,
        ),
    )


def _is_saas_business(business_type: str) -> bool:
    normalized = business_type.lower()
    return any(keyword in normalized for keyword in ["saas", "app", "ai"])


def _is_offline_business(business_type: str) -> bool:
    normalized = business_type.lower()
    return any(keyword in normalized for keyword in ["cafe", "beauty", "academy"])
