import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.tools.market_validation.seoul_sales_api import SeoulSalesFetchResult
from app.tools.market_validation.seoul_store_csv import keywords_for_business


REQUIRED_COLUMNS = {
    "STDR_YYQU_CD",
    "ADSTRD_CD",
    "ADSTRD_CD_NM",
    "SVC_INDUTY_CD",
    "SVC_INDUTY_CD_NM",
    "THSMON_SELNG_AMT",
    "THSMON_SELNG_CO",
    "MDWK_SELNG_AMT",
    "WKEND_SELNG_AMT",
    "TMZON_06_11_SELNG_AMT",
    "TMZON_11_14_SELNG_AMT",
    "TMZON_14_17_SELNG_AMT",
    "TMZON_17_21_SELNG_AMT",
    "TMZON_21_24_SELNG_AMT",
    "ML_SELNG_AMT",
    "FML_SELNG_AMT",
    "AGRDE_20_SELNG_AMT",
    "AGRDE_30_SELNG_AMT",
    "AGRDE_40_SELNG_AMT",
    "AGRDE_50_SELNG_AMT",
    "AGRDE_60_ABOVE_SELNG_AMT",
}


BROAD_DONG_ALIASES = {
    "방배동": ["방배본동", "방배1동", "방배2동", "방배3동", "방배4동"],
    "홍대": ["서교동", "동교동", "상수동", "연남동", "합정동"],
    "홍대입구": ["서교동", "동교동", "연남동"],
    "홍대입구역": ["서교동", "동교동", "연남동"],
}


SEOUL_DISTRICT_CODE_PREFIXES = {
    "종로구": "11110",
    "중구": "11140",
    "용산구": "11170",
    "성동구": "11200",
    "광진구": "11215",
    "동대문구": "11230",
    "중랑구": "11260",
    "성북구": "11290",
    "강북구": "11305",
    "도봉구": "11320",
    "노원구": "11350",
    "은평구": "11380",
    "서대문구": "11410",
    "마포구": "11440",
    "양천구": "11470",
    "강서구": "11500",
    "구로구": "11530",
    "금천구": "11545",
    "영등포구": "11560",
    "동작구": "11590",
    "관악구": "11620",
    "서초구": "11650",
    "강남구": "11680",
    "송파구": "11710",
    "강동구": "11740",
}


class SeoulSalesCsvError(RuntimeError):
    pass


@dataclass(frozen=True)
class SalesMarketRecommendation:
    admin_dong_name: str
    service_name: str
    sales_amount: float
    sales_count: float
    average_ticket: float
    top_time_slot: str
    top_age_group: str
    weekday_share: float
    weekend_share: float
    recommended_item: str
    rationale: str


@dataclass(frozen=True)
class SalesMarketSummary:
    source_file: str
    requested_region: str
    analyzed_admin_dongs: list[str]
    region_note: str
    business_keywords: list[str]
    latest_period: str
    matched_rows: list[dict[str, Any]]
    totals: dict[str, float]
    derived: dict[str, Any]
    recommendations: list[SalesMarketRecommendation] = field(default_factory=list)
    api_refresh: dict[str, Any] = field(default_factory=dict)
    fallback_used: bool = False


def save_sales_csv(rows: list[dict[str, Any]], csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = sorted({key for row in rows for key in row.keys()} | REQUIRED_COLUMNS)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def refresh_sales_csv(csv_path: Path, fetch_result: SeoulSalesFetchResult) -> None:
    save_sales_csv(fetch_result.rows, csv_path)


def load_sales_rows(csv_path: Path) -> list[dict[str, str]]:
    if not csv_path.exists():
        raise SeoulSalesCsvError(f"CSV 파일을 찾을 수 없습니다: {csv_path}")
    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames is None:
            raise SeoulSalesCsvError("CSV 헤더가 없습니다.")
        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise SeoulSalesCsvError(f"CSV 필수 컬럼이 없습니다: {', '.join(sorted(missing))}")
        return [dict(row) for row in reader]


def summarize_sales_market(
    csv_path: Path,
    *,
    requested_region: str,
    business_keywords: list[str],
    api_refresh: dict[str, Any] | None = None,
    fallback_used: bool = False,
) -> SalesMarketSummary:
    rows = load_sales_rows(csv_path)
    keywords = business_keywords or keywords_for_business("cafe")
    admin_dongs = _admin_dongs_for_region(requested_region)
    region_rows = [
        row
        for row in rows
        if _matches_region(row, requested_region=requested_region, admin_dongs=admin_dongs)
    ]
    if not region_rows:
        raise SeoulSalesCsvError(f"{requested_region}에 해당하는 행정동 매출 row가 없습니다.")

    latest_period = max(str(row.get("STDR_YYQU_CD", "")) for row in region_rows)
    latest_rows = [
        row
        for row in region_rows
        if str(row.get("STDR_YYQU_CD", "")) == latest_period
        and _matches_business(row, keywords)
    ]
    if not latest_rows:
        raise SeoulSalesCsvError(
            f"{requested_region}의 최신 기준 년분기에서 업종 키워드와 일치하는 매출 row가 없습니다."
        )

    matched_rows = [_normalize_row(row) for row in latest_rows]
    totals = _sum_totals(matched_rows)
    derived = _derive_metrics(totals)
    analyzed_dongs = sorted({str(row["admin_dong_name"]) for row in matched_rows})
    recommendations = _build_recommendations(matched_rows)
    return SalesMarketSummary(
        source_file=str(csv_path),
        requested_region=requested_region,
        analyzed_admin_dongs=analyzed_dongs,
        region_note=_region_note(requested_region, analyzed_dongs),
        business_keywords=keywords,
        latest_period=latest_period,
        matched_rows=matched_rows,
        totals=totals,
        derived=derived,
        recommendations=recommendations,
        api_refresh=api_refresh or {},
        fallback_used=fallback_used,
    )


def _admin_dongs_for_region(region: str) -> list[str]:
    normalized = str(region or "").strip()
    if not normalized:
        return []
    return BROAD_DONG_ALIASES.get(normalized, [normalized])


def _matches_region(
    row: dict[str, str],
    *,
    requested_region: str,
    admin_dongs: list[str],
) -> bool:
    admin_dong_name = str(row.get("ADSTRD_CD_NM", "")).strip()
    if any(admin_dong_name == dong for dong in admin_dongs):
        return True
    district_prefix = SEOUL_DISTRICT_CODE_PREFIXES.get(str(requested_region or "").strip())
    if not district_prefix:
        return False
    return str(row.get("ADSTRD_CD", "")).startswith(district_prefix)


def _matches_business(row: dict[str, str], keywords: list[str]) -> bool:
    service_name = str(row.get("SVC_INDUTY_CD_NM", ""))
    return any(keyword in service_name for keyword in keywords)


def _region_note(requested_region: str, analyzed_dongs: list[str]) -> str:
    if requested_region in SEOUL_DISTRICT_CODE_PREFIXES:
        return (
            f"{requested_region} 자치구 입력은 행정동 {', '.join(analyzed_dongs)}별로 "
            "나누어 추정매출을 분석합니다."
        )
    if len(analyzed_dongs) == 1 and analyzed_dongs[0] == requested_region:
        return f"{requested_region} 행정동 단위로 추정매출을 분석합니다."
    return (
        f"입력 지역 {requested_region}은 행정동 {', '.join(analyzed_dongs)} 묶음으로 "
        "추정매출을 분석합니다."
    )


def _normalize_row(row: dict[str, str]) -> dict[str, Any]:
    return {
        "period": str(row.get("STDR_YYQU_CD", "")),
        "admin_dong_code": str(row.get("ADSTRD_CD", "")),
        "admin_dong_name": str(row.get("ADSTRD_CD_NM", "")),
        "service_code": str(row.get("SVC_INDUTY_CD", "")),
        "service_name": str(row.get("SVC_INDUTY_CD_NM", "")),
        "sales_amount": _float(row.get("THSMON_SELNG_AMT")),
        "sales_count": _float(row.get("THSMON_SELNG_CO")),
        "weekday_sales_amount": _float(row.get("MDWK_SELNG_AMT")),
        "weekend_sales_amount": _float(row.get("WKEND_SELNG_AMT")),
        "time_06_11_sales_amount": _float(row.get("TMZON_06_11_SELNG_AMT")),
        "time_11_14_sales_amount": _float(row.get("TMZON_11_14_SELNG_AMT")),
        "time_14_17_sales_amount": _float(row.get("TMZON_14_17_SELNG_AMT")),
        "time_17_21_sales_amount": _float(row.get("TMZON_17_21_SELNG_AMT")),
        "time_21_24_sales_amount": _float(row.get("TMZON_21_24_SELNG_AMT")),
        "male_sales_amount": _float(row.get("ML_SELNG_AMT")),
        "female_sales_amount": _float(row.get("FML_SELNG_AMT")),
        "age_20_sales_amount": _float(row.get("AGRDE_20_SELNG_AMT")),
        "age_30_sales_amount": _float(row.get("AGRDE_30_SELNG_AMT")),
        "age_40_sales_amount": _float(row.get("AGRDE_40_SELNG_AMT")),
        "age_50_sales_amount": _float(row.get("AGRDE_50_SELNG_AMT")),
        "age_60_sales_amount": _float(row.get("AGRDE_60_ABOVE_SELNG_AMT")),
    }


def _sum_totals(rows: list[dict[str, Any]]) -> dict[str, float]:
    keys = [
        "sales_amount",
        "sales_count",
        "weekday_sales_amount",
        "weekend_sales_amount",
        "time_06_11_sales_amount",
        "time_11_14_sales_amount",
        "time_14_17_sales_amount",
        "time_17_21_sales_amount",
        "time_21_24_sales_amount",
        "male_sales_amount",
        "female_sales_amount",
        "age_20_sales_amount",
        "age_30_sales_amount",
        "age_40_sales_amount",
        "age_50_sales_amount",
        "age_60_sales_amount",
    ]
    return {
        key: round(sum(float(row.get(key) or 0) for row in rows), 3)
        for key in keys
    }


def _derive_metrics(totals: dict[str, float]) -> dict[str, Any]:
    sales_amount = totals.get("sales_amount", 0.0)
    sales_count = totals.get("sales_count", 0.0)
    average_ticket = sales_amount / sales_count if sales_count else 0.0
    time_slots = {
        "06~11": totals.get("time_06_11_sales_amount", 0.0),
        "11~14": totals.get("time_11_14_sales_amount", 0.0),
        "14~17": totals.get("time_14_17_sales_amount", 0.0),
        "17~21": totals.get("time_17_21_sales_amount", 0.0),
        "21~24": totals.get("time_21_24_sales_amount", 0.0),
    }
    age_groups = {
        "20대": totals.get("age_20_sales_amount", 0.0),
        "30대": totals.get("age_30_sales_amount", 0.0),
        "40대": totals.get("age_40_sales_amount", 0.0),
        "50대": totals.get("age_50_sales_amount", 0.0),
        "60대 이상": totals.get("age_60_sales_amount", 0.0),
    }
    weekday_amount = totals.get("weekday_sales_amount", 0.0)
    weekend_amount = totals.get("weekend_sales_amount", 0.0)
    return {
        "average_ticket": round(average_ticket, 0),
        "weekday_share": _share(weekday_amount, weekday_amount + weekend_amount),
        "weekend_share": _share(weekend_amount, weekday_amount + weekend_amount),
        "top_time_slot": _top_key(time_slots),
        "top_age_group": _top_key(age_groups),
        "female_share": _share(
            totals.get("female_sales_amount", 0.0),
            totals.get("female_sales_amount", 0.0)
            + totals.get("male_sales_amount", 0.0),
        ),
    }


def _build_recommendations(
    rows: list[dict[str, Any]],
    *,
    limit: int = 5,
) -> list[SalesMarketRecommendation]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        key = (str(row["admin_dong_name"]), str(row["service_name"]))
        grouped.setdefault(key, []).append(row)

    recommendations: list[SalesMarketRecommendation] = []
    for (admin_dong_name, service_name), group_rows in grouped.items():
        totals = _sum_totals(group_rows)
        derived = _derive_metrics(totals)
        recommendations.append(
            SalesMarketRecommendation(
                admin_dong_name=admin_dong_name,
                service_name=service_name,
                sales_amount=totals.get("sales_amount", 0.0),
                sales_count=totals.get("sales_count", 0.0),
                average_ticket=derived.get("average_ticket", 0.0),
                top_time_slot=str(derived.get("top_time_slot", "")),
                top_age_group=str(derived.get("top_age_group", "")),
                weekday_share=float(derived.get("weekday_share", 0.0)),
                weekend_share=float(derived.get("weekend_share", 0.0)),
                recommended_item=_recommended_item(
                    service_name,
                    top_time_slot=str(derived.get("top_time_slot", "")),
                    top_age_group=str(derived.get("top_age_group", "")),
                    weekday_share=float(derived.get("weekday_share", 0.0)),
                ),
                rationale=_recommendation_rationale(
                    admin_dong_name,
                    service_name,
                    totals,
                    derived,
                ),
            )
        )
    return sorted(
        recommendations,
        key=lambda item: (item.sales_amount, item.sales_count),
        reverse=True,
    )[:limit]


def _recommended_item(
    service_name: str,
    *,
    top_time_slot: str,
    top_age_group: str,
    weekday_share: float,
) -> str:
    time_label = _time_label(top_time_slot)
    weekday_label = "주중 직장인형" if weekday_share >= 0.6 else "주말·방문객형"
    age_label = top_age_group or "주요 고객층"
    mapping = {
        "한식음식점": f"{weekday_label} {time_label} 한식 다이닝",
        "분식전문점": f"{time_label} 빠른 회전 분식·간편식",
        "양식음식점": f"{age_label} 대상 캐주얼 양식",
        "일식음식점": f"{time_label} 소형 일식·덮밥 전문점",
        "중식음식점": f"{weekday_label} 중식 식사·회식형 매장",
        "커피-음료": f"{age_label} {time_label} 커피·음료 전문점",
    }
    return mapping.get(service_name, f"{service_name} 특화 매장")


def _recommendation_rationale(
    admin_dong_name: str,
    service_name: str,
    totals: dict[str, float],
    derived: dict[str, Any],
) -> str:
    return (
        f"{admin_dong_name}의 {service_name}은 매출 규모 {totals.get('sales_amount', 0):,.0f}원, "
        f"매출 건수 {totals.get('sales_count', 0):,.0f}건이며 "
        f"{derived.get('top_time_slot', '')} 시간대와 {derived.get('top_age_group', '')} 신호가 강합니다. "
        "금액 순위는 참고용이며 실제 메뉴 확정 전 경쟁밀도, 임대료, 최신 트렌드 출처 확인이 필요합니다."
    )


def _time_label(top_time_slot: str) -> str:
    if top_time_slot == "06~11":
        return "아침"
    if top_time_slot == "11~14":
        return "점심"
    if top_time_slot in {"17~21", "21~24"}:
        return "저녁"
    if top_time_slot == "14~17":
        return "오후"
    return "핵심 시간대"


def _top_key(values: dict[str, float]) -> str:
    if not values:
        return ""
    return max(values.items(), key=lambda item: item[1])[0]


def _share(value: float, total: float) -> float:
    return round(value / total, 3) if total else 0.0


def _float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
