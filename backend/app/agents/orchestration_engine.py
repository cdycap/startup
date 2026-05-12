import contextvars
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

from fastapi import HTTPException

from app.agents.input_analyzer import analyze_input
from app.agents.manager_dependency_graph import (
    compute_manager_waves,
    get_upstream_managers,
)
from app.agents.orchestrator import build_orchestration_plan_from_analysis
from app.agents.runner import run_agent
from app.core.runtime_logs import (
    attach_run_log_collector,
    detach_run_log_collector,
    push_run_log,
)
from app.services.orchestration_archive import archive_run
from app.schemas.agent_contract import AgentRunRequest, OrchestrateRequest
from app.schemas.agent_contract import AgentRunResponse
from app.schemas.orchestration import (
    OrchestrationRunLog,
    OrchestrationRunRequest,
    OrchestrationRunResponse,
    OrchestrationRunStep,
    StartupInputAnalysis,
    StepExecutionStatus,
    SubagentMonitor,
)


_MAX_STEP_EXECUTION_WORKERS = 8


def run_orchestration(request: OrchestrationRunRequest) -> OrchestrationRunResponse:
    run_id = f"run_{uuid4().hex[:12]}"
    collector: list[dict[str, Any]] = []
    token = attach_run_log_collector(collector)
    try:
        push_run_log(
            source="input_analyzer",
            message="사용자 입력 구조화 시작",
            level="info",
            category="input_analyzer",
            payload={
                "user_message": request.message,
                "context": request.context,
                "manager_id_overrides": request.manager_id_overrides,
            },
        )
        orchestrate_request = OrchestrateRequest(
            project_id=request.project_id,
            message=request.message,
            context=request.context,
            manager_id_overrides=request.manager_id_overrides,
        )
        analysis = analyze_input(orchestrate_request)
        push_run_log(
            source="input_analyzer",
            message=(
                f"입력 분석 완료: business_type={analysis.business_type}, "
                f"stage={analysis.stage}, region={analysis.region or 'unknown'}"
            ),
            level="success",
            category="input_analyzer",
            payload=analysis.model_dump(),
        )
        plan = build_orchestration_plan_from_analysis(orchestrate_request, analysis)
        if plan.get("requires_input"):
            message = str(plan.get("required_input_message", "추가 입력이 필요합니다."))
            push_run_log(
                source="orchestrator",
                message=message,
                level="warning",
                category="manager_selection",
                payload={
                    "missing_required_fields": plan.get("missing_required_fields", []),
                },
            )
            return OrchestrationRunResponse(
                run_id=run_id,
                project_id=request.project_id,
                input_analysis=analysis,
                plan=plan,
                steps=[],
                logs=_collector_to_logs(collector),
                final_summary=message,
            )

        push_run_log(
            source="orchestrator",
            message=(
                f"도메인 매니저 {len(plan['selected_manager_ids'])}개 선택, "
                f"실행 후보 task {len(plan['tasks'])}개 생성 "
                f"(selection={plan.get('manager_selection_source', 'unknown')}, "
                "manager_plans=parallel)"
            ),
            level="success",
            category="manager_selection",
            payload={
                "selected_manager_ids": plan["selected_manager_ids"],
                "candidate_manager_ids": plan.get("candidate_manager_ids", []),
                "auto_included_manager_ids": plan.get("auto_included_manager_ids", []),
                "user_selected_manager_ids": plan.get("user_selected_manager_ids", []),
                "manager_selection_source": plan.get("manager_selection_source"),
                "manager_scores": plan.get("manager_scores", []),
            },
        )
        for note in plan.get("manager_selection_notes", [])[:3]:
            push_run_log(
                source="manager_selector",
                message=str(note),
                level="info",
                category="manager_selection",
            )

        steps = _build_steps(plan)
        if request.execute:
            _execute_steps(request, analysis, steps)
        else:
            push_run_log(
                source="engine",
                message="execute=false 요청으로 실행 없이 계획만 반환",
                level="warning",
                category="engine",
            )

        response = OrchestrationRunResponse(
            run_id=run_id,
            project_id=request.project_id,
            input_analysis=analysis,
            plan=plan,
            steps=steps,
            logs=_collector_to_logs(collector),
            final_summary=_build_final_summary(steps),
        )
        saved_path = archive_run(request, response)
        if saved_path is not None:
            push_run_log(
                source="archive",
                message=f"실행 결과를 저장했습니다: {saved_path.name}",
                level="info",
                category="engine",
                payload={"path": str(saved_path)},
            )
            response.logs = _collector_to_logs(collector)
        return response
    finally:
        detach_run_log_collector(token)


def _collector_to_logs(collector: list[dict[str, Any]]) -> list[OrchestrationRunLog]:
    return [OrchestrationRunLog(**entry) for entry in collector]


def _build_steps(plan: dict) -> list[OrchestrationRunStep]:
    """매니저 단위로 step을 생성한다.

    오케스트레이터는 매니저만 실행하고, 매니저가 자기 안 서브에이전트를 통제한다.
    서브에이전트는 step.subagent_monitors에 관찰용 메타로만 노출된다.
    """
    steps = []
    order = 1
    for manager_plan in plan["manager_plans"]:
        manager_id = manager_plan["manager_id"]
        selected_subagents = manager_plan.get("selected_subagents", [])
        manager_status = _aggregate_manager_status(
            manager_plan.get("implementation_status"),
            selected_subagents,
        )
        execution_status: StepExecutionStatus = (
            "planned" if manager_status == "implemented" else "not_implemented"
        )
        subagent_monitors = [
            SubagentMonitor(
                agent_id=subagent["agent_id"],
                objective=subagent.get("objective", ""),
                reason=subagent.get("reason", ""),
                implementation_status=subagent.get(
                    "implementation_status", "not_implemented"
                ),
                in_plan=True,
            )
            for subagent in selected_subagents
        ]
        steps.append(
            OrchestrationRunStep(
                order=order,
                manager_id=manager_id,
                objective=manager_plan.get("manager_summary")
                or f"{manager_id} 도메인 매니저 종합 실행",
                reason=manager_plan.get("reason", ""),
                implementation_status=manager_status,
                execution_status=execution_status,
                subagent_monitors=subagent_monitors,
            )
        )
        order += 1
    return steps


def _aggregate_manager_status(
    explicit_status: str | None, selected_subagents: list[dict]
) -> str:
    """매니저 step의 implementation_status를 결정한다.

    plan에 명시 값이 있으면 그대로 쓰고, 없으면 서브에이전트 중 하나라도
    구현되어 있으면 implemented로 본다.
    """
    if explicit_status in {"implemented", "not_implemented", "stub"}:
        return explicit_status
    statuses = [
        subagent.get("implementation_status") for subagent in selected_subagents
    ]
    if "implemented" in statuses:
        return "implemented"
    return "not_implemented"


def _execute_steps(
    request: OrchestrationRunRequest,
    analysis: StartupInputAnalysis,
    steps: list[OrchestrationRunStep],
) -> None:
    selected_manager_ids = _ordered_unique([step.manager_id for step in steps])
    waves = compute_manager_waves(selected_manager_ids)
    if len(waves) > 1:
        wave_summary = " | ".join(
            f"wave{idx + 1}={','.join(wave)}" for idx, wave in enumerate(waves)
        )
        push_run_log(
            source="engine",
            message=f"매니저 의존성 적용으로 {len(waves)}개 wave로 분할: {wave_summary}",
            level="info",
            category="engine",
            payload={"waves": waves},
        )

    steps_by_manager: dict[str, list[OrchestrationRunStep]] = defaultdict(list)
    for step in steps:
        steps_by_manager[step.manager_id].append(step)

    completed_results: dict[str, list[OrchestrationRunStep]] = {}
    for wave_index, wave_manager_ids in enumerate(waves):
        wave_steps = [
            step
            for manager_id in wave_manager_ids
            for step in steps_by_manager[manager_id]
        ]
        runnable_steps = _prepare_runnable_steps(wave_steps)
        if not runnable_steps:
            for manager_id in wave_manager_ids:
                completed_results.setdefault(manager_id, [])
            continue

        if len(waves) > 1:
            push_run_log(
                source="engine",
                message=(
                    f"wave{wave_index + 1} 시작: "
                    f"매니저 {len(wave_manager_ids)}개, 실행 step {len(runnable_steps)}개"
                ),
                level="info",
                category="engine",
                payload={
                    "wave_index": wave_index + 1,
                    "manager_ids": wave_manager_ids,
                    "step_count": len(runnable_steps),
                },
            )

        push_run_log(
            source="engine",
            message=f"구현된 서브에이전트 {len(runnable_steps)}개를 병렬 실행",
            level="info",
            category="engine",
        )
        worker_count = min(len(runnable_steps), _MAX_STEP_EXECUTION_WORKERS)
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = [
                executor.submit(
                    contextvars.copy_context().run,
                    _execute_implemented_step,
                    request,
                    analysis,
                    step,
                    completed_results,
                )
                for step in runnable_steps
            ]
            for future in futures:
                future.result()

        for manager_id in wave_manager_ids:
            completed_results[manager_id] = list(steps_by_manager[manager_id])


def _prepare_runnable_steps(
    wave_steps: list[OrchestrationRunStep],
) -> list[OrchestrationRunStep]:
    runnable_steps: list[OrchestrationRunStep] = []
    for step in wave_steps:
        if step.implementation_status != "implemented":
            step.execution_status = "skipped"
            push_run_log(
                source=step.manager_id,
                message=f"매니저 구현 상태가 {step.implementation_status}이므로 실행을 건너뜀",
                level="warning",
                category="manager_input",
                payload={
                    "manager_id": step.manager_id,
                    "implementation_status": step.implementation_status,
                },
            )
            continue

        step.execution_status = "running"
        push_run_log(
            source=step.manager_id,
            message="매니저 통합 실행 시작",
            level="info",
            category="manager_input",
            payload={
                "manager_id": step.manager_id,
                "objective": step.objective,
                "reason": step.reason,
                "planned_subagent_ids": [
                    monitor.agent_id for monitor in step.subagent_monitors
                ],
            },
        )
        runnable_steps.append(step)
    return runnable_steps


def _ordered_unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    unique_items: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        unique_items.append(item)
    return unique_items


def _execute_implemented_step(
    request: OrchestrationRunRequest,
    analysis: StartupInputAnalysis,
    step: OrchestrationRunStep,
    completed_results: dict[str, list[OrchestrationRunStep]],
) -> None:
    """매니저 단위로 한 번만 호출한다.

    `auto_select_subagents=True`로 매니저 통합 모드(`_run_auto_selected`)를
    트리거하고, 매니저가 자기 안 서브에이전트를 직접 통제·실행·종합한다.
    """
    inputs = _build_agent_inputs(request, analysis, step, completed_results)
    inputs["auto_select_subagents"] = True

    placeholder_agent_id = (
        step.subagent_monitors[0].agent_id
        if step.subagent_monitors
        else step.manager_id
    )
    agent_request = AgentRunRequest(
        request_id=f"{step.order}_{step.manager_id}",
        project_id=request.project_id,
        business_type=analysis.business_type,
        stage=analysis.stage,
        region=analysis.region,
        budget=analysis.budget,
        active_playbooks=[]
        if analysis.business_type == "general"
        else [analysis.business_type],
        manager_id=step.manager_id,
        agent_id=placeholder_agent_id,
        inputs=inputs,
    )
    push_run_log(
        source=step.manager_id,
        message=f"{step.manager_id} 매니저 통합 호출 입력",
        level="info",
        category="manager_input",
        payload=agent_request.model_dump(),
    )

    started_at = time.monotonic()
    try:
        result = run_agent(agent_request)
    except HTTPException as exc:
        duration_ms = int((time.monotonic() - started_at) * 1000)
        step.execution_status = "failed"
        step.error = str(exc.detail)
        push_run_log(
            source=step.manager_id,
            message=f"매니저 실행 실패: {exc.detail}",
            level="error",
            category="manager_output",
            duration_ms=duration_ms,
            payload={
                "manager_id": step.manager_id,
                "status_code": exc.status_code,
                "detail": str(exc.detail),
            },
        )
        return

    duration_ms = int((time.monotonic() - started_at) * 1000)
    step.result = result
    step.execution_status = "completed"
    _update_subagent_monitors(step, result)

    push_run_log(
        source=step.manager_id,
        message=f"{step.manager_id} 매니저 통합 응답",
        level="success",
        category="manager_output",
        duration_ms=duration_ms,
        payload=result.model_dump(),
    )


def _update_subagent_monitors(
    step: OrchestrationRunStep, response: AgentRunResponse
) -> None:
    """매니저 응답을 파싱해 서브에이전트별 모니터 정보를 갱신한다.

    매니저는 `_aggregate_responses`에서 `artifacts.subagent_artifacts`(키=서브에이전트 한국어 이름)와
    `findings`의 prefix(`"{agent_name}: title"`)로 서브에이전트별 결과를 보존한다.
    이 정보를 step.subagent_monitors에 반영한다.

    매니저 코드는 수정하지 않으므로, 정확한 매칭은 registry의 agent_id↔name 매핑에 의존한다.
    """
    artifacts = response.artifacts or {}
    subagent_artifacts = (
        artifacts.get("subagent_artifacts") if isinstance(artifacts, dict) else None
    ) or {}
    artifact_keys = list(subagent_artifacts.keys())

    finding_counts: dict[str, int] = {}
    for finding in response.findings:
        title = finding.title or ""
        if ":" in title:
            agent_name = title.split(":", 1)[0].strip()
            if agent_name:
                finding_counts[agent_name] = finding_counts.get(agent_name, 0) + 1

    name_lookup = _subagent_name_lookup()
    for monitor in step.subagent_monitors:
        canonical_names = name_lookup.get(monitor.agent_id, set())
        candidate_names = canonical_names | {monitor.agent_id}
        matched_artifact_key = next(
            (key for key in artifact_keys if key in candidate_names),
            None,
        )
        matched_finding_keys = [
            key for key in finding_counts.keys() if key in candidate_names
        ]
        monitor.has_artifact = matched_artifact_key is not None
        monitor.finding_count = sum(
            finding_counts[key] for key in matched_finding_keys
        )
        monitor.executed = monitor.has_artifact or monitor.finding_count > 0
        if not monitor.executed and monitor.implementation_status != "implemented":
            monitor.note = "매니저 plan에 포함됐으나 구현 상태가 implemented가 아니라 매니저 통합 실행에서 건너뛴 것으로 보입니다."
        elif not monitor.executed:
            monitor.note = "매니저 plan에 포함됐으나 응답 artifacts/findings에서 흔적이 발견되지 않았습니다."
        else:
            monitor.note = ""


_SUBAGENT_NAME_LOOKUP_CACHE: dict[str, set[str]] | None = None


def _subagent_name_lookup() -> dict[str, set[str]]:
    """agent_id → 매니저 응답에서 식별 가능한 후보 이름 집합을 반환한다.

    매니저들은 응답 시 서브에이전트의 한국어 이름(`response.agent`)을 사용한다.
    registry에 등록된 name을 기준으로 매핑을 만든다.
    """
    global _SUBAGENT_NAME_LOOKUP_CACHE
    if _SUBAGENT_NAME_LOOKUP_CACHE is not None:
        return _SUBAGENT_NAME_LOOKUP_CACHE

    from app.agents.registry import SUBAGENTS

    lookup: dict[str, set[str]] = {}
    for entry in SUBAGENTS:
        agent_id = entry.get("id")
        if not agent_id:
            continue
        names: set[str] = {agent_id}
        name = entry.get("name")
        if name:
            names.add(name)
        lookup[agent_id] = names
    _SUBAGENT_NAME_LOOKUP_CACHE = lookup
    return lookup


def _build_agent_inputs(
    request: OrchestrationRunRequest,
    analysis: StartupInputAnalysis,
    step: OrchestrationRunStep,
    completed_results: dict[str, list[OrchestrationRunStep]] | None = None,
) -> dict:
    inputs = {
        **request.context,
        "original_message": request.message,
        "input_analysis": analysis.model_dump(),
        "objective": step.objective,
        "reason": step.reason,
        "business_type": analysis.business_type,
        "operation_type": analysis.operation_type,
    }
    inputs.setdefault("problem", request.message)
    inputs.setdefault("target_customer", "초기 타깃 고객")
    handoff_context = _build_handoff_context(step.manager_id, completed_results or {})
    if handoff_context["previous_manager_results"]:
        inputs["previous_manager_results"] = handoff_context["previous_manager_results"]
        inputs["upstream_handoffs"] = handoff_context["upstream_handoffs"]
    return inputs


def _build_handoff_context(
    current_manager_id: str,
    completed_results: dict[str, list[OrchestrationRunStep]],
) -> dict[str, Any]:
    previous_manager_results: dict[str, list[dict[str, Any]]] = {}
    upstream_handoffs: list[dict[str, Any]] = []
    for upstream_manager_id in get_upstream_managers(current_manager_id):
        upstream_steps = completed_results.get(upstream_manager_id, [])
        previous_manager_results[upstream_manager_id] = [
            _summarize_step_for_handoff(step) for step in upstream_steps
        ]
        for step in upstream_steps:
            if step.result is None:
                continue
            handoff = step.result.handoff
            if handoff.suggested_next_manager or handoff.suggested_next_agent:
                upstream_handoffs.append(
                    {
                        "from_manager_id": upstream_manager_id,
                        "suggested_next_manager": handoff.suggested_next_manager,
                        "suggested_next_agent": handoff.suggested_next_agent,
                        "reason": handoff.reason,
                    }
                )
    return {
        "previous_manager_results": previous_manager_results,
        "upstream_handoffs": upstream_handoffs,
    }


def _summarize_step_for_handoff(step: OrchestrationRunStep) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "manager_id": step.manager_id,
        "execution_status": step.execution_status,
        "subagent_monitors": [
            monitor.model_dump() for monitor in step.subagent_monitors
        ],
    }
    if step.result is None:
        return summary
    summary["status"] = step.result.status
    summary["summary"] = step.result.summary
    summary["findings"] = [finding.model_dump() for finding in step.result.findings]
    summary["risks"] = [risk.model_dump() for risk in step.result.risks]
    summary["next_actions"] = [
        action.model_dump() for action in step.result.next_actions
    ]
    summary["confidence"] = step.result.confidence.model_dump()
    summary["handoff"] = step.result.handoff.model_dump()
    return summary


def _build_final_summary(steps: list[OrchestrationRunStep]) -> str:
    completed = [step for step in steps if step.execution_status == "completed"]
    skipped = [step for step in steps if step.execution_status == "skipped"]
    failed = [step for step in steps if step.execution_status == "failed"]
    return (
        f"실행 완료 {len(completed)}개, 미구현/건너뜀 {len(skipped)}개, "
        f"실패 {len(failed)}개입니다."
    )
