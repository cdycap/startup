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
    / "kpi_performance"
)

CORE_FIELDS = {"business_type", "strategic_goal", "north_star_metric", "target_period"}
OPTIONAL_FIELDS = {
    "baseline_metrics",
    "target_metrics",
    "metric_owner",
    "data_sources",
    "review_cadence",
    "growth_experiments",
}


@lru_cache
def load_kpi_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_kpi_knowledge()["checklists"]["checklists"]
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
        "KPI 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"성과관리 운영을 위해 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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
    rules = load_kpi_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_kpi_fields")
    if not _is_present("baseline_metrics", context) and not bool(context.get("has_baseline_metrics")):
        matched_ids.add("baseline_missing")
    if not _is_present("target_metrics", context):
        matched_ids.add("target_missing")
    if not _is_present("metric_owner", context) and not bool(context.get("has_metric_owner")):
        matched_ids.add("owner_missing")
    if not _is_present("data_sources", context):
        matched_ids.add("data_source_missing")
    if not _is_present("review_cadence", context) or not _is_present("growth_experiments", context):
        matched_ids.add("review_action_gap")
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


def build_kpi_template(context: dict[str, Any]) -> str:
    return (
        "[KPI 트리 초안]\n"
        f"- 성장 목표: {_value(context, 'strategic_goal', '성장 목표 보완 필요')}\n"
        f"- 북극성 지표: {_value(context, 'north_star_metric', '북극성 지표 보완 필요')}\n"
        "- 획득 지표: 유입 채널별 신규 리드 또는 신규 고객\n"
        "- 활성 지표: 첫 핵심 행동 완료율과 재방문율\n"
        "- 수익 지표: 객단가, 전환율, 반복 구매 또는 구독 유지\n"
        "- 운영 지표: 처리 시간, 품질 이슈, 고객 문의 해결 속도\n\n"
        "[월간 KPI 리뷰 표 초안]\n"
        f"- 목표 기간/주기: {_value(context, 'target_period', '월간')}\n"
        f"- 현재 기준값: {_value(context, 'baseline_metrics', '기준값 보완 필요')}\n"
        f"- 목표값: {_value(context, 'target_metrics', '목표값 보완 필요')}\n"
        f"- 담당자: {_value(context, 'metric_owner', '담당자 보완 필요')}\n"
        f"- 데이터 출처: {_value(context, 'data_sources', '데이터 출처 보완 필요')}\n\n"
        "[다음 성장 실험]\n"
        f"- 실험 후보: {_value(context, 'growth_experiments', '병목 지표를 정한 뒤 실험 보완 필요')}"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any], risk_rule_review: list[dict[str, str]]
) -> str:
    pack = load_kpi_knowledge()["sources"]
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
    kpi_template: str,
) -> dict[str, Any]:
    pack = load_kpi_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "kpi_template": kpi_template,
        "kpi_inputs": {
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
