from __future__ import annotations

import json
import os
from copy import deepcopy
from datetime import date
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from app.tools.trade_area_location.region_normalizer import (
    RegionNormalizationResult,
    normalize_trade_area_region,
)
from app.tools.trade_area_location.providers.metro import fetch_metro_trade_area_data
from app.tools.trade_area_location.providers.seoul_trend import (
    fetch_seoul_trade_area_trend_data,
)


PROTOTYPE_PROVIDER_ID = "prototype_trade_area_provider"
SEMAS_PROVIDER_ID = "semas_store_location_api"
SEOUL_PROVIDER_ID = "seoul_golmok_trade_area_api"
SGIS_PROVIDER_ID = "sgis_national_stats_api"
SEMAS_ENDPOINT = "https://apis.data.go.kr/B553077/api/open/sdsc2/storeListInDong"
SEOUL_ENDPOINT = "http://openapi.seoul.go.kr:8088"
SGIS_ENDPOINT = "https://sgisapi.mods.go.kr/OpenAPI3"
SGIS_AUTH_ENDPOINT = f"{SGIS_ENDPOINT}/auth/authentication.json"
_ENV_FILE_CACHE: dict[str, str] | None = None
SEOUL_DEFAULT_SERVICES = {
    "sales": "VwsmTrdarSelngQq",
    "footfall": "VwsmTrdarFlpopQq",
    "resident": "VwsmTrdarRepopQq",
    "worker": "VwsmTrdarWrcPopltnQq",
    "store": "VwsmTrdarStorQq",
}
SEOUL_SERVICE_FILTER_FIELDS = {
    "sales": ("stdrYyquCd",),
    "footfall": ("stdrYyquCd",),
    "resident": ("stdrYyquCd",),
    "worker": ("stdrYyquCd",),
    "store": ("stdrYyquCd",),
}
SEOUL_QUERY_ALIASES = {
    "stdrYyquCd": ("stdrYyquCd", "stdrYyqu", "yearQuarter"),
    "stdrYyCd": ("stdrYyCd", "year"),
    "stdrQuCd": ("stdrQuCd", "quarter"),
    "trdarSeCd": ("trdarSeCd",),
    "trdarCd": ("trdarCd", "seoulTrdarCd"),
    "svcIndutyCd": ("svcIndutyCd", "serviceCode"),
}
BUSINESS_TYPE_CODES = {
    "cafe": {"indsLclsCd": "I2", "indsMclsCd": "I212", "indsSclsCd": "I21201"},
    "카페": {"indsLclsCd": "I2", "indsMclsCd": "I212", "indsSclsCd": "I21201"},
    "coffee": {"indsLclsCd": "I2", "indsMclsCd": "I212", "indsSclsCd": "I21201"},
    "academy": {"indsLclsCd": "P1"},
    "학원": {"indsLclsCd": "P1"},
    "beauty": {"indsLclsCd": "S2"},
    "뷰티": {"indsLclsCd": "S2"},
    "미용": {"indsLclsCd": "S2"},
}
SEOUL_BUSINESS_TYPE_CODES = {
    "cafe": {"svcIndutyCd": "CS100010", "svcIndutyCdNm": "커피-음료"},
    "카페": {"svcIndutyCd": "CS100010", "svcIndutyCdNm": "커피-음료"},
    "coffee": {"svcIndutyCd": "CS100010", "svcIndutyCdNm": "커피-음료"},
}


def enrich_trade_area_inputs(inputs: dict[str, Any]) -> dict[str, Any]:
    """Attach normalized trade-area data when explicitly requested.

    The prototype provider is deterministic and not an official data source.
    It exists to prove the future tool/API boundary without changing shared
    app tools before the team-level integration rules are fixed.
    """
    enriched = deepcopy(inputs)
    if enriched.get("trade_area_data"):
        enriched["trade_area_data"] = normalize_trade_area_data(
            raw_data=enriched["trade_area_data"],
            region=str(enriched.get("region") or ""),
            business_type=str(enriched.get("business_type") or ""),
            provider_id="provided_input",
            provider_label="사용자/상위 도구 제공 데이터",
            is_real_data=bool(enriched.get("trade_area_data_is_real")),
        )
        return enriched

    if not enriched.get("auto_enrich_trade_area_data"):
        return enriched

    region = str(enriched.get("region") or "")
    business_type = str(enriched.get("business_type") or "")
    if not region or not business_type:
        return enriched

    region_normalization = normalize_trade_area_region(
        _region_normalization_text(region=region, inputs=enriched)
    )
    enriched["region_normalization"] = region_normalization
    enriched["trade_area_query"] = _merge_trade_area_query(
        explicit_query=enriched.get("trade_area_query"),
        region_normalization=region_normalization,
        business_type=business_type,
    )

    provider_name = str(enriched.get("trade_area_data_provider") or "auto")
    if provider_name == "semas":
        provider_result = fetch_semas_trade_area_data(
            region=region,
            business_type=business_type,
            query=enriched["trade_area_query"],
        )
    elif provider_name in {"auto", "full"}:
        provider_result = fetch_full_trade_area_data(
            region=region,
            business_type=business_type,
            query=enriched["trade_area_query"],
        )
    elif provider_name == "semas_seoul":
        provider_result = fetch_combined_trade_area_data(
            region=region,
            business_type=business_type,
            query=enriched["trade_area_query"],
        )
    elif provider_name == "seoul":
        provider_result = fetch_seoul_trade_area_data(
            region=region,
            business_type=business_type,
            query=enriched["trade_area_query"],
        )
    elif provider_name == "sgis":
        provider_result = fetch_sgis_trade_area_data(
            region=region,
            business_type=business_type,
            query=enriched["trade_area_query"],
        )
    elif provider_name == "semas_sgis":
        provider_result = fetch_semas_sgis_trade_area_data(
            region=region,
            business_type=business_type,
            query=enriched["trade_area_query"],
        )
    else:
        provider_result = build_prototype_trade_area_data(
            region=region,
            business_type=business_type,
        )

    if provider_result["provider_status"]["status"] != "ok":
        enriched["data_provider_status"] = provider_result["provider_status"]
        return enriched

    enriched["trade_area_data"] = provider_result["trade_area_data"]
    enriched.setdefault("competitors", provider_result["competitors"])
    enriched.setdefault("footfall", provider_result["footfall"])
    enriched.setdefault("nearby_facilities", provider_result["nearby_facilities"])
    enriched["data_provider_status"] = provider_result["provider_status"]
    return enriched


def _region_normalization_text(*, region: str, inputs: dict[str, Any]) -> str:
    context_parts = [region]
    for customer in _string_items(inputs.get("target_customers")):
        context_parts.append(customer)
    for customer in _string_items(inputs.get("target_customer")):
        context_parts.append(customer)
    for facility in inputs.get("nearby_facilities") or []:
        if isinstance(facility, dict):
            context_parts.extend(
                str(value) for value in facility.values() if value not in ("", None)
            )
        elif facility:
            context_parts.append(str(facility))
    return " ".join(context_parts)


def _string_items(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if item]
    if isinstance(value, str) and value:
        return [value]
    return []


def _merge_trade_area_query(
    *,
    explicit_query: Any,
    region_normalization: RegionNormalizationResult,
    business_type: str,
) -> dict[str, Any]:
    query = deepcopy(explicit_query) if isinstance(explicit_query, dict) else {}
    provider_query = region_normalization.get("provider_query", {})
    semas_query = provider_query.get("semas", {})
    seoul_query = provider_query.get("seoul", {})
    sgis_query = provider_query.get("sgis", {})
    for key in ("divId", "key"):
        if key not in query and semas_query.get(key):
            query[key] = semas_query[key]
    for key in ("trdarSeCd", "trdarSeCdNm", "trdarCd", "trdarCdNm"):
        if key not in query and seoul_query.get(key):
            query[key] = seoul_query[key]
    for key, value in _seoul_business_codes(business_type).items():
        if key not in query and value:
            query[key] = value
    if "sgisAdmCd" not in query and sgis_query.get("sgisAdmCd"):
        query["sgisAdmCd"] = sgis_query["sgisAdmCd"]
    return query


def fetch_full_trade_area_data(
    *,
    region: str,
    business_type: str,
    query: Any = None,
) -> dict[str, Any]:
    provider_results = [
        fetch_semas_trade_area_data(
            region=region,
            business_type=business_type,
            query=query,
        ),
        fetch_seoul_trade_area_data(
            region=region,
            business_type=business_type,
            query=query,
        ),
        fetch_seoul_trade_area_trend_data(
            region=region,
            business_type=business_type,
            query=query,
        ),
        fetch_metro_trade_area_data(
            region=region,
            business_type=business_type,
            query=query,
        ),
        fetch_sgis_trade_area_data(
            region=region,
            business_type=business_type,
            query=query,
        ),
    ]
    ok_results = [
        result
        for result in provider_results
        if result["provider_status"]["status"] == "ok" and result.get("trade_area_data")
    ]
    related_statuses = [result["provider_status"] for result in provider_results]
    if not ok_results:
        return _provider_error_for(
            provider_id="full_trade_area_provider",
            status="no_provider_data",
            message="SEMAS, 서울시, SGIS provider에서 사용할 수 있는 상권 데이터를 확보하지 못했습니다.",
            related_statuses=related_statuses,
        )

    full_result = deepcopy(ok_results[0])
    base_period = full_result["trade_area_data"].get("period")
    provider_periods = _provider_periods(ok_results)
    for result in ok_results[1:]:
        _merge_provider_data(
            base=full_result["trade_area_data"],
            addition=result["trade_area_data"],
            provider_id=_joined_provider_ids(ok_results),
            provider_label=_joined_provider_labels(ok_results),
        )
    full_result["competitors"] = _merge_lists(
        result.get("competitors", []) for result in ok_results
    )
    full_result["nearby_facilities"] = _merge_lists(
        result.get("nearby_facilities", []) for result in ok_results
    )
    full_result["footfall"] = _merge_dicts(
        result.get("footfall", {}) for result in ok_results
    )
    if base_period:
        full_result["trade_area_data"]["period"] = base_period
    full_result["trade_area_data"]["provider_periods"] = provider_periods
    full_result["trade_area_data"]["provider_statuses"] = related_statuses
    full_result["provider_status"] = {
        "provider_id": "full_trade_area_provider",
        "status": "ok",
        "message": _full_provider_message(related_statuses),
        "related_statuses": related_statuses,
    }
    meta = full_result["trade_area_data"].setdefault("_meta", {})
    if isinstance(meta, dict):
        meta["provider_id"] = _joined_provider_ids(ok_results)
        meta["provider_label"] = _joined_provider_labels(ok_results)
    return full_result


def fetch_semas_sgis_trade_area_data(
    *,
    region: str,
    business_type: str,
    query: Any = None,
) -> dict[str, Any]:
    semas_result = fetch_semas_trade_area_data(
        region=region,
        business_type=business_type,
        query=query,
    )
    if semas_result["provider_status"]["status"] != "ok":
        return semas_result

    sgis_result = fetch_sgis_trade_area_data(
        region=region,
        business_type=business_type,
        query=query,
    )
    if sgis_result["provider_status"]["status"] == "ok":
        _merge_provider_data(
            base=semas_result["trade_area_data"],
            addition=sgis_result["trade_area_data"],
            provider_id="semas_store_location_api+sgis_national_stats_api",
            provider_label="공공데이터포털 상가업소 API + 통계청 SGIS API",
        )
    semas_result["trade_area_data"]["sgis_enrichment_status"] = sgis_result[
        "provider_status"
    ]
    semas_result["provider_status"].setdefault("related_statuses", []).append(
        sgis_result["provider_status"]
    )
    return semas_result


def fetch_combined_trade_area_data(
    *,
    region: str,
    business_type: str,
    query: Any = None,
) -> dict[str, Any]:
    semas_result = fetch_semas_trade_area_data(
        region=region,
        business_type=business_type,
        query=query,
    )
    if semas_result["provider_status"]["status"] != "ok":
        return semas_result

    seoul_result = fetch_seoul_trade_area_data(
        region=region,
        business_type=business_type,
        query=query,
    )
    if seoul_result["provider_status"]["status"] == "ok":
        _merge_provider_data(
            base=semas_result["trade_area_data"],
            addition=seoul_result["trade_area_data"],
            provider_id="semas_store_location_api+seoul_golmok_trade_area_api",
            provider_label="공공데이터포털 상가업소 API + 서울시 상권분석서비스 API",
        )
    semas_result["trade_area_data"]["seoul_enrichment_status"] = seoul_result[
        "provider_status"
    ]
    semas_result["provider_status"]["related_statuses"] = [
        seoul_result["provider_status"]
    ]
    return semas_result


def fetch_sgis_trade_area_data(
    *,
    region: str,
    business_type: str,
    query: Any = None,
) -> dict[str, Any]:
    consumer_key = _read_env("SGIS_CONSUMER_KEY")
    consumer_secret = _read_env("SGIS_CONSUMER_SECRET")
    if not consumer_key or not consumer_secret:
        return _provider_error_for(
            provider_id=SGIS_PROVIDER_ID,
            status="missing_key",
            message=(
                "SGIS_CONSUMER_KEY와 SGIS_CONSUMER_SECRET 환경변수가 필요합니다. "
                "통계청 SGIS OpenAPI 인증키를 등록하면 전국 인구/가구/사업체 지표를 보강할 수 있습니다."
            ),
        )

    query_dict = query if isinstance(query, dict) else {}
    adm_cd = str(query_dict.get("sgisAdmCd") or _sgis_adm_code(region) or "")
    if not adm_cd:
        return _provider_error_for(
            provider_id=SGIS_PROVIDER_ID,
            status="missing_region_code",
            message=(
                "SGIS 행정구역 코드가 필요합니다. "
                "inputs.trade_area_query.sgisAdmCd에 시군구 5자리 또는 읍면동 8자리 코드를 넣어주세요."
            ),
        )

    try:
        access_token = _fetch_sgis_access_token(
            consumer_key=consumer_key,
            consumer_secret=consumer_secret,
        )
        year = str(query_dict.get("sgisYear") or "2023")
        low_search = str(query_dict.get("sgisLowSearch") or "0")
        fetched = {
            "population": _request_sgis_result(
                path="/stats/population.json",
                access_token=access_token,
                params={"year": year, "adm_cd": adm_cd, "low_search": low_search},
            ),
            "household": _request_sgis_result(
                path="/stats/household.json",
                access_token=access_token,
                params={"year": year, "adm_cd": adm_cd, "low_search": low_search},
            ),
            "company": _request_sgis_result(
                path="/stats/company.json",
                access_token=access_token,
                params={"year": year, "adm_cd": adm_cd, "low_search": low_search},
            ),
        }
    except (HTTPError, URLError, TimeoutError) as exc:
        return _provider_error_for(
            provider_id=SGIS_PROVIDER_ID,
            status="request_failed",
            message=str(exc),
        )
    except json.JSONDecodeError as exc:
        return _provider_error_for(
            provider_id=SGIS_PROVIDER_ID,
            status="invalid_json",
            message=str(exc),
        )

    if not any(fetched.values()):
        return _provider_error_for(
            provider_id=SGIS_PROVIDER_ID,
            status="no_data",
            message="SGIS API에서 조건에 맞는 인구/가구/사업체 지표를 찾지 못했습니다.",
        )

    raw_data = _summarize_sgis_rows(fetched)
    raw_data["period"] = f"{year}-12"
    raw_data["sgis_row_counts"] = {name: len(rows) for name, rows in fetched.items()}
    raw_data["sgis_samples"] = {
        name: rows[:20] for name, rows in fetched.items() if rows
    }
    trade_area_data = normalize_trade_area_data(
        raw_data=raw_data,
        region=region,
        business_type=business_type,
        provider_id=SGIS_PROVIDER_ID,
        provider_label="통계청 SGIS OpenAPI",
        is_real_data=True,
    )
    return {
        "trade_area_data": trade_area_data,
        "competitors": [],
        "footfall": {},
        "nearby_facilities": [],
        "provider_status": {
            "provider_id": SGIS_PROVIDER_ID,
            "status": "ok",
            "message": "통계청 SGIS API 조회를 완료했습니다.",
            "request": {"adm_cd": adm_cd, "year": year, "low_search": low_search},
        },
    }


def fetch_seoul_trade_area_data(
    *,
    region: str,
    business_type: str,
    query: Any = None,
) -> dict[str, Any]:
    api_key = _read_env("SEOUL_OPEN_API_KEY") or _read_env("SEOUL_API_KEY")
    if not api_key:
        return _provider_error_for(
            provider_id=SEOUL_PROVIDER_ID,
            status="missing_key",
            message=(
                "SEOUL_OPEN_API_KEY 환경변수가 없습니다. 서울 열린데이터광장 인증키를 "
                "등록하면 매출/유동/인구 지표를 보강할 수 있습니다."
            ),
        )

    query_dict = query if isinstance(query, dict) else {}
    if not query_dict.get("trdarCd") and not query_dict.get("seoulPathArgs"):
        return _provider_error_for(
            provider_id=SEOUL_PROVIDER_ID,
            status="missing_region_code",
            message=(
                "서울시 상권분석서비스 API는 서울 상권영역 코드(trdarCd)가 있을 때만 "
                "조회합니다. 비서울 지역 또는 상권코드 미확정 입력은 SEMAS/SGIS "
                "provider 결과만 병합합니다."
            ),
        )

    services = query_dict.get("seoul_services")
    service_map = services if isinstance(services, dict) else SEOUL_DEFAULT_SERVICES
    path_args_by_service = {
        name: _seoul_path_args(query_dict, service_name=name) for name in service_map
    }
    try:
        fetched = {}
        for name, service in service_map.items():
            raw_rows = _request_seoul_rows(
                api_key=api_key,
                service=str(service),
                start=int(query_dict.get("seoulStart") or 1),
                end=int(query_dict.get("seoulEnd") or 1000),
                path_args=path_args_by_service[name],
                max_pages=_seoul_max_pages(query_dict),
            )
            fetched[name] = _filter_seoul_rows(raw_rows, query_dict, service_name=name)
    except (HTTPError, URLError, TimeoutError) as exc:
        return _provider_error_for(
            provider_id=SEOUL_PROVIDER_ID,
            status="request_failed",
            message=str(exc),
        )
    except json.JSONDecodeError as exc:
        return _provider_error_for(
            provider_id=SEOUL_PROVIDER_ID,
            status="invalid_json",
            message=str(exc),
        )

    flattened_rows = [row for rows in fetched.values() for row in rows]
    if not flattened_rows:
        return _provider_error_for(
            provider_id=SEOUL_PROVIDER_ID,
            status="no_data",
            message="서울시 상권분석서비스 API에서 조건에 맞는 행을 찾지 못했습니다.",
        )

    raw_data = _summarize_seoul_rows(fetched)
    raw_data["period"] = _extract_seoul_period(flattened_rows)
    raw_data["seoul_row_counts"] = {name: len(rows) for name, rows in fetched.items()}
    raw_data["seoul_samples"] = {
        name: rows[:20] for name, rows in fetched.items() if rows
    }
    trade_area_data = normalize_trade_area_data(
        raw_data=raw_data,
        region=region,
        business_type=business_type,
        provider_id=SEOUL_PROVIDER_ID,
        provider_label="서울 열린데이터광장 우리마을가게 상권분석서비스 API",
        is_real_data=True,
    )
    return {
        "trade_area_data": trade_area_data,
        "competitors": [],
        "footfall": {},
        "nearby_facilities": [],
        "provider_status": {
            "provider_id": SEOUL_PROVIDER_ID,
            "status": "ok",
            "message": "서울시 상권분석서비스 API 조회를 완료했습니다.",
            "request": {
                "services": service_map,
                "path_args": path_args_by_service,
            },
        },
    }


def fetch_semas_trade_area_data(
    *,
    region: str,
    business_type: str,
    query: Any = None,
) -> dict[str, Any]:
    service_key = _read_env("SEMAS_API_KEY")
    if not service_key:
        return _provider_error(
            status="missing_key",
            message=(
                "SEMAS_API_KEY 환경변수가 현재 실행 프로세스에 없습니다. "
                "setx로 등록했다면 터미널/IDE를 새로 열어야 반영될 수 있습니다."
            ),
        )

    query_dict = query if isinstance(query, dict) else {}
    region_code = str(query_dict.get("key") or _region_code(region) or "")
    if not region_code:
        return _provider_error(
            status="missing_region_code",
            message=(
                "공공데이터포털 상가업소 API는 행정구역 코드가 필요합니다. "
                "inputs.trade_area_query.key에 시군구 코드를 넣어주세요."
            ),
        )

    params = _semas_params(
        service_key=service_key,
        business_type=business_type,
        query=query_dict,
        region_code=region_code,
    )
    try:
        page_result = _request_paged_items(
            SEMAS_ENDPOINT, params=params, query=query_dict
        )
        district_result = _request_district_summary(
            service_key=service_key,
            query=query_dict,
            region_code=region_code,
        )
    except (HTTPError, URLError, TimeoutError) as exc:
        return _provider_error(status="request_failed", message=str(exc))
    except json.JSONDecodeError as exc:
        return _provider_error(status="invalid_json", message=str(exc))

    if page_result["status"] != "ok":
        return _provider_error(
            status=page_result["status"],
            message=page_result["message"],
        )

    items = page_result["items"]
    total_count = page_result["total_count"]
    district_total_count = district_result.get("total_count", 0)
    category_share = (
        round(total_count / district_total_count, 4) if district_total_count else 0
    )
    period = _extract_period(items)
    trade_area_data = normalize_trade_area_data(
        raw_data={
            "period": period,
            "store_count": total_count,
            "same_category_store_count": total_count,
            "district_total_store_count": district_total_count,
            "district_category_share": category_share,
            "stores_sample_count": len(items),
            "api_total_count": total_count,
            "api_page_count": params.get("numOfRows"),
            "api_page_no": params.get("pageNo"),
            "api_pages_fetched": page_result["pages_fetched"],
            "competition_warning": _competition_warning_by_count(total_count),
            "competition_index": {
                "same_category_store_count": total_count,
                "district_total_store_count": district_total_count,
                "district_category_share": category_share,
            },
            "category_distribution": _distribution(items, "indsSclsNm"),
            "legal_dong_distribution": _distribution(items, "ldongNm"),
            "commercial_dong_distribution": _distribution(items, "adongNm"),
            "store_samples": items[:100],
        },
        region=region,
        business_type=business_type,
        provider_id=SEMAS_PROVIDER_ID,
        provider_label="공공데이터포털 소상공인시장진흥공단 상가(상권)정보 API",
        is_real_data=True,
    )
    return {
        "trade_area_data": trade_area_data,
        "competitors": [_store_to_competitor(item) for item in items[:50]],
        "footfall": {},
        "nearby_facilities": [],
        "provider_status": {
            "provider_id": SEMAS_PROVIDER_ID,
            "status": "ok",
            "message": "공공데이터포털 상가업소 API 조회를 완료했습니다.",
            "request": {
                "endpoint": SEMAS_ENDPOINT,
                "divId": params.get("divId"),
                "key": params.get("key"),
                "numOfRows": params.get("numOfRows"),
                "pageNo": params.get("pageNo"),
                "maxPages": page_result["pages_fetched"],
                "type": params.get("type"),
            },
        },
    }


def build_prototype_trade_area_data(
    *, region: str, business_type: str
) -> dict[str, Any]:
    profile = _business_profile(business_type)
    period = _recent_period()
    trade_area_data = normalize_trade_area_data(
        raw_data={
            "period": period,
            "monthly_avg_sales": profile["monthly_avg_sales"],
            "district_monthly_avg_sales": profile["district_monthly_avg_sales"],
            "store_count": profile["store_count"],
            "daily_footfall": profile["daily_footfall"],
            "resident_population": profile["resident_population"],
            "worker_population": profile["worker_population"],
            "households": profile["households"],
            "income_level": profile["income_level"],
            "income_distribution": profile["income_distribution"],
            "consumption_level": profile["consumption_level"],
            "consumption_categories": profile["consumption_categories"],
            "household_types": profile["household_types"],
            "worker_categories": profile["worker_categories"],
            "resident_age_groups": profile["resident_age_groups"],
            "opening_trend": profile["opening_trend"],
            "closing_trend": profile["closing_trend"],
            "sales_by_day": profile["sales_by_day"],
            "sales_by_time": profile["sales_by_time"],
            "sales_by_customer": profile["sales_by_customer"],
            "footfall_by_day": profile["footfall_by_day"],
            "footfall_by_customer": profile["footfall_by_customer"],
            "anchor_facilities": profile["anchor_facilities"],
            "transport_facilities": profile["transport_facilities"],
            "rent_market": profile["rent_market"],
            "income_consumption": profile["income_consumption"],
            "competition_warning": profile["competition_warning"],
            "competition_index": profile["competition_index"],
        },
        region=region,
        business_type=business_type,
        provider_id=PROTOTYPE_PROVIDER_ID,
        provider_label="프로토타입 샘플 데이터 provider",
        is_real_data=False,
    )
    return {
        "trade_area_data": trade_area_data,
        "competitors": profile["competitors"],
        "footfall": profile["footfall"],
        "nearby_facilities": profile["nearby_facilities"],
        "provider_status": {
            "provider_id": PROTOTYPE_PROVIDER_ID,
            "status": "ok",
            "message": (
                "실제 소상공인365/API 조회가 아니라 프로토타입 검증용 "
                "결정론 샘플 데이터입니다."
            ),
        },
    }


def normalize_trade_area_data(
    *,
    raw_data: dict[str, Any],
    region: str,
    business_type: str,
    provider_id: str,
    provider_label: str,
    is_real_data: bool,
) -> dict[str, Any]:
    normalized = deepcopy(raw_data)
    normalized.setdefault("period", _recent_period())
    normalized["_meta"] = {
        "region": region,
        "business_type": business_type,
        "provider_id": provider_id,
        "provider_label": provider_label,
        "is_real_data": is_real_data,
        "normalized_at": date.today().isoformat(),
        "contract_version": "trade_area_data.v1",
    }
    return normalized


def _read_env(name: str) -> str:
    return (
        os.environ.get(name)
        or os.environ.get(name.lower())
        or os.environ.get(name.upper())
        or _read_dotenv_value(name)
        or _read_dotenv_value(name.lower())
        or _read_dotenv_value(name.upper())
        or ""
    )


def _read_dotenv_value(name: str) -> str:
    return _dotenv_values().get(name, "")


def _dotenv_values() -> dict[str, str]:
    global _ENV_FILE_CACHE
    if _ENV_FILE_CACHE is not None:
        return _ENV_FILE_CACHE

    env_path = _find_dotenv_path()
    if env_path is None:
        _ENV_FILE_CACHE = {}
        return _ENV_FILE_CACHE

    values: dict[str, str] = {}
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line.removeprefix("export ").strip()
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            values[key] = value
    _ENV_FILE_CACHE = values
    return values


def _find_dotenv_path() -> Path | None:
    cwd_env = Path.cwd() / ".env"
    if cwd_env.exists():
        return cwd_env
    for parent in Path(__file__).resolve().parents:
        candidate = parent / ".env"
        if candidate.exists():
            return candidate
    return None


def _provider_error(*, status: str, message: str) -> dict[str, Any]:
    return _provider_error_for(
        provider_id=SEMAS_PROVIDER_ID, status=status, message=message
    )


def _provider_error_for(
    *,
    provider_id: str,
    status: str,
    message: str,
    related_statuses: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    provider_status: dict[str, Any] = {
        "provider_id": provider_id,
        "status": status,
        "message": message,
    }
    if related_statuses:
        provider_status["related_statuses"] = related_statuses
    return {
        "trade_area_data": {},
        "competitors": [],
        "footfall": {},
        "nearby_facilities": [],
        "provider_status": provider_status,
    }


def _semas_params(
    *,
    service_key: str,
    business_type: str,
    query: dict[str, Any],
    region_code: str,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "serviceKey": service_key,
        "divId": query.get("divId") or "signguCd",
        "key": region_code,
        "numOfRows": int(query.get("numOfRows") or 100),
        "pageNo": int(query.get("pageNo") or 1),
        "type": "json",
    }
    params.update(_business_codes(business_type))
    for field in ("indsLclsCd", "indsMclsCd", "indsSclsCd"):
        if query.get(field):
            params[field] = query[field]
    return params


def _request_json(endpoint: str, *, params: dict[str, Any]) -> dict[str, Any]:
    safe_params = {
        key: value for key, value in params.items() if value not in ("", None)
    }
    query_string = urlencode(safe_params, doseq=False, safe="/%")
    with urlopen(f"{endpoint}?{query_string}", timeout=10) as response:
        payload = response.read().decode("utf-8")
    loaded = json.loads(payload)
    return loaded if isinstance(loaded, dict) else {}


def _request_seoul_rows(
    *,
    api_key: str,
    service: str,
    start: int,
    end: int,
    path_args: list[str],
    max_pages: int = 1,
) -> list[dict[str, Any]]:
    page_size = max(1, end - start + 1)
    all_rows: list[dict[str, Any]] = []
    for page in range(max(1, max_pages)):
        page_start = start + (page * page_size)
        page_end = page_start + page_size - 1
        parts = [
            SEOUL_ENDPOINT,
            api_key,
            "json",
            service,
            str(page_start),
            str(page_end),
            *path_args,
        ]
        url = "/".join(part.strip("/") for part in parts if part != "")
        with urlopen(url, timeout=10) as response:
            payload = response.read().decode("utf-8")
        loaded = json.loads(payload)
        if not isinstance(loaded, dict):
            break
        service_payload = loaded.get(service)
        if not isinstance(service_payload, dict):
            break
        page_rows = _normalize_items(service_payload.get("row"))
        if not page_rows:
            break
        all_rows.extend(page_rows)
        total_count = int(service_payload.get("list_total_count") or len(all_rows))
        if page_end >= total_count or len(page_rows) < page_size:
            break
    return all_rows


def _fetch_sgis_access_token(*, consumer_key: str, consumer_secret: str) -> str:
    payload = _request_json(
        SGIS_AUTH_ENDPOINT,
        params={"consumer_key": consumer_key, "consumer_secret": consumer_secret},
    )
    raw_result = payload.get("result")
    result = raw_result if isinstance(raw_result, dict) else {}
    token = str(result.get("accessToken") or "")
    if not token:
        message = str(payload.get("errMsg") or "SGIS accessToken 발급 실패")
        raise URLError(message)
    return token


def _request_sgis_result(
    *, path: str, access_token: str, params: dict[str, Any]
) -> list[dict[str, Any]]:
    payload = _request_json(
        f"{SGIS_ENDPOINT}{path}",
        params={"accessToken": access_token, **params},
    )
    err_cd = str(payload.get("errCd") or "")
    if err_cd not in ("", "0"):
        return []
    result = payload.get("result")
    if isinstance(result, list):
        return [row for row in result if isinstance(row, dict)]
    if isinstance(result, dict):
        return [result]
    return []


def _seoul_path_args(
    query: dict[str, Any], *, service_name: str = "sales"
) -> list[str]:
    args = query.get("seoulPathArgs")
    if isinstance(args, list):
        return [str(arg) for arg in args if str(arg)]
    if isinstance(args, dict):
        service_args = args.get(service_name)
        if isinstance(service_args, list):
            return [str(arg) for arg in service_args if str(arg)]

    fields = SEOUL_SERVICE_FILTER_FIELDS.get(
        service_name, SEOUL_SERVICE_FILTER_FIELDS["sales"]
    )
    resolved = [_query_value(query, field) for field in fields]
    return [str(value) for value in resolved if value not in ("", None)]


def _query_value(query: dict[str, Any], field: str) -> Any:
    if field == "stdrYyquCd":
        explicit = _first_query_value(query, SEOUL_QUERY_ALIASES[field])
        if explicit not in ("", None):
            return explicit
        year = _query_value(query, "stdrYyCd")
        quarter = _query_value(query, "stdrQuCd")
        if year not in ("", None) and quarter not in ("", None):
            return f"{year}{quarter}"
        return None
    return _first_query_value(query, SEOUL_QUERY_ALIASES.get(field, (field,)))


def _first_query_value(query: dict[str, Any], aliases: tuple[str, ...]) -> Any:
    for alias in aliases:
        value = query.get(alias)
        if value not in ("", None):
            return value
    return None


def _filter_seoul_rows(
    rows: list[dict[str, Any]], query: dict[str, Any], *, service_name: str
) -> list[dict[str, Any]]:
    filters = {
        "STDR_YYQU_CD": _query_value(query, "stdrYyquCd"),
        "TRDAR_SE_CD": _query_value(query, "trdarSeCd"),
        "TRDAR_CD": _query_value(query, "trdarCd"),
    }
    if service_name in {"sales", "store"}:
        filters["SVC_INDUTY_CD"] = _query_value(query, "svcIndutyCd")
    active_filters = {
        key: str(value) for key, value in filters.items() if value not in ("", None)
    }
    if not active_filters:
        return rows
    return [
        row
        for row in rows
        if all(
            str(row.get(key) or "") == value for key, value in active_filters.items()
        )
    ]


def _seoul_max_pages(query: dict[str, Any]) -> int:
    explicit = query.get("seoulMaxPages")
    if explicit in ("", None):
        explicit = query.get("maxPages")
    if explicit not in ("", None):
        return max(1, min(int(str(explicit)), 50))
    if query.get("trdarCd") or query.get("seoulTrdarCd"):
        return 30
    return 1


def _summarize_seoul_rows(fetched: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    sales_rows = fetched.get("sales", [])
    footfall_rows = fetched.get("footfall", [])
    resident_rows = fetched.get("resident", [])
    worker_rows = fetched.get("worker", [])
    store_rows = fetched.get("store", [])
    day_sales = _extract_named_numeric_metrics(
        sales_rows,
        {
            "월": ["MON_SELNG_AMT", "월요일_매출_금액"],
            "화": ["TUES_SELNG_AMT", "화요일_매출_금액"],
            "수": ["WED_SELNG_AMT", "수요일_매출_금액"],
            "목": ["THUR_SELNG_AMT", "목요일_매출_금액"],
            "금": ["FRI_SELNG_AMT", "금요일_매출_금액"],
            "토": ["SAT_SELNG_AMT", "토요일_매출_금액"],
            "일": ["SUN_SELNG_AMT", "일요일_매출_금액"],
        },
    )
    time_sales = _extract_named_numeric_metrics(
        sales_rows,
        {
            "00-06시": ["TMZON_00_06_SELNG_AMT", "시간대_00_06_매출_금액"],
            "06-11시": ["TMZON_06_11_SELNG_AMT", "시간대_06_11_매출_금액"],
            "11-14시": ["TMZON_11_14_SELNG_AMT", "시간대_11_14_매출_금액"],
            "14-17시": ["TMZON_14_17_SELNG_AMT", "시간대_14_17_매출_금액"],
            "17-21시": ["TMZON_17_21_SELNG_AMT", "시간대_17_21_매출_금액"],
            "21-24시": ["TMZON_21_24_SELNG_AMT", "시간대_21_24_매출_금액"],
        },
    )
    customer_sales = _extract_named_numeric_metrics(
        sales_rows,
        {
            "남성": ["ML_SELNG_AMT", "남성_매출_금액"],
            "여성": ["FML_SELNG_AMT", "여성_매출_금액"],
            "10대": ["AGRDE_10_SELNG_AMT", "연령대_10_매출_금액"],
            "20대": ["AGRDE_20_SELNG_AMT", "연령대_20_매출_금액"],
            "30대": ["AGRDE_30_SELNG_AMT", "연령대_30_매출_금액"],
            "40대": ["AGRDE_40_SELNG_AMT", "연령대_40_매출_금액"],
            "50대": ["AGRDE_50_SELNG_AMT", "연령대_50_매출_금액"],
            "60대 이상": ["AGRDE_60_ABOVE_SELNG_AMT", "연령대_60_이상_매출_금액"],
        },
    )
    day_footfall = _extract_named_numeric_metrics(
        footfall_rows,
        {
            "월": ["MON_FLPOP_CO", "월요일_유동인구_수"],
            "화": ["TUES_FLPOP_CO", "화요일_유동인구_수"],
            "수": ["WED_FLPOP_CO", "수요일_유동인구_수"],
            "목": ["THUR_FLPOP_CO", "목요일_유동인구_수"],
            "금": ["FRI_FLPOP_CO", "금요일_유동인구_수"],
            "토": ["SAT_FLPOP_CO", "토요일_유동인구_수"],
            "일": ["SUN_FLPOP_CO", "일요일_유동인구_수"],
        },
    )
    time_footfall = _extract_named_numeric_metrics(
        footfall_rows,
        {
            "00-06시": ["TMZON_00_06_FLPOP_CO", "시간대_00_06_유동인구_수"],
            "06-11시": ["TMZON_06_11_FLPOP_CO", "시간대_06_11_유동인구_수"],
            "11-14시": ["TMZON_11_14_FLPOP_CO", "시간대_11_14_유동인구_수"],
            "14-17시": ["TMZON_14_17_FLPOP_CO", "시간대_14_17_유동인구_수"],
            "17-21시": ["TMZON_17_21_FLPOP_CO", "시간대_17_21_유동인구_수"],
            "21-24시": ["TMZON_21_24_FLPOP_CO", "시간대_21_24_유동인구_수"],
        },
    )
    customer_footfall = _extract_named_numeric_metrics(
        footfall_rows,
        {
            "남성": ["ML_FLPOP_CO", "남성_유동인구_수"],
            "여성": ["FML_FLPOP_CO", "여성_유동인구_수"],
            "10대": ["AGRDE_10_FLPOP_CO", "연령대_10_유동인구_수"],
            "20대": ["AGRDE_20_FLPOP_CO", "연령대_20_유동인구_수"],
            "30대": ["AGRDE_30_FLPOP_CO", "연령대_30_유동인구_수"],
            "40대": ["AGRDE_40_FLPOP_CO", "연령대_40_유동인구_수"],
            "50대": ["AGRDE_50_FLPOP_CO", "연령대_50_유동인구_수"],
            "60대 이상": ["AGRDE_60_ABOVE_FLPOP_CO", "연령대_60_이상_유동인구_수"],
        },
    )
    store_count = _average_from_rows(
        store_rows,
        [
            "SIMILR_INDUTY_STOR_CO",
            "STOR_CO",
            "TOT_STOR_CO",
            "유사_업종_점포_수",
            "유사업종_점포_수",
            "점포_수",
        ],
    )
    summary = {
        "monthly_avg_sales": _average_from_rows(
            sales_rows,
            [
                "THSMON_SELNG_AMT",
                "월_매출_금액",
                "당월_매출_금액",
                "분기당_매출_금액",
            ],
        ),
        "monthly_avg_transactions": _average_from_rows(
            sales_rows,
            [
                "THSMON_SELNG_CO",
                "월_매출_건수",
                "당월_매출_건수",
                "분기당_매출_건수",
            ],
        ),
        "weekday_weekend_sales_ratio": _weekday_weekend_sales_ratio(sales_rows),
        "day_of_week_sales": day_sales,
        "time_band_sales": time_sales,
        "gender_age_sales": customer_sales,
        "sales_by_day": _extract_named_metrics(
            sales_rows,
            {
                "월": "MON_SELNG_AMT",
                "화": "TUES_SELNG_AMT",
                "수": "WED_SELNG_AMT",
                "목": "THUR_SELNG_AMT",
                "금": "FRI_SELNG_AMT",
                "토": "SAT_SELNG_AMT",
                "일": "SUN_SELNG_AMT",
                "평일": "MDWK_SELNG_AMT",
                "주말": "WKEND_SELNG_AMT",
            },
            suffix="원",
        ),
        "sales_by_time": _extract_named_metrics(
            sales_rows,
            {
                "00-06시": "TMZON_00_06_SELNG_AMT",
                "06-11시": "TMZON_06_11_SELNG_AMT",
                "11-14시": "TMZON_11_14_SELNG_AMT",
                "14-17시": "TMZON_14_17_SELNG_AMT",
                "17-21시": "TMZON_17_21_SELNG_AMT",
                "21-24시": "TMZON_21_24_SELNG_AMT",
            },
            suffix="원",
        ),
        "sales_by_customer": _extract_named_metrics(
            sales_rows,
            {
                "남성": "ML_SELNG_AMT",
                "여성": "FML_SELNG_AMT",
                "10대": "AGRDE_10_SELNG_AMT",
                "20대": "AGRDE_20_SELNG_AMT",
                "30대": "AGRDE_30_SELNG_AMT",
                "40대": "AGRDE_40_SELNG_AMT",
                "50대": "AGRDE_50_SELNG_AMT",
                "60대 이상": "AGRDE_60_ABOVE_SELNG_AMT",
            },
            suffix="원",
        ),
        "daily_footfall": _average_from_rows(
            footfall_rows,
            ["TOT_FLPOP_CO", "총_유동인구_수", "총유동인구수"],
        ),
        "day_of_week_footfall": day_footfall,
        "time_band_footfall": time_footfall,
        "gender_age_footfall": customer_footfall,
        "footfall_by_time": _extract_named_metrics(
            footfall_rows,
            {
                "00-06시": "TMZON_00_06_FLPOP_CO",
                "06-11시": "TMZON_06_11_FLPOP_CO",
                "11-14시": "TMZON_11_14_FLPOP_CO",
                "14-17시": "TMZON_14_17_FLPOP_CO",
                "17-21시": "TMZON_17_21_FLPOP_CO",
                "21-24시": "TMZON_21_24_FLPOP_CO",
            },
            suffix="명",
        ),
        "footfall_by_day": _extract_named_metrics(
            footfall_rows,
            {
                "월": "MON_FLPOP_CO",
                "화": "TUES_FLPOP_CO",
                "수": "WED_FLPOP_CO",
                "목": "THUR_FLPOP_CO",
                "금": "FRI_FLPOP_CO",
                "토": "SAT_FLPOP_CO",
                "일": "SUN_FLPOP_CO",
            },
            suffix="명",
        ),
        "footfall_by_customer": _extract_named_metrics(
            footfall_rows,
            {
                "남성": "ML_FLPOP_CO",
                "여성": "FML_FLPOP_CO",
                "10대": "AGRDE_10_FLPOP_CO",
                "20대": "AGRDE_20_FLPOP_CO",
                "30대": "AGRDE_30_FLPOP_CO",
                "40대": "AGRDE_40_FLPOP_CO",
                "50대": "AGRDE_50_FLPOP_CO",
                "60대 이상": "AGRDE_60_ABOVE_FLPOP_CO",
            },
            suffix="명",
        ),
        "resident_population": _average_from_rows(
            resident_rows,
            ["TOT_REPOP_CO", "총_상주인구_수", "총상주인구수"],
        ),
        "households": _average_from_rows(
            resident_rows,
            ["TOT_HSHLD_CO", "총_가구_수", "총가구수"],
        ),
        "worker_population": _average_from_rows(
            worker_rows,
            ["TOT_WRC_POPLTN_CO", "총_직장_인구_수", "총직장인구수"],
        ),
        "opening_trend": _store_metric(store_rows, ["OPBIZ_RT", "개업_율"]),
        "closing_trend": _store_metric(store_rows, ["CLSBIZ_RT", "폐업_률"]),
    }
    if store_count:
        summary["store_count"] = store_count
        summary["same_category_store_count"] = store_count
    return summary


def _summarize_sgis_rows(fetched: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    population_rows = fetched.get("population", [])
    household_rows = fetched.get("household", [])
    company_rows = fetched.get("company", [])
    resident_population = _sum_from_rows(
        population_rows,
        ["population", "tot_ppltn", "ppltn_cnt"],
    )
    households = _sum_from_rows(
        household_rows,
        ["household_cnt", "family_cnt", "tot_family", "households"],
    )
    company_count = _sum_from_rows(company_rows, ["corp_cnt", "corp_count"])
    worker_count = _sum_from_rows(company_rows, ["tot_worker", "worker_cnt"])
    return {
        "resident_population": resident_population,
        "households": households,
        "business_establishment_count": company_count,
        "worker_population": worker_count,
        "worker_categories": _top_row_values(company_rows, "adm_nm", "tot_worker"),
        "company_distribution": _top_row_values(company_rows, "adm_nm", "corp_cnt"),
    }


def _sum_from_rows(rows: list[dict[str, Any]], keys: list[str]) -> float:
    total = 0.0
    for row in rows:
        for key in keys:
            if key in row:
                total += _number(row.get(key))
                break
    return total


def _top_row_values(
    rows: list[dict[str, Any]], label_key: str, value_key: str, *, limit: int = 8
) -> dict[str, str]:
    pairs = []
    for row in rows:
        label = str(row.get(label_key) or row.get("adm_cd") or "미분류")
        value = _number(row.get(value_key))
        if value:
            pairs.append((label, value))
    pairs.sort(key=lambda item: item[1], reverse=True)
    return {label: f"{value:,.0f}" for label, value in pairs[:limit]}


def _average_from_rows(rows: list[dict[str, Any]], keys: list[str]) -> float:
    values = []
    for row in rows:
        for key in keys:
            if key in row:
                value = _number(row.get(key))
                if value:
                    values.append(value)
                break
    if not values:
        return 0.0
    return sum(values) / len(values)


def _extract_prefixed_metrics(
    rows: list[dict[str, Any]], patterns: list[str], *, limit: int = 8
) -> dict[str, str]:
    metrics: dict[str, str] = {}
    for row in rows[:1]:
        for key, value in row.items():
            text_key = str(key)
            if any(pattern in text_key for pattern in patterns):
                number = _number(value)
                if number:
                    metrics[text_key] = f"{number:,.0f}"
            if len(metrics) >= limit:
                break
    return metrics


def _extract_named_metrics(
    rows: list[dict[str, Any]], mapping: dict[str, str], *, suffix: str = ""
) -> dict[str, str]:
    if not rows:
        return {}
    row = rows[0]
    metrics = {}
    for label, source_key in mapping.items():
        value = _number(row.get(source_key))
        if value:
            metrics[label] = f"{value:,.0f}{suffix}"
    return metrics


def _extract_named_numeric_metrics(
    rows: list[dict[str, Any]], mapping: dict[str, list[str]]
) -> dict[str, float]:
    if not rows:
        return {}
    row = rows[0]
    metrics = {}
    for label, source_keys in mapping.items():
        for source_key in source_keys:
            value = _number(row.get(source_key))
            if value:
                metrics[label] = value
                break
    return metrics


def _weekday_weekend_sales_ratio(rows: list[dict[str, Any]]) -> dict[str, float]:
    raw_values = _extract_named_numeric_metrics(
        rows,
        {
            "주중": ["MDWK_SELNG_AMT", "주중_매출_금액"],
            "주말": ["WKEND_SELNG_AMT", "주말_매출_금액"],
        },
    )
    total = sum(raw_values.values())
    if not total:
        return {}
    return {
        label: round((value / total) * 100, 1)
        for label, value in raw_values.items()
        if value
    }


def _store_metric(rows: list[dict[str, Any]], keys: list[str]) -> str:
    value = _average_from_rows(rows, keys)
    return f"{value:.1f}" if value else ""


def _number(value: Any) -> float:
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        normalized = value.replace(",", "").strip()
        try:
            return float(normalized)
        except ValueError:
            return 0.0
    return 0.0


def _extract_seoul_period(rows: list[dict[str, Any]]) -> str:
    for row in rows:
        year_quarter = row.get("STDR_YYQU_CD") or row.get("기준_년분기_코드")
        if isinstance(year_quarter, str) and len(year_quarter) >= 5:
            year = int(year_quarter[:4])
            quarter = int(year_quarter[4])
            return f"{year:04d}-{quarter * 3:02d}"
        year_value = row.get("STDR_YY_CD") or row.get("기준_년_코드")
        quarter_value = row.get("STDR_QU_CD") or row.get("기준_분기_코드")
        if year_value and quarter_value:
            month = int(str(quarter_value)) * 3
            return f"{int(str(year_value)):04d}-{month:02d}"
        if year_value:
            return f"{int(str(year_value)):04d}-12"
    return _recent_period()


def _request_paged_items(
    endpoint: str, *, params: dict[str, Any], query: dict[str, Any]
) -> dict[str, Any]:
    max_pages = max(1, min(int(query.get("maxPages") or 3), 10))
    base_page = int(params.get("pageNo") or 1)
    all_items: list[dict[str, Any]] = []
    total_count = 0
    pages_fetched = 0
    for page_offset in range(max_pages):
        page_params = dict(params)
        page_params["pageNo"] = base_page + page_offset
        raw_payload = _request_json(endpoint, params=page_params)
        result_code = str(raw_payload.get("header", {}).get("resultCode") or "")
        if result_code and result_code != "00":
            if all_items:
                break
            return {
                "status": "api_error",
                "message": str(
                    raw_payload.get("header", {}).get("resultMsg") or result_code
                ),
                "items": [],
                "total_count": 0,
                "pages_fetched": pages_fetched,
            }
        raw_body = raw_payload.get("body")
        body = raw_body if isinstance(raw_body, dict) else {}
        page_items = _normalize_items(body.get("items"))
        total_count = int(body.get("totalCount") or total_count or len(page_items))
        if not page_items:
            break
        all_items.extend(page_items)
        pages_fetched += 1
        if len(all_items) >= total_count:
            break
    return {
        "status": "ok",
        "message": "",
        "items": all_items,
        "total_count": total_count or len(all_items),
        "pages_fetched": pages_fetched,
    }


def _request_district_summary(
    *, service_key: str, query: dict[str, Any], region_code: str
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "serviceKey": service_key,
        "divId": query.get("divId") or "signguCd",
        "key": region_code,
        "numOfRows": 1,
        "pageNo": 1,
        "type": "json",
    }
    raw_payload = _request_json(SEMAS_ENDPOINT, params=params)
    result_code = str(raw_payload.get("header", {}).get("resultCode") or "")
    if result_code and result_code != "00":
        return {"total_count": 0}
    raw_body = raw_payload.get("body")
    body = raw_body if isinstance(raw_body, dict) else {}
    return {"total_count": int(body.get("totalCount") or 0)}


def _normalize_items(raw_items: Any) -> list[dict[str, Any]]:
    if isinstance(raw_items, list):
        return [item for item in raw_items if isinstance(item, dict)]
    if isinstance(raw_items, dict):
        item = raw_items.get("item")
        if isinstance(item, list):
            return [entry for entry in item if isinstance(entry, dict)]
        if isinstance(item, dict):
            return [item]
        return [raw_items]
    return []


def _distribution(
    items: list[dict[str, Any]], field: str, *, limit: int = 10
) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        value = str(item.get(field) or "미분류")
        counts[value] = counts.get(value, 0) + 1
    return dict(
        sorted(counts.items(), key=lambda entry: entry[1], reverse=True)[:limit]
    )


def _store_to_competitor(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item.get("bizesId") or "",
        "name": item.get("bizesNm") or "상호 미입력",
        "category": item.get("indsSclsNm") or item.get("indsMclsNm") or "",
        "address": item.get("rdnmAdr") or item.get("lnoAdr") or "",
        "lon": item.get("lon") or "",
        "lat": item.get("lat") or "",
    }


def _extract_period(items: list[dict[str, Any]]) -> str:
    for item in items:
        value = item.get("stdrDt")
        if isinstance(value, str) and len(value) >= 7:
            return value[:7]
    return _recent_period()


def _region_code(region: str) -> str:
    return normalize_trade_area_region(region)["sigungu_code"]


def _sgis_adm_code(region: str) -> str:
    return normalize_trade_area_region(region)["sgis_adm_cd"]


def _merge_provider_data(
    *,
    base: dict[str, Any],
    addition: dict[str, Any],
    provider_id: str,
    provider_label: str,
) -> None:
    base.update(
        {
            key: value
            for key, value in addition.items()
            if key != "_meta" and value not in ("", None, [], {})
        }
    )
    meta = base.setdefault("_meta", {})
    if isinstance(meta, dict):
        meta["provider_id"] = provider_id
        meta["provider_label"] = provider_label


def _joined_provider_ids(results: list[dict[str, Any]]) -> str:
    provider_ids = [
        str(result["provider_status"].get("provider_id") or "")
        for result in results
        if result["provider_status"].get("provider_id")
    ]
    return "+".join(provider_ids)


def _joined_provider_labels(results: list[dict[str, Any]]) -> str:
    labels = []
    for result in results:
        meta = result.get("trade_area_data", {}).get("_meta", {})
        if isinstance(meta, dict) and meta.get("provider_label"):
            labels.append(str(meta["provider_label"]))
    return " + ".join(labels)


def _provider_periods(results: list[dict[str, Any]]) -> dict[str, Any]:
    periods = {}
    for result in results:
        provider_id = str(result["provider_status"].get("provider_id") or "")
        period = result.get("trade_area_data", {}).get("period")
        if provider_id and period:
            periods[provider_id] = period
    return periods


def _merge_lists(values: Any) -> list[Any]:
    merged = []
    for value in values:
        if isinstance(value, list):
            merged.extend(value)
    return merged


def _merge_dicts(values: Any) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for value in values:
        if isinstance(value, dict):
            merged.update(value)
    return merged


def _full_provider_message(statuses: list[dict[str, Any]]) -> str:
    ok_count = sum(1 for status in statuses if status.get("status") == "ok")
    if ok_count == len(statuses):
        return "SEMAS, 서울시, SGIS API 병합 조회를 완료했습니다."
    failed = [
        str(status.get("provider_id") or "unknown")
        for status in statuses
        if status.get("status") != "ok"
    ]
    return (
        f"{ok_count}/{len(statuses)}개 상권 provider 조회에 성공했습니다. "
        f"실패/미확보 provider: {', '.join(failed)}."
    )


def _business_codes(business_type: str) -> dict[str, str]:
    key = business_type.lower()
    for pattern, codes in BUSINESS_TYPE_CODES.items():
        if pattern in key or pattern in business_type:
            return codes
    return {}


def _seoul_business_codes(business_type: str) -> dict[str, str]:
    key = business_type.lower()
    for pattern, codes in SEOUL_BUSINESS_TYPE_CODES.items():
        if pattern in key or pattern in business_type:
            return codes
    return {}


def _competition_warning_by_count(store_count: int) -> str:
    if store_count >= 80:
        return "위험"
    if store_count >= 30:
        return "주의"
    return "안전"


def _recent_period() -> str:
    today = date.today()
    month = today.month - 1
    year = today.year
    if month == 0:
        year -= 1
        month = 12
    return f"{year:04d}-{month:02d}"


def _business_profile(business_type: str) -> dict[str, Any]:
    key = business_type.lower()
    if "academy" in key or "학원" in key:
        return _academy_profile()
    if "beauty" in key or "미용" in key or "뷰티" in key:
        return _beauty_profile()
    return _cafe_profile()


def _cafe_profile() -> dict[str, Any]:
    return {
        "monthly_avg_sales": 66100000,
        "district_monthly_avg_sales": 222330000,
        "store_count": 37,
        "daily_footfall": 18900,
        "resident_population": 11200,
        "worker_population": 8400,
        "households": 6500,
        "income_level": "중상",
        "income_distribution": {"mid_high": "42%"},
        "consumption_level": "상",
        "consumption_categories": {"cafe": "높음", "dessert": "중상"},
        "household_types": {"single": "높음", "two_person": "중"},
        "worker_categories": {"office": "높음", "service": "중"},
        "resident_age_groups": {"twenties": "높음", "thirties": "중상"},
        "opening_trend": "최근 6개월 완만한 증가",
        "closing_trend": "최근 6개월 보합",
        "sales_by_day": {"weekday": "58%", "weekend": "42%"},
        "sales_by_time": {"lunch": "31%", "evening": "44%"},
        "sales_by_customer": {"female_20_30": "높음"},
        "footfall_by_day": {"weekday": "중상", "weekend": "상"},
        "footfall_by_customer": {"twenties": "높음", "thirties": "중상"},
        "anchor_facilities": ["지하철역", "공원", "상업시설"],
        "transport_facilities": ["지하철", "버스정류장"],
        "rent_market": {"first_floor": "높음"},
        "income_consumption": {"consumption": "상"},
        "competition_warning": "주의",
        "competition_index": {"same_category_density": "중상"},
        "competitors": [{"name": "A카페"}, {"name": "B카페"}, {"name": "C카페"}],
        "footfall": {"weekday_evening": 1200, "weekend_afternoon": 1800},
        "nearby_facilities": [{"type": "subway"}, {"type": "office"}],
    }


def _academy_profile() -> dict[str, Any]:
    profile = _cafe_profile()
    profile.update(
        {
            "monthly_avg_sales": 48000000,
            "district_monthly_avg_sales": 96000000,
            "store_count": 18,
            "daily_footfall": 9700,
            "resident_population": 16800,
            "worker_population": 5200,
            "households": 7100,
            "consumption_categories": {"education": "높음"},
            "resident_age_groups": {"children": "중상", "forties": "높음"},
            "sales_by_time": {"afternoon": "36%", "evening": "49%"},
            "sales_by_customer": {"parents_30_40": "높음"},
            "anchor_facilities": ["초등학교", "아파트단지", "도서관"],
            "competition_warning": "주의",
            "competitors": [{"name": "A학원"}, {"name": "B학원"}],
            "nearby_facilities": [{"type": "school"}, {"type": "apartment"}],
        }
    )
    return profile


def _beauty_profile() -> dict[str, Any]:
    profile = _cafe_profile()
    profile.update(
        {
            "monthly_avg_sales": 39000000,
            "district_monthly_avg_sales": 74000000,
            "store_count": 24,
            "daily_footfall": 13200,
            "worker_population": 7600,
            "consumption_categories": {"beauty": "중상", "personal_care": "높음"},
            "sales_by_time": {"afternoon": "34%", "evening": "38%"},
            "sales_by_customer": {"female_20_40": "높음"},
            "anchor_facilities": ["오피스", "주거단지", "환승정류장"],
            "competition_warning": "주의",
            "competitors": [{"name": "A뷰티"}, {"name": "B헤어"}, {"name": "C네일"}],
        }
    )
    return profile
