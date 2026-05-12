import re
from collections.abc import Callable
from typing import Any

from app.agents.base import DomainAgent
from app.agents.subagent_selector import select_subagents
from app.agents.subagents.legal_compliance.articles_shareholder_agreement import (
    run_articles_shareholder_agreement,
)
from app.agents.subagents.legal_compliance.business_registration import (
    run_business_registration,
)
from app.agents.subagents.legal_compliance.contract_review import run_contract_review
from app.agents.subagents.legal_compliance.ip_check import run_ip_check
from app.agents.subagents.legal_compliance.permit_check import run_permit_check
from app.agents.subagents.legal_compliance.privacy_pipa import run_privacy_pipa
from app.agents.subagents.legal_compliance.terms_policy import run_terms_policy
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
    OrchestrateRequest,
)

SubagentHandler = Callable[[AgentRunRequest], AgentRunResponse]

_LEGAL_AGENT_NAMES = {
    "legal_compliance_business_registration": "사업자등록·법인설립 에이전트",
    "legal_compliance_articles_shareholder_agreement": "정관·주주계약 에이전트",
    "legal_compliance_ip_check": "IP 체크 에이전트",
    "legal_compliance_contract_review": "계약서 에이전트",
    "legal_compliance_terms_policy": "약관 에이전트",
    "legal_compliance_privacy_pipa": "개인정보·PIPA 가드 에이전트",
    "legal_compliance_permit_check": "영업신고·인허가 체크 에이전트",
}

_LEGAL_RESPONSE_AGENT_NAMES = {
    "사업자등록·법인설립 에이전트": "사업자등록·법인설립 에이전트",
    "정관·주주계약 에이전트": "정관·주주계약 에이전트",
    "IP 체크 에이전트": "IP 체크 에이전트",
    "계약서 에이전트": "계약서 에이전트",
    "약관 에이전트": "약관 에이전트",
    "개인정보·PIPA 가드 에이전트": "개인정보·PIPA 가드 에이전트",
    "영업신고·인허가 체크 에이전트": "영업신고·인허가 체크 에이전트",
}


class LegalComplianceManager(DomainAgent):
    manager_id = "legal_compliance"
    supported_agent_ids = {
        "legal_compliance_business_registration",
        "legal_compliance_articles_shareholder_agreement",
        "legal_compliance_ip_check",
        "legal_compliance_contract_review",
        "legal_compliance_terms_policy",
        "legal_compliance_privacy_pipa",
        "legal_compliance_permit_check",
    }
    implemented_agent_ids = supported_agent_ids

    def plan_subagents(
        self, request: OrchestrateRequest, context: dict[str, Any]
    ) -> list[dict[str, Any]]:
        return select_subagents(
            self.manager_id,
            request,
            context,
            supported_agent_ids=self.supported_agent_ids,
        )

    def run(self, request: AgentRunRequest) -> AgentRunResponse:
        request = _with_legal_context(request)
        handlers = _handlers()
        if request.inputs.get("auto_select_subagents"):
            return self._run_auto_selected(request, handlers)
        handler = handlers.get(request.agent_id)
        if handler is None:
            return self._blocked_unknown_agent(request)
        return handler(request)

    def _run_auto_selected(
        self,
        request: AgentRunRequest,
        handlers: dict[str, SubagentHandler],
    ) -> AgentRunResponse:
        selected_agent_ids, selection_note = _select_auto_subagents(
            request,
            supported_agent_ids=self.supported_agent_ids,
        )
        runnable_agent_ids = [
            agent_id for agent_id in selected_agent_ids if agent_id in handlers
        ]
        responses = [
            handlers[agent_id](request.model_copy(update={"agent_id": agent_id}))
            for agent_id in runnable_agent_ids
        ]
        return _aggregate_responses(
            request=request,
            selected_agent_ids=runnable_agent_ids,
            responses=responses,
            selection_note=selection_note,
        )

    def _blocked_unknown_agent(self, request: AgentRunRequest) -> AgentRunResponse:
        return AgentRunResponse(
            request_id=request.request_id,
            agent=request.agent_id,
            status="blocked",
            summary=f"지원하지 않는 법무 서브에이전트입니다: {request.agent_id}",
            findings=[],
            risks=[
                AgentRisk(
                    type="legal",
                    level="medium",
                    description=f"등록되지 않은 법무 agent_id 요청: {request.agent_id}",
                    recommended_action="공식 법무 서브에이전트 ID로 다시 호출합니다.",
                )
            ],
            next_actions=[],
            evidence=[],
            confidence=AgentConfidence(
                score=0.0,
                reason="지원하지 않는 agent_id입니다.",
            ),
        )


def _handlers() -> dict[str, SubagentHandler]:
    return {
        "legal_compliance_business_registration": run_business_registration,
        "legal_compliance_articles_shareholder_agreement": (
            run_articles_shareholder_agreement
        ),
        "legal_compliance_ip_check": run_ip_check,
        "legal_compliance_contract_review": run_contract_review,
        "legal_compliance_terms_policy": run_terms_policy,
        "legal_compliance_privacy_pipa": run_privacy_pipa,
        "legal_compliance_permit_check": run_permit_check,
    }


def _select_auto_subagents(
    request: AgentRunRequest, supported_agent_ids: set[str]
) -> tuple[list[str], str]:
    explicit = request.inputs.get("requested_subagents")
    if isinstance(explicit, list):
        selected = [
            agent_id
            for agent_id in explicit
            if isinstance(agent_id, str) and agent_id in supported_agent_ids
        ]
        if selected:
            return (
                _dedupe_agent_ids(selected),
                "requested_subagents 입력을 우선 반영했습니다.",
            )

    message = _original_message(request.inputs)
    context = {
        **request.inputs,
        "business_type": request.business_type or request.inputs.get("business_type"),
        "stage": request.stage or request.inputs.get("stage"),
        "region": request.region or request.inputs.get("region"),
        "budget": request.budget or request.inputs.get("budget"),
        "operation_type": request.inputs.get("operation_type"),
    }
    input_analysis = request.inputs.get("input_analysis")
    if isinstance(input_analysis, dict):
        context.update({key: value for key, value in input_analysis.items() if value})
    orchestrate_request = OrchestrateRequest(
        project_id=request.project_id,
        message=message or str(request.inputs.get("problem") or ""),
        context=context,
    )
    planned = select_subagents(
        "legal_compliance",
        orchestrate_request,
        context,
        supported_agent_ids=supported_agent_ids,
    )
    selected = [str(item["agent_id"]) for item in planned]
    if selected:
        return _dedupe_agent_ids(selected), "법무 라우팅 프로파일 기준으로 자동 선택했습니다."
    return (
        ["legal_compliance_permit_check"],
        "선택 신호가 부족해 기본 인허가 체크를 실행했습니다.",
    )


def _aggregate_responses(
    *,
    request: AgentRunRequest,
    selected_agent_ids: list[str],
    responses: list[AgentRunResponse],
    selection_note: str,
) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="법무·인허가·컴플라이언스 도메인 매니저",
        status=_aggregate_status(responses),
        summary=(
            "입력 내용을 기준으로 필요한 법무 서브에이전트를 자동 선택해 "
            f"{len(responses)}개 결과를 통합했습니다."
        ),
        findings=_manager_context_findings(
            selected_agent_ids=selected_agent_ids,
            selection_note=selection_note,
        )
        + _prefixed_findings(responses),
        risks=_dedupe_risks(_flatten_risks(responses)),
        next_actions=_dedupe_next_actions(_flatten_next_actions(responses)),
        evidence=_dedupe_evidence(responses),
        confidence=AgentConfidence(
            score=_aggregate_confidence(responses),
            reason="선택된 법무 서브에이전트들의 신뢰도 평균을 기준으로 도메인 종합 신뢰도를 산정했습니다.",
        ),
        handoff=_pick_handoff(responses),
        artifacts=_aggregate_artifacts(responses),
    )


def _manager_context_findings(
    *, selected_agent_ids: list[str], selection_note: str
) -> list[AgentFinding]:
    selected_names = [_legal_agent_name(agent_id) for agent_id in selected_agent_ids]
    return [
        AgentFinding(
            title="법무 서브에이전트 자동 선택",
            detail=", ".join(selected_names) if selected_names else "선택된 항목 없음",
            impact="medium",
        ),
        AgentFinding(
            title="법무 서브에이전트 선택 방식",
            detail=selection_note,
            impact="medium",
        ),
    ]


def _prefixed_findings(responses: list[AgentRunResponse]) -> list[AgentFinding]:
    findings = []
    for response in responses:
        agent_name = _response_registry_name(response)
        for finding in response.findings:
            findings.append(
                AgentFinding(
                    title=f"{agent_name}: {finding.title}",
                    detail=finding.detail,
                    impact=finding.impact,
                    evidence_ids=finding.evidence_ids,
                )
            )
    return findings


def _flatten_risks(responses: list[AgentRunResponse]) -> list[AgentRisk]:
    return [risk for response in responses for risk in response.risks]


def _flatten_next_actions(
    responses: list[AgentRunResponse],
) -> list[AgentNextAction]:
    return [action for response in responses for action in response.next_actions]


def _dedupe_risks(risks: list[AgentRisk]) -> list[AgentRisk]:
    deduped = []
    seen = set()
    for risk in risks:
        key = (risk.type, risk.level, risk.description)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(risk)
    return deduped


def _dedupe_next_actions(
    actions: list[AgentNextAction],
) -> list[AgentNextAction]:
    deduped = []
    seen = set()
    for action in actions:
        key = (action.title, action.owner, action.priority)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(action)
    return deduped


def _dedupe_evidence(responses: list[AgentRunResponse]) -> list[AgentEvidence]:
    evidence_by_id: dict[str, AgentEvidence] = {}
    for response in responses:
        for evidence in response.evidence:
            evidence_by_id.setdefault(evidence.id, evidence)
    return list(evidence_by_id.values())


def _aggregate_status(responses: list[AgentRunResponse]) -> AgentStatus:
    if not responses:
        return "blocked"
    for status in [
        "failed",
        "blocked",
        "needs_more_input",
        "needs_expert_review",
    ]:
        if any(response.status == status for response in responses):
            return status
    return "completed"


def _aggregate_confidence(responses: list[AgentRunResponse]) -> float:
    if not responses:
        return 0.0
    score = sum(response.confidence.score for response in responses) / len(responses)
    return round(score, 2)


def _aggregate_artifacts(responses: list[AgentRunResponse]) -> dict[str, Any]:
    artifacts_by_agent = {
        _response_registry_name(response): response.artifacts
        for response in responses
        if response.artifacts
    }
    if not artifacts_by_agent:
        return {}
    return {"subagent_artifacts": artifacts_by_agent}


def _pick_handoff(responses: list[AgentRunResponse]) -> AgentHandoff:
    for manager_id in ["quality_evidence", "finance_tax", "funding_investment"]:
        for response in responses:
            if response.handoff.suggested_next_manager == manager_id:
                return response.handoff
    for response in reversed(responses):
        if response.handoff.suggested_next_agent:
            return response.handoff
    return AgentHandoff()


def _response_registry_name(response: AgentRunResponse) -> str:
    return _LEGAL_RESPONSE_AGENT_NAMES.get(response.agent, response.agent)


def _legal_agent_name(agent_id: str) -> str:
    return _LEGAL_AGENT_NAMES.get(agent_id, agent_id)


def _dedupe_agent_ids(agent_ids: list[str]) -> list[str]:
    deduped = []
    for agent_id in agent_ids:
        if agent_id not in deduped:
            deduped.append(agent_id)
    return deduped


def _with_legal_context(request: AgentRunRequest) -> AgentRunRequest:
    inputs = dict(request.inputs)
    message = _original_message(inputs)
    _apply_context_aliases(inputs)
    _infer_from_message(inputs, message, request)
    return request.model_copy(update={"inputs": inputs})


def _original_message(inputs: dict[str, Any]) -> str:
    for key in ["original_message", "message", "problem"]:
        value = inputs.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _apply_context_aliases(inputs: dict[str, Any]) -> None:
    if _truthy(inputs.get("uses_marketing_messages")):
        inputs.setdefault("uses_marketing_consent", True)
    if _truthy(inputs.get("collects_personal_data")):
        inputs.setdefault("handles_personal_data", True)
    if _truthy(inputs.get("collects_personal_data")) or _truthy(
        inputs.get("uses_membership")
    ):
        inputs.setdefault("collects_personal_data", True)

    contract_types = inputs.get("contract_types")
    if contract_types and "contract_type" not in inputs:
        inputs["contract_type"] = _join_values(contract_types)

    brand_assets = _as_text_list(inputs.get("brand_assets"))
    if any(
        "로고" in asset.lower() or "logo" in asset.lower()
        for asset in brand_assets
    ):
        inputs.setdefault("has_logo", True)

    channels = _as_text_list(inputs.get("operation_channels"))
    if any("배달" in channel for channel in channels):
        inputs.setdefault("delivery_required", True)
    if any(
        keyword in channel
        for channel in channels
        for keyword in ["온라인", "예약", "주문", "픽업"]
    ):
        inputs.setdefault("service_type", "온라인 예약/주문 서비스")


def _infer_from_message(
    inputs: dict[str, Any], message: str, request: AgentRunRequest
) -> None:
    if not message:
        return

    normalized = message.lower()
    _infer_founder_inputs(inputs, message)
    _infer_contract_inputs(inputs, message)
    _infer_ip_inputs(inputs, message)
    _infer_terms_privacy_inputs(inputs, message)
    _infer_permit_inputs(inputs, normalized, request)


def _infer_founder_inputs(inputs: dict[str, Any], message: str) -> None:
    if "founder_count" not in inputs:
        founder_count = _extract_founder_count(message)
        if founder_count is not None:
            inputs["founder_count"] = founder_count
    if "equity_split" not in inputs:
        equity_split = _extract_equity_split(message)
        if equity_split:
            inputs["equity_split"] = equity_split
    if "투자자" in message or "투자 검토" in message:
        inputs.setdefault("has_investors", True)
    if "법인" in message or "책임 제한" in message:
        inputs.setdefault("needs_limited_liability", True)


def _infer_contract_inputs(inputs: dict[str, Any], message: str) -> None:
    if "deposit_or_fee" not in inputs:
        deposit_or_fee = _extract_deposit_or_fee(message)
        if deposit_or_fee:
            inputs["deposit_or_fee"] = deposit_or_fee

    if "contract_type" in inputs:
        return

    contract_types = []
    for keyword, label in [
        ("임대차", "상가 임대차"),
        ("인테리어", "인테리어 계약"),
        ("원두 공급", "원두 공급계약"),
        ("공급계약", "공급계약"),
        ("외주", "외주계약"),
        ("용역", "용역계약"),
        ("nda", "NDA"),
    ]:
        if keyword in message.lower():
            contract_types.append(label)
    if contract_types:
        inputs["contract_type"] = ", ".join(dict.fromkeys(contract_types))


def _infer_ip_inputs(inputs: dict[str, Any], message: str) -> None:
    if "brand_name" not in inputs:
        brand_name = _extract_brand_name(message)
        if brand_name:
            inputs["brand_name"] = brand_name
    if "로고" in message:
        inputs.setdefault("has_logo", True)
    if "외주" in message or "디자인 업체" in message:
        inputs.setdefault("outsourced_creative", True)


def _infer_terms_privacy_inputs(inputs: dict[str, Any], message: str) -> None:
    if any(
        keyword in message
        for keyword in ["온라인 예약", "자체 주문", "네이버", "쿠폰", "멤버십"]
    ):
        inputs.setdefault("service_type", "온라인 예약/주문/멤버십")
    if "배달" in message:
        inputs.setdefault("delivery_required", True)
    if any(
        keyword in message
        for keyword in ["개인정보", "회원", "멤버십", "쿠폰", "예약", "마케팅 수신"]
    ):
        inputs.setdefault("collects_personal_data", True)
        inputs.setdefault("handles_personal_data", True)
    if any(keyword in message for keyword in ["마케팅 수신", "쿠폰 발송", "광고성"]):
        inputs.setdefault("uses_marketing_consent", True)
    if "네이버" in message or "처리위탁" in message or "위탁" in message:
        inputs.setdefault("uses_third_party_processors", True)

    data_items = _extract_data_items(message)
    if data_items and "data_items" not in inputs:
        inputs["data_items"] = data_items


def _infer_permit_inputs(
    inputs: dict[str, Any], normalized_message: str, request: AgentRunRequest
) -> None:
    operation_type = str(inputs.get("operation_type") or "").lower()
    if any(
        keyword in normalized_message for keyword in ["매장", "점포", "상가", "임대차"]
    ):
        inputs.setdefault("has_store", True)
    if (request.business_type == "cafe" or inputs.get("business_type") == "cafe") and (
        operation_type in {"takeout", "offline_store"} or "테이크아웃" in normalized_message
    ):
        inputs.setdefault("has_store", True)
    if any(keyword in normalized_message for keyword in ["와인", "맥주", "주류", "술"]):
        inputs.setdefault("sells_alcohol", True)


def _extract_founder_count(message: str) -> int | None:
    match = re.search(r"창업자(?:는|가)?\s*(\d+|한|두|세|네)\s*명", message)
    if not match:
        return None
    value = match.group(1)
    korean_numbers = {"한": 1, "두": 2, "세": 3, "네": 4}
    if value in korean_numbers:
        return korean_numbers[value]
    return int(value)


def _extract_equity_split(message: str) -> str:
    match = re.search(r"(\d{1,3})\s*[:：]\s*(\d{1,3})", message)
    if not match:
        return ""
    return f"{match.group(1)}:{match.group(2)}"


def _extract_brand_name(message: str) -> str:
    patterns = [
        r"[\"'“”‘’]([^\"'“”‘’]{2,40})[\"'“”‘’]\s*(?:라는|이라는)?\s*(?:카페|브랜드|상표|로고|상호)",
        r"브랜드명\s*[\"'“”‘’]?([^\"'“”‘’\s,\.]{2,40})",
    ]
    for pattern in patterns:
        match = re.search(pattern, message)
        if match:
            return match.group(1).strip()
    return ""


def _extract_deposit_or_fee(message: str) -> str:
    match = re.search(
        r"(보증금\s*[^,\n/]+(?:만\s*원|원)?)[,/ ]+\s*(월세\s*[^,\n]+?(?:만\s*원|원))",
        message,
    )
    if not match:
        return ""
    return f"{match.group(1).strip()}, {match.group(2).strip()}"


def _extract_data_items(message: str) -> list[str]:
    candidates = [
        ("이름", "이름"),
        ("휴대폰", "휴대폰번호"),
        ("전화번호", "전화번호"),
        ("이메일", "이메일"),
        ("생일", "생일"),
        ("주문내역", "주문내역"),
        ("주소", "주소"),
    ]
    return [label for keyword, label in candidates if keyword in message]


def _as_text_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    if value:
        return [str(value)]
    return []


def _join_values(value: Any) -> str:
    return ", ".join(_as_text_list(value))


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {
        "1",
        "true",
        "t",
        "yes",
        "y",
        "on",
        "예",
        "네",
        "있음",
    }
