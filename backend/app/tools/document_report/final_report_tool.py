from dataclasses import dataclass

from app.tools.document_report.common import (
    AGENT_REGISTRY_SOURCE,
    DocumentReportEvidenceSource,
    EXPERT_REVIEW_SOURCE,
    TEAM_BRIEF_SOURCE,
)


@dataclass(frozen=True)
class FinalReportProfile:
    report_sections: tuple[str, ...]
    onepager_blocks: tuple[str, ...]
    qa_items: tuple[str, ...]
    risk_notes: tuple[str, ...]
    evidence_sources: tuple[DocumentReportEvidenceSource, ...]
    needs_expert_review: bool


def get_final_report_profile(
    session_summary: str,
    key_findings: list[str],
    next_actions: list[str],
    unresolved_risks: list[str],
    high_risk_domains: list[str],
) -> FinalReportProfile:
    report_sections = [
        "상담 요약",
        "현재 창업 단계와 핵심 판단",
        "검증된 내용",
        "남은 리스크",
        "우선순위별 실행계획",
        "후속 에이전트 또는 전문가 검토 필요 항목",
    ]
    onepager_blocks = [
        f"핵심 요약: {session_summary or '상담 요약 입력 필요'}",
        f"주요 발견: {', '.join(key_findings) if key_findings else '주요 발견 입력 필요'}",
        f"다음 액션: {', '.join(next_actions) if next_actions else '실행 액션 입력 필요'}",
        f"미해결 리스크: {', '.join(unresolved_risks) if unresolved_risks else '현재 명시된 미해결 리스크 없음'}",
    ]
    qa_items = [
        "Q. 지금 가장 먼저 해야 할 일은 무엇인가?",
        "Q. 가장 큰 리스크와 확인 방법은 무엇인가?",
        "Q. 다음 상담 또는 전문가 검토에 가져갈 자료는 무엇인가?",
    ]

    high_risk = bool(high_risk_domains)
    risks = list(unresolved_risks)
    if high_risk:
        risks.append(
            "법무, 세무, 금융, 인허가, 정책자금 등 고위험 영역은 전문가 검토가 필요함"
        )
    if not session_summary:
        risks.append("상담 요약이 없으면 최종 리포트의 판단 근거가 약해짐")
    if not next_actions:
        risks.append("다음 액션이 없으면 리포트가 실행계획으로 이어지기 어려움")

    sources = [AGENT_REGISTRY_SOURCE, TEAM_BRIEF_SOURCE]
    if high_risk:
        sources.append(EXPERT_REVIEW_SOURCE)

    return FinalReportProfile(
        report_sections=tuple(report_sections),
        onepager_blocks=tuple(onepager_blocks),
        qa_items=tuple(qa_items),
        risk_notes=tuple(
            risks
            or ["최종 제출 전 출처, 숫자, 누락 항목을 품질관리 단계에서 확인해야 함"]
        ),
        evidence_sources=tuple(sources),
        needs_expert_review=high_risk,
    )
