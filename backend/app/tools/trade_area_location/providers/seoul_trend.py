from __future__ import annotations

import json
from datetime import date
from typing import Any
from urllib.error import HTTPError, URLError

from app.tools.trade_area_location.providers.common import (
    normalize_items,
    normalize_trade_area_data,
    number,
    provider_error_for,
    read_env,
    request_json,
)


SEOUL_TREND_PROVIDER_ID = "seoul_trade_area_trend_provider"
SEOUL_ENDPOINT = "http://openapi.seoul.go.kr:8088"
SEOUL_TREND_SERVICES = {
    "sales": "VwsmTrdarSelngQq",
    "footfall": "VwsmTrdarFlpopQq",
    "store": "VwsmTrdarStorQq",
}


def fetch_seoul_trade_area_trend_data(
    *,
    region: str,
    business_type: str,
    query: Any = None,
) -> dict[str, Any]:
    query_dict = query if isinstance(query, dict) else {}
    if not _has_seoul_region_signal(region, query_dict):
        return provider_error_for(
            provider_id=SEOUL_TREND_PROVIDER_ID,
            status="not_supported",
            message="서울시 시계열 provider는 서울 지역과 서울 상권코드가 있을 때만 실행합니다.",
        )

    api_key = read_env("SEOUL_OPEN_API_KEY") or read_env("SEOUL_API_KEY")
    if not api_key:
        return provider_error_for(
            provider_id=SEOUL_TREND_PROVIDER_ID,
            status="missing_key",
            message="SEOUL_OPEN_API_KEY 환경변수가 필요합니다.",
        )

    trdar_cd = str(query_dict.get("trdarCd") or query_dict.get("seoulTrdarCd") or "")
    if not trdar_cd:
        return provider_error_for(
            provider_id=SEOUL_TREND_PROVIDER_ID,
            status="missing_region_code",
            message="서울시 시계열 조회에는 trdarCd 또는 seoulTrdarCd가 필요합니다.",
        )

    year_quarters = _trend_year_quarters(query_dict)
    try:
        series = [
            _fetch_period_summary(
                api_key=api_key,
                year_quarter=year_quarter,
                query=query_dict,
            )
            for year_quarter in year_quarters
        ]
    except (HTTPError, URLError, TimeoutError) as exc:
        return provider_error_for(
            provider_id=SEOUL_TREND_PROVIDER_ID,
            status="request_failed",
            message=str(exc),
        )
    except json.JSONDecodeError as exc:
        return provider_error_for(
            provider_id=SEOUL_TREND_PROVIDER_ID,
            status="invalid_json",
            message=str(exc),
        )

    available_series = [
        item
        for item in series
        if item.get("monthly_avg_sales")
        or item.get("daily_footfall")
        or item.get("store_count")
    ]
    if len(available_series) < 2:
        return provider_error_for(
            provider_id=SEOUL_TREND_PROVIDER_ID,
            status="no_data",
            message="서울시 시계열 provider에서 비교 가능한 2개 이상 분기 데이터를 찾지 못했습니다.",
        )

    trend_summary = build_trend_summary(available_series)
    raw_data = {
        "period": str(available_series[-1].get("period") or ""),
        "data_scope": "seoul_detail_trend",
        "trend_series": available_series,
        "trend_summary": trend_summary,
        "sales_trend_direction": trend_summary.get("sales", {}).get("direction", ""),
        "footfall_trend_direction": trend_summary.get("footfall", {}).get(
            "direction", ""
        ),
        "trend_period_count": len(available_series),
        "trend_provider": SEOUL_TREND_PROVIDER_ID,
    }
    trade_area_data = normalize_trade_area_data(
        raw_data=raw_data,
        region=region,
        business_type=business_type,
        provider_id=SEOUL_TREND_PROVIDER_ID,
        provider_label="서울시 상권분석서비스 시계열 provider",
        is_real_data=True,
    )
    return {
        "trade_area_data": trade_area_data,
        "competitors": [],
        "footfall": {},
        "nearby_facilities": [],
        "provider_status": {
            "provider_id": SEOUL_TREND_PROVIDER_ID,
            "status": "ok",
            "message": "서울시 상권분석서비스 최근 분기 시계열 조회를 완료했습니다.",
            "request": {
                "services": SEOUL_TREND_SERVICES,
                "year_quarters": year_quarters,
                "trdarCd": trdar_cd,
                "trendPeriods": len(year_quarters),
            },
        },
    }


def build_trend_summary(series: list[dict[str, Any]]) -> dict[str, Any]:
    ordered = sorted(series, key=lambda item: str(item.get("year_quarter") or ""))
    return {
        "sales": _series_change(
            ordered,
            "monthly_avg_sales",
            label="월평균 매출",
        ),
        "transactions": _series_change(
            ordered,
            "monthly_avg_transactions",
            label="월평균 매출건수",
        ),
        "footfall": _series_change(
            ordered,
            "daily_footfall",
            label="일평균 유동인구",
        ),
        "store": _series_change(
            ordered,
            "store_count",
            label="점포수",
        ),
        "periods": [str(item.get("period") or "") for item in ordered],
    }


def _fetch_period_summary(
    *, api_key: str, year_quarter: str, query: dict[str, Any]
) -> dict[str, Any]:
    fetched = {
        name: _request_seoul_rows(
            api_key=api_key,
            service=service,
            year_quarter=year_quarter,
            query=query,
        )
        for name, service in SEOUL_TREND_SERVICES.items()
    }
    sales_rows = fetched["sales"]
    footfall_rows = fetched["footfall"]
    store_rows = fetched["store"]
    store_count = _average_from_rows(
        store_rows,
        ["SIMILR_INDUTY_STOR_CO", "STOR_CO", "TOT_STOR_CO", "점포_수"],
    )
    return {
        "year_quarter": year_quarter,
        "period": _period_label(year_quarter),
        "monthly_avg_sales": _average_from_rows(
            sales_rows,
            ["THSMON_SELNG_AMT", "월_매출_금액", "당월_매출_금액"],
        ),
        "monthly_avg_transactions": _average_from_rows(
            sales_rows,
            ["THSMON_SELNG_CO", "월_매출_건수", "당월_매출_건수"],
        ),
        "daily_footfall": _average_from_rows(
            footfall_rows,
            ["TOT_FLPOP_CO", "총_유동인구_수", "총유동인구수"],
        ),
        "store_count": store_count,
        "row_counts": {name: len(rows) for name, rows in fetched.items()},
    }


def _request_seoul_rows(
    *,
    api_key: str,
    service: str,
    year_quarter: str,
    query: dict[str, Any],
) -> list[dict[str, Any]]:
    start = int(query.get("trendSeoulStart") or query.get("seoulStart") or 1)
    end = int(query.get("trendSeoulEnd") or query.get("seoulEnd") or 1000)
    page_size = max(1, end - start + 1)
    matched_rows: list[dict[str, Any]] = []
    for page in range(_seoul_max_pages(query)):
        page_start = start + (page * page_size)
        page_end = page_start + page_size - 1
        payload = request_json(
            f"{SEOUL_ENDPOINT}/{api_key}/json/{service}/{page_start}/{page_end}/{year_quarter}",
            params={},
        )
        service_payload = payload.get(service)
        if not isinstance(service_payload, dict):
            break
        rows = normalize_items(service_payload.get("row"))
        if not rows:
            break
        matched_rows.extend(
            _filter_seoul_rows(rows, query=query, year_quarter=year_quarter)
        )
        total_count = int(service_payload.get("list_total_count") or 0)
        if total_count and page_end >= total_count:
            break
    return matched_rows


def _filter_seoul_rows(
    rows: list[dict[str, Any]], *, query: dict[str, Any], year_quarter: str
) -> list[dict[str, Any]]:
    filters = {
        "STDR_YYQU_CD": year_quarter,
        "TRDAR_SE_CD": query.get("trdarSeCd"),
        "TRDAR_CD": query.get("trdarCd") or query.get("seoulTrdarCd"),
        "SVC_INDUTY_CD": query.get("svcIndutyCd") or query.get("serviceCode"),
    }
    active_filters = {
        key: str(value) for key, value in filters.items() if value not in ("", None)
    }
    if not active_filters:
        return rows
    return [
        row
        for row in rows
        if all(
            key not in row or str(row.get(key) or "") == value
            for key, value in active_filters.items()
        )
    ]


def _series_change(
    series: list[dict[str, Any]], field: str, *, label: str
) -> dict[str, Any]:
    values = [
        (str(item.get("period") or ""), number(item.get(field)))
        for item in series
        if number(item.get(field))
    ]
    if len(values) < 2:
        return {"label": label, "direction": "unknown", "change_pct": None}
    first_period, first = values[0]
    last_period, last = values[-1]
    change_pct = round(((last - first) / first) * 100, 1) if first else None
    return {
        "label": label,
        "first_period": first_period,
        "last_period": last_period,
        "first": first,
        "last": last,
        "change_pct": change_pct,
        "direction": _direction(change_pct),
    }


def _direction(change_pct: float | None) -> str:
    if change_pct is None:
        return "unknown"
    if change_pct >= 5:
        return "increasing"
    if change_pct <= -5:
        return "decreasing"
    return "stable"


def _average_from_rows(rows: list[dict[str, Any]], keys: list[str]) -> float:
    values = []
    for row in rows:
        for key in keys:
            if key in row:
                value = number(row.get(key))
                if value:
                    values.append(value)
                break
    return sum(values) / len(values) if values else 0.0


def _trend_year_quarters(query: dict[str, Any]) -> list[str]:
    explicit = query.get("trendYearQuarters")
    if isinstance(explicit, list):
        values = [str(item) for item in explicit if str(item)]
        if values:
            return values[:8]
    end = str(
        query.get("trendEndYyquCd")
        or query.get("stdrYyquCd")
        or query.get("yearQuarter")
        or _default_year_quarter()
    )
    periods = max(2, min(int(query.get("trendPeriods") or 4), 8))
    return list(reversed(_previous_year_quarters(end, periods)))


def _seoul_max_pages(query: dict[str, Any]) -> int:
    explicit = query.get("trendSeoulMaxPages") or query.get("seoulMaxPages")
    if explicit not in ("", None):
        return max(1, min(int(str(explicit)), 50))
    if query.get("trdarCd") or query.get("seoulTrdarCd"):
        return 30
    return 1


def _previous_year_quarters(end: str, periods: int) -> list[str]:
    year = int(end[:4])
    quarter = int(end[4])
    result = []
    for _ in range(periods):
        result.append(f"{year:04d}{quarter}")
        quarter -= 1
        if quarter == 0:
            year -= 1
            quarter = 4
    return result


def _period_label(year_quarter: str) -> str:
    return f"{int(year_quarter[:4]):04d}-{int(year_quarter[4]) * 3:02d}"


def _default_year_quarter() -> str:
    today = date.today()
    quarter = ((today.month - 1) // 3) + 1
    quarter -= 1
    year = today.year
    if quarter == 0:
        year -= 1
        quarter = 4
    return f"{year:04d}{quarter}"


def _has_seoul_region_signal(region: str, query: dict[str, Any]) -> bool:
    return (
        "서울" in region
        or "seoul" in region.lower()
        or bool(query.get("trdarCd") or query.get("seoulTrdarCd"))
    )
