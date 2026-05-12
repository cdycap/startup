from __future__ import annotations

import json
import os
from copy import deepcopy
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import urlopen


_ENV_FILE_CACHE: dict[str, str] | None = None


def read_env(name: str) -> str:
    return (
        os.environ.get(name)
        or os.environ.get(name.lower())
        or os.environ.get(name.upper())
        or read_dotenv_value(name)
        or read_dotenv_value(name.lower())
        or read_dotenv_value(name.upper())
        or ""
    )


def read_dotenv_value(name: str) -> str:
    return dotenv_values().get(name, "")


def dotenv_values() -> dict[str, str]:
    global _ENV_FILE_CACHE
    if _ENV_FILE_CACHE is not None:
        return _ENV_FILE_CACHE

    env_path = find_dotenv_path()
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


def find_dotenv_path() -> Path | None:
    cwd_env = Path.cwd() / ".env"
    if cwd_env.exists():
        return cwd_env
    for parent in Path(__file__).resolve().parents:
        candidate = parent / ".env"
        if candidate.exists():
            return candidate
    return None


def provider_error_for(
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
    normalized.setdefault("period", recent_period())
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


def recent_period() -> str:
    today = date.today()
    month = today.month - 1
    year = today.year
    if month == 0:
        year -= 1
        month = 12
    return f"{year:04d}-{month:02d}"


def request_json(endpoint: str, *, params: dict[str, Any]) -> dict[str, Any]:
    safe_params = {
        key: value for key, value in params.items() if value not in ("", None)
    }
    query_string = urlencode(safe_params, doseq=False, safe="/%")
    with urlopen(f"{endpoint}?{query_string}", timeout=10) as response:
        payload = response.read().decode("utf-8")
    loaded = json.loads(payload)
    return loaded if isinstance(loaded, dict) else {}


def normalize_items(raw_items: Any) -> list[dict[str, Any]]:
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


def api_body(payload: dict[str, Any]) -> dict[str, Any]:
    response = payload.get("response")
    if isinstance(response, dict):
        body = response.get("body")
        return body if isinstance(body, dict) else {}
    body = payload.get("body")
    return body if isinstance(body, dict) else {}


def api_header(payload: dict[str, Any]) -> dict[str, Any]:
    response = payload.get("response")
    if isinstance(response, dict):
        header = response.get("header")
        return header if isinstance(header, dict) else {}
    header = payload.get("header")
    return header if isinstance(header, dict) else {}


def number(value: Any) -> float:
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        normalized = value.replace(",", "").strip()
        try:
            return float(normalized)
        except ValueError:
            return 0.0
    return 0.0


def sum_from_rows(rows: list[dict[str, Any]], keys: list[str]) -> float:
    total = 0.0
    for row in rows:
        for key in keys:
            if key in row:
                total += number(row.get(key))
                break
    return total


def distribution(
    items: list[dict[str, Any]], field: str, *, limit: int = 10
) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        value = str(item.get(field) or "미분류")
        counts[value] = counts.get(value, 0) + 1
    return dict(
        sorted(counts.items(), key=lambda entry: entry[1], reverse=True)[:limit]
    )
