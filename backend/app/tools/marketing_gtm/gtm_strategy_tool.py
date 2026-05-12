import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any


MARKETING_GTM_SUBAGENT_DIR = (
    Path(__file__).resolve().parents[2] / "agents" / "subagents" / "marketing_gtm"
)
PLAYBOOK_DIR = MARKETING_GTM_SUBAGENT_DIR / "playbooks"
GTM_STRATEGY_PLAYBOOK = "gtm_strategy_profiles.json"


@dataclass(frozen=True)
class GtmProfile:
    profile_id: str
    label: str
    icp_focus: str
    offer_frame: str
    channels: tuple[str, ...]
    launch_sequence: tuple[str, ...]
    first_experiments: tuple[str, ...]
    risk_note: str
    handoff_agent: str


@lru_cache
def load_gtm_strategy_playbook() -> dict[str, Any]:
    path = PLAYBOOK_DIR / GTM_STRATEGY_PLAYBOOK
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def select_gtm_profile(context: dict[str, Any]) -> GtmProfile:
    playbook = load_gtm_strategy_playbook()
    profile_id = classify_gtm_profile(context, playbook)
    profiles = playbook["profiles"]
    return build_gtm_profile(profile_id, profiles[profile_id])


def classify_gtm_profile(
    context: dict[str, Any], playbook: dict[str, Any] | None = None
) -> str:
    playbook = playbook or load_gtm_strategy_playbook()
    profiles = playbook["profiles"]
    explicit = str(context.get("sales_model") or "").lower()
    if explicit in profiles:
        return explicit

    text = " ".join(str(value) for value in context.values()).lower()
    for profile_id, profile in profiles.items():
        keywords = [str(keyword).lower() for keyword in profile.get("keywords", [])]
        if any(keyword in text for keyword in keywords):
            return str(profile_id)

    if looks_like_local_offline(
        str(context.get("business_type") or ""),
        tuple(str(item) for item in playbook.get("local_offline_suffixes", [])),
    ):
        return "local_offline"
    return str(playbook.get("default_profile_id") or "professional_service")


def build_gtm_profile(profile_id: str, data: dict[str, Any]) -> GtmProfile:
    return GtmProfile(
        profile_id=profile_id,
        label=str(data["label"]),
        icp_focus=str(data["icp_focus"]),
        offer_frame=str(data["offer_frame"]),
        channels=tuple(str(item) for item in data["channels"]),
        launch_sequence=tuple(str(item) for item in data["launch_sequence"]),
        first_experiments=tuple(str(item) for item in data["first_experiments"]),
        risk_note=str(data["risk_note"]),
        handoff_agent=str(data["handoff_agent"]),
    )


def looks_like_local_offline(
    business_type: str, suffixes: tuple[str, ...] | None = None
) -> bool:
    normalized = business_type.strip()
    suffixes = suffixes or (
        "장",
        "방",
        "점",
        "샵",
        "숍",
        "관",
        "실",
        "원",
        "센터",
        "클럽",
        "라운지",
    )
    return normalized.endswith(suffixes)


def build_icp(context: dict[str, Any], profile: GtmProfile) -> str:
    customer = context["target_customer"]
    if customer != "초기 타깃 고객 미정":
        return f"{customer}. {profile.icp_focus}"
    return profile.icp_focus


def build_offer(context: dict[str, Any], profile: GtmProfile) -> str:
    offer = context["offer"]
    problem = context["problem"]
    if offer != "핵심 제안 미정":
        return f"{offer}. {profile.offer_frame}"
    if problem != "고객 문제 미정":
        return f"'{problem}'를 해결하는 제안으로 시작합니다. {profile.offer_frame}"
    return profile.offer_frame


def build_channels(context: dict[str, Any], profile: GtmProfile) -> tuple[str, ...]:
    channel = context["channel"]
    channels = list(profile.channels)
    if channel != "주요 채널 미정":
        channels.insert(0, f"사용자 입력 우선 채널: {channel}")
    return tuple(dict.fromkeys(channels))


def build_experiment_plan(context: dict[str, Any], profile: GtmProfile) -> str:
    goal = context["traction_goal"]
    goal_text = (
        f"초기 검증 목표는 '{goal}'로 둡니다."
        if goal != "초기 검증 목표 미정"
        else "초기 검증 목표는 첫 전환 행동과 반복 반응으로 정의해야 합니다."
    )
    budget = context["budget"]
    budget_text = (
        f"입력 예산은 {budget}입니다. 예산은 학습비와 성과비를 분리해 기록합니다."
        if budget
        else "예산이 없으므로 먼저 무/저비용 채널에서 메시지 반응을 확인합니다."
    )
    return (
        f"{goal_text} {budget_text}\n"
        f"첫 실험 후보: {' / '.join(profile.first_experiments)}"
    )
