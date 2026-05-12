from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class GrantSearchQuery:
    """Normalized inputs for grant and public program lookup."""

    business_item: str = ""
    business_type: str = ""
    founder_type: str = ""
    region: str = ""
    target_agencies: list[str] = field(default_factory=list)
    support_types: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    startup_stage: str = ""
    funding_needed_min: int | None = None
    funding_needed_max: int | None = None
    limit: int = 5


@dataclass(slots=True)
class GrantProgram:
    """Internal normalized representation of a funding program."""

    id: str
    title: str
    provider: str
    region: str
    support_type: str
    target_founder_types: list[str]
    target_stages: list[str]
    keywords: list[str]
    min_amount: int | None
    max_amount: int | None
    deadline_hint: str
    source_name: str
    source_url: str
    published_at: str = ""
    structured_sections: dict[str, list[str]] = field(default_factory=dict)
