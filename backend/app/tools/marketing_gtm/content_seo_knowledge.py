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
    / "content_seo"
)

CORE_FIELDS = {
    "business_type",
    "target_customer",
    "content_topic",
    "keyword",
    "channel",
    "conversion_goal",
}
OPTIONAL_FIELDS = {
    "offer",
    "cadence",
    "proof_assets",
    "owner",
    "measurement_event",
    "landing_url",
}


@lru_cache
def load_content_seo_knowledge() -> dict[str, Any]:
    return {
        "sources": _load_json("knowledge_sources.json"),
        "checklists": _load_json("checklists.json"),
        "risk_rules": _load_json("risk_rules.json"),
        "templates": (KNOWLEDGE_DIR / "templates.md").read_text(encoding="utf-8"),
    }


def build_checklist_gap_review(context: dict[str, Any]) -> dict[str, Any]:
    checklists = load_content_seo_knowledge()["checklists"]["checklists"]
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
        "Content & SEO 핵심 입력 확인: "
        f"충족 항목은 {', '.join(present_required) if present_required else '없음'}입니다. "
        f"필수 보완 항목은 {', '.join(str(item['label']) for item in missing_required) if missing_required else '없음'}입니다. "
        f"전환 성과를 위해 보강할 항목은 {', '.join(str(item['label']) for item in missing_optional) if missing_optional else '없음'}입니다."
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
    rules = load_content_seo_knowledge()["risk_rules"]["risk_rules"]
    matched_ids: set[str] = set()
    if checklist_gap_review["missing_required_keys"]:
        matched_ids.add("missing_core_content_fields")
    if not _is_present("conversion_goal", context):
        matched_ids.add("conversion_goal_missing")
    if not _is_present("proof_assets", context):
        matched_ids.add("proof_assets_missing")
    if not _is_present("cadence", context) or not _is_present("owner", context):
        matched_ids.add("calendar_owner_gap")
    if not _is_present("measurement_event", context) or not _is_present("landing_url", context):
        matched_ids.add("measurement_gap")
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


def build_content_template(context: dict[str, Any]) -> str:
    return (
        "[검색 의도 맵 초안]\n"
        f"- 타깃 고객: {_value(context, 'target_customer', '타깃 고객 보완 필요')}\n"
        f"- 핵심 주제: {_value(context, 'content_topic', '콘텐츠 주제 보완 필요')}\n"
        f"- 핵심 키워드: {_value(context, 'keyword', '키워드 보완 필요')}\n"
        "- 인지형: 문제 설명/체크리스트 콘텐츠 -> 저장 또는 구독 CTA\n"
        "- 비교형: 대안 비교/FAQ 콘텐츠 -> 상담 또는 예약 CTA\n"
        "- 전환형: 랜딩/상세페이지 콘텐츠 -> 문의, 구매, 예약 CTA\n\n"
        "[4주 캘린더 초안]\n"
        f"- 발행 주기: {_value(context, 'cadence', '발행 주기 보완 필요')}\n"
        f"- 채널: {_value(context, 'channel', '채널 보완 필요')}\n"
        "- 1주차: 문제 인식 콘텐츠\n"
        "- 2주차: 비교/선택 콘텐츠\n"
        "- 3주차: 후기/사례/증거 콘텐츠\n"
        "- 4주차: 전환 콘텐츠\n\n"
        "[랜딩/CTA 초안]\n"
        f"- 첫 문장: {_value(context, 'target_customer', '타깃 고객')}에게 '{_value(context, 'offer', '핵심 제안 보완 필요')}'를 약속합니다.\n"
        f"- CTA: {_value(context, 'conversion_goal', '전환 목표 보완 필요')}\n"
        f"- 측정 이벤트: {_value(context, 'measurement_event', '측정 이벤트 보완 필요')}\n"
        f"- 연결 위치: {_value(context, 'landing_url', '랜딩/예약/구매 URL 보완 필요')}"
    )


def build_knowledge_summary(
    checklist_gap_review: dict[str, Any], risk_rule_review: list[dict[str, str]]
) -> str:
    pack = load_content_seo_knowledge()["sources"]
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
    content_template: str,
) -> dict[str, Any]:
    pack = load_content_seo_knowledge()["sources"]
    first_source = pack["sources"][0]
    return {
        "pack_id": pack["pack_id"],
        "version": pack["version"],
        "domain": first_source["domain"],
        "subagent": first_source["subagent"],
        "checklist_gap_review": checklist_gap_review,
        "matched_risk_rules": risk_rule_review,
        "content_template": content_template,
        "content_inputs": {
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
    text = str(value).strip()
    return text or default
