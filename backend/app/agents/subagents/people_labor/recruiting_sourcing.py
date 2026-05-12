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
from app.tools.people_labor.playbook_loader import select_startup_playbook
from app.tools.people_labor.recruiting_sourcing_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_recruiting_template as _build_recruiting_template,
    build_risk_rule_review as _build_risk_rule_review,
    load_recruiting_sourcing_knowledge as _load_recruiting_sourcing_knowledge,
)

AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "people_labor_recruiting_sourcing",
    "name": "채용전략·소싱 에이전트",
    "description": "채용 역할을 유형별로 분류하고 소싱 채널, 공고 메시지, 평가 기준, 면접 질문을 설계한다.",
    "use_when": [
        "사용자가 어디서 어떻게 사람을 뽑을지 묻는다.",
        "채용 공고, 후보자 소싱, 면접 질문이 필요하다.",
        "역할이 정해진 뒤 채용 채널과 평가 기준을 만들고 싶다.",
    ],
    "routing_keywords": [
        "채용",
        "구인",
        "뽑",
        "알바",
        "공고",
        "소싱",
        "면접",
        "후보자",
        "지원자",
        "채용채널",
        "어디서",
    ],
    "input_schema": {
        "role": "채용하려는 역할",
        "employment_type": "근무 형태",
        "region": "채용 또는 근무 지역",
        "required_skills": "필수 역량",
        "schedule": "근무 요일과 시간",
        "compensation_range": "보상 범위",
        "urgency": "채용 또는 투입 시점",
        "use_llm": "LLM 기반 공고문·면접 질문 보조 메모 사용 여부",
    },
    "outputs": [
        "채용 유형과 우선 채널",
        "공고 메시지 초안",
        "평가 기준과 면접 질문",
        "실무 검증 방식",
    ],
    "handoff": ["people_labor_contract_insurance"],
}



ROLE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "creative_content": (
        "영상",
        "동영상",
        "편집",
        "유튜브",
        "쇼츠",
        "릴스",
        "콘텐츠",
        "썸네일",
        "자막",
        "촬영",
        "프리미어",
        "파이널컷",
        "애프터이펙트",
        "크리에이티브",
    ),
    "part_time_frontline": (
        "파트",
        "알바",
        "판매",
        "포장",
        "매장",
        "응대",
        "카운터",
        "서빙",
        "캐셔",
        "front",
    ),
    "skilled_production": (
        "제빵",
        "제과",
        "바리스타",
        "생산",
        "주방",
        "조리",
        "셰프",
        "기술",
        "제조",
        "공정",
    ),
    "professional_specialist": (
        "개발",
        "디자인",
        "마케터",
        "회계",
        "세무",
        "법무",
        "콘텐츠",
        "브랜드",
        "데이터",
        "엔지니어",
    ),
    "sales_gtm": (
        "영업",
        "세일즈",
        "bd",
        "gtm",
        "파트너",
        "제휴",
        "고객개발",
    ),
    "operations_manager": (
        "매니저",
        "점장",
        "운영",
        "관리",
        "sop",
        "발주",
        "재고",
    ),
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    playbook = select_startup_playbook(context)
    recruiting = _build_recruiting_profile(playbook, context)
    missing_questions = _build_missing_questions(context)
    channels = _prioritize_channels(recruiting, context)
    job_post = _build_job_post(recruiting, context)
    evaluation_plan = _build_evaluation_plan(recruiting, context)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    recruiting_template = _build_recruiting_template(context)
    knowledge_summary = _build_knowledge_summary(checklist_gap_review, risk_rule_review)
    ai_note = _build_ai_recruiting_note(
        context=context,
        playbook=playbook,
        recruiting=recruiting,
        channels=channels,
        job_post=job_post,
        evaluation_plan=evaluation_plan,
    ) if context["use_llm"] else None
    risks = _dedupe_risks(
        _build_risks(recruiting, context, missing_questions)
        + _build_knowledge_risks(risk_rule_review)
    )

    findings = [
        AgentFinding(
            title="채용 유형과 우선 채널",
            detail=(
                f"창업 유형: {playbook['label']}\n"
                f"채용 유형: {recruiting['label']}\n"
                f"지역/근무 조건: {context['region']} / {context['employment_type']}\n"
                f"채용 채널: {_format_list(channels)}"
            ),
            impact="high",
        ),
        AgentFinding(
            title="공고 메시지 초안",
            detail=job_post,
            impact="high",
        ),
        AgentFinding(
            title="평가 기준과 면접 질문",
            detail=evaluation_plan,
            impact="medium",
        ),
        AgentFinding(
            title="추가로 확인할 질문",
            detail=(
                "현재 입력만으로 1차 채용 전략을 만들 수 있습니다."
                if not missing_questions
                else _format_list(missing_questions)
            ),
            impact="medium",
        ),
        AgentFinding(
            title="지식팩 기반 채용 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=[
                "ev_recruiting_condition_table_standard",
                "ev_sourcing_channel_fit_framework",
            ],
        ),
        AgentFinding(
            title="채용 조건표·평가 템플릿",
            detail=recruiting_template,
            impact="medium",
            evidence_ids=["ev_candidate_evaluation_guardrail"],
        ),
    ]
    if ai_note:
        findings.insert(
            3,
            AgentFinding(
                title="AI 채용 실행 보조 메모",
                detail=ai_note,
                impact="medium",
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="채용전략·소싱 에이전트",
        status="completed",
        summary=(
            f"{context['role']} 채용을 {recruiting['label']}으로 보고 "
            "소싱 채널, 공고 메시지, 평가 기준, 면접 질문을 정리했습니다."
        ),
        findings=findings,
        risks=risks,
        next_actions=[
            AgentNextAction(
                title="채용 조건표 확정",
                owner="user",
                due_hint="공고 게시 전",
                priority="P1",
            ),
            AgentNextAction(
                title="공고 문구와 면접 질문 최종 작성",
                owner="agent",
                due_hint="채용 조건표 확정 후",
                priority="P1",
            ),
            AgentNextAction(
                title="근로계약·4대보험 검토로 이동",
                owner="agent",
                due_hint="최종 후보자 확정 전",
                priority="P1",
            ),
        ],
        evidence=_knowledge_evidence(),
        confidence=_build_confidence(missing_questions),
        handoff=AgentHandoff(
            suggested_next_manager="people_labor",
            suggested_next_agent="people_labor_contract_insurance",
            reason="채용 조건과 후보자 유형이 정해지면 근로계약, 임금, 보험 기준을 확인해야 합니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context, checklist_gap_review, risk_rule_review, recruiting_template
            ),
            "recruiting_template": recruiting_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    input_analysis = inputs.get("input_analysis")
    if not isinstance(input_analysis, dict):
        input_analysis = {}

    return {
        "business_type": _text(
            request.business_type
            or inputs.get("business_type")
            or input_analysis.get("business_type"),
            "업종 미정",
        ),
        "stage": _text(
            request.stage or inputs.get("stage") or input_analysis.get("stage"),
            "단계 미정",
        ),
        "startup_type": inputs.get("startup_type")
        or input_analysis.get("startup_type")
        or "",
        "startup_type_label": inputs.get("startup_type_label")
        or input_analysis.get("startup_type_label")
        or "",
        "business_form": inputs.get("business_form")
        or input_analysis.get("business_form")
        or "",
        "item": inputs.get("item") or input_analysis.get("item") or "",
        "original_message": inputs.get("original_message")
        or inputs.get("user_message")
        or "",
        "role": _text(inputs.get("role"), "채용 역할 미정"),
        "employment_type": _text(inputs.get("employment_type"), "근무 형태 미정"),
        "region": _text(
            request.region or inputs.get("region") or input_analysis.get("region"),
            "지역 미정",
        ),
        "required_skills": _join_values(
            inputs.get("required_skills"), "필수 역량 미정"
        ),
        "schedule": _text(
            inputs.get("schedule") or inputs.get("work_schedule"), "근무 시간 미정"
        ),
        "compensation_range": _text(
            inputs.get("compensation_range") or inputs.get("pay_range"),
            "보상 범위 미정",
        ),
        "experience_level": _text(inputs.get("experience_level"), "경력 수준 미정"),
        "urgency": _text(
            inputs.get("urgency") or inputs.get("hiring_deadline"), "채용 시점 미정"
        ),
        "work_mode": _text(
            inputs.get("work_mode") or input_analysis.get("operation_type"),
            "근무 방식 미정",
        ),
        "hiring_goal": _text(inputs.get("hiring_goal"), "채용 목표 미정"),
        "evaluation_criteria": _text(inputs.get("evaluation_criteria"), "평가 기준 미정"),
        "trial_task": _text(inputs.get("trial_task"), "실무 검증 과제 미정"),
        "contract_review_needed": _text(
            inputs.get("contract_review_needed"), "계약 검토 여부 미정"
        ),
        "sales_channel": _text(
            inputs.get("sales_channel") or input_analysis.get("sales_channel"), ""
        ),
        "production_type": _text(
            inputs.get("production_type") or input_analysis.get("production_type"),
            "",
        ),
        "use_llm": bool(inputs.get("use_llm")),
    }


def _build_knowledge_risks(risk_rule_review: list[dict[str, str]]) -> list[AgentRisk]:
    return [
        AgentRisk(
            type="people",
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
    sources = _load_recruiting_sourcing_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=f"ev_{source['doc_id']}",
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/people_labor/knowledge/recruiting_sourcing/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _build_recruiting_profile(
    playbook: dict[str, Any], context: dict[str, Any]
) -> dict[str, Any]:
    recruiting = dict(playbook.get("recruiting", {}))
    profile_key = _classify_role_profile(context, recruiting)
    role_profiles = recruiting.get("role_profiles", {})
    if isinstance(role_profiles, dict):
        role_override = role_profiles.get(profile_key)
        if isinstance(role_override, dict):
            recruiting.update(role_override)
    recruiting["label"] = _build_hiring_type_label(profile_key)
    return recruiting


def _classify_role_profile(context: dict[str, Any], recruiting: dict[str, Any]) -> str:
    text = " ".join(str(value) for value in context.values()).lower()
    employment_type = str(context["employment_type"]).lower()
    role_text = str(context["role"]).lower()

    for profile_key, keywords in ROLE_KEYWORDS.items():
        if any(keyword.lower() in text for keyword in keywords):
            if profile_key == "part_time_frontline" and employment_type not in {
                "part_time",
                "알바",
                "파트타임",
            }:
                frontline_role_markers = ("알바", "파트", "판매", "포장", "서빙", "캐셔")
                if not any(marker in role_text for marker in frontline_role_markers):
                    continue
            if (
                profile_key == "operations_manager"
                and recruiting.get("default_hiring_type") != "operations_manager"
            ):
                operations_role_markers = ("점장", "매니저", "관리자", "sop", "발주", "재고")
                if not any(marker in role_text for marker in operations_role_markers):
                    continue
            return profile_key

    if employment_type in {"part_time", "알바", "파트타임"}:
        return "part_time_frontline"

    return str(recruiting.get("default_hiring_type") or "generalist")


def _build_hiring_type_label(profile_key: str) -> str:
    labels = {
        "creative_content": "콘텐츠·크리에이티브형",
        "part_time_frontline": "파트타임·현장 응대형",
        "skilled_production": "숙련 생산·기술형",
        "professional_specialist": "전문직·스페셜리스트형",
        "sales_gtm": "영업·GTM형",
        "operations_manager": "운영관리·매니저형",
        "commerce_operator": "커머스 운영형",
        "service_practitioner": "서비스 실무형",
        "instructor_operator": "강의·교육운영형",
        "generalist": "초기 멀티롤·제너럴리스트형",
    }
    return labels.get(profile_key, "초기 멀티롤·제너럴리스트형")


def _prioritize_channels(
    profile: dict[str, Any], context: dict[str, Any]
) -> tuple[str, ...]:
    channels = [str(channel) for channel in profile.get("preferred_channels", [])]

    if context["region"] != "지역 미정":
        channels.insert(0, f"{context['region']} 기반 생활권/직무 커뮤니티")

    if context["urgency"] != "채용 시점 미정":
        channels.append(
            f"{context['urgency']} 기준으로 즉시 면접 가능한 후보 우선 선별"
        )

    return tuple(channels)


def _build_job_post(profile: dict[str, Any], context: dict[str, Any]) -> str:
    business = context["business_type"]
    role = context["role"]
    skills = context["required_skills"]
    schedule = context["schedule"]
    pay = context["compensation_range"]
    goal = context["hiring_goal"]

    return (
        f"공고 제목: {business} 초기 운영을 함께할 {role} 채용\n"
        f"핵심 메시지: 단순 인력 충원이 아니라 {profile['label']} 역할로 초기 운영 안정화에 기여할 사람을 찾습니다.\n"
        f"주요 업무: {profile.get('work_scope_hint', '합의한 역할 범위의 핵심 업무를 책임지고 실행합니다.')}\n"
        f"필수 역량: {skills}\n"
        f"근무 조건: {schedule} / {pay}\n"
        f"채용 목표: {goal}\n"
        "지원 요청 자료: 가능한 근무 시간, 관련 경험, 바로 투입 가능한 업무, 어려운 업무를 함께 확인합니다."
    )


def _build_evaluation_plan(profile: dict[str, Any], context: dict[str, Any]) -> str:
    criteria = _format_list(
        [str(item) for item in profile.get("screening_criteria", [])]
    )
    questions = _format_list(
        [str(item) for item in profile.get("interview_questions", [])]
    )
    return (
        f"서류/지원서 확인 기준: {criteria}\n"
        f"면접 질문: {questions}\n"
        f"실무 검증: {profile.get('trial_method', '작은 과제와 롤플레이로 실제 수행 방식을 확인')}\n"
        f"현재 우선 확인할 역량: {context['required_skills']}"
    )


def _build_ai_recruiting_note(
    context: dict[str, Any],
    playbook: dict[str, Any],
    recruiting: dict[str, Any],
    channels: tuple[str, ...],
    job_post: str,
    evaluation_plan: str,
) -> str:
    system_prompt = (
        "너는 한국 창업자를 돕는 채용전략·소싱 에이전트다. "
        "반드시 제공된 사용자 입력, 창업 유형 playbook, 규칙 기반 채용 전략만 바탕으로 작성한다. "
        "법정 근로조건이나 보험 판단을 단정하지 말고 필요한 경우 노무 검토 필요라고 표시한다. "
        "한국어로 간결하게 작성한다."
    )
    user_prompt = (
        "[사용자 채용 조건]\n"
        f"- 업종: {context['business_type']}\n"
        f"- 창업 단계: {context['stage']}\n"
        f"- 역할: {context['role']}\n"
        f"- 근무 형태: {context['employment_type']}\n"
        f"- 지역: {context['region']}\n"
        f"- 필수 역량: {context['required_skills']}\n"
        f"- 근무 시간: {context['schedule']}\n"
        f"- 보상 범위: {context['compensation_range']}\n"
        f"- 채용 시점: {context['urgency']}\n\n"
        "[분류 결과]\n"
        f"- 창업 유형: {playbook['label']}\n"
        f"- 채용 유형: {recruiting['label']}\n"
        f"- 우선 채널: {_format_list(channels)}\n\n"
        "[규칙 기반 공고 초안]\n"
        f"{job_post}\n\n"
        "[규칙 기반 평가 계획]\n"
        f"{evaluation_plan}\n\n"
        "위 자료만 바탕으로 다음 형식으로 6줄 이내 채용 실행 메모를 작성해줘.\n"
        "1. 가장 먼저 써야 할 공고 메시지 한 문장\n"
        "2. 채널별 강조 포인트\n"
        "3. 면접에서 반드시 확인할 질문 2개\n"
        "4. 좋은 후보 신호\n"
        "5. 위험 후보 신호\n"
        "6. 공고 전 노무 검토가 필요한 조건"
    )
    try:
        result = llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
    except LLMClientError as exc:
        return f"LLM 채용 실행 보조 메모는 실패했습니다. 규칙 기반 채용 전략으로 진행합니다. 실패 원인: {exc}"
    return result.content.strip()


def _build_missing_questions(context: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    if context["role"] == "채용 역할 미정":
        questions.append("정확히 어떤 역할을 먼저 채용해야 하나요?")
    if context["schedule"] == "근무 시간 미정":
        questions.append("주 몇 일, 어느 시간대에 투입되어야 하나요?")
    if context["compensation_range"] == "보상 범위 미정":
        questions.append("시급/월급/프로젝트비 등 보상 범위는 어느 정도인가요?")
    if context["region"] == "지역 미정":
        questions.append("오프라인 근무라면 어느 지역에서 채용해야 하나요?")
    if context["required_skills"] == "필수 역량 미정":
        questions.append("반드시 갖춰야 할 경험이나 기술은 무엇인가요?")
    return questions


def _build_risks(
    profile: dict[str, Any], context: dict[str, Any], missing_questions: list[str]
) -> list[AgentRisk]:
    risks = [
        AgentRisk(
            type="people",
            level="medium",
            description=str(
                profile.get(
                    "risk_note",
                    "역할 범위와 산출물 기준이 모호하면 기대 불일치가 커질 수 있습니다.",
                )
            ),
            recommended_action="공고 전에 역할 범위, 근무 조건, 평가 기준을 한 장으로 정리합니다.",
        )
    ]

    if missing_questions:
        risks.append(
            AgentRisk(
                type="people",
                level="medium",
                description="채용 조건 일부가 비어 있어 지원자 기대치와 실제 업무가 어긋날 수 있습니다.",
                recommended_action="부족한 조건을 확정한 뒤 공고와 면접 질문에 같은 기준으로 반영합니다.",
            )
        )

    if context["employment_type"].lower() in {"part_time", "알바", "파트타임"}:
        risks.append(
            AgentRisk(
                type="people",
                level="medium",
                description="파트타임 채용은 근무 가능 시간과 대체 인력 기준이 불명확하면 운영 공백이 생깁니다.",
                recommended_action="피크타임, 휴무 대체, 지각/결근 대응 기준을 사전에 합의합니다.",
            )
        )

    return risks


def _build_confidence(missing_questions: list[str]) -> AgentConfidence:
    if not missing_questions:
        return AgentConfidence(
            score=0.82,
            reason="역할, 조건, 역량 정보가 충분해 채널과 평가 기준을 구체화했습니다.",
        )

    return AgentConfidence(
        score=0.68,
        reason="채용 전략 초안은 만들 수 있지만 일부 조건이 비어 있어 공고 전 추가 확인이 필요합니다.",
    )


def _join_values(value: object, default: str) -> str:
    if isinstance(value, list) and value:
        return ", ".join(str(item) for item in value)
    if value:
        return str(value)
    return default


def _text(value: object, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def _format_list(items: tuple[str, ...] | list[str]) -> str:
    return " / ".join(items)
