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
from app.tools.marketing_gtm.performance_marketing_knowledge import (
    build_campaign_template as _build_campaign_template,
    build_checklist_gap_review as _build_checklist_gap_review,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_readiness_rubric as _build_readiness_rubric,
    build_risk_rule_review as _build_risk_rule_review,
    load_performance_marketing_knowledge as _load_performance_marketing_knowledge,
)
from app.tools.marketing_gtm.performance_marketing_tool import (
    ChannelProfile,
    build_budget_plan as _build_budget_plan,
    build_cac_plan as _build_cac_plan,
    build_conversion_events as _build_conversion_events,
    build_experiment_plan as _build_experiment_plan,
    build_landing_check as _build_landing_check,
    normalize_list as _normalize_list,
    parse_int as _parse_int,
    parse_money as _parse_money,
    parse_rate as _parse_rate,
    select_channel_profile,
)


AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "marketing_gtm_performance_marketing",
    "name": "Performance Marketing 에이전트",
    "description": "광고 예산, CAC, 전환 이벤트, 랜딩페이지, 실험 설계를 기준으로 초기 퍼포먼스 캠페인을 설계한다.",
    "use_when": [
        "사용자가 광고 집행, 예산, 캠페인 구조를 묻는다.",
        "검색 광고, SNS 광고, 유료 채널 실험을 설계해야 한다.",
        "CAC, 전환 이벤트, 랜딩페이지 측정 기준이 필요하다.",
        "광고비를 학습비와 성과비로 나누어 실험하고 싶다.",
    ],
    "routing_keywords": [
        "광고",
        "퍼포먼스",
        "마케팅비",
        "예산",
        "캠페인",
        "검색광고",
        "sns 광고",
        "전환",
        "roas",
        "cac",
        "랜딩",
        "랜딩페이지",
        "실험",
        "전환 이벤트",
    ],
    "input_schema": {
        "target_customer": "타깃 고객",
        "channel": "광고 채널",
        "conversion_goal": "전환 목표",
        "monthly_ad_budget": "월 광고 예산",
        "target_cac": "목표 CAC",
        "average_order_value": "객단가 또는 예상 계약 금액",
        "gross_margin_rate": "공헌이익률 또는 매출총이익률",
        "landing_page_status": "랜딩페이지 준비 상태",
        "tracking_events": "이미 정의된 전환 이벤트 목록",
        "experiment_duration_days": "첫 실험 기간",
        "use_llm": "LLM 기반 캠페인 메시지·실험 보조 메모 사용 여부",
    },
    "outputs": [
        "캠페인 가설",
        "예산·CAC 기준",
        "전환 이벤트",
        "랜딩페이지 점검",
        "첫 실험 설계",
        "콘텐츠/KPI handoff",
    ],
    "handoff": ["marketing_gtm_content_seo", "growth_risk_kpi_performance"],
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    profile = select_channel_profile(context)
    budget_plan = _build_budget_plan(context)
    cac_plan = _build_cac_plan(context)
    conversion_events = _build_conversion_events(context, profile)
    landing_check = _build_landing_check(context, profile)
    experiment_plan = _build_experiment_plan(context, profile)
    missing_questions = _build_missing_questions(context)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    readiness_rubric = _build_readiness_rubric(context)
    campaign_template = _build_campaign_template(context)
    knowledge_summary = _build_knowledge_summary(
        checklist_gap_review, risk_rule_review, readiness_rubric
    )
    ai_note = (
        _build_ai_performance_note(
            context=context,
            profile=profile,
            budget_plan=budget_plan,
            cac_plan=cac_plan,
            conversion_events=conversion_events,
            landing_check=landing_check,
            experiment_plan=experiment_plan,
        )
        if context["use_llm"]
        else None
    )

    findings = [
        AgentFinding(
            title="캠페인 가설",
            detail=(
                f"{context['target_customer']}을 대상으로 {context['channel']}에서 "
                f"'{context['conversion_goal']}' 전환을 검증합니다. {profile.fit}"
            ),
            impact="high",
        ),
        AgentFinding(
            title="예산·CAC 기준",
            detail=f"{budget_plan}\n{cac_plan}",
            impact="high",
        ),
        AgentFinding(
            title="전환 이벤트",
            detail=conversion_events,
            impact="high",
        ),
        AgentFinding(
            title="랜딩페이지 점검",
            detail=landing_check,
            impact="high",
        ),
        AgentFinding(
            title="첫 실험 설계",
            detail=experiment_plan,
            impact="medium",
        ),
        AgentFinding(
            title="지식팩 기반 광고 실행 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=_knowledge_evidence_ids(),
        ),
        AgentFinding(
            title="캠페인 가설 카드·실험표 템플릿",
            detail=campaign_template,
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
                title="AI 퍼포먼스 마케팅 보조 메모",
                detail=ai_note,
                impact="medium",
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="Performance Marketing 에이전트",
        status="completed",
        summary=(
            f"{context['channel']} 캠페인을 {profile.label}으로 보고 예산, CAC, "
            "전환 이벤트, 랜딩페이지, 첫 실험을 정리했습니다."
        ),
        findings=findings,
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="finance",
                    level="medium",
                    description=profile.risk_note,
                    recommended_action="광고 집행 전 예산 상한, 전환 이벤트, 중단 기준을 먼저 고정합니다.",
                ),
                AgentRisk(
                    type="data",
                    level="medium",
                    description="전환 이벤트와 랜딩 추적이 없으면 CAC, ROAS, 리드 품질을 해석하기 어렵습니다.",
                    recommended_action="캠페인 시작 전 랜딩 방문, CTA 클릭, 문의/구매 완료, 후속 전환 이벤트를 정의합니다.",
                ),
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=[
            AgentNextAction(
                title="전환 이벤트와 CAC 기준 확정",
                owner="user",
                due_hint="광고 집행 전",
                priority="P1",
            ),
            AgentNextAction(
                title="콘텐츠·SEO 에이전트로 랜딩 메시지 점검",
                owner="agent",
                due_hint="캠페인 세팅 전",
                priority="P1",
            ),
            AgentNextAction(
                title="KPI·성과관리 에이전트로 실험 지표 연결",
                owner="agent",
                due_hint="첫 실험 시작 전",
                priority="P2",
            ),
        ],
        evidence=_knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.66 if missing_questions else 0.8,
            reason=(
                "일부 캠페인 핵심 정보가 비어 있어 기본 실험 설계와 추가 질문을 함께 반환했습니다."
                if missing_questions
                else "예산, 채널, 전환 목표, 랜딩 조건이 있어 초기 실험 기준을 구체화했습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="marketing_gtm",
            suggested_next_agent="marketing_gtm_content_seo",
            reason="광고 전환율은 랜딩 메시지, 콘텐츠 신뢰 근거, CTA 품질에 크게 영향을 받습니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context,
                checklist_gap_review,
                risk_rule_review,
                readiness_rubric,
                campaign_template,
            ),
            "performance_marketing_template": campaign_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    return {
        "business_type": request.business_type
        or inputs.get("business_type")
        or "미정 업종",
        "target_customer": _text(inputs.get("target_customer"), "타깃 고객 미정"),
        "channel": _text(inputs.get("channel"), "광고 채널 미정"),
        "conversion_goal": _text(inputs.get("conversion_goal"), "전환 목표 미정"),
        "monthly_ad_budget": _parse_money(inputs.get("monthly_ad_budget")),
        "target_cac": _parse_money(inputs.get("target_cac")),
        "average_order_value": _parse_money(inputs.get("average_order_value")),
        "gross_margin_rate": _parse_rate(inputs.get("gross_margin_rate")),
        "landing_page_status": _text(
            inputs.get("landing_page_status"), "랜딩페이지 상태 미정"
        ),
        "tracking_events": _normalize_list(inputs.get("tracking_events")),
        "experiment_duration_days": _parse_int(
            inputs.get("experiment_duration_days"), 14
        ),
        "stop_loss_rule": _text(inputs.get("stop_loss_rule"), ""),
        "use_llm": bool(inputs.get("use_llm")),
    }


def _build_missing_questions(context: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    if context["target_customer"] == "타깃 고객 미정":
        questions.append("광고가 가장 먼저 설득해야 할 고객군은 누구인가요?")
    if context["channel"] == "광고 채널 미정":
        questions.append("먼저 실험할 광고 채널은 무엇인가요?")
    if context["conversion_goal"] == "전환 목표 미정":
        questions.append("광고 클릭 후 사용자가 해야 할 전환 행동은 무엇인가요?")
    if not context["monthly_ad_budget"]:
        questions.append("첫 달 광고 예산 상한은 얼마인가요?")
    if context["landing_page_status"] == "랜딩페이지 상태 미정":
        questions.append("랜딩페이지는 준비됐나요, 아니면 새로 만들어야 하나요?")
    return questions


def _build_ai_performance_note(
    context: dict[str, Any],
    profile: ChannelProfile,
    budget_plan: str,
    cac_plan: str,
    conversion_events: str,
    landing_check: str,
    experiment_plan: str,
) -> str:
    system_prompt = (
        "너는 창업지원 AI의 Performance Marketing 에이전트다. "
        "제공된 사용자 입력, 채널 profile, 규칙 기반 예산/CAC/전환 이벤트/실험 설계만 바탕으로 "
        "광고 실행자가 바로 쓸 수 있는 캠페인 메모를 작성한다. "
        "외부 성과 수치나 보장된 ROAS를 꾸며내지 말고, 중단 기준과 측정 기준을 분명히 쓴다."
    )
    user_prompt = (
        "[사용자 광고 조건]\n"
        f"- 업종: {context['business_type']}\n"
        f"- 타깃 고객: {context['target_customer']}\n"
        f"- 광고 채널: {context['channel']}\n"
        f"- 전환 목표: {context['conversion_goal']}\n"
        f"- 월 예산: {context['monthly_ad_budget'] or '미입력'}\n"
        f"- 목표 CAC: {context['target_cac'] or '미입력'}\n"
        f"- 랜딩 상태: {context['landing_page_status']}\n\n"
        "[채널 profile]\n"
        f"- 유형: {profile.label}\n"
        f"- 적합성: {profile.fit}\n"
        f"- 주요 이벤트 흐름: {profile.primary_event}\n\n"
        "[규칙 기반 점검]\n"
        f"{budget_plan}\n"
        f"{cac_plan}\n\n"
        "[전환 이벤트]\n"
        f"{conversion_events}\n\n"
        "[랜딩 점검]\n"
        f"{landing_check}\n\n"
        "[첫 실험]\n"
        f"{experiment_plan}\n\n"
        "위 자료만 바탕으로 다음 형식으로 6줄 이내 실행 메모를 작성해줘.\n"
        "1. 첫 캠페인 가설\n"
        "2. 광고 소재 메시지 2안\n"
        "3. 랜딩 첫 화면에서 고쳐야 할 문장\n"
        "4. 반드시 기록할 이벤트\n"
        "5. 중단 또는 수정 기준\n"
        "6. 다음 handoff"
    )
    try:
        result = llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
    except LLMClientError as exc:
        return f"LLM 퍼포먼스 마케팅 보조 메모는 실패했습니다. 규칙 기반 캠페인 설계로 진행합니다. 실패 원인: {exc}"
    return result.content.strip()


def _format_missing_questions(questions: list[str]) -> str:
    if not questions:
        return "현재 입력만으로 1차 퍼포먼스 마케팅 실험 설계가 가능합니다."
    return "정확도를 높이려면 " + " / ".join(questions)


def _build_knowledge_risks(risk_rule_review: list[dict[str, str]]) -> list[AgentRisk]:
    risks: list[AgentRisk] = []
    for rule in risk_rule_review:
        risk_type = _risk_type_for_rule(rule["id"])
        risks.append(
            AgentRisk(
                type=risk_type,
                level=rule["level"],  # type: ignore[arg-type]
                description=rule["message"],
                recommended_action=rule["recommended_action"],
            )
        )
    return risks


def _risk_type_for_rule(rule_id: str) -> str:
    if "budget" in rule_id or "cac" in rule_id:
        return "finance"
    if "tracking" in rule_id or "landing" in rule_id:
        return "data"
    return "market"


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
            source_url="internal://agents/subagents/marketing_gtm/knowledge/performance_marketing",
            checked_at=str(source.get("last_verified_at") or date.today().isoformat()),
            note=str(source["summary"]),
        )
        for source in _load_performance_marketing_knowledge()["sources"]["sources"]
    ]


def _knowledge_evidence_ids() -> list[str]:
    return [
        str(source["doc_id"])
        for source in _load_performance_marketing_knowledge()["sources"]["sources"]
    ]


def _text(value: object, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default
