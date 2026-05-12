from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx


SERVICE_NAME = "VwsmSignguStorW"
BASE_URL = "http://openapi.seoul.go.kr:8088"
PAGE_SIZE = 1000


class SeoulStoreApiError(RuntimeError):
    pass


@dataclass(frozen=True)
class SeoulStoreFetchResult:
    rows: list[dict[str, Any]]
    list_total_count: int
    result_code: str
    result_message: str
    fetched_at: str
    source_url: str = BASE_URL


def fetch_store_rows_from_api(
    api_key: str,
    *,
    page_size: int = PAGE_SIZE,
    timeout: float = 30.0,
    transport: httpx.BaseTransport | None = None,
) -> SeoulStoreFetchResult:
    if not api_key:
        raise SeoulStoreApiError("SEOUL_OPENAPI_KEY is not configured")

    rows: list[dict[str, Any]] = []
    start_index = 1
    total_count = 0
    result_code = ""
    result_message = ""

    with httpx.Client(timeout=timeout, transport=transport) as client:
        while True:
            end_index = start_index + page_size - 1
            data = _request_page(client, api_key, start_index, end_index)
            service_data = data.get(SERVICE_NAME)
            if not isinstance(service_data, dict):
                raise SeoulStoreApiError(f"서울시 API 응답 형식이 올바르지 않습니다: {data}")

            result = service_data.get("RESULT")
            if isinstance(result, dict):
                result_code = str(result.get("CODE") or "")
                result_message = str(result.get("MESSAGE") or "")

            page_rows = service_data.get("row", [])
            if page_rows is None:
                page_rows = []
            if not isinstance(page_rows, list):
                raise SeoulStoreApiError("서울시 API row 값이 목록이 아닙니다.")

            total_count = _as_int(service_data.get("list_total_count"), total_count)
            rows.extend(row for row in page_rows if isinstance(row, dict))

            if not page_rows or len(rows) >= total_count:
                break
            start_index += page_size

    return SeoulStoreFetchResult(
        rows=rows,
        list_total_count=total_count,
        result_code=result_code,
        result_message=result_message,
        fetched_at=datetime.now(ZoneInfo("Asia/Seoul")).isoformat(timespec="seconds"),
    )


def _request_page(
    client: httpx.Client, api_key: str, start_index: int, end_index: int
) -> dict[str, Any]:
    url = f"{BASE_URL}/{api_key}/json/{SERVICE_NAME}/{start_index}/{end_index}/"
    try:
        response = client.get(url)
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError as exc:
        raise SeoulStoreApiError("서울시 API 호출에 실패했습니다.") from exc
    except ValueError as exc:
        raise SeoulStoreApiError("서울시 API가 JSON이 아닌 응답을 반환했습니다.") from exc
    if not isinstance(data, dict):
        raise SeoulStoreApiError("서울시 API 응답은 JSON 객체여야 합니다.")
    if "RESULT" in data and SERVICE_NAME not in data:
        result = data.get("RESULT")
        message = result.get("MESSAGE") if isinstance(result, dict) else data
        raise SeoulStoreApiError(f"서울시 API 오류 응답: {message}")
    return data


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default

