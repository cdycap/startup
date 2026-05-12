from dataclasses import dataclass
from typing import Any
from xml.etree import ElementTree

import httpx

from app.tools.legal_compliance.law_config import legal_compliance_settings


KIPRIS_TRADEMARK_WORD_SEARCH_URL = (
    "http://kipo-api.kipi.or.kr/openapi/service/"
    "trademarkInfoSearchService/getWordSearch"
)


class KiprisTrademarkClientError(RuntimeError):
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
class TrademarkSearchItem:
    application_number: str | None
    trademark_name: str | None
    application_status: str | None
    classification_code: str | None
    applicant_name: str | None
    raw: dict[str, str]


@dataclass(frozen=True)
class TrademarkSearchResult:
    result_code: str | None
    result_msg: str | None
    total_count: int | None
    items: list[TrademarkSearchItem]
    raw_xml: str


class KiprisTrademarkClient:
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
            else legal_compliance_settings.kipris_trademark_service_key
        )
        self._timeout = timeout
        self._transport = transport

    def search_word(
        self,
        search_string: str,
        *,
        recent_year: int = 0,
        page_no: int = 1,
        num_of_rows: int = 10,
    ) -> TrademarkSearchResult:
        self._require_service_key()
        search_string = search_string.strip()
        if not search_string:
            raise KiprisTrademarkClientError("Trademark search string is required")
        if recent_year < 0 or page_no < 1 or num_of_rows < 1:
            raise KiprisTrademarkClientError(
                "recent_year must be 0 or greater, and page_no/num_of_rows must be positive"
            )

        response = self._request(
            "GET",
            KIPRIS_TRADEMARK_WORD_SEARCH_URL,
            params={
                "ServiceKey": self._service_key,
                "searchString": search_string,
                "searchRecentYear": str(recent_year),
                "pageNo": str(page_no),
                "numOfRows": str(num_of_rows),
            },
        )
        return _parse_trademark_search_response(response)

    def _request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, str],
    ) -> httpx.Response:
        try:
            with httpx.Client(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = client.request(method, url, params=params)
        except httpx.TimeoutException as exc:
            raise KiprisTrademarkClientError("KIPRIS trademark API timed out") from exc
        except httpx.HTTPError as exc:
            raise KiprisTrademarkClientError(
                "KIPRIS trademark API request failed"
            ) from exc

        if response.status_code in {401, 403, 429} or response.status_code >= 500:
            raise KiprisTrademarkClientError(
                _http_error_message(response.status_code),
                status_code=response.status_code,
            )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise KiprisTrademarkClientError(
                "KIPRIS trademark API returned an HTTP error",
                status_code=response.status_code,
            ) from exc
        return response

    def _require_service_key(self) -> None:
        if not self._service_key:
            raise KiprisTrademarkClientError(
                "KIPRIS_TRADEMARK_SERVICE_KEY is not configured"
            )


def _parse_trademark_search_response(
    response: httpx.Response,
) -> TrademarkSearchResult:
    raw_xml = response.text
    try:
        root = ElementTree.fromstring(raw_xml)
    except ElementTree.ParseError as exc:
        raise KiprisTrademarkClientError(
            "KIPRIS trademark API returned invalid XML",
            status_code=response.status_code,
        ) from exc

    result_code = _find_text(root, "resultCode")
    result_msg = _find_text(root, "resultMsg")
    if result_code and result_code not in {"0", "00"}:
        raise KiprisTrademarkClientError(
            f"KIPRIS trademark API returned a failure result: {result_code} {result_msg or ''}".strip(),
            status_code=response.status_code,
            result_code=result_code,
        )

    return TrademarkSearchResult(
        result_code=result_code,
        result_msg=result_msg,
        total_count=_as_optional_int(_find_text(root, "totalCount")),
        items=[_to_search_item(item) for item in _findall(root, "item")],
        raw_xml=raw_xml,
    )


def _to_search_item(element: ElementTree.Element) -> TrademarkSearchItem:
    raw = {
        _strip_namespace(child.tag): child.text or ""
        for child in list(element)
        if isinstance(child.tag, str)
    }
    return TrademarkSearchItem(
        application_number=_value(raw, "applicationNumber"),
        trademark_name=_value(raw, "title") or _value(raw, "trademarkName"),
        application_status=_value(raw, "applicationStatus"),
        classification_code=_value(raw, "classificationCode"),
        applicant_name=_value(raw, "applicantName"),
        raw=raw,
    )


def _find_text(root: ElementTree.Element, tag_name: str) -> str | None:
    for element in root.iter():
        if _strip_namespace(element.tag) == tag_name and element.text is not None:
            return element.text
    return None


def _findall(root: ElementTree.Element, tag_name: str) -> list[ElementTree.Element]:
    return [
        element for element in root.iter() if _strip_namespace(element.tag) == tag_name
    ]


def _strip_namespace(tag: Any) -> str:
    text = str(tag)
    if "}" in text:
        return text.rsplit("}", 1)[1]
    return text


def _value(raw: dict[str, str], key: str) -> str | None:
    value = raw.get(key)
    return value if value else None


def _as_optional_int(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _http_error_message(status_code: int) -> str:
    messages = {
        401: "KIPRIS trademark API rejected the service key",
        403: "KIPRIS trademark API access is forbidden for this service",
        429: "KIPRIS trademark API traffic limit was exceeded",
    }
    return messages.get(status_code, "KIPRIS trademark API server error")
