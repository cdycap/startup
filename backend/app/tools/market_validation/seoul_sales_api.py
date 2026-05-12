from dataclasses import dataclass
from datetime import date, datetime, timezone, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import httpx


SERVICE_NAME = "VwsmAdstrdSelngW"
BASE_URL = "http://openapi.seoul.go.kr:8088"
PAGE_SIZE = 1000


class SeoulSalesApiError(RuntimeError):
    pass


@dataclass(frozen=True)
class SeoulSalesFetchResult:
    rows: list[dict[str, Any]]
    list_total_count: int
    result_code: str
    result_message: str
    fetched_at: str
    source_url: str = BASE_URL


def fetch_sales_rows_from_api(
    api_key: str,
    *,
    stdr_yyqu_cd: str | None = None,
    page_size: int = PAGE_SIZE,
    timeout: float = 30.0,
    transport: httpx.BaseTransport | None = None,
) -> SeoulSalesFetchResult:
    if not api_key:
        raise SeoulSalesApiError("SEOUL_OPENAPI_KEY is not configured")

    rows: list[dict[str, Any]] = []
    start_index = 1
    total_count = 0
    result_code = ""
    result_message = ""

    with httpx.Client(timeout=timeout, transport=transport) as client:
        selected_period = stdr_yyqu_cd
        if not selected_period:
            selected_period = _find_latest_available_period(client, api_key)

        while True:
            end_index = start_index + page_size - 1
            data = _request_page(
                client, api_key, start_index, end_index, selected_period
            )
            service_data = data.get(SERVICE_NAME)
            if not isinstance(service_data, dict):
                raise SeoulSalesApiError(f"서울시 API 응답 형식이 올바르지 않습니다: {data}")

            result = service_data.get("RESULT")
            if isinstance(result, dict):
                result_code = str(result.get("CODE") or "")
                result_message = str(result.get("MESSAGE") or "")

            page_rows = service_data.get("row", [])
            if page_rows is None:
                page_rows = []
            if not isinstance(page_rows, list):
                raise SeoulSalesApiError("서울시 API row 값이 목록이 아닙니다.")

            total_count = _as_int(service_data.get("list_total_count"), total_count)
            rows.extend(row for row in page_rows if isinstance(row, dict))

            if not page_rows or len(rows) >= total_count:
                break
            start_index += page_size

    return SeoulSalesFetchResult(
        rows=rows,
        list_total_count=total_count,
        result_code=result_code,
        result_message=result_message,
        fetched_at=_now_kst_iso(),
    )


def _request_page(
    client: httpx.Client,
    api_key: str,
    start_index: int,
    end_index: int,
    stdr_yyqu_cd: str | None = None,
) -> dict[str, Any]:
    suffix = f"/{stdr_yyqu_cd}" if stdr_yyqu_cd else "/"
    url = f"{BASE_URL}/{api_key}/json/{SERVICE_NAME}/{start_index}/{end_index}{suffix}"
    try:
        response = client.get(url)
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError as exc:
        raise SeoulSalesApiError("서울시 추정매출 API 호출에 실패했습니다.") from exc
    except ValueError as exc:
        raise SeoulSalesApiError("서울시 추정매출 API가 JSON이 아닌 응답을 반환했습니다.") from exc
    if not isinstance(data, dict):
        raise SeoulSalesApiError("서울시 추정매출 API 응답은 JSON 객체여야 합니다.")
    if "RESULT" in data and SERVICE_NAME not in data:
        result = data.get("RESULT")
        message = result.get("MESSAGE") if isinstance(result, dict) else data
        raise SeoulSalesApiError(f"서울시 추정매출 API 오류 응답: {message}")
    return data


def _find_latest_available_period(client: httpx.Client, api_key: str) -> str | None:
    for period in _recent_quarter_candidates():
        try:
            data = _request_page(client, api_key, 1, 1, period)
        except SeoulSalesApiError:
            continue
        service_data = data.get(SERVICE_NAME)
        if not isinstance(service_data, dict):
            continue
        rows = service_data.get("row") or []
        total_count = _as_int(service_data.get("list_total_count"), 0)
        if rows and total_count > 0:
            return period
    return None


def _recent_quarter_candidates(today: date | None = None) -> list[str]:
    current = today or date.today()
    quarter = ((current.month - 1) // 3) + 1
    year = current.year
    candidates = []
    for _ in range(12):
        candidates.append(f"{year}{quarter}")
        quarter -= 1
        if quarter == 0:
            quarter = 4
            year -= 1
    return candidates


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _now_kst_iso() -> str:
    try:
        tz = ZoneInfo("Asia/Seoul")
    except Exception:
        tz = timezone(timedelta(hours=9))
    return datetime.now(tz).isoformat(timespec="seconds")
