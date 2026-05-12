import json
from datetime import date
from typing import Any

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
)
from app.services.llm_client import LLMClientError, llm_client
from app.tools.growth_risk.common import GrowthRiskEvidenceSource
from app.tools.growth_risk.kpi_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_kpi_template as _build_kpi_template,
    build_risk_rule_review as _build_risk_rule_review,
    load_kpi_knowledge as _load_kpi_knowledge,
)
from app.tools.growth_risk.kpi_tool import KpiPerformanceProfile, get_kpi_performance_profile


def run_kpi_performance(request: AgentRunRequest) -> AgentRunResponse:
    business_type = as_text(
        request.business_type or request.inputs.get("business_type")
    )
    strategic_goal = as_text(request.inputs.get("strategic_goal"))
    north_star_metric = as_text(request.inputs.get("north_star_metric"))
    target_period = as_text(request.inputs.get("target_period"), "월간")
    has_baseline = as_bool(request.inputs.get("has_baseline_metrics"))
    has_metric_owner = as_bool(request.inputs.get("has_metric_owner"))

    if not (business_type or strategic_goal or north_star_metric):
        return _needs_kpi_inputs(request)

    context = _build_context(
        request=request,
        business_type=business_type,
        strategic_goal=strategic_goal,
        north_star_metric=north_star_metric,
        target_period=target_period,
        has_baseline=has_baseline,
        has_metric_owner=has_metric_owner,
    )
    profile = get_kpi_performance_profile(
        business_type=business_type,
        strategic_goal=strategic_goal,
        north_star_metric=north_star_metric,
        target_period=target_period,
        has_baseline=has_baseline,
        has_metric_owner=has_metric_owner,
    )
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    kpi_template = _build_kpi_template(context)
    knowledge_summary = _build_knowledge_summary(checklist_gap_review, risk_rule_review)
    ai_note = (
        _build_ai_kpi_note(
            context=context,
            profile=profile,
            knowledge_summary=knowledge_summary,
            kpi_template=kpi_template,
        )
        if context["use_llm"]
        else None
    )

    findings = [
        AgentFinding(
            title="북극성 지표",
            detail=profile.north_star_metric,
            impact="high",
            evidence_ids=["ev_growth_registry"],
        ),
        AgentFinding(
            title="KPI 트리",
            detail=", ".join(profile.kpi_tree),
            impact="high",
            evidence_ids=["ev_growth_registry", "ev_saas_playbook"],
        ),
        AgentFinding(
            title="점검 주기",
            detail=profile.review_cycle,
            impact="medium",
            evidence_ids=["ev_team_common_brief"],
        ),
        AgentFinding(
            title="지식팩 기반 KPI 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=[
                "ev_kpi_tree_design_framework",
                "ev_kpi_review_operating_standard",
            ],
        ),
        AgentFinding(
            title="월간 KPI 리뷰 템플릿",
            detail=kpi_template,
            impact="medium",
            evidence_ids=["ev_kpi_metric_quality_guardrail"],
        ),
    ]
    if ai_note:
        findings.append(
            AgentFinding(
                title="AI KPI 실행 메모",
                detail=ai_note,
                impact="medium",
                evidence_ids=["ev_kpi_review_operating_standard"],
            )
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="KPI·성과관리 에이전트",
        status="completed",
        summary=f"{business_type or '창업 프로젝트'}의 성장 목표를 월간 점검 가능한 KPI 트리로 정리했습니다.",
        findings=findings,
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="operation",
                    level="medium",
                    description=", ".join(profile.risk_notes),
                    recommended_action="기준값, 목표값, 담당자, 점검 주기를 한 표에 고정합니다.",
                )
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=[
            AgentNextAction(
                title="현재 기준값과 목표값 입력",
                owner="user",
                due_hint="다음 점검 전",
                priority="P0",
            ),
            AgentNextAction(
                title="월간 KPI 리뷰 템플릿 작성",
                owner="agent",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="지표별 데이터 소스 연결",
                owner="agent",
                due_hint="KPI 확정 후",
                priority="P1",
            ),
        ],
        evidence=_evidence(profile.evidence_sources) + _knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.74 if checklist_gap_review["missing_required_keys"] else 0.84,
            reason="입력된 성장 목표, 내부 플레이북, KPI 지식팩 체크리스트와 위험규칙으로 KPI 구조를 정리했으며 실제 데이터 검산은 아직 수행하지 않았습니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="growth_risk",
            suggested_next_agent="growth_risk_data_dashboard",
            reason="KPI가 정해지면 지표별 데이터 소스와 대시보드 구조를 연결해야 합니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context, checklist_gap_review, risk_rule_review, kpi_template
            ),
            "kpi_review_template": kpi_template,
        },
    )


def _build_context(
    *,
    request: AgentRunRequest,
    business_type: str,
    strategic_goal: str,
    north_star_metric: str,
    target_period: str,
    has_baseline: bool,
    has_metric_owner: bool,
) -> dict[str, Any]:
    inputs = request.inputs
    return {
        "business_type": business_type,
        "strategic_goal": strategic_goal,
        "north_star_metric": north_star_metric,
        "target_period": target_period,
        "baseline_metrics": as_text(inputs.get("baseline_metrics")),
        "target_metrics": as_text(inputs.get("target_metrics")),
        "metric_owner": as_text(inputs.get("metric_owner")),
        "data_sources": as_text_list(inputs.get("data_sources")),
        "review_cadence": as_text(inputs.get("review_cadence")),
        "growth_experiments": as_text_list(inputs.get("growth_experiments")),
        "has_baseline_metrics": has_baseline,
        "has_metric_owner": has_metric_owner,
        "use_llm": as_bool(inputs.get("use_llm")),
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
    sources = _load_kpi_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=f"ev_{source['doc_id']}",
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/growth_risk/knowledge/kpi_performance/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _build_ai_kpi_note(
    *,
    context: dict[str, Any],
    profile: KpiPerformanceProfile,
    knowledge_summary: str,
    kpi_template: str,
) -> str | None:
    system_prompt = (
        "너는 창업지원 AI의 KPI·성과관리 에이전트다. "
        "제공된 KPI 트리, 내부 지식팩, 리뷰 템플릿만 바탕으로 월간 실행 메모를 작성한다. "
        "실제 데이터나 성과 수치를 꾸며내지 않는다."
    )
    user_prompt = (
        "[입력]\n"
        f"{json.dumps(context, ensure_ascii=False)}\n\n"
        "[KPI 트리]\n"
        f"북극성 지표: {profile.north_star_metric}\n"
        + "\n".join(f"- {item}" for item in profile.kpi_tree)
        + "\n\n[지식팩 점검]\n"
        f"{knowledge_summary}\n\n"
        "[리뷰 템플릿]\n"
        f"{kpi_template}\n\n"
        "다음 형식으로 6줄 이내 실행 메모를 작성해라.\n"
        "1. 이번 달 가장 먼저 볼 지표\n"
        "2. 기준값이 없을 때 당장 수집할 데이터\n"
        "3. 목표값을 정할 때 주의할 점\n"
        "4. 담당자에게 맡길 액션\n"
        "5. 다음 실험 후보\n"
        "6. 데이터 대시보드 에이전트로 넘길 정보"
    )
    try:
        return llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        ).content.strip()
    except LLMClientError:
        return None


def _needs_kpi_inputs(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="KPI·성과관리 에이전트",
        status="needs_more_input",
        summary="KPI 설계를 위해 업종, 성장 목표, 북극성 지표 중 하나 이상이 필요합니다.",
        findings=[
            AgentFinding(
                title="성장 목표 입력 필요",
                detail="예: 월 반복매출 증가, 재방문율 개선, 2호점 확장, 유료 전환율 개선",
                impact="high",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="성장 목표와 목표 기간 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P0",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.35, reason="KPI를 설계할 기본 목표가 없습니다."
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
