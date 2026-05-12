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
    / "contract_insurance"
)


@lru_cache
def load_contract_insurance_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_contract_insurance_knowledge()["checklists"]["checklists"]
    required_items = [
        item
        for checklist in checklists
        for item in checklist["items"]
        if item.get("required")
    ]
    missing_items = [item for item in required_items if not _is_present(item["key"], context)]
    present_labels = [
        str(item["label"]) for item in required_items if _is_present(item["key"], context)
    ]
    missing_labels = [str(item["label"]) for item in missing_items]
    impact = "high" if missing_items else "medium"

    if missing_items:
        detail = (
            "필수 계약 체크리스트 기준으로 "
            f"확인된 항목은 {', '.join(present_labels) if present_labels else '없음'}입니다. "
            f"보완할 항목은 {', '.join(missing_labels)}입니다."
        )
    else:
        detail = "필수 계약 체크리스트의 핵심 항목이 모두 입력되어 계약서 초안 검토 단계로 넘어갈 수 있습니다."

    return {
        "detail": detail,
        "impact": impact,
        "missing_required_keys": [str(item["key"]) for item in missing_items],
        "missing_required_labels": missing_labels,
        "checklist_titles": [str(checklist["title"]) for checklist in checklists],
    }


def build_contract_terms_template(context: dict[str, Any]) -> str:
    wage = _wage_label(context)
    return (
        "| 항목 | 현재 값 | 계약 전 확인 |\n"
        "| --- | --- | --- |\n"
        f"| 근무 형태 | {context['employment_type']} | 정규직/계약직/파트타임/프리랜서 구분 |\n"
        f"| 업무내용 | {context['job_description']} | 실제 맡길 업무와 공고 문구 일치 |\n"
        f"| 근무장소 | {context['work_location']} | 현장/원격/혼합 근무 기준 |\n"
        f"| 근무일·시간 | {context['work_schedule']} | 주 소정근로시간과 휴게시간 산정 |\n"
        f"| 임금/보상 | {wage} | 최저임금, 주휴수당 포함 여부 |\n"
        f"| 휴게시간 | {_value_or_missing(context['break_minutes'], '분')} | 1일 근로시간 기준 충족 여부 |\n"
        f"| 계약기간 | {context['contract_period']} | 입사일, 종료일, 수습기간 |\n"
        f"| 4대보험 | {context['insurance_status']} | 적용 대상 여부와 신고 주체 |"
    )


def build_risk_rule_review(
    context: dict[str, Any], missing_required_keys: list[str]
) -> list[dict[str, str]]:
    rules = load_contract_insurance_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = {"expert_review_required"}

    if missing_required_keys:
        matched_ids.add("missing_required_contract_terms")
    if (
        context["hourly_wage"] is None
        and context["monthly_wage"] is None
        or context["weekly_hours"] is None
        or context["daily_hours"] is None
    ):
        matched_ids.add("wage_or_hours_unknown")
    if context["employment_type"].lower() in {
        "freelancer",
        "프리랜서",
        "contractor",
        "외주",
        "용역",
    }:
        matched_ids.add("freelancer_worker_status_overlap")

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


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any], risk_rule_review: list[dict[str, str]]
) -> str:
    pack = load_contract_insurance_knowledge()["sources"]
    source_summaries = [
        f"{source['title']}: {source['summary']}"
        for source in pack["sources"]
    ]
    risk_lines = [
        f"- {rule['level']}: {rule['message']}"
        for rule in risk_rule_review
    ]
    return (
        f"지식팩: {pack['pack_id']} / version {pack['version']}\n"
        f"{checklist_gap_review['detail']}\n\n"
        "[참조 지식]\n"
        + "\n".join(f"- {summary}" for summary in source_summaries)
        + "\n\n[적용된 위험 규칙]\n"
        + ("\n".join(risk_lines) if risk_lines else "- 현재 추가 위험 규칙 없음")
    )


def build_knowledge_artifacts(
    context: dict[str, Any],
    checklist_gap_review: dict[str, Any],
    risk_rule_review: list[dict[str, str]],
) -> dict[str, Any]:
    pack = load_contract_insurance_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "contract_terms": {
            "business_type": context["business_type"],
            "employment_type": context["employment_type"],
            "job_description": context["job_description"],
            "work_location": context["work_location"],
            "work_schedule": context["work_schedule"],
            "weekly_hours": context["weekly_hours"],
            "daily_hours": context["daily_hours"],
            "break_minutes": context["break_minutes"],
            "hourly_wage": context["hourly_wage"],
            "monthly_wage": context["monthly_wage"],
            "contract_period": context["contract_period"],
            "insurance_status": context["insurance_status"],
        },
        "source_ids": [str(source["doc_id"]) for source in pack["sources"]],
    }


def _load_json(filename: str) -> dict[str, Any]:
    return json.loads((KNOWLEDGE_DIR / filename).read_text(encoding="utf-8"))


def _is_present(key: str, context: dict[str, Any]) -> bool:
    if key == "wage":
        return context["hourly_wage"] is not None or context["monthly_wage"] is not None
    if key == "break_minutes":
        return context["break_minutes"] is not None or (
            context["daily_hours"] is not None and context["daily_hours"] < 4
        )
    value = context.get(key)
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip()) and "미정" not in value
    return True


def _wage_label(context: dict[str, Any]) -> str:
    if context["hourly_wage"] is not None:
        return f"시급 {context['hourly_wage']:,}원"
    if context["monthly_wage"] is not None:
        return f"월급 {context['monthly_wage']:,}원"
    return "임금/보상 미정"


def _value_or_missing(value: object, suffix: str = "") -> str:
    if value is None:
        return "미정"
    return f"{value}{suffix}"
