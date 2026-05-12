from typing import Any, Literal, TypedDict


LocationDependency = Literal["high", "medium", "low", "none"]
TradeAreaRelevance = Literal["required", "optional", "not_applicable"]


class TradeAreaRelevanceResult(TypedDict):
    location_dependency: LocationDependency
    trade_area_relevance: TradeAreaRelevance
    should_call_trade_area: bool
    reason: str


HIGH_LOCATION_KEYWORDS = {
    "cafe",
    "카페",
    "디저트",
    "베이커리",
    "음식점",
    "식당",
    "술집",
    "편의점",
    "무인점포",
    "소매점",
    "반찬가게",
    "미용실",
    "네일",
    "피부관리",
    "마사지",
    "뷰티",
    "학원",
    "교습소",
    "공부방",
    "스터디카페",
    "헬스장",
    "필라테스",
    "요가",
    "병원",
    "의원",
    "약국",
    "키즈카페",
}

MEDIUM_LOCATION_KEYWORDS = {
    "공방",
    "클래스룸",
    "스튜디오",
    "배달전문",
    "배달",
    "밀키트",
    "제조",
    "방문 서비스",
    "출장",
    "창고",
    "물류",
    "프랜차이즈",
    "공유오피스",
}

LOW_LOCATION_KEYWORDS = {
    "ecommerce",
    "온라인 쇼핑몰",
    "쇼핑몰",
    "커머스",
    "스마트스토어",
    "콘텐츠",
    "크리에이터",
    "앱",
    "플랫폼",
    "b2b",
    "컨설팅",
    "디자인 스튜디오",
    "개발 외주",
    "마케팅 대행",
}

NONE_LOCATION_KEYWORDS = {
    "saas",
    "소프트웨어",
    "구독 서비스",
    "기술 r&d",
    "r&d",
    "온라인 구독",
    "라이선싱",
}

PHYSICAL_DECISION_KEYWORDS = {
    "오프라인",
    "매장",
    "점포",
    "상가",
    "입지",
    "후보지",
    "임대",
    "월세",
    "보증금",
    "권리금",
    "계약",
    "현장",
    "사무실",
    "창고",
    "스튜디오",
}


def classify_trade_area_relevance(
    *,
    business_type: str | None = None,
    active_playbooks: list[str] | None = None,
    message: str | None = None,
    inputs: dict[str, Any] | None = None,
) -> TradeAreaRelevanceResult:
    text = _combined_text(
        business_type=business_type,
        active_playbooks=active_playbooks or [],
        message=message,
        inputs=inputs or {},
    )
    has_physical_signal = _has_physical_signal(text=text, inputs=inputs or {})

    if _contains_any(text, HIGH_LOCATION_KEYWORDS):
        return {
            "location_dependency": "high",
            "trade_area_relevance": "required",
            "should_call_trade_area": True,
            "reason": "고객 방문형 오프라인 업종으로 상권, 경쟁, 입지, 임대조건이 매출과 운영에 직접 영향을 줍니다.",
        }
    if _contains_any(text, MEDIUM_LOCATION_KEYWORDS) or has_physical_signal:
        return {
            "location_dependency": "medium",
            "trade_area_relevance": "optional",
            "should_call_trade_area": True,
            "reason": "물리 공간이나 지역 기반 의사결정 신호가 있어 조건부 상권·입지 검토가 필요합니다.",
        }
    if _contains_any(text, NONE_LOCATION_KEYWORDS):
        return {
            "location_dependency": "none",
            "trade_area_relevance": "not_applicable",
            "should_call_trade_area": False,
            "reason": "비점포·온라인·기술 중심 창업으로 현재 입력만으로는 상권분석 우선순위가 낮습니다.",
        }
    if _contains_any(text, LOW_LOCATION_KEYWORDS):
        return {
            "location_dependency": "low",
            "trade_area_relevance": "optional",
            "should_call_trade_area": False,
            "reason": "온라인 또는 원격 중심 창업으로 기본 상권분석은 호출하지 않고, 후보 공간이 있을 때만 검토합니다.",
        }
    return {
        "location_dependency": "low",
        "trade_area_relevance": "optional",
        "should_call_trade_area": False,
        "reason": "창업 유형만으로 상권분석 필요성이 확정되지 않아 점포·임대차·현장 방문 여부를 먼저 확인해야 합니다.",
    }


def _combined_text(
    *,
    business_type: str | None,
    active_playbooks: list[str],
    message: str | None,
    inputs: dict[str, Any],
) -> str:
    parts = [business_type or "", message or "", " ".join(active_playbooks)]
    for field in ["message", "concept", "business_type", "stage"]:
        value = inputs.get(field)
        if isinstance(value, str):
            parts.append(value)
    return " ".join(parts).lower()


def _has_physical_signal(*, text: str, inputs: dict[str, Any]) -> bool:
    if _contains_any(text, PHYSICAL_DECISION_KEYWORDS):
        return True
    return any(
        bool(inputs.get(field))
        for field in [
            "candidate_site",
            "field_notes",
            "trade_area_data",
            "competitors",
            "competitor_counts_by_radius",
            "footfall",
            "customer_area",
        ]
    )


def _contains_any(text: str, keywords: set[str]) -> bool:
    return any(keyword.lower() in text for keyword in keywords)
