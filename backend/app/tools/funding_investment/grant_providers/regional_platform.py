from __future__ import annotations

import re
from datetime import datetime
from html import unescape
from urllib.parse import urljoin

import httpx

from app.core.config import settings
from app.tools.funding_investment.bizinfo_attachment_parser import BizInfoAttachmentParser
from app.tools.funding_investment.grant_providers.base import GrantDataProvider
from app.tools.funding_investment.grant_search_models import GrantProgram, GrantSearchQuery


class RegionalPlatformProvider(GrantDataProvider):
    """Regional startup-platform provider backed by public Gyeonggi and Seoul sources."""

    provider_id = "regional_platforms"

    gsp_source_name = "경기스타트업플랫폼"
    gsp_base_url = "https://gsp.or.kr"
    gsp_default_list_url = f"{gsp_base_url}/main/index.do"

    seoul_source_name = "서울창업허브 M+"
    seoul_base_url = "https://mplus.startup-plus.kr"
    seoul_default_api_url = f"{seoul_base_url}/api/project/list"
    seoul_categories = ("MOV", "ACC")

    def __init__(
        self,
        *,
        gsp_list_url: str | None = None,
        seoul_api_url: str | None = None,
        timeout_seconds: int | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.gsp_list_url = (gsp_list_url or settings.gsp_list_url or self.gsp_default_list_url).strip()
        self.seoul_api_url = (
            seoul_api_url or settings.seoul_startup_plus_api_url or self.seoul_default_api_url
        ).strip()
        self.timeout_seconds = timeout_seconds or settings.regional_platform_timeout_seconds
        self._client = client
        self._owns_client = client is None

    def __del__(self) -> None:
        if self._owns_client and self._client is not None:
            self._client.close()

    def fetch(self, query: GrantSearchQuery) -> list[GrantProgram]:
        programs: list[GrantProgram] = []
        if self._should_fetch_gsp(query.region):
            programs.extend(self._fetch_gsp_programs(query))
        if self._should_fetch_seoul(query.region):
            programs.extend(self._fetch_seoul_programs(query))
        return self._dedupe_programs(programs)

    def _fetch_gsp_programs(self, query: GrantSearchQuery) -> list[GrantProgram]:
        listing_html = self._get_client().get(self.gsp_list_url)
        listing_html.raise_for_status()
        summaries = self._parse_gsp_listing_page(listing_html.text, query.limit)

        programs: list[GrantProgram] = []
        for summary in summaries:
            detail_html = self._get_client().get(summary["detail_url"])
            detail_html.raise_for_status()
            program = self._parse_gsp_detail_page(summary, detail_html.text)
            if program is not None:
                programs.append(program)
        return programs

    def _fetch_seoul_programs(self, query: GrantSearchQuery) -> list[GrantProgram]:
        keyword = " ".join(query.keywords).strip()
        programs: list[GrantProgram] = []
        for category in self.seoul_categories:
            params = {
                "size": str(max(10, min(30, query.limit * 4))),
                "page": "0",
                "sequenceNumberOfPortal": "409",
                "businessCategory": category,
                "projectName": keyword,
            }
            response = self._get_client().get(self.seoul_api_url, params=params)
            response.raise_for_status()
            payload = response.json()
            for item in payload.get("data", {}).get("contents", [])[: max(1, query.limit)]:
                if self._is_expired_seoul_item(item):
                    continue
                detail_url = f"{self.seoul_base_url}/project/{item['projectCode']}"
                detail_html = self._get_client().get(detail_url)
                detail_html.raise_for_status()
                program = self._parse_seoul_detail_page(item, detail_html.text)
                if program is not None:
                    programs.append(program)
        return programs

    def _parse_gsp_listing_page(self, html: str, limit: int) -> list[dict[str, str]]:
        section_match = re.search(
            r'<ul id\s*=\s*"projectListAllId">\s*(.*?)\s*</ul>',
            html,
            flags=re.S,
        )
        if not section_match:
            return []

        summaries: list[dict[str, str]] = []
        for href, title in re.findall(
            r'<a href="(/supportProject/UVSD0001\.do\?sportSeq=\d+)">\s*(.*?)\s*</a>',
            section_match.group(1),
            flags=re.S,
        ):
            cleaned_title = self._clean_text(title)
            if not cleaned_title:
                continue
            sport_seq_match = re.search(r"sportSeq=(\d+)", href)
            if not sport_seq_match:
                continue
            summaries.append(
                {
                    "id": f"GSP_{sport_seq_match.group(1)}",
                    "title": cleaned_title,
                    "detail_url": urljoin(self.gsp_base_url, unescape(href)),
                }
            )
            if len(summaries) >= max(1, limit):
                break
        return summaries

    def _parse_gsp_detail_page(self, summary: dict[str, str], html: str) -> GrantProgram | None:
        title = self._extract_first(html, r'<h3 class="supportSubTitle">(.*?)</h3>', flags=re.S)
        title = self._clean_text(title or summary["title"])
        if not title:
            return None

        table_fields = self._extract_gsp_table_fields(html)
        body_html = self._extract_first(
            html,
            r'<div class="text-left supportSubCon">\s*(.*?)\s*(?:<h6>자료 다운로드</h6>|</div>\s*</div>)',
            flags=re.S,
        ) or ""
        body_text = self._clean_text(body_html)

        attachment_result = BizInfoAttachmentParser(
            self._get_client(), base_url=self.gsp_base_url
        ).parse_from_detail_html(html)
        sections = self._merge_sections(
            attachment_result.sections,
            support_target=[
                table_fields.get("지원대상", ""),
                table_fields.get("지원자격", ""),
            ],
            support_details=[
                table_fields.get("모집분야", ""),
                body_text,
            ],
            inquiry=[
                table_fields.get("연락처", ""),
                table_fields.get("이메일", ""),
                table_fields.get("담당자", ""),
            ],
        )

        combined_text = " ".join(
            part
            for part in [
                title,
                body_text,
                table_fields.get("지원대상", ""),
                table_fields.get("지원자격", ""),
                table_fields.get("모집분야", ""),
            ]
            if part
        )
        keywords = self._dedupe_preserve_order(
            [title]
            + sections["support_target"]
            + sections["support_details"]
            + sections["submission_documents"]
            + self._split_keywordish_text(combined_text)
        )

        return GrantProgram(
            id=summary["id"],
            title=title,
            provider=table_fields.get("주관기관") or "경기도경제과학진흥원",
            region="경기",
            support_type=self._infer_support_type(title, combined_text),
            target_founder_types=self._infer_founder_types(combined_text),
            target_stages=self._infer_startup_stages(combined_text),
            keywords=keywords,
            min_amount=None,
            max_amount=None,
            deadline_hint=table_fields.get("모집기간") or "원문 공고 확인 필요",
            source_name=self.gsp_source_name,
            source_url=(
                attachment_result.selected_attachment.url
                if attachment_result.selected_attachment is not None
                else summary["detail_url"]
            ),
            published_at="",
            structured_sections=sections,
        )

    def _parse_seoul_detail_page(self, summary: dict[str, object], html: str) -> GrantProgram | None:
        title = self._clean_text(
            self._extract_first(
                html,
                r'<div class="detail-header clearfix">\s*<p class="title">(.*?)</p>',
                flags=re.S,
            )
            or str(summary.get("projectName", ""))
        )
        if not title:
            return None

        table_fields = self._extract_simple_table_fields(html)
        content_html = self._extract_first(
            html,
            r'<div class="cts-editor-content">\s*(.*?)\s*</div>\s*</div>',
            flags=re.S,
        ) or str(summary.get("guide", ""))
        content_text = self._clean_text(content_html)

        attachment_result = BizInfoAttachmentParser(
            self._get_client(), base_url=self.seoul_base_url
        ).parse_from_detail_html(html)
        sections = self._merge_sections(
            attachment_result.sections,
            support_target=[
                table_fields.get("사업대상", ""),
            ],
            support_details=[
                table_fields.get("사업유형", ""),
                content_text,
            ],
            inquiry=[
                table_fields.get("문의처", ""),
                table_fields.get("기관명", ""),
            ],
        )

        combined_text = " ".join(
            part
            for part in [
                title,
                content_text,
                table_fields.get("사업대상", ""),
                table_fields.get("사업유형", ""),
                str(summary.get("guide", "")),
            ]
            if part
        )
        keywords = self._dedupe_preserve_order(
            [title]
            + sections["support_target"]
            + sections["support_details"]
            + sections["submission_documents"]
            + self._split_keywordish_text(combined_text)
        )

        project_code = str(summary.get("projectCode", "")).strip()
        detail_url = f"{self.seoul_base_url}/project/{project_code}" if project_code else self.seoul_base_url
        receipt_begin = str(summary.get("receiptBeginDate", "")).replace(".0", "")
        receipt_end = str(summary.get("receiptEndDate", "")).replace(".0", "")

        return GrantProgram(
            id=f"SEOUL_{project_code}" if project_code else title,
            title=title,
            provider=table_fields.get("기관명") or "서울경제진흥원",
            region="서울",
            support_type=table_fields.get("사업유형") or self._infer_support_type(title, combined_text),
            target_founder_types=self._infer_founder_types(combined_text),
            target_stages=self._infer_startup_stages(combined_text),
            keywords=keywords,
            min_amount=None,
            max_amount=None,
            deadline_hint=f"{receipt_begin} ~ {receipt_end}".strip(" ~")
            or table_fields.get("접수기간")
            or "원문 공고 확인 필요",
            source_name=self.seoul_source_name,
            source_url=(
                attachment_result.selected_attachment.url
                if attachment_result.selected_attachment is not None
                else detail_url
            ),
            published_at=str(summary.get("createDateTime", "")).split(" ", 1)[0],
            structured_sections=sections,
        )

    def _extract_gsp_table_fields(self, html: str) -> dict[str, str]:
        table_match = re.search(
            r'<div class="table portrait\s+responsive\s+mt-20">\s*<table>(.*?)</table>',
            html,
            flags=re.S,
        )
        if not table_match:
            return {}

        fields: dict[str, str] = {}
        for row_html in re.findall(r"<tr>(.*?)</tr>", table_match.group(1), flags=re.S):
            cells = re.findall(r"<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>", row_html, flags=re.S)
            for label_html, value_html in cells:
                label = self._clean_text(label_html)
                value = self._clean_text(value_html)
                if label:
                    fields[label] = value
        return fields

    def _extract_simple_table_fields(self, html: str) -> dict[str, str]:
        table_match = re.search(r'<table class="table table-B mb10 ta-lt">(.*?)</table>', html, flags=re.S)
        if not table_match:
            return {}

        fields: dict[str, str] = {}
        for row_html in re.findall(r"<tr[^>]*>(.*?)</tr>", table_match.group(1), flags=re.S):
            cells = re.findall(r"<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>", row_html, flags=re.S)
            for label_html, value_html in cells:
                label = self._clean_text(label_html)
                value = self._clean_text(value_html)
                if label:
                    fields[label] = value
        return fields

    def _merge_sections(
        self,
        base_sections: dict[str, list[str]],
        *,
        support_target: list[str],
        support_details: list[str],
        inquiry: list[str],
    ) -> dict[str, list[str]]:
        sections = {
            "support_target": list(base_sections.get("support_target", [])),
            "support_details": list(base_sections.get("support_details", [])),
            "submission_documents": list(base_sections.get("submission_documents", [])),
            "exclusion_target": list(base_sections.get("exclusion_target", [])),
            "application_method": list(base_sections.get("application_method", [])),
            "inquiry": list(base_sections.get("inquiry", [])),
        }
        sections["support_target"] = self._dedupe_preserve_order(
            [item for item in support_target + sections["support_target"] if item]
        )
        sections["support_details"] = self._dedupe_preserve_order(
            [item for item in support_details + sections["support_details"] if item]
        )
        sections["inquiry"] = self._dedupe_preserve_order(
            [item for item in inquiry + sections["inquiry"] if item]
        )
        return sections

    def _infer_support_type(self, title: str, text: str) -> str:
        haystack = f"{title} {text}"
        if "보증" in haystack or "융자" in haystack or "자금" in haystack:
            return "금융"
        if "R&D" in haystack or "기술개발" in haystack or "실증" in haystack:
            return "R&D"
        if "입주" in haystack or "공간" in haystack:
            return "입주"
        if "멘토링" in haystack or "교육" in haystack or "컨설팅" in haystack:
            return "멘토링"
        if "투자" in haystack or "IR" in haystack:
            return "투자·정책자금"
        return "사업화"

    def _infer_founder_types(self, text: str) -> list[str]:
        candidates = [
            "예비창업자",
            "스타트업",
            "개인사업자",
            "법인",
            "청년",
            "대학생",
            "여성",
            "재창업",
            "중소기업",
            "소상공인",
        ]
        return [candidate for candidate in candidates if candidate in text]

    def _infer_startup_stages(self, text: str) -> list[str]:
        candidates = [
            "예비창업자",
            "아이디어",
            "MVP",
            "오픈준비",
            "1년 미만",
            "3년 미만",
            "5년 미만",
            "7년 이내",
            "7년 미만",
            "10년 미만",
            "매출 발생",
        ]
        return [candidate.replace(" ", "") if " " in candidate else candidate for candidate in candidates if candidate in text]

    def _split_keywordish_text(self, text: str) -> list[str]:
        tokens = re.split(r"[\s,()/\-·]+", text)
        results: list[str] = []
        for token in tokens:
            normalized = token.strip()
            if len(normalized) < 2:
                continue
            if normalized in {"그리고", "지원사업", "참여기업", "스타트업", "서울경제진흥원"}:
                continue
            results.append(normalized)
        return results[:25]

    def _extract_first(self, html: str, pattern: str, *, flags: int = 0) -> str | None:
        match = re.search(pattern, html, flags)
        if not match:
            return None
        return unescape(match.group(1)).strip()

    def _is_expired_seoul_item(self, item: dict[str, object]) -> bool:
        status_code = str(item.get("status", {}).get("code", "")).upper()
        if status_code == "DEADLINE":
            return True

        receipt_end = str(item.get("receiptEndDate", "")).replace(".0", "").strip()
        if not receipt_end:
            return False
        try:
            end_at = datetime.strptime(receipt_end[:16], "%Y-%m-%d %H:%M")
        except ValueError:
            return False
        return end_at < datetime.now()

    def _clean_text(self, value: str) -> str:
        text = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
        text = re.sub(r"</p\s*>", "\n", text, flags=re.I)
        text = re.sub(r"</div\s*>", "\n", text, flags=re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = unescape(text)
        text = text.replace("\xa0", " ")
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _dedupe_programs(self, programs: list[GrantProgram]) -> list[GrantProgram]:
        deduped: list[GrantProgram] = []
        seen: set[str] = set()
        for program in programs:
            if program.id in seen:
                continue
            seen.add(program.id)
            deduped.append(program)
        return deduped

    def _dedupe_preserve_order(self, items: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for item in items:
            lowered = item.lower()
            if lowered in seen:
                continue
            seen.add(lowered)
            result.append(item)
        return result

    def _should_fetch_gsp(self, region: str) -> bool:
        requested = region.strip()
        return not requested or requested in {"전국", "경기", "경기도"} or "경기" in requested

    def _should_fetch_seoul(self, region: str) -> bool:
        requested = region.strip()
        return not requested or requested in {"전국", "서울", "서울특별시"} or "서울" in requested

    def _get_client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                timeout=self.timeout_seconds,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (X11; Linux x86_64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/124.0 Safari/537.36"
                    ),
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Referer": self.gsp_base_url,
                },
                follow_redirects=True,
                verify=False,
            )
        return self._client
