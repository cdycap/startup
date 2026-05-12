import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any


MARKETING_GTM_SUBAGENT_DIR = (
    Path(__file__).resolve().parents[2] / "agents" / "subagents" / "marketing_gtm"
)
PLAYBOOK_DIR = MARKETING_GTM_SUBAGENT_DIR / "playbooks"
BRAND_IDENTITY_PLAYBOOK = "brand_identity_profiles.json"


@dataclass(frozen=True)
class BrandProfile:
    profile_id: str
    label: str
    positioning_frame: str
    default_tone: str
    message_angle: str
    proof_hint: str
    avoid_note: str


@lru_cache
def load_brand_identity_playbook() -> dict[str, Any]:
    path = PLAYBOOK_DIR / BRAND_IDENTITY_PLAYBOOK
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def select_brand_profile(context: dict[str, Any]) -> BrandProfile:
    playbook = load_brand_identity_playbook()
    profile_id = classify_brand_profile(context, playbook)
    return build_brand_profile(profile_id, playbook["profiles"][profile_id])


def classify_brand_profile(
    context: dict[str, Any], playbook: dict[str, Any] | None = None
) -> str:
    playbook = playbook or load_brand_identity_playbook()
    text = " ".join(str(value) for value in context.values()).lower()
    for profile_id, profile in playbook["profiles"].items():
        keywords = [str(keyword).lower() for keyword in profile.get("keywords", [])]
        if any(keyword in text for keyword in keywords):
            return str(profile_id)
    if looks_like_local_business(
        str(context["business_type"]),
        tuple(str(item) for item in playbook.get("local_business_suffixes", [])),
    ):
        return "local"
    return str(playbook.get("default_profile_id") or "service")


def build_brand_profile(profile_id: str, data: dict[str, Any]) -> BrandProfile:
    return BrandProfile(
        profile_id=profile_id,
        label=str(data["label"]),
        positioning_frame=str(data["positioning_frame"]),
        default_tone=str(data["default_tone"]),
        message_angle=str(data["message_angle"]),
        proof_hint=str(data["proof_hint"]),
        avoid_note=str(data["avoid_note"]),
    )


def select_brand_name_for_copy(
    context: dict[str, Any], profile: BrandProfile
) -> str:
    if context["brand_name"] != "브랜드명 미정":
        return str(context["brand_name"])
    return candidate_names(context, profile)[0]


def build_name_candidates(context: dict[str, Any], profile: BrandProfile) -> str:
    if context["brand_name"] != "브랜드명 미정":
        return (
            f"입력된 브랜드명 후보는 '{context['brand_name']}'입니다. "
            "최종 확정 전 상표/IP 선행조사가 필요합니다."
        )
    candidates = candidate_names(context, profile)
    return (
        f"브랜드명 후보: {format_list(candidates)}\n"
        f"선정 기준: {profile.label}에 맞게 기억하기 쉽고, 검색/간판/예약 화면에서 읽히는 이름을 우선합니다."
    )


def candidate_names(context: dict[str, Any], profile: BrandProfile) -> list[str]:
    business_type = str(context["business_type"])
    templates = load_brand_identity_playbook()["name_templates"]
    if any(keyword in business_type for keyword in ["카페", "커피", "디저트"]):
        return [str(item) for item in templates["cafe"]]
    if any(keyword in business_type for keyword in ["학원", "교육", "강의"]):
        return [str(item) for item in templates["education"]]
    if profile.profile_id == "b2b":
        return [str(item) for item in templates["b2b"]]
    if looks_like_local_business(business_type):
        root = business_root(business_type)
        return [f"{root}픽", f"{root}모먼트", f"{root}스팟"]
    return [
        f"{business_type} 베이스",
        f"{business_type} 라운지",
        f"{business_type} 스튜디오",
    ]


def looks_like_local_business(
    business_type: str, suffixes: tuple[str, ...] | None = None
) -> bool:
    suffixes = suffixes or tuple(
        str(item) for item in load_brand_identity_playbook()["local_business_suffixes"]
    )
    return business_type.strip().endswith(suffixes)


def business_root(business_type: str) -> str:
    normalized = business_type.strip()
    suffixes = sorted(
        load_brand_identity_playbook()["local_business_suffixes"],
        key=lambda item: len(str(item)),
        reverse=True,
    )
    for suffix in suffixes:
        suffix = str(suffix)
        if normalized.endswith(suffix) and len(normalized) > len(suffix):
            return normalized[: -len(suffix)]
    return normalized


def build_positioning(
    context: dict[str, Any], profile: BrandProfile, brand_name: str
) -> str:
    target = target_text(context, profile)
    differentiation = differentiation_text(context, profile)
    base = f"{brand_name}{topic_particle(brand_name)} {target}에게 {differentiation}을 제공하는 브랜드로 정리합니다."
    return f"{base} {profile.positioning_frame}"


def build_one_liner(
    context: dict[str, Any], profile: BrandProfile, brand: str
) -> str:
    target = target_text(context, profile)
    offer = offer_text(context, profile)
    problem = context["problem"]
    if offer != "핵심 제안 미정":
        return f"{brand}{topic_particle(brand)} {target}이 {offer}{object_particle(offer)} 경험하게 돕는 브랜드입니다."
    if problem != "고객 문제 미정":
        return f"{brand}{topic_particle(brand)} {target}의 '{problem}' 문제를 더 쉽게 해결하도록 돕는 브랜드입니다."
    return f"{brand}{topic_particle(brand)} {target}에게 {profile.message_angle}을 명확히 전달하는 브랜드입니다."


def build_tone_guide(context: dict[str, Any], profile: BrandProfile) -> str:
    tone = context["tone"] or profile.default_tone
    values = normalize_list(context["brand_values"])
    value_text = (
        f" 지켜야 할 브랜드 가치는 {format_list(values)}입니다." if values else ""
    )
    return (
        f"기준 톤은 '{tone}'입니다. 문장은 고객이 바로 이해할 수 있게 짧게 쓰고, "
        f"주장 뒤에는 {profile.proof_hint} 같은 근거를 붙입니다.{value_text}"
    )


def build_message_hierarchy(context: dict[str, Any], profile: BrandProfile) -> str:
    problem = (
        context["problem"]
        if context["problem"] != "고객 문제 미정"
        else f"{target_text(context, profile)}이 지금 겪는 가장 구체적인 불편"
    )
    promise = offer_text(context, profile)
    differentiation = differentiation_text(context, profile)
    return (
        f"1. 고객 문제: {problem}\n"
        f"2. 핵심 약속: {promise}\n"
        f"3. 차별 근거: {differentiation}\n"
        f"4. 신뢰 증거: {profile.proof_hint}\n"
        "5. 행동 요청: 첫 상담, 첫 방문, 체험 신청, 저장/문의처럼 다음 행동을 하나로 고정"
    )


def target_text(context: dict[str, Any], profile: BrandProfile) -> str:
    if context["target_customer"] != "타깃 고객 미정":
        return str(context["target_customer"])
    business_type = str(context["business_type"])
    if profile.profile_id == "local":
        return f"{business_type}을 찾는 생활권 고객"
    if profile.profile_id == "commerce":
        return f"{business_type} 구매를 고민하는 고객"
    if profile.profile_id == "consumer":
        return "처음 써보고 반복 이용할 이유를 찾는 사용자"
    if profile.profile_id == "b2b":
        return "업무 문제를 해결해야 하는 실무팀"
    return f"{business_type}의 필요성을 느끼는 고객"


def offer_text(context: dict[str, Any], profile: BrandProfile) -> str:
    if context["offer"] != "핵심 제안 미정":
        return str(context["offer"])
    business_type = str(context["business_type"])
    if profile.profile_id == "local":
        return f"{business_type}에서 기대하는 즐거움과 다시 방문할 이유"
    return profile.message_angle


def differentiation_text(context: dict[str, Any], profile: BrandProfile) -> str:
    if context["differentiation"] != "차별점 미정":
        return str(context["differentiation"])
    business_type = str(context["business_type"])
    if profile.profile_id == "local":
        return f"{business_type}을 처음 발견하고 다시 찾고 싶게 만드는 선명한 경험"
    if profile.profile_id == "commerce":
        return "구매 전 불안을 줄이는 명확한 비교 기준과 신뢰 근거"
    return profile.message_angle


def extract_business_type_from_message(message: str) -> str | None:
    patterns = [
        r"([가-힣A-Za-z0-9·&\-\s]{1,30}?)(?:을|를)?\s*창업",
        r"([가-힣A-Za-z0-9·&\-\s]{1,30}?)(?:을|를)?\s*오픈",
        r"([가-힣A-Za-z0-9·&\-\s]{1,30}?)(?:을|를)?\s*열",
        r"([가-힣A-Za-z0-9·&\-\s]{1,30}?)(?:을|를)?\s*하고 싶",
        r"([가-힣A-Za-z0-9·&\-\s]{1,30}?)(?:을|를)?\s*하려",
        r"([가-힣A-Za-z0-9·&\-\s]{1,30}?)(?:을|를)?\s*할\s*건",
    ]
    for pattern in patterns:
        match = re.search(pattern, message)
        if not match:
            continue
        candidate = match.group(1).strip(" ,.!?\"'")
        candidate = re.sub(r"^(나는|제가|내가|우리|이번에|이제)\s+", "", candidate)
        candidate = re.sub(r"\s+", " ", candidate).strip()
        if candidate:
            return candidate
    return None


def build_ip_check(context: dict[str, Any], brand_name: str) -> str:
    competitors = normalize_list(context["competitors"])
    competitor_text = (
        f" 비교 후보 경쟁자는 {format_list(competitors)}입니다."
        if competitors
        else " 비교할 경쟁자명도 함께 정리하면 선행조사 품질이 올라갑니다."
    )
    return (
        f"'{brand_name}' 등 브랜드명 후보, 한 문장 소개, 슬로건, 로고 후보는 "
        "마케팅 문구로 확정하기 전에 상표/IP 선행조사가 필요합니다."
        f"{competitor_text} 다음 단계는 legal_compliance_ip_check 에이전트 handoff입니다."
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
    return ", ".join(items)


def topic_particle(text: str) -> str:
    return "은" if has_final_consonant(text) else "는"


def object_particle(text: str) -> str:
    return "을" if has_final_consonant(text) else "를"


def has_final_consonant(text: str) -> bool:
    if not text:
        return False
    last = text[-1]
    code = ord(last)
    if not 0xAC00 <= code <= 0xD7A3:
        return False
    return (code - 0xAC00) % 28 != 0
