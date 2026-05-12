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
    / "inventory_supplier"
)

CORE_FIELDS = {"business_type", "inventory_items", "order_cycle", "suppliers", "lead_time"}
OPTIONAL_FIELDS = {
    "minimum_stock",
    "reorder_point",
    "safety_stock",
    "waste_risk",
    "waste_controls",
    "recording_tools",
    "unit_cost",
    "moq",
    "backup_supplier",
}


@lru_cache
def load_inventory_supplier_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_inventory_supplier_knowledge()["checklists"]["checklists"]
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
        "발주·재고·공급처 핵심 입력 확인: "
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
    rules = load_inventory_supplier_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_inventory_fields")
    if not _is_present("minimum_stock", context) or not _is_present("reorder_point", context) or not _is_present("safety_stock", context):
        matched_ids.add("stock_rules_missing")
    if not _is_present("backup_supplier", context) or len(_list_value(context, "suppliers", [])) < 2:
        matched_ids.add("supplier_backup_missing")
    if not _is_present("waste_risk", context) or not _is_present("waste_controls", context):
        matched_ids.add("waste_control_missing")
    if not _is_present("recording_tools", context):
        matched_ids.add("recording_tool_missing")
    if not _is_present("unit_cost", context) or not _is_present("moq", context):
        matched_ids.add("cost_moq_missing")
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


def build_inventory_template(context: dict[str, Any]) -> str:
    items = _list_value(context, "inventory_items", ["관리 품목 보완 필요"])
    suppliers = _list_value(context, "suppliers", ["공급처 보완 필요"])
    item_rows = "\n".join(
        f"- {item}: 리드타임 {_value(context, 'lead_time', '보완 필요')}, 최소재고 {_value(context, 'minimum_stock', '보완 필요')}, 재주문점 {_value(context, 'reorder_point', '보완 필요')}, 안전재고 {_value(context, 'safety_stock', '보완 필요')}"
        for item in items[:6]
    )
    supplier_rows = "\n".join(
        f"- {supplier}: 단가 {_value(context, 'unit_cost', '보완 필요')}, MOQ {_value(context, 'moq', '보완 필요')}, 대체 가능성 {_value(context, 'backup_supplier', '보완 필요')}"
        for supplier in suppliers[:4]
    )
    return (
        "[품목별 재고 기준표 초안]\n"
        f"- 업종/아이템: {_value(context, 'business_type', '미정')}\n"
        f"- 발주 주기: {_value(context, 'order_cycle', '발주 주기 보완 필요')}\n"
        f"{item_rows}\n\n"
        "[공급처 비교표 초안]\n"
        f"{supplier_rows}\n\n"
        "[폐기·손실 기록 기준]\n"
        f"- 폐기/손실 기준: {_value(context, 'waste_risk', '보완 필요')}\n"
        f"- 관리 항목: {_value(context, 'waste_controls', '보완 필요')}\n"
        f"- 기록 도구: {_value(context, 'recording_tools', '보완 필요')}"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any], risk_rule_review: list[dict[str, str]]
) -> str:
    pack = load_inventory_supplier_knowledge()["sources"]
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
    inventory_template: str,
) -> dict[str, Any]:
    pack = load_inventory_supplier_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "inventory_template": inventory_template,
        "inventory_inputs": {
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
