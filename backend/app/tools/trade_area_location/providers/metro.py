from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError

from app.tools.trade_area_location.providers.common import (
    api_body,
    api_header,
    distribution,
    normalize_items,
    normalize_trade_area_data,
    number,
    provider_error_for,
    read_env,
    request_json,
    sum_from_rows,
)


METRO_PROVIDER_ID = "metro_trade_area_provider"
BUSAN_FACILITY_PROVIDER_ID = "busan_commercial_facility_api"
DAEJEON_SEOGU_FOOTFALL_PROVIDER_ID = "daejeon_seogu_footfall_api"
BUSAN_COMMERCIAL_FACILITY_ENDPOINT = (
    "http://apis.data.go.kr/6260000/BusanCommercialCountingService/"
    "getCommercialCountingList"
)
DAEJEON_SEOGU_API_BASE = "https://www.seogu.go.kr/seoguAPI/3660000"
DAEJEON_SEOGU_SERVICES = {
    "time": "getTrdarTmzonActoDynmcPpltnStts",
    "age": "getTrdarAgrdeActoDynmcPpltnStts",
}


def fetch_metro_trade_area_data(
    *,
    region: str,
    business_type: str,
    query: Any = None,
) -> dict[str, Any]:
    if _is_daejeon_region(region):
        return fetch_daejeon_seogu_trade_area_data(
            region=region,
            business_type=business_type,
            query=query,
        )
    if _is_busan_region(region):
        return fetch_busan_trade_area_data(
            region=region,
            business_type=business_type,
            query=query,
        )
    return provider_error_for(
        provider_id=METRO_PROVIDER_ID,
        status="not_supported",
        message=(
            "현재 metro provider는 부산 집객시설 API와 대전 서구 유동인구 API를 지원합니다. "
            "대구/광주/인천/울산/세종은 provider inventory 기준 추가 조사 후 연결합니다."
        ),
    )


def fetch_busan_trade_area_data(
    *,
    region: str,
    business_type: str,
    query: Any = None,
) -> dict[str, Any]:
    service_key = (
        read_env("BUSAN_OPEN_API_KEY")
        or read_env("PUBLIC_DATA_API_KEY")
        or read_env("DATA_GO_KR_API_KEY")
        or read_env("SEMAS_API_KEY")
    )
    if not service_key:
        return provider_error_for(
            provider_id=BUSAN_FACILITY_PROVIDER_ID,
            status="missing_key",
            message=(
                "부산 상권 집객시설 API는 공공데이터포털 serviceKey가 필요합니다. "
                "BUSAN_OPEN_API_KEY, PUBLIC_DATA_API_KEY, DATA_GO_KR_API_KEY 또는 "
                "SEMAS_API_KEY 중 하나를 등록하세요."
            ),
        )

    query_dict = query if isinstance(query, dict) else {}
    try:
        page_result = request_busan_facility_items(
            service_key=service_key,
            query=query_dict,
        )
    except (HTTPError, URLError, TimeoutError) as exc:
        return provider_error_for(
            provider_id=BUSAN_FACILITY_PROVIDER_ID,
            status="request_failed",
            message=str(exc),
        )
    except json.JSONDecodeError as exc:
        return provider_error_for(
            provider_id=BUSAN_FACILITY_PROVIDER_ID,
            status="invalid_json",
            message=str(exc),
        )

    if page_result["status"] != "ok":
        return provider_error_for(
            provider_id=BUSAN_FACILITY_PROVIDER_ID,
            status=page_result["status"],
            message=page_result["message"],
        )

    items = filter_busan_facility_items(page_result["items"], region, query_dict)
    if not items:
        return provider_error_for(
            provider_id=BUSAN_FACILITY_PROVIDER_ID,
            status="no_data",
            message="부산 상권 집객시설 API에서 조건에 맞는 상권 집객시설 데이터를 찾지 못했습니다.",
        )

    raw_data = summarize_busan_facility_rows(items)
    raw_data.update(
        {
            "period": "2025-08",
            "data_scope": "metro_enriched",
            "metro_provider": "busan_commercial_facility_api",
            "metro_row_count": len(items),
            "metro_total_count": page_result["total_count"],
            "metro_samples": items[:20],
        }
    )
    trade_area_data = normalize_trade_area_data(
        raw_data=raw_data,
        region=region,
        business_type=business_type,
        provider_id=BUSAN_FACILITY_PROVIDER_ID,
        provider_label="부산광역시 상권 집객시설 현황 API",
        is_real_data=True,
    )
    return {
        "trade_area_data": trade_area_data,
        "competitors": [],
        "footfall": {},
        "nearby_facilities": busan_nearby_facilities(items),
        "provider_status": {
            "provider_id": BUSAN_FACILITY_PROVIDER_ID,
            "status": "ok",
            "message": "부산광역시 상권 집객시설 API 조회를 완료했습니다.",
            "request": {
                "endpoint": BUSAN_COMMERCIAL_FACILITY_ENDPOINT,
                "pageNo": int(query_dict.get("busanPageNo") or 1),
                "numOfRows": int(query_dict.get("busanNumOfRows") or 100),
                "maxPages": busan_max_pages(query_dict),
            },
        },
    }


def fetch_daejeon_seogu_trade_area_data(
    *,
    region: str,
    business_type: str,
    query: Any = None,
) -> dict[str, Any]:
    if "서구" not in region and "seogu" not in region.lower():
        return provider_error_for(
            provider_id=DAEJEON_SEOGU_FOOTFALL_PROVIDER_ID,
            status="not_supported",
            message=(
                "현재 대전 metro provider는 대전광역시 서구 상권별 유동인구 API만 지원합니다. "
                "대전 타 구는 추가 provider 확인이 필요합니다."
            ),
        )

    query_dict = query if isinstance(query, dict) else {}
    try:
        fetched = {
            name: request_daejeon_seogu_rows(service=service, query=query_dict)
            for name, service in DAEJEON_SEOGU_SERVICES.items()
        }
    except (HTTPError, URLError, TimeoutError) as exc:
        return provider_error_for(
            provider_id=DAEJEON_SEOGU_FOOTFALL_PROVIDER_ID,
            status="request_failed",
            message=str(exc),
        )
    except json.JSONDecodeError as exc:
        return provider_error_for(
            provider_id=DAEJEON_SEOGU_FOOTFALL_PROVIDER_ID,
            status="invalid_json",
            message=str(exc),
        )

    filtered = {
        name: filter_daejeon_seogu_rows(rows, region, query_dict)
        for name, rows in fetched.items()
    }
    flattened_rows = [row for rows in filtered.values() for row in rows]
    if not flattened_rows:
        return provider_error_for(
            provider_id=DAEJEON_SEOGU_FOOTFALL_PROVIDER_ID,
            status="no_data",
            message="대전 서구 상권별 유동인구 API에서 조건에 맞는 데이터를 찾지 못했습니다.",
        )

    raw_data = summarize_daejeon_seogu_rows(filtered)
    raw_data.update(
        {
            "period": extract_daejeon_period(flattened_rows),
            "data_scope": "metro_enriched",
            "metro_provider": "daejeon_seogu_footfall_api",
            "metro_row_counts": {name: len(rows) for name, rows in filtered.items()},
            "metro_samples": {name: rows[:20] for name, rows in filtered.items()},
        }
    )
    trade_area_data = normalize_trade_area_data(
        raw_data=raw_data,
        region=region,
        business_type=business_type,
        provider_id=DAEJEON_SEOGU_FOOTFALL_PROVIDER_ID,
        provider_label="대전광역시 서구 상권별 유동인구 API",
        is_real_data=True,
    )
    return {
        "trade_area_data": trade_area_data,
        "competitors": [],
        "footfall": {},
        "nearby_facilities": [],
        "provider_status": {
            "provider_id": DAEJEON_SEOGU_FOOTFALL_PROVIDER_ID,
            "status": "ok",
            "message": "대전광역시 서구 상권별 유동인구 API 조회를 완료했습니다.",
            "request": {
                "services": DAEJEON_SEOGU_SERVICES,
                "pageNo": int(query_dict.get("daejeonPageNo") or 1),
                "numOfRows": int(query_dict.get("daejeonNumOfRows") or 100),
                "maxPages": daejeon_max_pages(query_dict),
            },
        },
    }


def request_busan_facility_items(
    *, service_key: str, query: dict[str, Any]
) -> dict[str, Any]:
    page_size = max(1, int(query.get("busanNumOfRows") or 100))
    base_page = int(query.get("busanPageNo") or 1)
    max_pages = busan_max_pages(query)
    all_items: list[dict[str, Any]] = []
    total_count = 0
    pages_fetched = 0
    for page_offset in range(max_pages):
        page_no = base_page + page_offset
        payload = request_json(
            BUSAN_COMMERCIAL_FACILITY_ENDPOINT,
            params={
                "serviceKey": service_key,
                "pageNo": page_no,
                "numOfRows": page_size,
                "resultType": "json",
            },
        )
        body = api_body(payload)
        header = api_header(payload)
        result_code = str(header.get("resultCode") or "")
        if result_code and result_code != "00":
            if all_items:
                break
            return {
                "status": "api_error",
                "message": str(header.get("resultMsg") or result_code),
                "items": [],
                "total_count": 0,
                "pages_fetched": pages_fetched,
            }
        page_items = normalize_items(body.get("items"))
        total_count = int(body.get("totalCount") or total_count or len(page_items))
        if not page_items:
            break
        all_items.extend(page_items)
        pages_fetched += 1
        if total_count and len(all_items) >= total_count:
            break
    return {
        "status": "ok",
        "message": "",
        "items": all_items,
        "total_count": total_count or len(all_items),
        "pages_fetched": pages_fetched,
    }


def request_daejeon_seogu_rows(
    *, service: str, query: dict[str, Any]
) -> list[dict[str, Any]]:
    page_size = max(1, int(query.get("daejeonNumOfRows") or 100))
    base_page = int(query.get("daejeonPageNo") or 1)
    rows: list[dict[str, Any]] = []
    for page_offset in range(daejeon_max_pages(query)):
        payload = request_json(
            f"{DAEJEON_SEOGU_API_BASE}/{service}",
            params={
                "pageNo": base_page + page_offset,
                "numOfRows": page_size,
                **daejeon_query_filters(query),
            },
        )
        header = api_header(payload)
        result_code = str(header.get("resultCode") or "")
        if result_code and result_code not in {"C00", "00"}:
            break
        body = api_body(payload)
        page_rows = normalize_items(body.get("items"))
        if not page_rows:
            break
        rows.extend(page_rows)
        total_count = int(body.get("totalCnt") or body.get("totalCount") or 0)
        if total_count and len(rows) >= total_count:
            break
    return rows


def daejeon_query_filters(query: dict[str, Any]) -> dict[str, Any]:
    filters = {}
    for source, target in (
        ("daejeonTrdarCd", "trdar_cd"),
        ("trdar_cd", "trdar_cd"),
        ("daejeonTrdar", "trdar"),
        ("daejeonYear", "stdyy"),
        ("stdyy", "stdyy"),
        ("daejeonTimeBandCode", "tmzon_cd"),
        ("tmzon_cd", "tmzon_cd"),
        ("daejeonAgeCode", "agrde_cd"),
        ("agrde_cd", "agrde_cd"),
    ):
        value = query.get(source)
        if value not in ("", None):
            filters[target] = value
    return filters


def filter_busan_facility_items(
    items: list[dict[str, Any]], region: str, query: dict[str, Any]
) -> list[dict[str, Any]]:
    explicit_name = str(
        query.get("busanCommercialName")
        or query.get("metroAreaName")
        or query.get("commercialName")
        or ""
    ).strip()
    tokens = [
        token
        for token in (explicit_name, *region_search_tokens(region))
        if len(token) >= 2
    ]
    if not tokens:
        return items
    filtered = [
        item
        for item in items
        if any(token in str(item.get("comm_nm") or "") for token in tokens)
    ]
    return filtered or items


def filter_daejeon_seogu_rows(
    rows: list[dict[str, Any]], region: str, query: dict[str, Any]
) -> list[dict[str, Any]]:
    explicit_name = str(
        query.get("daejeonCommercialName")
        or query.get("metroAreaName")
        or query.get("commercialName")
        or ""
    ).strip()
    tokens = [
        token
        for token in (explicit_name, *region_search_tokens(region))
        if len(token) >= 2 and token not in {"대전", "대전광역시", "서구"}
    ]
    if not tokens:
        return rows
    filtered = [
        row
        for row in rows
        if any(
            token in str(row.get("trdar_nm") or row.get("admd_nm") or "")
            for token in tokens
        )
    ]
    return filtered or rows


def region_search_tokens(region: str) -> list[str]:
    ignored = {
        "부산",
        "부산광역시",
        "대전",
        "대전광역시",
        "광역시",
        "시",
        "구",
        "군",
        "동",
        "읍",
        "면",
        "상권",
    }
    tokens = []
    for raw_token in region.replace(",", " ").split():
        token = raw_token.strip()
        trimmed = (
            token.removesuffix("광역시")
            .removesuffix("구")
            .removesuffix("동")
            .removesuffix("상권")
        )
        for candidate in (token, trimmed):
            if candidate and candidate not in ignored and candidate not in tokens:
                tokens.append(candidate)
    return tokens


def summarize_busan_facility_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    totals = {
        "facility_total": sum_from_rows(rows, ["fac_total"]),
        "government_facilities": sum_from_rows(rows, ["gov_total"]),
        "school_facilities": sum_from_rows(rows, ["sch_total"]),
        "hospital_facilities": sum_from_rows(rows, ["hos_total", "hot_total"]),
        "transport_facilities_count": sum_from_rows(rows, ["bus_total"]),
        "subway_facilities": sum_from_rows(rows, ["sub_total"]),
        "shopping_facilities": sum_from_rows(rows, ["sho_total"]),
    }
    facility_mix = {
        "관공서": totals["government_facilities"],
        "학교": totals["school_facilities"],
        "병원": totals["hospital_facilities"],
        "교통": totals["transport_facilities_count"],
        "지하철": totals["subway_facilities"],
        "쇼핑": totals["shopping_facilities"],
    }
    return {
        **totals,
        "anchor_facility_count": totals["facility_total"],
        "anchor_facility_mix": {
            label: value for label, value in facility_mix.items() if value
        },
        "anchor_facilities": top_busan_facility_areas(rows),
        "metro_facility_distribution": distribution(rows, "type_nm"),
        "metro_enrichment_note": (
            "부산광역시 상권 집객시설 현황 API는 매출/유동 직접 지표가 아니라 "
            "집객시설 기반 입지 보강 지표입니다."
        ),
    }


def summarize_daejeon_seogu_rows(
    fetched: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    time_rows = fetched.get("time", [])
    age_rows = fetched.get("age", [])
    return {
        "metro_footfall_time_ratio": top_ratio_by_label(time_rows, "tmzon_nm"),
        "metro_footfall_gender_ratio": top_ratio_by_label(time_rows, "sexdstn_nm"),
        "metro_footfall_age_gender_ratio": top_ratio_by_label(
            age_rows,
            "agrde_nm",
            secondary_label_key="sexdstn_nm",
        ),
        "metro_footfall_trade_area_ratio": top_ratio_by_label(
            time_rows,
            "trdar_nm",
        ),
        "metro_enrichment_note": (
            "대전광역시 서구 API는 유동인구 수가 아니라 시간대/연령대/성별 유동인구 비율입니다."
        ),
    }


def top_ratio_by_label(
    rows: list[dict[str, Any]],
    label_key: str,
    *,
    secondary_label_key: str = "",
    limit: int = 8,
) -> dict[str, float]:
    grouped: dict[str, float] = {}
    for row in rows:
        label = str(row.get(label_key) or "미분류")
        if secondary_label_key:
            secondary = str(row.get(secondary_label_key) or "")
            if secondary:
                label = f"{label} {secondary}"
        value = number(row.get("dynmc_ppltn_rt"))
        if value:
            grouped[label] = max(grouped.get(label, 0.0), value)
    return dict(sorted(grouped.items(), key=lambda item: item[1], reverse=True)[:limit])


def top_busan_facility_areas(
    rows: list[dict[str, Any]], *, limit: int = 8
) -> list[dict[str, Any]]:
    ranked = sorted(rows, key=lambda item: number(item.get("fac_total")), reverse=True)
    return [
        {
            "name": str(item.get("comm_nm") or "상권명 미입력"),
            "type": str(item.get("type_nm") or ""),
            "facility_count": number(item.get("fac_total")),
            "source": "부산광역시 상권 집객시설 현황 API",
        }
        for item in ranked[:limit]
        if number(item.get("fac_total"))
    ]


def busan_nearby_facilities(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    facilities = []
    for area in top_busan_facility_areas(rows, limit=10):
        facilities.append(
            {
                "type": "anchor_facility_area",
                "name": area["name"],
                "count": area["facility_count"],
                "source": area["source"],
            }
        )
    return facilities


def extract_daejeon_period(rows: list[dict[str, Any]]) -> str:
    for row in rows:
        year = row.get("stdyy")
        month = row.get("stdmt")
        if year and month:
            return f"{int(str(year)):04d}-{int(str(month)):02d}"
    return "2021-12"


def busan_max_pages(query: dict[str, Any]) -> int:
    return max(
        1, min(int(query.get("busanMaxPages") or query.get("maxPages") or 5), 20)
    )


def daejeon_max_pages(query: dict[str, Any]) -> int:
    return max(
        1, min(int(query.get("daejeonMaxPages") or query.get("maxPages") or 3), 20)
    )


def _is_busan_region(region: str) -> bool:
    return "부산" in region or "busan" in region.lower()


def _is_daejeon_region(region: str) -> bool:
    return "대전" in region or "daejeon" in region.lower()
