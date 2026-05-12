from __future__ import annotations

import re
from dataclasses import dataclass
from html import unescape
from io import BytesIO
import os
import tempfile
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

import httpx
from hwp5.hwp5txt import TextTransform
from hwp5.xmlmodel import Hwp5File
from pypdf import PdfReader
from contextlib import closing


@dataclass(slots=True)
class BizInfoAttachment:
    name: str
    url: str
    extension: str
    source_kind: str


@dataclass(slots=True)
class BizInfoAttachmentParseResult:
    text: str
    selected_attachment: BizInfoAttachment | None
    attachments: list[BizInfoAttachment]
    sections: dict[str, list[str]]
    note: str = ""


class BizInfoAttachmentParser:
    """Parse BizInfo attachment files into plain text when possible."""

    _PREFERRED_NAME_KEYWORDS = (
        "공고",
        "안내",
        "모집",
        "사업계획",
        "요강",
    )
    _EXCLUDED_NAME_KEYWORDS = (
        "신청서",
        "양식",
        "동의서",
    )

    def __init__(self, client: httpx.Client, *, base_url: str = "https://www.bizinfo.go.kr") -> None:
        self.client = client
        self.base_url = base_url.rstrip("/")

    def parse_from_detail_html(self, html: str) -> BizInfoAttachmentParseResult:
        attachments = self.extract_attachments(html)
        if not attachments:
            return BizInfoAttachmentParseResult(
                text="",
                selected_attachment=None,
                attachments=[],
                sections=self._empty_sections(),
            )

        candidates = self._rank_attachments(attachments)
        for candidate in candidates:
            text = self._download_and_parse(candidate)
            if text:
                return BizInfoAttachmentParseResult(
                    text=text,
                    selected_attachment=candidate,
                    attachments=attachments,
                    sections=self._extract_sections(text),
                )

        return BizInfoAttachmentParseResult(
            text="",
            selected_attachment=candidates[0] if candidates else attachments[0],
            attachments=attachments,
            sections=self._empty_sections(),
            note="첨부문서를 찾았지만 현재 파싱 가능한 텍스트를 추출하지 못했습니다.",
        )

    def extract_attachments(self, html: str) -> list[BizInfoAttachment]:
        attachments: list[BizInfoAttachment] = []

        for path, name in re.findall(
            r"fileBlank\('([^']+)',\s*'([^']+)'\)", html, flags=re.S
        ):
            attachment = self._make_attachment(path, name, source_kind="direct_view")
            if attachment is not None:
                attachments.append(attachment)

        for path, name in re.findall(
            r"fileLoad\('([^']+)',\s*'([^']+)'\)", html, flags=re.S
        ):
            attachment = self._make_attachment(path, name, source_kind="inline_view")
            if attachment is not None:
                attachments.append(attachment)

        for href, name in re.findall(
            r'href="(/cmm/fms/fileDown\.do\?atchFileId=[^"]+)"[^>]*title="첨부파일\s+([^"]+)\s+다운로드"',
            html,
            flags=re.S,
        ):
            attachment = self._make_attachment(href, name, source_kind="download")
            if attachment is not None:
                attachments.append(attachment)

        for anchor_html in re.findall(r"<a[^>]+data-fileFn=[^>]+>", html, flags=re.I | re.S):
            href_match = re.search(r'data-href="([^"]+)"', anchor_html)
            name_match = re.search(r'data-fileFn="([^"]+)"', anchor_html)
            if not href_match or not name_match:
                continue
            attachment = self._make_attachment(
                href_match.group(1),
                name_match.group(1),
                source_kind="data_href_download",
            )
            if attachment is not None:
                attachments.append(attachment)

        for href, name in re.findall(
            r'href="(/api/common/download\?attachFilePath=[^"]+)"[^>]*>\s*([^<]+?\.(?:pdf|hwpx|hwp))\s*</a>',
            html,
            flags=re.I | re.S,
        ):
            attachment = self._make_attachment(href, name, source_kind="download")
            if attachment is not None:
                attachments.append(attachment)

        deduped: list[BizInfoAttachment] = []
        seen: set[tuple[str, str]] = set()
        for attachment in attachments:
            key = (attachment.url, attachment.name)
            if key in seen:
                continue
            seen.add(key)
            deduped.append(attachment)
        return deduped

    def _make_attachment(self, raw_path: str, raw_name: str, *, source_kind: str) -> BizInfoAttachment | None:
        path = unescape(raw_path).replace("' + '/' + '", "/")
        path = path.replace("'", "").replace(" ", "")
        name = unescape(raw_name).strip()
        extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if extension not in {"pdf", "hwpx", "hwp"}:
            return None
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        return BizInfoAttachment(
            name=name,
            url=url,
            extension=extension,
            source_kind=source_kind,
        )

    def _download_and_parse(self, attachment: BizInfoAttachment) -> str:
        response = self.client.get(attachment.url)
        response.raise_for_status()
        data = response.content

        if attachment.extension == "pdf":
            return self._parse_pdf_bytes(data)
        if attachment.extension == "hwpx":
            return self._parse_hwpx_bytes(data)
        if attachment.extension == "hwp":
            return self._parse_hwp_bytes(data)
        return ""

    def _parse_pdf_bytes(self, data: bytes) -> str:
        try:
            reader = PdfReader(BytesIO(data))
        except Exception:
            return ""

        pages: list[str] = []
        for page in reader.pages:
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            if text.strip():
                pages.append(text)
        return self._normalize_text("\n".join(pages))

    def _parse_hwpx_bytes(self, data: bytes) -> str:
        try:
            with ZipFile(BytesIO(data)) as archive:
                xml_names = [
                    name
                    for name in archive.namelist()
                    if name.lower().endswith(".xml")
                    and (
                        "section" in name.lower()
                        or "content" in name.lower()
                        or "header" not in name.lower()
                    )
                ]
                texts: list[str] = []
                for name in xml_names:
                    try:
                        root = ElementTree.fromstring(archive.read(name))
                    except (ElementTree.ParseError, KeyError):
                        continue
                    for element in root.iter():
                        if element.text and element.text.strip():
                            texts.append(element.text.strip())
                return self._normalize_text("\n".join(texts))
        except BadZipFile:
            return ""

    def _parse_hwp_bytes(self, data: bytes) -> str:
        temp_path = ""
        try:
            with tempfile.NamedTemporaryFile(suffix=".hwp", delete=False) as temp_file:
                temp_file.write(data)
                temp_path = temp_file.name

            transform = TextTransform().transform_hwp5_to_text
            output = BytesIO()
            with closing(Hwp5File(temp_path)) as hwp_file:
                transform(hwp_file, output)
            return self._normalize_text(output.getvalue().decode("utf-8", errors="ignore"))
        except Exception:
            return ""
        finally:
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)

    def _normalize_text(self, text: str) -> str:
        normalized = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
        lines = []
        for raw_line in normalized.split("\n"):
            line = re.sub(r"\s+", " ", raw_line).strip()
            if line:
                lines.append(line)
        return "\n".join(lines)

    def _extract_sections(self, text: str) -> dict[str, list[str]]:
        sections = self._empty_sections()
        heading_aliases = {
            "support_target": ["지원대상", "신청대상", "모집대상", "참가대상", "지원 자격"],
            "support_details": ["지원내용", "지원사항", "지원혜택", "지원규모", "지원조건"],
            "submission_documents": ["제출서류", "신청서류", "구비서류", "제출자료"],
            "exclusion_target": ["지원제외", "제외대상", "신청제외", "참여제외", "지원 제외대상"],
            "application_method": ["신청방법", "접수방법", "신청 및 접수방법", "접수 절차"],
            "inquiry": ["문의처", "문의", "연락처"],
        }

        current_section: str | None = None
        for line in text.splitlines():
            matched_section, remainder = self._match_heading_line(line, heading_aliases)
            if matched_section is not None:
                current_section = matched_section
                if remainder:
                    sections[current_section].append(remainder)
                continue

            if current_section is not None:
                sections[current_section].append(line)

        for key, items in sections.items():
            sections[key] = self._dedupe_preserve_order(
                [self._clean_section_item(item) for item in items if self._clean_section_item(item)]
            )

        return sections

    def _match_heading_line(
        self, line: str, heading_aliases: dict[str, list[str]]
    ) -> tuple[str | None, str]:
        normalized = line.strip()
        for section_key, aliases in heading_aliases.items():
            for alias in aliases:
                pattern = r"^(?:\d+[.)]\s*)?(?:\[.*?\]\s*)?" + re.escape(alias) + r"\s*[:：\-]?\s*(.*)$"
                match = re.match(pattern, normalized)
                if match:
                    return section_key, match.group(1).strip()
        return None, ""

    def _clean_section_item(self, item: str) -> str:
        cleaned = item.strip(" -\t")
        cleaned = re.sub(r"^[○●■□▪•☞]+\s*", "", cleaned)
        return cleaned.strip()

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

    def _empty_sections(self) -> dict[str, list[str]]:
        return {
            "support_target": [],
            "support_details": [],
            "submission_documents": [],
            "exclusion_target": [],
            "application_method": [],
            "inquiry": [],
        }

    def _rank_attachments(self, attachments: list[BizInfoAttachment]) -> list[BizInfoAttachment]:
        filtered = [attachment for attachment in attachments if not self._is_excluded_attachment(attachment)]
        candidates = filtered or attachments
        extension_priority = {"pdf": 0, "hwpx": 1, "hwp": 2}
        return sorted(
            candidates,
            key=lambda attachment: (
                0 if self._is_preferred_attachment(attachment) else 1,
                extension_priority.get(attachment.extension, 9),
                attachment.name,
            ),
        )

    def _is_preferred_attachment(self, attachment: BizInfoAttachment) -> bool:
        lowered = attachment.name.lower()
        return any(keyword in lowered for keyword in self._PREFERRED_NAME_KEYWORDS)

    def _is_excluded_attachment(self, attachment: BizInfoAttachment) -> bool:
        lowered = attachment.name.lower()
        return any(keyword in lowered for keyword in self._EXCLUDED_NAME_KEYWORDS)
