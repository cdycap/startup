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
from app.tools.marketing_gtm.gtm_strategy_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_gtm_template as _build_gtm_template,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_risk_rule_review as _build_risk_rule_review,
    load_gtm_strategy_knowledge as _load_gtm_strategy_knowledge,
)
from app.tools.marketing_gtm.gtm_strategy_tool import (
    GtmProfile,
    build_channels as _build_channels,
    build_experiment_plan as _build_experiment_plan,
    build_icp as _build_icp,
    build_offer as _build_offer,
    select_gtm_profile,
)


AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "marketing_gtm_strategy",
    "name": "GTM Strategy 에이전트",
    "description": "초기 시장진입 전략, 타깃 고객, 핵심 제안, 채널, 출시 순서를 설계한다.",
    "use_when": [
        "사용자가 출시 전략이나 시장진입 순서를 묻는다.",
        "타깃 고객, 제안 가치, 초기 채널을 정해야 한다.",
        "마케팅 전체 방향을 먼저 잡아야 한다.",
    ],
    "routing_keywords": [
        "gtm",
        "시장진입",
        "출시",
        "런칭",
        "고객",
        "타깃",
        "채널",
        "전략",
        "포지셔닝",
        "초기 마케팅",
    ],
    "input_schema": {
        "target_customer": "초기 타깃 고객",
        "channel": "우선 검토 채널",
        "offer": "핵심 제안",
        "business_type": "업종 또는 서비스 유형",
        "sales_model": "B2B, B2C, offline, commerce, SaaS 등 판매 방식",
        "launch_goal": "출시 목표",
        "traction_goal": "초기 검증 목표",
        "budget": "초기 마케팅 예산",
        "use_llm": "LLM 기반 GTM 보조 메모 사용 여부",
    },
    "outputs": [
        "GTM 유형 분류",
        "ICP와 핵심 제안",
        "채널 믹스",
        "출시 순서",
        "첫 실험 설계",
        "후속 에이전트 추천",
    ],
    "handoff": ["marketing_gtm_brand_identity"],
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    profile = select_gtm_profile(context)
    icp = _build_icp(context, profile)
    offer = _build_offer(context, profile)
    channels = _build_channels(context, profile)
    launch_sequence = profile.launch_sequence
    experiment_plan = _build_experiment_plan(context, profile)
    missing_questions = _build_missing_questions(context)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    gtm_template = _build_gtm_template(context)
    knowledge_summary = _build_knowledge_summary(checklist_gap_review, risk_rule_review)
    ai_note = (
        _build_ai_gtm_note(request, context, profile) if context["use_llm"] else None
    )

    findings = [
        AgentFinding(
            title="GTM 유형 분류",
            detail=f"{context['business_type']}의 초기 시장진입은 '{profile.label}'로 분류했습니다. {profile.risk_note}",
            impact="high",
        ),
        AgentFinding(
            title="ICP와 핵심 제안",
            detail=f"ICP: {icp}\n핵심 제안: {offer}",
            impact="high",
        ),
        AgentFinding(
            title="우선 채널과 출시 순서",
            detail=f"우선 채널: {_format_list(channels)}\n출시 순서: {_format_list(launch_sequence)}",
            impact="high",
        ),
        AgentFinding(
            title="첫 실험 설계",
            detail=experiment_plan,
            impact="medium",
        ),
        AgentFinding(
            title="지식팩 기반 GTM 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=[
                "ev_gtm_hypothesis_framework",
                "ev_gtm_experiment_measurement_standard",
            ],
        ),
        AgentFinding(
            title="GTM 가설 카드 템플릿",
            detail=gtm_template,
            impact="medium",
            evidence_ids=["ev_gtm_channel_focus_guardrail"],
        ),
    ]
    if ai_note:
        findings.append(
            AgentFinding(
                title="AI GTM 보조 메모",
                detail=ai_note,
                impact="medium",
            )
        )
    findings.append(
        AgentFinding(
            title="추가로 확인할 질문",
            detail=_format_missing_questions(missing_questions),
            impact="medium",
        )
    )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="GTM Strategy 에이전트",
        status="completed",
        summary=(
            f"{context['business_type']} 창업을 {profile.label}으로 보고 ICP, 핵심 제안, "
            "채널, 출시 순서, 첫 실험을 정리했습니다."
        ),
        findings=findings,
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="market",
                    level="medium",
                    description=profile.risk_note,
                    recommended_action="첫 2주 동안 하나의 ICP, 하나의 핵심 제안, 하나의 주요 전환 행동으로 검증 범위를 좁힙니다.",
                ),
                AgentRisk(
                    type="finance",
                    level="medium",
                    description="전환 기준 없이 채널을 늘리면 예산과 실행력이 분산될 수 있습니다.",
                    recommended_action="광고나 콘텐츠 확장 전 전환 행동, 측정 지표, 다음 액션을 먼저 고정합니다.",
                ),
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=[
            AgentNextAction(
                title="ICP 1개와 첫 전환 행동 확정",
                owner="user",
                due_hint="다음 응답",
                priority="P1",
            ),
            AgentNextAction(
                title="핵심 제안 문장과 브랜드 메시지 정리",
                owner="agent",
                due_hint="GTM 가설 확정 후",
                priority="P1",
            ),
            AgentNextAction(
                title="첫 실험 결과를 KPI로 기록",
                owner="agent",
                due_hint="첫 실험 종료 후",
                priority="P2",
            ),
        ],
        evidence=_knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.66 if missing_questions else 0.78,
            reason=(
                "일부 GTM 핵심 정보가 비어 있어 시나리오형 제안과 추가 질문을 함께 반환했습니다."
                if missing_questions
                else "업종, 고객, 제안, 채널 정보가 있어 초기 GTM 흐름을 구체화했습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="marketing_gtm",
            suggested_next_agent=profile.handoff_agent,
            reason="GTM 방향이 정해지면 메시지, 콘텐츠, CRM 중 가장 가까운 후속 작업으로 이어갈 수 있습니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context, checklist_gap_review, risk_rule_review, gtm_template
            ),
            "gtm_strategy_template": gtm_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    return {
        "business_type": request.business_type
        or inputs.get("business_type")
        or "미정 업종",
        "stage": request.stage or inputs.get("stage") or "단계 미정",
        "sales_model": _text(inputs.get("sales_model"), ""),
        "target_customer": _text(inputs.get("target_customer"), "초기 타깃 고객 미정"),
        "problem": _text(inputs.get("problem"), "고객 문제 미정"),
        "offer": _text(inputs.get("offer"), "핵심 제안 미정"),
        "channel": _text(inputs.get("channel"), "주요 채널 미정"),
        "launch_goal": _text(inputs.get("launch_goal"), "출시 목표 미정"),
        "traction_goal": _text(inputs.get("traction_goal"), "초기 검증 목표 미정"),
        "budget": inputs.get("budget") or inputs.get("monthly_marketing_budget"),
        "conversion_action": _text(inputs.get("conversion_action"), "전환 행동 미정"),
        "success_metric": _text(inputs.get("success_metric"), "성공 기준 미정"),
        "launch_window": _text(inputs.get("launch_window"), "실험 기간 미정"),
        "handoff_focus": _text(inputs.get("handoff_focus"), "후속 방향 미정"),
        "use_llm": bool(inputs.get("use_llm")),
    }


def _build_knowledge_risks(risk_rule_review: list[dict[str, str]]) -> list[AgentRisk]:
    return [
        AgentRisk(
            type="market",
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
    sources = _load_gtm_strategy_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=f"ev_{source['doc_id']}",
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/marketing_gtm/knowledge/strategy/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _build_missing_questions(context: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    if context["target_customer"] == "초기 타깃 고객 미정":
        questions.append("가장 먼저 검증할 고객군은 누구인가요?")
    if context["offer"] == "핵심 제안 미정":
        questions.append("고객에게 약속할 핵심 제안은 무엇인가요?")
    if context["channel"] == "주요 채널 미정":
        questions.append("현재 가장 가능성이 높다고 보는 채널은 무엇인가요?")
    if context["traction_goal"] == "초기 검증 목표 미정":
        questions.append("첫 2주 안에 어떤 반응을 성공 신호로 볼까요?")
    return questions[:5]


def _build_ai_gtm_note(
    request: AgentRunRequest, context: dict[str, Any], profile: GtmProfile
) -> str:
    system_prompt = (
        "너는 창업지원 AI의 마케팅·브랜드·GTM 매니저다. "
        "외부 조사를 한 것처럼 말하지 말고, 제공된 사용자 입력과 GTM 프로필만 바탕으로 "
        "초기 시장진입 검증 관점을 간결하게 제안한다."
    )
    user_prompt = (
        f"업종: {context['business_type']}\n"
        f"창업 단계: {context['stage']}\n"
        f"GTM 유형: {profile.label}\n"
        f"타깃 고객: {context['target_customer']}\n"
        f"고객 문제: {context['problem']}\n"
        f"핵심 제안: {context['offer']}\n"
        f"우선 채널: {context['channel']}\n"
        f"출시 목표: {context['launch_goal']}\n"
        f"초기 검증 목표: {context['traction_goal']}\n\n"
        "3문장 이내로 가장 먼저 검증해야 할 GTM 가설과 실패 시 조정 방향을 한국어로 작성해줘."
    )
    try:
        result = llm_client.complete(
            system_prompt=system_prompt, user_prompt=user_prompt
        )
    except LLMClientError as exc:
        return f"LLM GTM 보조 메모는 실패했습니다. 규칙 기반 GTM 제안으로 진행합니다. 실패 원인: {exc}"
    return result.content.strip()


def _format_missing_questions(questions: list[str]) -> str:
    if not questions:
        return "현재 입력만으로 1차 GTM 설계가 가능합니다."
    return "정확도를 높이려면 " + " / ".join(questions)


def _format_list(items: tuple[str, ...]) -> str:
    return " / ".join(items)


def _text(value: object, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default
