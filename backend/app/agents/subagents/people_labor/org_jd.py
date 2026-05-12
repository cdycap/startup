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
from app.tools.people_labor.org_jd_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_org_jd_template as _build_org_jd_template,
    build_risk_rule_review as _build_risk_rule_review,
    load_org_jd_knowledge as _load_org_jd_knowledge,
)
from app.tools.people_labor.playbook_loader import select_startup_playbook

AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "people_labor_org_jd",
    "name": "조직설계·JD 에이전트",
    "description": "창업 아이템을 8개 창업 유형으로 분류하고 초기 조직 구성, 역할 분리, JD 초안을 만든다.",
    "use_when": [
        "사용자가 초기 조직 구성이나 필요 인원 수를 묻는다.",
        "대표와 직원의 역할 분담을 정리해야 한다.",
        "직무기술서, JD, 채용 전 역할 정의가 필요하다.",
    ],
    "routing_keywords": [
        "조직",
        "몇 명",
        "몇명",
        "인원",
        "필요 인력",
        "역할",
        "역할분담",
        "직무",
        "jd",
        "직무기술서",
        "팀 구성",
    ],
    "input_schema": {
        "business_type": "업종 또는 창업 아이템",
        "founder_role": "대표가 직접 맡을 업무",
        "planned_roles": "이미 검토 중인 역할 목록",
        "opening_hours": "영업시간과 휴무일",
        "team_size": "현재 팀원 수",
        "monthly_people_budget": "월 인건비 예산",
        "use_llm": "LLM 기반 위임 우선순위·JD 보조 메모 사용 여부",
    },
    "outputs": [
        "창업 유형과 업무 덩어리",
        "최소/권장/확장 인력 구성",
        "역할별 JD 초안",
        "추가 확인 질문",
    ],
    "handoff": ["people_labor_recruiting_sourcing"],
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    playbook = select_startup_playbook(context)
    workstreams = _build_workstreams(playbook, context)
    scenarios = _build_staffing_scenarios(playbook, context)
    jd_drafts = _build_jd_drafts(playbook, context, scenarios)
    missing_questions = _build_missing_questions(context, playbook)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    org_jd_template = _build_org_jd_template(context, jd_drafts)
    knowledge_summary = _build_knowledge_summary(checklist_gap_review, risk_rule_review)
    risks = _dedupe_risks(
        _build_people_risks(playbook, missing_questions)
        + _build_knowledge_risks(risk_rule_review)
    )
    confidence_score = 0.62 if missing_questions else 0.78
    ai_note = (
        _build_ai_org_jd_note(
            context=context,
            playbook=playbook,
            workstreams=workstreams,
            scenarios=scenarios,
            jd_drafts=jd_drafts,
        )
        if context["use_llm"]
        else None
    )

    findings = [
        AgentFinding(
            title="창업 유형과 업무 덩어리",
            detail=(
                f"창업 유형은 '{playbook['label']}'로 분류했습니다. "
                f"먼저 나눠야 할 업무는 {workstreams}입니다."
            ),
            impact="high",
        ),
        AgentFinding(
            title="인력 구성 시나리오",
            detail=_format_scenarios(scenarios),
            impact="high",
        ),
        AgentFinding(
            title="역할별 JD 초안",
            detail=_format_jd_drafts(jd_drafts),
            impact="medium",
        ),
        AgentFinding(
            title="추가로 확인할 질문",
            detail=_format_missing_questions(missing_questions),
            impact="medium",
        ),
        AgentFinding(
            title="지식팩 기반 조직·JD 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=[
                "ev_org_design_workstream_framework",
                "ev_jd_quality_standard",
            ],
        ),
        AgentFinding(
            title="조직설계·JD 실행 템플릿",
            detail=org_jd_template,
            impact="medium",
            evidence_ids=["ev_founder_dependency_guardrail"],
        ),
    ]
    if ai_note:
        findings.insert(
            3,
            AgentFinding(
                title="AI 조직설계·JD 보조 메모",
                detail=ai_note,
                impact="medium",
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="조직설계·JD 에이전트",
        status="completed",
        summary=(
            f"{context['business_type']} 창업을 {playbook['label']} 모델로 보고 "
            "초기 조직 구성, 역할 분리, JD 초안을 시나리오별로 정리했습니다."
        ),
        findings=findings,
        risks=risks,
        next_actions=[
            AgentNextAction(
                title="최소/권장/확장 구성 중 기준 시나리오 선택",
                owner="user",
                due_hint="다음 응답",
                priority="P1",
            ),
            AgentNextAction(
                title="역할별 핵심 업무와 근무 조건 확정",
                owner="user",
                due_hint="채용 공고 작성 전",
                priority="P1",
            ),
            AgentNextAction(
                title="채용전략·소싱 에이전트로 채널 검토",
                owner="agent",
                due_hint="JD 초안 작성 후",
                priority="P2",
            ),
        ],
        evidence=_knowledge_evidence(),
        confidence=AgentConfidence(
            score=confidence_score,
            reason=(
                "입력 정보가 일부 부족해 시나리오형 제안과 추가 질문을 함께 반환했습니다."
                if missing_questions
                else "업종, 운영 조건, 역할 정보가 비교적 충분해 구체 시나리오를 제안했습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="people_labor",
            suggested_next_agent="people_labor_recruiting_sourcing",
            reason="역할 정의 후 채용 채널, 공고 메시지, 평가 기준을 이어서 설계할 수 있습니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context, checklist_gap_review, risk_rule_review, org_jd_template
            ),
            "org_jd_template": org_jd_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    input_analysis = inputs.get("input_analysis")
    if not isinstance(input_analysis, dict):
        input_analysis = {}

    return {
        "business_type": request.business_type
        or inputs.get("business_type")
        or input_analysis.get("business_type")
        or inputs.get("industry")
        or "미정 업종",
        "stage": request.stage
        or inputs.get("stage")
        or input_analysis.get("stage")
        or "단계 미정",
        "region": request.region
        or inputs.get("region")
        or input_analysis.get("region"),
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
        "original_message": inputs.get("original_message", ""),
        "founder_role": inputs.get("founder_role", "대표 역할 미정"),
        "founder_skills": inputs.get("founder_skills", []),
        "planned_roles": inputs.get("planned_roles") or inputs.get("roles") or [],
        "operation_type": inputs.get("operation_type")
        or input_analysis.get("operation_type")
        or "",
        "production_type": inputs.get("production_type")
        or input_analysis.get("production_type")
        or "",
        "opening_hours": inputs.get("opening_hours", ""),
        "team_size": inputs.get("team_size"),
        "monthly_people_budget": inputs.get("monthly_people_budget"),
        "has_offline_space": inputs.get("has_offline_space"),
        "uses_delivery": inputs.get("uses_delivery"),
        "uses_reservation": inputs.get("uses_reservation"),
        "sales_channel": inputs.get("sales_channel")
        or input_analysis.get("sales_channel")
        or "",
        "core_work": inputs.get("core_work", []),
        "role_authority": inputs.get("role_authority", ""),
        "performance_criteria": inputs.get("performance_criteria", ""),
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
    sources = _load_org_jd_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=f"ev_{source['doc_id']}",
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/people_labor/knowledge/org_jd/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _build_workstreams(profile: dict[str, Any], context: dict[str, Any]) -> str:
    workstreams = list(profile["workstreams"])
    core_work = context.get("core_work")
    if isinstance(core_work, list):
        for work in core_work:
            if work and str(work) not in workstreams:
                workstreams.append(str(work))
    return ", ".join(workstreams)


def _build_staffing_scenarios(
    profile: dict[str, Any], context: dict[str, Any]
) -> dict[str, list[str]]:
    staffing = profile.get("staffing")
    if isinstance(staffing, dict):
        minimal = staffing["minimal"]
        recommended = staffing["recommended"]
        scale = staffing["scale"]
    else:
        minimal = profile["minimal"]
        recommended = profile["recommended"]
        scale = profile["scale"]
    scenarios = {
        "최소 구성": list(minimal),
        "권장 구성": list(recommended),
        "확장 구성": list(scale),
    }
    planned_roles = context.get("planned_roles")
    if isinstance(planned_roles, list) and planned_roles:
        scenarios["현재 검토 중인 역할"] = [
            f"{role}: 실제 업무 범위, 근무 조건, 성과 기준을 확정해야 합니다."
            for role in planned_roles
        ]
    elif planned_roles:
        scenarios["현재 검토 중인 역할"] = [
            f"{planned_roles}: 실제 업무 범위, 근무 조건, 성과 기준을 확정해야 합니다."
        ]

    founder_role = context.get("founder_role")
    if founder_role and founder_role != "대표 역할 미정":
        scenarios["대표 우선 담당"] = [
            f"{founder_role}: 초기에는 대표가 직접 맡되, 반복 업무와 병목 업무를 분리해 위임 기준을 정합니다."
        ]
    return scenarios


def _build_jd_drafts(
    profile: dict[str, Any],
    context: dict[str, Any],
    scenarios: dict[str, list[str]],
) -> list[str]:
    role_names = [str(role) for role in profile.get("jd_roles", [])]
    if not role_names:
        role_names = [
            role.split(":", maxsplit=1)[0] for role in scenarios["권장 구성"][:3]
        ]
    business_type = context["business_type"]
    return [
        (
            f"{role_name} JD: {business_type}의 초기 운영 안정화를 위해 "
            "역할 목적, 주요 업무 5개, 필수 역량, 근무 조건, 성과 기준을 한 장으로 정리합니다."
        )
        for role_name in role_names[:3]
    ]


def _build_ai_org_jd_note(
    context: dict[str, Any],
    playbook: dict[str, Any],
    workstreams: str,
    scenarios: dict[str, list[str]],
    jd_drafts: list[str],
) -> str:
    system_prompt = (
        "너는 한국 창업자를 돕는 조직설계·JD 에이전트다. "
        "반드시 제공된 사용자 입력, 창업 유형 playbook, 규칙 기반 조직 구성 결과만 바탕으로 작성한다. "
        "인원 수나 법정 근로조건을 새로 단정하지 말고, 역할 분리와 위임 우선순위를 간결하게 제안한다. "
        "한국어로 작성한다."
    )
    user_prompt = (
        "[사용자 조직 조건]\n"
        f"- 업종: {context['business_type']}\n"
        f"- 창업 단계: {context['stage']}\n"
        f"- 지역: {context['region'] or '미입력'}\n"
        f"- 대표 역할: {context['founder_role']}\n"
        f"- 대표 보유 역량: {_format_context_list(context['founder_skills'])}\n"
        f"- 현재 검토 역할: {_format_context_list(context['planned_roles'])}\n"
        f"- 영업/운영 시간: {context['opening_hours'] or '미입력'}\n"
        f"- 현재 팀원 수: {context['team_size'] or '미입력'}\n"
        f"- 월 인건비 예산: {context['monthly_people_budget'] or '미입력'}\n\n"
        "[분류 결과]\n"
        f"- 창업 유형: {playbook['label']}\n"
        f"- 업무 덩어리: {workstreams}\n\n"
        "[규칙 기반 인력 구성]\n"
        f"{_format_scenarios(scenarios)}\n\n"
        "[규칙 기반 JD 초안]\n"
        f"{_format_jd_drafts(jd_drafts)}\n\n"
        "위 자료만 바탕으로 다음 형식으로 6줄 이내 조직설계 메모를 작성해줘.\n"
        "1. 대표가 당장 직접 맡아야 할 일\n"
        "2. 가장 먼저 위임할 일\n"
        "3. 매뉴얼화 후 넘길 일\n"
        "4. 첫 채용 JD에서 강조할 성과 기준\n"
        "5. 역할 충돌을 막기 위해 정해야 할 권한\n"
        "6. 채용전략 에이전트로 넘길 때 필요한 정보"
    )
    try:
        result = llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
    except LLMClientError as exc:
        return f"LLM 조직설계·JD 보조 메모는 실패했습니다. 규칙 기반 조직 구성으로 진행합니다. 실패 원인: {exc}"
    return result.content.strip()


def _build_missing_questions(
    context: dict[str, Any], profile: dict[str, Any]
) -> list[str]:
    questions: list[str] = []
    if context["business_type"] == "미정 업종":
        questions.append("어떤 업종 또는 창업 아이템인가요?")
    if context["founder_role"] == "대표 역할 미정":
        questions.append("대표가 직접 맡을 수 있는 업무는 무엇인가요?")
    if not context["monthly_people_budget"]:
        questions.append("월 인건비 예산은 어느 정도인가요?")
    if not context["team_size"]:
        questions.append("현재 함께 시작하는 팀원 수는 몇 명인가요?")

    for item in profile.get("required_questions", []):
        if not isinstance(item, dict):
            continue
        field = str(item.get("field", ""))
        question = str(item.get("question", ""))
        if field and question and not context.get(field):
            questions.append(question)
    return questions[:6]


def _build_people_risks(
    profile: dict[str, Any], missing_questions: list[str]
) -> list[AgentRisk]:
    risks = [
        AgentRisk(
            type="people",
            level="medium",
            description="역할 이름만 정하고 실제 업무 범위와 성과 기준을 나누지 않으면 채용 후 책임 충돌이 생길 수 있습니다.",
            recommended_action="각 역할별로 주요 업무, 의사결정 권한, 성과 기준을 먼저 확정합니다.",
        )
    ]
    if missing_questions:
        risks.append(
            AgentRisk(
                type="operation",
                level="medium",
                description="영업시간, 대표 참여도, 인건비 예산 같은 핵심 조건이 부족해 인원 수를 확정하기 어렵습니다.",
                recommended_action="부족한 조건을 확인한 뒤 최소/권장/확장 구성 중 하나를 기준안으로 선택합니다.",
            )
        )
    for note in profile.get("risk_notes", [])[:2]:
        risks.append(
            AgentRisk(
                type="people",
                level="medium",
                description=str(note),
                recommended_action="시간대별 업무량, 책임자, 대체 인력 기준을 역할별 JD에 반영합니다.",
            )
        )
    return risks


def _format_scenarios(scenarios: dict[str, list[str]]) -> str:
    return "\n".join(
        f"{name}: " + " / ".join(items) for name, items in scenarios.items()
    )


def _format_jd_drafts(jd_drafts: list[str]) -> str:
    return "\n".join(jd_drafts)


def _format_missing_questions(questions: list[str]) -> str:
    if not questions:
        return "현재 입력만으로 1차 조직 구성 시나리오를 만들 수 있습니다."
    return "정확도를 높이려면 " + " / ".join(questions)


def _format_context_list(value: object) -> str:
    if isinstance(value, list) and value:
        return ", ".join(str(item) for item in value)
    if value:
        return str(value)
    return "미입력"
