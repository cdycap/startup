from __future__ import annotations

from collections.abc import Iterable
from json import JSONDecodeError
from typing import Any
from urllib.parse import urlencode
from xml.etree import ElementTree

import httpx

from app.core.config import settings
from app.tools.funding_investment.grant_providers.base import GrantDataProvider
from app.tools.funding_investment.grant_search_models import GrantProgram, GrantSearchQuery


class KStartupProvider(GrantDataProvider):
    """
    Skeleton provider for future K-Startup live integration.

    This class does not perform network I/O yet. It exists so we have a clear
    place to add request parameter building, remote payload fetching, and
    normalization into GrantProgram objects without touching the scoring layer.
    """

    provider_id = "kstartup"
    source_name = "K-Startup"
    source_url = "https://www.k-startup.go.kr/"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        api_url: str | None = None,
        timeout_seconds: int | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key or settings.public_data_service_key or settings.kstartup_api_key
        self.api_url = (api_url or settings.kstartup_api_url).strip()
        self.timeout_seconds = timeout_seconds or settings.kstartup_api_timeout_seconds
        self._client = client
        self._owns_client = client is None

    def __del__(self) -> None:
        if self._owns_client and self._client is not None:
            self._client.close()

    def fetch(self, query: GrantSearchQuery) -> list[GrantProgram]:
        if not self.api_key or not self.api_url:
            return []

        raw_items = self._fetch_remote_items(query)
        programs: list[GrantProgram] = []
        for item in raw_items:
            program = self._map_item(item)
            if program is not None:
                programs.append(program)
        return programs

    def build_request_params(self, query: GrantSearchQuery) -> dict[str, str]:
        """
        Build a request parameter payload for the K-Startup OpenAPI.

        The confirmed common parameters are the data.go.kr service key and
        page/row pagination. Search-oriented fields remain conservative because
        the exact operation-specific parameter names depend on the chosen
        detailed endpoint inside the OpenAPI.
        """

        params: dict[str, str] = {
            "serviceKey": self.api_key,
            "pageNo": "1",
            "numOfRows": str(max(10, min(100, query.limit * 5))),
        }
        if query.keywords:
            params["keyword"] = " ".join(query.keywords)
        if query.region:
            params["region"] = query.region
        if query.support_types:
            params["support_type"] = ",".join(query.support_types)
        if query.target_agencies:
            params["agency"] = ",".join(query.target_agencies)
        if query.startup_stage:
            params["startup_stage"] = query.startup_stage
        if query.founder_type:
            params["founder_type"] = query.founder_type
        return params

    def _fetch_remote_items(self, query: GrantSearchQuery) -> list[dict[str, object]]:
        """
        Fetch the raw K-Startup payload from data.go.kr and extract items.

        This keeps the network logic inside the provider while returning the
        same normalized internal shape used by the local sample provider.
        """

        params = self.build_request_params(query)
        response = self._get_client().get(self.api_url, params=params)
        response.raise_for_status()

        content_type = response.headers.get("content-type", "").lower()
        if "json" in content_type:
            return self._extract_items_from_json(response.json())

        try:
            return self._extract_items_from_json(response.json())
        except JSONDecodeError:
            return self._extract_items_from_xml(response.text)

    def _map_item(self, item: dict[str, object]) -> GrantProgram | None:
        """
        Normalize one remote item into the shared GrantProgram schema.

        The fallback defaults are intentionally conservative so partially mapped
        records can still be inspected safely during early integration.
        """

        title = str(
            item.get("title")
            or item.get("businessName")
            or item.get("bizNm")
            or item.get("biz_pbanc_nm")
            or item.get("intg_pbanc_biz_nm")
            or item.get("pbancNm")
            or item.get("bizPbancNm")
            or item.get("bsnsSumryNm")
            or ""
        ).strip()
        if not title:
            return None

        program_id = str(
            item.get("id")
            or item.get("announcementId")
            or item.get("bizPbancSn")
            or item.get("pbanc_sn")
            or item.get("pbancSn")
            or item.get("bizSn")
            or f"kstartup_{title}"
        ).strip()

        return GrantProgram(
            id=program_id,
            title=title,
            provider=str(
                item.get("provider")
                or item.get("agency")
                or item.get("instNm")
                or item.get("excInsttNm")
                or item.get("pbanc_ntrp_nm")
                or item.get("biz_prch_dprt_nm")
                or "중소벤처기업부"
            ),
            region=str(
                item.get("region")
                or item.get("area")
                or item.get("areaNm")
                or item.get("adresCtprvnNm")
                or item.get("supt_regin")
                or "전국"
            ),
            support_type=str(
                item.get("support_type")
                or item.get("category")
                or item.get("bizTypeNm")
                or item.get("bizSectCdNm")
                or item.get("supt_biz_clsfc")
                or "사업화"
            ),
            target_founder_types=self._normalize_list(
                item.get("target_founder_types")
                or item.get("founder_types")
                or item.get("suptTrgtCn")
                or item.get("aplyTrgtCn")
                or item.get("aply_trgt")
            ),
            target_stages=self._normalize_list(
                item.get("target_stages")
                or item.get("stages")
                or item.get("suptStgCn")
                or item.get("startupStage")
                or item.get("biz_enyy")
            ),
            keywords=self._derive_keywords(item),
            min_amount=self._coerce_int(
                item.get("min_amount")
                or item.get("support_min_amount")
                or item.get("suptMinAmt")
            ),
            max_amount=self._coerce_int(
                item.get("max_amount")
                or item.get("support_max_amount")
                or item.get("suptMaxAmt")
            ),
            deadline_hint=self._derive_deadline_hint(item),
            source_name=self.source_name,
            source_url=str(
                item.get("source_url")
                or item.get("detail_url")
                or item.get("detlUrl")
                or item.get("detl_pg_url")
                or item.get("biz_gdnc_url")
                or self._build_detail_url(program_id)
            ),
            published_at=str(
                item.get("published_at")
                or item.get("regDt")
                or item.get("frstRegDt")
                or item.get("pbanc_ntrp_reg_dt")
                or ""
            ),
            structured_sections={},
        )

    def _normalize_list(self, value: object) -> list[str]:
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, tuple):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            normalized = value.replace("|", ",").replace("/", ",").replace("\n", ",")
            return [part.strip() for part in normalized.split(",") if part.strip()]
        return []

    def _coerce_int(self, value: object) -> int | None:
        if value is None or value == "":
            return None
        if isinstance(value, bool):
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _get_client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(timeout=self.timeout_seconds)
        return self._client

    def _extract_items_from_json(self, payload: Any) -> list[dict[str, object]]:
        if not isinstance(payload, dict):
            return []

        candidates = [
            payload.get("items"),
            payload.get("item"),
            payload.get("data"),
            self._dig(payload, "response", "body", "items", "item"),
            self._dig(payload, "response", "body", "items"),
            self._dig(payload, "body", "items", "item"),
            self._dig(payload, "body", "items"),
            self._dig(payload, "result", "items"),
        ]
        for candidate in candidates:
            items = self._coerce_item_list(candidate)
            if items:
                return items
        return []

    def _extract_items_from_xml(self, xml_text: str) -> list[dict[str, object]]:
        try:
            root = ElementTree.fromstring(xml_text)
        except ElementTree.ParseError:
            return []

        items: list[dict[str, object]] = []
        for item_el in root.findall(".//item"):
            row: dict[str, object] = {}
            for child in item_el:
                if child.tag == "col" and child.attrib.get("name"):
                    row[child.attrib["name"]] = (child.text or "").strip()
                elif child.tag:
                    row[child.tag] = (child.text or "").strip()
            if row:
                items.append(row)
        return items

    def _coerce_item_list(self, value: object) -> list[dict[str, object]]:
        if isinstance(value, dict):
            return [value]
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
        return []

    def _dig(self, payload: dict[str, Any], *path: str) -> object:
        current: object = payload
        for key in path:
            if not isinstance(current, dict):
                return None
            current = current.get(key)
        return current

    def _derive_keywords(self, item: dict[str, object]) -> list[str]:
        keyword_fields: list[object] = [
            item.get("keywords"),
            item.get("tags"),
            item.get("bizTypeNm"),
            item.get("bizSectCdNm"),
            item.get("supt_biz_clsfc"),
            item.get("suptTrgtCn"),
            item.get("aplyTrgtCn"),
            item.get("aply_trgt"),
            item.get("biz_enyy"),
            item.get("pbanc_ctnt"),
        ]
        merged: list[str] = []
        for field in keyword_fields:
            merged.extend(self._normalize_list(field))
        if not merged:
            merged.extend(
                self._normalize_list(
                    " ".join(
                        str(item.get(key, "")).strip()
                        for key in ("title", "businessName", "bizNm", "pbancNm")
                        if str(item.get(key, "")).strip()
                    )
                )
            )
        return self._dedupe_preserve_order(merged)

    def _derive_deadline_hint(self, item: dict[str, object]) -> str:
        explicit = str(item.get("deadline_hint") or item.get("deadline") or "").strip()
        if explicit:
            return explicit

        start = str(item.get("rcptBgngYmd") or item.get("pbancBgngYmd") or "").strip()
        if not start:
            start = str(item.get("pbanc_rcpt_bgng_dt") or "").strip()
        end = str(item.get("rcptEndYmd") or item.get("pbancEndYmd") or "").strip()
        if not end:
            end = str(item.get("pbanc_rcpt_end_dt") or "").strip()
        if start or end:
            return f"{start}~{end}".strip("~")

        period = str(item.get("rcptPrdCn") or item.get("rcptPrdNm") or "").strip()
        if period:
            return period

        return "원문 공고 확인 필요"

    def _build_detail_url(self, program_id: str) -> str:
        if not program_id or program_id.startswith("kstartup_"):
            return self.source_url
        return f"{self.source_url}web/contents/bizpbanc/{program_id}"

    def _dedupe_preserve_order(self, items: Iterable[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for item in items:
            lowered = item.lower()
            if lowered in seen:
                continue
            seen.add(lowered)
            result.append(item)
        return result

    def debug_request_url(self, query: GrantSearchQuery) -> str:
        params = urlencode(self.build_request_params(query))
        return f"{self.api_url}?{params}"
