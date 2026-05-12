import json
from datetime import date

from app.agents.subagents.growth_risk.input_utils import as_bool, as_float, as_text
from app.schemas.agent_contract import (
    AgentConfidence,
    AgentEvidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
    AgentStatus,
)
from app.services.llm_client import LLMClientError, llm_client
from app.tools.growth_risk.common import GrowthRiskEvidenceSource
from app.tools.growth_risk.scale_crisis_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_readiness_rubric as _build_readiness_rubric,
    build_risk_rule_review as _build_risk_rule_review,
    build_scale_crisis_template as _build_scale_crisis_template,
    load_scale_crisis_knowledge as _load_scale_crisis_knowledge,
)
from app.tools.growth_risk.scale_crisis_tool import ScaleCrisisProfile, get_scale_crisis_profile


def run_scale_crisis(request: AgentRunRequest) -> AgentRunResponse:
    growth_objective = as_text(request.inputs.get("growth_objective"))
    expansion_target = as_text(request.inputs.get("expansion_target"))
    crisis_signal = as_text(request.inputs.get("crisis_signal"))
    cash_runway_months = as_float(request.inputs.get("cash_runway_months"))
    revenue_drop_percent = as_float(request.inputs.get("revenue_drop_percent"))
    churn_rate_percent = as_float(request.inputs.get("churn_rate_percent"))
    has_process_owner = as_bool(request.inputs.get("has_process_owner"))
    has_unit_economics = as_bool(request.inputs.get("has_unit_economics"))

    if not (growth_objective or expansion_target or crisis_signal):
        return _needs_scale_inputs(request)

    context = _build_context(
        request=request,
        growth_objective=growth_objective,
        expansion_target=expansion_target,
        crisis_signal=crisis_signal,
        cash_runway_months=cash_runway_months,
        revenue_drop_percent=revenue_drop_percent,
        churn_rate_percent=churn_rate_percent,
        has_process_owner=has_process_owner,
        has_unit_economics=has_unit_economics,
    )
    profile = get_scale_crisis_profile(
        growth_objective=growth_objective,
        expansion_target=expansion_target,
        crisis_signal=crisis_signal,
        cash_runway_months=cash_runway_months,
        revenue_drop_percent=revenue_drop_percent,
        churn_rate_percent=churn_rate_percent,
        has_process_owner=has_process_owner,
        has_unit_economics=has_unit_economics,
    )
    status: AgentStatus = (
        "needs_expert_review" if profile.needs_expert_review else "completed"
    )
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    readiness_rubric = _build_readiness_rubric(context)
    scale_crisis_template = _build_scale_crisis_template(context)
    knowledge_summary = _build_knowledge_summary(
        checklist_gap_review, risk_rule_review, readiness_rubric
    )
    ai_note = (
        _build_ai_scale_crisis_note(
            context=context,
            profile=profile,
            knowledge_summary=knowledge_summary,
            scale_crisis_template=scale_crisis_template,
        )
        if context["use_llm"]
        else None
    )

    findings = [
        AgentFinding(
            title="확장 로드맵",
            detail=", ".join(profile.roadmap),
            impact="high",
            evidence_ids=["ev_growth_registry", "ev_saas_playbook"],
        ),
        AgentFinding(
            title="위기 신호",
            detail=", ".join(profile.crisis_signals),
            impact="high" if profile.needs_expert_review else "medium",
            evidence_ids=["ev_team_common_brief"],
        ),
        AgentFinding(
            title="우선 대응 기준",
            detail=", ".join(profile.risk_notes),
            impact="high" if profile.needs_expert_review else "medium",
            evidence_ids=_risk_evidence_ids(profile.needs_expert_review),
        ),
        AgentFinding(
            title="지식팩 기반 확장·위기 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=_knowledge_evidence_ids(),
        ),
        AgentFinding(
            title="확장 파일럿·위기 대응 템플릿",
            detail=scale_crisis_template,
            impact="medium",
            evidence_ids=_knowledge_evidence_ids(),
        ),
    ]
    if ai_note:
        findings.append(
            AgentFinding(
                title="AI 확장·위기관리 실행 메모",
                detail=ai_note,
                impact="medium",
                evidence_ids=["scale_readiness_framework"],
            )
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="성장확장·위기관리 에이전트",
        status=status,
        summary=_summary(
            growth_objective, expansion_target, profile.needs_expert_review
        ),
        findings=findings,
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="finance" if profile.needs_expert_review else "operation",
                    level="high" if profile.needs_expert_review else "medium",
                    description=", ".join(profile.risk_notes),
                    recommended_action=(
                        "확장 집행 전 현금흐름, 단위경제성, 중단 기준을 전문가와 재검토합니다."
                        if profile.needs_expert_review
                        else "확장 파일럿의 성공 기준과 중단 기준을 문서화합니다."
                    ),
                )
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=_next_actions(profile.needs_expert_review),
        evidence=_evidence(profile.evidence_sources) + _knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.68 if profile.needs_expert_review else 0.82,
            reason=(
                "입력된 확장 목표, 위기 신호, 내부 플레이북, 확장·위기 지식팩 체크리스트와 위험규칙으로 우선순위를 정리했으며 실제 재무 계산과 시장 조회는 수행하지 않았습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="finance_tax",
            suggested_next_agent="finance_tax_cashflow_runway",
            reason="확장 또는 위기 대응 판단에는 현금흐름과 런웨이 검산이 필요합니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context,
                checklist_gap_review,
                risk_rule_review,
                readiness_rubric,
                scale_crisis_template,
            ),
            "scale_crisis_template": scale_crisis_template,
        },
    )


def _build_context(
    *,
    request: AgentRunRequest,
    growth_objective: str,
    expansion_target: str,
    crisis_signal: str,
    cash_runway_months: float | None,
    revenue_drop_percent: float | None,
    churn_rate_percent: float | None,
    has_process_owner: bool,
    has_unit_economics: bool,
) -> dict[str, object]:
    inputs = request.inputs
    return {
        "growth_objective": growth_objective,
        "expansion_target": expansion_target,
        "crisis_signal": crisis_signal,
        "cash_runway_months": cash_runway_months,
        "revenue_drop_percent": revenue_drop_percent,
        "churn_rate_percent": churn_rate_percent,
        "has_process_owner": has_process_owner,
        "has_unit_economics": has_unit_economics,
        "success_criteria": as_text(inputs.get("success_criteria")),
        "stop_loss_rule": as_text(inputs.get("stop_loss_rule")),
        "bottlenecks": as_text(inputs.get("bottlenecks")),
        "stabilization_actions": as_text(inputs.get("stabilization_actions")),
        "review_cadence": as_text(inputs.get("review_cadence")),
        "use_llm": as_bool(inputs.get("use_llm")),
    }


def _build_knowledge_risks(risk_rule_review: list[dict[str, str]]) -> list[AgentRisk]:
    risks: list[AgentRisk] = []
    for rule in risk_rule_review:
        risks.append(
            AgentRisk(
                type=_risk_type_for_rule(rule["id"]),
                level=rule["level"],  # type: ignore[arg-type]
                description=rule["message"],
                recommended_action=rule["recommended_action"],
            )
        )
    return risks


def _risk_type_for_rule(rule_id: str) -> str:
    if "cash" in rule_id or "revenue" in rule_id or "unit_economics" in rule_id:
        return "finance"
    if "churn" in rule_id:
        return "market"
    return "operation"


def _dedupe_risks(risks: list[AgentRisk]) -> list[AgentRisk]:
    seen: set[str] = set()
    deduped: list[AgentRisk] = []
    for risk in risks:
        key = f"{risk.type}:{risk.level}:{risk.description}"
        if key in seen:
            continue
        seen.add(key)
        deduped.append(risk)
    return deduped


def _knowledge_evidence() -> list[AgentEvidence]:
    checked_at = date.today().isoformat()
    sources = _load_scale_crisis_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=str(source["doc_id"]),
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/growth_risk/knowledge/scale_crisis/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _knowledge_evidence_ids() -> list[str]:
    return [
        str(source["doc_id"])
        for source in _load_scale_crisis_knowledge()["sources"]["sources"]
    ]


def _build_ai_scale_crisis_note(
    *,
    context: dict[str, object],
    profile: ScaleCrisisProfile,
    knowledge_summary: str,
    scale_crisis_template: str,
) -> str | None:
    system_prompt = (
        "너는 창업지원 AI의 성장확장·위기관리 에이전트다. "
        "제공된 확장 로드맵, 위기 신호, 내부 지식팩, 템플릿만 바탕으로 실행 메모를 작성한다. "
        "실제 재무 수치나 시장 데이터를 꾸며내지 않고, 고위험 신호는 전문가 검토로 넘긴다."
    )
    user_prompt = (
        "[입력]\n"
        f"{json.dumps(context, ensure_ascii=False)}\n\n"
        "[확장 로드맵]\n"
        + "\n".join(f"- {item}" for item in profile.roadmap)
        + "\n\n[위기 신호]\n"
        + "\n".join(f"- {item}" for item in profile.crisis_signals)
        + "\n\n[지식팩 점검]\n"
        f"{knowledge_summary}\n\n"
        "[템플릿]\n"
        f"{scale_crisis_template}\n\n"
        "다음 형식으로 6줄 이내 실행 메모를 작성해라.\n"
        "1. 지금 확장/안정화 중 우선할 방향\n"
        "2. 확장 파일럿에서 가장 먼저 검증할 기준\n"
        "3. 즉시 볼 위기 신호\n"
        "4. 중단 또는 철수 기준\n"
        "5. 담당자에게 맡길 액션\n"
        "6. finance_tax 또는 KPI 에이전트로 넘길 정보"
    )
    try:
        return llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        ).content.strip()
    except LLMClientError:
        return None


def _summary(
    growth_objective: str, expansion_target: str, needs_expert_review: bool
) -> str:
    target = expansion_target or growth_objective or "성장 계획"
    suffix = (
        " 고위험 신호가 있어 확장보다 안정화와 전문가 검토를 우선합니다."
        if needs_expert_review
        else " 확장 파일럿 기준과 중단 기준을 함께 정리했습니다."
    )
    return f"{target}에 대한 성장확장·위기관리 로드맵을 정리했습니다.{suffix}"


def _risk_evidence_ids(needs_expert_review: bool) -> list[str]:
    ids = ["ev_team_common_brief"]
    if needs_expert_review:
        ids.append("ev_growth_expert_review")
    return ids


def _next_actions(needs_expert_review: bool) -> list[AgentNextAction]:
    actions = [
        AgentNextAction(
            title="확장 파일럿 성공 기준과 중단 기준 작성",
            owner="user",
            due_hint="집행 전",
            priority="P0",
        ),
        AgentNextAction(
            title="위기 신호 모니터링 표 작성",
            owner="agent",
            due_hint="이번 주",
            priority="P1",
        ),
    ]
    if needs_expert_review:
        actions.append(
            AgentNextAction(
                title="현금흐름과 단위경제성 전문가 검토",
                owner="expert",
                due_hint="확장 집행 전",
                priority="P0",
            )
        )
    return actions


def _needs_scale_inputs(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="성장확장·위기관리 에이전트",
        status="needs_more_input",
        summary="확장 또는 위기관리 판단을 위해 성장 목표, 확장 대상, 위기 신호 중 하나 이상이 필요합니다.",
        findings=[
            AgentFinding(
                title="확장 판단 입력 필요",
                detail="예: 2호점 확장, 글로벌 진출, 자동화, 피벗, 매출 하락, 이탈 증가",
                impact="high",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="성장 목표 또는 위기 신호 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P0",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.35, reason="확장 또는 위기 판단에 필요한 입력이 없습니다."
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
