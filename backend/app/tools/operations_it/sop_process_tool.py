import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any


OPERATIONS_IT_SUBAGENT_DIR = (
    Path(__file__).resolve().parents[2] / "agents" / "subagents" / "operations_it"
)
PLAYBOOK_DIR = OPERATIONS_IT_SUBAGENT_DIR / "playbooks"
SOP_PROCESS_PLAYBOOK = "sop_process_profiles.json"


@dataclass(frozen=True)
class SopProfile:
    profile_id: str
    label: str
    opening_baseline: tuple[str, ...]
    closing_baseline: tuple[str, ...]
    quality_standards: tuple[str, ...]
    handoff_focus: str
    risk_note: str


@lru_cache
def load_sop_process_playbook() -> dict[str, Any]:
    path = PLAYBOOK_DIR / SOP_PROCESS_PLAYBOOK
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def select_sop_profile(context: dict[str, Any]) -> SopProfile:
    playbook = load_sop_process_playbook()
    profile_id = classify_sop_profile(context, playbook)
    profiles = playbook["profiles"]
    return build_sop_profile(profile_id, profiles[profile_id])


def classify_sop_profile(
    context: dict[str, Any], playbook: dict[str, Any] | None = None
) -> str:
    playbook = playbook or load_sop_process_playbook()
    text = " ".join(str(value) for value in context.values()).lower()
    for profile_id, profile in playbook["profiles"].items():
        keywords = [str(keyword).lower() for keyword in profile.get("keywords", [])]
        if any(keyword in text for keyword in keywords):
            return str(profile_id)
    return str(playbook.get("default_profile_id") or "local_service")


def build_sop_profile(profile_id: str, data: dict[str, Any]) -> SopProfile:
    return SopProfile(
        profile_id=profile_id,
        label=str(data["label"]),
        opening_baseline=tuple(str(item) for item in data["opening_baseline"]),
        closing_baseline=tuple(str(item) for item in data["closing_baseline"]),
        quality_standards=tuple(str(item) for item in data["quality_standards"]),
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


def build_daily_flow(context: dict[str, Any], profile: SopProfile) -> str:
    opening_tasks = merge_unique(context["opening_tasks"], profile.opening_baseline)
    closing_tasks = merge_unique(context["closing_tasks"], profile.closing_baseline)
    return (
        f"적용 프로필: {profile.label}\n"
        f"운영 방식: {context['operation_type']}\n"
        f"오픈 업무: {join_values(opening_tasks, '오픈 업무 미정')}\n"
        f"마감 업무: {join_values(closing_tasks, '마감 업무 미정')}"
    )


def build_quality_check(context: dict[str, Any], profile: SopProfile) -> str:
    standards = merge_unique(context["quality_checks"], profile.quality_standards)
    return (
        f"품질 체크 기준은 {join_values(standards, '품질 체크 기준 미정')}입니다. "
        "각 항목은 담당자, 확인 시점, 통과 기준, 기록 위치를 함께 정해야 합니다."
    )


def build_exception_flow(context: dict[str, Any], profile: SopProfile) -> str:
    exceptions = context["exception_flow"]
    if exceptions:
        exception_text = join_values(exceptions, "예외 상황 미정")
    else:
        exception_text = "품절, 예약 변경, 환불 요청, 고객 불만, 담당자 부재"
    return (
        f"예외 상황은 {exception_text}부터 정의합니다. "
        "각 예외는 즉시 처리, 담당자 승인, 고객 안내, 사후 기록의 4단계로 나눕니다. "
        f"{profile.risk_note}"
    )


def build_owner_matrix(context: dict[str, Any]) -> str:
    owner = context["owner"]
    role_owner = context["role_owner"]
    if owner != "운영 책임자 미정" or role_owner:
        return (
            f"운영 책임자는 {owner}입니다. "
            f"역할별 담당은 {join_values(role_owner, '역할별 담당 미정')} 기준으로 시작합니다."
        )
    return "운영 책임자, 오픈 담당, 마감 담당, 품질 확인 담당, 예외 승인 담당을 분리해 지정해야 합니다."


def build_missing_questions(context: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    if context["operation_type"] == "운영 방식 미정":
        questions.append("운영 방식은 매장형, 예약제, 배달/포장, 온라인 처리 중 무엇에 가까운가요?")
    if not context["opening_tasks"]:
        questions.append("오픈 전에 반드시 끝나야 하는 업무는 무엇인가요?")
    if not context["closing_tasks"]:
        questions.append("마감 때 매출, 청소, 재고, CS 중 어떤 항목을 기록해야 하나요?")
    if not context["quality_checks"]:
        questions.append("고객이 품질 차이를 느끼는 핵심 기준은 무엇인가요?")
    if context["owner"] == "운영 책임자 미정" and not context["role_owner"]:
        questions.append("SOP 항목별 최종 확인자는 누구인가요?")
    return questions


def format_missing_questions(questions: list[str]) -> str:
    if not questions:
        return "필수 운영 정보가 충분해 바로 SOP 초안을 구체화할 수 있습니다."
    return "\n".join(f"- {question}" for question in questions)


def merge_unique(primary: tuple[str, ...], fallback: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys([*primary, *fallback]))
