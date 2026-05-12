import json
from datetime import date

from app.agents.subagents.growth_risk.input_utils import as_bool, as_text, as_text_list
from app.schemas.agent_contract import (
    AgentConfidence,
    AgentEvidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
    ImpactLevel,
)
from app.services.llm_client import LLMClientError, llm_client
from app.tools.growth_risk.common import GrowthRiskEvidenceSource
from app.tools.growth_risk.dashboard_tool import DataDashboardProfile, get_data_dashboard_profile
from app.tools.growth_risk.data_dashboard_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_dashboard_template as _build_dashboard_template,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_readiness_rubric as _build_readiness_rubric,
    build_risk_rule_review as _build_risk_rule_review,
    load_data_dashboard_knowledge as _load_data_dashboard_knowledge,
)


def run_data_dashboard(request: AgentRunRequest) -> AgentRunResponse:
    business_type = as_text(
        request.business_type or request.inputs.get("business_type")
    )
    data_sources = as_text_list(request.inputs.get("data_sources"))
    tracking_tool = as_text(request.inputs.get("tracking_tool"))
    dashboard_owner = as_text(request.inputs.get("dashboard_owner"))
    has_customer_events = as_bool(request.inputs.get("has_customer_events"))
    has_revenue_data = as_bool(request.inputs.get("has_revenue_data"))

    if not (business_type or data_sources or tracking_tool):
        return _needs_dashboard_inputs(request)

    context = _build_context(
        request=request,
        business_type=business_type,
        data_sources=data_sources,
        tracking_tool=tracking_tool,
        dashboard_owner=dashboard_owner,
        has_customer_events=has_customer_events,
        has_revenue_data=has_revenue_data,
    )
    profile = get_data_dashboard_profile(
        business_type=business_type,
        data_sources=data_sources,
        tracking_tool=tracking_tool,
        dashboard_owner=dashboard_owner,
        has_customer_events=has_customer_events,
        has_revenue_data=has_revenue_data,
    )
    risk_level: ImpactLevel = "high" if len(profile.risk_notes) >= 3 else "medium"
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    readiness_rubric = _build_readiness_rubric(context)
    dashboard_template = _build_dashboard_template(context)
    knowledge_summary = _build_knowledge_summary(
        checklist_gap_review, risk_rule_review, readiness_rubric
    )
    ai_note = (
        _build_ai_dashboard_note(
            context=context,
            profile=profile,
            knowledge_summary=knowledge_summary,
            dashboard_template=dashboard_template,
        )
        if context["use_llm"]
        else None
    )

    findings = [
        AgentFinding(
            title="대시보드 섹션",
            detail=", ".join(profile.dashboard_sections),
            impact="high",
            evidence_ids=["ev_growth_registry", "ev_saas_playbook"],
        ),
        AgentFinding(
            title="이벤트 수집 계획",
            detail=", ".join(profile.event_plan),
            impact="high",
            evidence_ids=["ev_team_common_brief"],
        ),
        AgentFinding(
            title="데이터 운영 리스크",
            detail=", ".join(profile.risk_notes),
            impact=risk_level,
            evidence_ids=["ev_team_common_brief"],
        ),
        AgentFinding(
            title="지식팩 기반 대시보드 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=_knowledge_evidence_ids(),
        ),
        AgentFinding(
            title="지표 원천 데이터 맵·리뷰 템플릿",
            detail=dashboard_template,
            impact="medium",
            evidence_ids=_knowledge_evidence_ids(),
        ),
    ]
    if ai_note:
        findings.append(
            AgentFinding(
                title="AI 데이터 대시보드 실행 메모",
                detail=ai_note,
                impact="medium",
                evidence_ids=["data_source_mapping_standard"],
            )
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="데이터스택·대시보드 에이전트",
        status="completed",
        summary=f"{business_type or '창업 프로젝트'}의 성장 대시보드를 매출, 고객, 마케팅, 운영 영역으로 나눴습니다.",
        findings=findings,
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="data",
                    level=risk_level,
                    description=", ".join(profile.risk_notes),
                    recommended_action="지표별 데이터 소스, 갱신 주기, 담당자를 먼저 지정합니다.",
                )
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=[
            AgentNextAction(
                title="지표별 원천 데이터 표 작성",
                owner="user",
                due_hint="이번 주",
                priority="P0",
            ),
            AgentNextAction(
                title="대시보드 초안 구조화",
                owner="agent",
                due_hint="데이터 소스 확인 후",
                priority="P1",
            ),
        ],
        evidence=_evidence(profile.evidence_sources) + _knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.74 if checklist_gap_review["missing_required_keys"] else 0.84,
            reason="입력된 데이터 소스, 내부 플레이북, 대시보드 지식팩 체크리스트와 위험규칙으로 구조를 정리했으며, 실제 데이터 조회는 수행하지 않았습니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="operations_it",
            suggested_next_agent="operations_it_pos_kiosk_cs",
            reason="대시보드 입력 데이터가 POS, 예약, 주문, CS 도구와 연결될 수 있습니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context,
                checklist_gap_review,
                risk_rule_review,
                readiness_rubric,
                dashboard_template,
            ),
            "data_dashboard_template": dashboard_template,
        },
    )


def _build_context(
    *,
    request: AgentRunRequest,
    business_type: str,
    data_sources: list[str],
    tracking_tool: str,
    dashboard_owner: str,
    has_customer_events: bool,
    has_revenue_data: bool,
) -> dict[str, object]:
    inputs = request.inputs
    return {
        "business_type": business_type,
        "data_sources": data_sources,
        "tracking_tool": tracking_tool,
        "dashboard_owner": dashboard_owner,
        "has_customer_events": has_customer_events,
        "has_revenue_data": has_revenue_data,
        "refresh_cadence": as_text(inputs.get("refresh_cadence")),
        "dashboard_tool": as_text(inputs.get("dashboard_tool")),
        "alert_rules": as_text_list(inputs.get("alert_rules")),
        "review_cadence": as_text(inputs.get("review_cadence")),
        "metric_definitions": as_text_list(inputs.get("metric_definitions")),
        "use_llm": as_bool(inputs.get("use_llm")),
    }


def _build_knowledge_risks(risk_rule_review: list[dict[str, str]]) -> list[AgentRisk]:
    return [
        AgentRisk(
            type="data",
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
    sources = _load_data_dashboard_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=str(source["doc_id"]),
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/growth_risk/knowledge/data_dashboard/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _knowledge_evidence_ids() -> list[str]:
    return [
        str(source["doc_id"])
        for source in _load_data_dashboard_knowledge()["sources"]["sources"]
    ]


def _build_ai_dashboard_note(
    *,
    context: dict[str, object],
    profile: DataDashboardProfile,
    knowledge_summary: str,
    dashboard_template: str,
) -> str | None:
    system_prompt = (
        "너는 창업지원 AI의 데이터스택·대시보드 에이전트다. "
        "제공된 대시보드 구조, 내부 지식팩, 템플릿만 바탕으로 데이터 운영 메모를 작성한다. "
        "실제 데이터나 성과 수치를 꾸며내지 않는다."
    )
    user_prompt = (
        "[입력]\n"
        f"{json.dumps(context, ensure_ascii=False)}\n\n"
        "[대시보드 섹션]\n"
        + "\n".join(f"- {item}" for item in profile.dashboard_sections)
        + "\n\n[이벤트 계획]\n"
        + "\n".join(f"- {item}" for item in profile.event_plan)
        + "\n\n[지식팩 점검]\n"
        f"{knowledge_summary}\n\n"
        "[템플릿]\n"
        f"{dashboard_template}\n\n"
        "다음 형식으로 6줄 이내 실행 메모를 작성해라.\n"
        "1. 가장 먼저 연결할 데이터 소스\n"
        "2. 첫 대시보드 섹션\n"
        "3. 반드시 정의할 이벤트\n"
        "4. 주간 리뷰에서 볼 이상신호\n"
        "5. 담당자에게 맡길 액션\n"
        "6. operations_it 또는 KPI 에이전트로 넘길 정보"
    )
    try:
        return llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        ).content.strip()
    except LLMClientError:
        return None


def _needs_dashboard_inputs(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="데이터스택·대시보드 에이전트",
        status="needs_more_input",
        summary="대시보드 설계를 위해 업종, 데이터 소스, 사용 중인 추적 도구 중 하나 이상이 필요합니다.",
        findings=[
            AgentFinding(
                title="데이터 입력 필요",
                detail="예: POS, 결제, GA4, CRM, 광고 계정, 제품 이벤트, CS 도구",
                impact="high",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="현재 수집 중인 데이터 소스 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P0",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.35, reason="대시보드 구조화에 필요한 데이터 단서가 없습니다."
        ),
        handoff=AgentHandoff(),
    )


def _evidence(sources: tuple[GrowthRiskEvidenceSource, ...]) -> list[AgentEvidence]:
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
