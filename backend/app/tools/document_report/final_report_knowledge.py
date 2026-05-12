import json
from functools import lru_cache
from pathlib import Path
from typing import Any


KNOWLEDGE_DIR = (
    Path(__file__).resolve().parents[2]
    / "agents"
    / "subagents"
    / "document_report"
    / "knowledge"
    / "final_onepager_qa"
)

CORE_FIELDS = {"session_summary", "key_findings", "next_actions"}
OPTIONAL_FIELDS = {
    "unresolved_risks",
    "high_risk_domains",
    "target_audience",
    "output_format",
    "source_list",
    "numeric_claims",
    "owner_map",
    "decision_deadline",
    "qa_focus",
}


@lru_cache
def load_final_report_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "rubric": _load_json("rubric.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_final_report_knowledge()["checklists"]["checklists"]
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
        "Final Report 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"최종 제출 전 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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


def build_rubric_review(context: dict[str, Any]) -> dict[str, Any]:
    rubric = load_final_report_knowledge()["rubric"]
    rows: list[dict[str, Any]] = []
    total_score = 0
    total_weight = 0
    for item in rubric["criteria"]:
        required_keys = [str(key) for key in item["required_keys"]]
        present = [key for key in required_keys if _is_present(key, context)]
        missing = [key for key in required_keys if key not in present]
        weight = int(item["max_score"])
        score = round(weight * (len(present) / len(required_keys)))
        total_score += score
        total_weight += weight
        rows.append(
            {
                "id": str(item["key"]),
                "title": str(item["label"]),
                "weight": weight,
                "score": score,
                "present_keys": present,
                "missing_keys": missing,
            }
        )
    return {
        "rubric_id": rubric["rubric_id"],
        "version": rubric["version"],
        "score": total_score,
        "max_score": total_weight,
        "rows": rows,
        "detail": _format_rubric_detail(total_score, total_weight, rows),
    }


def build_risk_rule_review(
    context: dict[str, Any], checklist_gap_review: dict[str, Any]
) -> list[dict[str, str]]:
    rules = load_final_report_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_final_report_fields")
    if not _is_present("unresolved_risks", context):
        matched_ids.add("unresolved_risks_missing")
    if _is_present("high_risk_domains", context):
        matched_ids.add("high_risk_expert_review_needed")
    if not _is_present("source_list", context):
        matched_ids.add("source_list_missing")
    if _is_present("numeric_claims", context):
        matched_ids.add("numeric_claims_need_review")
    if not _is_present("owner_map", context) or not _is_present(
        "decision_deadline", context
    ):
        matched_ids.add("owner_or_deadline_missing")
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


def build_final_report_template(context: dict[str, Any]) -> str:
    return (
        "[최종 리포트]\n"
        f"1. 상담 요약: {_value(context, 'session_summary', '상담 요약 보완 필요')}\n"
        "2. 현재 창업 단계와 핵심 판단: 상담 요약에서 도출\n"
        f"3. 주요 발견과 근거: {_value(context, 'key_findings', '주요 발견 보완 필요')}\n"
        f"4. 미해결 리스크: {_value(context, 'unresolved_risks', '미해결 리스크 보완 필요')}\n"
        f"5. P0/P1/P2 실행계획: {_value(context, 'next_actions', '다음 액션 보완 필요')}\n"
        f"6. 전문가 검토 필요 항목: {_value(context, 'high_risk_domains', '전문가 검토 항목 보완 필요')}\n"
        f"7. 다음 의사결정일: {_value(context, 'decision_deadline', '결정일 보완 필요')}\n\n"
        "[원페이지 브리프]\n"
        f"- 핵심 결론: {_value(context, 'session_summary', '상담 요약 보완 필요')}\n"
        f"- 지금 바로 할 일: {_value(context, 'next_actions', '다음 액션 보완 필요')}\n"
        f"- 보류/확인할 일: {_value(context, 'unresolved_risks', '미해결 리스크 보완 필요')}\n"
        f"- 필요한 전문가 검토: {_value(context, 'high_risk_domains', '고위험 도메인 보완 필요')}\n"
        f"- 담당자: {_value(context, 'owner_map', '담당자 보완 필요')}\n"
        f"- 다음 결정일: {_value(context, 'decision_deadline', '결정일 보완 필요')}\n\n"
        "[예상 Q&A]\n"
        "Q1. 지금 가장 먼저 해야 할 일은?\n"
        f"A. {_first_item(context.get('next_actions'), '다음 액션 보완 필요')}\n\n"
        "Q2. 가장 큰 리스크는 무엇이고 어떻게 확인하나?\n"
        f"A. {_first_item(context.get('unresolved_risks'), '미해결 리스크 보완 필요')}\n\n"
        "Q3. 숫자와 출처 중 다시 검증할 것은?\n"
        f"A. 숫자 주장: {_value(context, 'numeric_claims', '숫자 주장 없음 또는 보완 필요')} / "
        f"출처: {_value(context, 'source_list', '출처 보완 필요')}\n\n"
        "Q4. 전문가에게 가져갈 자료는?\n"
        f"A. {_value(context, 'high_risk_domains', '전문가 검토 항목 보완 필요')}"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any],
    rubric_review: dict[str, Any],
    risk_rule_review: list[dict[str, str]],
) -> str:
    pack = load_final_report_knowledge()["sources"]
    source_lines = [
        f"- {source['title']}: {source['summary']}" for source in pack["sources"]
    ]
    risk_lines = [
        f"- {rule['level']}: {rule['message']}" for rule in risk_rule_review
    ]
    return (
        f"지식팩: {pack['pack_id']} / version {pack['version']}\n"
        f"{checklist_gap_review['detail']}\n"
        f"최종 리포트 루브릭 준비도: {rubric_review['score']}/{rubric_review['max_score']}점\n\n"
        "[참조 지식]\n"
        + "\n".join(source_lines)
        + "\n\n[적용된 위험 규칙]\n"
        + ("\n".join(risk_lines) if risk_lines else "- 현재 추가 위험 규칙 없음")
    )


def build_knowledge_artifacts(
    context: dict[str, Any],
    checklist_gap_review: dict[str, Any],
    rubric_review: dict[str, Any],
    risk_rule_review: list[dict[str, str]],
    final_report_template: str,
) -> dict[str, Any]:
    pack = load_final_report_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "rubric_review": rubric_review,
        "matched_risk_rules": risk_rule_review,
        "final_report_template": final_report_template,
        "final_report_inputs": {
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
        return ", ".join(values) if values else default
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    text = str(value).strip()
    return text if text and "미정" not in text else default


def _first_item(value: object, default: str) -> str:
    if isinstance(value, list | tuple) and value:
        return str(value[0])
    text = str(value).strip() if value is not None else ""
    return text or default


def _format_rubric_detail(
    total_score: int, total_weight: int, rows: list[dict[str, Any]]
) -> str:
    lines = [f"최종 리포트 루브릭 준비도: {total_score}/{total_weight}점"]
    for row in rows:
        missing = ", ".join(row["missing_keys"]) if row["missing_keys"] else "없음"
        lines.append(
            f"- {row['title']}: {row['score']}/{row['weight']}점, 보완 키: {missing}"
        )
    return "\n".join(lines)
