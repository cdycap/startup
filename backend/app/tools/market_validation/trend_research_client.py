from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from app.tools.market_validation.trend_query_builder import TrendQueryPlan


@dataclass(frozen=True)
class TrendEvidenceItem:
    title: str
    url: str
    source_name: str
    published_at: str = ""
    trend_keywords: list[str] = field(default_factory=list)
    relevance_reason: str = ""


@dataclass(frozen=True)
class TrendResearchResult:
    query_topic: str
    accepted_evidence: list[TrendEvidenceItem] = field(default_factory=list)
    rejected_count: int = 0
    guardrails: list[str] = field(default_factory=list)


def build_trend_research_result(
    plan: TrendQueryPlan,
    raw_evidence: object,
    *,
    max_items: int = 3,
) -> TrendResearchResult:
    evidence_items = _as_evidence_list(raw_evidence)
    accepted = [
        item
        for item in evidence_items
        if _has_valid_source(item) and _matches_plan(item, plan)
    ][:max_items]
    return TrendResearchResult(
        query_topic=plan.topic,
        accepted_evidence=accepted,
        rejected_count=max(len(evidence_items) - len(accepted), 0),
        guardrails=plan.guardrails,
    )


def _as_evidence_list(raw_evidence: object) -> list[TrendEvidenceItem]:
    if not isinstance(raw_evidence, list):
        return []
    items: list[TrendEvidenceItem] = []
    for raw_item in raw_evidence:
        if not isinstance(raw_item, dict):
            continue
        title = str(raw_item.get("title") or "").strip()
        url = str(raw_item.get("url") or raw_item.get("source_url") or "").strip()
        source_name = str(raw_item.get("source_name") or "").strip()
        if not title or not url:
            continue
        items.append(
            TrendEvidenceItem(
                title=title,
                url=url,
                source_name=source_name or _source_name_from_url(url),
                published_at=str(raw_item.get("published_at") or "").strip(),
                trend_keywords=_as_list(raw_item.get("trend_keywords")),
                relevance_reason=str(raw_item.get("relevance_reason") or "").strip(),
            )
        )
    return items


def _has_valid_source(item: TrendEvidenceItem) -> bool:
    parsed = urlparse(item.url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _matches_plan(item: TrendEvidenceItem, plan: TrendQueryPlan) -> bool:
    searchable = " ".join(
        [
            item.title,
            item.source_name,
            item.relevance_reason,
            " ".join(item.trend_keywords),
        ]
    )
    topic_tokens = [
        token
        for token in plan.topic.replace("·", " ").replace("-", " ").split()
        if len(token) >= 2
    ]
    if not topic_tokens:
        return True
    return any(token in searchable for token in topic_tokens)


def _as_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    if not text:
        return []
    return [item.strip() for item in text.split(",") if item.strip()]


def _source_name_from_url(url: str) -> str:
    parsed = urlparse(url)
    return parsed.netloc or "외부 트렌드 자료"
