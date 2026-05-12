from dataclasses import dataclass

from app.tools.law_open_api_client import (
    LawOpenApiClient,
    LawOpenApiClientError,
    LawSearchItem,
)


@dataclass(frozen=True)
class LawReferenceCheck:
    query: str
    checked: bool
    law_id: str | None
    law_name: str | None
    ministry: str | None
    effective_date: str | None
    detail: str


def lookup_law_reference(
    query: str,
    *,
    client: LawOpenApiClient | None = None,
) -> LawReferenceCheck:
    query = str(query).strip()
    if not query:
        return LawReferenceCheck(
            query=query,
            checked=False,
            law_id=None,
            law_name=None,
            ministry=None,
            effective_date=None,
            detail="법령명 검색어가 없어 국가법령정보 조회를 수행하지 않았습니다.",
        )

    law_client = client or LawOpenApiClient()
    try:
        result = law_client.search_laws(query, display=20)
    except LawOpenApiClientError as exc:
        return LawReferenceCheck(
            query=query,
            checked=False,
            law_id=None,
            law_name=None,
            ministry=None,
            effective_date=None,
            detail=f"국가법령정보 법령 검색에 실패했습니다: {exc}",
        )

    item = _best_match(query, result.items)
    if item is None:
        return LawReferenceCheck(
            query=query,
            checked=True,
            law_id=None,
            law_name=None,
            ministry=None,
            effective_date=None,
            detail=f"국가법령정보에서 '{query}'와 일치하는 법령을 찾지 못했습니다.",
        )

    return LawReferenceCheck(
        query=query,
        checked=True,
        law_id=item.law_id,
        law_name=item.law_name,
        ministry=item.ministry,
        effective_date=item.effective_date,
        detail=_law_reference_detail(item.law_name, item.ministry, item.effective_date),
    )


def _best_match(query: str, items: list[LawSearchItem]) -> LawSearchItem | None:
    exact_matches = [item for item in items if item.law_name == query]
    if exact_matches:
        return exact_matches[0]
    partial_matches = [
        item
        for item in items
        if query in str(item.law_name or "") or str(item.law_name or "") in query
    ]
    if partial_matches:
        return partial_matches[0]
    return items[0] if items else None


def _law_reference_detail(
    law_name: str | None,
    ministry: str | None,
    effective_date: str | None,
) -> str:
    details = ["국가법령정보 검색 결과"]
    if law_name:
        details.append(f"법령명: {law_name}")
    if ministry:
        details.append(f"소관부처: {ministry}")
    if effective_date:
        details.append(f"시행일자: {effective_date}")
    return ", ".join(details)
