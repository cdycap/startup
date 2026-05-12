from typing import Any

from app.schemas.agent_contract import (
    AgentConfidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
    AgentStatus,
    ImpactLevel,
)
from app.services.llm_client import LLMClientError, llm_client
from app.tools.people_labor.worker_status_tool import (
    Signal,
    build_contract_reality_detail as _build_contract_reality_detail,
    build_evidence as _build_evidence,
    build_independence_signals as _build_independence_signals,
    build_recommendation_detail as _build_recommendation_detail,
    build_worker_like_signals as _build_worker_like_signals,
    calculate_risk_score as _calculate_risk_score,
    classify_level as _classify_level,
    fetch_official_source_bundle as _fetch_official_source_bundle,
    format_signals as _format_signals,
    load_worker_status_rules as _load_worker_status_rules,
)
from app.tools.people_labor.worker_status_knowledge import (
    build_checklist_gap_review as _build_checklist_gap_review,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_operation_template as _build_operation_template,
    build_risk_rule_review as _build_risk_rule_review,
)

__all__ = ["_load_worker_status_rules", "run"]


AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "people_labor_hr_compliance_classification",
    "name": "HR Compliance·근로자성 에이전트",
    "description": "프리랜서, 외주, 파트너, 근로자 사이의 근로자성 리스크와 HR Compliance 이슈를 점검한다.",
    "use_when": [
        "사용자가 프리랜서나 외주로 계약해도 되는지 묻는다.",
        "고정 근무시간, 장소 통제, 회사 장비 사용, 지휘감독이 있는 계약을 검토한다.",
        "계약 명칭과 실제 업무 방식이 달라 근로자성 리스크가 우려된다.",
    ],
    "routing_keywords": [
        "프리랜서",
        "외주",
        "용역",
        "도급",
        "근로자성",
        "3.3",
        "사업소득",
        "위장",
        "지휘감독",
        "출퇴근",
        "고정근무",
        "대체",
    ],
    "input_schema": {
        "worker_type": "계약서상 형태",
        "fixed_schedule": "고정 근무시간 여부",
        "work_location_controlled": "근무장소 통제 여부",
        "uses_company_tools": "회사 장비·계정 사용 여부",
        "can_substitute": "대체 수행 가능 여부",
        "exclusive_relationship": "전속성 여부",
        "payment_type": "보수 방식",
        "supervision_level": "지휘감독 수준",
        "work_result_based": "성과물 중심 계약 여부",
        "use_llm": "공식 출처 fetch와 LLM 검토 메모 사용 여부",
    },
    "outputs": [
        "계약 명칭과 실제 운영 방식 비교",
        "근로자성 리스크 신호",
        "독립사업자성 신호",
        "리스크 레벨과 정비 방향",
        "전문가 확인 질문",
    ],
    "handoff": ["people_labor_contract_insurance"],
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    risk_signals = _build_worker_like_signals(context)
    independence_signals = _build_independence_signals(context)
    missing_questions = _build_missing_questions(context)
    score = _calculate_risk_score(risk_signals, independence_signals)
    level = _classify_level(score)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(
        context, checklist_gap_review, risk_signals, independence_signals, level
    )
    operation_template = _build_operation_template(context)
    knowledge_summary = _build_knowledge_summary(
        checklist_gap_review, risk_rule_review, score, level
    )
    status: AgentStatus = "needs_expert_review" if level == "high" else "completed"
    ai_review = _build_ai_source_review(
        request=request,
        context=context,
        risk_signals=risk_signals,
        independence_signals=independence_signals,
        score=score,
        level=level,
    )

    findings = [
        AgentFinding(
            title="계약 명칭과 실제 운영 방식",
            detail=_build_contract_reality_detail(context),
            impact="high" if level == "high" else "medium",
            evidence_ids=["ev_labor_standards_worker_definition"],
        ),
        AgentFinding(
            title="근로자성 리스크 신호",
            detail=_format_signals(
                risk_signals,
                "현재 입력에서 뚜렷한 근로자성 강화 신호는 확인되지 않았습니다.",
            ),
            impact=level,
            evidence_ids=["ev_easylaw_worker_status"],
        ),
        AgentFinding(
            title="독립사업자성 신호",
            detail=_format_signals(
                independence_signals,
                "시간·장소 자율성, 대체 가능성, 복수 고객, 자기 장비·가격결정권 같은 독립사업자성 신호가 부족합니다.",
            ),
            impact="medium",
            evidence_ids=["ev_easylaw_worker_status"],
        ),
        AgentFinding(
            title="리스크 레벨과 정비 방향",
            detail=_build_recommendation_detail(score, level),
            impact=level,
        ),
        AgentFinding(
            title="지식팩 기반 실태 점검",
            detail=knowledge_summary,
            impact=checklist_gap_review["impact"],
            evidence_ids=[
                "ev_labor_standards_worker_definition",
                "ev_easylaw_worker_status",
            ],
        ),
        AgentFinding(
            title="운영 정비 템플릿",
            detail=operation_template,
            impact="medium",
        ),
        AgentFinding(
            title="전문가에게 확인할 질문",
            detail=_format_missing_questions(missing_questions),
            impact="medium",
        ),
    ]
    if ai_review:
        findings.insert(
            4,
            AgentFinding(
                title="AI 공식 출처 검토 메모",
                detail=ai_review,
                impact="high",
                evidence_ids=[
                    "ev_labor_standards_worker_definition",
                    "ev_easylaw_worker_status",
                ],
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="HR Compliance·근로자성 에이전트",
        status=status,
        summary=(
            f"{context['worker_type']} 형태의 실제 운영 방식을 검토한 결과 "
            f"근로자성 리스크를 {level} 수준으로 분류했습니다."
        ),
        findings=findings,
        risks=_dedupe_risks(
            _build_risks(context, level, missing_questions)
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=_build_next_actions(level),
        evidence=_build_evidence(),
        confidence=AgentConfidence(
            score=0.62 if missing_questions else 0.74,
            reason=(
                "지식팩 체크리스트 기준으로 일부 업무 실태 정보가 비어 있어 예비 분류와 추가 질문을 함께 반환했습니다."
                if missing_questions and not ai_review
                else "공식 출처 발췌, 지식팩 위험 규칙, AI 검토 메모를 함께 반영했지만 근로자성 최종 판단은 개별 사정과 전문가 검토가 필요합니다."
                if ai_review
                else "입력된 업무 실태 신호와 지식팩 체크리스트를 기준으로 예비 분류했습니다. 계약 명칭보다 실제 운영 방식 확인이 중요합니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="people_labor",
            suggested_next_agent="people_labor_contract_insurance",
            reason="근로자성 리스크에 따라 근로계약, 임금, 4대보험 처리 기준을 다시 확인합니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context,
                checklist_gap_review,
                risk_rule_review,
                risk_signals,
                independence_signals,
                score,
                level,
                operation_template,
            ),
            "worker_status_operation_template": operation_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    return {
        "worker_type": _text(inputs.get("worker_type"), "계약 유형 미정"),
        "role": _text(inputs.get("role"), "역할 미정"),
        "contract_name": _text(inputs.get("contract_name"), "계약서 명칭 미정"),
        "fixed_schedule": _bool_or_none(inputs.get("fixed_schedule")),
        "work_location_controlled": _bool_or_none(
            inputs.get("work_location_controlled")
        ),
        "uses_company_tools": _bool_or_none(inputs.get("uses_company_tools")),
        "can_substitute": _bool_or_none(inputs.get("can_substitute")),
        "exclusive_relationship": _bool_or_none(inputs.get("exclusive_relationship")),
        "payment_type": _text(inputs.get("payment_type"), "보수 방식 미정"),
        "supervision_level": _text(
            inputs.get("supervision_level"), "지휘감독 수준 미정"
        ),
        "work_result_based": _bool_or_none(inputs.get("work_result_based")),
        "uses_own_business_name": _bool_or_none(inputs.get("uses_own_business_name")),
        "has_multiple_clients": _bool_or_none(inputs.get("has_multiple_clients")),
        "uses_own_tools": _bool_or_none(inputs.get("uses_own_tools")),
        "sets_own_price": _bool_or_none(inputs.get("sets_own_price")),
        "bears_profit_loss": _bool_or_none(inputs.get("bears_profit_loss")),
        "company_rules_apply": _bool_or_none(inputs.get("company_rules_apply")),
        "regular_reporting": _bool_or_none(inputs.get("regular_reporting")),
    }


def _build_missing_questions(context: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    if context["worker_type"] == "계약 유형 미정":
        questions.append(
            "계약서상 형태는 프리랜서, 외주, 파트타임, 정규직 중 무엇인가요?"
        )
    if context["fixed_schedule"] is None:
        questions.append("출퇴근 시간이나 근무 요일을 회사가 정하나요?")
    if context["work_location_controlled"] is None:
        questions.append("근무 장소를 회사가 지정하나요?")
    if context["supervision_level"] == "지휘감독 수준 미정":
        questions.append("업무 수행 방법에 대한 지시·감독은 어느 정도인가요?")
    if context["payment_type"] == "보수 방식 미정":
        questions.append("보수는 월급/시급/건별/성과물 단위 중 무엇인가요?")
    if context["can_substitute"] is None:
        questions.append("본인이 아닌 다른 사람이 대신 수행할 수 있나요?")
    if context["has_multiple_clients"] is None:
        questions.append("해당 인력이 다른 고객이나 회사와도 거래하나요?")
    return questions[:7]


def _build_risks(
    context: dict[str, Any], level: ImpactLevel, missing_questions: list[str]
) -> list[AgentRisk]:
    risks = [
        AgentRisk(
            type="people",
            level=level,
            description="계약 명칭과 실제 근무 방식이 다르면 임금, 4대보험, 퇴직금, 해고·계약해지 분쟁 리스크가 발생할 수 있습니다.",
            recommended_action="계약서 명칭보다 실제 지휘·감독, 시간·장소 통제, 대체 가능성, 보수 성격을 기준으로 검토합니다.",
        )
    ]
    if level == "high":
        risks.append(
            AgentRisk(
                type="legal",
                level="high",
                description="프리랜서/외주로 계약했더라도 실제 운영이 근로자에 가깝다면 소급 임금·보험·퇴직금 문제가 생길 수 있습니다.",
                recommended_action="계약 체결 전 노무 전문가에게 실제 운영 방식과 계약서를 함께 검토받습니다.",
            )
        )
    if context["worker_type"].lower() in {
        "freelancer",
        "프리랜서",
        "contractor",
        "외주",
    }:
        risks.append(
            AgentRisk(
                type="operation",
                level="medium" if level != "high" else "high",
                description="프리랜서 계약을 유지하면서 고정근무와 상시 지시를 병행하면 운영 문서와 실제 근무 실태가 충돌할 수 있습니다.",
                recommended_action="산출물·납기·검수 기준 중심으로 운영하거나, 필요한 경우 근로계약으로 전환합니다.",
            )
        )
    if missing_questions:
        risks.append(
            AgentRisk(
                type="data",
                level="medium",
                description="근로자성 판단에 필요한 업무 실태 정보가 부족해 리스크 레벨이 달라질 수 있습니다.",
                recommended_action="누락 질문에 답한 뒤 계약서와 실제 운영 방식을 다시 비교합니다.",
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


def _build_next_actions(level: ImpactLevel) -> list[AgentNextAction]:
    return [
        AgentNextAction(
            title="근로자성 체크리스트 보완",
            owner="user",
            due_hint="계약 전",
            priority="P0" if level == "high" else "P1",
        ),
        AgentNextAction(
            title="계약서와 실제 운영 방식 일치 여부 검토",
            owner="user",
            due_hint="계약서 작성 전",
            priority="P0" if level == "high" else "P1",
        ),
        AgentNextAction(
            title="노무 전문가 검토",
            owner="expert",
            due_hint="리스크 신호 확인 후",
            priority="P0" if level == "high" else "P2",
        ),
        AgentNextAction(
            title="근로계약·4대보험 점검으로 이동",
            owner="agent",
            due_hint="근로자성 리스크가 중간 이상인 경우",
            priority="P1",
        ),
    ]


def _build_ai_source_review(
    request: AgentRunRequest,
    context: dict[str, Any],
    risk_signals: list[Signal],
    independence_signals: list[Signal],
    score: int,
    level: ImpactLevel,
) -> str | None:
    if not request.inputs.get("use_llm"):
        return None

    source_bundle = _fetch_official_source_bundle()
    system_prompt = (
        "너는 한국 창업자를 돕는 HR Compliance·근로자성 검토 보조 AI다. "
        "반드시 제공된 공식 출처 발췌와 사용자 입력만 근거로 검토한다. "
        "근로자/프리랜서 여부를 확정 판정하지 말고 리스크 신호와 전문가 확인 질문을 제시한다. "
        "계약 명칭보다 실제 업무 수행 방식이 중요하다는 점을 반영한다. 한국어로 간결하게 작성한다."
    )
    user_prompt = (
        "[사용자 입력]\n"
        f"- 계약 유형: {context['worker_type']}\n"
        f"- 계약서 명칭: {context['contract_name']}\n"
        f"- 역할: {context['role']}\n"
        f"- 보수 방식: {context['payment_type']}\n"
        f"- 지휘감독 수준: {context['supervision_level']}\n\n"
        "[근로자성 강화 신호]\n"
        f"{_format_signals(risk_signals, '없음')}\n\n"
        "[독립사업자성 신호]\n"
        f"{_format_signals(independence_signals, '없음')}\n\n"
        f"[규칙 기반 예비 분류]\n점수: {score}, 레벨: {level}\n\n"
        "[공식 출처 발췌]\n"
        f"{source_bundle}\n\n"
        "위 자료만 바탕으로 다음 형식으로 5줄 이내 검토 메모를 작성해줘.\n"
        "1. 핵심 판단 기준\n"
        "2. 현재 입력에서 리스크를 높이는 요소\n"
        "3. 독립사업자성을 보강하려면 필요한 운영 변화\n"
        "4. 근로계약 전환을 검토해야 하는 상황\n"
        "5. 노무 전문가에게 확인할 질문"
    )
    try:
        result = llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
    except LLMClientError as exc:
        return f"LLM 공식 출처 검토는 실패했습니다. 규칙 기반 점검으로 진행합니다. 실패 원인: {exc}"
    return result.content.strip()


def _format_missing_questions(questions: list[str]) -> str:
    if not questions:
        return "현재 입력만으로 예비 분류가 가능합니다. 단, 최종 판단은 계약서와 실제 운영 증빙을 함께 검토해야 합니다."
    return "정확도를 높이려면 " + " / ".join(questions)


def _bool_or_none(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    if value is None or value == "":
        return None
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "y", "1", "예", "네", "맞음"}:
            return True
        if normalized in {"false", "no", "n", "0", "아니오", "아님"}:
            return False
    return None


def _text(value: object, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default
