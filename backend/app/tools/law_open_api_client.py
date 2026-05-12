from dataclasses import dataclass
from typing import Any

import httpx

from app.tools.legal_compliance.law_config import legal_compliance_settings


LAW_OPEN_API_BASE_URL = "http://www.law.go.kr/DRF"


class LawOpenApiClientError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class LawSearchItem:
    law_id: str | None
    law_name: str | None
    ministry: str | None
    effective_date: str | None
    raw: dict[str, Any]


@dataclass(frozen=True)
class LawSearchResult:
    total_count: int | None
    items: list[LawSearchItem]
    raw: dict[str, Any]


@dataclass(frozen=True)
class LawDetailResult:
    law_id: str | None
    law_name: str | None
    article_count: int | None
    raw: dict[str, Any]


class LawOpenApiClient:
    def __init__(
        self,
        *,
        oc: str | None = None,
        timeout: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._oc = oc if oc is not None else legal_compliance_settings.law_open_api_oc
        self._timeout = timeout
        self._transport = transport

    def search_laws(
        self,
        query: str,
        *,
        display: int = 20,
        page: int = 1,
        target: str = "law",
    ) -> LawSearchResult:
        self._require_oc()
        query = query.strip()
        if not query:
            raise LawOpenApiClientError("Law search query is required")
        if display < 1 or page < 1:
            raise LawOpenApiClientError("display and page must be positive")

        response = self._request(
            "GET",
            f"{LAW_OPEN_API_BASE_URL}/lawSearch.do",
            params={
                "OC": self._oc,
                "target": target,
                "type": "JSON",
                "query": query,
                "display": str(display),
                "page": str(page),
            },
        )
        data = self._json(response)
        law_search = data.get("LawSearch")
        if not isinstance(law_search, dict):
            raise LawOpenApiClientError(
                "Law search response shape is invalid",
                status_code=response.status_code,
            )

        raw_items = law_search.get("law")
        return LawSearchResult(
            total_count=_as_optional_int(law_search.get("totalCnt")),
            items=[_to_law_search_item(item) for item in _as_dict_list(raw_items)],
            raw=data,
        )

    def get_law_detail(
        self,
        law_id: str,
        *,
        target: str = "law",
    ) -> LawDetailResult:
        self._require_oc()
        law_id = law_id.strip()
        if not law_id:
            raise LawOpenApiClientError("Law ID is required")

        response = self._request(
            "GET",
            f"{LAW_OPEN_API_BASE_URL}/lawService.do",
            params={
                "OC": self._oc,
                "target": target,
                "type": "JSON",
                "ID": law_id,
            },
        )
        data = self._json(response)
        law = data.get("법령")
        if not isinstance(law, dict):
            raise LawOpenApiClientError(
                "Law detail response shape is invalid",
                status_code=response.status_code,
            )

        basic_info = law.get("기본정보")
        basic_info = basic_info if isinstance(basic_info, dict) else {}
        articles = law.get("조문")
        return LawDetailResult(
            law_id=_as_optional_str(basic_info.get("법령ID")) or law_id,
            law_name=_as_optional_str(
                basic_info.get("법령명_한글") or basic_info.get("법령명한글")
            ),
            article_count=len(_as_dict_list(articles)),
            raw=data,
        )

    def _request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, str] | None = None,
    ) -> httpx.Response:
        try:
            with httpx.Client(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = client.request(method, url, params=params)
        except httpx.TimeoutException as exc:
            raise LawOpenApiClientError("Law open API request timed out") from exc
        except httpx.HTTPError as exc:
            raise LawOpenApiClientError("Law open API request failed") from exc

        if response.status_code in {401, 403, 429} or response.status_code >= 500:
            raise LawOpenApiClientError(
                _http_error_message(response.status_code),
                status_code=response.status_code,
            )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise LawOpenApiClientError(
                "Law open API returned an HTTP error",
                status_code=response.status_code,
            ) from exc
        return response

    def _json(self, response: httpx.Response) -> dict[str, Any]:
        try:
            data = response.json()
        except ValueError as exc:
            raise LawOpenApiClientError(
                "Law open API returned invalid JSON",
                status_code=response.status_code,
            ) from exc
        if not isinstance(data, dict):
            raise LawOpenApiClientError(
                "Law open API response must be a JSON object",
                status_code=response.status_code,
            )
        return data

    def _require_oc(self) -> None:
        if not self._oc:
            raise LawOpenApiClientError("LAW_OPEN_API_OC is not configured")


def _to_law_search_item(item: dict[str, Any]) -> LawSearchItem:
    return LawSearchItem(
        law_id=_as_optional_str(item.get("법령ID")),
        law_name=_as_optional_str(item.get("법령명한글") or item.get("법령명_한글")),
        ministry=_as_optional_str(item.get("소관부처명")),
        effective_date=_as_optional_str(item.get("시행일자")),
        raw=item,
    )


def _as_dict_list(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return [entry for entry in value if isinstance(entry, dict)]
    if isinstance(value, dict):
        return [value]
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
        401: "Law open API rejected the OC value",
        403: "Law open API access is forbidden",
        429: "Law open API traffic limit was exceeded",
    }
    return messages.get(status_code, "Law open API server error")
