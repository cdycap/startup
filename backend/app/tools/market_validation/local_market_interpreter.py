from dataclasses import dataclass


@dataclass(frozen=True)
class LocalSubmarketHypothesis:
    name: str
    character: str
    target_customer: str
    validation_focus: str


@dataclass(frozen=True)
class LocalMarketInterpretation:
    requested_region: str
    summary: str
    submarket_hypotheses: list[LocalSubmarketHypothesis]
    competition_notes: list[str]
    mvp_suggestions: list[str]
    source_check_items: list[str]


def interpret_local_cafe_market(
    *,
    requested_region: str,
    district: str,
    sales_amount: float,
    sales_count: float,
    average_ticket: float,
    weekday_share: float,
    top_time_slot: str,
    top_age_group: str,
) -> LocalMarketInterpretation | None:
    if not requested_region or requested_region == district:
        return None
    demand_signal = _demand_signal(sales_amount, sales_count)
    ticket_signal = _ticket_signal(average_ticket)
    day_signal = "주중형" if weekday_share >= 0.6 else "주말·목적방문형"
    return LocalMarketInterpretation(
        requested_region=requested_region,
        summary=(
            f"{requested_region}은 현재 보유 데이터상 {district} 자치구 단위 수치로만 "
            f"지역 소속을 확인하고, 행정동 추정매출로 1차 판단합니다. "
            f"매출 수요 신호는 {demand_signal}, 객단가 신호는 {ticket_signal}, "
            f"요일 구조는 {day_signal}, 핵심 시간대는 {top_time_slot}, "
            f"핵심 연령대는 {top_age_group}로 보고 "
            "후보 입지 유형별 가설을 나눠 검증합니다."
        ),
        submarket_hypotheses=[
            LocalSubmarketHypothesis(
                name="역세권·출퇴근 동선 후보",
                character="유동 인구와 빠른 구매 수요가 있는 입지일 가능성을 먼저 봅니다.",
                target_customer="출근 전, 점심 직후, 퇴근길에 빠르게 구매하는 직장인과 이동 고객",
                validation_focus="대기 시간, 테이크아웃 동선, 가격 저항, 프랜차이즈 대체 가능성",
            ),
            LocalSubmarketHypothesis(
                name="주거 배후·동네 단골 후보",
                character="반복 방문과 체류 경험이 중요한 생활권 입지일 가능성을 봅니다.",
                target_customer="동네 거주민, 재택근무자, 주말 산책·가족 방문 고객",
                validation_focus="재방문 이유, 좌석 체류감, 디저트 조합, 단골 전환 포인트",
            ),
            LocalSubmarketHypothesis(
                name="골목형 목적 방문 후보",
                character="검색, 리뷰, 대표 메뉴, 분위기로 찾아오는 목적 방문 수요를 봅니다.",
                target_customer="카페 탐색 고객, 데이트·모임 고객, SNS/리뷰 기반 방문객",
                validation_focus="시그니처 메뉴, 사진/리뷰 유발 요소, 주변 대체재 대비 차별점",
            ),
        ],
        competition_notes=[
            "추정매출이 높아도 후보지 반경 경쟁 강도와 임대료가 높으면 실익이 낮을 수 있습니다.",
            "객단가가 낮으면 회전율과 테이크아웃 동선이 중요하고, 객단가가 높으면 메뉴 경험과 체류 가치가 중요합니다.",
            "주중형 매출이면 직장인·생활 동선, 주말형 매출이면 목적 방문과 리뷰 유발 요인을 더 봅니다.",
        ],
        mvp_suggestions=[
            "후보 입지 유형을 하나 고른 뒤 타깃 고객과 구매 시간대를 하나로 좁힙니다.",
            "대표 메뉴 2~3개로 가격 반응, 재구매 의사, 대체재 대비 선택 이유를 먼저 검증합니다.",
            "역세권형은 빠른 구매, 주거형은 재방문, 골목형은 목적 방문과 리뷰 유발 요인을 핵심 지표로 둡니다.",
        ],
        source_check_items=[
            f"{requested_region} 후보지 반경 300~500m 실제 카페 수",
            f"{requested_region} 내 역세권, 주거지, 골목 상권의 실제 위치와 유동 동선",
            "임대료와 권리금",
            "경쟁 매장 가격대, 리뷰 키워드, 피크 시간대",
            "최근 폐업·개업 매장과 공실 현황",
        ],
    )


def _demand_signal(sales_amount: float, sales_count: float) -> str:
    if sales_amount >= 1_000_000_000 or sales_count >= 100_000:
        return "높은 편"
    if sales_amount >= 300_000_000 or sales_count >= 30_000:
        return "중간 이상"
    return "낮거나 제한적"


def _ticket_signal(average_ticket: float) -> str:
    if average_ticket >= 12_000:
        return "고객당 지출이 높은 편"
    if average_ticket >= 6_000:
        return "일반 카페 검증권"
    return "낮은 객단가·회전율 중심"
