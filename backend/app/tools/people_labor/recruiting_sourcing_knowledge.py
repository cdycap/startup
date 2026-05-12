import json
from functools import lru_cache
from pathlib import Path
from typing import Any


KNOWLEDGE_DIR = (
    Path(__file__).resolve().parents[2]
    / "agents"
    / "subagents"
    / "people_labor"
    / "knowledge"
    / "recruiting_sourcing"
)

CORE_FIELDS = {
    "business_type",
    "role",
    "employment_type",
    "required_skills",
    "schedule",
    "compensation_range",
}
OPTIONAL_FIELDS = {
    "region",
    "experience_level",
    "urgency",
    "hiring_goal",
    "evaluation_criteria",
    "trial_task",
    "contract_review_needed",
}


@lru_cache
def load_recruiting_sourcing_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_recruiting_sourcing_knowledge()["checklists"]["checklists"]
    items = [item for checklist in checklists for item in checklist["items"]]
    required_items = [item for item in items if item.get("required")]
    missing_required = [item for item in required_items if not _is_present(item["key"], context)]
    missing_optional = [
        item for item in items if not item.get("required") and not _is_present(item["key"], context)
    ]
    present_required = [
        str(item["label"]) for item in required_items if _is_present(item["key"], context)
    ]
    impact = "high" if missing_required else "medium" if missing_optional else "low"
    detail = (
        "채용전략·소싱 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"공고 전 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
    )
    return {
        "detail": detail,
        "impact": impact,
        "missing_required_keys": [str(item["key"]) for item in missing_required],
        "missing_required_labels": [str(item["label"]) for item in missing_required],
        "missing_optional_keys": [str(item["key"]) for item in missing_optional],
        "missing_optional_labels": [str(item["label"]) for item in missing_optional],
        "checklist_titles": [str(checklist["title"]) for checklist in checklists],
    }


def build_risk_rule_review(
    context: dict[str, Any], checklist_gap_review: dict[str, Any]
) -> list[dict[str, str]]:
    rules = load_recruiting_sourcing_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_recruiting_fields")
    if not _is_present("compensation_range", context):
        matched_ids.add("compensation_missing_or_unclear")
    if not _is_present("schedule", context):
        matched_ids.add("schedule_missing")
    if not _is_present("evaluation_criteria", context) or not _is_present("trial_task", context):
        matched_ids.add("evaluation_missing")
    if not _is_present("contract_review_needed", context):
        matched_ids.add("contract_handoff_missing")
    return [
        {
            "id": str(rule["id"]),
            "level": str(rule["level"]),
            "trigger": str(rule["trigger"]),
            "message": str(rule["message"]),
            "recommended_action": str(rule["recommended_action"]),
        }
        for rule in rules
        if rule["id"] in matched_ids
    ]


def build_recruiting_template(context: dict[str, Any]) -> str:
    return (
        "[채용 조건표 초안]\n"
        f"- 업종/아이템: {_value(context, 'business_type', '업종 보완 필요')}\n"
        f"- 채용 역할: {_value(context, 'role', '역할 보완 필요')}\n"
        f"- 주요 업무: {_value(context, 'hiring_goal', '채용 목표/주요 업무 보완 필요')}\n"
        f"- 근무 형태: {_value(context, 'employment_type', '근무 형태 보완 필요')}\n"
        f"- 근무 일정: {_value(context, 'schedule', '근무 일정 보완 필요')}\n"
        f"- 보상: {_value(context, 'compensation_range', '보상 범위 보완 필요')}\n"
        f"- 필수 역량: {_value(context, 'required_skills', '필수 역량 보완 필요')}\n"
        f"- 지역/방식: {_value(context, 'region', '지역/근무 방식 보완 필요')}\n\n"
        "[공고 문구 골격]\n"
        f"- 제목: {_value(context, 'business_type', '사업')}에서 {_value(context, 'role', '역할')}을 찾습니다.\n"
        "- 한 줄 소개: 단순 충원이 아니라 초기 운영 안정화에 기여할 사람을 찾습니다.\n"
        "- 지원 시 보내주세요: 가능 시간, 관련 경험, 바로 가능한 업무, 어려운 업무\n\n"
        "[면접·실무 검증]\n"
        f"- 평가 기준: {_value(context, 'evaluation_criteria', '평가 기준 보완 필요')}\n"
        f"- 실무 과제: {_value(context, 'trial_task', '실무 검증 과제 보완 필요')}\n"
        f"- 계약 검토: {_value(context, 'contract_review_needed', '근로계약/4대보험/프리랜서 계약 검토 여부 보완 필요')}"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any], risk_rule_review: list[dict[str, str]]
) -> str:
    pack = load_recruiting_sourcing_knowledge()["sources"]
    source_lines = [
        f"- {source['title']}: {source['summary']}" for source in pack["sources"]
    ]
    risk_lines = [
        f"- {rule['level']}: {rule['message']}" for rule in risk_rule_review
    ]
    return (
        f"지식팩: {pack['pack_id']} / version {pack['version']}\n"
        f"{checklist_gap_review['detail']}\n\n"
        "[참조 지식]\n"
        + "\n".join(source_lines)
        + "\n\n[적용된 위험 규칙]\n"
        + ("\n".join(risk_lines) if risk_lines else "- 현재 추가 위험 규칙 없음")
    )


def build_knowledge_artifacts(
    context: dict[str, Any],
    checklist_gap_review: dict[str, Any],
    risk_rule_review: list[dict[str, str]],
    recruiting_template: str,
) -> dict[str, Any]:
    pack = load_recruiting_sourcing_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "recruiting_template": recruiting_template,
        "recruiting_inputs": {
            key: context.get(key) for key in sorted(CORE_FIELDS | OPTIONAL_FIELDS)
        },
        "source_ids": [str(source["doc_id"]) for source in pack["sources"]],
    }


def _load_json(filename: str) -> dict[str, Any]:
    return json.loads((KNOWLEDGE_DIR / filename).read_text(encoding="utf-8"))


def _is_present(key: str, context: dict[str, Any]) -> bool:
    value = context.get(key)
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip()) and "미정" not in value and "보완 필요" not in value
    if isinstance(value, list | tuple | set | dict):
        return bool(value)
    return True


def _value(context: dict[str, Any], key: str, default: str) -> str:
    value = context.get(key)
    if value is None:
        return default
    if isinstance(value, list | tuple | set):
        values = [str(item).strip() for item in value if str(item).strip()]
        return ", ".join(values) if values else default
    text = str(value).strip()
    return text or default
