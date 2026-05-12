import json
from functools import lru_cache
from pathlib import Path
from typing import Any


KNOWLEDGE_DIR = (
    Path(__file__).resolve().parents[2]
    / "agents"
    / "subagents"
    / "operations_it"
    / "knowledge"
    / "sop_process"
)

CORE_FIELDS = {
    "business_type",
    "operation_type",
    "opening_tasks",
    "closing_tasks",
    "quality_checks",
    "exception_flow",
    "owner",
}
OPTIONAL_FIELDS = {"role_owner", "record_location", "handoff_targets"}


@lru_cache
def load_sop_process_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_sop_process_knowledge()["checklists"]["checklists"]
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
        "SOP 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"운영 안정화를 위해 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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
    rules = load_sop_process_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_sop_fields")
    if not _is_present("owner", context) and not _is_present("role_owner", context):
        matched_ids.add("owner_not_assigned")
    if not _is_present("exception_flow", context):
        matched_ids.add("exception_flow_missing")
    if _is_present("quality_checks", context) and not _is_present("record_location", context):
        matched_ids.add("quality_record_gap")
    if not _is_present("handoff_targets", context):
        matched_ids.add("handoff_gap")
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


def build_sop_template(context: dict[str, Any]) -> str:
    opening_tasks = _list_value(context, "opening_tasks", ["오픈 업무 보완 필요"])
    closing_tasks = _list_value(context, "closing_tasks", ["마감 업무 보완 필요"])
    quality_checks = _list_value(context, "quality_checks", ["품질 기준 보완 필요"])
    exceptions = _list_value(context, "exception_flow", ["예외 상황 보완 필요"])
    owner = _value(context, "owner", "운영 책임자 미정")
    record_location = _value(context, "record_location", "기록 위치 보완 필요")
    return (
        "[일일 운영 체크리스트 초안]\n"
        f"- 운영 방식: {_value(context, 'operation_type', '운영 방식 미정')}\n"
        f"- 운영 책임자: {owner}\n"
        f"- 오픈 업무: {', '.join(opening_tasks)}\n"
        f"- 마감 업무: {', '.join(closing_tasks)}\n"
        f"- 기록 위치: {record_location}\n\n"
        "[품질 기준 초안]\n"
        + "\n".join(
            f"- {item}: 확인 시점, 통과 기준, 담당자, 기록 위치를 지정" for item in quality_checks
        )
        + "\n\n[예외 처리 초안]\n"
        + "\n".join(
            f"- {item}: 즉시 처리 -> 승인자 확인 -> 고객 안내 -> 사후 기록" for item in exceptions
        )
        + "\n\n[인수인계 항목]\n"
        "- 미해결 이슈, 품절·재고 부족, 고객 불만, 장비 이상, 내일 첫 확인 항목"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any], risk_rule_review: list[dict[str, str]]
) -> str:
    pack = load_sop_process_knowledge()["sources"]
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
    sop_template: str,
) -> dict[str, Any]:
    pack = load_sop_process_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "sop_template": sop_template,
        "sop_inputs": {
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
