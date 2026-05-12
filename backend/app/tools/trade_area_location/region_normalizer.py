from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, TypedDict, cast

from app.tools.trade_area_location.geocoder import resolve_region_with_sgis_geocode


MatchLevel = Literal["sigungu", "dong", "unknown"]


class SeoulTradeAreaCandidate(TypedDict):
    trdar_se_cd: str
    trdar_se_name: str
    trdar_cd: str
    trdar_name: str
    priority: int
    source: str


class RegionNormalizationResult(TypedDict):
    raw_region: str
    normalized_region: str
    sido: str
    sigungu: str
    sigungu_code: str
    admin_dong: str
    admin_dong_code: str
    legal_dong: str
    legal_dong_code: str
    sgis_adm_cd: str
    seoul_trdar_se_cd: str
    seoul_trdar_se_name: str
    seoul_trdar_cd: str
    seoul_trdar_name: str
    seoul_trdar_candidates: list[SeoulTradeAreaCandidate]
    lat: float | None
    lon: float | None
    confidence: float
    provider_query: dict[str, dict[str, Any]]
    missing: list[str]
    match_level: MatchLevel
    source: str


class RegionHint(TypedDict, total=False):
    canonical: str
    sido: str
    sigungu: str
    sigungu_code: str
    admin_dong: str
    admin_dong_code: str
    legal_dong: str
    legal_dong_code: str
    sgis_adm_cd: str
    seoul_trdar_se_cd: str
    seoul_trdar_se_name: str
    seoul_trdar_cd: str
    seoul_trdar_name: str
    seoul_trdar_candidates: list[SeoulTradeAreaCandidate]
    lat: float
    lon: float
    aliases: list[str]
    match_level: MatchLevel
    confidence: float
    source: str


class SeoulTradeAreaHint(TypedDict):
    canonical: str
    aliases: list[str]
    sigungu_code: str
    admin_dong_code: str
    seoul_trdar_se_cd: str
    seoul_trdar_se_name: str
    seoul_trdar_cd: str
    seoul_trdar_name: str
    priority: int
    source: str


REGION_CODE_TABLE = (
    Path(__file__).resolve().parent / "data" / ("trade_area_region_codes.csv")
)
SEMAS_REGION_CODE_GENERATED_TABLE = (
    Path(__file__).resolve().parent / "data" / ("semas_region_codes.generated.csv")
)
SGIS_ADMIN_CODE_GENERATED_TABLE = (
    Path(__file__).resolve().parent / "data" / ("sgis_admin_codes.generated.csv")
)
REGION_CODE_TABLES = (
    REGION_CODE_TABLE,
    SEMAS_REGION_CODE_GENERATED_TABLE,
    SGIS_ADMIN_CODE_GENERATED_TABLE,
)
SEOUL_TRADE_AREA_TABLE = (
    Path(__file__).resolve().parent / "data" / ("seoul_trade_area_codes.csv")
)
SEOUL_TRADE_AREA_GENERATED_TABLE = (
    Path(__file__).resolve().parent / "data" / ("seoul_trade_area_codes.generated.csv")
)
SEOUL_TRADE_AREA_TABLES = (
    SEOUL_TRADE_AREA_GENERATED_TABLE,
    SEOUL_TRADE_AREA_TABLE,
)
REGION_HINTS: dict[str, RegionHint] = {
    "서울 마포구": {
        "sido": "서울특별시",
        "sigungu": "마포구",
        "sigungu_code": "11440",
        "sgis_adm_cd": "11040",
        "aliases": ["서울특별시 마포구", "마포구"],
        "match_level": "sigungu",
        "confidence": 0.82,
    },
    "서울 마포구 연남동": {
        "sido": "서울특별시",
        "sigungu": "마포구",
        "sigungu_code": "11440",
        "admin_dong": "연남동",
        "legal_dong": "연남동",
        "sgis_adm_cd": "11040",
        "seoul_trdar_se_cd": "D",
        "seoul_trdar_se_name": "발달상권",
        "seoul_trdar_cd": "3120104",
        "seoul_trdar_name": "연남동(홍대)",
        "aliases": ["서울특별시 마포구 연남동", "마포구 연남동", "연남동"],
        "match_level": "dong",
        "confidence": 0.9,
    },
    "서울 강남구": {
        "sido": "서울특별시",
        "sigungu": "강남구",
        "sigungu_code": "11680",
        "sgis_adm_cd": "11230",
        "aliases": ["서울특별시 강남구", "강남구"],
        "match_level": "sigungu",
        "confidence": 0.82,
    },
    "서울 강남구 역삼동": {
        "sido": "서울특별시",
        "sigungu": "강남구",
        "sigungu_code": "11680",
        "admin_dong": "역삼동",
        "legal_dong": "역삼동",
        "sgis_adm_cd": "11230",
        "aliases": ["서울특별시 강남구 역삼동", "강남구 역삼동", "역삼동"],
        "match_level": "dong",
        "confidence": 0.9,
    },
    "서울 서대문구": {
        "sido": "서울특별시",
        "sigungu": "서대문구",
        "sigungu_code": "11410",
        "sgis_adm_cd": "11130",
        "aliases": ["서울특별시 서대문구", "서대문구"],
        "match_level": "sigungu",
        "confidence": 0.82,
    },
}


def normalize_trade_area_region(region: str) -> RegionNormalizationResult:
    normalized_input = _normalize_text(region)
    csv_hint = _match_csv_hint(normalized_input)
    if csv_hint:
        return _result_from_hint(
            region,
            str(csv_hint.get("canonical") or normalized_input),
            csv_hint,
            source=str(csv_hint.get("source") or "local_region_code_csv"),
        )

    local_hint_key = _match_local_hint(normalized_input)
    if local_hint_key:
        return _result_from_hint(
            region,
            local_hint_key,
            REGION_HINTS[local_hint_key],
            source="local_region_hints",
        )

    geocode_hint = resolve_region_with_sgis_geocode(region)
    if geocode_hint:
        normalized_region = str(geocode_hint.get("canonical") or normalized_input)
        return _result_from_hint(
            region,
            normalized_region,
            cast(RegionHint, geocode_hint),
            source="sgis_geocode",
        )

    return _unknown_result(region)


def _match_csv_hint(normalized_region: str) -> RegionHint | None:
    matches: list[tuple[int, RegionHint]] = []
    for hint in _load_region_code_table():
        candidates = [
            str(hint.get("canonical") or ""),
            *hint.get("aliases", []),
        ]
        for candidate in candidates:
            normalized_candidate = _normalize_text(candidate)
            if normalized_candidate and normalized_candidate in normalized_region:
                matches.append((len(normalized_candidate), hint))
    if not matches:
        return None
    matches.sort(key=lambda item: item[0], reverse=True)
    return matches[0][1]


def _match_local_hint(normalized_region: str) -> str:
    matches = []
    for key, hint in REGION_HINTS.items():
        candidates = [key, *hint.get("aliases", [])]
        for candidate in candidates:
            normalized_candidate = _normalize_text(candidate)
            if normalized_candidate and normalized_candidate in normalized_region:
                matches.append((len(normalized_candidate), key))
    if not matches:
        return ""
    matches.sort(reverse=True)
    return matches[0][1]


def _result_from_hint(
    raw_region: str,
    hint_key: str,
    hint: RegionHint,
    *,
    source: str,
) -> RegionNormalizationResult:
    hint = _merge_geocode_hint(raw_region, hint)
    hint = _merge_seoul_trade_area_hint(raw_region, hint)
    seoul_candidates = hint.get("seoul_trdar_candidates", [])
    sigungu_code = hint.get("sigungu_code", "")
    sgis_adm_cd = hint.get("sgis_adm_cd", "")
    seoul_trdar_se_cd = hint.get("seoul_trdar_se_cd", "")
    seoul_trdar_cd = hint.get("seoul_trdar_cd", "")
    admin_dong = hint.get("admin_dong", "")
    legal_dong = hint.get("legal_dong", "")
    result: RegionNormalizationResult = {
        "raw_region": raw_region,
        "normalized_region": hint_key,
        "sido": hint.get("sido", ""),
        "sigungu": hint.get("sigungu", ""),
        "sigungu_code": sigungu_code,
        "admin_dong": admin_dong,
        "admin_dong_code": hint.get("admin_dong_code", ""),
        "legal_dong": legal_dong,
        "legal_dong_code": hint.get("legal_dong_code", ""),
        "sgis_adm_cd": sgis_adm_cd,
        "seoul_trdar_se_cd": seoul_trdar_se_cd,
        "seoul_trdar_se_name": hint.get("seoul_trdar_se_name", ""),
        "seoul_trdar_cd": seoul_trdar_cd,
        "seoul_trdar_name": hint.get("seoul_trdar_name", ""),
        "seoul_trdar_candidates": seoul_candidates,
        "lat": hint.get("lat"),
        "lon": hint.get("lon"),
        "confidence": float(hint.get("confidence", 0.0)),
        "provider_query": _provider_query(
            sigungu_code=sigungu_code,
            sgis_adm_cd=sgis_adm_cd,
            seoul_trdar_se_cd=seoul_trdar_se_cd,
            seoul_trdar_se_name=hint.get("seoul_trdar_se_name", ""),
            seoul_trdar_cd=seoul_trdar_cd,
            seoul_trdar_name=hint.get("seoul_trdar_name", ""),
        ),
        "missing": [],
        "match_level": hint.get("match_level", "unknown"),
        "source": source,
    }
    result["missing"] = _missing_fields(result)
    return result


def _unknown_result(raw_region: str) -> RegionNormalizationResult:
    result: RegionNormalizationResult = {
        "raw_region": raw_region,
        "normalized_region": _normalize_text(raw_region),
        "sido": "",
        "sigungu": "",
        "sigungu_code": "",
        "admin_dong": "",
        "admin_dong_code": "",
        "legal_dong": "",
        "legal_dong_code": "",
        "sgis_adm_cd": "",
        "seoul_trdar_se_cd": "",
        "seoul_trdar_se_name": "",
        "seoul_trdar_cd": "",
        "seoul_trdar_name": "",
        "seoul_trdar_candidates": [],
        "lat": None,
        "lon": None,
        "confidence": 0.0,
        "provider_query": _provider_query(
            sigungu_code="",
            sgis_adm_cd="",
            seoul_trdar_se_cd="",
            seoul_trdar_se_name="",
            seoul_trdar_cd="",
            seoul_trdar_name="",
        ),
        "missing": [],
        "match_level": "unknown",
        "source": "local_region_hints",
    }
    result["missing"] = _missing_fields(result)
    return result


def _provider_query(
    *,
    sigungu_code: str,
    sgis_adm_cd: str,
    seoul_trdar_se_cd: str,
    seoul_trdar_se_name: str,
    seoul_trdar_cd: str,
    seoul_trdar_name: str,
) -> dict[str, dict[str, Any]]:
    provider_query: dict[str, dict[str, Any]] = {"semas": {}, "seoul": {}, "sgis": {}}
    if sigungu_code:
        provider_query["semas"] = {"divId": "signguCd", "key": sigungu_code}
    if seoul_trdar_cd:
        provider_query["seoul"] = {
            "trdarSeCd": seoul_trdar_se_cd,
            "trdarSeCdNm": seoul_trdar_se_name,
            "trdarCd": seoul_trdar_cd,
            "trdarCdNm": seoul_trdar_name,
        }
    if sgis_adm_cd:
        provider_query["sgis"] = {"sgisAdmCd": sgis_adm_cd}
    return provider_query


def _merge_seoul_trade_area_hint(raw_region: str, hint: RegionHint) -> RegionHint:
    seoul_candidates = _seoul_trade_area_candidates(raw_region, hint)
    if hint.get("seoul_trdar_cd") and not seoul_candidates:
        return hint

    seoul_hint = _select_seoul_trade_area_candidate(seoul_candidates)
    if not seoul_hint:
        return hint

    merged = dict(hint)
    merged.update(
        {
            "seoul_trdar_se_cd": seoul_hint["trdar_se_cd"],
            "seoul_trdar_se_name": seoul_hint["trdar_se_name"],
            "seoul_trdar_cd": seoul_hint["trdar_cd"],
            "seoul_trdar_name": seoul_hint["trdar_name"],
            "seoul_trdar_candidates": seoul_candidates,
        }
    )
    return cast(RegionHint, merged)


def _merge_geocode_hint(raw_region: str, hint: RegionHint) -> RegionHint:
    needs_geocode = (
        not hint.get("sigungu_code")
        or not hint.get("legal_dong_code")
        or not hint.get("sgis_adm_cd")
        or hint.get("lat") is None
        or hint.get("lon") is None
    )
    if not needs_geocode:
        return hint

    geocode_hint = resolve_region_with_sgis_geocode(raw_region)
    if not geocode_hint:
        return hint

    merged = dict(hint)
    for key, value in geocode_hint.items():
        if value in ("", None, [], {}):
            continue
        if key in {"canonical", "aliases"} and merged.get(key):
            continue
        if not merged.get(key):
            merged[key] = value
    return cast(RegionHint, merged)


def _seoul_trade_area_candidates(
    raw_region: str, region_hint: RegionHint
) -> list[SeoulTradeAreaCandidate]:
    manual_candidates = _collect_seoul_trade_area_candidates(
        raw_region,
        region_hint,
        allowed_sources={"local_seoul_trade_area_csv"},
    )
    if manual_candidates:
        return manual_candidates
    return _collect_seoul_trade_area_candidates(
        raw_region,
        region_hint,
        allowed_sources={"generated_seoul_trade_area_csv"},
    )


def _collect_seoul_trade_area_candidates(
    raw_region: str,
    region_hint: RegionHint,
    *,
    allowed_sources: set[str],
) -> list[SeoulTradeAreaCandidate]:
    normalized_region = _normalize_text(raw_region)
    matches: dict[str, tuple[int, int, SeoulTradeAreaHint]] = {}
    sigungu_code = region_hint.get("sigungu_code", "")
    admin_dong_code = region_hint.get("admin_dong_code", "")
    for hint in _load_seoul_trade_area_table():
        if hint["source"] not in allowed_sources:
            continue
        if (
            hint["source"] == "generated_seoul_trade_area_csv"
            and not admin_dong_code
            and _is_generic_region_name_match(hint, region_hint)
        ):
            continue
        matched_alias_length = _matched_alias_length(normalized_region, hint)
        matched_name_length = _matched_trade_area_name_length(normalized_region, hint)
        if matched_name_length:
            matches[hint["seoul_trdar_cd"]] = (
                hint["priority"] + 200,
                matched_name_length,
                hint,
            )
            continue
        if matched_alias_length:
            matches[hint["seoul_trdar_cd"]] = (
                hint["priority"] + 100,
                matched_alias_length,
                hint,
            )
            continue
        if admin_dong_code and hint["admin_dong_code"] == admin_dong_code:
            matches[hint["seoul_trdar_cd"]] = (
                hint["priority"],
                len(hint["canonical"]),
                hint,
            )
            continue
        if sigungu_code and hint["sigungu_code"] != sigungu_code:
            continue
    ordered_matches = sorted(
        matches.values(),
        key=lambda item: (item[0], item[1]),
        reverse=True,
    )
    return [
        _seoul_candidate_from_hint(match[2], source=match[2]["source"])
        for match in ordered_matches
    ]


def _select_seoul_trade_area_candidate(
    candidates: list[SeoulTradeAreaCandidate],
) -> SeoulTradeAreaCandidate | None:
    if not candidates:
        return None
    return candidates[0]


def _seoul_candidate_from_hint(
    hint: SeoulTradeAreaHint, *, source: str
) -> SeoulTradeAreaCandidate:
    return {
        "trdar_se_cd": hint["seoul_trdar_se_cd"],
        "trdar_se_name": hint["seoul_trdar_se_name"],
        "trdar_cd": hint["seoul_trdar_cd"],
        "trdar_name": hint["seoul_trdar_name"],
        "priority": hint["priority"],
        "source": source,
    }


def _matched_alias_length(normalized_region: str, hint: SeoulTradeAreaHint) -> int:
    candidates = [hint["canonical"], *hint["aliases"]]
    matches = [
        len(normalized_candidate)
        for candidate in candidates
        if (normalized_candidate := _normalize_text(candidate))
        and normalized_candidate in normalized_region
    ]
    return max(matches) if matches else 0


def _matched_trade_area_name_length(
    normalized_region: str, hint: SeoulTradeAreaHint
) -> int:
    trade_area_name = hint["seoul_trdar_name"]
    base_name = trade_area_name.split("(")[0]
    candidates = [trade_area_name]
    if len(base_name) >= 4:
        candidates.append(base_name)
    matches = [
        len(normalized_candidate)
        for candidate in candidates
        if (normalized_candidate := _normalize_text(candidate))
        and normalized_candidate in normalized_region
    ]
    return max(matches) if matches else 0


def _is_generic_region_name_match(
    hint: SeoulTradeAreaHint, region_hint: RegionHint
) -> bool:
    generic_terms = {
        _normalize_text(str(region_hint.get("admin_dong") or "")),
        _normalize_text(str(region_hint.get("legal_dong") or "")),
    }
    generic_terms.discard("")
    if not generic_terms:
        return False

    trade_area_name = hint["seoul_trdar_name"]
    base_name = trade_area_name.split("(")[0]
    trade_area_terms = {
        _normalize_text(trade_area_name),
        _normalize_text(base_name),
        *(_normalize_text(alias) for alias in hint["aliases"]),
    }
    trade_area_terms.discard("")
    return bool(generic_terms & trade_area_terms)


@lru_cache(maxsize=1)
def _load_region_code_table() -> tuple[RegionHint, ...]:
    hints = []
    for table_path in REGION_CODE_TABLES:
        if not table_path.exists():
            continue
        source = _region_code_table_source(table_path)
        with table_path.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                hint: RegionHint = {
                    "sido": str(row.get("sido") or ""),
                    "sigungu": str(row.get("sigungu") or ""),
                    "sigungu_code": str(row.get("sigungu_code") or ""),
                    "admin_dong": str(row.get("admin_dong") or ""),
                    "admin_dong_code": str(row.get("admin_dong_code") or ""),
                    "legal_dong": str(row.get("legal_dong") or ""),
                    "legal_dong_code": str(row.get("legal_dong_code") or ""),
                    "sgis_adm_cd": str(row.get("sgis_adm_cd") or ""),
                    "aliases": _split_aliases(str(row.get("aliases") or "")),
                    "match_level": _match_level(str(row.get("match_level") or "")),
                    "confidence": _float_or_zero(row.get("confidence")),
                    "source": source,
                }
                canonical = str(row.get("canonical") or "")
                if canonical:
                    hint["canonical"] = canonical
                lat = _optional_float(row.get("lat"))
                lon = _optional_float(row.get("lon"))
                if lat is not None:
                    hint["lat"] = lat
                if lon is not None:
                    hint["lon"] = lon
                hints.append(hint)
    return tuple(hints)


def _region_code_table_source(table_path: Path) -> str:
    if table_path == SEMAS_REGION_CODE_GENERATED_TABLE:
        return "generated_semas_region_code_csv"
    if table_path == SGIS_ADMIN_CODE_GENERATED_TABLE:
        return "generated_sgis_admin_code_csv"
    return "local_region_code_csv"


@lru_cache(maxsize=1)
def _load_seoul_trade_area_table() -> tuple[SeoulTradeAreaHint, ...]:
    hints = []
    for table_path in SEOUL_TRADE_AREA_TABLES:
        if not table_path.exists():
            continue
        source = (
            "generated_seoul_trade_area_csv"
            if table_path == SEOUL_TRADE_AREA_GENERATED_TABLE
            or table_path.name.endswith(".generated.csv")
            else "local_seoul_trade_area_csv"
        )
        with table_path.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                hints.append(
                    SeoulTradeAreaHint(
                        canonical=str(row.get("canonical") or ""),
                        aliases=_split_aliases(str(row.get("aliases") or "")),
                        sigungu_code=str(row.get("sigungu_code") or ""),
                        admin_dong_code=str(row.get("admin_dong_code") or ""),
                        seoul_trdar_se_cd=str(row.get("seoul_trdar_se_cd") or ""),
                        seoul_trdar_se_name=str(row.get("seoul_trdar_se_name") or ""),
                        seoul_trdar_cd=str(row.get("seoul_trdar_cd") or ""),
                        seoul_trdar_name=str(row.get("seoul_trdar_name") or ""),
                        priority=_int_or_zero(row.get("priority")),
                        source=source,
                    )
                )
    return tuple(hints)


def _missing_fields(result: RegionNormalizationResult) -> list[str]:
    fields = ["sigungu_code", "sgis_adm_cd", "admin_dong_code", "legal_dong_code"]
    missing = [field for field in fields if not result.get(field)]
    if result.get("lat") is None:
        missing.append("lat")
    if result.get("lon") is None:
        missing.append("lon")
    if not result.get("seoul_trdar_cd"):
        missing.append("seoul_trdar_cd")
    return missing


def _normalize_text(value: str) -> str:
    return " ".join(str(value or "").strip().split())


def _split_aliases(value: str) -> list[str]:
    return [alias.strip() for alias in value.split("|") if alias.strip()]


def _match_level(value: str) -> MatchLevel:
    if value in {"sigungu", "dong", "unknown"}:
        return cast(MatchLevel, value)
    return "unknown"


def _optional_float(value: Any) -> float | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _float_or_zero(value: Any) -> float:
    parsed = _optional_float(value)
    return parsed if parsed is not None else 0.0


def _int_or_zero(value: Any) -> int:
    text = str(value or "").strip()
    if not text:
        return 0
    try:
        return int(text)
    except ValueError:
        return 0
