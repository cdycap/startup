from datetime import date

from app.agents.subagents.document_report.input_utils import as_text, as_text_list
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
from app.tools.document_report.business_plan_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_risk_rule_review as _build_risk_rule_review,
    build_rubric_review as _build_rubric_review,
    build_section_draft as _build_section_draft,
    load_business_plan_knowledge as _load_business_plan_knowledge,
)
from app.tools.document_report.business_plan_tool import get_business_plan_profile
from app.tools.document_report.common import DocumentReportEvidenceSource


def run_business_plan_application(request: AgentRunRequest) -> AgentRunResponse:
    business_type = as_text(
        request.business_type or request.inputs.get("business_type")
    )
    business_name = as_text(request.inputs.get("business_name"))
    problem = as_text(request.inputs.get("problem"))
    solution = as_text(request.inputs.get("solution"))
    target_customer = as_text(request.inputs.get("target_customer"))
    revenue_model = as_text(request.inputs.get("revenue_model"))
    grant_name = as_text(request.inputs.get("grant_name"))
    required_sections = as_text_list(request.inputs.get("required_sections"))
    context = _build_context(
        request=request,
        business_type=business_type,
        business_name=business_name,
        problem=problem,
        solution=solution,
        target_customer=target_customer,
        revenue_model=revenue_model,
        grant_name=grant_name,
    )

    if not (business_name or problem or solution):
        return _needs_business_plan_inputs(request)

    profile = get_business_plan_profile(
        business_type=business_type,
        business_name=business_name,
        problem=problem,
        solution=solution,
        target_customer=target_customer,
        revenue_model=revenue_model,
        grant_name=grant_name,
        required_sections=required_sections,
    )
    checklist_gap_review = _build_checklist_gap_review(context)
    rubric_review = _build_rubric_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    section_draft = _build_section_draft(context)
    knowledge_summary = _build_knowledge_summary(
        checklist_gap_review, rubric_review, risk_rule_review
    )
    risks = _dedupe_risks(
        [
            AgentRisk(
                type="operation",
                level="medium",
                description=", ".join(profile.risk_notes),
                recommended_action="제출 전 시장 근거, 예산, 일정, 성과지표를 품질관리 단계에서 확인합니다.",
            )
        ]
        + _build_knowledge_risks(risk_rule_review)
    )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="사업계획서·지원사업 신청서 에이전트",
        status="completed",
        summary=f"{business_name or business_type or '창업 아이템'}의 사업계획서·지원사업 신청서 초안 구조를 정리했습니다.",
        findings=[
            AgentFinding(
                title="문서 목차",
                detail=", ".join(profile.sections),
                impact="high",
                evidence_ids=["ev_document_registry", "ev_playbook_guide"],
            ),
            AgentFinding(
                title="항목별 답변 초안",
                detail=", ".join(profile.answer_outline),
                impact="high",
                evidence_ids=["ev_team_common_brief", "ev_saas_playbook"],
            ),
            AgentFinding(
                title="보강 필요 항목",
                detail=", ".join(profile.risk_notes),
                impact="medium",
                evidence_ids=["ev_team_common_brief"],
            ),
            AgentFinding(
                title="지식팩 기반 제출 준비도",
                detail=knowledge_summary,
                impact=checklist_gap_review["impact"],
                evidence_ids=[
                    "ev_business_plan_core_rubric",
                    "ev_application_truthfulness_guardrail",
                ],
            ),
            AgentFinding(
                title="루브릭 점검",
                detail=rubric_review["detail"],
                impact="high" if rubric_review["score"] < 60 else "medium",
                evidence_ids=["ev_business_plan_core_rubric"],
            ),
            AgentFinding(
                title="문항별 초안 템플릿",
                detail=section_draft,
                impact="medium",
                evidence_ids=["ev_kstartup_application_forms"],
            ),
        ],
        risks=risks,
        next_actions=[
            AgentNextAction(
                title="사업계획서 항목별 근거 보강",
                owner="user",
                due_hint="제출 전",
                priority="P0",
            ),
            AgentNextAction(
                title="지원사업 신청서 문항별 초안 정리",
                owner="agent",
                due_hint="항목 확정 후",
                priority="P1",
            ),
        ],
        evidence=_evidence(profile.evidence_sources) + _knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.75 if checklist_gap_review["missing_required_keys"] else 0.82,
            reason="입력된 사업 정보, 내부 문서 기준, 지식팩 체크리스트와 루브릭으로 초안 구조를 만들었으며, 외부 공고 조회와 파일 생성은 수행하지 않았습니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="quality_evidence",
            suggested_next_agent="quality_evidence_number_gap_challenge",
            reason="제출 전 숫자, 일정, 예산, 근거 누락을 검산해야 합니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context, checklist_gap_review, rubric_review, risk_rule_review, section_draft
            ),
            "business_plan_section_draft": section_draft,
        },
    )


def _build_context(
    *,
    request: AgentRunRequest,
    business_type: str,
    business_name: str,
    problem: str,
    solution: str,
    target_customer: str,
    revenue_model: str,
    grant_name: str,
) -> dict[str, object]:
    inputs = request.inputs
    return {
        "business_type": business_type,
        "business_name": business_name,
        "problem": problem,
        "solution": solution,
        "target_customer": target_customer,
        "revenue_model": revenue_model,
        "grant_name": grant_name,
        "market_evidence": as_text(inputs.get("market_evidence")),
        "competitor_analysis": as_text(inputs.get("competitor_analysis")),
        "budget_plan": as_text(inputs.get("budget_plan")),
        "milestones": as_text(inputs.get("milestones")),
        "kpi": as_text(inputs.get("kpi")),
        "differentiation": as_text(inputs.get("differentiation")),
        "market_size": as_text(inputs.get("market_size")),
        "sales_forecast": as_text(inputs.get("sales_forecast")),
        "employment_plan": as_text(inputs.get("employment_plan")),
        "funding_amount": as_text(inputs.get("funding_amount")),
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
    sources = _load_business_plan_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=f"ev_{source['doc_id']}",
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/document_report/knowledge/business_plan_application/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _needs_business_plan_inputs(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="사업계획서·지원사업 신청서 에이전트",
        status="needs_more_input",
        summary="사업계획서 초안 생성을 위해 사업명, 고객 문제, 해결방안 중 하나 이상이 필요합니다.",
        findings=[
            AgentFinding(
                title="기본 사업 정보 입력 필요",
                detail="예: 사업명, 고객 문제, 해결방안, 대상 고객, 수익모델, 지원사업명",
                impact="high",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="사업명과 핵심 문제·해결방안 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P0",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.35, reason="문서 초안 생성을 위한 기본 사업 정보가 없습니다."
        ),
        handoff=AgentHandoff(),
    )


def _evidence(sources: tuple[DocumentReportEvidenceSource, ...]) -> list[AgentEvidence]:
    checked_at = date.today().isoformat()
    return [
        AgentEvidence(
            id=source.id,
            source_name=source.source_name,
            source_url=source.source_url,
            checked_at=checked_at,
            note=source.note,
        )
        for source in sources
    ]
