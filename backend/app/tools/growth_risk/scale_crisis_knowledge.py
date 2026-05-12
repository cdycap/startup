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
    / "scale_crisis"
)

CORE_FIELDS = {
    "growth_objective",
    "expansion_target",
    "crisis_signal",
    "cash_runway_months",
    "has_unit_economics",
    "has_process_owner",
}
OPTIONAL_FIELDS = {
    "revenue_drop_percent",
    "churn_rate_percent",
    "success_criteria",
    "stop_loss_rule",
    "bottlenecks",
    "stabilization_actions",
    "review_cadence",
}


@lru_cache
def load_scale_crisis_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "rubric": _load_json("rubric.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_scale_crisis_knowledge()["checklists"]["checklists"]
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
        "Scale & Crisis 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"확장·위기 판단 전 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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
    rules = load_scale_crisis_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_scale_fields")
    if _num(context.get("cash_runway_months")) is not None and _num(
        context.get("cash_runway_months")
    ) < 3:
        matched_ids.add("cash_runway_high_risk")
    if _num(context.get("revenue_drop_percent")) is not None and _num(
        context.get("revenue_drop_percent")
    ) >= 20:
        matched_ids.add("revenue_drop_high_risk")
    if _num(context.get("churn_rate_percent")) is not None and _num(
        context.get("churn_rate_percent")
    ) >= 10:
        matched_ids.add("churn_high_risk")
    if not bool(context.get("has_unit_economics")):
        matched_ids.add("unit_economics_missing")
    if not bool(context.get("has_process_owner")):
        matched_ids.add("process_owner_missing")
    if not _is_present("success_criteria", context) or not _is_present(
        "stop_loss_rule", context
    ):
        matched_ids.add("success_stop_criteria_missing")
    if not _is_present("review_cadence", context):
        matched_ids.add("review_cadence_missing")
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
    rubric = load_scale_crisis_knowledge()["rubric"]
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


def build_scale_crisis_template(context: dict[str, Any]) -> str:
    return (
        "[확장 파일럿 카드]\n"
        f"- 성장 목표: {_value(context, 'growth_objective', '성장 목표 보완 필요')}\n"
        f"- 확장 대상: {_value(context, 'expansion_target', '확장 대상 보완 필요')}\n"
        f"- 위기 신호: {_value(context, 'crisis_signal', '위기 신호 없음 또는 보완 필요')}\n"
        f"- 성공 기준: {_value(context, 'success_criteria', '성공 기준 보완 필요')}\n"
        f"- 중단/철수 기준: {_value(context, 'stop_loss_rule', '중단 기준 보완 필요')}\n"
        f"- 담당자 여부: {_value(context, 'has_process_owner', '담당자 보완 필요')}\n"
        f"- 런웨이: {_value(context, 'cash_runway_months', '런웨이 보완 필요')}개월\n"
        f"- 단위경제성 확인: {_value(context, 'has_unit_economics', '단위경제성 보완 필요')}\n"
        f"- 현재 병목: {_value(context, 'bottlenecks', '병목 보완 필요')}\n"
        f"- 점검 주기: {_value(context, 'review_cadence', '점검 주기 보완 필요')}\n\n"
        "[위기 신호 대응표]\n"
        "| 위기 신호 | 현재값 | 즉시 조치 | 담당자 | 전문가 검토 |\n"
        "| --- | --- | --- | --- | --- |\n"
        f"| 런웨이 | {_value(context, 'cash_runway_months', '보완 필요')}개월 | 비용 통제/자금 계획 검토 | "
        f"{_value(context, 'has_process_owner', '보완 필요')} | finance_tax_cashflow_runway |\n"
        f"| 매출 감소 | {_value(context, 'revenue_drop_percent', '보완 필요')}% | 채널/가격/운영 원인 분해 | "
        "담당자 지정 | 필요 시 전문가 |\n"
        f"| 이탈률 | {_value(context, 'churn_rate_percent', '보완 필요')}% | 온보딩/리텐션 개선 | "
        "담당자 지정 | 필요 시 전문가 |\n\n"
        "[피벗·철수 의사결정]\n"
        f"- 계속할 조건: {_value(context, 'success_criteria', '성공 기준 보완 필요')}\n"
        f"- 축소/철수할 조건: {_value(context, 'stop_loss_rule', '중단 기준 보완 필요')}\n"
        f"- 안정화 액션: {_value(context, 'stabilization_actions', '안정화 액션 보완 필요')}"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any],
    risk_rule_review: list[dict[str, str]],
    readiness_rubric: dict[str, Any],
) -> str:
    pack = load_scale_crisis_knowledge()["sources"]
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
        f"[확장·위기 준비도] {readiness_rubric['score']}/{readiness_rubric['max_score']} "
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
    scale_crisis_template: str,
) -> dict[str, Any]:
    pack = load_scale_crisis_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "readiness_rubric": readiness_rubric,
        "scale_crisis_template": scale_crisis_template,
        "scale_crisis_inputs": {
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
    if isinstance(value, int | float):
        return True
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
    if isinstance(value, int | float):
        return str(value)
    if isinstance(value, list | tuple | set):
        values = [str(item).strip() for item in value if str(item).strip()]
        return ", ".join(values) if values else default
    text = str(value).strip()
    return text if text and "미정" not in text else default


def _num(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int | float):
        return float(value)
    try:
        return float(str(value).strip())
    except ValueError:
        return None
