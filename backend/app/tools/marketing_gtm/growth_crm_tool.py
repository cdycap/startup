import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any


MARKETING_GTM_SUBAGENT_DIR = (
    Path(__file__).resolve().parents[2] / "agents" / "subagents" / "marketing_gtm"
)
PLAYBOOK_DIR = MARKETING_GTM_SUBAGENT_DIR / "playbooks"
GROWTH_CRM_PLAYBOOK = "growth_crm_profiles.json"


@dataclass(frozen=True)
class CrmProfile:
    profile_id: str
    label: str
    funnel_steps: tuple[str, ...]
    retention_loop: tuple[str, ...]
    message_channels: tuple[str, ...]
    review_strategy: str
    coupon_strategy: str
    primary_metric: str
    risk_note: str


@lru_cache
def load_growth_crm_playbook() -> dict[str, Any]:
    path = PLAYBOOK_DIR / GROWTH_CRM_PLAYBOOK
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def select_crm_profile(context: dict[str, Any]) -> CrmProfile:
    playbook = load_growth_crm_playbook()
    profile_id = classify_crm_profile(context, playbook)
    return build_crm_profile(profile_id, playbook["profiles"][profile_id])


def classify_crm_profile(
    context: dict[str, Any], playbook: dict[str, Any] | None = None
) -> str:
    playbook = playbook or load_growth_crm_playbook()
    text = " ".join(str(value) for value in context.values()).lower()
    for profile_id, profile in playbook["profiles"].items():
        keywords = [str(keyword).lower() for keyword in profile.get("keywords", [])]
        if any(keyword in text for keyword in keywords):
            return str(profile_id)
    return str(playbook.get("default_profile_id") or "service")


def build_crm_profile(profile_id: str, data: dict[str, Any]) -> CrmProfile:
    return CrmProfile(
        profile_id=profile_id,
        label=str(data["label"]),
        funnel_steps=tuple(str(item) for item in data["funnel_steps"]),
        retention_loop=tuple(str(item) for item in data["retention_loop"]),
        message_channels=tuple(str(item) for item in data["message_channels"]),
        review_strategy=str(data["review_strategy"]),
        coupon_strategy=str(data["coupon_strategy"]),
        primary_metric=str(data["primary_metric"]),
        risk_note=str(data["risk_note"]),
    )


def build_funnel_plan(context: dict[str, Any], profile: CrmProfile) -> str:
    return (
        f"관리할 퍼널 단계: {context['funnel_stage']}\n"
        f"권장 퍼널: {format_list(list(profile.funnel_steps))}\n"
        f"핵심 지표: {profile.primary_metric}\n"
        f"리텐션 목표: {context['retention_goal']}"
    )


def build_retention_plan(context: dict[str, Any], profile: CrmProfile) -> str:
    return (
        f"재방문 루프: {format_list(list(profile.retention_loop))}\n"
        f"리뷰 전략: {profile.review_strategy}\n"
        f"입력된 리뷰 목표: {context['review_goal']}"
    )


def build_message_plan(context: dict[str, Any], profile: CrmProfile) -> str:
    channel = context["crm_channel"]
    timing = context["message_timing"]
    coupon = context["coupon_offer"]
    return (
        f"우선 채널: {channel}\n"
        f"권장 채널 후보: {format_list(list(profile.message_channels))}\n"
        f"발송 시점: {timing}\n"
        f"혜택/쿠폰: {coupon}\n"
        "메시지는 정보성 안내, 리뷰 요청, 혜택 안내, 재방문 유도 목적을 분리해 작성합니다."
    )


def build_privacy_plan(context: dict[str, Any]) -> str:
    personal_data = context["personal_data_used"]
    data_text = (
        format_list(personal_data) if personal_data else "사용할 개인정보 항목 미정"
    )
    return (
        f"수신 동의 상태: {context['consent_status']}\n"
        f"사용 예정 개인정보: {data_text}\n"
        "CRM 발송 전 개인정보 수집·이용 목적, 마케팅 수신 동의, 보관 기간, 위탁 발송 여부, 수신 거부 방법을 확인해야 합니다. "
        "다음 단계는 legal_compliance_privacy_pipa 에이전트 handoff입니다."
    )


def normalize_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, tuple):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [item.strip() for item in value.split(",") if item.strip()]
    return []


def format_list(items: list[str]) -> str:
    return " / ".join(items)
