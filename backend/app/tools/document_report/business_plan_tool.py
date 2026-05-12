from dataclasses import dataclass

from app.tools.document_report.common import (
    AGENT_REGISTRY_SOURCE,
    DocumentReportEvidenceSource,
    PLAYBOOK_GUIDE_SOURCE,
    SAAS_PLAYBOOK_SOURCE,
    TEAM_BRIEF_SOURCE,
)


@dataclass(frozen=True)
class BusinessPlanProfile:
    sections: tuple[str, ...]
    answer_outline: tuple[str, ...]
    risk_notes: tuple[str, ...]
    evidence_sources: tuple[DocumentReportEvidenceSource, ...]


def get_business_plan_profile(
    business_type: str,
    business_name: str,
    problem: str,
    solution: str,
    target_customer: str,
    revenue_model: str,
    grant_name: str,
    required_sections: list[str],
) -> BusinessPlanProfile:
    sections = required_sections or [
        "창업아이템 개요",
        "문제와 고객",
        "해결방안과 차별성",
        "시장성과 경쟁구도",
        "수익모델",
        "실행계획과 마일스톤",
        "예산 사용계획",
        "기대효과와 성과지표",
    ]
    outline = [
        f"사업명: {business_name or '미정 사업명'}",
        f"업종/유형: {business_type or '미정 업종'}",
        f"문제: {problem or '핵심 고객 문제 추가 필요'}",
        f"해결방안: {solution or '제공 솔루션 추가 필요'}",
        f"대상 고객: {target_customer or '초기 타깃 고객 추가 필요'}",
        f"수익모델: {revenue_model or '가격과 과금 방식 추가 필요'}",
    ]
    if grant_name:
        outline.append(
            f"지원사업 맞춤 포인트: {grant_name}의 목적과 평가항목에 맞춰 문항별 근거 배치"
        )

    risks = []
    if not problem:
        risks.append("고객 문제가 비어 있으면 사업 필요성이 약하게 보일 수 있음")
    if not solution:
        risks.append("해결방안이 비어 있으면 실행 가능성과 차별성을 판단하기 어려움")
    if not target_customer:
        risks.append("대상 고객이 없으면 시장성과 마케팅 계획이 흐려짐")
    if not revenue_model:
        risks.append("수익모델이 없으면 지속가능성과 예산 타당성 설명이 약해짐")

    return BusinessPlanProfile(
        sections=tuple(sections),
        answer_outline=tuple(outline),
        risk_notes=tuple(
            risks or ["제출 전 수치, 일정, 예산 근거를 품질관리 단계에서 검산해야 함"]
        ),
        evidence_sources=(
            AGENT_REGISTRY_SOURCE,
            TEAM_BRIEF_SOURCE,
            PLAYBOOK_GUIDE_SOURCE,
            SAAS_PLAYBOOK_SOURCE,
        ),
    )
