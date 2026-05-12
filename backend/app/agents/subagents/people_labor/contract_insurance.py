from typing import Any

from app.schemas.agent_contract import (
    AgentConfidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
)
from app.services.llm_client import LLMClientError, llm_client
from app.tools.people_labor.labor_contract_tool import (
    ReviewResult,
    build_contract_items as _build_contract_items,
    build_evidence as _build_evidence,
    build_insurance_review as _build_insurance_review,
    build_wage_review as _build_wage_review,
    build_worktime_review as _build_worktime_review,
    fetch_official_source_bundle as _fetch_official_source_bundle,
    load_labor_rules as _load_labor_rules,
)
from app.tools.people_labor.contract_insurance_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_contract_terms_template as _build_contract_terms_template,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_risk_rule_review as _build_risk_rule_review,
)

__all__ = ["_load_labor_rules", "run"]


AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "people_labor_contract_insurance",
    "name": "근로계약·4대보험 에이전트",
    "description": "근로계약, 임금, 최저임금, 주휴수당, 휴게시간, 4대보험을 공식 출처 기반으로 점검한다.",
    "use_when": [
        "사용자가 근로계약서, 시급, 월급, 주휴수당, 휴게시간을 묻는다.",
        "채용 확정 전 계약 조건과 4대보험 적용 가능성을 점검해야 한다.",
        "파트타임, 정규직, 계약직의 임금·근무시간 조건을 확인해야 한다.",
    ],
    "routing_keywords": [
        "근로계약",
        "계약서",
        "계약",
        "시급",
        "월급",
        "임금",
        "최저임금",
        "주휴",
        "휴게",
        "4대보험",
        "보험",
        "근무시간",
    ],
    "input_schema": {
        "employment_type": "근무 형태",
        "weekly_hours": "주 소정근로시간",
        "daily_hours": "1일 근로시간",
        "hourly_wage": "시급",
        "monthly_wage": "월급",
        "break_minutes": "휴게시간",
        "contract_period": "계약기간",
        "business_employee_count": "사업장 근로자 수",
        "use_llm": "공식 출처 fetch와 LLM 검토 메모 사용 여부",
    },
    "outputs": [
        "근로계약서 필수 확인 항목",
        "임금·최저임금·주휴수당 점검",
        "근로시간·휴게시간 점검",
        "4대보험 사전 분류",
        "전문가 확인 질문",
    ],
    "handoff": ["people_labor_hr_compliance_classification"],
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    missing_questions = _build_missing_questions(context)
    contract_items = _build_contract_items(context)
    wage_review = _build_wage_review(context)
    worktime_review = _build_worktime_review(context)
    insurance_review = _build_insurance_review(context)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(
        context, checklist_gap_review["missing_required_keys"]
    )
    knowledge_summary = _build_knowledge_summary(
        checklist_gap_review, risk_rule_review
    )
    contract_terms_template = _build_contract_terms_template(context)
    ai_review = _build_ai_source_review(
        request=request,
        context=context,
        contract_items=contract_items,
        wage_review=wage_review,
        worktime_review=worktime_review,
        insurance_review=insurance_review,
    )
    risks = _build_risks(context, missing_questions, wage_review, worktime_review)
    risks = _dedupe_risks(risks + _build_knowledge_risks(risk_rule_review))
    findings = [
        AgentFinding(
            title="근로계약서 필수 확인 항목",
            detail=contract_items,
            impact="high",
            evidence_ids=["ev_moel_labor_contract"],
        ),
        AgentFinding(
            title="임금·최저임금·주휴수당 점검",
            detail=wage_review["detail"],
            impact=wage_review["impact"],
            evidence_ids=["ev_minimum_wage_2026", "ev_moel_labor_contract"],
        ),
        AgentFinding(
            title="근로시간·휴게시간 점검",
            detail=worktime_review["detail"],
            impact=worktime_review["impact"],
            evidence_ids=["ev_moel_labor_contract"],
        ),
        AgentFinding(
            title="4대보험 사전 분류",
            detail=insurance_review,
            impact="high",
            evidence_ids=["ev_4insure", "ev_easylaw_social_insurance"],
        ),
        AgentFinding(
            title="지식팩 기반 계약 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=[
                "ev_moel_labor_contract",
                "ev_minimum_wage_2026",
                "ev_4insure",
            ],
        ),
        AgentFinding(
            title="근로조건표 템플릿",
            detail=contract_terms_template,
            impact="medium",
            evidence_ids=["ev_moel_labor_contract"],
        ),
    ]
    if ai_review:
        findings.append(
            AgentFinding(
                title="AI 공식 출처 검토 메모",
                detail=ai_review,
                impact="high",
                evidence_ids=[
                    "ev_moel_labor_contract",
                    "ev_minimum_wage_2026",
                    "ev_easylaw_social_insurance",
                    "ev_4insure",
                ],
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
        agent="근로계약·4대보험 에이전트",
        status="needs_expert_review",
        summary=(
            f"{context['employment_type']} 조건의 근로계약, 임금, 근로시간, "
            "주휴수당, 4대보험 검토 항목을 정리했습니다."
        ),
        findings=findings,
        risks=risks,
        next_actions=[
            AgentNextAction(
                title="근로계약 조건표 작성",
                owner="user",
                due_hint="채용 확정 전",
                priority="P0",
            ),
            AgentNextAction(
                title="임금·주휴수당·휴게시간 산정 검토",
                owner="expert",
                due_hint="계약서 작성 전",
                priority="P0",
            ),
            AgentNextAction(
                title="4대보험 적용 여부 공단 또는 노무 전문가 확인",
                owner="expert",
                due_hint="입사 처리 전",
                priority="P0",
            ),
            AgentNextAction(
                title="근로자성 리스크 점검으로 이동",
                owner="agent",
                due_hint="계약 형태가 프리랜서/외주인 경우",
                priority="P1",
            ),
        ],
        evidence=_build_evidence(),
        confidence=AgentConfidence(
            score=0.68 if missing_questions else 0.76,
            reason=(
                "지식팩 체크리스트 기준으로 핵심 계약 조건 일부가 비어 있어 사전 점검 결과와 추가 질문을 함께 반환했습니다."
                if missing_questions and not ai_review
                else "공식 출처 발췌, 지식팩 위험 규칙, LLM 검토 메모를 함께 반영했지만, 노무 최종 판단은 전문가 확인이 필요합니다."
                if ai_review
                else "근무시간과 임금 정보가 있어 지식팩 체크리스트와 주요 노무 리스크를 구체적으로 점검했습니다. 단, 최종 판단은 최신 기준과 전문가 확인이 필요합니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="people_labor",
            suggested_next_agent="people_labor_hr_compliance_classification",
            reason="계약 유형이 정리되면 프리랜서/근로자성, 지휘감독, 대체 가능성 리스크를 이어서 점검합니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context, checklist_gap_review, risk_rule_review
            ),
            "contract_terms_template": contract_terms_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    weekly_hours = _to_float(inputs.get("weekly_hours"))
    daily_hours = _to_float(inputs.get("daily_hours"))
    weekly_days = _to_float(inputs.get("weekly_days"))
    hourly_wage = _to_int(inputs.get("hourly_wage"))
    monthly_wage = _to_int(inputs.get("monthly_wage") or inputs.get("monthly_salary"))
    employee_count = _to_int(inputs.get("business_employee_count"))
    expected_months = _to_float(
        inputs.get("expected_months") or inputs.get("contract_months")
    )
    break_minutes = _to_int(inputs.get("break_minutes"))

    return {
        "business_type": request.business_type
        or inputs.get("business_type")
        or "업종 미정",
        "employment_type": _text(inputs.get("employment_type"), "근무 형태 미정"),
        "weekly_hours": weekly_hours,
        "daily_hours": daily_hours,
        "weekly_days": weekly_days,
        "hourly_wage": hourly_wage,
        "monthly_wage": monthly_wage,
        "employee_count": employee_count,
        "expected_months": expected_months,
        "break_minutes": break_minutes,
        "contract_period": _text(inputs.get("contract_period"), "계약기간 미정"),
        "work_schedule": _text(inputs.get("work_schedule"), "근무일/근무시간 미정"),
        "work_location": _text(inputs.get("work_location"), "근무장소 미정"),
        "job_description": _text(inputs.get("job_description"), "업무내용 미정"),
        "probation_period": _text(inputs.get("probation_period"), "수습기간 미정"),
        "wage_includes_weekly_holiday": inputs.get("wage_includes_weekly_holiday"),
        "paid_holiday_rule": _text(inputs.get("paid_holiday_rule"), "주휴일 기준 미정"),
        "insurance_status": _text(
            inputs.get("insurance_status"), "보험 처리 상태 미정"
        ),
        "worker_age": _to_int(inputs.get("worker_age")),
        "is_day_worker": bool(inputs.get("is_day_worker", False)),
    }


def _build_missing_questions(context: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    if context["employment_type"] == "근무 형태 미정":
        questions.append(
            "근무 형태는 정규직, 계약직, 파트타임, 프리랜서 중 무엇인가요?"
        )
    if context["weekly_hours"] is None:
        questions.append("주 소정근로시간은 몇 시간인가요?")
    if context["daily_hours"] is None:
        questions.append("1일 근로시간은 몇 시간인가요?")
    if context["hourly_wage"] is None and context["monthly_wage"] is None:
        questions.append("시급 또는 월급은 얼마로 정했나요?")
    if context["work_schedule"] == "근무일/근무시간 미정":
        questions.append("근무 요일과 시작·종료 시간은 어떻게 되나요?")
    if context["contract_period"] == "계약기간 미정":
        questions.append("계약기간 또는 근로개시일은 어떻게 정했나요?")
    if context["break_minutes"] is None and (
        context["daily_hours"] is None or context["daily_hours"] >= 4
    ):
        questions.append("휴게시간은 몇 분으로 둘 예정인가요?")
    if context["insurance_status"] == "보험 처리 상태 미정":
        questions.append("4대보험 신고를 이미 했거나 예정한 방식이 있나요?")
    return questions[:7]


def _build_ai_source_review(
    request: AgentRunRequest,
    context: dict[str, Any],
    contract_items: str,
    wage_review: ReviewResult,
    worktime_review: ReviewResult,
    insurance_review: str,
) -> str | None:
    if not request.inputs.get("use_llm"):
        return None

    source_bundle = _fetch_official_source_bundle()
    system_prompt = (
        "너는 한국 창업자를 돕는 노무 검토 보조 AI다. "
        "반드시 제공된 공식 출처 발췌와 사용자 입력만 근거로 검토한다. "
        "출처에 없는 내용을 확정적으로 말하지 말고 '확인 필요'라고 표시한다. "
        "법률 자문처럼 단정하지 말고 노무사/공단 확인이 필요한 항목을 분리한다. "
        "한국어로 간결하게 작성한다."
    )
    user_prompt = (
        "[사용자 계약 조건]\n"
        f"- 업종: {context['business_type']}\n"
        f"- 근무 형태: {context['employment_type']}\n"
        f"- 주 소정근로시간: {context['weekly_hours']}\n"
        f"- 1일 근로시간: {context['daily_hours']}\n"
        f"- 시급: {context['hourly_wage']}\n"
        f"- 월급: {context['monthly_wage']}\n"
        f"- 휴게시간: {context['break_minutes']}분\n"
        f"- 근무일/시간: {context['work_schedule']}\n"
        f"- 계약기간: {context['contract_period']}\n\n"
        "[규칙 기반 1차 점검]\n"
        f"{contract_items}\n"
        f"{wage_review['detail']}\n"
        f"{worktime_review['detail']}\n"
        f"{insurance_review}\n\n"
        "[공식 출처 발췌]\n"
        f"{source_bundle}\n\n"
        "위 자료만 바탕으로 다음 형식으로 5줄 이내 검토 메모를 작성해줘.\n"
        "1. 최신 기준 확인 결과\n"
        "2. 이 계약 조건에서 가장 큰 리스크\n"
        "3. 계약서에 반드시 명시할 항목\n"
        "4. 4대보험/주휴수당/휴게시간 확인 포인트\n"
        "5. 전문가 또는 공단 확인이 필요한 질문"
    )
    try:
        result = llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
    except LLMClientError as exc:
        return f"LLM 공식 출처 검토는 실패했습니다. 규칙 기반 점검으로 진행합니다. 실패 원인: {exc}"
    return result.content.strip()


def _build_risks(
    context: dict[str, Any],
    missing_questions: list[str],
    wage_review: ReviewResult,
    worktime_review: ReviewResult,
) -> list[AgentRisk]:
    risks = [
        AgentRisk(
            type="legal",
            level="high",
            description="근로계약서에 임금, 근로시간, 휴게시간, 휴일, 업무내용, 근무장소가 빠지면 서면명시·교부 의무 위반 및 분쟁 리스크가 있습니다.",
            recommended_action="계약서 작성 전 조건표를 만들고 근로자에게 교부할 표준근로계약서 초안을 준비합니다.",
        ),
        AgentRisk(
            type="people",
            level="high",
            description="4대보험 적용 여부를 추정만으로 처리하면 미가입, 지연 신고, 보험료 추징 리스크가 생길 수 있습니다.",
            recommended_action="입사 처리 전 4대사회보험 정보연계센터 또는 노무 전문가에게 해당 조건을 확인합니다.",
        ),
    ]

    if wage_review["impact"] == "high":
        risks.append(
            AgentRisk(
                type="legal",
                level="high",
                description="임금 정보가 없거나 최저임금·주휴수당 기준에 걸릴 가능성이 있습니다.",
                recommended_action="시급, 월급, 주휴수당 포함 여부, 고정수당을 나눠 최저임금 기준과 비교합니다.",
            )
        )

    if worktime_review["impact"] == "high":
        risks.append(
            AgentRisk(
                type="legal",
                level="high",
                description="근로시간 또는 휴게시간 조건이 불명확하거나 기준에 부족할 수 있습니다.",
                recommended_action="1일/1주 소정근로시간, 휴게시간, 연장근로 가능성을 계약서에 명확히 적습니다.",
            )
        )

    if context["employment_type"].lower() in {
        "freelancer",
        "프리랜서",
        "contractor",
        "외주",
    }:
        risks.append(
            AgentRisk(
                type="people",
                level="high",
                description="프리랜서/외주로 계약하더라도 실제로 지휘감독, 고정근무, 회사 장비 사용이 있으면 근로자성 리스크가 생길 수 있습니다.",
                recommended_action="근로자성 분류 에이전트로 실제 업무 방식과 계약 형태의 불일치를 점검합니다.",
            )
        )

    if missing_questions:
        risks.append(
            AgentRisk(
                type="operation",
                level="medium",
                description="핵심 계약 정보가 비어 있어 공고, 계약서, 급여 처리 기준이 서로 달라질 수 있습니다.",
                recommended_action="추가 질문에 답한 뒤 계약 조건표를 확정하고 채용 공고와 계약서 문구를 맞춥니다.",
            )
        )

    return risks


def _build_knowledge_risks(risk_rule_review: list[dict[str, str]]) -> list[AgentRisk]:
    risks: list[AgentRisk] = []
    for rule in risk_rule_review:
        risk_type = "legal" if rule["level"] == "high" else "operation"
        risks.append(
            AgentRisk(
                type=risk_type,  # type: ignore[arg-type]
                level=rule["level"],  # type: ignore[arg-type]
                description=rule["message"],
                recommended_action=rule["recommended_action"],
            )
        )
    return risks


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


def _format_missing_questions(questions: list[str]) -> str:
    if not questions:
        return "현재 입력만으로 1차 계약·보험 점검이 가능합니다. 단, 최종 적용 여부는 전문가 확인이 필요합니다."
    return "정확도를 높이려면 " + " / ".join(questions)


def _to_float(value: object) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(str(value))
    except (TypeError, ValueError):
        return None


def _to_int(value: object) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return None


def _text(value: object, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default
