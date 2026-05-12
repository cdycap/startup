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
from app.tools.operations_it.pos_kiosk_cs_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_pos_cs_template as _build_pos_cs_template,
    build_risk_rule_review as _build_risk_rule_review,
    load_pos_kiosk_cs_knowledge as _load_pos_kiosk_cs_knowledge,
)
from app.tools.operations_it.pos_kiosk_cs_tool import (
    PosCsProfile,
    build_cs_review_flow as _build_cs_review_flow,
    build_data_access_plan as _build_data_access_plan,
    build_integration_checklist as _build_integration_checklist,
    build_missing_questions as _build_missing_questions,
    build_order_payment_flow as _build_order_payment_flow,
    build_refund_escalation as _build_refund_escalation,
    build_sop_handoff as _build_sop_handoff,
    build_tool_stack as _build_tool_stack,
    format_missing_questions as _format_missing_questions,
    normalize_list as _normalize_list,
    select_pos_cs_profile,
)


AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "operations_it_pos_kiosk_cs",
    "name": "POS·키오스크·IT도구·CS 에이전트",
    "description": "업종별 playbook을 바탕으로 POS, 키오스크, 예약·주문 도구, 결제·재고 연동, CS·리뷰·환불, 개인정보/권한 흐름을 설계한다.",
    "use_when": [
        "사용자가 POS, 키오스크, 예약, 주문, 결제 도구를 묻는다.",
        "주문·결제·재고·고객 기록이 끊기지 않는 운영 흐름이 필요하다.",
        "CS, 리뷰, 환불, 보상, 재방문 메시지 흐름을 정해야 한다.",
        "고객정보, 예약정보, 리뷰·CS 기록의 접근 권한과 개인정보 리스크를 확인해야 한다.",
    ],
    "routing_keywords": [
        "pos",
        "키오스크",
        "주문",
        "결제",
        "cs",
        "it",
        "예약",
        "도구",
        "툴",
        "리뷰",
        "환불",
        "보상",
        "고객응대",
        "카카오채널",
        "배달앱",
        "연동",
        "개인정보",
        "접근권한",
    ],
    "input_schema": {
        "tools": "검토 중인 도구 목록",
        "tool_stack": "현재 도구 스택",
        "pos_type": "POS 유형",
        "kiosk_needed": "키오스크 필요 여부",
        "reservation_tool": "예약 또는 주문 도구",
        "order_flow": "주문·예약·결제 흐름",
        "order_flow_steps": "세부 주문 흐름 단계",
        "integration_checks": "확인할 연동 항목",
        "cs_channel": "CS 채널",
        "cs_cases": "주요 CS 케이스",
        "review_process": "리뷰 관리 방식",
        "refund_policy": "환불·보상 기준",
        "escalation_owner": "상위 대응 또는 승인 담당",
        "customer_data": "수집·조회할 고객/운영 데이터",
        "access_roles": "접근 권한이 필요한 역할",
        "use_llm": "LLM 기반 POS·CS 실행 보조 메모 사용 여부",
    },
    "outputs": [
        "도구 조합",
        "주문·결제·예약 흐름",
        "연동 체크리스트",
        "CS·리뷰 흐름",
        "환불·상위 대응 기준",
        "데이터·권한·개인정보 점검",
        "SOP 반영 메모",
    ],
    "handoff": ["operations_it_sop_process", "legal_compliance_privacy_pipa"],
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    profile = select_pos_cs_profile(context)
    tool_stack = _build_tool_stack(context, profile)
    order_payment_flow = _build_order_payment_flow(context, profile)
    integration_checklist = _build_integration_checklist(context, profile)
    cs_review_flow = _build_cs_review_flow(context, profile)
    refund_escalation = _build_refund_escalation(context)
    data_access_plan = _build_data_access_plan(context, profile)
    sop_handoff = _build_sop_handoff(profile)
    missing_questions = _build_missing_questions(context)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    pos_cs_template = _build_pos_cs_template(context)
    knowledge_summary = _build_knowledge_summary(checklist_gap_review, risk_rule_review)
    ai_note = (
        _build_ai_pos_cs_note(
            context=context,
            profile=profile,
            tool_stack=tool_stack,
            order_payment_flow=order_payment_flow,
            integration_checklist=integration_checklist,
            cs_review_flow=cs_review_flow,
            refund_escalation=refund_escalation,
            data_access_plan=data_access_plan,
        )
        if context["use_llm"]
        else None
    )

    findings = [
        AgentFinding(title="도구 조합", detail=tool_stack, impact="high"),
        AgentFinding(
            title="주문·결제·예약 흐름",
            detail=order_payment_flow,
            impact="high",
        ),
        AgentFinding(
            title="연동 체크리스트",
            detail=integration_checklist,
            impact="high",
        ),
        AgentFinding(
            title="CS·리뷰 흐름",
            detail=cs_review_flow,
            impact="medium",
        ),
        AgentFinding(
            title="환불·상위 대응 기준",
            detail=refund_escalation,
            impact="medium",
        ),
        AgentFinding(
            title="데이터·권한·개인정보 점검",
            detail=data_access_plan,
            impact="high",
        ),
        AgentFinding(
            title="SOP 반영 메모",
            detail=sop_handoff,
            impact="medium",
        ),
        AgentFinding(
            title="추가로 확인할 질문",
            detail=_format_missing_questions(missing_questions),
            impact="medium",
        ),
        AgentFinding(
            title="지식팩 기반 POS·CS 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=[
                "ev_tool_stack_flow_standard",
                "ev_integration_failure_guardrail",
            ],
        ),
        AgentFinding(
            title="도구 흐름·CS·권한 템플릿",
            detail=pos_cs_template,
            impact="medium",
            evidence_ids=["ev_customer_data_access_standard"],
        ),
    ]
    if ai_note:
        findings.insert(
            7,
            AgentFinding(
                title="AI POS·CS 보조 메모",
                detail=ai_note,
                impact="medium",
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="POS·키오스크·IT도구·CS 에이전트",
        status="completed",
        summary=(
            f"{context['business_type']} 운영을 {profile.label}으로 보고 "
            "POS, 키오스크, 예약·주문 도구와 CS 흐름을 운영 관점에서 정리했습니다."
        ),
        findings=findings,
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="operation",
                    level="medium",
                    description=profile.risk_note,
                    recommended_action="업무 흐름을 먼저 그리고, 그 흐름을 가장 적게 끊는 도구 조합을 선택합니다.",
                ),
                AgentRisk(
                    type="data",
                    level="high",
                    description="고객정보, 예약정보, 결제·환불 상태, 리뷰·CS 기록을 다루는 경우 개인정보와 접근 권한 관리가 필요합니다.",
                    recommended_action="수집하는 고객정보 항목, 접근 권한, 보관 위치, 삭제 기준을 정하고 개인정보/PIPA 검토로 넘깁니다.",
                ),
                AgentRisk(
                    type="operation",
                    level="medium",
                    description="환불·보상·리뷰 공개 응대 기준이 없으면 현장 담당자가 즉흥적으로 대응해 비용과 평판 리스크가 커질 수 있습니다.",
                    recommended_action="금액, 반복 여부, 고객 감정 상태, 리뷰 공개 여부별 승인 기준을 정합니다.",
                ),
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=[
            AgentNextAction(
                title="주문·결제·예약·CS 흐름도 작성",
                owner="user",
                due_hint="도구 선택 전",
                priority="P1",
            ),
            AgentNextAction(
                title="연동 실패 시 수동 처리 기준 작성",
                owner="agent",
                due_hint="도구 확정 전",
                priority="P1",
            ),
            AgentNextAction(
                title="개인정보 처리 기준 검토",
                owner="expert",
                due_hint="고객정보 수집 전",
                priority="P1",
            ),
            AgentNextAction(
                title="확정된 도구 흐름을 SOP에 반영",
                owner="agent",
                due_hint="도구 선택 후",
                priority="P2",
            ),
        ],
        evidence=_knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.64 if missing_questions else 0.82,
            reason=(
                "일부 도구·CS 핵심 정보가 비어 있어 playbook 기반 흐름과 추가 질문을 함께 반환했습니다."
                if missing_questions
                else "도구 후보, 주문 흐름, CS 채널, 리뷰 기준이 있어 운영 흐름을 구체화했습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="operations_it",
            suggested_next_agent="operations_it_sop_process",
            reason="도구 선택 결과와 CS 상태값을 SOP에 반영하면 운영 누락을 줄일 수 있습니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context, checklist_gap_review, risk_rule_review, pos_cs_template
            ),
            "pos_kiosk_cs_template": pos_cs_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    tools = _normalize_list(inputs.get("tools")) or _normalize_list(
        inputs.get("tool_stack")
    )
    return {
        "business_type": request.business_type
        or inputs.get("business_type")
        or "미정 업종",
        "tools": tools,
        "pos_type": _text(inputs.get("pos_type"), "POS 유형 미정"),
        "kiosk_needed": _text(
            inputs.get("kiosk_needed"), "키오스크 필요 여부 미정"
        ),
        "reservation_tool": _text(
            inputs.get("reservation_tool"), "예약/주문 도구 미정"
        ),
        "order_flow": _text(inputs.get("order_flow"), "주문 흐름 미정"),
        "order_flow_steps": _normalize_list(inputs.get("order_flow_steps")),
        "integration_checks": _normalize_list(inputs.get("integration_checks")),
        "manual_fallback": _text(inputs.get("manual_fallback"), "수동 처리 기준 미정"),
        "cs_channel": _text(inputs.get("cs_channel"), "CS 채널 미정"),
        "cs_cases": _normalize_list(inputs.get("cs_cases")),
        "review_process": _text(
            inputs.get("review_process"), "리뷰 관리 방식 미정"
        ),
        "refund_policy": _text(
            inputs.get("refund_policy"), "환불·보상 기준 미정"
        ),
        "escalation_owner": _text(
            inputs.get("escalation_owner"), "상위 대응 담당 미정"
        ),
        "customer_data": _normalize_list(inputs.get("customer_data")),
        "access_roles": _normalize_list(inputs.get("access_roles")),
        "data_retention": _text(inputs.get("data_retention"), "보관/삭제 기준 미정"),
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
    sources = _load_pos_kiosk_cs_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=f"ev_{source['doc_id']}",
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/operations_it/knowledge/pos_kiosk_cs/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _build_ai_pos_cs_note(
    *,
    context: dict[str, Any],
    profile: PosCsProfile,
    tool_stack: str,
    order_payment_flow: str,
    integration_checklist: str,
    cs_review_flow: str,
    refund_escalation: str,
    data_access_plan: str,
) -> str | None:
    system_prompt = (
        "너는 소상공인 POS·키오스크·IT도구·CS 운영 컨설턴트다. "
        "제공된 playbook 기반 흐름을 유지하면서 실행자가 바로 쓰는 운영 메모를 작성한다. "
        "개인정보·환불 관련 최종 법률 판단은 하지 않고 검토 필요성을 표시한다."
    )
    user_prompt = (
        "[입력]\n"
        f"{json.dumps(context, ensure_ascii=False)}\n\n"
        "[선택된 POS·CS 프로필]\n"
        f"{profile.label}\n\n"
        "[규칙 기반 초안]\n"
        f"{tool_stack}\n\n{order_payment_flow}\n\n{integration_checklist}\n\n"
        f"{cs_review_flow}\n\n{refund_escalation}\n\n{data_access_plan}\n\n"
        "다음 항목을 6문장 이내로 작성해라.\n"
        "1. 지금 도구 선택에서 가장 먼저 확인할 연결 지점\n"
        "2. 주문·결제·예약 흐름에서 끊기기 쉬운 지점\n"
        "3. CS·리뷰·환불을 현장에서 처리할 때의 기준\n"
        "4. 개인정보/PIPA 검토로 넘길 데이터와 접근 권한\n"
        "5. SOP에 반드시 반영할 체크리스트"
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
