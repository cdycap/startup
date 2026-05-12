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
from app.tools.marketing_gtm.content_seo_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_content_template as _build_content_template,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_risk_rule_review as _build_risk_rule_review,
    load_content_seo_knowledge as _load_content_seo_knowledge,
)
from app.tools.marketing_gtm.content_seo_tool import (
    ContentProfile,
    build_content_calendar as _build_content_calendar,
    build_content_pillars as _build_content_pillars,
    build_landing_message as _build_landing_message,
    build_search_intent as _build_search_intent,
    format_playbook_notes as _format_playbook_notes,
    select_content_profile,
)


AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "marketing_gtm_content_seo",
    "name": "Content & SEO 에이전트",
    "description": "검색 의도, 콘텐츠 축, 콘텐츠 캘린더, 랜딩 메시지와 SEO 방향을 업종별 플레이북과 함께 설계한다.",
    "use_when": [
        "사용자가 블로그, 상세페이지, 콘텐츠 캘린더를 묻는다.",
        "검색 유입과 SEO 키워드 전략이 필요하다.",
        "광고나 브랜드 메시지를 콘텐츠로 풀어야 한다.",
        "업종별 플레이북을 바탕으로 콘텐츠 소재를 잡아야 한다.",
    ],
    "routing_keywords": [
        "콘텐츠",
        "seo",
        "검색",
        "키워드",
        "블로그",
        "상세페이지",
        "랜딩페이지",
        "카피",
        "캘린더",
        "게시물",
        "인스타",
        "유튜브",
        "검색의도",
        "콘텐츠 축",
    ],
    "input_schema": {
        "target_customer": "타깃 고객",
        "content_topic": "콘텐츠 주제",
        "keyword": "핵심 키워드",
        "cadence": "발행 주기",
        "channel": "콘텐츠 채널",
        "offer": "랜딩에서 제안할 핵심 가치",
        "conversion_goal": "콘텐츠 이후 전환 목표",
        "active_playbooks": "적용할 업종별 플레이북 ID 목록",
        "use_llm": "LLM 기반 콘텐츠 제목·캘린더·랜딩 카피 보조 메모 사용 여부",
    },
    "outputs": [
        "검색 의도 맵",
        "콘텐츠 축",
        "콘텐츠 캘린더",
        "랜딩 메시지",
        "CRM handoff",
    ],
    "handoff": ["marketing_gtm_growth_crm"],
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    profile = select_content_profile(request.active_playbooks, request.inputs, context)
    search_intent = _build_search_intent(context, profile)
    content_pillars = _build_content_pillars(context, profile)
    content_calendar = _build_content_calendar(context, profile)
    landing_message = _build_landing_message(context, profile)
    missing_questions = _build_missing_questions(context)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    content_template = _build_content_template(context)
    knowledge_summary = _build_knowledge_summary(checklist_gap_review, risk_rule_review)
    ai_note = (
        _build_ai_content_seo_note(
            context=context,
            profile=profile,
            search_intent=search_intent,
            content_pillars=content_pillars,
            content_calendar=content_calendar,
            landing_message=landing_message,
        )
        if context["use_llm"]
        else None
    )

    findings = [
        AgentFinding(
            title="검색 의도 맵",
            detail=search_intent,
            impact="high",
        ),
        AgentFinding(
            title="콘텐츠 축",
            detail=content_pillars,
            impact="high",
        ),
        AgentFinding(
            title="콘텐츠 캘린더",
            detail=content_calendar,
            impact="medium",
        ),
        AgentFinding(
            title="랜딩 메시지",
            detail=landing_message,
            impact="high",
        ),
        AgentFinding(
            title="플레이북 반영 메모",
            detail=_format_playbook_notes(profile),
            impact="medium",
        ),
        AgentFinding(
            title="추가로 확인할 질문",
            detail=_format_missing_questions(missing_questions),
            impact="medium",
        ),
        AgentFinding(
            title="지식팩 기반 콘텐츠·SEO 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=[
                "ev_content_seo_search_intent_framework",
                "ev_content_conversion_guardrail",
            ],
        ),
        AgentFinding(
            title="콘텐츠 실행 템플릿",
            detail=content_template,
            impact="medium",
            evidence_ids=["ev_content_calendar_operation_standard"],
        ),
    ]
    if ai_note:
        findings.insert(
            5,
            AgentFinding(
                title="AI 콘텐츠·SEO 보조 메모",
                detail=ai_note,
                impact="medium",
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="Content & SEO 에이전트",
        status="completed",
        summary=(
            f"{context['business_type']} 콘텐츠 전략을 {profile.label}으로 보고 "
            "검색 의도, 콘텐츠 축, 캘린더, 랜딩 메시지를 정리했습니다."
        ),
        findings=findings,
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="market",
                    level="medium",
                    description=profile.risk_note,
                    recommended_action="검색 의도별 콘텐츠가 어떤 전환 행동으로 이어지는지 랜딩 CTA와 함께 설계합니다.",
                ),
                AgentRisk(
                    type="operation",
                    level="medium",
                    description="발행 주기만 정하고 소유자, 소재 수집, 성과 확인 기준이 없으면 캘린더가 유지되지 않을 수 있습니다.",
                    recommended_action="4주 캘린더마다 담당자, 소재 출처, 측정 지표를 함께 기록합니다.",
                ),
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=[
            AgentNextAction(
                title="4주 콘텐츠 캘린더 확정",
                owner="agent",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="랜딩 CTA와 측정 이벤트 확정",
                owner="agent",
                due_hint="콘텐츠 발행 전",
                priority="P1",
            ),
            AgentNextAction(
                title="CRM 후속 메시지로 연결",
                owner="agent",
                due_hint="콘텐츠 유입 발생 후",
                priority="P2",
            ),
        ],
        evidence=_knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.67 if missing_questions else 0.8,
            reason=(
                "일부 콘텐츠 핵심 정보가 비어 있어 profile과 플레이북 기반 제안에 추가 질문을 포함했습니다."
                if missing_questions
                else "타깃, 주제, 키워드, 전환 목표 정보가 있어 콘텐츠 실행안을 구체화했습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="marketing_gtm",
            suggested_next_agent="marketing_gtm_growth_crm",
            reason="콘텐츠 유입 이후 재방문, 리드 육성, 상담/구매 전환 관리를 설계할 수 있습니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context, checklist_gap_review, risk_rule_review, content_template
            ),
            "content_seo_template": content_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    return {
        "business_type": request.business_type
        or inputs.get("business_type")
        or "미정 업종",
        "target_customer": _text(inputs.get("target_customer"), "타깃 고객 미정"),
        "content_topic": _text(inputs.get("content_topic"), "핵심 콘텐츠 주제 미정"),
        "keyword": _text(inputs.get("keyword"), "핵심 키워드 미정"),
        "cadence": _text(inputs.get("cadence"), "발행 주기 미정"),
        "channel": _text(inputs.get("channel"), "콘텐츠 채널 미정"),
        "offer": _text(inputs.get("offer"), "핵심 제안 미정"),
        "conversion_goal": _text(inputs.get("conversion_goal"), "전환 목표 미정"),
        "proof_assets": _text(inputs.get("proof_assets"), "신뢰 근거 미정"),
        "owner": _text(inputs.get("owner"), "콘텐츠 담당자 미정"),
        "measurement_event": _text(inputs.get("measurement_event"), "측정 이벤트 미정"),
        "landing_url": _text(inputs.get("landing_url"), "랜딩 연결 위치 미정"),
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
    sources = _load_content_seo_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=f"ev_{source['doc_id']}",
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/marketing_gtm/knowledge/content_seo/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _build_missing_questions(context: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    if context["target_customer"] == "타깃 고객 미정":
        questions.append("콘텐츠가 가장 먼저 설득해야 할 고객군은 누구인가요?")
    if context["content_topic"] == "핵심 콘텐츠 주제 미정":
        questions.append("가장 먼저 다룰 콘텐츠 주제는 무엇인가요?")
    if context["keyword"] == "핵심 키워드 미정":
        questions.append("검색에서 먼저 검증할 핵심 키워드는 무엇인가요?")
    if context["conversion_goal"] == "전환 목표 미정":
        questions.append("콘텐츠를 본 뒤 사용자가 해야 할 다음 행동은 무엇인가요?")
    return questions


def _build_ai_content_seo_note(
    context: dict[str, Any],
    profile: ContentProfile,
    search_intent: str,
    content_pillars: str,
    content_calendar: str,
    landing_message: str,
) -> str:
    system_prompt = (
        "너는 창업지원 AI의 Content & SEO 에이전트다. "
        "제공된 사용자 입력, 콘텐츠 profile, playbook 메모, 규칙 기반 검색 의도/콘텐츠 축/캘린더/랜딩 메시지만 바탕으로 "
        "실행 가능한 콘텐츠·SEO 메모를 작성한다. 외부 검색량이나 순위를 꾸며내지 않는다."
    )
    user_prompt = (
        "[사용자 콘텐츠 조건]\n"
        f"- 업종: {context['business_type']}\n"
        f"- 타깃 고객: {context['target_customer']}\n"
        f"- 콘텐츠 주제: {context['content_topic']}\n"
        f"- 핵심 키워드: {context['keyword']}\n"
        f"- 발행 주기: {context['cadence']}\n"
        f"- 채널: {context['channel']}\n"
        f"- 핵심 제안: {context['offer']}\n"
        f"- 전환 목표: {context['conversion_goal']}\n\n"
        "[콘텐츠 profile]\n"
        f"- 적용 플레이북: {profile.profile_id}\n"
        f"- 유형: {profile.label}\n"
        f"- 증거 기준: {profile.proof_hint}\n\n"
        "[검색 의도]\n"
        f"{search_intent}\n\n"
        "[콘텐츠 축]\n"
        f"{content_pillars}\n\n"
        "[캘린더]\n"
        f"{content_calendar}\n\n"
        "[랜딩 메시지]\n"
        f"{landing_message}\n\n"
        "위 자료만 바탕으로 다음 형식으로 6줄 이내 실행 메모를 작성해줘.\n"
        "1. 이번 주 첫 콘텐츠 제목 2개\n"
        "2. 검색 의도별 키워드 묶음\n"
        "3. 랜딩 첫 문장 후보\n"
        "4. 콘텐츠에서 반드시 넣을 신뢰 근거\n"
        "5. CRM으로 넘길 전환 신호\n"
        "6. 다음 handoff"
    )
    try:
        result = llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
    except LLMClientError as exc:
        return f"LLM 콘텐츠·SEO 보조 메모는 실패했습니다. 규칙 기반 콘텐츠 설계로 진행합니다. 실패 원인: {exc}"
    return result.content.strip()


def _format_missing_questions(questions: list[str]) -> str:
    if not questions:
        return "현재 입력만으로 1차 콘텐츠·SEO 설계가 가능합니다."
    return "정확도를 높이려면 " + " / ".join(questions)


def _text(value: object, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default
