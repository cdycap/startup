import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any


MARKETING_GTM_SUBAGENT_DIR = (
    Path(__file__).resolve().parents[2] / "agents" / "subagents" / "marketing_gtm"
)
PLAYBOOK_DIR = MARKETING_GTM_SUBAGENT_DIR / "playbooks"
PERFORMANCE_MARKETING_PLAYBOOK = "performance_marketing_profiles.json"


@dataclass(frozen=True)
class ChannelProfile:
    channel_id: str
    label: str
    fit: str
    primary_event: str
    landing_focus: str
    experiment_hint: str
    risk_note: str


@lru_cache
def load_performance_marketing_playbook() -> dict[str, Any]:
    path = PLAYBOOK_DIR / PERFORMANCE_MARKETING_PLAYBOOK
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def select_channel_profile(context: dict[str, Any]) -> ChannelProfile:
    playbook = load_performance_marketing_playbook()
    channel_id = classify_channel(context, playbook)
    return build_channel_profile(channel_id, playbook["profiles"][channel_id])


def classify_channel(
    context: dict[str, Any], playbook: dict[str, Any] | None = None
) -> str:
    playbook = playbook or load_performance_marketing_playbook()
    text = " ".join(str(value) for value in context.values()).lower()
    profiles = playbook["profiles"]
    channel_ids = playbook.get("classification_order") or profiles.keys()
    for channel_id in channel_ids:
        profile = profiles[str(channel_id)]
        keywords = [str(keyword).lower() for keyword in profile.get("keywords", [])]
        if any(keyword in text for keyword in keywords):
            return str(channel_id)
    return str(playbook.get("default_channel_id") or "search")


def build_channel_profile(channel_id: str, data: dict[str, Any]) -> ChannelProfile:
    return ChannelProfile(
        channel_id=channel_id,
        label=str(data["label"]),
        fit=str(data["fit"]),
        primary_event=str(data["primary_event"]),
        landing_focus=str(data["landing_focus"]),
        experiment_hint=str(data["experiment_hint"]),
        risk_note=str(data["risk_note"]),
    )


def build_budget_plan(context: dict[str, Any]) -> str:
    budget = context["monthly_ad_budget"]
    duration = context["experiment_duration_days"]
    if not budget:
        return (
            "월 광고 예산이 비어 있습니다. 첫 실험은 최소 예산 상한을 먼저 정하고 "
            "학습비/성과비/예비비를 분리해 기록합니다."
        )
    learning_budget = round(budget * 0.5)
    scale_budget = round(budget * 0.35)
    reserve_budget = budget - learning_budget - scale_budget
    daily_cap = round(budget / 30)
    experiment_budget = round(daily_cap * duration)
    return (
        f"월 예산 {format_money(budget)} 기준으로 학습비 {format_money(learning_budget)}, "
        f"성과 확장비 {format_money(scale_budget)}, 예비비 {format_money(reserve_budget)}로 나눕니다. "
        f"일 예산 상한은 약 {format_money(daily_cap)}, 첫 {duration}일 실험 예산은 "
        f"약 {format_money(experiment_budget)}입니다."
    )


def build_cac_plan(context: dict[str, Any]) -> str:
    target_cac = context["target_cac"]
    average_order_value = context["average_order_value"]
    margin_rate = context["gross_margin_rate"]
    budget = context["monthly_ad_budget"]
    parts: list[str] = []
    if target_cac:
        parts.append(f"목표 CAC는 {format_money(target_cac)}입니다.")
        if budget:
            parts.append(
                f"월 예산 기준 목표 CAC를 만족하려면 월 최소 {budget // target_cac}건의 전환이 필요합니다."
            )
    else:
        parts.append(
            "목표 CAC가 비어 있어 첫 실험에서는 실제 CAC 관측을 우선 목표로 둡니다."
        )

    if average_order_value and margin_rate:
        max_cac = round(average_order_value * margin_rate)
        parts.append(
            f"객단가 {format_money(average_order_value)}와 이익률 {margin_rate:.0%} 기준 단순 허용 CAC는 "
            f"약 {format_money(max_cac)}입니다."
        )
    elif average_order_value:
        parts.append(
            "객단가는 입력됐지만 이익률이 없어 허용 CAC를 계산하지 않았습니다."
        )
    else:
        parts.append(
            "객단가 또는 계약 금액이 없으면 CAC가 감당 가능한지 판단하기 어렵습니다."
        )
    return " ".join(parts)


def build_conversion_events(
    context: dict[str, Any], profile: ChannelProfile
) -> str:
    tracking_events = context["tracking_events"]
    base_events = [
        "랜딩 방문",
        "핵심 CTA 클릭",
        context["conversion_goal"],
        "후속 품질 이벤트",
    ]
    if tracking_events:
        event_text = f"입력된 이벤트: {format_list(tracking_events)}"
    else:
        event_text = f"권장 이벤트: {format_list(base_events)}"
    return (
        f"{event_text}\n"
        f"채널 기준 주요 흐름: {profile.primary_event}\n"
        "후속 품질 이벤트는 상담 완료, 견적 요청, 첫 구매, 재방문처럼 실제 매출과 가까운 행동으로 둡니다."
    )


def build_landing_check(context: dict[str, Any], profile: ChannelProfile) -> str:
    return (
        f"현재 랜딩페이지 상태: {context['landing_page_status']}\n"
        f"랜딩 점검 기준: {profile.landing_focus}\n"
        "필수 요소: 첫 화면 핵심 약속 / 타깃 고객 문제 / 신뢰 근거 / 가격 또는 상담 흐름 / CTA / 추적 이벤트"
    )


def build_experiment_plan(context: dict[str, Any], profile: ChannelProfile) -> str:
    duration = context["experiment_duration_days"]
    return (
        f"실험 기간: {duration}일\n"
        f"실험 가설: {profile.experiment_hint}\n"
        "실험 단위: 타깃 1개, 채널 1개, 메시지 2안, 랜딩 CTA 1~2개\n"
        "판정 기준: 노출/클릭/전환/CAC/후속 품질 이벤트를 같은 표에 기록하고, "
        "목표 CAC의 1.5배를 넘으면 메시지 또는 랜딩을 먼저 수정합니다."
    )


def parse_money(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, float):
        return int(value) if value > 0 else None
    text = str(value).replace(",", "").strip().lower()
    if not text:
        return None
    multiplier = 1
    if "만원" in text:
        multiplier = 10000
    elif "천원" in text:
        multiplier = 1000
    digits = "".join(char for char in text if char.isdigit())
    if not digits:
        return None
    return int(digits) * multiplier


def parse_rate(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, int | float):
        numeric = float(value)
        if numeric > 1:
            numeric = numeric / 100
        return numeric if 0 < numeric <= 1 else None
    text = str(value).replace("%", "").strip()
    if not text:
        return None
    try:
        numeric = float(text)
    except ValueError:
        return None
    if numeric > 1:
        numeric = numeric / 100
    return numeric if 0 < numeric <= 1 else None


def parse_int(value: object, default: int) -> int:
    if value is None:
        return default
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value if value > 0 else default
    if isinstance(value, float):
        parsed_float = int(value)
        return parsed_float if parsed_float > 0 else default
    try:
        parsed = int(str(value).strip())
    except ValueError:
        return default
    return parsed if parsed > 0 else default


def normalize_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, tuple):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [item.strip() for item in value.split(",") if item.strip()]
    return []


def format_money(value: int) -> str:
    return f"{value:,}원"


def format_list(items: list[str]) -> str:
    return " / ".join(items)
