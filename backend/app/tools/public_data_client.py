from dataclasses import dataclass
from typing import Any

import httpx

from app.tools.legal_compliance.law_config import legal_compliance_settings


NTS_BUSINESS_STATUS_URL = "https://api.odcloud.kr/api/nts-businessman/v1/status"
LOCALDATA_BASE_URL = "http://apis.data.go.kr/1741000"


class PublicDataClientError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        result_code: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.result_code = result_code


@dataclass(frozen=True)
class BusinessStatusResult:
    status_code: str | None
    request_count: int | None
    businesses: list[dict[str, Any]]
    raw: dict[str, Any]


@dataclass(frozen=True)
class LocalDataResult:
    result_code: str | None
    result_msg: str | None
    total_count: int | None
    items: list[dict[str, Any]]
    raw: dict[str, Any]


class PublicDataClient:
    def __init__(
        self,
        *,
        service_key: str | None = None,
        timeout: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._service_key = (
            service_key
            if service_key is not None
            else legal_compliance_settings.public_data_service_key
        )
        self._timeout = timeout
        self._transport = transport

    def get_business_status(self, business_numbers: list[str]) -> BusinessStatusResult:
        self._require_service_key()
        if not business_numbers:
            raise PublicDataClientError("Business number list is required")

        response = self._request(
            "POST",
            NTS_BUSINESS_STATUS_URL,
            params={"serviceKey": self._service_key},
            json={"b_no": business_numbers},
        )
        data = self._json(response)
        status_code = _as_optional_str(data.get("status_code"))
        if status_code not in {None, "OK"}:
            raise PublicDataClientError(
                "NTS business status API returned a failure status",
                status_code=response.status_code,
                result_code=status_code,
            )

        businesses = data.get("data")
        return BusinessStatusResult(
            status_code=status_code,
            request_count=_as_optional_int(data.get("request_cnt")),
            businesses=businesses if isinstance(businesses, list) else [],
            raw=data,
        )

    def get_localdata_info(
        self,
        service_path: str,
        *,
        page_no: int = 1,
        num_of_rows: int = 10,
        conditions: dict[str, str] | None = None,
    ) -> LocalDataResult:
        self._require_service_key()
        service_path = service_path.strip("/")
        if not service_path:
            raise PublicDataClientError("Localdata service path is required")
        if page_no < 1 or num_of_rows < 1:
            raise PublicDataClientError("page_no and num_of_rows must be positive")

        params = {
            "serviceKey": self._service_key,
            "pageNo": str(page_no),
            "numOfRows": str(num_of_rows),
            "returnType": "JSON",
        }
        if conditions:
            params.update(conditions)

        response = self._request(
            "GET",
            f"{LOCALDATA_BASE_URL}/{service_path}/info",
            params=params,
        )
        data = self._json(response)
        response_data = data.get("response")
        if not isinstance(response_data, dict):
            raise PublicDataClientError(
                "Localdata API response shape is invalid",
                status_code=response.status_code,
            )

        header = response_data.get("header")
        body = response_data.get("body")
        if not isinstance(header, dict) or not isinstance(body, dict):
            raise PublicDataClientError(
                "Localdata API response is missing header or body",
                status_code=response.status_code,
            )

        result_code = _as_optional_str(header.get("resultCode"))
        result_msg = _as_optional_str(header.get("resultMsg"))
        if result_code not in {None, "0"}:
            raise PublicDataClientError(
                "Localdata API returned a failure result",
                status_code=response.status_code,
                result_code=result_code,
            )

        return LocalDataResult(
            result_code=result_code,
            result_msg=result_msg,
            total_count=_as_optional_int(body.get("totalCount")),
            items=_extract_items(body),
            raw=data,
        )

    def _request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, str] | None = None,
        json: dict[str, Any] | None = None,
    ) -> httpx.Response:
        try:
            with httpx.Client(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = client.request(method, url, params=params, json=json)
        except httpx.TimeoutException as exc:
            raise PublicDataClientError("Public data API request timed out") from exc
        except httpx.HTTPError as exc:
            raise PublicDataClientError("Public data API request failed") from exc

        if response.status_code in {401, 403, 429} or response.status_code >= 500:
            raise PublicDataClientError(
                _http_error_message(response.status_code),
                status_code=response.status_code,
            )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise PublicDataClientError(
                "Public data API returned an HTTP error",
                status_code=response.status_code,
            ) from exc
        return response

    def _json(self, response: httpx.Response) -> dict[str, Any]:
        try:
            data = response.json()
        except ValueError as exc:
            raise PublicDataClientError(
                "Public data API returned invalid JSON",
                status_code=response.status_code,
            ) from exc
        if not isinstance(data, dict):
            raise PublicDataClientError(
                "Public data API response must be a JSON object",
                status_code=response.status_code,
            )
        return data

    def _require_service_key(self) -> None:
        if not self._service_key:
            raise PublicDataClientError("PUBLIC_DATA_SERVICE_KEY is not configured")


def _extract_items(body: dict[str, Any]) -> list[dict[str, Any]]:
    items = body.get("items")
    if not isinstance(items, dict):
        return []
    item = items.get("item")
    if isinstance(item, list):
        return [entry for entry in item if isinstance(entry, dict)]
    if isinstance(item, dict):
        return [item]
    return []


def _as_optional_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def _http_error_message(status_code: int) -> str:
    messages = {
        401: "Public data API rejected the service key",
        403: "Public data API access is forbidden for this service",
        429: "Public data API traffic limit was exceeded",
    }
    return messages.get(status_code, "Public data API server error")
