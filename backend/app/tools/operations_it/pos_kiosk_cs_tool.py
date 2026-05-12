import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any


OPERATIONS_IT_SUBAGENT_DIR = (
    Path(__file__).resolve().parents[2] / "agents" / "subagents" / "operations_it"
)
PLAYBOOK_DIR = OPERATIONS_IT_SUBAGENT_DIR / "playbooks"
POS_KIOSK_CS_PLAYBOOK = "pos_kiosk_cs_profiles.json"


@dataclass(frozen=True)
class PosCsProfile:
    profile_id: str
    label: str
    recommended_tools: tuple[str, ...]
    order_flow_steps: tuple[str, ...]
    integration_checks: tuple[str, ...]
    cs_playbook: tuple[str, ...]
    review_followup: str
    data_access: tuple[str, ...]
    handoff_focus: str
    risk_note: str


@lru_cache
def load_pos_kiosk_cs_playbook() -> dict[str, Any]:
    path = PLAYBOOK_DIR / POS_KIOSK_CS_PLAYBOOK
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def select_pos_cs_profile(context: dict[str, Any]) -> PosCsProfile:
    playbook = load_pos_kiosk_cs_playbook()
    profile_id = classify_pos_cs_profile(context, playbook)
    profiles = playbook["profiles"]
    return build_pos_cs_profile(profile_id, profiles[profile_id])


def classify_pos_cs_profile(
    context: dict[str, Any], playbook: dict[str, Any] | None = None
) -> str:
    playbook = playbook or load_pos_kiosk_cs_playbook()
    text = " ".join(str(value) for value in context.values()).lower()
    for profile_id, profile in playbook["profiles"].items():
        keywords = [str(keyword).lower() for keyword in profile.get("keywords", [])]
        if any(keyword in text for keyword in keywords):
            return str(profile_id)
    return str(playbook.get("default_profile_id") or "local_service")


def build_pos_cs_profile(profile_id: str, data: dict[str, Any]) -> PosCsProfile:
    return PosCsProfile(
        profile_id=profile_id,
        label=str(data["label"]),
        recommended_tools=tuple(str(item) for item in data["recommended_tools"]),
        order_flow_steps=tuple(str(item) for item in data["order_flow_steps"]),
        integration_checks=tuple(str(item) for item in data["integration_checks"]),
        cs_playbook=tuple(str(item) for item in data["cs_playbook"]),
        review_followup=str(data["review_followup"]),
        data_access=tuple(str(item) for item in data["data_access"]),
        handoff_focus=str(data["handoff_focus"]),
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


def merge_unique(primary: tuple[str, ...], fallback: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys([*primary, *fallback]))


def build_tool_stack(context: dict[str, Any], profile: PosCsProfile) -> str:
    tools = merge_unique(context["tools"], profile.recommended_tools)
    kiosk_note = build_kiosk_note(context)
    return (
        f"적용 프로필: {profile.label}\n"
        f"도구 후보: {join_values(tools, '사용 예정 도구 미정')}\n"
        f"{kiosk_note}\n"
        "도구 선택은 주문, 결제, 예약, 재고, 고객 기록, CS 상태값이 어디까지 한 번에 이어지는지 기준으로 봅니다."
    )


def build_order_payment_flow(context: dict[str, Any], profile: PosCsProfile) -> str:
    flow_steps = merge_unique(context["order_flow_steps"], profile.order_flow_steps)
    order_flow = context["order_flow"]
    reservation_tool = context["reservation_tool"]
    return (
        f"입력 주문 흐름: {order_flow}\n"
        f"예약/주문 도구: {reservation_tool}\n"
        f"권장 흐름: {' -> '.join(flow_steps)}"
    )


def build_integration_checklist(
    context: dict[str, Any], profile: PosCsProfile
) -> str:
    checks = merge_unique(context["integration_checks"], profile.integration_checks)
    return (
        f"연동 점검 항목: {join_values(checks, '연동 점검 항목 미정')}\n"
        "각 항목은 담당 도구, 입력 주체, 실패 시 수동 처리 방법, 마감 확인 위치를 함께 적습니다."
    )


def build_cs_review_flow(context: dict[str, Any], profile: PosCsProfile) -> str:
    cs_cases = merge_unique(context["cs_cases"], profile.cs_playbook)
    return (
        f"CS 채널: {context['cs_channel']}\n"
        f"우선 대응 케이스: {join_values(cs_cases, 'CS 케이스 미정')}\n"
        f"리뷰 관리: {context['review_process']}\n"
        f"리뷰 후속 기준: {profile.review_followup}"
    )


def build_refund_escalation(context: dict[str, Any]) -> str:
    refund_policy = context["refund_policy"]
    escalation_owner = context["escalation_owner"]
    return (
        f"환불·보상 기준: {refund_policy}\n"
        f"승인/상위 대응 담당: {escalation_owner}\n"
        "환불, 재처리, 쿠폰 보상, 리뷰 공개 응대는 금액·반복 여부·고객 감정 상태 기준으로 분리합니다."
    )


def build_data_access_plan(context: dict[str, Any], profile: PosCsProfile) -> str:
    data_items = merge_unique(context["customer_data"], profile.data_access)
    access_roles = context["access_roles"]
    return (
        f"다룰 수 있는 고객/운영 데이터: {join_values(data_items, '데이터 항목 미정')}\n"
        f"접근 권한: {join_values(access_roles, '접근 권한 미정')}\n"
        "고객정보, 예약정보, 리뷰·CS 기록은 최소 수집, 목적별 접근 권한, 보관 위치, 삭제 기준을 정해야 합니다."
    )


def build_sop_handoff(profile: PosCsProfile) -> str:
    return (
        f"{profile.handoff_focus} "
        "확정된 도구 흐름은 SOP의 오픈, 마감, 예외 처리, 담당자 체크리스트에 다시 반영합니다."
    )


def build_missing_questions(context: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    if not context["tools"]:
        questions.append("현재 검토 중인 POS, 예약, 주문, CS 도구 후보는 무엇인가요?")
    if context["order_flow"] == "주문 흐름 미정":
        questions.append("고객 주문 또는 예약은 어디에서 시작해 어디에서 결제되나요?")
    if context["cs_channel"] == "CS 채널 미정":
        questions.append("고객 문의와 클레임은 카카오, 전화, 리뷰, 플랫폼 문의 중 어디로 들어오나요?")
    if context["review_process"] == "리뷰 관리 방식 미정":
        questions.append("리뷰 요청, 불만 리뷰 대응, 재방문 안내는 어떤 순서로 처리할 예정인가요?")
    if context["refund_policy"] == "환불·보상 기준 미정":
        questions.append("환불, 재처리, 쿠폰 보상 기준은 누가 승인하나요?")
    if not context["access_roles"]:
        questions.append("고객정보와 CS 기록을 볼 수 있는 담당자는 누구인가요?")
    return questions


def format_missing_questions(questions: list[str]) -> str:
    if not questions:
        return "도구, 주문 흐름, CS 기준이 충분해 실제 운영 플로우로 바로 확장할 수 있습니다."
    return "\n".join(f"- {question}" for question in questions)


def build_kiosk_note(context: dict[str, Any]) -> str:
    kiosk_needed = context["kiosk_needed"]
    pos_type = context["pos_type"]
    if kiosk_needed == "키오스크 필요 여부 미정" and pos_type == "POS 유형 미정":
        return "POS 유형과 키오스크 필요 여부는 아직 미정입니다."
    return f"POS 유형: {pos_type}, 키오스크 필요 여부: {kiosk_needed}"
