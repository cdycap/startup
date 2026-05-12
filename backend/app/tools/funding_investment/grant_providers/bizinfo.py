from __future__ import annotations

import re
from html import unescape
from urllib.parse import parse_qs, urljoin, urlparse

import httpx

from app.core.config import settings
from app.tools.funding_investment.bizinfo_attachment_parser import BizInfoAttachmentParser
from app.tools.funding_investment.grant_providers.base import GrantDataProvider
from app.tools.funding_investment.grant_search_models import GrantProgram, GrantSearchQuery


class BizInfoProvider(GrantDataProvider):
    """Web-crawling provider for BizInfo support announcements."""

    provider_id = "bizinfo"
    source_name = "기업마당"
    source_url = "https://www.bizinfo.go.kr/"
    default_list_url = (
        "https://www.bizinfo.go.kr/sii/siia/selectSIIA200View.do"
        "?pblancId=&hashCode=09&rowsSel=6&rows=15&cpage=1&cat=&schJrsdCodeTy="
        "&schWntyAt=&schAreaDetailCodes=&schEndAt=N&orderGb=&sort=&schPblancDiv="
        "&condition=searchPblancNm&condition1=AND&preKeywords=&keyword="
    )

    def __init__(
        self,
        *,
        list_url: str | None = None,
        timeout_seconds: int | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.list_url = (list_url or settings.bizinfo_api_url or self.default_list_url).strip()
        self.timeout_seconds = timeout_seconds or settings.bizinfo_api_timeout_seconds
        self._client = client
        self._owns_client = client is None

    def __del__(self) -> None:
        if self._owns_client and self._client is not None:
            self._client.close()

    def fetch(self, query: GrantSearchQuery) -> list[GrantProgram]:
        listing_html = self._fetch_listing_html(query)
        summaries = self._parse_listing_page(listing_html, query.limit)
        programs: list[GrantProgram] = []
        for summary in summaries[: max(1, query.limit)]:
            detail_html = self._fetch_detail_html(summary["detail_url"])
            program = self._parse_detail_page(summary, detail_html)
            if program is not None:
                programs.append(program)
        return programs

    def build_list_params(self, query: GrantSearchQuery) -> dict[str, str]:
        keyword = " ".join(query.keywords).strip()
        return {
            "pblancId": "",
            "hashCode": "09",
            "rowsSel": "6",
            "rows": str(max(15, min(60, query.limit * 5))),
            "cpage": "1",
            "cat": "",
            "schJrsdCodeTy": "",
            "schWntyAt": "",
            "schAreaDetailCodes": "",
            "schEndAt": "N",
            "orderGb": "",
            "sort": "",
            "schPblancDiv": "",
            "condition": "searchPblancNm",
            "condition1": "AND",
            "preKeywords": "",
            "keyword": keyword,
        }

    def _fetch_listing_html(self, query: GrantSearchQuery) -> str:
        response = self._get_client().get(self.list_url, params=self.build_list_params(query))
        response.raise_for_status()
        return response.text

    def _fetch_detail_html(self, detail_url: str) -> str:
        response = self._get_client().get(detail_url)
        response.raise_for_status()
        return response.text

    def _parse_listing_page(self, html: str, limit: int) -> list[dict[str, str]]:
        row_pattern = re.compile(
            r"<tr>\s*<td>(?P<row_no>\d+)</td>\s*"
            r"<td>\s*(?P<category>.*?)\s*</td>\s*"
            r'<td class="txt_l">\s*<a href=\s*"(?P<href>[^"]+)"[^>]*>\s*(?P<title>.*?)\s*</a>\s*</td>\s*'
            r"<td>\s*(?P<period>.*?)\s*</td>\s*"
            r"<td>(?P<region>.*?)</td>\s*"
            r"<td>(?P<provider>.*?)</td>\s*"
            r"<td>(?P<posted_at>.*?)</td>",
            re.S,
        )
        results: list[dict[str, str]] = []
        for match in row_pattern.finditer(html):
            detail_href = unescape(match.group("href")).strip()
            detail_url = urljoin(self.source_url, detail_href)
            pblanc_id = self._extract_pblanc_id(detail_url)
            if not pblanc_id:
                continue
            results.append(
                {
                    "id": pblanc_id,
                    "title": self._clean_text(match.group("title")),
                    "category": self._clean_text(match.group("category")),
                    "period": self._clean_text(match.group("period")),
                    "region": self._clean_text(match.group("region")),
                    "provider": self._clean_text(match.group("provider")),
                    "posted_at": self._clean_text(match.group("posted_at")),
                    "detail_url": detail_url,
                }
            )
            if len(results) >= max(1, limit):
                break
        return results

    def _parse_detail_page(
        self, summary: dict[str, str], html: str
    ) -> GrantProgram | None:
        title = self._extract_first(html, r'<h2 class="title">\s*(.*?)\s*</h2>') or summary["title"]
        if not title:
            return None

        region = self._extract_labeled_text(html, "소관부처·지자체") or summary["region"] or "전국"
        provider = self._extract_labeled_text(html, "사업수행기관") or summary["provider"]
        deadline_hint = self._extract_labeled_text(html, "신청기간") or summary["period"]
        overview_html = self._extract_labeled_html(html, "사업개요")
        apply_method = self._extract_labeled_text(html, "사업신청 방법")
        contact = self._extract_labeled_text(html, "문의처")
        hashtags = self._extract_hashtags(html)
        overview_text = self._clean_text(overview_html)
        target_lines = self._extract_bullet_lines(overview_html)
        attachment_result = BizInfoAttachmentParser(self._get_client()).parse_from_detail_html(html)
        attachment_text = attachment_result.text
        attachment_sections = attachment_result.sections
        source_url = (
            attachment_result.selected_attachment.url
            if attachment_result.selected_attachment is not None
            else self._extract_attachment_url(html) or summary["detail_url"]
        )
        combined_text = " ".join(part for part in [overview_text, attachment_text] if part)
        support_target_lines = target_lines + attachment_sections["support_target"]
        support_detail_lines = attachment_sections["support_details"]
        document_lines = attachment_sections["submission_documents"]
        exclusion_lines = attachment_sections["exclusion_target"]
        application_lines = attachment_sections["application_method"]
        inquiry_lines = attachment_sections["inquiry"]

        keywords: list[str] = []
        keywords.extend(hashtags)
        keywords.extend(support_target_lines)
        keywords.extend(support_detail_lines)
        keywords.extend(document_lines)
        keywords.extend(exclusion_lines)
        keywords.extend(self._split_keywordish_text(combined_text))
        if apply_method:
            keywords.append(apply_method)
        if contact:
            keywords.append(contact)
        keywords.extend(application_lines)
        keywords.extend(inquiry_lines)
        if summary["category"]:
            keywords.append(summary["category"])
        if region:
            keywords.append(region)
        if attachment_result.selected_attachment is not None:
            keywords.append(attachment_result.selected_attachment.name)

        return GrantProgram(
            id=summary["id"],
            title=title,
            provider=provider or "기업마당",
            region=region,
            support_type=summary["category"] or self._infer_support_type(combined_text),
            target_founder_types=self._infer_founder_types(support_target_lines, combined_text),
            target_stages=self._infer_startup_stages(support_target_lines, combined_text),
            keywords=self._dedupe_preserve_order(keywords),
            min_amount=None,
            max_amount=None,
            deadline_hint=deadline_hint or "원문 공고 확인 필요",
            source_name=self.source_name,
            source_url=source_url,
            published_at=summary["posted_at"],
            structured_sections=attachment_sections,
        )

    def _extract_labeled_text(self, html: str, label: str) -> str:
        return self._clean_text(self._extract_labeled_html(html, label))

    def _extract_labeled_html(self, html: str, label: str) -> str:
        pattern = (
            r'<span class="s_title">\s*'
            + re.escape(label)
            + r'\s*</span>\s*<div class="txt">\s*(.*?)\s*</div>'
        )
        return self._extract_first(html, pattern, flags=re.S) or ""

    def _extract_first(self, html: str, pattern: str, *, flags: int = 0) -> str | None:
        match = re.search(pattern, html, flags)
        if not match:
            return None
        return unescape(match.group(1)).strip()

    def _extract_pblanc_id(self, detail_url: str) -> str:
        query = parse_qs(urlparse(detail_url).query)
        return query.get("pblancId", [""])[0].strip()

    def _extract_hashtags(self, html: str) -> list[str]:
        tags = re.findall(r"<span[^>]*>#(.*?)</span>", html, re.S)
        return [self._clean_text(tag) for tag in tags if self._clean_text(tag)]

    def _extract_attachment_url(self, html: str) -> str | None:
        match = re.search(r'href="(/cmm/fms/fileDown\.do\?atchFileId=[^"]+)"', html)
        if not match:
            return None
        return urljoin(self.source_url, unescape(match.group(1)))

    def _extract_bullet_lines(self, html_fragment: str) -> list[str]:
        text = self._clean_text(html_fragment)
        if "☞" not in text:
            return []
        return [part.strip() for part in text.split("☞") if part.strip()]

    def _infer_support_type(self, overview_text: str) -> str:
        if "융자" in overview_text or "자금" in overview_text:
            return "금융"
        if "멘토링" in overview_text or "컨설팅" in overview_text or "교육" in overview_text:
            return "멘토링"
        if "기술개발" in overview_text or "R&D" in overview_text:
            return "R&D"
        return "사업화"

    def _infer_founder_types(self, target_lines: list[str], overview_text: str) -> list[str]:
        haystack = " ".join(target_lines) + " " + overview_text
        candidates = [
            "예비창업자",
            "개인사업자",
            "법인",
            "소상공인",
            "중소기업",
            "일반인",
            "대학생",
            "청소년",
        ]
        return [candidate for candidate in candidates if candidate in haystack]

    def _infer_startup_stages(self, target_lines: list[str], overview_text: str) -> list[str]:
        haystack = " ".join(target_lines) + " " + overview_text
        candidates = [
            "아이디어",
            "예비창업자",
            "오픈준비",
            "MVP",
            "1년미만",
            "3년미만",
            "5년미만",
            "7년미만",
            "매출 발생",
        ]
        return [candidate for candidate in candidates if candidate in haystack]

    def _split_keywordish_text(self, text: str) -> list[str]:
        tokens = re.split(r"[\s,()/\-]+", text)
        results: list[str] = []
        for token in tokens:
            normalized = token.strip()
            if len(normalized) < 2:
                continue
            if normalized in {"그리고", "통해", "다음과", "같이", "많은", "관심과", "참여"}:
                continue
            results.append(normalized)
        return results[:20]

    def _clean_text(self, value: str) -> str:
        text = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
        text = re.sub(r"</p\s*>", "\n", text, flags=re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = unescape(text)
        text = text.replace("\xa0", " ")
        text = re.sub(r"\s+", " ", text)
        return text.strip()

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

    def _get_client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                timeout=self.timeout_seconds,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (X11; Linux x86_64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/124.0 Safari/537.36"
                    )
                },
                follow_redirects=True,
            )
        return self._client
