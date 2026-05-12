LEGAL_REVIEW_NOTICE = (
    "이 응답은 법률 자문이나 확정 판단이 아니라 공식 출처 기반 사전 점검입니다. "
    "최종 결정 전 관할기관 또는 분야별 전문가 확인이 필요합니다."
)

EXPERT_REVIEW_NOTICE = "고위험 항목은 제출·공개·서명 전 전문가 검토가 필요합니다."


def legal_confidence_reason(base_reason: str, *, needs_expert_review: bool) -> str:
    notices = [base_reason, LEGAL_REVIEW_NOTICE]
    if needs_expert_review:
        notices.append(EXPERT_REVIEW_NOTICE)
    return " ".join(notice.strip() for notice in notices if notice.strip())
