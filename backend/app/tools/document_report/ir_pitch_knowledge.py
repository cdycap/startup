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
    / "ir_pitch_deck"
)

CORE_FIELDS = {"business_name", "problem", "solution", "target_customer"}
IR_OPTIONAL_FIELDS = {
    "business_model",
    "traction",
    "market_size",
    "competition",
    "gtm_strategy",
    "team",
    "investment_ask",
    "use_of_funds",
    "milestones",
}
NUMERIC_FIELD_HINTS = {
    "market_size",
    "sales_forecast",
    "revenue_projection",
    "investment_ask",
    "use_of_funds",
    "cac",
    "ltv",
    "mrr",
    "arr",
}


@lru_cache
def load_ir_pitch_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "rubric": _load_json("rubric.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_ir_pitch_knowledge()["checklists"]["checklists"]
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
        "IR 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"투자자 설득을 위해 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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
    rubric = load_ir_pitch_knowledge()["rubric"]["rubric"]
    rows: list[dict[str, Any]] = []
    total_score = 0
    total_weight = 0
    for item in rubric:
        required_keys = [str(key) for key in item["required_keys"]]
        present = [key for key in required_keys if _is_present(key, context)]
        missing = [key for key in required_keys if key not in present]
        weight = int(item["weight"])
        score = round(weight * (len(present) / len(required_keys))) if required_keys else weight
        total_score += score
        total_weight += weight
        rows.append(
            {
                "id": str(item["id"]),
                "title": str(item["title"]),
                "weight": weight,
                "score": score,
                "present_keys": present,
                "missing_keys": missing,
                "guide": str(item["guide"]),
            }
        )
    return {
        "score": total_score,
        "max_score": total_weight,
        "rows": rows,
        "detail": _format_rubric_detail(total_score, total_weight, rows),
    }


def build_risk_rule_review(
    context: dict[str, Any], checklist_gap_review: dict[str, Any]
) -> list[dict[str, str]]:
    rules = load_ir_pitch_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_ir_fields")
    if not _is_present("traction", context):
        matched_ids.add("traction_missing")
    if _is_present("investment_ask", context) and (
        not _is_present("use_of_funds", context) or not _is_present("milestones", context)
    ):
        matched_ids.add("ask_without_use_plan")
    if any(_is_present(key, context) for key in NUMERIC_FIELD_HINTS):
        matched_ids.add("numeric_claims_need_evidence")
    if not _is_present("competition", context) or not _is_present("gtm_strategy", context):
        matched_ids.add("competition_or_gtm_missing")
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


def build_deck_draft(context: dict[str, Any]) -> str:
    return (
        "[1. Title]\n"
        f"- 사업명: {_value(context, 'business_name', '미정')}\n"
        f"- 한 줄 피치: {_one_line_pitch(context)}\n\n"
        "[2. Problem]\n"
        f"- 타깃 고객: {_value(context, 'target_customer', '보완 필요')}\n"
        f"- 고객 문제: {_value(context, 'problem', '보완 필요')}\n\n"
        "[3. Solution]\n"
        f"- 해결방안: {_value(context, 'solution', '보완 필요')}\n\n"
        "[4. Market]\n"
        f"- 시장 근거: {_value(context, 'market_size', '보완 필요')}\n\n"
        "[5. Product]\n"
        f"- 제품/서비스 설명: {_value(context, 'product', _value(context, 'solution', '보완 필요'))}\n\n"
        "[6. Traction]\n"
        f"- 검증 성과: {_value(context, 'traction', '보완 필요')}\n\n"
        "[7. Business Model]\n"
        f"- 수익모델: {_value(context, 'business_model', '보완 필요')}\n\n"
        "[8. GTM]\n"
        f"- 고객획득 전략: {_value(context, 'gtm_strategy', '보완 필요')}\n\n"
        "[9. Team]\n"
        f"- 팀 역량: {_value(context, 'team', '보완 필요')}\n\n"
        "[10. Financials & Ask]\n"
        f"- 투자 요청: {_value(context, 'investment_ask', '보완 필요')}\n"
        f"- 자금 사용 계획: {_value(context, 'use_of_funds', '보완 필요')}\n"
        f"- 투자 후 마일스톤: {_value(context, 'milestones', '보완 필요')}"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any],
    rubric_review: dict[str, Any],
    risk_rule_review: list[dict[str, str]],
) -> str:
    pack = load_ir_pitch_knowledge()["sources"]
    source_lines = [
        f"- {source['title']}: {source['summary']}" for source in pack["sources"]
    ]
    risk_lines = [
        f"- {rule['level']}: {rule['message']}" for rule in risk_rule_review
    ]
    return (
        f"지식팩: {pack['pack_id']} / version {pack['version']}\n"
        f"{checklist_gap_review['detail']}\n"
        f"IR 루브릭 준비도: {rubric_review['score']}/{rubric_review['max_score']}점\n\n"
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
    deck_draft: str,
) -> dict[str, Any]:
    pack = load_ir_pitch_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "rubric_review": rubric_review,
        "matched_risk_rules": risk_rule_review,
        "deck_draft": deck_draft,
        "ir_inputs": {
            key: context.get(key)
            for key in sorted(CORE_FIELDS | IR_OPTIONAL_FIELDS | {"business_type"})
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
    text = str(value).strip()
    return text or default


def _one_line_pitch(context: dict[str, Any]) -> str:
    business_name = _value(context, "business_name", "사업")
    solution = _value(context, "solution", "해결방안")
    target = _value(context, "target_customer", "타깃 고객")
    problem = _value(context, "problem", "고객 문제")
    if solution == "해결방안" or target == "타깃 고객" or problem == "고객 문제":
        return "타깃 고객, 고객 문제, 해결방안을 연결해 한 문장으로 보완 필요"
    return f"{business_name}은 {target}의 {problem}를 {solution}으로 해결합니다."


def _format_rubric_detail(
    total_score: int, total_weight: int, rows: list[dict[str, Any]]
) -> str:
    lines = [f"IR 루브릭 준비도: {total_score}/{total_weight}점"]
    for row in rows:
        missing = ", ".join(row["missing_keys"]) if row["missing_keys"] else "없음"
        lines.append(
            f"- {row['title']}: {row['score']}/{row['weight']}점, 보완 키: {missing}. {row['guide']}"
        )
    return "\n".join(lines)
