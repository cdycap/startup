from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime

from app.core.config import settings
from app.tools.funding_investment.grant_providers.base import GrantDataProvider
from app.tools.funding_investment.grant_providers.bizinfo import BizInfoProvider
from app.tools.funding_investment.grant_providers.kstartup import KStartupProvider
from app.tools.funding_investment.grant_providers.regional_platform import RegionalPlatformProvider
from app.tools.funding_investment.grant_providers.sample import SampleGrantProvider
from app.tools.funding_investment.grant_search_models import GrantProgram, GrantSearchQuery


def build_grant_query(
    inputs: dict[str, object], *, business_type: str = "", region: str = ""
) -> GrantSearchQuery:
    """Build a normalized search query from agent request inputs."""

    support_types = _normalize_str_list(inputs.get("preferred_support_types"))
    if not support_types:
        support_types = _normalize_str_list(inputs.get("support_categories"))

    keywords = _normalize_str_list(inputs.get("industry_keywords"))
    if not keywords:
        keywords = _normalize_str_list(inputs.get("monitor_keywords"))
    if business_type:
        keywords.append(str(business_type))
    if inputs.get("business_item"):
        keywords.append(str(inputs["business_item"]))

    return GrantSearchQuery(
        business_item=str(inputs.get("business_item", "")),
        business_type=business_type,
        founder_type=str(inputs.get("founder_type", "")),
        region=str(inputs.get("target_region") or region or ""),
        target_agencies=_normalize_str_list(inputs.get("target_agencies")),
        support_types=support_types,
        keywords=_dedupe_preserve_order(keywords),
        startup_stage=str(inputs.get("startup_stage_detail", "")),
        funding_needed_min=_coerce_int(inputs.get("funding_needed_min")),
        funding_needed_max=_coerce_int(inputs.get("funding_needed_max")),
        limit=_coerce_int(inputs.get("search_limit")) or 5,
    )


def search_grants(query: GrantSearchQuery) -> dict[str, object]:
    """
    Search the local sample catalog and return normalized results.

    This is an offline skeleton implementation. It is intentionally built so the
    funding domain manager can call one function today and swap the data source
    later without changing its own filtering contract.
    """

    providers = get_grant_providers(query)
    catalog = _collect_programs(query, providers)
    scored_programs = []
    for catalog_item in catalog:
        program = catalog_item["program"]
        provider_id = str(catalog_item["provider_id"])
        score, reasons = score_grant_match(program, query)
        if score <= 0:
            continue
        scored_programs.append(
            {
                "program": program,
                "provider_id": provider_id,
                "score": score,
                "match_reasons": reasons,
            }
        )

    scored_programs.sort(
        key=lambda item: (
            1 if not _is_fallback_provider(str(item["provider_id"])) else 0,
            item["score"],
            _amount_for_sort(item["program"].max_amount),
            item["program"].title,
        ),
        reverse=True,
    )
    live_items = [
        item for item in scored_programs if not _is_fallback_provider(str(item["provider_id"]))
    ]
    fallback_items = [
        item for item in scored_programs if _is_fallback_provider(str(item["provider_id"]))
    ]
    if live_items:
        limited = live_items[: max(1, query.limit)]
        if len(limited) < max(1, query.limit):
            limited.extend(fallback_items[: max(0, query.limit - len(limited))])
    else:
        limited = fallback_items[: max(1, query.limit)]

    return {
        "source": _provider_source_label(providers),
        "query": asdict(query),
        "total_matches": len(scored_programs),
        "items": [
            {
                "id": item["program"].id,
                "title": item["program"].title,
                "provider": item["program"].provider,
                "region": item["program"].region,
                "support_type": item["program"].support_type,
                "deadline_hint": item["program"].deadline_hint,
                "published_at": item["program"].published_at,
                "funding_range": {
                    "min_amount": item["program"].min_amount,
                    "max_amount": item["program"].max_amount,
                },
                "match_score": item["score"],
                "match_reasons": item["match_reasons"],
                "support_target_summary": item["program"].structured_sections.get("support_target", [])[:2],
                "exclusion_target_summary": item["program"].structured_sections.get("exclusion_target", [])[:2],
                "submission_document_count": len(
                    item["program"].structured_sections.get("submission_documents", [])
                ),
                "is_fallback": _is_fallback_provider(str(item["provider_id"])),
                "source_provider_id": str(item["provider_id"]),
                "source_name": item["program"].source_name,
                "source_url": item["program"].source_url,
            }
            for item in limited
        ],
    }


def score_grant_match(program: GrantProgram, query: GrantSearchQuery) -> tuple[int, list[str]]:
    """Score a program against the query and return score plus human-readable reasons."""

    score = 0
    reasons: list[str] = []

    if query.region:
        if _region_matches(program.region, query.region):
            score += 3
            reasons.append(f"지역 조건 일치: {query.region}")
        elif program.region != "전국":
            return 0, []

    if query.founder_type:
        if query.founder_type in program.target_founder_types:
            score += 3
            reasons.append(f"창업자 유형 일치: {query.founder_type}")
        elif _founder_type_supported_by_sections(program, query.founder_type):
            score += 2
            reasons.append(f"첨부문서 지원대상 일치: {query.founder_type}")
        elif _founder_type_explicitly_excluded(program, query.founder_type):
            return 0, []

    if query.startup_stage:
        if query.startup_stage in program.target_stages:
            score += 2
            reasons.append(f"단계 조건 일치: {query.startup_stage}")
        elif _startup_stage_supported_by_sections(program, query.startup_stage):
            score += 2
            reasons.append(f"첨부문서 단계 조건 일치: {query.startup_stage}")
        elif _startup_stage_explicitly_excluded(program, query.startup_stage):
            return 0, []

    if query.support_types:
        if program.support_type in query.support_types:
            score += 2
            reasons.append(f"지원 형태 일치: {program.support_type}")
        else:
            return 0, []

    if query.target_agencies:
        if _agency_matches(program, query.target_agencies):
            score += 2
            reasons.append(
                f"기관 조건 일치: {', '.join(_matched_agencies(program, query.target_agencies))}"
            )
        else:
            return 0, []

    keyword_hits = _keyword_hits(program.keywords, query.keywords)
    if keyword_hits:
        score += min(4, len(keyword_hits))
        reasons.append(f"키워드 일치: {', '.join(keyword_hits)}")

    section_keyword_hits = _section_keyword_hits(program, query.keywords)
    if section_keyword_hits:
        score += min(3, len(section_keyword_hits))
        reasons.append(f"첨부문서 키워드 일치: {', '.join(section_keyword_hits)}")

    if _amount_matches(program, query):
        score += 2
        reasons.append("희망 자금 범위와 겹침")

    if program.structured_sections.get("submission_documents"):
        score += 1
        reasons.append("첨부문서에서 제출서류 확인 가능")

    return score, reasons


def get_grant_providers(query: GrantSearchQuery | None = None) -> list[GrantDataProvider]:
    """
    Registry entrypoint for grant data providers.

    Live providers such as K-Startup are added only after their network fetch
    and source freshness handling are fully wired. Until then, the sample
    catalog remains the default provider to keep evidence labels accurate.
    """

    providers: list[GrantDataProvider] = []

    kstartup_provider = KStartupProvider()
    if kstartup_provider.api_key and kstartup_provider.api_url:
        providers.append(kstartup_provider)

    if settings.bizinfo_api_url:
        bizinfo_provider = BizInfoProvider()
        providers.append(bizinfo_provider)

    if settings.regional_platform_enabled and _should_include_regional_provider(query):
        providers.append(RegionalPlatformProvider())

    if settings.enable_sample_provider:
        providers.append(SampleGrantProvider())
    return providers


def _should_include_regional_provider(query: GrantSearchQuery | None) -> bool:
    if query is None:
        return False
    requested_region = query.region.strip()
    if not requested_region:
        return False
    return requested_region not in {"전국"}


def _collect_programs(
    query: GrantSearchQuery, providers: list[GrantDataProvider]
) -> list[dict[str, object]]:
    seen_ids: set[str] = set()
    programs: list[dict[str, object]] = []
    for provider in providers:
        for program in provider.fetch(query):
            if program.id in seen_ids:
                continue
            seen_ids.add(program.id)
            programs.append({"program": program, "provider_id": provider.provider_id})
    return programs


def _provider_source_label(providers: list[GrantDataProvider]) -> str:
    if not providers:
        return "none"
    provider_ids = [provider.provider_id for provider in providers]
    return ",".join(provider_ids)


def _is_fallback_provider(provider_id: str) -> bool:
    return provider_id == "sample_catalog"


def _normalize_str_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        lowered = item.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        result.append(item)
    return result


def _coerce_int(value: object) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _region_matches(program_region: str, requested_region: str) -> bool:
    requested = requested_region.strip()
    if not requested:
        return True
    if program_region == "전국":
        return True
    return program_region in requested or requested in program_region


def _keyword_hits(program_keywords: list[str], query_keywords: list[str]) -> list[str]:
    if not query_keywords:
        return []
    hits = []
    haystack = " ".join(program_keywords).lower()
    for keyword in query_keywords:
        normalized = keyword.strip().lower()
        if normalized and normalized in haystack:
            hits.append(keyword)
    return _dedupe_preserve_order(hits)


def _section_keyword_hits(program: GrantProgram, query_keywords: list[str]) -> list[str]:
    if not query_keywords:
        return []
    fields = []
    for key in ("support_target", "support_details", "submission_documents"):
        fields.extend(program.structured_sections.get(key, []))
    haystack = " ".join(fields).lower()
    hits = []
    for keyword in query_keywords:
        normalized = keyword.strip().lower()
        if normalized and normalized in haystack:
            hits.append(keyword)
    return _dedupe_preserve_order(hits)


def _founder_type_supported_by_sections(program: GrantProgram, founder_type: str) -> bool:
    fields = program.structured_sections.get("support_target", [])
    haystack = " ".join(fields)
    return founder_type in haystack


def _startup_stage_supported_by_sections(program: GrantProgram, startup_stage: str) -> bool:
    fields = program.structured_sections.get("support_target", []) + program.structured_sections.get(
        "support_details", []
    )
    haystack = _normalize_compact_text(" ".join(fields))
    return _normalize_compact_text(startup_stage) in haystack


def _founder_type_explicitly_excluded(program: GrantProgram, founder_type: str) -> bool:
    exclusion_text = " ".join(program.structured_sections.get("exclusion_target", []))
    return bool(exclusion_text) and founder_type in exclusion_text


def _startup_stage_explicitly_excluded(program: GrantProgram, startup_stage: str) -> bool:
    exclusion_text = _normalize_compact_text(" ".join(program.structured_sections.get("exclusion_target", [])))
    return bool(exclusion_text) and _normalize_compact_text(startup_stage) in exclusion_text


def _normalize_compact_text(value: str) -> str:
    return "".join(value.split()).lower()


def parse_date_safe(value: str) -> date | None:
    text = (value or "").strip()
    if not text:
        return None
    normalized = text.replace(".", "-").replace("/", "-")
    for candidate in (normalized, normalized.replace(" ", "")):
        for fmt in ("%Y-%m-%d", "%Y%m%d"):
            try:
                return datetime.strptime(candidate, fmt).date()
            except ValueError:
                continue
    return None


def _amount_matches(program: GrantProgram, query: GrantSearchQuery) -> bool:
    if query.funding_needed_min is None and query.funding_needed_max is None:
        return False
    query_min = query.funding_needed_min or 0
    query_max = query.funding_needed_max or query.funding_needed_min or 0
    program_min = program.min_amount or 0
    program_max = program.max_amount or 10**18
    return not (query_max < program_min or query_min > program_max)


def _amount_for_sort(value: int | None) -> int:
    return value or 0


def _agency_matches(program: GrantProgram, target_agencies: list[str]) -> bool:
    provider_text = f"{program.provider} {program.source_name} {program.title}".lower()
    return any(agency.strip().lower() in provider_text for agency in target_agencies if agency.strip())


def _matched_agencies(program: GrantProgram, target_agencies: list[str]) -> list[str]:
    provider_text = f"{program.provider} {program.source_name} {program.title}".lower()
    matched = [
        agency
        for agency in target_agencies
        if agency.strip() and agency.strip().lower() in provider_text
    ]
    return _dedupe_preserve_order(matched)
