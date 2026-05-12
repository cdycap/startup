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
from app.tools.marketing_gtm.growth_crm_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_crm_template as _build_crm_template,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_readiness_rubric as _build_readiness_rubric,
    build_risk_rule_review as _build_risk_rule_review,
    load_growth_crm_knowledge as _load_growth_crm_knowledge,
)
from app.tools.marketing_gtm.growth_crm_tool import (
    CrmProfile,
    build_funnel_plan as _build_funnel_plan,
    build_message_plan as _build_message_plan,
    build_privacy_plan as _build_privacy_plan,
    build_retention_plan as _build_retention_plan,
    normalize_list as _normalize_list,
    select_crm_profile,
)


AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "marketing_gtm_growth_crm",
    "name": "Growth & CRM 에이전트",
    "description": "퍼널, 재방문, 리뷰, 쿠폰, 알림톡/이메일 후속 메시지와 개인정보/PIPA handoff를 설계한다.",
    "use_when": [
        "사용자가 재방문, 리뷰, 쿠폰, 알림톡, 이메일 전략을 묻는다.",
        "유입 이후 활성화, 전환, 유지 퍼널을 관리해야 한다.",
        "고객 세그먼트와 후속 메시지를 나누고 싶다.",
        "마케팅 수신 동의, 개인정보, PIPA 리스크를 확인해야 한다.",
    ],
    "routing_keywords": [
        "crm",
        "퍼널",
        "재방문",
        "리텐션",
        "쿠폰",
        "리뷰",
        "알림톡",
        "이메일",
        "문자",
        "고객관리",
        "전환율",
        "활성화",
        "수신동의",
        "개인정보",
        "pipa",
    ],
    "input_schema": {
        "customer_segment": "고객 세그먼트",
        "funnel_stage": "관리할 퍼널 단계",
        "crm_channel": "CRM 채널",
        "retention_goal": "재방문 또는 리텐션 목표",
        "review_goal": "리뷰 확보 목표",
        "coupon_offer": "쿠폰 또는 혜택",
        "message_timing": "메시지 발송 시점",
        "consent_status": "마케팅 수신 동의 준비 상태",
        "personal_data_used": "사용할 개인정보 항목",
        "use_llm": "LLM 기반 CRM 메시지·세그먼트 실행 보조 메모 사용 여부",
    },
    "outputs": [
        "퍼널 진단",
        "재방문·리뷰 루프",
        "쿠폰·혜택 설계",
        "알림톡/이메일 메시지 흐름",
        "개인정보/PIPA handoff",
    ],
    "handoff": ["legal_compliance_privacy_pipa", "growth_risk_kpi_performance"],
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    profile = select_crm_profile(context)
    funnel_plan = _build_funnel_plan(context, profile)
    retention_plan = _build_retention_plan(context, profile)
    message_plan = _build_message_plan(context, profile)
    privacy_plan = _build_privacy_plan(context)
    missing_questions = _build_missing_questions(context)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    readiness_rubric = _build_readiness_rubric(context)
    crm_template = _build_crm_template(context)
    knowledge_summary = _build_knowledge_summary(
        checklist_gap_review, risk_rule_review, readiness_rubric
    )
    ai_note = (
        _build_ai_growth_crm_note(
            context=context,
            profile=profile,
            funnel_plan=funnel_plan,
            retention_plan=retention_plan,
            message_plan=message_plan,
            privacy_plan=privacy_plan,
        )
        if context["use_llm"]
        else None
    )

    findings = [
        AgentFinding(
            title="퍼널 진단",
            detail=funnel_plan,
            impact="high",
        ),
        AgentFinding(
            title="재방문·리뷰 루프",
            detail=retention_plan,
            impact="high",
        ),
        AgentFinding(
            title="쿠폰·혜택 설계",
            detail=profile.coupon_strategy,
            impact="medium",
        ),
        AgentFinding(
            title="알림톡/이메일 메시지 흐름",
            detail=message_plan,
            impact="high",
        ),
        AgentFinding(
            title="개인정보/PIPA handoff",
            detail=privacy_plan,
            impact="high",
        ),
        AgentFinding(
            title="지식팩 기반 CRM 실행 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=_knowledge_evidence_ids(),
        ),
        AgentFinding(
            title="CRM 시나리오 카드·메시지 플로우 템플릿",
            detail=crm_template,
            impact="medium",
            evidence_ids=_knowledge_evidence_ids(),
        ),
        AgentFinding(
            title="추가로 확인할 질문",
            detail=_format_missing_questions(missing_questions),
            impact="medium",
        ),
    ]
    if ai_note:
        findings.insert(
            5,
            AgentFinding(
                title="AI Growth·CRM 보조 메모",
                detail=ai_note,
                impact="medium",
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="Growth & CRM 에이전트",
        status="completed",
        summary=(
            f"{context['customer_segment']} 세그먼트를 {profile.label}으로 보고 "
            "퍼널, 재방문, 리뷰, 쿠폰, 메시지 흐름을 정리했습니다."
        ),
        findings=findings,
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="data",
                    level="high",
                    description="고객 연락처, 구매/방문 이력, 리뷰 요청, 쿠폰 발송은 개인정보 수집·이용 목적과 마케팅 수신 동의 기준이 필요합니다.",
                    recommended_action="CRM 실행 전 법무·인허가·컴플라이언스 매니저의 개인정보·PIPA 가드 에이전트로 넘겨 동의 문구와 보관 기준을 확인합니다.",
                ),
                AgentRisk(
                    type="market",
                    level="medium",
                    description=profile.risk_note,
                    recommended_action="혜택 발송 빈도, 메시지 목적, 중단 기준을 세그먼트별로 분리합니다.",
                ),
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=[
            AgentNextAction(
                title="수신 동의와 개인정보 처리 기준 검토",
                owner="expert",
                due_hint="CRM 발송 전",
                priority="P1",
            ),
            AgentNextAction(
                title="세그먼트별 메시지와 혜택 확정",
                owner="agent",
                due_hint="다음 응답",
                priority="P1",
            ),
            AgentNextAction(
                title="KPI·성과관리 에이전트로 CRM 지표 연결",
                owner="agent",
                due_hint="첫 발송 전",
                priority="P2",
            ),
        ],
        evidence=_knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.65 if missing_questions else 0.8,
            reason=(
                "일부 CRM 핵심 정보가 비어 있어 profile 기반 제안과 추가 질문을 함께 반환했습니다."
                if missing_questions
                else "세그먼트, 퍼널 단계, 채널, 리텐션 목표가 있어 CRM 실행 흐름을 구체화했습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="legal_compliance",
            suggested_next_agent="legal_compliance_privacy_pipa",
            reason="알림톡, 이메일, 문자, 쿠폰, 리뷰 요청은 개인정보 수집·이용과 마케팅 수신 동의 검토가 필요합니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context,
                checklist_gap_review,
                risk_rule_review,
                readiness_rubric,
                crm_template,
            ),
            "growth_crm_template": crm_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    return {
        "business_type": request.business_type
        or inputs.get("business_type")
        or "미정 업종",
        "customer_segment": _text(inputs.get("customer_segment"), "고객 세그먼트 미정"),
        "funnel_stage": _text(inputs.get("funnel_stage"), "관리할 퍼널 단계 미정"),
        "crm_channel": _text(inputs.get("crm_channel"), "CRM 채널 미정"),
        "retention_goal": _text(inputs.get("retention_goal"), "재방문 목표 미정"),
        "review_goal": _text(inputs.get("review_goal"), "리뷰 목표 미정"),
        "coupon_offer": _text(inputs.get("coupon_offer"), "쿠폰/혜택 미정"),
        "message_timing": _text(inputs.get("message_timing"), "메시지 시점 미정"),
        "consent_status": _text(inputs.get("consent_status"), "수신 동의 상태 미정"),
        "personal_data_used": _normalize_list(inputs.get("personal_data_used")),
        "unsubscribe_flow": _text(inputs.get("unsubscribe_flow"), ""),
        "success_metric": _text(inputs.get("success_metric"), ""),
        "use_llm": bool(inputs.get("use_llm")),
    }


def _build_missing_questions(context: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    if context["customer_segment"] == "고객 세그먼트 미정":
        questions.append("CRM을 보낼 고객 세그먼트는 누구인가요?")
    if context["funnel_stage"] == "관리할 퍼널 단계 미정":
        questions.append("가장 먼저 개선할 퍼널 단계는 어디인가요?")
    if context["crm_channel"] == "CRM 채널 미정":
        questions.append("알림톡, 이메일, 문자 중 어떤 채널을 쓸 예정인가요?")
    if context["retention_goal"] == "재방문 목표 미정":
        questions.append("재방문 또는 리텐션 목표는 무엇인가요?")
    if context["consent_status"] == "수신 동의 상태 미정":
        questions.append("마케팅 수신 동의는 어떤 방식으로 받을 예정인가요?")
    return questions


def _build_ai_growth_crm_note(
    context: dict[str, Any],
    profile: CrmProfile,
    funnel_plan: str,
    retention_plan: str,
    message_plan: str,
    privacy_plan: str,
) -> str:
    system_prompt = (
        "너는 창업지원 AI의 Growth & CRM 에이전트다. "
        "제공된 사용자 입력, CRM profile, 규칙 기반 퍼널/리텐션/메시지/개인정보 handoff만 바탕으로 "
        "실행 가능한 CRM 메모를 작성한다. 개인정보·마케팅 수신 동의는 확정 판단하지 말고 법무/PIPA 검토가 필요하다고 표시한다."
    )
    user_prompt = (
        "[사용자 CRM 조건]\n"
        f"- 업종: {context['business_type']}\n"
        f"- 고객 세그먼트: {context['customer_segment']}\n"
        f"- 퍼널 단계: {context['funnel_stage']}\n"
        f"- CRM 채널: {context['crm_channel']}\n"
        f"- 리텐션 목표: {context['retention_goal']}\n"
        f"- 리뷰 목표: {context['review_goal']}\n"
        f"- 쿠폰/혜택: {context['coupon_offer']}\n"
        f"- 발송 시점: {context['message_timing']}\n"
        f"- 수신 동의 상태: {context['consent_status']}\n\n"
        "[CRM profile]\n"
        f"- 유형: {profile.label}\n"
        f"- 핵심 지표: {profile.primary_metric}\n"
        f"- 리스크: {profile.risk_note}\n\n"
        "[퍼널]\n"
        f"{funnel_plan}\n\n"
        "[리텐션/리뷰]\n"
        f"{retention_plan}\n\n"
        "[메시지]\n"
        f"{message_plan}\n\n"
        "[개인정보/PIPA handoff]\n"
        f"{privacy_plan}\n\n"
        "위 자료만 바탕으로 다음 형식으로 6줄 이내 실행 메모를 작성해줘.\n"
        "1. 첫 CRM 시나리오\n"
        "2. 메시지 제목 또는 첫 문장 2안\n"
        "3. 세그먼트 분리 기준\n"
        "4. 성공 지표\n"
        "5. 발송 전 확인할 동의/개인정보 항목\n"
        "6. 다음 handoff"
    )
    try:
        result = llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
    except LLMClientError as exc:
        return f"LLM Growth·CRM 보조 메모는 실패했습니다. 규칙 기반 CRM 설계로 진행합니다. 실패 원인: {exc}"
    return result.content.strip()


def _format_missing_questions(questions: list[str]) -> str:
    if not questions:
        return "현재 입력만으로 1차 Growth & CRM 설계가 가능합니다."
    return "정확도를 높이려면 " + " / ".join(questions)


def _build_knowledge_risks(risk_rule_review: list[dict[str, str]]) -> list[AgentRisk]:
    risks: list[AgentRisk] = []
    for rule in risk_rule_review:
        risks.append(
            AgentRisk(
                type=_risk_type_for_rule(rule["id"]),
                level=rule["level"],  # type: ignore[arg-type]
                description=rule["message"],
                recommended_action=rule["recommended_action"],
            )
        )
    return risks


def _risk_type_for_rule(rule_id: str) -> str:
    if "consent" in rule_id or "personal_data" in rule_id or "unsubscribe" in rule_id:
        return "data"
    if "coupon" in rule_id or "measurement" in rule_id:
        return "market"
    return "operation"


def _dedupe_risks(risks: list[AgentRisk]) -> list[AgentRisk]:
    seen: set[tuple[str, str]] = set()
    deduped: list[AgentRisk] = []
    for risk in risks:
        key = (risk.type, risk.description)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(risk)
    return deduped


def _knowledge_evidence() -> list[AgentEvidence]:
    return [
        AgentEvidence(
            id=str(source["doc_id"]),
            source_name=str(source["title"]),
            source_url="internal://agents/subagents/marketing_gtm/knowledge/growth_crm",
            checked_at=str(source.get("last_verified_at") or date.today().isoformat()),
            note=str(source["summary"]),
        )
        for source in _load_growth_crm_knowledge()["sources"]["sources"]
    ]


def _knowledge_evidence_ids() -> list[str]:
    return [
        str(source["doc_id"])
        for source in _load_growth_crm_knowledge()["sources"]["sources"]
    ]


def _text(value: object, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default
