import json
from functools import lru_cache
from pathlib import Path
from typing import Any


KNOWLEDGE_DIR = (
    Path(__file__).resolve().parents[2]
    / "agents"
    / "subagents"
    / "marketing_gtm"
    / "knowledge"
    / "strategy"
)

CORE_FIELDS = {
    "business_type",
    "stage",
    "target_customer",
    "problem",
    "offer",
    "channel",
    "launch_goal",
    "traction_goal",
}
OPTIONAL_FIELDS = {
    "sales_model",
    "budget",
    "conversion_action",
    "success_metric",
    "launch_window",
    "handoff_focus",
}


@lru_cache
def load_gtm_strategy_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_gtm_strategy_knowledge()["checklists"]["checklists"]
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
        "GTM Strategy 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"첫 실험 전 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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
    rules = load_gtm_strategy_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_gtm_fields")
    if not _is_present("target_customer", context) or not _is_present("problem", context):
        matched_ids.add("icp_or_problem_unclear")
    if not _is_present("offer", context) or not _is_present("conversion_action", context):
        matched_ids.add("offer_or_conversion_missing")
    if not _is_present("traction_goal", context) or not _is_present("success_metric", context):
        matched_ids.add("measurement_missing")
    if not _is_present("budget", context) or not _is_present("launch_window", context):
        matched_ids.add("budget_or_window_missing")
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


def build_gtm_template(context: dict[str, Any]) -> str:
    return (
        "[GTM 가설 카드]\n"
        f"- ICP: {_value(context, 'target_customer', '타깃 고객 보완 필요')}\n"
        f"- 고객 문제: {_value(context, 'problem', '고객 문제 보완 필요')}\n"
        f"- 핵심 제안: {_value(context, 'offer', '핵심 제안 보완 필요')}\n"
        f"- 우선 채널: {_value(context, 'channel', '우선 채널 보완 필요')}\n"
        f"- 첫 전환 행동: {_value(context, 'conversion_action', '전환 행동 보완 필요')}\n"
        f"- 성공 기준: {_value(context, 'success_metric', '성공 기준 보완 필요')}\n"
        f"- 실험 기간/예산: {_value(context, 'launch_window', '기간 보완 필요')} / {_value(context, 'budget', '예산 보완 필요')}\n\n"
        "[출시 순서 초안]\n"
        "1. ICP 1개 선택\n"
        "2. 문제·오퍼 문장 작성\n"
        "3. 우선 채널 1개에서 메시지 테스트\n"
        "4. 랜딩/상담/예약 CTA 연결\n"
        "5. 전환 행동과 이탈 지점 기록\n"
        "6. 반복 반응이 있는 메시지만 확장\n\n"
        "[후속 작업]\n"
        f"- handoff: {_value(context, 'handoff_focus', '브랜드/콘텐츠/광고/CRM 중 후속 방향 보완 필요')}"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any], risk_rule_review: list[dict[str, str]]
) -> str:
    pack = load_gtm_strategy_knowledge()["sources"]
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
    gtm_template: str,
) -> dict[str, Any]:
    pack = load_gtm_strategy_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "gtm_template": gtm_template,
        "gtm_inputs": {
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
