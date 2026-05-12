from datetime import date

from app.agents.subagents.document_report.input_utils import as_text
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
from app.tools.document_report.common import DocumentReportEvidenceSource
from app.tools.document_report.ir_pitch_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_deck_draft as _build_deck_draft,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_risk_rule_review as _build_risk_rule_review,
    build_rubric_review as _build_rubric_review,
    load_ir_pitch_knowledge as _load_ir_pitch_knowledge,
)
from app.tools.document_report.ir_pitch_tool import get_ir_pitch_profile


def run_ir_pitch_deck(request: AgentRunRequest) -> AgentRunResponse:
    business_type = as_text(request.business_type or request.inputs.get("business_type"))
    business_name = as_text(request.inputs.get("business_name"))
    problem = as_text(request.inputs.get("problem"))
    solution = as_text(request.inputs.get("solution"))
    target_customer = as_text(request.inputs.get("target_customer"))
    traction = as_text(request.inputs.get("traction"))
    investment_ask = as_text(request.inputs.get("investment_ask"))
    use_of_funds = as_text(request.inputs.get("use_of_funds"))
    context = _build_context(
        request=request,
        business_type=business_type,
        business_name=business_name,
        problem=problem,
        solution=solution,
        target_customer=target_customer,
        traction=traction,
        investment_ask=investment_ask,
        use_of_funds=use_of_funds,
    )

    if not (business_name or problem or solution):
        return _needs_ir_inputs(request)

    profile = get_ir_pitch_profile(
        business_name=business_name,
        problem=problem,
        solution=solution,
        target_customer=target_customer,
        traction=traction,
        investment_ask=investment_ask,
        use_of_funds=use_of_funds,
    )
    checklist_gap_review = _build_checklist_gap_review(context)
    rubric_review = _build_rubric_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    deck_draft = _build_deck_draft(context)
    knowledge_summary = _build_knowledge_summary(
        checklist_gap_review, rubric_review, risk_rule_review
    )
    risks = _dedupe_risks(
        [
            AgentRisk(
                type="finance",
                level="medium",
                description=", ".join(profile.risk_notes),
                recommended_action="투자 요청 금액, traction, 재무 가정은 피칭 전 숫자 검산을 거칩니다.",
            )
        ]
        + _build_knowledge_risks(risk_rule_review)
    )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="IR Deck·Pitch 자료 에이전트",
        status="completed",
        summary=f"{business_name or '창업 프로젝트'}의 IR Deck 목차와 피치 스토리라인을 정리했습니다.",
        findings=[
            AgentFinding(
                title="슬라이드 구성",
                detail=", ".join(profile.slide_plan),
                impact="high",
                evidence_ids=["ev_document_registry", "ev_saas_playbook"],
            ),
            AgentFinding(
                title="피치 스토리라인",
                detail=", ".join(profile.story_line),
                impact="high",
                evidence_ids=["ev_team_common_brief"],
            ),
            AgentFinding(
                title="투자자 Q&A 대비 포인트",
                detail=", ".join(profile.risk_notes),
                impact="medium",
                evidence_ids=["ev_team_common_brief"],
            ),
            AgentFinding(
                title="지식팩 기반 IR 준비도",
                detail=knowledge_summary,
                impact=checklist_gap_review["impact"],
                evidence_ids=[
                    "ev_ir_core_storyline_framework",
                    "ev_ir_numeric_claim_guardrail",
                ],
            ),
            AgentFinding(
                title="IR 루브릭 점검",
                detail=rubric_review["detail"],
                impact="high" if rubric_review["score"] < 60 else "medium",
                evidence_ids=["ev_ir_core_storyline_framework"],
            ),
            AgentFinding(
                title="10장 Deck 초안 템플릿",
                detail=deck_draft,
                impact="medium",
                evidence_ids=["ev_ir_investor_qa_readiness"],
            ),
        ],
        risks=risks,
        next_actions=[
            AgentNextAction(
                title="IR 핵심 수치와 traction 근거 정리",
                owner="user",
                due_hint="피칭 전",
                priority="P0",
            ),
            AgentNextAction(
                title="슬라이드별 한 줄 메시지 작성",
                owner="agent",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="투자 요청·사용 계획·마일스톤 연결",
                owner="user",
                due_hint="투자자 미팅 전",
                priority="P0",
            ),
        ],
        evidence=_evidence(profile.evidence_sources) + _knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.74 if checklist_gap_review["missing_required_keys"] else 0.82,
            reason="입력된 사업 정보, IR 지식팩 체크리스트, 루브릭, 위험규칙으로 Deck 구조를 만들었으며 외부 시장자료 조회와 재무 검산은 수행하지 않았습니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="quality_evidence",
            suggested_next_agent="quality_evidence_number_gap_challenge",
            reason="IR 자료의 시장 규모, 매출 전망, 투자금 사용 계획은 검산이 필요합니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context,
                checklist_gap_review,
                rubric_review,
                risk_rule_review,
                deck_draft,
            ),
            "ir_deck_draft": deck_draft,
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
    traction: str,
    investment_ask: str,
    use_of_funds: str,
) -> dict[str, object]:
    inputs = request.inputs
    business_model = as_text(
        inputs.get("business_model") or inputs.get("revenue_model")
    )
    return {
        "business_type": business_type,
        "business_name": business_name,
        "problem": problem,
        "solution": solution,
        "target_customer": target_customer,
        "traction": traction,
        "investment_ask": investment_ask,
        "use_of_funds": use_of_funds,
        "business_model": business_model,
        "market_size": as_text(inputs.get("market_size") or inputs.get("market_evidence")),
        "competition": as_text(
            inputs.get("competition") or inputs.get("competitor_analysis")
        ),
        "gtm_strategy": as_text(inputs.get("gtm_strategy")),
        "team": as_text(inputs.get("team")),
        "milestones": as_text(inputs.get("milestones")),
        "product": as_text(inputs.get("product")),
        "sales_forecast": as_text(inputs.get("sales_forecast")),
        "revenue_projection": as_text(inputs.get("revenue_projection")),
        "cac": as_text(inputs.get("cac")),
        "ltv": as_text(inputs.get("ltv")),
        "mrr": as_text(inputs.get("mrr")),
        "arr": as_text(inputs.get("arr")),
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
    sources = _load_ir_pitch_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=f"ev_{source['doc_id']}",
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/document_report/knowledge/ir_pitch_deck/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _needs_ir_inputs(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="IR Deck·Pitch 자료 에이전트",
        status="needs_more_input",
        summary="IR Deck 구성을 위해 사업명, 고객 문제, 해결방안 중 하나 이상이 필요합니다.",
        findings=[
            AgentFinding(
                title="IR 기본 정보 입력 필요",
                detail="예: 회사명, 고객 문제, 솔루션, traction, 투자 요청 금액, 자금 사용 계획",
                impact="high",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="회사명과 문제·솔루션 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P0",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.35, reason="IR 구성에 필요한 기본 정보가 없습니다."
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
