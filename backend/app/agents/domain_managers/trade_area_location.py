import json
from collections.abc import Callable
from typing import Any

from app.agents.base import DomainAgent
from app.agents.subagent_selector import select_subagents
from app.agents.subagents.trade_area_location.common import (
    COMPETITION_FOOT_TRAFFIC,
    LEASE_TERMS,
    SITE_RISK_CHECK,
    STORE_EVALUATION,
    TRADE_AREA_ANALYSIS,
    blocked_unknown_agent_response,
)
from app.agents.subagents.trade_area_location.competition_foot_traffic import (
    run_competition_foot_traffic,
)
from app.agents.subagents.trade_area_location.lease_terms import run_lease_terms
from app.agents.subagents.trade_area_location.site_risk_check import (
    run_site_risk_check,
)
from app.agents.subagents.trade_area_location.store_evaluation import (
    run_store_evaluation,
)
from app.agents.subagents.trade_area_location.trade_area_analysis import (
    run_trade_area_analysis,
)
from app.schemas.agent_contract import (
    AgentConfidence,
    AgentEvidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
    OrchestrateRequest,
)
from app.services.llm_client import LLMClientError, llm_client
from app.tools.trade_area_location.trade_area_tool import enrich_trade_area_inputs

SubagentHandler = Callable[[AgentRunRequest], AgentRunResponse]


class TradeAreaLocationManager(DomainAgent):
    manager_id = "trade_area_location"
    supported_agent_ids = {
        TRADE_AREA_ANALYSIS,
        STORE_EVALUATION,
        LEASE_TERMS,
        COMPETITION_FOOT_TRAFFIC,
        SITE_RISK_CHECK,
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
        request = _enrich_request(request)
        handlers = _handlers()
        if request.inputs.get("auto_select_subagents"):
            response = self._run_auto_selected(request, handlers)
            return _with_provider_status(response, request)
        handler = handlers.get(request.agent_id)
        if handler is None:
            response = self._blocked_unknown_agent(request)
            return _with_provider_status(response, request)
        response = handler(request)
        return _with_provider_status(response, request)

    def _run_auto_selected(
        self,
        request: AgentRunRequest,
        handlers: dict[str, SubagentHandler],
    ) -> AgentRunResponse:
        selected_agent_ids, selection_note = _select_subagents(request)
        responses = [
            handlers[agent_id](request.model_copy(update={"agent_id": agent_id}))
            for agent_id in selected_agent_ids
        ]
        return _aggregate_responses(
            request=request,
            selected_agent_ids=selected_agent_ids,
            responses=responses,
            selection_note=selection_note,
        )

    def _blocked_unknown_agent(self, request: AgentRunRequest) -> AgentRunResponse:
        risks, summary = blocked_unknown_agent_response(
            request_id=request.request_id,
            agent_id=request.agent_id,
        )
        return AgentRunResponse(
            request_id=request.request_id,
            agent=request.agent_id,
            status="blocked",
            summary=summary,
            findings=[],
            risks=risks,
            next_actions=[],
            evidence=[],
            confidence=AgentConfidence(
                score=0.0,
                reason="지원하지 않는 agent_id입니다.",
            ),
        )


def _handlers() -> dict[str, SubagentHandler]:
    return {
        TRADE_AREA_ANALYSIS: run_trade_area_analysis,
        STORE_EVALUATION: run_store_evaluation,
        LEASE_TERMS: run_lease_terms,
        COMPETITION_FOOT_TRAFFIC: run_competition_foot_traffic,
        SITE_RISK_CHECK: run_site_risk_check,
    }


def _select_subagents(request: AgentRunRequest) -> tuple[list[str], str]:
    explicit = request.inputs.get("requested_subagents")
    if isinstance(explicit, list):
        selected = [
            agent_id
            for agent_id in explicit
            if isinstance(agent_id, str) and agent_id in _AUTO_AGENT_IDS
        ]
    else:
        selected = []

    selected.append(TRADE_AREA_ANALYSIS)
    if _has_competition_or_footfall_signal(request):
        selected.append(COMPETITION_FOOT_TRAFFIC)
    site = request.inputs.get("candidate_site")
    if (isinstance(site, dict) and site) or _has_site_signal(request):
        selected.append(STORE_EVALUATION)
        site_dict = site if isinstance(site, dict) else {}
        if _has_lease_signal(site_dict) or _has_text_signal(request, _LEASE_KEYWORDS):
            selected.append(LEASE_TERMS)
        if _has_field_check_signal(site_dict, request):
            selected.append(SITE_RISK_CHECK)
    elif request.inputs.get("field_notes"):
        selected.append(SITE_RISK_CHECK)
    if _has_text_signal(request, _LEASE_KEYWORDS):
        selected.append(LEASE_TERMS)
    if _has_text_signal(request, _FIELD_CHECK_KEYWORDS):
        selected.append(SITE_RISK_CHECK)
    rule_selected = _dedupe(selected)
    if not request.inputs.get("use_llm_subagent_selection"):
        return rule_selected, "규칙 기반 선택만 사용했습니다."

    llm_selected, llm_note = _select_subagents_with_llm(
        request=request,
        rule_selected=rule_selected,
    )
    return _dedupe([*rule_selected, *llm_selected]), llm_note


def _select_subagents_with_llm(
    *, request: AgentRunRequest, rule_selected: list[str]
) -> tuple[list[str], str]:
    try:
        result = llm_client.complete(
            system_prompt=_llm_selection_system_prompt(),
            user_prompt=_llm_selection_user_prompt(
                request=request,
                rule_selected=rule_selected,
            ),
        )
    except LLMClientError as exc:
        return (
            [],
            f"LLM 선택 보조 호출 실패. 규칙 기반 선택으로 진행했습니다. 실패 원인: {exc}",
        )
    parsed = _parse_llm_selection(result.content)
    selected = [
        agent_id
        for agent_id in parsed.get("agent_ids", [])
        if isinstance(agent_id, str) and agent_id in _AUTO_AGENT_IDS
    ]
    reason = str(parsed.get("reason") or result.content.strip())
    if not selected:
        return (
            [],
            f"LLM 선택 보조 결과에서 추가할 공식 서브에이전트를 찾지 못했습니다. 메모: {reason}",
        )
    return selected, f"LLM 선택 보조 반영: {reason}"


def _llm_selection_system_prompt() -> str:
    return (
        "너는 창업지원 AI의 상권·부동산·입지 도메인 매니저다. "
        "사용자 입력을 보고 필요한 공식 서브에이전트 ID만 고른다. "
        "새 ID를 만들지 말고 아래 5개 중에서만 선택한다. "
        f"{', '.join(sorted(_AUTO_AGENT_IDS))}. "
        "응답은 JSON 객체 하나만 반환한다. "
        '형식: {"agent_ids": ["..."], "reason": "선택 이유"}'
    )


def _llm_selection_user_prompt(
    *, request: AgentRunRequest, rule_selected: list[str]
) -> str:
    payload = {
        "business_type": request.business_type,
        "stage": request.stage,
        "region": request.region,
        "budget": request.budget,
        "current_agent_id": request.agent_id,
        "rule_selected_agent_ids": rule_selected,
        "inputs": _compact_for_llm(request.inputs),
        "selection_policy": {
            TRADE_AREA_ANALYSIS: "상권 종합 진단, 데이터 커버리지, 수익성 예비진단",
            COMPETITION_FOOT_TRAFFIC: "경쟁밀도, 유동인구, 고객권역, 배후시설",
            STORE_EVALUATION: "후보 점포 조건, 가시성, 동선, 면적, 설비",
            LEASE_TERMS: "월세, 보증금, 권리금, 계약기간, 원상복구, 허용용도",
            SITE_RISK_CHECK: "현장 방문 기록, 설비, 동선, 계약 전 체크리스트",
        },
    }
    return (
        "아래 JSON 입력을 보고 추가로 실행해야 할 상권 서브에이전트를 고르세요. "
        "규칙 기반 선택 결과를 존중하되, 자연어에 숨어 있는 임대차/현장체크/경쟁/유동 신호가 있으면 보강하세요.\n\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _compact_for_llm(inputs: dict[str, Any]) -> dict[str, Any]:
    compacted = dict(inputs)
    trade_area_data = compacted.get("trade_area_data")
    if isinstance(trade_area_data, dict):
        compacted["trade_area_data"] = {
            key: value
            for key, value in trade_area_data.items()
            if key
            in {
                "_meta",
                "period",
                "store_count",
                "same_category_store_count",
                "monthly_avg_sales",
                "daily_footfall",
                "resident_population",
                "worker_population",
                "households",
                "business_establishment_count",
                "competition_warning",
            }
        }
    return compacted


def _parse_llm_selection(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        text = text.removeprefix("```json").removeprefix("```").strip()
        text = text.removesuffix("```").strip()
    try:
        loaded = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return {}
        try:
            loaded = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return {}
    return loaded if isinstance(loaded, dict) else {}


def _has_competition_or_footfall_signal(request: AgentRunRequest) -> bool:
    inputs = request.inputs
    if any(
        inputs.get(field)
        for field in [
            "competitors",
            "competitor_counts_by_radius",
            "footfall",
            "customer_area",
            "nearby_facilities",
            "trade_area_data",
        ]
    ):
        return True
    return _has_text_signal(request, _COMPETITION_FOOTFALL_KEYWORDS)


def _has_site_signal(request: AgentRunRequest) -> bool:
    return _has_text_signal(request, _SITE_KEYWORDS)


def _has_lease_signal(site: dict[str, object]) -> bool:
    return any(
        site.get(field)
        for field in [
            "monthly_rent",
            "deposit",
            "premium",
            "maintenance_fee",
            "lease_term_months",
            "restoration_clause",
            "renewal_terms",
            "permitted_use",
        ]
    )


def _has_field_check_signal(site: dict[str, object], request: AgentRunRequest) -> bool:
    if request.inputs.get("field_notes"):
        return True
    if any(
        site.get(field)
        for field in [
            "utilities",
            "pedestrian_flow",
            "entrance_access",
            "visibility",
            "signage",
            "restoration_clause",
            "permitted_use",
        ]
    ):
        return True
    return _has_text_signal(request, _FIELD_CHECK_KEYWORDS)


def _has_text_signal(request: AgentRunRequest, keywords: set[str]) -> bool:
    text = _input_text(request)
    return any(keyword in text for keyword in keywords)


def _input_text(request: AgentRunRequest) -> str:
    text_values = [
        request.inputs.get("message"),
        request.inputs.get("original_message"),
        request.inputs.get("problem"),
        request.inputs.get("objective"),
        request.inputs.get("reason"),
        request.business_type,
        request.region,
    ]
    return " ".join(str(value) for value in text_values if value).lower()


def _dedupe(agent_ids: list[str]) -> list[str]:
    deduped = []
    for agent_id in agent_ids:
        if agent_id not in deduped:
            deduped.append(agent_id)
    return deduped


def _aggregate_responses(
    *,
    request: AgentRunRequest,
    selected_agent_ids: list[str],
    responses: list[AgentRunResponse],
    selection_note: str,
) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="상권·부동산·입지 도메인 매니저",
        status="completed",
        summary=(
            "입력 내용을 기준으로 필요한 상권분석 서브에이전트를 자동 선택해 "
            f"{len(responses)}개 결과를 통합했습니다."
        ),
        findings=[
            AgentFinding(
                title="자동 선택된 서브에이전트",
                detail=", ".join(selected_agent_ids),
                impact="medium",
            ),
            AgentFinding(
                title="서브에이전트 선택 방식",
                detail=selection_note,
                impact="medium",
            ),
            *_manager_context_findings(request),
        ]
        + _prefixed_findings(responses),
        risks=_dedupe_risks(_flatten_risks(responses)),
        next_actions=_dedupe_next_actions(_flatten_next_actions(responses)),
        evidence=_dedupe_evidence(responses),
        confidence=AgentConfidence(
            score=_aggregate_confidence(responses),
            reason="선택된 서브에이전트들의 신뢰도 평균을 기준으로 도메인 종합 신뢰도를 산정했습니다.",
        ),
        handoff=_pick_handoff(responses),
        artifacts=_aggregate_artifacts(responses),
    )


def _prefixed_findings(responses: list[AgentRunResponse]) -> list[AgentFinding]:
    findings = []
    for response in responses:
        for finding in response.findings:
            findings.append(
                AgentFinding(
                    title=f"{response.agent}: {finding.title}",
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


def _manager_context_findings(request: AgentRunRequest) -> list[AgentFinding]:
    findings = [
        AgentFinding(
            title="도메인 실행 컨텍스트",
            detail=_execution_context_detail(request),
            impact="medium",
        )
    ]
    region_normalization = request.inputs.get("region_normalization")
    if isinstance(region_normalization, dict):
        findings.append(
            AgentFinding(
                title="지역 정규화 상태",
                detail=_region_normalization_detail(region_normalization),
                impact="medium" if region_normalization.get("missing") else "low",
            )
        )
    provider_status = request.inputs.get("data_provider_status")
    if isinstance(provider_status, dict):
        findings.append(
            AgentFinding(
                title="상권 데이터 provider 상태",
                detail=_provider_status_detail(provider_status),
                impact="low"
                if provider_status.get("status") == "ok"
                else "high"
                if provider_status.get("status") in {"missing_key", "request_failed"}
                else "medium",
            )
        )
    return findings


def _execution_context_detail(request: AgentRunRequest) -> str:
    business_type = (
        request.business_type or request.inputs.get("business_type") or "미입력"
    )
    region = request.region or request.inputs.get("region") or "미입력"
    provider = request.inputs.get("trade_area_data_provider") or "auto"
    data_mode = (
        "상권 데이터 포함"
        if isinstance(request.inputs.get("trade_area_data"), dict)
        else "상권 데이터 미확보"
    )
    return (
        f"업종={business_type}, 지역={region}, provider={provider}, "
        f"데이터 상태={data_mode}."
    )


def _region_normalization_detail(region_normalization: dict[str, Any]) -> str:
    missing = region_normalization.get("missing")
    missing_text = (
        ", ".join(missing) if isinstance(missing, list) and missing else "없음"
    )
    parts = [
        f"match_level={region_normalization.get('match_level') or 'unknown'}",
        f"시군구={region_normalization.get('sigungu') or '미입력'}",
        f"시군구코드={region_normalization.get('sigungu_code') or '미확보'}",
        f"행정동={region_normalization.get('admin_dong') or '미확보'}",
        f"서울상권={region_normalization.get('seoul_trdar_name') or '미확보'}",
        f"missing={missing_text}",
    ]
    return ", ".join(parts)


def _provider_status_detail(status: dict[str, Any]) -> str:
    related_statuses = status.get("related_statuses")
    related_text = ""
    if isinstance(related_statuses, list) and related_statuses:
        related_text = " 관련 provider: " + ", ".join(
            f"{item.get('provider_id', 'unknown')}={item.get('status', 'unknown')}"
            for item in related_statuses
            if isinstance(item, dict)
        )
    return (
        f"{status.get('provider_id') or 'trade_area_provider'}="
        f"{status.get('status') or 'unknown'}. "
        f"{status.get('message') or '상세 메시지 없음'}."
        f"{related_text}"
    )


def _dedupe_evidence(responses: list[AgentRunResponse]) -> list[AgentEvidence]:
    evidence_by_id: dict[str, AgentEvidence] = {}
    for response in responses:
        for evidence in response.evidence:
            evidence_by_id.setdefault(evidence.id, evidence)
    return list(evidence_by_id.values())


def _aggregate_artifacts(responses: list[AgentRunResponse]) -> dict[str, Any]:
    artifacts_by_agent = {
        response.agent: response.artifacts
        for response in responses
        if response.artifacts
    }
    if not artifacts_by_agent:
        return {}
    return {"subagent_artifacts": artifacts_by_agent}


def _aggregate_confidence(responses: list[AgentRunResponse]) -> float:
    if not responses:
        return 0.0
    score = sum(response.confidence.score for response in responses) / len(responses)
    return round(score, 2)


def _pick_handoff(responses: list[AgentRunResponse]) -> AgentHandoff:
    for manager_id in ["legal_compliance", "finance_tax", "operations_it"]:
        for response in responses:
            if response.handoff.suggested_next_manager == manager_id:
                return response.handoff
    for response in reversed(responses):
        if response.handoff.suggested_next_agent:
            return response.handoff
    return AgentHandoff()


def _enrich_request(request: AgentRunRequest) -> AgentRunRequest:
    enrichment_inputs = dict(request.inputs)
    if _should_default_trade_area_enrichment(request):
        enrichment_inputs["auto_enrich_trade_area_data"] = True
        enrichment_inputs.setdefault("trade_area_data_provider", "full")

    if not enrichment_inputs.get("auto_enrich_trade_area_data"):
        return request
    enrichment_inputs.setdefault("region", request.region or "")
    enrichment_inputs.setdefault("business_type", request.business_type or "")
    enriched_inputs = enrich_trade_area_inputs(enrichment_inputs)
    return request.model_copy(update={"inputs": enriched_inputs})


def _should_default_trade_area_enrichment(request: AgentRunRequest) -> bool:
    if "auto_enrich_trade_area_data" in request.inputs:
        return False
    if request.inputs.get("trade_area_data"):
        return False
    region = request.inputs.get("region") or request.region
    business_type = request.inputs.get("business_type") or request.business_type
    return bool(region and business_type)


def _with_provider_status(
    response: AgentRunResponse, request: AgentRunRequest
) -> AgentRunResponse:
    status = request.inputs.get("data_provider_status")
    if not isinstance(status, dict):
        return response
    provider_id = str(status.get("provider_id") or "trade_area_provider")
    status_code = str(status.get("status") or "unknown")
    message = str(
        status.get("message") or "상권 데이터 provider 상태를 확인해야 합니다."
    )
    if status_code == "ok":
        return response.model_copy(
            update={
                "evidence": response.evidence
                + [
                    AgentEvidence(
                        id="ev_trade_area_provider_status",
                        source_name=provider_id,
                        source_url=str(status.get("endpoint") or ""),
                        checked_at="",
                        note=message,
                    )
                ]
            }
        )
    return response.model_copy(
        update={
            "findings": response.findings
            + [
                AgentFinding(
                    title="상권 데이터 조회 상태",
                    detail=f"{provider_id}: {status_code}. {message}",
                    impact="high"
                    if status_code in {"missing_key", "request_failed"}
                    else "medium",
                )
            ],
            "risks": response.risks
            + [
                AgentRisk(
                    type="data",
                    level="high"
                    if status_code in {"missing_key", "request_failed"}
                    else "medium",
                    description=f"상권 실데이터 조회가 완료되지 않았습니다: {status_code}",
                    recommended_action=message,
                )
            ],
            "next_actions": response.next_actions
            + [
                AgentNextAction(
                    title="상권 데이터 provider 설정 확인",
                    owner="user",
                    due_hint="실데이터 분석 전",
                    priority="P1",
                )
            ],
        }
    )


_AUTO_AGENT_IDS = {
    TRADE_AREA_ANALYSIS,
    STORE_EVALUATION,
    LEASE_TERMS,
    COMPETITION_FOOT_TRAFFIC,
    SITE_RISK_CHECK,
}

_COMPETITION_FOOTFALL_KEYWORDS = {
    "경쟁",
    "경쟁점",
    "경쟁밀도",
    "유동",
    "유동인구",
    "배후수요",
    "고객권역",
    "도보권",
    "생활권",
}
_SITE_KEYWORDS = {
    "후보 점포",
    "후보지",
    "점포",
    "매장",
    "입지",
    "가시성",
    "동선",
    "간판",
    "전면",
}
_LEASE_KEYWORDS = {
    "임대",
    "월세",
    "보증금",
    "권리금",
    "관리비",
    "계약조건",
    "계약 조건",
    "계약기간",
    "원상복구",
    "허용용도",
}
_FIELD_CHECK_KEYWORDS = {
    "현장",
    "체크",
    "실사",
    "사진",
    "설비",
    "전기",
    "수도",
    "배기",
    "소음",
    "민원",
    "가시성",
    "동선",
    "간판",
}
