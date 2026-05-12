from dataclasses import dataclass, field


@dataclass(frozen=True)
class TrendQueryInput:
    region: str
    admin_dong: str
    service_name: str
    top_time_slot: str = ""
    top_age_group: str = ""
    positioning: str = ""


@dataclass(frozen=True)
class TrendQueryPlan:
    topic: str
    queries: list[str] = field(default_factory=list)
    source_priority: list[str] = field(default_factory=list)
    guardrails: list[str] = field(default_factory=list)


def build_food_trend_query_plan(item: TrendQueryInput) -> TrendQueryPlan:
    service_topic = _service_topic(item.service_name)
    audience = item.top_age_group or "주요 고객층"
    time_context = _time_context(item.top_time_slot)
    topic = f"{item.admin_dong} {audience} {time_context} {service_topic}"
    return TrendQueryPlan(
        topic=topic.strip(),
        queries=[
            f"최신 {service_topic} 외식 트렌드 메뉴",
            f"최근 {service_topic} 창업 트렌드 {audience}",
            f"{service_topic} 인기 메뉴 트렌드 {time_context}",
            f"{service_topic} {item.positioning} 메뉴 콘셉트 트렌드",
            f"배달의민족 외식업 트렌드 {service_topic}",
        ],
        source_priority=[
            "공식 외식 트렌드 리포트",
            "배달·예약 플랫폼 트렌드 리포트",
            "외식산업 연구기관 또는 협회 자료",
            "주요 언론의 최신 외식 트렌드 기사",
            "검색·리뷰 플랫폼의 실제 메뉴/리뷰 키워드",
        ],
        guardrails=[
            "검색 결과에 없는 메뉴 트렌드를 확정 사실처럼 쓰지 않는다.",
            "매출 데이터는 수요 신호이고 트렌드 자료는 메뉴 아이디어 근거로만 사용한다.",
            "출처가 약한 유행어는 MVP 후보로만 표시한다.",
            "특정 상권 매출, 임대료, 실제 점포 수는 별도 출처 없이는 단정하지 않는다.",
        ],
    )


def _service_topic(service_name: str) -> str:
    text = str(service_name or "").strip()
    mapping = {
        "한식음식점": "한식",
        "분식전문점": "분식",
        "양식음식점": "양식",
        "일식음식점": "일식",
        "중식음식점": "중식",
        "커피-음료": "카페 음료",
    }
    return mapping.get(text, text.replace("음식점", "").replace("전문점", "") or "외식")


def _time_context(top_time_slot: str) -> str:
    if top_time_slot in {"11~14"}:
        return "점심"
    if top_time_slot in {"17~21", "21~24"}:
        return "저녁"
    if top_time_slot in {"06~11"}:
        return "아침"
    return "외식"
