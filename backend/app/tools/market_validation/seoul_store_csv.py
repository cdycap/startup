import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.tools.market_validation.seoul_store_api import SeoulStoreFetchResult


REQUIRED_COLUMNS = {
    "STDR_YYQU_CD",
    "SIGNGU_CD",
    "SIGNGU_CD_NM",
    "SVC_INDUTY_CD",
    "SVC_INDUTY_CD_NM",
    "STOR_CO",
    "SIMILR_INDUTY_STOR_CO",
    "OPBIZ_RT",
    "OPBIZ_STOR_CO",
    "CLSBIZ_RT",
    "CLSBIZ_STOR_CO",
    "FRC_STOR_CO",
}


BUSINESS_KEYWORD_MAP = {
    "커피전문점": ["커피", "카페", "음료"],
    "커피 전문점": ["커피", "카페", "음료"],
    "카페": ["커피", "카페", "음료"],
    "디저트 카페": ["커피", "카페", "음료", "제과", "디저트"],
    "음식점": ["음식", "한식", "분식", "양식", "일식", "중식"],
    "cafe": ["커피", "카페", "음료"],
    "restaurant": ["음식", "한식", "분식", "양식", "일식", "중식"],
}


class SeoulStoreCsvError(RuntimeError):
    pass


@dataclass(frozen=True)
class StoreMarketSummary:
    source_file: str
    region: str
    requested_region: str
    region_note: str
    business_keywords: list[str]
    latest_period: str
    matched_rows: list[dict[str, Any]]
    totals: dict[str, float]
    derived: dict[str, Any]
    api_refresh: dict[str, Any] = field(default_factory=dict)
    fallback_used: bool = False


def save_store_csv(rows: list[dict[str, Any]], csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = sorted({key for row in rows for key in row.keys()} | REQUIRED_COLUMNS)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def refresh_store_csv(csv_path: Path, fetch_result: SeoulStoreFetchResult) -> None:
    save_store_csv(fetch_result.rows, csv_path)


def load_store_rows(csv_path: Path) -> list[dict[str, str]]:
    if not csv_path.exists():
        raise SeoulStoreCsvError(f"CSV 파일을 찾을 수 없습니다: {csv_path}")
    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames is None:
            raise SeoulStoreCsvError("CSV 헤더가 없습니다.")
        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise SeoulStoreCsvError(f"CSV 필수 컬럼이 없습니다: {', '.join(sorted(missing))}")
        return [dict(row) for row in reader]


def summarize_store_market(
    csv_path: Path,
    *,
    region: str,
    requested_region: str,
    region_note: str,
    business_keywords: list[str],
    api_refresh: dict[str, Any] | None = None,
    fallback_used: bool = False,
) -> StoreMarketSummary:
    rows = load_store_rows(csv_path)
    keywords = business_keywords or ["커피", "카페", "음료"]
    region_rows = [row for row in rows if str(row.get("SIGNGU_CD_NM", "")).strip() == region]
    if not region_rows:
        raise SeoulStoreCsvError(f"{region}에 해당하는 CSV row가 없습니다.")

    latest_period = max(str(row.get("STDR_YYQU_CD", "")) for row in region_rows)
    latest_rows = [
        row
        for row in region_rows
        if str(row.get("STDR_YYQU_CD", "")) == latest_period
        and _matches_business(row, keywords)
    ]
    if not latest_rows:
        raise SeoulStoreCsvError(
            f"{region}의 최신 기준 년분기에서 업종 키워드와 일치하는 row가 없습니다."
        )

    matched_rows = [_normalize_row(row) for row in latest_rows]
    totals = _sum_totals(matched_rows)
    derived = _derive_metrics(totals)
    return StoreMarketSummary(
        source_file=str(csv_path),
        region=region,
        requested_region=requested_region,
        region_note=region_note,
        business_keywords=keywords,
        latest_period=latest_period,
        matched_rows=matched_rows,
        totals=totals,
        derived=derived,
        api_refresh=api_refresh or {},
        fallback_used=fallback_used,
    )


def keywords_for_business(*values: str | None) -> list[str]:
    joined = " ".join(str(value or "") for value in values).strip()
    for trigger, keywords in BUSINESS_KEYWORD_MAP.items():
        if trigger and trigger in joined:
            return keywords
    return ["커피", "카페", "음료"] if not joined else [joined]


def _matches_business(row: dict[str, str], keywords: list[str]) -> bool:
    service_name = str(row.get("SVC_INDUTY_CD_NM", ""))
    return any(keyword in service_name for keyword in keywords)


def _normalize_row(row: dict[str, str]) -> dict[str, Any]:
    return {
        "period": str(row.get("STDR_YYQU_CD", "")),
        "district_code": str(row.get("SIGNGU_CD", "")),
        "district_name": str(row.get("SIGNGU_CD_NM", "")),
        "service_code": str(row.get("SVC_INDUTY_CD", "")),
        "service_name": str(row.get("SVC_INDUTY_CD_NM", "")),
        "store_count": _float(row.get("STOR_CO")),
        "similar_store_count": _float(row.get("SIMILR_INDUTY_STOR_CO")),
        "open_rate": _float(row.get("OPBIZ_RT")),
        "open_store_count": _float(row.get("OPBIZ_STOR_CO")),
        "close_rate": _float(row.get("CLSBIZ_RT")),
        "close_store_count": _float(row.get("CLSBIZ_STOR_CO")),
        "franchise_store_count": _float(row.get("FRC_STOR_CO")),
    }


def _sum_totals(rows: list[dict[str, Any]]) -> dict[str, float]:
    keys = [
        "store_count",
        "similar_store_count",
        "open_store_count",
        "close_store_count",
        "franchise_store_count",
    ]
    totals = {key: sum(float(row.get(key) or 0) for row in rows) for key in keys}
    open_rate_values = [float(row["open_rate"]) for row in rows if row.get("open_rate") is not None]
    close_rate_values = [float(row["close_rate"]) for row in rows if row.get("close_rate") is not None]
    totals["average_open_rate"] = (
        round(sum(open_rate_values) / len(open_rate_values), 2) if open_rate_values else 0.0
    )
    totals["average_close_rate"] = (
        round(sum(close_rate_values) / len(close_rate_values), 2) if close_rate_values else 0.0
    )
    return {key: round(value, 3) for key, value in totals.items()}


def _derive_metrics(totals: dict[str, float]) -> dict[str, Any]:
    store_count = totals.get("store_count", 0.0)
    franchise_count = totals.get("franchise_store_count", 0.0)
    net_open = totals.get("open_store_count", 0.0) - totals.get("close_store_count", 0.0)
    franchise_share = franchise_count / store_count if store_count else 0.0
    closure_pressure = "low"
    if totals.get("average_close_rate", 0) >= 5:
        closure_pressure = "high"
    elif totals.get("average_close_rate", 0) >= 2:
        closure_pressure = "medium"
    return {
        "net_open_store_count": round(net_open, 3),
        "franchise_share": round(franchise_share, 3),
        "closure_pressure": closure_pressure,
    }


def _float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
