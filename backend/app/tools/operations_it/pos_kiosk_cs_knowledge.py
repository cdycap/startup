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
    / "pos_kiosk_cs"
)

CORE_FIELDS = {
    "business_type",
    "tools",
    "order_flow",
    "cs_channel",
    "refund_policy",
    "customer_data",
    "access_roles",
}
OPTIONAL_FIELDS = {
    "pos_type",
    "kiosk_needed",
    "reservation_tool",
    "integration_checks",
    "manual_fallback",
    "cs_cases",
    "review_process",
    "escalation_owner",
    "data_retention",
}


@lru_cache
def load_pos_kiosk_cs_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_pos_kiosk_cs_knowledge()["checklists"]["checklists"]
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
        "POS·키오스크·CS 핵심 입력 확인: "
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
    rules = load_pos_kiosk_cs_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_tool_flow_fields")
    if not _is_present("integration_checks", context) or not _is_present("manual_fallback", context):
        matched_ids.add("integration_fallback_missing")
    if (
        not _is_present("customer_data", context)
        or not _is_present("access_roles", context)
        or not _is_present("data_retention", context)
    ):
        matched_ids.add("privacy_access_missing")
    if not _is_present("refund_policy", context) or not _is_present("escalation_owner", context):
        matched_ids.add("refund_escalation_missing")
    if not _is_present("cs_cases", context) or not _is_present("review_process", context):
        matched_ids.add("review_cs_process_missing")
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


def build_pos_cs_template(context: dict[str, Any]) -> str:
    tools = _value(context, "tools", "도구 후보 보완 필요")
    customer_data = _value(context, "customer_data", "고객 데이터 보완 필요")
    access_roles = _value(context, "access_roles", "접근 역할 보완 필요")
    return (
        "[도구 흐름도 초안]\n"
        f"- 업종/아이템: {_value(context, 'business_type', '미정')}\n"
        f"- 도구 후보: {tools}\n"
        f"- 주문·예약·결제 흐름: {_value(context, 'order_flow', '주문 흐름 보완 필요')}\n"
        f"- 예약/주문 도구: {_value(context, 'reservation_tool', '예약/주문 도구 보완 필요')}\n"
        f"- POS/키오스크: {_value(context, 'pos_type', 'POS 유형 보완 필요')} / {_value(context, 'kiosk_needed', '키오스크 필요 여부 보완 필요')}\n\n"
        "[연동 실패 수동 처리]\n"
        f"- 점검 항목: {_value(context, 'integration_checks', '연동 점검 항목 보완 필요')}\n"
        f"- 수동 처리 기준: {_value(context, 'manual_fallback', '수동 처리 기준 보완 필요')}\n\n"
        "[CS·리뷰·환불]\n"
        f"- CS 채널: {_value(context, 'cs_channel', 'CS 채널 보완 필요')}\n"
        f"- 주요 케이스: {_value(context, 'cs_cases', 'CS 케이스 보완 필요')}\n"
        f"- 리뷰 관리: {_value(context, 'review_process', '리뷰 관리 방식 보완 필요')}\n"
        f"- 환불 기준: {_value(context, 'refund_policy', '환불 기준 보완 필요')}\n"
        f"- 승인 담당: {_value(context, 'escalation_owner', '승인 담당 보완 필요')}\n\n"
        "[고객정보 접근권한]\n"
        f"- 데이터: {customer_data}\n"
        f"- 접근 역할: {access_roles}\n"
        f"- 보관/삭제 기준: {_value(context, 'data_retention', '보관/삭제 기준 보완 필요')}"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any], risk_rule_review: list[dict[str, str]]
) -> str:
    pack = load_pos_kiosk_cs_knowledge()["sources"]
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
    pos_cs_template: str,
) -> dict[str, Any]:
    pack = load_pos_kiosk_cs_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "pos_cs_template": pos_cs_template,
        "pos_cs_inputs": {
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
