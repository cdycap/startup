import json
from datetime import date
from typing import Any

from app.schemas.agent_contract import (
    AgentConfidence,
    AgentEvidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
)
from app.services.llm_client import LLMClientError, llm_client
from app.tools.operations_it.inventory_supplier_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_inventory_template as _build_inventory_template,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_risk_rule_review as _build_risk_rule_review,
    load_inventory_supplier_knowledge as _load_inventory_supplier_knowledge,
)
from app.tools.operations_it.inventory_supplier_tool import (
    InventoryProfile,
    build_inventory_plan as _build_inventory_plan,
    build_missing_questions as _build_missing_questions,
    build_recording_plan as _build_recording_plan,
    build_supplier_comparison as _build_supplier_comparison,
    build_waste_control as _build_waste_control,
    format_missing_questions as _format_missing_questions,
    normalize_list as _normalize_list,
    select_inventory_profile,
)


AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "operations_it_inventory_supplier",
    "name": "발주·재고·공급처 에이전트",
    "description": "업종별 playbook을 바탕으로 관리 품목, 발주 주기, 안전재고, 공급처 비교, 폐기·손실 관리 기준을 설계한다.",
    "use_when": [
        "사용자가 발주, 재고, 공급처, 거래처 기준을 묻는다.",
        "품절, 과잉재고, 폐기, 손실, 원가 변동을 줄이고 싶다.",
        "안전재고, 재주문점, 리드타임, 대체 공급처 기준이 필요하다.",
        "재고 기록을 POS·IT 도구와 연결해야 한다.",
    ],
    "routing_keywords": [
        "발주",
        "재고",
        "공급처",
        "거래처",
        "원가",
        "품목",
        "안전재고",
        "최소재고",
        "재주문점",
        "리드타임",
        "최소주문수량",
        "moq",
        "폐기",
        "손실",
        "품절",
    ],
    "input_schema": {
        "inventory_items": "관리 품목 목록",
        "order_cycle": "발주 주기",
        "suppliers": "공급처 후보 목록",
        "waste_risk": "폐기 또는 손실 기준",
        "lead_time": "주요 품목 리드타임",
        "minimum_stock": "최소재고 기준",
        "reorder_point": "재주문점 기준",
        "safety_stock": "안전재고 기준",
        "recording_tools": "재고 기록 도구",
        "use_llm": "LLM 기반 발주·재고 실행 보조 메모 사용 여부",
    },
    "outputs": [
        "재고 관리 기준",
        "공급처 비교 기준",
        "폐기·손실 관리",
        "재고 기록 방식",
        "추가 확인 질문",
        "POS·IT handoff",
    ],
    "handoff": ["operations_it_pos_kiosk_cs"],
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    profile = select_inventory_profile(context)
    inventory_plan = _build_inventory_plan(context, profile)
    supplier_comparison = _build_supplier_comparison(context, profile)
    waste_control = _build_waste_control(context, profile)
    recording_plan = _build_recording_plan(context, profile)
    missing_questions = _build_missing_questions(context)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    inventory_template = _build_inventory_template(context)
    knowledge_summary = _build_knowledge_summary(checklist_gap_review, risk_rule_review)
    ai_note = (
        _build_ai_inventory_note(
            context=context,
            profile=profile,
            inventory_plan=inventory_plan,
            supplier_comparison=supplier_comparison,
            waste_control=waste_control,
            recording_plan=recording_plan,
        )
        if context["use_llm"]
        else None
    )

    findings = [
        AgentFinding(
            title="재고 관리 기준",
            detail=inventory_plan,
            impact="high",
        ),
        AgentFinding(
            title="공급처 비교 기준",
            detail=supplier_comparison,
            impact="medium",
        ),
        AgentFinding(
            title="폐기·손실 관리",
            detail=waste_control,
            impact="medium",
        ),
        AgentFinding(
            title="재고 기록 방식",
            detail=recording_plan,
            impact="medium",
        ),
        AgentFinding(
            title="추가로 확인할 질문",
            detail=_format_missing_questions(missing_questions),
            impact="medium",
        ),
        AgentFinding(
            title="지식팩 기반 발주·재고 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=[
                "ev_inventory_reorder_standard",
                "ev_supplier_comparison_standard",
            ],
        ),
        AgentFinding(
            title="재고 기준표·공급처 비교 템플릿",
            detail=inventory_template,
            impact="medium",
            evidence_ids=["ev_waste_stockout_guardrail"],
        ),
    ]
    if ai_note:
        findings.insert(
            4,
            AgentFinding(
                title="AI 발주·재고 보조 메모",
                detail=ai_note,
                impact="medium",
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="발주·재고·공급처 에이전트",
        status="completed",
        summary=(
            f"{context['business_type']} 운영을 {profile.label}으로 보고 "
            "발주 주기, 재고 기준, 공급처 리스크를 초기 운영 기준으로 정리했습니다."
        ),
        findings=findings,
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="operation",
                    level="medium",
                    description=profile.risk_note,
                    recommended_action="품목별 최소재고, 재주문점, 안전재고, 발주 담당자, 대체 공급처를 정합니다.",
                ),
                AgentRisk(
                    type="finance",
                    level="medium",
                    description="재고 기준 없이 대량 구매하면 현금이 묶이고, 기준 없이 소량 구매하면 원가와 품절 위험이 커집니다.",
                    recommended_action="주요 품목부터 회전율, 리드타임, 최소주문수량을 기록해 발주량을 조정합니다.",
                ),
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=[
            AgentNextAction(
                title="품목별 최소재고·재주문점 기준 작성",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="공급처별 단가·리드타임·대체 가능성 비교",
                owner="user",
                due_hint="첫 발주 전",
                priority="P1",
            ),
            AgentNextAction(
                title="POS·IT 도구와 재고 기록 방식 연결",
                owner="agent",
                due_hint="재고 기준 작성 후",
                priority="P2",
            ),
        ],
        evidence=_knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.66 if missing_questions else 0.8,
            reason=(
                "일부 발주·재고 핵심 정보가 비어 있어 playbook 기반 기준과 추가 질문을 함께 반환했습니다."
                if missing_questions
                else "관리 품목, 발주 주기, 공급처 후보가 있어 재고 기준을 구체화했습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="operations_it",
            suggested_next_agent="operations_it_pos_kiosk_cs",
            reason="재고와 발주 기준을 POS·IT 도구의 입고, 사용, 폐기, 품절 기록 방식으로 연결할 수 있습니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context, checklist_gap_review, risk_rule_review, inventory_template
            ),
            "inventory_supplier_template": inventory_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    return {
        "business_type": request.business_type
        or inputs.get("business_type")
        or "미정 업종",
        "inventory_items": _normalize_list(inputs.get("inventory_items")),
        "order_cycle": _text(inputs.get("order_cycle"), "발주 주기 미정"),
        "suppliers": _normalize_list(inputs.get("suppliers")),
        "waste_risk": _text(
            inputs.get("waste_risk"), "폐기 또는 손실 기준 미정"
        ),
        "lead_time": _text(inputs.get("lead_time"), "리드타임 미정"),
        "minimum_stock": _text(inputs.get("minimum_stock"), "최소재고 미정"),
        "reorder_point": _text(inputs.get("reorder_point"), "재주문점 미정"),
        "safety_stock": _text(inputs.get("safety_stock"), "안전재고 미정"),
        "waste_controls": _normalize_list(inputs.get("waste_controls")),
        "recording_tools": _normalize_list(inputs.get("recording_tools")),
        "unit_cost": _text(inputs.get("unit_cost"), "단가 기준 미정"),
        "moq": _text(inputs.get("moq"), "최소주문수량 미정"),
        "backup_supplier": _text(inputs.get("backup_supplier"), "대체 공급처 미정"),
        "use_llm": bool(inputs.get("use_llm")),
        "user_message": str(inputs.get("user_message") or ""),
    }


def _build_knowledge_risks(risk_rule_review: list[dict[str, str]]) -> list[AgentRisk]:
    return [
        AgentRisk(
            type="operation",
            level=rule["level"],  # type: ignore[arg-type]
            description=rule["message"],
            recommended_action=rule["recommended_action"],
        )
        for rule in risk_rule_review
    ]


def _dedupe_risks(risks: list[AgentRisk]) -> list[AgentRisk]:
    seen: set[str] = set()
    deduped: list[AgentRisk] = []
    for risk in risks:
        key = f"{risk.level}:{risk.description}"
        if key in seen:
            continue
        seen.add(key)
        deduped.append(risk)
    return deduped


def _knowledge_evidence() -> list[AgentEvidence]:
    checked_at = date.today().isoformat()
    sources = _load_inventory_supplier_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=f"ev_{source['doc_id']}",
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/operations_it/knowledge/inventory_supplier/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _build_ai_inventory_note(
    *,
    context: dict[str, Any],
    profile: InventoryProfile,
    inventory_plan: str,
    supplier_comparison: str,
    waste_control: str,
    recording_plan: str,
) -> str | None:
    system_prompt = (
        "너는 소상공인 발주·재고 운영 컨설턴트다. "
        "제공된 playbook 기반 기준을 유지하면서 실행자가 바로 쓰는 운영 메모를 작성한다. "
        "실제 단가, 법률, 세무 판단을 단정하지 않는다."
    )
    user_prompt = (
        "[입력]\n"
        f"{json.dumps(context, ensure_ascii=False)}\n\n"
        "[선택된 재고 프로필]\n"
        f"{profile.label}\n\n"
        "[규칙 기반 초안]\n"
        f"{inventory_plan}\n\n{supplier_comparison}\n\n{waste_control}\n\n{recording_plan}\n\n"
        "다음 항목을 5문장 이내로 작성해라.\n"
        "1. 먼저 기준표를 만들 품목\n"
        "2. 발주 주기와 안전재고를 잡는 방법\n"
        "3. 공급처 비교에서 놓치기 쉬운 리스크\n"
        "4. POS·IT 도구로 넘길 재고 기록 항목"
    )
    try:
        return llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        ).content.strip()
    except LLMClientError:
        return None


def _text(value: object, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text or default
