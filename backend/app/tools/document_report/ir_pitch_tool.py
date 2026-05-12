from dataclasses import dataclass

from app.tools.document_report.common import (
    AGENT_REGISTRY_SOURCE,
    DocumentReportEvidenceSource,
    SAAS_PLAYBOOK_SOURCE,
    TEAM_BRIEF_SOURCE,
)


@dataclass(frozen=True)
class IrPitchProfile:
    slide_plan: tuple[str, ...]
    story_line: tuple[str, ...]
    risk_notes: tuple[str, ...]
    evidence_sources: tuple[DocumentReportEvidenceSource, ...]


def get_ir_pitch_profile(
    business_name: str,
    problem: str,
    solution: str,
    target_customer: str,
    traction: str,
    investment_ask: str,
    use_of_funds: str,
) -> IrPitchProfile:
    slide_plan = [
        "1. Title: 회사명, 한 줄 설명, 현재 라운드",
        "2. Problem: 고객이 반복적으로 겪는 비용과 불편",
        "3. Solution: 제품의 핵심 가치와 사용 흐름",
        "4. Market: 초기 시장과 확장 가능한 세그먼트",
        "5. Product: MVP, 데모, 핵심 기능",
        "6. Traction: 매출, 고객, 파일럿, 유지율, 파트너십",
        "7. Business Model: 가격, 마진, 반복 매출 구조",
        "8. GTM: 초기 획득 채널과 세일즈 방식",
        "9. Team: 창업팀 역량과 실행 이력",
        "10. Financials & Ask: 목표 투자금, 사용 계획, 마일스톤",
    ]
    story_line = [
        f"{business_name or '회사'}는 {target_customer or '명확한 타깃 고객'}의 문제를 출발점으로 설명",
        f"문제는 '{problem or '검증된 고객 문제'}'로 좁히고 해결책은 '{solution or '핵심 제품 가치'}'에 연결",
        f"현재 성과는 '{traction or '정량 traction 추가 필요'}' 기준으로 증명",
        f"투자 요청은 '{investment_ask or '목표 투자금'}'과 '{use_of_funds or '자금 사용 계획'}'으로 마감",
    ]
    risks = []
    if not traction:
        risks.append(
            "traction이 없으면 투자자 설득력이 낮아 예상 Q&A에서 방어가 필요함"
        )
    if not investment_ask:
        risks.append("투자 요청 금액이 없으면 라운드 목적과 마일스톤이 불명확함")
    if not use_of_funds:
        risks.append("자금 사용 계획이 없으면 투자금 집행 타당성을 설명하기 어려움")

    return IrPitchProfile(
        slide_plan=tuple(slide_plan),
        story_line=tuple(story_line),
        risk_notes=tuple(
            risks
            or ["IR 제출 전 시장 규모와 재무 가정은 품질관리 단계에서 검산해야 함"]
        ),
        evidence_sources=(
            AGENT_REGISTRY_SOURCE,
            TEAM_BRIEF_SOURCE,
            SAAS_PLAYBOOK_SOURCE,
        ),
    )
