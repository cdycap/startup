import json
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
from app.tools.operations_it.sop_process_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_risk_rule_review as _build_risk_rule_review,
    build_sop_template as _build_sop_template,
    load_sop_process_knowledge as _load_sop_process_knowledge,
)
from app.tools.operations_it.sop_process_tool import (
    SopProfile,
    build_daily_flow as _build_daily_flow,
    build_exception_flow as _build_exception_flow,
    build_missing_questions as _build_missing_questions,
    build_owner_matrix as _build_owner_matrix,
    build_quality_check as _build_quality_check,
    format_missing_questions as _format_missing_questions,
    normalize_list as _normalize_list,
    select_sop_profile,
)


AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "operations_it_sop_process",
    "name": "운영 SOP·프로세스 에이전트",
    "description": "업종별 playbook을 바탕으로 오픈·마감, 반복 업무, 담당자, 품질 기준, 예외 처리 SOP를 설계한다.",
    "use_when": [
        "사용자가 운영 매뉴얼, SOP, 체크리스트를 묻는다.",
        "오픈·마감 업무와 반복 업무를 담당자별로 나누어야 한다.",
        "품질관리, 청결, 고객응대, 예외 처리 기준이 필요하다.",
        "발주·재고나 POS·CS 도구로 넘기기 전 운영 흐름을 먼저 정리해야 한다.",
    ],
    "routing_keywords": [
        "운영",
        "sop",
        "프로세스",
        "오픈",
        "마감",
        "매뉴얼",
        "체크리스트",
        "반복업무",
        "업무흐름",
        "담당자",
        "품질",
        "청결",
        "예외처리",
    ],
    "input_schema": {
        "operation_type": "운영 방식",
        "opening_tasks": "오픈 업무 목록",
        "closing_tasks": "마감 업무 목록",
        "quality_check": "품질 체크 기준",
        "exception_flow": "예외 상황 또는 예외 처리 흐름",
        "owner": "운영 책임자",
        "role_owner": "역할별 담당자 목록",
        "use_llm": "LLM 기반 SOP 실행 보조 메모 사용 여부",
    },
    "outputs": [
        "운영 흐름 초안",
        "품질 체크 기준",
        "예외 처리 흐름",
        "담당자 매트릭스",
        "추가 확인 질문",
        "발주·재고 handoff",
    ],
    "handoff": ["operations_it_inventory_supplier", "operations_it_pos_kiosk_cs"],
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    profile = select_sop_profile(context)
    daily_flow = _build_daily_flow(context, profile)
    quality_check = _build_quality_check(context, profile)
    exception_flow = _build_exception_flow(context, profile)
    owner_matrix = _build_owner_matrix(context)
    missing_questions = _build_missing_questions(context)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    sop_template = _build_sop_template(context)
    knowledge_summary = _build_knowledge_summary(checklist_gap_review, risk_rule_review)
    ai_note = (
        _build_ai_sop_note(
            context=context,
            profile=profile,
            daily_flow=daily_flow,
            quality_check=quality_check,
            exception_flow=exception_flow,
            owner_matrix=owner_matrix,
        )
        if context["use_llm"]
        else None
    )

    findings = [
        AgentFinding(
            title="운영 흐름 초안",
            detail=daily_flow,
            impact="high",
        ),
        AgentFinding(
            title="품질 체크 기준",
            detail=quality_check,
            impact="medium",
        ),
        AgentFinding(
            title="예외 처리 흐름",
            detail=exception_flow,
            impact="high",
        ),
        AgentFinding(
            title="담당자 매트릭스",
            detail=owner_matrix,
            impact="medium",
        ),
        AgentFinding(
            title="추가로 확인할 질문",
            detail=_format_missing_questions(missing_questions),
            impact="medium",
        ),
        AgentFinding(
            title="지식팩 기반 SOP 준비도",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=[
                "ev_sop_core_operating_standard",
                "ev_sop_exception_recording_guardrail",
            ],
        ),
        AgentFinding(
            title="SOP 실행 템플릿",
            detail=sop_template,
            impact="medium",
            evidence_ids=["ev_sop_tool_handoff_standard"],
        ),
    ]
    if ai_note:
        findings.insert(
            4,
            AgentFinding(
                title="AI 운영 SOP 보조 메모",
                detail=ai_note,
                impact="medium",
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="운영 SOP·프로세스 에이전트",
        status="completed",
        summary=(
            f"{context['business_type']} 운영을 {profile.label}으로 보고 "
            "일일 운영 절차와 반복 업무 기준을 SOP 초안 형태로 정리했습니다."
        ),
        findings=findings,
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="operation",
                    level="medium",
                    description=profile.risk_note,
                    recommended_action="업무별 담당자, 완료 기준, 예외 상황 처리 방법을 SOP에 함께 적습니다.",
                ),
                AgentRisk(
                    type="data",
                    level="low",
                    description="예약, 고객 요청, 클레임, 리뷰 대응 기록을 남길 경우 접근 권한과 보관 위치를 정해야 합니다.",
                    recommended_action="고객정보가 포함되는 기록은 POS·CS 도구와 개인정보 검토 흐름에 연결합니다.",
                ),
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=[
            AgentNextAction(
                title="오픈·마감 체크리스트 작성",
                owner="user",
                due_hint="다음 응답",
                priority="P1",
            ),
            AgentNextAction(
                title="예외 상황별 담당자와 승인 기준 확정",
                owner="user",
                due_hint="SOP 초안 작성 후",
                priority="P1",
            ),
            AgentNextAction(
                title="재고·발주 기준으로 연결",
                owner="agent",
                due_hint="SOP 초안 작성 후",
                priority="P2",
            ),
        ],
        evidence=_knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.68 if missing_questions else 0.82,
            reason=(
                "일부 운영 핵심 정보가 비어 있어 playbook 기반 SOP 초안과 추가 질문을 함께 반환했습니다."
                if missing_questions
                else "운영 방식, 오픈·마감 업무, 품질 기준이 있어 SOP 흐름을 구체화했습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="operations_it",
            suggested_next_agent="operations_it_inventory_supplier",
            reason=profile.handoff_focus,
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context, checklist_gap_review, risk_rule_review, sop_template
            ),
            "sop_template": sop_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    quality_checks = _normalize_list(inputs.get("quality_check"))
    return {
        "business_type": request.business_type
        or inputs.get("business_type")
        or "미정 업종",
        "operation_type": _text(inputs.get("operation_type"), "운영 방식 미정"),
        "opening_tasks": _normalize_list(inputs.get("opening_tasks")),
        "closing_tasks": _normalize_list(inputs.get("closing_tasks")),
        "quality_checks": quality_checks,
        "exception_flow": _normalize_list(inputs.get("exception_flow")),
        "owner": _text(inputs.get("owner"), "운영 책임자 미정"),
        "role_owner": _normalize_list(inputs.get("role_owner")),
        "record_location": _text(inputs.get("record_location"), "기록 위치 미정"),
        "handoff_targets": _normalize_list(inputs.get("handoff_targets")),
        "use_llm": bool(inputs.get("use_llm")),
        "user_message": str(inputs.get("user_message") or ""),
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
    sources = _load_sop_process_knowledge()["sources"]["sources"]
    return [
        AgentEvidence(
            id=f"ev_{source['doc_id']}",
            source_name=str(source["title"]),
            source_url="backend/app/agents/subagents/operations_it/knowledge/sop_process/knowledge_sources.json",
            checked_at=checked_at,
            note=str(source["summary"]),
        )
        for source in sources
    ]


def _build_ai_sop_note(
    *,
    context: dict[str, Any],
    profile: SopProfile,
    daily_flow: str,
    quality_check: str,
    exception_flow: str,
    owner_matrix: str,
) -> str | None:
    system_prompt = (
        "너는 소상공인 운영 SOP 컨설턴트다. "
        "제공된 playbook 기반 초안을 유지하면서 사용자가 바로 실행할 운영 메모를 작성한다. "
        "근거 없는 법률·세무 판단은 하지 않는다."
    )
    user_prompt = (
        "[입력]\n"
        f"{json.dumps(context, ensure_ascii=False)}\n\n"
        "[선택된 SOP 프로필]\n"
        f"{profile.label}\n\n"
        "[규칙 기반 초안]\n"
        f"{daily_flow}\n\n{quality_check}\n\n{exception_flow}\n\n{owner_matrix}\n\n"
        "다음 항목을 5문장 이내로 작성해라.\n"
        "1. 내일부터 바로 적용할 SOP 시작점\n"
        "2. 담당자에게 맡기기 전에 대표가 확인할 항목\n"
        "3. 자주 터질 예외 상황과 기록 방식\n"
        "4. 재고·POS·CS로 넘길 연결 포인트"
    )
    try:
        return llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        ).content.strip()
    except LLMClientError:
        return None


def _text(value: object, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text or default
