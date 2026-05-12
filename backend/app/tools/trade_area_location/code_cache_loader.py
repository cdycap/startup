from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Any

from app.tools.trade_area_location.trade_area_tool import (
    SEMAS_ENDPOINT,
    SGIS_ENDPOINT,
    _fetch_sgis_access_token,
    _normalize_items,
    _read_env,
    _request_json,
)


DATA_DIR = Path(__file__).resolve().parent / "data"
SEOUL_TRADE_AREA_CACHE = DATA_DIR / "seoul_trade_area_codes.generated.csv"
SGIS_ADMIN_CODE_CACHE = DATA_DIR / "sgis_admin_codes.generated.csv"
SEMAS_REGION_CODE_CACHE = DATA_DIR / "semas_region_codes.generated.csv"
SEOUL_TRADE_AREA_ENDPOINT = "http://openapi.seoul.go.kr:8088"
SEOUL_TRADE_AREA_SERVICE = "TbgisTrdarRelm"
REGION_CODE_FIELDS = [
    "canonical",
    "aliases",
    "sido",
    "sigungu",
    "sigungu_code",
    "admin_dong",
    "admin_dong_code",
    "legal_dong",
    "legal_dong_code",
    "sgis_adm_cd",
    "lat",
    "lon",
    "match_level",
    "confidence",
]
SEOUL_TRADE_AREA_FIELDS = [
    "canonical",
    "aliases",
    "sigungu_code",
    "admin_dong_code",
    "seoul_trdar_se_cd",
    "seoul_trdar_se_name",
    "seoul_trdar_cd",
    "seoul_trdar_name",
    "priority",
]
SEMAS_DEFAULT_BUSINESS_KEYS = ("I21201", "P10629", "S20701")


def refresh_seoul_trade_area_code_cache(
    *,
    output_path: Path = SEOUL_TRADE_AREA_CACHE,
    page_size: int = 1000,
    max_pages: int = 20,
) -> dict[str, Any]:
    api_key = _read_env("SEOUL_OPEN_API_KEY") or _read_env("SEOUL_API_KEY")
    if not api_key:
        return {
            "status": "missing_key",
            "message": "SEOUL_OPEN_API_KEY is required.",
            "output_path": str(output_path),
            "row_count": 0,
        }

    raw_rows = fetch_seoul_trade_area_rows(
        api_key=api_key,
        page_size=page_size,
        max_pages=max_pages,
    )
    normalized_rows = normalize_seoul_trade_area_rows(raw_rows)
    write_seoul_trade_area_cache(normalized_rows, output_path=output_path)
    return {
        "status": "ok",
        "message": "Seoul trade area code cache has been refreshed.",
        "output_path": str(output_path),
        "row_count": len(normalized_rows),
    }


def fetch_seoul_trade_area_rows(
    *, api_key: str, page_size: int = 1000, max_pages: int = 20
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    start = 1
    total_count = 0
    for _ in range(max_pages):
        end = start + page_size - 1
        payload = _request_json(
            f"{SEOUL_TRADE_AREA_ENDPOINT}/{api_key}/json/{SEOUL_TRADE_AREA_SERVICE}/{start}/{end}/",
            params={},
        )
        service_payload = payload.get(SEOUL_TRADE_AREA_SERVICE)
        if not isinstance(service_payload, dict):
            break
        raw_rows = service_payload.get("row")
        page_rows = raw_rows if isinstance(raw_rows, list) else []
        rows.extend(row for row in page_rows if isinstance(row, dict))
        total_count = int(service_payload.get("list_total_count") or total_count)
        if not page_rows or (total_count and len(rows) >= total_count):
            break
        start = end + 1
    return rows


def normalize_seoul_trade_area_rows(
    rows: list[dict[str, Any]],
) -> list[dict[str, str]]:
    normalized_rows = []
    seen = set()
    for row in rows:
        trdar_cd = str(row.get("TRDAR_CD") or "")
        trdar_name = str(row.get("TRDAR_CD_NM") or "")
        sigungu_code = str(row.get("SIGNGU_CD") or "")
        admin_dong_code = str(row.get("ADSTRD_CD") or "")
        if not trdar_cd or not trdar_name or trdar_cd in seen:
            continue
        seen.add(trdar_cd)
        canonical = _canonical_name(
            sigungu_code=sigungu_code,
            admin_dong_code=admin_dong_code,
            trdar_name=trdar_name,
        )
        normalized_rows.append(
            {
                "canonical": canonical,
                "aliases": "|".join(_aliases_for_trade_area(trdar_name)),
                "sigungu_code": sigungu_code,
                "admin_dong_code": admin_dong_code,
                "seoul_trdar_se_cd": str(row.get("TRDAR_SE_CD") or ""),
                "seoul_trdar_se_name": str(row.get("TRDAR_SE_CD_NM") or ""),
                "seoul_trdar_cd": trdar_cd,
                "seoul_trdar_name": trdar_name,
                "priority": _priority_for_trade_area(row),
            }
        )
    return normalized_rows


def write_seoul_trade_area_cache(
    rows: list[dict[str, str]], *, output_path: Path = SEOUL_TRADE_AREA_CACHE
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=SEOUL_TRADE_AREA_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def refresh_sgis_admin_code_cache(
    *,
    output_path: Path = SGIS_ADMIN_CODE_CACHE,
    max_sigungu: int = 0,
    max_dong_per_sigungu: int = 0,
) -> dict[str, Any]:
    consumer_key = _read_env("SGIS_CONSUMER_KEY")
    consumer_secret = _read_env("SGIS_CONSUMER_SECRET")
    if not consumer_key or not consumer_secret:
        return {
            "status": "missing_key",
            "message": "SGIS_CONSUMER_KEY and SGIS_CONSUMER_SECRET are required.",
            "output_path": str(output_path),
            "row_count": 0,
        }

    access_token = _fetch_sgis_access_token(
        consumer_key=consumer_key,
        consumer_secret=consumer_secret,
    )
    raw_rows = fetch_sgis_admin_stage_rows(
        access_token=access_token,
        max_sigungu=max_sigungu,
        max_dong_per_sigungu=max_dong_per_sigungu,
    )
    normalized_rows = normalize_sgis_admin_stage_rows(raw_rows)
    write_region_code_cache(normalized_rows, output_path=output_path)
    return {
        "status": "ok",
        "message": "SGIS admin code cache has been refreshed.",
        "output_path": str(output_path),
        "row_count": len(normalized_rows),
    }


def fetch_sgis_admin_stage_rows(
    *,
    access_token: str,
    max_sigungu: int = 0,
    max_dong_per_sigungu: int = 0,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    sidos = _request_sgis_stage(access_token=access_token, cd="")
    for sido in sidos:
        sido_cd = str(sido.get("cd") or "")
        rows.append({"level": "sido", **sido})
        sigungus = _request_sgis_stage(access_token=access_token, cd=sido_cd)
        if max_sigungu:
            sigungus = sigungus[:max_sigungu]
        for sigungu in sigungus:
            sigungu_cd = str(sigungu.get("cd") or "")
            rows.append({"level": "sigungu", **sigungu})
            dongs = _request_sgis_stage(access_token=access_token, cd=sigungu_cd)
            if max_dong_per_sigungu:
                dongs = dongs[:max_dong_per_sigungu]
            for dong in dongs:
                rows.append({"level": "dong", **dong})
    return rows


def normalize_sgis_admin_stage_rows(
    rows: list[dict[str, Any]],
) -> list[dict[str, str]]:
    normalized_rows: list[dict[str, str]] = []
    seen = set()
    for row in rows:
        sgis_adm_cd = str(row.get("cd") or "")
        full_addr = str(row.get("full_addr") or "")
        if not sgis_adm_cd or not full_addr or sgis_adm_cd in seen:
            continue
        seen.add(sgis_adm_cd)
        parts = full_addr.split()
        level = str(row.get("level") or "")
        sido = parts[0] if parts else ""
        sigungu = parts[1] if len(parts) >= 2 else ""
        admin_dong = parts[2] if len(parts) >= 3 else ""
        match_level = "dong" if level == "dong" else "sigungu"
        aliases = _region_aliases(
            sido=sido,
            sigungu=sigungu,
            admin_dong=admin_dong,
            legal_dong="",
        )
        normalized_rows.append(
            {
                "canonical": full_addr,
                "aliases": "|".join(aliases),
                "sido": sido,
                "sigungu": sigungu,
                "sigungu_code": "",
                "admin_dong": admin_dong,
                "admin_dong_code": "",
                "legal_dong": "",
                "legal_dong_code": "",
                "sgis_adm_cd": sgis_adm_cd,
                "lat": str(row.get("y_coor") or ""),
                "lon": str(row.get("x_coor") or ""),
                "match_level": match_level,
                "confidence": "0.72" if match_level == "dong" else "0.68",
            }
        )
    return normalized_rows


def refresh_semas_region_code_cache(
    *,
    output_path: Path = SEMAS_REGION_CODE_CACHE,
    business_keys: tuple[str, ...] = SEMAS_DEFAULT_BUSINESS_KEYS,
    page_size: int = 1000,
    max_pages_per_key: int = 10,
) -> dict[str, Any]:
    api_key = _read_env("SEMAS_API_KEY")
    if not api_key:
        return {
            "status": "missing_key",
            "message": "SEMAS_API_KEY is required.",
            "output_path": str(output_path),
            "row_count": 0,
        }
    items = fetch_semas_region_sample_items(
        api_key=api_key,
        business_keys=business_keys,
        page_size=page_size,
        max_pages_per_key=max_pages_per_key,
    )
    normalized_rows = normalize_semas_region_rows(items)
    write_region_code_cache(normalized_rows, output_path=output_path)
    return {
        "status": "ok",
        "message": "SEMAS region code cache has been refreshed.",
        "output_path": str(output_path),
        "row_count": len(normalized_rows),
        "sample_count": len(items),
    }


def fetch_semas_region_sample_items(
    *,
    api_key: str,
    business_keys: tuple[str, ...],
    page_size: int = 1000,
    max_pages_per_key: int = 10,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for business_key in business_keys:
        for page_no in range(1, max_pages_per_key + 1):
            payload = _request_json(
                SEMAS_ENDPOINT.replace("storeListInDong", "storeListInUpjong"),
                params={
                    "serviceKey": api_key,
                    "divId": "indsSclsCd",
                    "key": business_key,
                    "numOfRows": page_size,
                    "pageNo": page_no,
                    "type": "json",
                },
            )
            body = payload.get("body")
            body_dict = body if isinstance(body, dict) else {}
            page_items = _normalize_items(body_dict.get("items"))
            if not page_items:
                break
            items.extend(page_items)
            total_count = int(body_dict.get("totalCount") or len(items))
            if page_no * page_size >= total_count:
                break
    return items


def normalize_semas_region_rows(items: list[dict[str, Any]]) -> list[dict[str, str]]:
    rows_by_key: dict[str, dict[str, str]] = {}
    for item in items:
        sido = str(item.get("ctprvnNm") or "")
        sigungu = str(item.get("signguNm") or "")
        sigungu_code = str(item.get("signguCd") or "")
        admin_dong = str(item.get("adongNm") or "")
        admin_dong_code = str(item.get("adongCd") or "")
        legal_dong = str(item.get("ldongNm") or "")
        legal_dong_code = str(item.get("ldongCd") or "")
        if not sigungu_code:
            continue
        key = "|".join([sigungu_code, admin_dong_code, legal_dong_code])
        canonical = " ".join(
            part for part in [sido, sigungu, legal_dong or admin_dong] if part
        )
        match_level = "dong" if admin_dong or legal_dong else "sigungu"
        rows_by_key[key] = {
            "canonical": canonical,
            "aliases": "|".join(
                _region_aliases(
                    sido=sido,
                    sigungu=sigungu,
                    admin_dong=admin_dong,
                    legal_dong=legal_dong,
                )
            ),
            "sido": sido,
            "sigungu": sigungu,
            "sigungu_code": sigungu_code,
            "admin_dong": admin_dong,
            "admin_dong_code": admin_dong_code,
            "legal_dong": legal_dong,
            "legal_dong_code": legal_dong_code,
            "sgis_adm_cd": "",
            "lat": str(item.get("lat") or ""),
            "lon": str(item.get("lon") or ""),
            "match_level": match_level,
            "confidence": "0.84" if match_level == "dong" else "0.78",
        }
    return list(rows_by_key.values())


def write_region_code_cache(rows: list[dict[str, str]], *, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=REGION_CODE_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def _request_sgis_stage(*, access_token: str, cd: str) -> list[dict[str, Any]]:
    params = {"accessToken": access_token, "pg_yn": 0}
    if cd:
        params["cd"] = cd
    payload = _request_json(f"{SGIS_ENDPOINT}/addr/stage.json", params=params)
    err_cd = str(payload.get("errCd") or "")
    if err_cd not in ("", "0"):
        return []
    rows = payload.get("result")
    return (
        [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    )


def _region_aliases(
    *, sido: str, sigungu: str, admin_dong: str, legal_dong: str
) -> list[str]:
    aliases = [
        " ".join(part for part in [sido, sigungu, legal_dong] if part),
        " ".join(part for part in [sido, sigungu, admin_dong] if part),
        " ".join(part for part in [sigungu, legal_dong] if part),
        " ".join(part for part in [sigungu, admin_dong] if part),
        legal_dong,
        admin_dong,
    ]
    return [alias for alias in dict.fromkeys(aliases) if alias]


def _canonical_name(*, sigungu_code: str, admin_dong_code: str, trdar_name: str) -> str:
    sigungu_name = SEOUL_SIGUNGU_NAMES.get(sigungu_code, "\uc11c\uc6b8")
    admin_dong_name = SEOUL_ADMIN_DONG_NAMES.get(admin_dong_code, "")
    if admin_dong_name:
        return f"\uc11c\uc6b8 {sigungu_name} {admin_dong_name} {trdar_name}"
    return f"\uc11c\uc6b8 {sigungu_name} {trdar_name}"


def _aliases_for_trade_area(trdar_name: str) -> list[str]:
    aliases = [trdar_name]
    base = trdar_name.split("(")[0].strip()
    if base and base not in aliases:
        aliases.append(base)
    for token in _tokens_from_name(base):
        if token not in aliases:
            aliases.append(token)
    return aliases


def _tokens_from_name(name: str) -> list[str]:
    tokens: list[str] = []
    for separator in [" ", "-", "_"]:
        if separator in name:
            tokens.extend(
                part.strip() for part in name.split(separator) if len(part.strip()) >= 3
            )
    if "\uc5ed" in name:
        station_prefix = name.split("\uc5ed")[0]
        if len(station_prefix) >= 2:
            tokens.append(station_prefix + "\uc5ed")
    if "\uc5ec\ub300" in name:
        tokens.append(name.replace("\uc5ec\ub300", "\uc5ec\uc790\ub300\ud559\uad50"))
    if "\uc5ec\uc790\ub300\ud559\uad50" in name:
        tokens.append(name.replace("\uc5ec\uc790\ub300\ud559\uad50", "\uc5ec\ub300"))
    if "\ub300\ud559\uad50" in name:
        tokens.append(name.replace("\ub300\ud559\uad50", "\ub300"))
    return tokens


def _priority_for_trade_area(row: dict[str, Any]) -> str:
    trdar_se_cd = str(row.get("TRDAR_SE_CD") or "")
    if trdar_se_cd == "D":
        return "10"
    if trdar_se_cd == "A":
        return "7"
    if trdar_se_cd == "R":
        return "6"
    return "5"


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh trade area code caches.")
    parser.add_argument(
        "--seoul-trade-area",
        action="store_true",
        help="Refresh the Seoul trade area code cache.",
    )
    parser.add_argument(
        "--sgis-admin",
        action="store_true",
        help="Refresh the SGIS admin code cache.",
    )
    parser.add_argument(
        "--semas-regions",
        action="store_true",
        help="Refresh the SEMAS-derived region code cache.",
    )
    parser.add_argument("--max-sigungu", type=int, default=0)
    parser.add_argument("--max-dong-per-sigungu", type=int, default=0)
    parser.add_argument("--max-pages-per-key", type=int, default=10)
    args = parser.parse_args()
    if args.seoul_trade_area:
        result = refresh_seoul_trade_area_code_cache()
        print(result)
    if args.sgis_admin:
        result = refresh_sgis_admin_code_cache(
            max_sigungu=args.max_sigungu,
            max_dong_per_sigungu=args.max_dong_per_sigungu,
        )
        print(result)
    if args.semas_regions:
        result = refresh_semas_region_code_cache(
            max_pages_per_key=args.max_pages_per_key,
        )
        print(result)


SEOUL_SIGUNGU_NAMES = {
    "11110": "\uc885\ub85c\uad6c",
    "11140": "\uc911\uad6c",
    "11170": "\uc6a9\uc0b0\uad6c",
    "11200": "\uc131\ub3d9\uad6c",
    "11215": "\uad11\uc9c4\uad6c",
    "11230": "\ub3d9\ub300\ubb38\uad6c",
    "11260": "\uc911\ub791\uad6c",
    "11290": "\uc131\ubd81\uad6c",
    "11305": "\uac15\ubd81\uad6c",
    "11320": "\ub3c4\ubd09\uad6c",
    "11350": "\ub178\uc6d0\uad6c",
    "11380": "\uc740\ud3c9\uad6c",
    "11410": "\uc11c\ub300\ubb38\uad6c",
    "11440": "\ub9c8\ud3ec\uad6c",
    "11470": "\uc591\ucc9c\uad6c",
    "11500": "\uac15\uc11c\uad6c",
    "11530": "\uad6c\ub85c\uad6c",
    "11545": "\uae08\ucc9c\uad6c",
    "11560": "\uc601\ub4f1\ud3ec\uad6c",
    "11590": "\ub3d9\uc791\uad6c",
    "11620": "\uad00\uc545\uad6c",
    "11650": "\uc11c\ucd08\uad6c",
    "11680": "\uac15\ub0a8\uad6c",
    "11710": "\uc1a1\ud30c\uad6c",
    "11740": "\uac15\ub3d9\uad6c",
}


SEOUL_ADMIN_DONG_NAMES = {
    "11290715": "\uc6d4\uace12\ub3d9",
    "11290725": "\uc0c1\uc6d4\uace1\ub3d9",
    "11290760": "\uc7a5\uc7041\ub3d9",
    "11290770": "\uc7a5\uc7042\ub3d9",
    "11290810": "\uc7a5\uc7043\ub3d9",
    "11440710": "\uc5f0\ub0a8\ub3d9",
    "11680640": "\uc5ed\uc0bc1\ub3d9",
}


if __name__ == "__main__":
    main()
