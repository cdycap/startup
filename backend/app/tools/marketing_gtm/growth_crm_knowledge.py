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
    / "growth_crm"
)

CORE_FIELDS = {
    "business_type",
    "customer_segment",
    "funnel_stage",
    "crm_channel",
    "retention_goal",
}
OPTIONAL_FIELDS = {
    "review_goal",
    "coupon_offer",
    "message_timing",
    "consent_status",
    "personal_data_used",
    "unsubscribe_flow",
    "success_metric",
}


@lru_cache
def load_growth_crm_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "rubric": _load_json("rubric.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_growth_crm_knowledge()["checklists"]["checklists"]
    items = [item for checklist in checklists for item in checklist["items"]]
    required_items = [item for item in items if item.get("required")]
    missing_required = [
        item for item in required_items if not _is_present(str(item["key"]), context)
    ]
    missing_optional = [
        item
        for item in items
        if not item.get("required") and not _is_present(str(item["key"]), context)
    ]
    present_required = [
        str(item["label"])
        for item in required_items
        if _is_present(str(item["key"]), context)
    ]
    impact = "high" if missing_required else "medium" if missing_optional else "low"
    detail = (
        "Growth & CRM 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"CRM 발송 전 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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
    rules = load_growth_crm_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_crm_fields")
    if not _is_present("consent_status", context):
        matched_ids.add("consent_status_missing")
    if not _is_present("personal_data_used", context):
        matched_ids.add("personal_data_missing")
    if not _is_present("message_timing", context):
        matched_ids.add("message_timing_missing")
    if _is_present("coupon_offer", context) and not _is_present(
        "success_metric", context
    ):
        matched_ids.add("coupon_dependency_risk")
    if not _is_present("success_metric", context):
        matched_ids.add("measurement_missing")
    if not _is_present("unsubscribe_flow", context):
        matched_ids.add("unsubscribe_flow_missing")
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


def build_readiness_rubric(context: dict[str, Any]) -> dict[str, Any]:
    rubric = load_growth_crm_knowledge()["rubric"]
    criteria_results: list[dict[str, Any]] = []
    total_score = 0
    max_score = 0
    for criterion in rubric["criteria"]:
        required_keys = [str(key) for key in criterion["required_keys"]]
        present = [key for key in required_keys if _is_present(key, context)]
        score = round(int(criterion["max_score"]) * len(present) / len(required_keys))
        total_score += score
        max_score += int(criterion["max_score"])
        criteria_results.append(
            {
                "key": str(criterion["key"]),
                "label": str(criterion["label"]),
                "score": score,
                "max_score": int(criterion["max_score"]),
                "missing_keys": [key for key in required_keys if key not in present],
            }
        )
    level = "high" if total_score >= 80 else "medium" if total_score >= 55 else "low"
    return {
        "rubric_id": rubric["rubric_id"],
        "version": rubric["version"],
        "score": total_score,
        "max_score": max_score,
        "level": level,
        "criteria": criteria_results,
    }


def build_crm_template(context: dict[str, Any]) -> str:
    return (
        "[CRM 시나리오 카드]\n"
        f"- 고객 세그먼트: {_value(context, 'customer_segment', '고객 세그먼트 보완 필요')}\n"
        f"- 퍼널 단계: {_value(context, 'funnel_stage', '퍼널 단계 보완 필요')}\n"
        f"- CRM 채널: {_value(context, 'crm_channel', 'CRM 채널 보완 필요')}\n"
        f"- 발송 시점: {_value(context, 'message_timing', '발송 시점 보완 필요')}\n"
        f"- 리텐션/재방문 목표: {_value(context, 'retention_goal', '리텐션 목표 보완 필요')}\n"
        f"- 리뷰 목표: {_value(context, 'review_goal', '리뷰 목표 보완 필요')}\n"
        f"- 혜택/쿠폰: {_value(context, 'coupon_offer', '혜택 보완 필요')}\n"
        f"- 성공 지표: {_value(context, 'success_metric', '성과 지표 보완 필요')}\n"
        f"- 수신 동의 상태: {_value(context, 'consent_status', '수신 동의 보완 필요')}\n"
        f"- 사용할 개인정보: {_value(context, 'personal_data_used', '개인정보 항목 보완 필요')}\n"
        f"- 수신 거부 방법: {_value(context, 'unsubscribe_flow', '수신 거부 방법 보완 필요')}\n\n"
        "[메시지 플로우]\n"
        f"1. 트리거: {_value(context, 'funnel_stage', '퍼널 단계 보완 필요')}\n"
        f"2. 1차 메시지: {_value(context, 'retention_goal', '목표 보완 필요')} 안내\n"
        f"3. 후속 메시지: {_value(context, 'review_goal', '리뷰/후속 행동 보완 필요')}\n"
        f"4. 쿠폰/혜택: {_value(context, 'coupon_offer', '혜택 보완 필요')}\n"
        f"5. 수신 거부 안내: {_value(context, 'unsubscribe_flow', '보완 필요')}\n"
        f"6. 성공 이벤트: {_value(context, 'success_metric', '성과 지표 보완 필요')}\n\n"
        "[개인정보/PIPA Handoff]\n"
        f"- 발송 채널: {_value(context, 'crm_channel', '채널 보완 필요')}\n"
        f"- 수집·사용 개인정보: {_value(context, 'personal_data_used', '개인정보 항목 보완 필요')}\n"
        f"- 마케팅 수신 동의 방식: {_value(context, 'consent_status', '수신 동의 보완 필요')}\n"
        f"- 수신 거부 방법: {_value(context, 'unsubscribe_flow', '수신 거부 보완 필요')}"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any],
    risk_rule_review: list[dict[str, str]],
    readiness_rubric: dict[str, Any],
) -> str:
    pack = load_growth_crm_knowledge()["sources"]
    source_lines = [
        f"- {source['title']}: {source['summary']}" for source in pack["sources"]
    ]
    risk_lines = [
        f"- {rule['level']}: {rule['message']}" for rule in risk_rule_review
    ]
    rubric_lines = [
        f"- {item['label']}: {item['score']}/{item['max_score']}"
        for item in readiness_rubric["criteria"]
    ]
    return (
        f"지식팩: {pack['pack_id']} / version {pack['version']}\n"
        f"{checklist_gap_review['detail']}\n\n"
        f"[CRM 실행 준비도] {readiness_rubric['score']}/{readiness_rubric['max_score']} "
        f"({readiness_rubric['level']})\n"
        + "\n".join(rubric_lines)
        + "\n\n[참조 지식]\n"
        + "\n".join(source_lines)
        + "\n\n[적용된 위험 규칙]\n"
        + ("\n".join(risk_lines) if risk_lines else "- 현재 추가 위험 규칙 없음")
    )


def build_knowledge_artifacts(
    context: dict[str, Any],
    checklist_gap_review: dict[str, Any],
    risk_rule_review: list[dict[str, str]],
    readiness_rubric: dict[str, Any],
    crm_template: str,
) -> dict[str, Any]:
    pack = load_growth_crm_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "readiness_rubric": readiness_rubric,
        "crm_template": crm_template,
        "growth_crm_inputs": {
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
        stripped = value.strip()
        return bool(stripped) and "미정" not in stripped and "보완 필요" not in stripped
    if isinstance(value, list | tuple | set | dict):
        return bool(value)
    return True


def _value(context: dict[str, Any], key: str, default: str) -> str:
    value = context.get(key)
    if value is None:
        return default
    if isinstance(value, list | tuple | set):
        values = [str(item).strip() for item in value if str(item).strip()]
        return " / ".join(values) if values else default
    text = str(value).strip()
    return text if text and "미정" not in text else default
