#!/usr/bin/env python
"""LLM-driven manual orchestrator for Dycho's completed domains.

This script is intentionally separate from the API orchestrator. It is a manual
experiment runner for checking whether a natural Korean question can flow through:

1. LLM input/context analysis
2. LLM domain-manager selection
3. manager -> subagent routing
4. subagent execution
5. LLM final natural-language answer synthesis

Usage:
  .venv/bin/python scripts/test_dycho.py \
    "동네에서 작은 가게를 열고 직원을 1명 뽑고 싶어. 어떻게 할까?"
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.domain_managers.marketing_gtm import MarketingGtmManager  # noqa: E402
from app.agents.domain_managers.operations_it import OperationsItManager  # noqa: E402
from app.agents.domain_managers.people_labor import PeopleLaborManager  # noqa: E402
from app.agents.manager_routing_profiles import MANAGER_ROUTING_PROFILES  # noqa: E402
from app.agents.subagent_routing_profiles import SUBAGENT_ROUTING_PROFILES  # noqa: E402
from app.schemas.agent_contract import (  # noqa: E402
    AgentConstraints,
    AgentRunRequest,
    AgentRunResponse,
    AgentTask,
)
from app.services.llm_client import LLMClientError, llm_client  # noqa: E402


ManagerFactory = Callable[[], Any]


@dataclass(frozen=True)
class DomainConfig:
    manager_id: str
    display_name: str
    manager_factory: ManagerFactory


COMPLETED_DOMAINS: dict[str, DomainConfig] = {
    "people_labor": DomainConfig(
        manager_id="people_labor",
        display_name="인력·조직·노무 매니저",
        manager_factory=PeopleLaborManager,
    ),
    "marketing_gtm": DomainConfig(
        manager_id="marketing_gtm",
        display_name="마케팅·브랜드·GTM 매니저",
        manager_factory=MarketingGtmManager,
    ),
    "operations_it": DomainConfig(
        manager_id="operations_it",
        display_name="운영·SOP·IT 매니저",
        manager_factory=OperationsItManager,
    ),
}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="LLM-driven manual orchestrator over completed domains."
    )
    parser.add_argument("message", help="사용자 자연어 질문")
    parser.add_argument(
        "--project-id",
        default="manual_project",
        help="수동 테스트용 project_id",
    )
    parser.add_argument(
        "--model",
        default=None,
        help='분석/라우팅/서브에이전트 LLM 모델 또는 alias. 예: "fast", "default"',
    )
    parser.add_argument(
        "--final-model",
        default=None,
        help=(
            "최종 자연어 합성용 LLM 모델 또는 alias. "
            "생략하면 --model 값을 따르되, --model fast일 때는 default를 사용합니다."
        ),
    )
    parser.add_argument(
        "--agent-model",
        default=None,
        help=(
            "매니저 내부 라우팅과 서브에이전트 내부 LLM의 기본 모델 또는 alias. "
            "생략하면 --model 값을 따릅니다."
        ),
    )
    parser.add_argument(
        "--max-managers",
        type=int,
        default=2,
        help="LLM이 선택할 최대 도메인 매니저 수",
    )
    parser.add_argument(
        "--no-agent-llm",
        action="store_true",
        help="서브에이전트 내부 use_llm을 끕니다.",
    )
    parser.add_argument(
        "--show-json",
        action="store_true",
        help="중간 JSON(context, manager selection, subagent responses)을 출력합니다.",
    )
    args = parser.parse_args()
    final_model = args.final_model or ("default" if args.model == "fast" else args.model)
    agent_model = None if args.no_agent_llm else (args.agent_model or args.model)
    restore_llm_complete = _install_default_llm_model_override(agent_model)

    try:
        _log("1/5 사용자 질문 context를 LLM으로 분석합니다.")
        context = _analyze_user_message(args.message, model=args.model)
        context["original_message"] = args.message
        context.setdefault("input_analysis", _input_analysis_from_context(context))
        context["use_llm"] = not args.no_agent_llm
        if agent_model:
            context["llm_model"] = agent_model

        _log("2/5 호출할 도메인 매니저를 LLM으로 선택합니다.")
        manager_selection = _select_managers_with_llm(
            message=args.message,
            context=context,
            max_managers=args.max_managers,
            model=args.model,
        )
        selected_manager_ids = _filter_completed_manager_ids(
            manager_selection.get("manager_ids", [])
        )
        if not selected_manager_ids:
            selected_manager_ids = [_fallback_manager_id(args.message)]
            manager_selection = {
                "manager_ids": selected_manager_ids,
                "reason": "LLM 선택 결과가 비었거나 완료 도메인이 아니어서 규칙 fallback을 사용했습니다.",
                "confidence": 0.4,
            }

        all_run_requests: list[AgentRunRequest] = []
        all_responses: list[tuple[str, AgentRunResponse]] = []
        manager_plans: list[dict[str, Any]] = []
        manager_reports: list[dict[str, Any]] = []
        for manager_id in selected_manager_ids:
            config = COMPLETED_DOMAINS[manager_id]
            manager = config.manager_factory()
            _log(f"3/5 {config.display_name}가 서브에이전트를 LLM으로 선택합니다.")
            plan = manager.plan_subagents_from_message(
                message=args.message,
                inputs=context,
                use_llm=True,
            )
            manager_plans.append({"manager_id": manager_id, "plan": plan})
            _log(f"4/5 {config.display_name}의 서브에이전트를 실행합니다.")
            run_requests, responses = _run_selected_subagents(
                config=config,
                manager=manager,
                plan=plan,
                project_id=args.project_id,
                message=args.message,
                context=context,
            )
            all_run_requests.extend(run_requests)
            all_responses.extend((manager_id, response) for response in responses)
            manager_reports.append(
                _build_manager_to_orchestrator_report(
                    config=config,
                    plan=plan,
                    run_requests=run_requests,
                    responses=responses,
                    manager_selection=manager_selection,
                )
            )

        _log("5/5 서브에이전트 JSON 결과를 최종 자연어 답변으로 합성합니다.")
        final_answer = _synthesize_final_answer(
            message=args.message,
            context=context,
            manager_selection=manager_selection,
            manager_plans=manager_plans,
            responses=all_responses,
            model=final_model,
        )
    finally:
        restore_llm_complete()

    if args.show_json:
        print("\n=== 최종 결과(07-manager-to-orchestrator JSON) ===")
        print(json.dumps(_manager_report_output(manager_reports), ensure_ascii=False, indent=2))
        print("\n=== 최종 자연어 답변 ===")
        print(final_answer)
        print("\n=== 분석 context ===")
        print(json.dumps(context, ensure_ascii=False, indent=2))
        print("\n=== LLM 매니저 선택 ===")
        print(json.dumps(manager_selection, ensure_ascii=False, indent=2))
        print("\n=== 매니저별 서브에이전트 계획 ===")
        print(json.dumps(manager_plans, ensure_ascii=False, indent=2))
        print("\n=== 매니저 → 서브에이전트 실행 요청 JSON ===")
        for request in all_run_requests:
            print(request.model_dump_json(indent=2))
        print("\n=== 서브에이전트 응답 JSON ===")
        for manager_id, response in all_responses:
            print(f"\n--- {manager_id} / {response.agent} ---")
            print(response.model_dump_json(indent=2))
    else:
        print("\n=== 최종 답변 ===")
        print(final_answer)


def _install_default_llm_model_override(default_model: str | None) -> Callable[[], None]:
    if not default_model:
        return lambda: None

    original_complete = llm_client.complete
    original_ollama_model = os.environ.get("OLLAMA_MODEL")
    resolved_provider = _provider_for_model_alias(default_model)
    resolved_model = _ollama_model_for_alias(default_model)
    if resolved_model:
        os.environ["OLLAMA_MODEL"] = resolved_model

    def complete_with_default_model(*args: Any, **kwargs: Any) -> Any:
        model_alias = kwargs.pop("model", None)
        provider = kwargs.get("provider")
        if model_alias:
            provider = _provider_for_model_alias(str(model_alias))
            model_name = _ollama_model_for_alias(str(model_alias))
            if model_name:
                os.environ["OLLAMA_MODEL"] = model_name
        if provider is None:
            provider = resolved_provider
        kwargs["provider"] = provider
        return original_complete(*args, **kwargs)

    llm_client.complete = complete_with_default_model  # type: ignore[method-assign]

    def restore() -> None:
        llm_client.complete = original_complete  # type: ignore[method-assign]
        if original_ollama_model is None:
            os.environ.pop("OLLAMA_MODEL", None)
        else:
            os.environ["OLLAMA_MODEL"] = original_ollama_model

    return restore


def _provider_for_model_alias(alias: str | None) -> str | None:
    if not alias:
        return None
    normalized = alias.lower().strip()
    if normalized in {"fast", "default", "ollama"} or "gemma" in normalized:
        return "ollama"
    if normalized == "openai" or normalized.startswith("gpt"):
        return "openai"
    return normalized


def _ollama_model_for_alias(alias: str | None) -> str | None:
    if not alias:
        return None
    normalized = alias.lower().strip()
    if normalized == "fast":
        return os.environ.get("LLM_FAST_MODEL") or "gemma4_2b:latest"
    if normalized == "default":
        return os.environ.get("LLM_MODEL") or "gemma4:26b"
    if "gemma" in normalized or ":" in normalized:
        return alias
    return None


def _analyze_user_message(message: str, *, model: str | None) -> dict[str, Any]:
    system_prompt = (
        "너는 창업지원 AI의 입력 분석기다. "
        "사용자 자연어 질문에서 도메인 매니저와 서브에이전트가 공통으로 쓸 context를 추출한다. "
        "모르는 값은 지어내지 말고 null 또는 빈 배열로 둔다. JSON만 반환한다."
    )
    user_prompt = json.dumps(
        {
            "user_message": message,
            "required_output": {
                "business_type": "창업 업종 또는 아이템. 예: 카페, 온라인 쇼핑몰, SaaS",
                "stage": "idea/pre_open/open/growth 중 하나",
                "region": "지역이 있으면 구체적으로",
                "operation_type": "offline_store/takeout/online/hybrid/unknown 중 하나",
                "goal": "hiring/marketing_check/operation_check/launch/growth 등",
                "role": "채용이나 역할 질문이면 역할명",
                "team_size": "숫자로 알 수 있으면",
                "employment_type": "full_time/part_time/contractor/unknown",
                "required_skills": "명시되거나 역할상 강하게 필요한 기술 목록. 과도하게 늘리지 말 것",
                "schedule": "명시된 근무 시간대나 업무 시간",
                "weekly_days": "주당 근무일 수. 예: 주 5일이면 5",
                "daily_hours": "1일 근무시간. 예: 하루 5시간이면 5",
                "weekly_hours": "주 소정근로시간. 계산 가능하면 숫자",
                "hourly_wage": "시급이 있으면 숫자",
                "monthly_wage": "월급이 있으면 숫자",
                "work_schedule": "근무 요일과 시간 설명",
                "constraints": "hiring, labor_contract, location 등 판단 단서",
            },
        },
        ensure_ascii=False,
        indent=2,
    )
    try:
        result = llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
        )
        data = _extract_json_object(result.content)
        if not isinstance(data, dict):
            raise ValueError("input analysis JSON is not an object")
        return _enrich_context_from_message(_clean_context(data), message)
    except (LLMClientError, ValueError, json.JSONDecodeError, TypeError) as exc:
        return _enrich_context_from_message(
            {
            "business_type": "미정 업종",
            "stage": "pre_open",
            "constraints": [],
            "analysis_error": str(exc),
            },
            message,
        )


def _select_managers_with_llm(
    *,
    message: str,
    context: dict[str, Any],
    max_managers: int,
    model: str | None,
) -> dict[str, Any]:
    available_profiles = {
        manager_id: MANAGER_ROUTING_PROFILES[manager_id]
        for manager_id in COMPLETED_DOMAINS
    }
    system_prompt = (
        "너는 창업지원 AI의 오케스트레이터다. "
        "사용자 질문과 context를 보고 호출할 도메인 매니저를 고른다. "
        "반드시 available_manager_ids 안에서만 고르고 JSON만 반환한다."
    )
    user_prompt = json.dumps(
        {
            "user_message": message,
            "context": context,
            "available_manager_ids": list(COMPLETED_DOMAINS),
            "manager_profiles": available_profiles,
            "max_managers": max_managers,
            "required_output": {
                "manager_ids": ["people_labor"],
                "reason": "한국어 선택 이유",
                "confidence": 0.0,
            },
        },
        ensure_ascii=False,
        indent=2,
    )
    try:
        result = llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
        )
        data = _extract_json_object(result.content)
        manager_ids = data.get("manager_ids", [])
        if not isinstance(manager_ids, list):
            manager_ids = []
        return {
            "manager_ids": [str(item) for item in manager_ids[:max_managers]],
            "reason": str(data.get("reason") or ""),
            "confidence": _coerce_float(data.get("confidence"), default=0.5),
        }
    except (LLMClientError, ValueError, json.JSONDecodeError, TypeError) as exc:
        return {
            "manager_ids": [],
            "reason": f"LLM 매니저 선택 실패: {exc}",
            "confidence": 0.0,
        }


def _filter_completed_manager_ids(raw_ids: object) -> list[str]:
    if not isinstance(raw_ids, list):
        return []
    selected: list[str] = []
    for manager_id in raw_ids:
        normalized = str(manager_id)
        if normalized in COMPLETED_DOMAINS and normalized not in selected:
            selected.append(normalized)
    return selected


def _fallback_manager_id(message: str) -> str:
    text = message.lower()
    if any(keyword in text for keyword in ["채용", "구해야", "직원", "알바", "뽑"]):
        return "people_labor"
    if any(keyword in text for keyword in ["광고", "브랜드", "콘텐츠", "crm"]):
        return "marketing_gtm"
    return "operations_it"


def _run_selected_subagents(
    *,
    config: DomainConfig,
    manager: Any,
    plan: dict[str, object],
    project_id: str,
    message: str,
    context: dict[str, Any],
) -> tuple[list[AgentRunRequest], list[AgentRunResponse]]:
    selected_agents = plan.get("selected_agents", [])
    if not isinstance(selected_agents, list):
        return [], []

    run_requests: list[AgentRunRequest] = []
    responses: list[AgentRunResponse] = []
    for index, agent_id in enumerate(selected_agents, start=1):
        if not isinstance(agent_id, str):
            continue
        request = _build_subagent_request(
            config=config,
            project_id=project_id,
            message=message,
            context=context,
            agent_id=agent_id,
            index=index,
        )
        run_requests.append(request)
        responses.append(manager.run(request))
    return run_requests, responses


def _build_subagent_request(
    *,
    config: DomainConfig,
    project_id: str,
    message: str,
    context: dict[str, Any],
    agent_id: str,
    index: int,
) -> AgentRunRequest:
    profile = SUBAGENT_ROUTING_PROFILES.get(agent_id, {})
    objective = str(profile.get("objective") or f"{agent_id} 작업 수행")
    reason = str(profile.get("reason") or "도메인 매니저가 선택했습니다.")
    agent_name = str(profile.get("display_name") or agent_id)
    inputs = {
        **context,
        "original_message": message,
        "input_analysis": context.get("input_analysis", _input_analysis_from_context(context)),
        "objective": objective,
        "reason": reason,
    }
    budget = context.get("budget")
    return AgentRunRequest(
        request_id=f"dycho_{config.manager_id}_{index:02d}_{agent_id}",
        project_id=project_id,
        business_type=_optional_str(context.get("business_type")),
        stage=_optional_str(context.get("stage")),
        region=_optional_str(context.get("region")),
        budget=budget if isinstance(budget, int) else None,
        active_playbooks=_active_playbooks(context),
        manager_id=config.manager_id,
        agent_id=agent_id,
        task=AgentTask(
            domain=config.display_name.replace(" 매니저", ""),
            manager=config.display_name,
            agent=agent_name,
            objective=objective,
        ),
        inputs=inputs,
        constraints=AgentConstraints(language="ko"),
    )


def _build_manager_to_orchestrator_report(
    *,
    config: DomainConfig,
    plan: dict[str, object],
    run_requests: list[AgentRunRequest],
    responses: list[AgentRunResponse],
    manager_selection: dict[str, Any],
) -> dict[str, Any]:
    response_by_agent_id = {
        request.agent_id: response
        for request, response in zip(run_requests, responses, strict=False)
    }
    selected_agents = plan.get("selected_agents", [])
    if not isinstance(selected_agents, list):
        selected_agents = []

    return {
        "manager_id": config.manager_id,
        "manager_name": config.display_name,
        "reason": _manager_reason(config.manager_id, plan, manager_selection),
        "implementation_status": "implemented",
        "selected_subagents": [
            _build_selected_subagent_report(
                config=config,
                agent_id=str(agent_id),
                plan=plan,
                response=response_by_agent_id.get(str(agent_id)),
            )
            for agent_id in selected_agents
            if isinstance(agent_id, str)
        ],
        "results": [
            {
                "agent_id": request.agent_id,
                "execution_status": response.status,
                "result": _agent_result_payload(response),
            }
            for request, response in zip(run_requests, responses, strict=False)
        ],
        "manager_summary": _build_manager_summary(responses),
        "handoff_recommendations": _build_handoff_recommendations(responses),
    }


def _manager_report_output(manager_reports: list[dict[str, Any]]) -> dict[str, Any]:
    if len(manager_reports) == 1:
        return manager_reports[0]
    return {
        "manager_id": "multiple",
        "manager_name": "복수 도메인 매니저",
        "reason": "오케스트레이터가 복수 매니저를 선택했습니다.",
        "implementation_status": "implemented",
        "selected_subagents": [
            subagent
            for report in manager_reports
            for subagent in report.get("selected_subagents", [])
        ],
        "results": [
            result
            for report in manager_reports
            for result in report.get("results", [])
        ],
        "manager_summary": " ".join(
            str(report.get("manager_summary", ""))
            for report in manager_reports
            if report.get("manager_summary")
        ),
        "handoff_recommendations": [
            recommendation
            for report in manager_reports
            for recommendation in report.get("handoff_recommendations", [])
        ],
    }


def _manager_reason(
    manager_id: str, plan: dict[str, object], manager_selection: dict[str, Any]
) -> str:
    selection_ids = manager_selection.get("manager_ids", [])
    if isinstance(selection_ids, list) and manager_id in selection_ids:
        reason = manager_selection.get("reason")
        if reason:
            return str(reason)
    reason = plan.get("reason")
    return str(reason or "수동 테스트 오케스트레이터가 선택했습니다.")


def _build_selected_subagent_report(
    *,
    config: DomainConfig,
    agent_id: str,
    plan: dict[str, object],
    response: AgentRunResponse | None,
) -> dict[str, Any]:
    profile = SUBAGENT_ROUTING_PROFILES.get(agent_id, {})
    confidence = _coerce_float(plan.get("confidence"), default=0.0)
    return {
        "manager_id": config.manager_id,
        "agent_id": agent_id,
        "objective": str(profile.get("objective") or f"{agent_id} 작업 수행"),
        "reason": str(profile.get("reason") or plan.get("reason") or ""),
        "selection_status": "auto_selected",
        "routing_score": confidence,
        "implementation_status": (
            "implemented" if response is not None else "not_executed"
        ),
    }


def _agent_result_payload(response: AgentRunResponse) -> dict[str, Any]:
    return {
        "summary": response.summary,
        "findings": [finding.model_dump() for finding in response.findings],
        "risks": [risk.model_dump() for risk in response.risks],
        "next_actions": [action.model_dump() for action in response.next_actions],
        "evidence": [evidence.model_dump() for evidence in response.evidence],
        "confidence": response.confidence.model_dump(),
        "handoff": response.handoff.model_dump(),
    }


def _build_manager_summary(responses: list[AgentRunResponse]) -> str:
    if not responses:
        return "선택된 서브에이전트가 없어 매니저 취합 결과가 없습니다."
    summaries = [response.summary for response in responses if response.summary]
    return " ".join(summaries) if summaries else "서브에이전트 실행 결과를 취합했습니다."


def _build_handoff_recommendations(
    responses: list[AgentRunResponse],
) -> list[dict[str, str]]:
    recommendations: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for response in responses:
        handoff = response.handoff
        next_manager = handoff.suggested_next_manager
        if not next_manager:
            continue
        key = (next_manager, handoff.suggested_next_agent or "")
        if key in seen:
            continue
        seen.add(key)
        item = {
            "suggested_next_manager": next_manager,
            "reason": handoff.reason or "후속 검토가 필요합니다.",
        }
        if handoff.suggested_next_agent:
            item["suggested_next_agent"] = handoff.suggested_next_agent
        recommendations.append(item)
    return recommendations


def _synthesize_final_answer(
    *,
    message: str,
    context: dict[str, Any],
    manager_selection: dict[str, Any],
    manager_plans: list[dict[str, Any]],
    responses: list[tuple[str, AgentRunResponse]],
    model: str | None,
) -> str:
    response_payload = _compact_response_payload(responses)
    system_prompt = (
        "너는 창업지원 AI의 최종 응답 작성자다. "
        "여러 서브에이전트의 JSON 결과를 사용자의 질문에 맞는 하나의 자연어 답변으로 바꾼다. "
        "반드시 제공된 subagent_responses 안의 findings, risks, evidence, artifacts만 근거로 사용한다. "
        "연도, 최저임금, 보험 적용 기준, 금액 기준은 입력 JSON에 있는 값만 말하고, 없으면 확인 필요라고 쓴다. "
        "입력 JSON에 없는 연도나 법정 기준을 상식으로 보충하지 않는다. "
        "사용자가 묻지 않은 넓은 설명은 줄이고, 바로 실행할 순서와 주의할 리스크를 중심으로 답한다. "
        "법무·노무·세무 판단은 확정하지 말고 전문가 확인 필요성을 표시한다."
    )
    user_prompt = json.dumps(
        {
            "user_message": message,
            "context": context,
            "manager_selection": manager_selection,
            "manager_plans": _compact_manager_plans(manager_plans),
            "subagent_responses": response_payload,
            "grounding_rules": {
                "current_date": date.today().isoformat(),
                "do_not_invent_years": True,
                "do_not_replace_evidence_years_with_model_memory": True,
                "if_required_fact_missing": "확인 필요라고 답변",
            },
            "required_style": {
                "language": "ko",
                "tone": "실무적이고 간결하게",
                "format": "질문에 대한 직접 답변 -> 실행 순서 -> 확인 질문/리스크",
            },
        },
        ensure_ascii=False,
        indent=2,
    )
    try:
        answer = llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
        ).content.strip()
        grounding_issue = _final_answer_grounding_issue(answer, response_payload)
        if grounding_issue:
            raise LLMClientError(grounding_issue)
        return answer
    except LLMClientError as exc:
        _log(f"최종 답변 1차 합성 실패: {exc}. 초소형 prompt로 재시도합니다.")
        return _retry_tiny_final_answer(
            message=message,
            context=context,
            responses=responses,
            model=model,
            first_error=exc,
        )


def _retry_tiny_final_answer(
    *,
    message: str,
    context: dict[str, Any],
    responses: list[tuple[str, AgentRunResponse]],
    model: str | None,
    first_error: Exception,
) -> str:
    tiny_payload = {
        "user_message": message,
        "context": {
            "business_type": context.get("business_type"),
            "region": context.get("region"),
            "role": context.get("role"),
            "team_size": context.get("team_size"),
            "required_skills": context.get("required_skills"),
            "goal": context.get("goal"),
        },
        "agent_summaries": [
            {
                "agent": response.agent,
                "summary": response.summary,
                "key_findings": [
                    _truncate(finding.detail, 320) for finding in response.findings[:4]
                ],
                "risks": [
                    _truncate(risk.description, 200) for risk in response.risks[:2]
                ],
                "evidence": [evidence.model_dump() for evidence in response.evidence[:3]],
                "actions": [action.title for action in response.next_actions[:2]],
            }
            for _manager_id, response in responses
        ],
    }
    try:
        return llm_client.complete(
            system_prompt=(
                "사용자의 질문에 직접 답하는 한국어 창업 실무 답변을 작성해라. "
                "제공된 요약만 사용하고, 8문장 이내로 답해라. JSON이 아니라 자연어로 답해라."
            ),
            user_prompt=json.dumps(tiny_payload, ensure_ascii=False),
            model=model,
        ).content.strip()
    except LLMClientError as exc:
        return _fallback_final_answer(message, responses, first_error, exc)


def _fallback_final_answer(
    message: str,
    responses: list[tuple[str, AgentRunResponse]],
    first_error: Exception,
    second_error: Exception | None = None,
) -> str:
    lines = [
        _generic_opening(message, responses),
        "",
        "핵심 정리:",
    ]

    finding_lines = _top_finding_lines(responses, limit=5)
    if finding_lines:
        lines.extend(finding_lines)
    else:
        lines.append("- 선택된 서브에이전트 결과가 없어 구체 답변을 만들 수 없습니다.")

    risk_lines = _top_risk_lines(responses, limit=3)
    if risk_lines:
        lines.extend(["", "주의할 점:"])
        lines.extend(risk_lines)

    next_actions = [
        action.title
        for _manager_id, response in responses
        for action in response.next_actions
        if action.priority in {"P0", "P1"}
    ]
    if next_actions:
        lines.extend(["", "바로 할 일:"])
        lines.extend(f"- {action}" for action in dict.fromkeys(next_actions[:6]))
    lines.append("")
    lines.append(f"(참고: 최종 LLM 합성 실패로 fallback 답변을 사용했습니다: {first_error})")
    if second_error:
        lines.append(f"(재시도 실패: {second_error})")
    return "\n".join(lines)


def _compact_response_payload(
    responses: list[tuple[str, AgentRunResponse]],
) -> list[dict[str, Any]]:
    compacted: list[dict[str, Any]] = []
    for _manager_id, response in responses:
        compacted.append(
            {
                "manager_id": _manager_id,
                "agent": response.agent,
                "status": response.status,
                "summary": response.summary,
                "findings": [
                    {
                        "title": finding.title,
                        "detail": _truncate(finding.detail, 900),
                        "impact": finding.impact,
                        "evidence_ids": finding.evidence_ids,
                    }
                    for finding in response.findings
                ],
                "evidence": [evidence.model_dump() for evidence in response.evidence],
                "artifacts": _compact_artifacts(response.artifacts),
                "risks": [
                    {
                        "level": risk.level,
                        "description": _truncate(risk.description, 220),
                        "recommended_action": _truncate(risk.recommended_action, 180),
                    }
                    for risk in response.risks[:2]
                ],
                "next_actions": [
                    {
                        "title": action.title,
                        "owner": action.owner,
                        "priority": action.priority,
                    }
                    for action in response.next_actions[:3]
                ],
            }
        )
    return compacted


def _compact_artifacts(artifacts: dict[str, Any]) -> dict[str, Any]:
    if not artifacts:
        return {}
    compacted: dict[str, Any] = {}
    knowledge_pack = artifacts.get("knowledge_pack")
    if isinstance(knowledge_pack, dict):
        compacted["knowledge_pack"] = {
            "pack_id": knowledge_pack.get("pack_id"),
            "version": knowledge_pack.get("version"),
            "contract_terms": knowledge_pack.get("contract_terms"),
            "checklist_gap_review": knowledge_pack.get("checklist_gap_review"),
            "matched_risk_rules": knowledge_pack.get("matched_risk_rules"),
            "source_ids": knowledge_pack.get("source_ids"),
        }
    if artifacts.get("contract_terms_template"):
        compacted["contract_terms_template"] = artifacts["contract_terms_template"]
    return compacted


def _final_answer_grounding_issue(
    answer: str, response_payload: list[dict[str, Any]]
) -> str | None:
    allowed_years = _years_in_text(json.dumps(response_payload, ensure_ascii=False))
    allowed_years.add(str(date.today().year))
    answer_years = _years_in_text(answer)
    unsupported_years = sorted(answer_years - allowed_years)
    if unsupported_years:
        return (
            "최종 답변이 서브에이전트 근거에 없는 연도를 사용했습니다: "
            + ", ".join(unsupported_years)
        )
    return None


def _years_in_text(text: str) -> set[str]:
    return set(re.findall(r"20\d{2}", text))


def _compact_manager_plans(manager_plans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "manager_id": item.get("manager_id"),
            "selected_agents": item.get("plan", {}).get("selected_agents", []),
            "reason": item.get("plan", {}).get("reason", ""),
        }
        for item in manager_plans
    ]


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _generic_opening(
    message: str, responses: list[tuple[str, AgentRunResponse]]
) -> str:
    if responses:
        agents = ", ".join(response.agent for _manager_id, response in responses)
        return f"질문 '{message}'에 대해 {agents} 결과를 바탕으로 정리했습니다."
    return f"질문 '{message}'에 대해 선택된 서브에이전트 결과가 없습니다."


def _top_finding_lines(
    responses: list[tuple[str, AgentRunResponse]], *, limit: int
) -> list[str]:
    lines: list[str] = []
    for _manager_id, response in responses:
        for finding in response.findings:
            if len(lines) >= limit:
                return lines
            lines.append(f"- {response.agent} / {finding.title}: {_truncate(finding.detail, 260)}")
    return lines


def _top_risk_lines(
    responses: list[tuple[str, AgentRunResponse]], *, limit: int
) -> list[str]:
    risks = [
        risk
        for _manager_id, response in responses
        for risk in response.risks
        if risk.level in {"high", "medium"}
    ]
    return [
        f"- {risk.level}: {_truncate(risk.description, 220)}"
        for risk in risks[:limit]
    ]


def _extract_json_object(content: str) -> dict[str, Any]:
    stripped = content.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.startswith("json"):
            stripped = stripped[4:].strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start < 0 or end < start:
        raise ValueError("LLM 응답에서 JSON 객체를 찾지 못했습니다.")
    data = json.loads(stripped[start : end + 1])
    if not isinstance(data, dict):
        raise TypeError("LLM JSON 응답은 object여야 합니다.")
    return data


def _clean_context(data: dict[str, Any]) -> dict[str, Any]:
    cleaned = {
        key: value
        for key, value in data.items()
        if value not in (None, "", [], {})
    }
    cleaned.setdefault("stage", "pre_open")
    constraints = cleaned.get("constraints")
    if constraints is None:
        cleaned["constraints"] = []
    elif not isinstance(constraints, list):
        cleaned["constraints"] = [str(constraints)]
    return cleaned


def _enrich_context_from_message(
    context: dict[str, Any], message: str
) -> dict[str, Any]:
    enriched = dict(context)
    normalized = message.replace(" ", "")
    if _is_missing(enriched.get("business_type")):
        business_type = _extract_business_type(message)
        if business_type:
            enriched["business_type"] = business_type
    if _is_missing(enriched.get("region")):
        region = _extract_region(message)
        if region:
            enriched["region"] = region
    if _is_missing(enriched.get("role")):
        role = _extract_role(message)
        if role:
            enriched["role"] = role
    if _is_missing(enriched.get("goal")) and any(
        keyword in normalized for keyword in ["구해야", "채용", "뽑", "쓰려고"]
    ):
        enriched["goal"] = "hiring"
    if any(keyword in normalized for keyword in ["근로계약", "4대보험", "주휴", "최저임금"]):
        enriched["goal"] = enriched.get("goal") or "labor_contract"
    if "알바" in normalized and _is_missing(enriched.get("employment_type")):
        enriched["employment_type"] = "part_time"
    if "1명" in normalized and _is_missing(enriched.get("team_size")):
        enriched["team_size"] = 1
        enriched.setdefault("business_employee_count", 1)
    weekly_days = _extract_number_after(normalized, "주", "일")
    daily_hours = _extract_number_after(normalized, "하루", "시간")
    hourly_wage = _extract_wage(normalized, "시급")
    monthly_wage = _extract_wage(normalized, "월")
    if weekly_days is not None and _is_missing(enriched.get("weekly_days")):
        enriched["weekly_days"] = weekly_days
    if daily_hours is not None and _is_missing(enriched.get("daily_hours")):
        enriched["daily_hours"] = daily_hours
    if (
        weekly_days is not None
        and daily_hours is not None
        and _is_missing(enriched.get("weekly_hours"))
    ):
        enriched["weekly_hours"] = weekly_days * daily_hours
    if hourly_wage is not None and _is_missing(enriched.get("hourly_wage")):
        enriched["hourly_wage"] = hourly_wage
    if monthly_wage is not None and _is_missing(enriched.get("monthly_wage")):
        enriched["monthly_wage"] = monthly_wage
    if _is_missing(enriched.get("work_schedule")) and (weekly_days or daily_hours):
        schedule_parts = []
        if weekly_days is not None:
            schedule_parts.append(f"주 {weekly_days:g}일")
        if daily_hours is not None:
            schedule_parts.append(f"하루 {daily_hours:g}시간")
        enriched["work_schedule"] = " ".join(schedule_parts)
    if _is_missing(enriched.get("schedule")) and enriched.get("work_schedule"):
        enriched["schedule"] = enriched["work_schedule"]
    constraints = enriched.get("constraints")
    if not isinstance(constraints, list):
        constraints = []
    if enriched.get("goal") == "hiring" and "hiring" not in constraints:
        constraints.append("hiring")
    enriched["constraints"] = constraints
    enriched.setdefault("stage", "pre_open")
    enriched["input_analysis"] = _input_analysis_from_context(enriched)
    return enriched


def _extract_business_type(message: str) -> str | None:
    patterns = [
        r"([가-힣A-Za-z0-9·/\-\s]{1,24}?)\s*(?:을|를)\s*(?:하고|열고|차리고|창업하고|시작하고)",
        r"([가-힣A-Za-z0-9·/\-\s]{1,24}?)\s*(?:창업|오픈|개업)",
    ]
    stopwords = {"가게", "사업", "창업", "매장", "서비스"}
    for pattern in patterns:
        match = re.search(pattern, message)
        if not match:
            continue
        candidate = _clean_short_phrase(match.group(1))
        if candidate and candidate not in stopwords:
            return candidate
    return None


def _extract_region(message: str) -> str | None:
    match = re.search(r"([가-힣]+동)", message)
    if not match:
        return None
    return match.group(1)


def _extract_role(message: str) -> str | None:
    patterns = [
        r"([가-힣A-Za-z0-9·/\-\s]{1,20}?)\s*\d+\s*명을?\s*(?:구해야|뽑|채용)",
        r"([가-힣A-Za-z0-9·/\-\s]{1,20}?)\s*(?:구해야|뽑아야|채용해야)",
    ]
    stopwords = {"사람", "직원", "알바", "인력"}
    for pattern in patterns:
        match = re.search(pattern, message)
        if not match:
            continue
        candidate = _clean_role(match.group(1))
        if candidate and candidate not in stopwords:
            return candidate
    return None


def _clean_role(value: str) -> str:
    return _clean_short_phrase(value)


def _clean_short_phrase(value: str) -> str:
    cleaned = value.strip(" ,.!?\"'")
    cleaned = re.sub(r"^(그리고|혹시|일단|먼저|나는|제가|내가|우리)\s+", "", cleaned)
    cleaned = re.sub(r".*?[.?!]\s*", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _extract_number_after(text: str, prefix: str, suffix: str) -> float | None:
    pattern = rf"{re.escape(prefix)}(\d+(?:\.\d+)?){re.escape(suffix)}"
    match = re.search(pattern, text)
    if not match:
        return None
    try:
        value = float(match.group(1))
    except ValueError:
        return None
    return int(value) if value.is_integer() else value


def _extract_wage(text: str, prefix: str) -> int | None:
    pattern = rf"{re.escape(prefix)}(\d[\d,]*)원?"
    match = re.search(pattern, text)
    if not match:
        return None
    try:
        return int(match.group(1).replace(",", ""))
    except ValueError:
        return None


def _is_missing(value: object) -> bool:
    return value in (None, "", [], {}, "미정 업종", "unknown", "Unknown")


def _input_analysis_from_context(context: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "business_type",
        "stage",
        "region",
        "budget",
        "operation_type",
        "goal",
        "constraints",
        "role",
    ]
    return {key: context.get(key) for key in keys if key in context}


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _active_playbooks(context: dict[str, Any]) -> list[str]:
    value = context.get("active_playbooks")
    if isinstance(value, list):
        return [str(item) for item in value]
    business_type = context.get("business_type")
    return [str(business_type)] if business_type else []


def _coerce_float(value: object, *, default: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(number, 1.0))


def _log(message: str) -> None:
    print(f"[test_dycho] {message}", file=sys.stderr)


if __name__ == "__main__":
    main()
