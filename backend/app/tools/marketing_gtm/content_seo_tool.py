import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any


MARKETING_GTM_SUBAGENT_DIR = (
    Path(__file__).resolve().parents[2] / "agents" / "subagents" / "marketing_gtm"
)
PLAYBOOK_DIR = MARKETING_GTM_SUBAGENT_DIR / "playbooks"
CONTENT_SEO_PLAYBOOK = "content_seo_profiles.json"


@dataclass(frozen=True)
class ContentProfile:
    profile_id: str
    label: str
    intent_keywords: tuple[str, ...]
    pillars: tuple[str, ...]
    landing_blocks: tuple[str, ...]
    proof_hint: str
    risk_note: str
    playbook_notes: dict[str, list[str]]


@lru_cache
def load_content_seo_playbook() -> dict[str, Any]:
    path = PLAYBOOK_DIR / CONTENT_SEO_PLAYBOOK
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def select_content_profile(
    active_playbooks: list[str],
    inputs: dict[str, Any],
    context: dict[str, Any],
) -> ContentProfile:
    playbook = load_content_seo_playbook()
    profile_id = select_profile_id(active_playbooks, inputs, context, playbook)
    return build_content_profile(profile_id, playbook["profiles"][profile_id])


def select_profile_id(
    active_playbooks: list[str],
    inputs: dict[str, Any],
    context: dict[str, Any],
    playbook: dict[str, Any] | None = None,
) -> str:
    playbook = playbook or load_content_seo_playbook()
    profiles = playbook["profiles"]
    for profile_id in active_playbooks:
        if profile_id in profiles:
            return profile_id
    input_playbooks = inputs.get("active_playbooks", [])
    if isinstance(input_playbooks, list):
        for profile_id in input_playbooks:
            if profile_id in profiles:
                return str(profile_id)

    text = str(context["business_type"]).lower()
    for keyword, profile_id in playbook["business_type_aliases"].items():
        if str(keyword).lower() in text and str(profile_id) in profiles:
            return str(profile_id)
    if looks_like_local_business(
        str(context["business_type"]),
        tuple(str(item) for item in playbook.get("local_business_suffixes", [])),
    ):
        return "local"
    return str(playbook.get("default_profile_id") or "saas")


def build_content_profile(profile_id: str, data: dict[str, Any]) -> ContentProfile:
    notes = data.get("playbook_notes", {})
    return ContentProfile(
        profile_id=profile_id,
        label=str(data["label"]),
        intent_keywords=tuple(str(item) for item in data["intent_keywords"]),
        pillars=tuple(str(item) for item in data["pillars"]),
        landing_blocks=tuple(str(item) for item in data["landing_blocks"]),
        proof_hint=str(data["proof_hint"]),
        risk_note=str(data["risk_note"]),
        playbook_notes={
            "analysis": [str(item) for item in notes.get("analysis", [])],
            "risks": [str(item) for item in notes.get("risks", [])],
            "outputs": [str(item) for item in notes.get("outputs", [])],
        },
    )


def looks_like_local_business(
    business_type: str, suffixes: tuple[str, ...] | None = None
) -> bool:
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
    return business_type.strip().endswith(suffixes)


def build_search_intent(context: dict[str, Any], profile: ContentProfile) -> str:
    keyword = context["keyword"]
    topic = context["content_topic"]
    audience = context["target_customer"]
    return (
        f"타깃 고객: {audience}\n"
        f"핵심 키워드: {keyword}\n"
        f"검색 의도: {format_list(list(profile.intent_keywords))}\n"
        f"우선 콘텐츠 주제는 '{topic}'로 두고, 인지형/비교형/전환형 키워드를 분리합니다."
    )


def build_content_pillars(context: dict[str, Any], profile: ContentProfile) -> str:
    pillars = list(profile.pillars)
    analysis_notes = profile.playbook_notes.get("analysis", [])
    if analysis_notes:
        pillars.append(f"플레이북 분석 기준 반영: {analysis_notes[0]}")
    return (
        f"콘텐츠 축: {format_list(pillars)}\n"
        f"채널: {context['channel']}\n"
        "각 콘텐츠 축은 검색 유입용 글/페이지, SNS 요약, 랜딩 섹션으로 재사용할 수 있게 작성합니다."
    )


def build_content_calendar(context: dict[str, Any], profile: ContentProfile) -> str:
    cadence = context["cadence"]
    channel = context["channel"]
    return (
        f"발행 주기: {cadence}\n"
        f"1주차: 문제 인식 콘텐츠 - {profile.intent_keywords[0]} 중심\n"
        f"2주차: 비교/선택 콘텐츠 - {profile.intent_keywords[1]} 중심\n"
        f"3주차: 신뢰 증거 콘텐츠 - {profile.proof_hint} 중심\n"
        f"4주차: 전환 콘텐츠 - {context['conversion_goal']}로 연결\n"
        f"주요 채널은 {channel}로 두고, 같은 소재를 블로그/랜딩/SNS로 변환합니다."
    )


def build_landing_message(context: dict[str, Any], profile: ContentProfile) -> str:
    offer = (
        context["offer"]
        if context["offer"] != "핵심 제안 미정"
        else "고객이 콘텐츠를 본 직후 이해할 수 있는 핵심 제안"
    )
    conversion_goal = context["conversion_goal"]
    return (
        f"랜딩 핵심 메시지: {context['target_customer']}에게 '{offer}'를 약속합니다.\n"
        f"랜딩 구성: {format_list(list(profile.landing_blocks))}\n"
        f"신뢰 근거: {profile.proof_hint}\n"
        f"CTA: {conversion_goal}"
    )


def format_playbook_notes(profile: ContentProfile) -> str:
    lines = [f"적용 플레이북: `{profile.profile_id}`"]
    if profile.playbook_notes.get("analysis"):
        lines.append("분석 기준: " + " / ".join(profile.playbook_notes["analysis"][:6]))
    if profile.playbook_notes.get("risks"):
        lines.append("주요 리스크: " + " / ".join(profile.playbook_notes["risks"][:2]))
    if profile.playbook_notes.get("outputs"):
        lines.append("연결 산출물: " + " / ".join(profile.playbook_notes["outputs"][:2]))
    return "\n".join(lines)


def format_list(items: list[str]) -> str:
    return " / ".join(items)
