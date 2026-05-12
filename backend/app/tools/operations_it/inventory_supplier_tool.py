import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any


OPERATIONS_IT_SUBAGENT_DIR = (
    Path(__file__).resolve().parents[2] / "agents" / "subagents" / "operations_it"
)
PLAYBOOK_DIR = OPERATIONS_IT_SUBAGENT_DIR / "playbooks"
INVENTORY_SUPPLIER_PLAYBOOK = "inventory_supplier_profiles.json"


@dataclass(frozen=True)
class InventoryProfile:
    profile_id: str
    label: str
    core_items: tuple[str, ...]
    order_cycle_hint: str
    supplier_checks: tuple[str, ...]
    waste_controls: tuple[str, ...]
    recording_tools: tuple[str, ...]
    risk_note: str


@lru_cache
def load_inventory_supplier_playbook() -> dict[str, Any]:
    path = PLAYBOOK_DIR / INVENTORY_SUPPLIER_PLAYBOOK
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def select_inventory_profile(context: dict[str, Any]) -> InventoryProfile:
    playbook = load_inventory_supplier_playbook()
    profile_id = classify_inventory_profile(context, playbook)
    profiles = playbook["profiles"]
    return build_inventory_profile(profile_id, profiles[profile_id])


def classify_inventory_profile(
    context: dict[str, Any], playbook: dict[str, Any] | None = None
) -> str:
    playbook = playbook or load_inventory_supplier_playbook()
    text = " ".join(str(value) for value in context.values()).lower()
    for profile_id, profile in playbook["profiles"].items():
        keywords = [str(keyword).lower() for keyword in profile.get("keywords", [])]
        if any(keyword in text for keyword in keywords):
            return str(profile_id)
    return str(playbook.get("default_profile_id") or "local_service")


def build_inventory_profile(
    profile_id: str, data: dict[str, Any]
) -> InventoryProfile:
    return InventoryProfile(
        profile_id=profile_id,
        label=str(data["label"]),
        core_items=tuple(str(item) for item in data["core_items"]),
        order_cycle_hint=str(data["order_cycle_hint"]),
        supplier_checks=tuple(str(item) for item in data["supplier_checks"]),
        waste_controls=tuple(str(item) for item in data["waste_controls"]),
        recording_tools=tuple(str(item) for item in data["recording_tools"]),
        risk_note=str(data["risk_note"]),
    )


def normalize_list(value: object) -> tuple[str, ...]:
    if isinstance(value, list):
        return tuple(str(item) for item in value if str(item).strip())
    if isinstance(value, tuple):
        return tuple(str(item) for item in value if str(item).strip())
    if value:
        return (str(value),)
    return ()


def join_values(values: tuple[str, ...], default: str) -> str:
    return ", ".join(values) if values else default


def build_inventory_plan(
    context: dict[str, Any], profile: InventoryProfile
) -> str:
    items = merge_unique(context["inventory_items"], profile.core_items)
    order_cycle = context["order_cycle"]
    cycle_text = (
        f"입력 발주 주기는 '{order_cycle}'입니다. {profile.order_cycle_hint}"
        if order_cycle != "발주 주기 미정"
        else f"발주 주기는 아직 미정입니다. {profile.order_cycle_hint}"
    )
    minimum_stock = context["minimum_stock"]
    reorder_point = context["reorder_point"]
    safety_stock = context["safety_stock"]
    stock_rule = (
        f"최소재고: {minimum_stock}, 재주문점: {reorder_point}, 안전재고: {safety_stock}"
    )
    return (
        f"적용 프로필: {profile.label}\n"
        f"우선 관리 품목: {join_values(items, '관리 품목 미정')}\n"
        f"{cycle_text}\n"
        f"{stock_rule}"
    )


def build_supplier_comparison(
    context: dict[str, Any], profile: InventoryProfile
) -> str:
    suppliers = join_values(context["suppliers"], "공급처 후보 미정")
    lead_time = context["lead_time"]
    checks = join_values(profile.supplier_checks, "공급처 비교 기준 미정")
    return (
        f"공급처 후보는 {suppliers}입니다. 비교 기준은 {checks}입니다. "
        f"현재 리드타임 기준은 '{lead_time}'이며, 최소 1개 대체 공급처를 함께 둡니다."
    )


def build_waste_control(context: dict[str, Any], profile: InventoryProfile) -> str:
    waste_risk = context["waste_risk"]
    controls = merge_unique(context["waste_controls"], profile.waste_controls)
    return (
        f"현재 폐기 또는 손실 기준은 '{waste_risk}'입니다. "
        f"우선 관리할 손실 신호는 {join_values(controls, '폐기·손실 기준 미정')}입니다. "
        "손실률은 품목, 원인, 담당자, 발생일 기준으로 기록해야 발주량을 조정할 수 있습니다."
    )


def build_recording_plan(
    context: dict[str, Any], profile: InventoryProfile
) -> str:
    tools = merge_unique(context["recording_tools"], profile.recording_tools)
    return (
        f"기록 도구는 {join_values(tools, '재고 기록 도구 미정')}부터 시작합니다. "
        "입고, 사용, 폐기, 품절, 대체 발주를 같은 기준으로 남겨 POS·IT 도구와 연결합니다."
    )


def build_missing_questions(context: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    if not context["inventory_items"]:
        questions.append("가장 자주 품절되거나 원가 영향이 큰 관리 품목은 무엇인가요?")
    if context["order_cycle"] == "발주 주기 미정":
        questions.append("현재 발주 주기는 매일, 주 2회, 주 1회 중 어디에 가까운가요?")
    if not context["suppliers"]:
        questions.append("현재 공급처 후보와 대체 공급처가 있나요?")
    if context["lead_time"] == "리드타임 미정":
        questions.append("주요 품목의 주문 후 입고까지 걸리는 시간은 어느 정도인가요?")
    if context["waste_risk"] == "폐기 또는 손실 기준 미정":
        questions.append("폐기, 파손, 반품, 장기 체류 재고 중 어떤 손실이 가장 걱정되나요?")
    return questions


def format_missing_questions(questions: list[str]) -> str:
    if not questions:
        return "핵심 발주·재고 정보가 충분해 품목별 기준표로 바로 확장할 수 있습니다."
    return "\n".join(f"- {question}" for question in questions)


def merge_unique(primary: tuple[str, ...], fallback: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys([*primary, *fallback]))
