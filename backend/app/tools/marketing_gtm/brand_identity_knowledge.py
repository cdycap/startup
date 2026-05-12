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
    / "brand_identity"
)

CORE_FIELDS = {
    "business_type",
    "target_customer",
    "problem",
    "offer",
    "differentiation",
}
OPTIONAL_FIELDS = {
    "brand_name",
    "tone",
    "brand_values",
    "competitors",
    "proof_assets",
    "naming_constraints",
    "forbidden_words",
    "ip_check_needed",
}
OVERCLAIM_KEYWORDS = ("최고", "1등", "유일", "완벽", "압도", "보장", "무조건")


@lru_cache
def load_brand_identity_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_brand_identity_knowledge()["checklists"]["checklists"]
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
        "Brand Identity 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"브랜드 확정 전 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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
    rules = load_brand_identity_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_brand_fields")
    if not _is_present("ip_check_needed", context):
        matched_ids.add("brand_name_ip_check_needed")
    if not _is_present("proof_assets", context):
        matched_ids.add("proof_assets_missing")
    if _has_overclaim(context) and not _is_present("proof_assets", context):
        matched_ids.add("overclaim_without_proof")
    if not _is_present("competitors", context):
        matched_ids.add("competitor_context_missing")
    if not _is_present("tone", context) or not _is_present("brand_values", context):
        matched_ids.add("tone_or_values_missing")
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


def build_brand_identity_template(
    context: dict[str, Any], brand_name: str, name_candidates: str
) -> str:
    return (
        "[브랜드 브리프]\n"
        f"- 브랜드명/후보: {brand_name}\n"
        f"- 업종/창업아이템: {_value(context, 'business_type', '업종 보완 필요')}\n"
        f"- 타깃 고객: {_value(context, 'target_customer', '타깃 고객 보완 필요')}\n"
        f"- 고객 문제: {_value(context, 'problem', '고객 문제 보완 필요')}\n"
        f"- 핵심 제안: {_value(context, 'offer', '핵심 제안 보완 필요')}\n"
        f"- 차별점: {_value(context, 'differentiation', '차별점 보완 필요')}\n"
        f"- 신뢰 증거: {_value(context, 'proof_assets', '신뢰 증거 보완 필요')}\n"
        f"- 톤앤매너: {_value(context, 'tone', '톤앤매너 보완 필요')}\n"
        f"- 브랜드 가치: {_value(context, 'brand_values', '브랜드 가치 보완 필요')}\n"
        f"- 경쟁자/대체재: {_value(context, 'competitors', '경쟁자 보완 필요')}\n"
        f"- 네이밍 제약: {_value(context, 'naming_constraints', '네이밍 제약 보완 필요')}\n\n"
        "[네이밍 평가 기준]\n"
        "기억 용이성, 업종 적합성, 검색성, 발음성, 확장성, 경쟁자와의 혼동 가능성으로 비교합니다.\n"
        f"현재 후보/메모: {name_candidates}\n\n"
        "[상표/IP Handoff]\n"
        f"- 후보 브랜드명: {brand_name}\n"
        f"- 비교 경쟁자: {_value(context, 'competitors', '경쟁자 보완 필요')}\n"
        "- 우선순위: 상표 검색 -> 도메인/SNS -> 로고 저작권 -> 출원 가능성"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any], risk_rule_review: list[dict[str, str]]
) -> str:
    pack = load_brand_identity_knowledge()["sources"]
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
    brand_identity_template: str,
) -> dict[str, Any]:
    pack = load_brand_identity_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "brand_identity_template": brand_identity_template,
        "brand_identity_inputs": {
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


def _has_overclaim(context: dict[str, Any]) -> bool:
    text = " ".join(
        _value(context, key, "")
        for key in ("offer", "differentiation", "brand_name", "tone")
    )
    return any(keyword in text for keyword in OVERCLAIM_KEYWORDS)
