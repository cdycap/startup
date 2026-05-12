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
    / "org_jd"
)

CORE_FIELDS = {"business_type", "stage", "operation_type", "founder_role"}
OPTIONAL_FIELDS = {
    "core_work",
    "opening_hours",
    "team_size",
    "monthly_people_budget",
    "planned_roles",
    "role_authority",
    "performance_criteria",
}


@lru_cache
def load_org_jd_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_org_jd_knowledge()["checklists"]["checklists"]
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
        "조직설계·JD 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"채용 전 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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
    rules = load_org_jd_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_org_fields")
    if not _is_present("founder_role", context):
        matched_ids.add("founder_role_missing")
    if not _is_present("monthly_people_budget", context) or not _is_present("opening_hours", context):
        matched_ids.add("budget_or_schedule_missing")
    if not _is_present("role_authority", context):
        matched_ids.add("role_authority_missing")
    if not _is_present("performance_criteria", context):
        matched_ids.add("performance_criteria_missing")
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


def build_org_jd_template(context: dict[str, Any], jd_drafts: list[str]) -> str:
    planned_roles = _list_value(context, "planned_roles", [])
    role_names = planned_roles or _extract_role_names(jd_drafts)
    if not role_names:
        role_names = ["첫 채용 역할"]
    role_blocks = []
    for role in role_names[:3]:
        role_blocks.append(
            "[역할별 JD 초안]\n"
            f"- 역할명: {role}\n"
            f"- 역할 목적: {_value(context, 'business_type', '창업 아이템')}의 초기 운영 안정화\n"
            "- 주요 업무 5개: 보완 필요\n"
            "- 필수 역량: 보완 필요\n"
            f"- 근무 형태/시간: {_value(context, 'opening_hours', '운영 시간 보완 필요')}\n"
            f"- 의사결정 권한: {_value(context, 'role_authority', '권한 기준 보완 필요')}\n"
            f"- 성과 기준: {_value(context, 'performance_criteria', '성과 기준 보완 필요')}"
        )
    return (
        "[초기 조직설계 초안]\n"
        f"- 업종/아이템: {_value(context, 'business_type', '미정')}\n"
        f"- 창업 단계: {_value(context, 'stage', '단계 미정')}\n"
        f"- 운영 방식: {_value(context, 'operation_type', '운영 방식 보완 필요')}\n"
        f"- 대표 담당: {_value(context, 'founder_role', '대표 역할 보완 필요')}\n"
        f"- 위임 후보 업무: {_value(context, 'core_work', '핵심 업무 보완 필요')}\n"
        f"- 월 인건비 예산: {_value(context, 'monthly_people_budget', '예산 보완 필요')}\n\n"
        + "\n\n".join(role_blocks)
        + "\n\n[채용전략 handoff]\n"
        "- 채용하려는 역할, 필요 인원, 핵심 업무, 필수 역량, 근무 형태, 보상 예산, 평가 기준을 넘깁니다."
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any], risk_rule_review: list[dict[str, str]]
) -> str:
    pack = load_org_jd_knowledge()["sources"]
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
    org_jd_template: str,
) -> dict[str, Any]:
    pack = load_org_jd_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "org_jd_template": org_jd_template,
        "org_jd_inputs": {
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


def _list_value(context: dict[str, Any], key: str, default: list[str]) -> list[str]:
    value = context.get(key)
    if isinstance(value, list | tuple | set):
        items = [str(item).strip() for item in value if str(item).strip()]
        return items or default
    if value:
        return [str(value).strip()]
    return default


def _extract_role_names(jd_drafts: list[str]) -> list[str]:
    role_names = []
    for draft in jd_drafts:
        role_name = draft.split(" JD:", maxsplit=1)[0].strip()
        if role_name:
            role_names.append(role_name)
    return role_names
