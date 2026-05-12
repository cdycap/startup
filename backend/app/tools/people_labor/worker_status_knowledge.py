import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.schemas.agent_contract import ImpactLevel
from app.tools.people_labor.worker_status_tool import Signal


KNOWLEDGE_DIR = (
    Path(__file__).resolve().parents[2]
    / "agents"
    / "subagents"
    / "people_labor"
    / "knowledge"
    / "hr_compliance_classification"
)


@lru_cache
def load_worker_status_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_worker_status_knowledge()["checklists"]["checklists"]
    required_items = [
        item
        for checklist in checklists
        for item in checklist["items"]
        if item.get("required")
    ]
    optional_items = [
        item
        for checklist in checklists
        for item in checklist["items"]
        if not item.get("required")
    ]
    missing_required = [item for item in required_items if not _is_present(item["key"], context)]
    missing_optional = [item for item in optional_items if not _is_present(item["key"], context)]
    present_required = [
        str(item["label"]) for item in required_items if _is_present(item["key"], context)
    ]
    impact: ImpactLevel = "high" if len(missing_required) >= 4 else "medium" if missing_required else "low"
    return {
        "detail": (
            "근로자성 실태 체크리스트 기준으로 "
            f"확인된 필수 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
            f"보완할 필수 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
            f"독립사업자성 보강 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
        ),
        "impact": impact,
        "missing_required_keys": [str(item["key"]) for item in missing_required],
        "missing_required_labels": [str(item["label"]) for item in missing_required],
        "missing_independence_keys": [str(item["key"]) for item in missing_optional],
        "missing_independence_labels": [str(item["label"]) for item in missing_optional],
        "checklist_titles": [str(checklist["title"]) for checklist in checklists],
    }


def build_risk_rule_review(
    context: dict[str, Any],
    checklist_gap_review: dict[str, Any],
    risk_signals: list[Signal],
    independence_signals: list[Signal],
    level: ImpactLevel,
) -> list[dict[str, str]]:
    rules = load_worker_status_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = {"expert_review_required"}
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_worker_status_facts")
    if level == "high":
        matched_ids.add("high_subordination_risk")
    if _is_freelancer_like(context) and risk_signals:
        matched_ids.add("freelancer_contract_conflict")
    if not independence_signals or checklist_gap_review["missing_independence_keys"]:
        matched_ids.add("independence_evidence_weak")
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


def build_operation_template(context: dict[str, Any]) -> str:
    return (
        "| 항목 | 현재 값 | 확인 포인트 |\n"
        "| --- | --- | --- |\n"
        f"| 계약서상 형태 | {context['worker_type']} | 프리랜서/외주/파트타임/정규직 |\n"
        f"| 계약서 명칭 | {context['contract_name']} | 용역계약/업무위탁/근로계약 등 |\n"
        f"| 업무 역할 | {context['role']} | 실제 맡기는 업무 |\n"
        f"| 보수 방식 | {context['payment_type']} | 월급/시급/건별/성과물 단위 |\n"
        f"| 고정 근무시간 | {_bool_label(context['fixed_schedule'])} | 회사가 요일·시간을 정하는지 |\n"
        f"| 근무장소 지정 | {_bool_label(context['work_location_controlled'])} | 회사가 장소를 지정하는지 |\n"
        f"| 지휘감독 | {context['supervision_level']} | 업무 방식·순서·보고 통제 수준 |\n"
        f"| 대체 수행 | {_bool_label(context['can_substitute'])} | 본인 외 제3자가 수행 가능한지 |\n"
        f"| 복수 고객 | {_bool_label(context['has_multiple_clients'])} | 다른 고객과 거래 가능한지 |"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any],
    risk_rule_review: list[dict[str, str]],
    score: int,
    level: ImpactLevel,
) -> str:
    pack = load_worker_status_knowledge()["sources"]
    source_lines = [
        f"- {source['title']}: {source['summary']}" for source in pack["sources"]
    ]
    risk_lines = [
        f"- {rule['level']}: {rule['message']}" for rule in risk_rule_review
    ]
    return (
        f"지식팩: {pack['pack_id']} / version {pack['version']}\n"
        f"예비 점수: {score}, 레벨: {level}\n"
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
    risk_signals: list[Signal],
    independence_signals: list[Signal],
    score: int,
    level: ImpactLevel,
    operation_template: str,
) -> dict[str, Any]:
    pack = load_worker_status_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "score": score,
        "level": level,
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "risk_signals": [dict(signal) for signal in risk_signals],
        "independence_signals": [dict(signal) for signal in independence_signals],
        "operation_template": operation_template,
        "source_ids": [str(source["doc_id"]) for source in pack["sources"]],
    }


def _load_json(filename: str) -> dict[str, Any]:
    return json.loads((KNOWLEDGE_DIR / filename).read_text(encoding="utf-8"))


def _is_present(key: str, context: dict[str, Any]) -> bool:
    value = context.get(key)
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip()) and "미정" not in value
    return True


def _is_freelancer_like(context: dict[str, Any]) -> bool:
    text = f"{context.get('worker_type', '')} {context.get('contract_name', '')}".lower()
    return any(keyword in text for keyword in ["freelancer", "contractor", "프리랜서", "외주", "용역", "도급"])


def _bool_label(value: bool | None) -> str:
    if value is True:
        return "예"
    if value is False:
        return "아니오"
    return "미정"
