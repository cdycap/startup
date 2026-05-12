from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal, TypedDict
from urllib.parse import urlencode
from urllib.request import urlopen

MatchLevel = Literal["sigungu", "dong", "unknown"]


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
    lat: float
    lon: float
    aliases: list[str]
    match_level: MatchLevel
    confidence: float


SGIS_ENDPOINT = "https://sgisapi.mods.go.kr/OpenAPI3"
SGIS_AUTH_ENDPOINT = f"{SGIS_ENDPOINT}/auth/authentication.json"
ENV_FILE = Path(__file__).resolve().parents[4] / ".env"
_ENV_FILE_CACHE: dict[str, str] | None = None


def resolve_region_with_sgis_geocode(region: str) -> RegionHint | None:
    consumer_key = _read_env("SGIS_CONSUMER_KEY")
    consumer_secret = _read_env("SGIS_CONSUMER_SECRET")
    if not consumer_key or not consumer_secret:
        return None

    try:
        access_token = _fetch_sgis_access_token(
            consumer_key=consumer_key,
            consumer_secret=consumer_secret,
        )
        payload = _request_json(
            f"{SGIS_ENDPOINT}/addr/geocodewgs84.json",
            params={
                "accessToken": access_token,
                "address": region,
                "pagenum": 0,
                "resultcount": 3,
            },
        )
    except (OSError, TimeoutError, json.JSONDecodeError):
        return None

    row = _first_geocode_row(payload)
    if not row:
        return None
    return _hint_from_geocode_row(row)


def _first_geocode_row(payload: dict[str, Any]) -> dict[str, Any]:
    result = payload.get("result")
    result_dict = result if isinstance(result, dict) else {}
    rows = result_dict.get("resultdata")
    if not isinstance(rows, list):
        return {}
    for row in rows:
        if isinstance(row, dict):
            return row
    return {}


def _hint_from_geocode_row(row: dict[str, Any]) -> RegionHint | None:
    sido = _clean(row.get("sido_nm"))
    sigungu = _clean(row.get("sgg_nm"))
    admin_dong = _clean(row.get("adm_nm"))
    legal_dong = _clean(row.get("leg_nm"))
    legal_dong_code = _clean(row.get("leg_cd"))
    sgis_adm_cd = _clean(row.get("adm_cd"))
    if not sido or not sigungu:
        return None

    sigungu_code = legal_dong_code[:5] if len(legal_dong_code) >= 5 else ""
    canonical_parts = [sido, sigungu]
    if legal_dong:
        canonical_parts.append(legal_dong)
    elif admin_dong:
        canonical_parts.append(admin_dong)
    canonical = " ".join(canonical_parts)
    aliases = [
        " ".join(part for part in [sido, sigungu, legal_dong] if part),
        " ".join(part for part in [sido, sigungu, admin_dong] if part),
        " ".join(part for part in [sigungu, legal_dong] if part),
        " ".join(part for part in [sigungu, admin_dong] if part),
        legal_dong,
        admin_dong,
    ]
    hint: RegionHint = {
        "canonical": canonical,
        "sido": sido,
        "sigungu": sigungu,
        "sigungu_code": sigungu_code,
        "admin_dong": admin_dong,
        "legal_dong": legal_dong,
        "legal_dong_code": legal_dong_code,
        "sgis_adm_cd": sgis_adm_cd,
        "aliases": [alias for alias in dict.fromkeys(aliases) if alias],
        "match_level": "dong" if legal_dong or admin_dong else "sigungu",
        "confidence": 0.74,
    }
    lat = _optional_float(row.get("y"))
    lon = _optional_float(row.get("x"))
    if lat is not None:
        hint["lat"] = lat
    if lon is not None:
        hint["lon"] = lon
    return hint


def _fetch_sgis_access_token(*, consumer_key: str, consumer_secret: str) -> str:
    payload = _request_json(
        SGIS_AUTH_ENDPOINT,
        params={"consumer_key": consumer_key, "consumer_secret": consumer_secret},
    )
    result = payload.get("result")
    result_dict = result if isinstance(result, dict) else {}
    token = str(result_dict.get("accessToken") or "")
    if not token:
        raise OSError(str(payload.get("errMsg") or "SGIS access token failed"))
    return token


def _request_json(endpoint: str, *, params: dict[str, Any]) -> dict[str, Any]:
    safe_params = {
        key: value for key, value in params.items() if value not in ("", None)
    }
    query_string = urlencode(safe_params, doseq=False, safe="/%")
    with urlopen(f"{endpoint}?{query_string}", timeout=10) as response:
        payload = response.read().decode("utf-8")
    loaded = json.loads(payload)
    return loaded if isinstance(loaded, dict) else {}


def _read_env(name: str) -> str:
    value = os.environ.get(name)
    if value:
        return value
    return _dotenv_values().get(name, "")


def _dotenv_values() -> dict[str, str]:
    global _ENV_FILE_CACHE
    if _ENV_FILE_CACHE is not None:
        return _ENV_FILE_CACHE
    values: dict[str, str] = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    _ENV_FILE_CACHE = values
    return values


def _clean(value: Any) -> str:
    text = str(value or "").strip()
    return "" if text.lower() == "null" else text


def _optional_float(value: Any) -> float | None:
    text = _clean(value)
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None
