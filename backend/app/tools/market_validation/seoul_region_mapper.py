from dataclasses import dataclass


SEOUL_DISTRICTS = {
    "강남구",
    "강동구",
    "강북구",
    "강서구",
    "관악구",
    "광진구",
    "구로구",
    "금천구",
    "노원구",
    "도봉구",
    "동대문구",
    "동작구",
    "마포구",
    "서대문구",
    "서초구",
    "성동구",
    "성북구",
    "송파구",
    "양천구",
    "영등포구",
    "용산구",
    "은평구",
    "종로구",
    "중구",
    "중랑구",
}


DONG_TO_DISTRICT = {
    "방배동": "서초구",
    "방배본동": "서초구",
    "방배1동": "서초구",
    "방배2동": "서초구",
    "방배3동": "서초구",
    "방배4동": "서초구",
    "연남동": "마포구",
    "홍대": "마포구",
    "서교동": "마포구",
    "합정동": "마포구",
    "망원동": "마포구",
    "성수동": "성동구",
    "성수1가": "성동구",
    "성수2가": "성동구",
    "역삼동": "강남구",
    "논현동": "강남구",
    "신사동": "강남구",
    "압구정동": "강남구",
}


@dataclass(frozen=True)
class RegionResolution:
    input_region: str
    district: str | None
    status: str
    note: str


def resolve_seoul_district(region: str | None) -> RegionResolution:
    normalized = _normalize_region(region)
    if not normalized:
        return RegionResolution(
            input_region="",
            district=None,
            status="missing",
            note="지역 입력이 필요합니다.",
        )
    if normalized in SEOUL_DISTRICTS:
        return RegionResolution(
            input_region=normalized,
            district=normalized,
            status="district",
            note=f"{normalized} 자치구 단위로 분석합니다.",
        )
    mapped = DONG_TO_DISTRICT.get(normalized)
    if mapped:
        return RegionResolution(
            input_region=normalized,
            district=mapped,
            status="mapped",
            note=(
                f"입력 지역 {normalized}은 {mapped}에 속하므로 "
                f"현재 데이터는 {mapped} 단위로 분석합니다."
            ),
        )
    return RegionResolution(
        input_region=normalized,
        district=None,
        status="unknown",
        note="입력 지역을 서울시 자치구로 매핑하지 못했습니다.",
    )


def _normalize_region(region: str | None) -> str:
    if not region:
        return ""
    text = str(region).strip()
    for prefix in ("서울특별시 ", "서울시 ", "서울 "):
        if text.startswith(prefix):
            text = text[len(prefix) :].strip()
    return text

