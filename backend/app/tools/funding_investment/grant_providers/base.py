from __future__ import annotations

from abc import ABC, abstractmethod

from app.tools.funding_investment.grant_search_models import GrantProgram, GrantSearchQuery


class GrantDataProvider(ABC):
    """Base interface for all grant data providers."""

    provider_id: str

    @abstractmethod
    def fetch(self, query: GrantSearchQuery) -> list[GrantProgram]:
        raise NotImplementedError
