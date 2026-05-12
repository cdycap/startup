import json
from functools import lru_cache
from pathlib import Path
from typing import Any


KNOWLEDGE_DIR = (
    Path(__file__).resolve().parents[2]
    / "agents"
    / "subagents"
    / "growth_risk"
    / "knowledge"
    / "data_dashboard"
)

CORE_FIELDS = {
    "business_type",
    "data_sources",
    "tracking_tool",
    "dashboard_owner",
}
OPTIONAL_FIELDS = {
    "has_customer_events",
    "has_revenue_data",
    "refresh_cadence",
    "dashboard_tool",
    "alert_rules",
    "review_cadence",
    "metric_definitions",
}


@lru_cache
def load_data_dashboard_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "rubric": _load_json("rubric.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_data_dashboard_knowledge()["checklists"]["checklists"]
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
        "Data Dashboard 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"운영 전 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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
    rules = load_data_dashboard_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_dashboard_fields")
    if not _is_present("data_sources", context):
        matched_ids.add("data_source_missing")
    if not _is_present("tracking_tool", context):
        matched_ids.add("tracking_tool_missing")
    if not _is_present("dashboard_owner", context):
        matched_ids.add("dashboard_owner_missing")
    if not bool(context.get("has_customer_events")):
        matched_ids.add("customer_event_missing")
    if not bool(context.get("has_revenue_data")):
        matched_ids.add("revenue_data_missing")
    if not _is_present("review_cadence", context) or not _is_present(
        "alert_rules", context
    ):
        matched_ids.add("review_or_alert_missing")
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
    rubric = load_data_dashboard_knowledge()["rubric"]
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


def build_dashboard_template(context: dict[str, Any]) -> str:
    return (
        "[지표 원천 데이터 맵]\n"
        f"- 업종/창업아이템: {_value(context, 'business_type', '업종 보완 필요')}\n"
        f"- 데이터 소스: {_value(context, 'data_sources', '데이터 소스 보완 필요')}\n"
        f"- 수집 도구: {_value(context, 'tracking_tool', '추적 도구 보완 필요')}\n"
        f"- 대시보드 도구: {_value(context, 'dashboard_tool', '대시보드 도구 보완 필요')}\n"
        f"- 갱신 주기: {_value(context, 'refresh_cadence', '갱신 주기 보완 필요')}\n"
        f"- 담당자: {_value(context, 'dashboard_owner', '담당자 보완 필요')}\n"
        f"- 지표 정의: {_value(context, 'metric_definitions', '지표 정의 보완 필요')}\n"
        f"- 이상신호 기준: {_value(context, 'alert_rules', '알림 기준 보완 필요')}\n"
        f"- 리뷰 주기: {_value(context, 'review_cadence', '리뷰 주기 보완 필요')}\n\n"
        "[대시보드 섹션 초안]\n"
        "1. 매출: 매출, 객단가, 반복매출, 환불\n"
        "2. 고객: 신규, 활성, 재방문, 이탈, 세그먼트\n"
        "3. 마케팅: 채널별 유입, 전환율, CAC, 캠페인 비용\n"
        "4. 운영: 처리량, 병목, 재고/CS, 품질 이슈\n"
        "5. 제품/서비스: 핵심 행동, 온보딩, 사용 빈도, 유지율\n\n"
        "[주간 데이터 리뷰]\n"
        "- 좋아진 지표:\n"
        "- 악화된 지표:\n"
        "- 원인 가설:\n"
        "- 확인할 원천 데이터:\n"
        "- 다음 액션:\n"
        f"- 담당자: {_value(context, 'dashboard_owner', '담당자 보완 필요')}"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any],
    risk_rule_review: list[dict[str, str]],
    readiness_rubric: dict[str, Any],
) -> str:
    pack = load_data_dashboard_knowledge()["sources"]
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
        f"[대시보드 준비도] {readiness_rubric['score']}/{readiness_rubric['max_score']} "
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
    dashboard_template: str,
) -> dict[str, Any]:
    pack = load_data_dashboard_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "readiness_rubric": readiness_rubric,
        "dashboard_template": dashboard_template,
        "data_dashboard_inputs": {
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
    if isinstance(value, bool):
        return value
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
    if isinstance(value, bool):
        return "예" if value else "아니오"
    if isinstance(value, list | tuple | set):
        values = [str(item).strip() for item in value if str(item).strip()]
        return ", ".join(values) if values else default
    text = str(value).strip()
    return text if text and "미정" not in text else default
