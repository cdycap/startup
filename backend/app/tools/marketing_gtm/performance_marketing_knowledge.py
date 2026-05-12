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
    / "performance_marketing"
)

CORE_FIELDS = {
    "business_type",
    "target_customer",
    "channel",
    "conversion_goal",
    "monthly_ad_budget",
}
OPTIONAL_FIELDS = {
    "target_cac",
    "average_order_value",
    "gross_margin_rate",
    "landing_page_status",
    "tracking_events",
    "experiment_duration_days",
    "stop_loss_rule",
}


@lru_cache
def load_performance_marketing_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "rubric": _load_json("rubric.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_performance_marketing_knowledge()["checklists"]["checklists"]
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
        "Performance Marketing 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"집행 전 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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
    rules = load_performance_marketing_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_campaign_fields")
    if not _is_present("tracking_events", context):
        matched_ids.add("tracking_events_missing")
    if not _is_present("landing_page_status", context):
        matched_ids.add("landing_status_unclear")
    if (
        not _is_present("target_cac", context)
        or not _is_present("average_order_value", context)
        or not _is_present("gross_margin_rate", context)
    ):
        matched_ids.add("cac_or_margin_missing")
    if not _is_present("stop_loss_rule", context):
        matched_ids.add("stop_loss_rule_missing")
    if _budget_too_low_for_duration(context):
        matched_ids.add("budget_too_low_for_duration")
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
    rubric = load_performance_marketing_knowledge()["rubric"]
    criteria_results: list[dict[str, Any]] = []
    total_score = 0
    max_score = 0
    for criterion in rubric["criteria"]:
        required_keys = [str(key) for key in criterion["required_keys"]]
        present = [key for key in required_keys if _is_present(key, context)]
        score = round(int(criterion["max_score"]) * len(present) / len(required_keys))
        max_score += int(criterion["max_score"])
        total_score += score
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


def build_campaign_template(context: dict[str, Any]) -> str:
    budget = context.get("monthly_ad_budget")
    target_cac = context.get("target_cac")
    goal_count = budget // target_cac if budget and target_cac else "계산 보완 필요"
    return (
        "[캠페인 가설 카드]\n"
        f"- 타깃 고객: {_value(context, 'target_customer', '타깃 고객 보완 필요')}\n"
        f"- 광고 채널: {_value(context, 'channel', '광고 채널 보완 필요')}\n"
        f"- 전환 목표: {_value(context, 'conversion_goal', '전환 목표 보완 필요')}\n"
        f"- 랜딩 상태: {_value(context, 'landing_page_status', '랜딩 상태 보완 필요')}\n"
        f"- 월 예산/목표 CAC: {_money(budget)} / {_money(target_cac)}\n"
        f"- 목표 전환 수: {goal_count}\n"
        f"- 전환 이벤트: {_value(context, 'tracking_events', '전환 이벤트 보완 필요')}\n"
        f"- 실험 기간: {_value(context, 'experiment_duration_days', '실험 기간 보완 필요')}일\n"
        f"- 중단/수정 기준: {_value(context, 'stop_loss_rule', '중단 기준 보완 필요')}\n\n"
        "[광고 실험표]\n"
        "| 실험명 | 타깃 | 채널 | 메시지 | 랜딩 CTA | 예산 | 기간 | 판정 지표 | 중단 기준 |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
        f"| 1차 실험 | {_value(context, 'target_customer', '보완 필요')} | "
        f"{_value(context, 'channel', '보완 필요')} | 메시지 2안 | "
        f"{_value(context, 'conversion_goal', '보완 필요')} | {_money(budget)} | "
        f"{_value(context, 'experiment_duration_days', '14')}일 | "
        "클릭/전환/CAC/품질 이벤트 | "
        f"{_value(context, 'stop_loss_rule', '보완 필요')} |"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any],
    risk_rule_review: list[dict[str, str]],
    readiness_rubric: dict[str, Any],
) -> str:
    pack = load_performance_marketing_knowledge()["sources"]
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
        f"[실행 준비도] {readiness_rubric['score']}/{readiness_rubric['max_score']} "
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
    campaign_template: str,
) -> dict[str, Any]:
    pack = load_performance_marketing_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "readiness_rubric": readiness_rubric,
        "campaign_template": campaign_template,
        "performance_inputs": {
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


def _money(value: object) -> str:
    if isinstance(value, int) and value > 0:
        return f"{value:,}원"
    return "보완 필요"


def _budget_too_low_for_duration(context: dict[str, Any]) -> bool:
    budget = context.get("monthly_ad_budget")
    duration = context.get("experiment_duration_days")
    if not isinstance(budget, int) or not isinstance(duration, int):
        return False
    return budget > 0 and duration > 0 and budget // max(duration, 1) < 10000
