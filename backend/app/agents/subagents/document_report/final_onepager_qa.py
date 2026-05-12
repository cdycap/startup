import json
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
    AgentStatus,
)
from app.services.llm_client import LLMClientError, llm_client
from app.tools.document_report.common import DocumentReportEvidenceSource
from app.tools.document_report.final_report_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_final_report_template as _build_final_report_template,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_risk_rule_review as _build_risk_rule_review,
    build_rubric_review as _build_rubric_review,
    load_final_report_knowledge as _load_final_report_knowledge,
)
from app.tools.document_report.final_report_tool import FinalReportProfile, get_final_report_profile


def run_final_onepager_qa(request: AgentRunRequest) -> AgentRunResponse:
    session_summary = as_text(request.inputs.get("session_summary"))
    key_findings = as_text_list(request.inputs.get("key_findings"))
    next_actions = as_text_list(request.inputs.get("next_actions"))
    unresolved_risks = as_text_list(request.inputs.get("unresolved_risks"))
    high_risk_domains = as_text_list(request.inputs.get("high_risk_domains"))

    if not (session_summary or key_findings or next_actions):
        return _needs_final_report_inputs(request)

    context = _build_context(
        request=request,
        session_summary=session_summary,
        key_findings=key_findings,
        next_actions=next_actions,
        unresolved_risks=unresolved_risks,
        high_risk_domains=high_risk_domains,
    )
    profile = get_final_report_profile(
        session_summary=session_summary,
        key_findings=key_findings,
        next_actions=next_actions,
        unresolved_risks=unresolved_risks,
        high_risk_domains=high_risk_domains,
    )
    status: AgentStatus = (
        "needs_expert_review" if profile.needs_expert_review else "completed"
    )
    checklist_gap_review = _build_checklist_gap_review(context)
    rubric_review = _build_rubric_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    final_report_template = _build_final_report_template(context)
    knowledge_summary = _build_knowledge_summary(
        checklist_gap_review, rubric_review, risk_rule_review
    )
    ai_note = (
        _build_ai_final_report_note(
            context=context,
            profile=profile,
            knowledge_summary=knowledge_summary,
            final_report_template=final_report_template,
        )
        if context["use_llm"]
        else None
    )

    findings = [
        AgentFinding(
            title="최종 리포트 목차",
            detail=", ".join(profile.report_sections),
            impact="high",
            evidence_ids=["ev_document_registry"],
        ),
        AgentFinding(
            title="원페이지 블록",
            detail=", ".join(profile.onepager_blocks),
            impact="high",
            evidence_ids=["ev_team_common_brief"],
        ),
        AgentFinding(
            title="예상 Q&A",
            detail=", ".join(profile.qa_items),
            impact="medium",
            evidence_ids=_risk_evidence_ids(profile.needs_expert_review),
        ),
        AgentFinding(
            title="지식팩 기반 최종 리포트 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=_knowledge_evidence_ids(),
        ),
        AgentFinding(
            title="최종 리포트 루브릭 점검",
            detail=rubric_review["detail"],
            impact="high" if rubric_review["score"] < 60 else "medium",
            evidence_ids=["final_report_completeness_standard"],
        ),
        AgentFinding(
            title="최종 리포트·원페이지·Q&A 템플릿",
            detail=final_report_template,
            impact="medium",
            evidence_ids=_knowledge_evidence_ids(),
        ),
    ]
    if ai_note:
        findings.append(
            AgentFinding(
                title="AI 최종 리포트 실행 메모",
                detail=ai_note,
                impact="medium",
                evidence_ids=["onepager_decision_brief_standard"],
            )
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="최종 리포트·원페이지·Q&A 에이전트",
        status=status,
        summary=_summary(profile.needs_expert_review),
        findings=findings,
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="legal" if profile.needs_expert_review else "operation",
                    level="high" if profile.needs_expert_review else "medium",
                    description=", ".join(profile.risk_notes),
                    recommended_action=(
                        "고위험 도메인은 최종 리포트 제출 또는 실행 전 전문가 검토를 거칩니다."
                        if profile.needs_expert_review
                        else "최종 제출 전 출처, 숫자, 누락 항목을 품질관리 단계에서 확인합니다."
                    ),
                )
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=_next_actions(profile.needs_expert_review),
        evidence=_evidence(profile.evidence_sources) + _knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.68 if profile.needs_expert_review else 0.82,
            reason="입력된 상담 요약, 실행 항목, 최종 리포트 지식팩 체크리스트, 루브릭, 위험규칙으로 구조를 정리했으며 DB 조회나 파일 생성은 수행하지 않았습니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="quality_evidence",
            suggested_next_agent="quality_evidence_source_freshness",
            reason="최종 리포트 공개 전 출처 최신성과 누락 항목을 확인해야 합니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context,
                checklist_gap_review,
                rubric_review,
                risk_rule_review,
                final_report_template,
            ),
            "final_report_template": final_report_template,
        },
    )


def _build_context(
    *,
    request: AgentRunRequest,
    session_summary: str,
    key_findings: list[str],
    next_actions: list[str],
    unresolved_risks: list[str],
    high_risk_domains: list[str],
) -> dict[str, object]:
    inputs = request.inputs
    return {
        "session_summary": session_summary,
        "key_findings": key_findings,
        "next_actions": next_actions,
        "unresolved_risks": unresolved_risks,
        "high_risk_domains": high_risk_domains,
        "target_audience": as_text(inputs.get("target_audience")),
        "output_format": as_text(inputs.get("output_format")),
        "source_list": as_text_list(inputs.get("source_list")),
        "numeric_claims": as_text_list(inputs.get("numeric_claims")),
        "owner_map": inputs.get("owner_map") or {},
        "decision_deadline": as_text(inputs.get("decision_deadline")),
        "qa_focus": as_text_list(inputs.get("qa_focus")),
        "use_llm": bool(inputs.get("use_llm")),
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
    if "high_risk" in rule_id:
        return "legal"
    if "numeric" in rule_id:
        return "finance"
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
    sources = _load_final_report_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=str(source["doc_id"]),
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/document_report/knowledge/final_onepager_qa/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _knowledge_evidence_ids() -> list[str]:
    return [
        str(source["doc_id"])
        for source in _load_final_report_knowledge()["sources"]["sources"]
    ]


def _build_ai_final_report_note(
    *,
    context: dict[str, object],
    profile: FinalReportProfile,
    knowledge_summary: str,
    final_report_template: str,
) -> str | None:
    system_prompt = (
        "너는 창업지원 AI의 최종 리포트·원페이지·Q&A 에이전트다. "
        "제공된 상담 요약, 리포트 구조, 내부 지식팩, 템플릿만 바탕으로 최종 정리 메모를 작성한다. "
        "숫자나 출처를 꾸며내지 않고, 고위험 항목은 전문가 검토로 넘긴다."
    )
    user_prompt = (
        "[입력]\n"
        f"{json.dumps(context, ensure_ascii=False)}\n\n"
        "[리포트 섹션]\n"
        + "\n".join(f"- {item}" for item in profile.report_sections)
        + "\n\n[원페이지 블록]\n"
        + "\n".join(f"- {item}" for item in profile.onepager_blocks)
        + "\n\n[지식팩 점검]\n"
        f"{knowledge_summary}\n\n"
        "[템플릿]\n"
        f"{final_report_template}\n\n"
        "다음 형식으로 6줄 이내 실행 메모를 작성해라.\n"
        "1. 최종 리포트 핵심 결론\n"
        "2. 원페이지에 반드시 넣을 항목\n"
        "3. 예상 Q&A에서 먼저 답할 질문\n"
        "4. 출처/숫자 검증으로 넘길 항목\n"
        "5. 전문가 검토가 필요한 항목\n"
        "6. 다음 결정일 또는 담당자 확인"
    )
    try:
        return llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        ).content.strip()
    except LLMClientError:
        return None


def _summary(needs_expert_review: bool) -> str:
    suffix = (
        " 고위험 도메인이 포함되어 전문가 검토 액션을 함께 표시했습니다."
        if needs_expert_review
        else " 실행 가능한 원페이지와 예상 Q&A로 정리했습니다."
    )
    return f"상담 결과를 최종 리포트·원페이지·Q&A 구조로 정리했습니다.{suffix}"


def _risk_evidence_ids(needs_expert_review: bool) -> list[str]:
    ids = ["ev_team_common_brief"]
    if needs_expert_review:
        ids.append("ev_document_expert_review")
    return ids


def _next_actions(needs_expert_review: bool) -> list[AgentNextAction]:
    actions = [
        AgentNextAction(
            title="최종 리포트 누락 항목 확인",
            owner="user",
            due_hint="제출 전",
            priority="P0",
        ),
        AgentNextAction(
            title="원페이지와 예상 Q&A 초안 정리",
            owner="agent",
            due_hint="이번 주",
            priority="P1",
        ),
    ]
    if needs_expert_review:
        actions.append(
            AgentNextAction(
                title="고위험 도메인 전문가 검토",
                owner="expert",
                due_hint="제출 또는 실행 전",
                priority="P0",
            )
        )
    return actions


def _needs_final_report_inputs(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="최종 리포트·원페이지·Q&A 에이전트",
        status="needs_more_input",
        summary="최종 리포트 생성을 위해 상담 요약, 주요 발견, 다음 액션 중 하나 이상이 필요합니다.",
        findings=[
            AgentFinding(
                title="상담 결과 입력 필요",
                detail="예: 상담 요약, 주요 발견, 미해결 리스크, 다음 액션, 고위험 도메인",
                impact="high",
            )
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title="상담 요약과 다음 액션 입력",
                owner="user",
                due_hint="다음 응답",
                priority="P0",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.35, reason="최종 리포트 생성을 위한 상담 결과 입력이 없습니다."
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
