from app.agents.manager_routing_profiles import MANAGER_ROUTING_PROFILES
from app.agents.registry import DOMAIN_MANAGERS, SUBAGENTS
from app.agents.subagent_routing_profiles import (
    SUBAGENT_ROUTING_PROFILE_MODULES,
    SUBAGENT_ROUTING_PROFILES,
)


def test_registry_counts() -> None:
    assert len(DOMAIN_MANAGERS) == 12
    assert len(SUBAGENTS) == 58


def test_routing_profiles_match_official_registry() -> None:
    manager_ids = {manager["id"] for manager in DOMAIN_MANAGERS}
    subagent_ids = {subagent["id"] for subagent in SUBAGENTS}

    assert set(MANAGER_ROUTING_PROFILES) == manager_ids
    assert set(SUBAGENT_ROUTING_PROFILES) == subagent_ids
    assert set(SUBAGENT_ROUTING_PROFILE_MODULES) == manager_ids
