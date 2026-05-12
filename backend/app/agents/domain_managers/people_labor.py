import json
from collections.abc import Callable
from typing import Any

from app.agents.base import DomainAgent
from app.agents.subagents.people_labor import (
    contract_insurance_manifest,
    hr_compliance_classification_manifest,
    org_jd_manifest,
    recruiting_sourcing_manifest,
    run_contract_insurance,
    run_hr_compliance_classification,
    run_org_jd,
    run_recruiting_sourcing,
)
from app.agents.subagent_routing_profiles import SUBAGENT_ROUTING_PROFILES
from app.agents.subagent_selector import select_subagents
from app.schemas.agent_contract import (
    AgentConfidence,
    AgentFinding,
    AgentHandoff,
    AgentRunRequest,
    AgentTask,
    AgentRunResponse,
    OrchestrateRequest,
)
from app.services.llm_client import LLMClientError, llm_client


ROUTING_IGNORED_INPUT_FIELDS = {
    "stage",
    "user_message",
    "use_llm",
    "project_id",
    "request_id",
}


class PeopleLaborManager(DomainAgent):
    manager_id = "people_labor"
    supported_agent_ids = {
        "people_labor_org_jd",
        "people_labor_recruiting_sourcing",
        "people_labor_contract_insurance",
        "people_labor_hr_compliance_classification",
    }
    implemented_agent_ids = supported_agent_ids

    _subagent_runners: dict[str, Callable[[AgentRunRequest], AgentRunResponse]] = {
        "people_labor_org_jd": run_org_jd,
        "people_labor_recruiting_sourcing": run_recruiting_sourcing,
        "people_labor_contract_insurance": run_contract_insurance,
        "people_labor_hr_compliance_classification": run_hr_compliance_classification,
    }
    _subagent_manifests: dict[str, dict[str, object]] = {
        "people_labor_org_jd": org_jd_manifest,
        "people_labor_recruiting_sourcing": recruiting_sourcing_manifest,
        "people_labor_contract_insurance": contract_insurance_manifest,
        "people_labor_hr_compliance_classification": hr_compliance_classification_manifest,
    }
    _subagent_names = {
        "people_labor_org_jd": "조직설계·JD 에이전트",
        "people_labor_recruiting_sourcing": "채용전략·소싱 에이전트",
        "people_labor_contract_insurance": "근로계약·4대보험 에이전트",
        "people_labor_hr_compliance_classification": "HR Compliance·근로자성 에이전트",
    }
    _routing_keyword_aliases = {
        "people_labor_org_jd": {
            "인원 구성",
            "최소 인원",
            "인력 구성",
            "필요한 인원",
            "몇명",
            "몇 명",
        },
        "people_labor_recruiting_sourcing": {"어디서", "어떻게 구", "구할 수", "뽑", "모집"},
    }
    _workflow_order = {
        "people_labor_org_jd": 0,
        "people_labor_recruiting_sourcing": 1,
        "people_labor_contract_insurance": 2,
        "people_labor_hr_compliance_classification": 3,
    }
    _contract_specific_keywords = {
        "4대보험",
        "보험",
        "시급",
        "월급",
        "임금",
        "최저임금",
        "주휴",
        "휴게",
        "근무시간",
    }

    def run(self, request: AgentRunRequest) -> AgentRunResponse:
        if request.inputs.get("auto_select_subagents") is True:
            return self._run_auto_selected(request)
        return self._subagent_runners[request.agent_id](request)

    def list_subagent_manifests(self) -> list[dict[str, object]]:
        return [
            self._subagent_manifests[agent_id]
            for agent_id in sorted(self.supported_agent_ids)
        ]

    def get_subagent_manifest(self, agent_id: str) -> dict[str, object]:
        return self._subagent_manifests[agent_id]

    def plan_subagents(
        self,
        request: OrchestrateRequest,
        context: dict[str, Any],
    ) -> list[dict[str, Any]]:
        return select_subagents(
            self.manager_id,
            request,
            context,
            supported_agent_ids=self.supported_agent_ids,
        )

    def plan_subagents_from_message(
        self,
        message: str = "",
        inputs: dict[str, Any] | None = None,
        *,
        use_llm: bool = False,
    ) -> dict[str, object]:
        rule_plan = self._plan_subagents_by_rules(message=message, inputs=inputs or {})
        if not use_llm:
            return rule_plan

        llm_plan = self._plan_subagents_by_llm(
            message=message,
            inputs=inputs or {},
            fallback_plan=rule_plan,
        )
        return llm_plan

    def _plan_subagents_by_rules(
        self, message: str, inputs: dict[str, Any]
    ) -> dict[str, object]:
        route_text = self._build_route_text(message, inputs)
        scored_agents: list[tuple[str, int, list[str]]] = []
        for agent_id, profile in self._routing_profiles().items():
            raw_keywords = profile.get("keywords", [])
            keywords = (
                [str(keyword).lower() for keyword in raw_keywords]
                if isinstance(raw_keywords, list)
                else []
            )
            keywords.extend(
                keyword.lower()
                for keyword in self._routing_keyword_aliases.get(agent_id, set())
            )
            matched_keywords = [
                keyword for keyword in keywords if keyword and keyword in route_text
            ]
            input_score = self._score_input_fields(
                agent_id=agent_id,
                profile=profile,
                inputs=inputs,
                matched_keywords=matched_keywords,
            )
            score = len(matched_keywords) + input_score
            if score > 0:
                scored_agents.append((agent_id, score, matched_keywords))

        selected_agents = self._select_agents_in_workflow_order(
            route_text=route_text,
            scored_agents=scored_agents,
        )

        if not selected_agents:
            reason = "인력·조직·노무 도메인에 해당하는 라우팅 키워드나 입력 필드가 없어 선택된 서브에이전트가 없습니다."
            confidence = 0.0
        else:
            matched_summary = [
                f"{agent_id}: {', '.join(matches) if matches else '입력 필드 매칭'}"
                for agent_id, _score, matches in scored_agents
            ]
            reason = "규칙 기반 라우팅으로 선택했습니다. " + " / ".join(matched_summary)
            confidence = min(0.9, 0.55 + 0.1 * len(selected_agents))

        return {
            "routing_mode": "rules",
            "selected_agents": selected_agents,
            "reason": reason,
            "confidence": confidence,
        }

    def _plan_subagents_by_llm(
        self,
        message: str,
        inputs: dict[str, Any],
        fallback_plan: dict[str, object],
    ) -> dict[str, object]:
        profiles = list(self._routing_profiles().values())
        system_prompt = (
            "너는 인력·조직·노무 도메인 매니저다. "
            "사용자 질문과 입력값을 보고 호출할 서브에이전트를 고른다. "
            "반드시 제공된 routing profile 목록 안의 agent_id만 사용한다. "
            "JSON만 반환한다."
        )
        user_prompt = (
            "[사용자 질문]\n"
            f"{message or '미입력'}\n\n"
            "[현재 입력]\n"
            f"{json.dumps(inputs, ensure_ascii=False)}\n\n"
            "[사용 가능한 서브에이전트 routing profile]\n"
            f"{json.dumps(profiles, ensure_ascii=False, indent=2)}\n\n"
            "다음 JSON 형식으로만 답해라.\n"
            "{\n"
            '  "selected_agents": ["people_labor_org_jd"],\n'
            '  "reason": "선택 이유",\n'
            '  "confidence": 0.0\n'
            "}\n"
            "복합 질문이면 필요한 에이전트를 실행 순서대로 여러 개 선택해라. "
            "인력·조직·노무 도메인 질문이 아니면 selected_agents는 빈 배열 []로 반환해라."
        )
        try:
            result = llm_client.complete(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
            raw_plan = self._parse_llm_plan(result.content)
            selected_agents = self._filter_supported_agent_ids(
                raw_plan.get("selected_agents", [])
            )
            confidence = self._coerce_confidence(raw_plan.get("confidence"))
            return {
                "routing_mode": "llm",
                "selected_agents": selected_agents,
                "reason": str(
                    raw_plan.get("reason")
                    or "LLM이 routing profile 기반으로 선택했습니다."
                ),
                "confidence": confidence,
            }
        except (LLMClientError, ValueError, json.JSONDecodeError, TypeError) as exc:
            return {
                **fallback_plan,
                "routing_mode": "rules_fallback",
                "reason": f"{fallback_plan['reason']} LLM 라우팅 실패로 fallback했습니다. 실패 원인: {exc}",
            }


    def _plan_auto_selected_agents(
        self, request: AgentRunRequest, message: str
    ) -> dict[str, object]:
        context = dict(request.inputs)
        context.setdefault("business_type", request.business_type)
        context.setdefault("stage", request.stage)
        context.setdefault("region", request.region)
        context.setdefault("budget", request.budget)
        orchestration_request = OrchestrateRequest(
            project_id=request.project_id,
            message=message,
            context=context,
            manager_id_overrides=[self.manager_id],
        )
        planned_subagents = self.plan_subagents(orchestration_request, context)
        selected_agents = [
            str(item.get("agent_id"))
            for item in planned_subagents
            if item.get("agent_id") in self.supported_agent_ids
        ]
        if selected_agents:
            reason = "plan_subagents 결과를 기준으로 통합 실행했습니다. " + " / ".join(
                str(item.get("reason") or item.get("agent_id"))
                for item in planned_subagents
                if item.get("agent_id") in selected_agents
            )
        else:
            reason = "plan_subagents 결과 실행할 서브에이전트가 없습니다."
        return {
            "routing_mode": "plan_subagents",
            "selected_agents": selected_agents,
            "reason": reason,
            "confidence": 0.75 if selected_agents else 0.0,
        }

    def _build_route_text(self, message: str, inputs: dict[str, Any]) -> str:
        values = [message]
        for value in inputs.values():
            if isinstance(value, list):
                values.extend(str(item) for item in value)
            elif isinstance(value, dict):
                values.append(json.dumps(value, ensure_ascii=False))
            else:
                values.append(str(value))
        return " ".join(values).lower()

    def _score_input_fields(
        self,
        agent_id: str,
        profile: dict[str, object],
        inputs: dict[str, Any],
        matched_keywords: list[str],
    ) -> int:
        if (
            agent_id == "people_labor_hr_compliance_classification"
            and not matched_keywords
        ):
            return 0
        score = 0
        input_key_by_profile_key = {
            "business_types": "business_type",
            "operation_types": "operation_type",
            "stages": "stage",
            "goals": "goal",
            "constraints": "constraints",
        }
        for key, input_key in input_key_by_profile_key.items():
            values = profile.get(key, [])
            if not isinstance(values, list):
                continue
            input_value = inputs.get(input_key)
            if isinstance(input_value, list):
                if any(str(item) in values for item in input_value):
                    score += 1
            elif input_value is not None and str(input_value) in values:
                score += 1
        meaningful_fields = [
            field
            for field in inputs
            if field not in ROUTING_IGNORED_INPUT_FIELDS
            and field in {"role", "employment_type", "worker_type", "weekly_hours"}
        ]
        return score + min(len(meaningful_fields), 1)

    def _parse_llm_plan(self, content: str) -> dict[str, Any]:
        stripped = content.strip()
        if stripped.startswith("```"):
            stripped = stripped.strip("`")
            if stripped.startswith("json"):
                stripped = stripped[4:].strip()
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start == -1 or end == -1 or end < start:
            raise ValueError("LLM response did not contain JSON object")
        parsed = json.loads(stripped[start : end + 1])
        if not isinstance(parsed, dict):
            raise ValueError("LLM plan JSON is not an object")
        return parsed

    def _filter_supported_agent_ids(self, agent_ids: object) -> list[str]:
        if not isinstance(agent_ids, list):
            return []
        selected: list[str] = []
        for agent_id in agent_ids:
            if not isinstance(agent_id, str):
                continue
            if agent_id not in self.supported_agent_ids:
                continue
            if agent_id not in selected:
                selected.append(agent_id)
        return selected

    def _coerce_confidence(self, value: object) -> float:
        try:
            confidence = float(str(value))
        except (TypeError, ValueError):
            return 0.7
        return max(0.0, min(1.0, confidence))

    def _select_agents_in_workflow_order(
        self,
        route_text: str,
        scored_agents: list[tuple[str, int, list[str]]],
    ) -> list[str]:
        selected = [agent_id for agent_id, _score, _matches in scored_agents]

        if (
            "people_labor_hr_compliance_classification" in selected
            and "people_labor_contract_insurance" in selected
            and not any(
                keyword in route_text for keyword in self._contract_specific_keywords
            )
        ):
            selected.remove("people_labor_contract_insurance")

        return sorted(
            selected,
            key=lambda agent_id: self._workflow_order.get(agent_id, 99),
        )

    def _routing_profiles(self) -> dict[str, dict[str, object]]:
        return {
            agent_id: dict(SUBAGENT_ROUTING_PROFILES[agent_id])
            for agent_id in self.supported_agent_ids
        }

    def _run_auto_selected(self, request: AgentRunRequest) -> AgentRunResponse:
        message = str(
            request.inputs.get("original_message")
            or request.inputs.get("user_message")
            or request.inputs.get("message")
            or ""
        )
        plan = self._plan_auto_selected_agents(request, message)
        selected_agents = self._filter_supported_agent_ids(
            plan.get("selected_agents", [])
        )

        responses: list[tuple[str, AgentRunResponse]] = []
        for agent_id in selected_agents:
            runner = self._subagent_runners.get(agent_id)
            if runner is None:
                continue
            child_request = self._build_auto_subagent_request(
                parent=request,
                agent_id=agent_id,
                sequence=len(responses) + 1,
            )
            responses.append((agent_id, runner(child_request)))

        response_kwargs: dict[str, Any] = {
            "request_id": request.request_id,
            "agent": "인력·조직·노무 매니저",
            "status": self._aggregate_status(responses),
            "summary": self._aggregate_summary(plan, responses),
            "findings": self._prefix_findings(responses),
            "risks": [risk for _agent_id, response in responses for risk in response.risks],
            "next_actions": [
                action
                for _agent_id, response in responses
                for action in response.next_actions
            ],
            "evidence": [
                evidence
                for _agent_id, response in responses
                for evidence in response.evidence
            ],
            "confidence": AgentConfidence(
                score=self._aggregate_confidence(plan, responses),
                reason=str(plan.get("reason") or "자동 선택된 서브에이전트 결과를 통합했습니다."),
            ),
            "handoff": AgentHandoff(
                suggested_next_manager="people_labor",
                suggested_next_agent="",
                reason="인력·조직·노무 매니저가 선택한 서브에이전트 결과를 통합했습니다.",
            ),
        }
        if "artifacts" in AgentRunResponse.model_fields:
            response_kwargs["artifacts"] = self._aggregate_artifacts(plan, responses)
        return AgentRunResponse(**response_kwargs)

    def _build_auto_subagent_request(
        self,
        parent: AgentRunRequest,
        agent_id: str,
        sequence: int,
    ) -> AgentRunRequest:
        manifest = self._subagent_manifests.get(agent_id, {})
        base_task = parent.task or AgentTask(
            domain="인력·조직·노무",
            manager="인력·조직·노무 매니저",
            agent="인력·조직·노무 매니저",
            objective="인력·조직·노무 세부 검토",
        )
        task = base_task.model_copy(
            update={
                "agent": str(manifest.get("name") or agent_id),
                "objective": str(
                    manifest.get("objective")
                    or base_task.objective
                    or "인력·조직·노무 세부 검토"
                ),
            }
        )
        child_inputs = dict(parent.inputs)
        child_inputs["auto_select_subagents"] = False
        child_inputs.setdefault("original_message", parent.inputs.get("original_message"))
        child_inputs.setdefault("objective", task.objective)
        return parent.model_copy(
            update={
                "request_id": f"{parent.request_id}_{sequence:02d}_{agent_id}",
                "manager_id": self.manager_id,
                "agent_id": agent_id,
                "task": task,
                "inputs": child_inputs,
            }
        )

    def _prefix_findings(
        self,
        responses: list[tuple[str, AgentRunResponse]],
    ) -> list[AgentFinding]:
        findings: list[AgentFinding] = []
        for agent_id, response in responses:
            agent_name = self._subagent_names.get(agent_id, response.agent)
            for finding in response.findings:
                findings.append(
                    finding.model_copy(update={"title": f"{agent_name}: {finding.title}"})
                )
        return findings

    def _aggregate_summary(
        self,
        plan: dict[str, object],
        responses: list[tuple[str, AgentRunResponse]],
    ) -> str:
        if not responses:
            reason = str(plan.get("reason") or "선택된 서브에이전트가 없습니다.")
            return f"인력·조직·노무 매니저가 실행할 서브에이전트를 찾지 못했습니다. {reason}"
        summaries = [response.summary for _agent_id, response in responses]
        return "인력·조직·노무 매니저가 선택한 서브에이전트 결과를 통합했습니다. " + " / ".join(summaries)

    def _aggregate_status(
        self,
        responses: list[tuple[str, AgentRunResponse]],
    ) -> str:
        if not responses:
            return "needs_more_input"
        statuses = [response.status for _agent_id, response in responses]
        for status in ("needs_expert_review", "needs_more_input", "failed"):
            if status in statuses:
                return status
        return "completed"

    def _aggregate_confidence(
        self,
        plan: dict[str, object],
        responses: list[tuple[str, AgentRunResponse]],
    ) -> float:
        scores = [response.confidence.score for _agent_id, response in responses]
        if scores:
            return round(sum(scores) / len(scores), 2)
        return self._coerce_confidence(plan.get("confidence"))

    def _aggregate_artifacts(
        self,
        plan: dict[str, object],
        responses: list[tuple[str, AgentRunResponse]],
    ) -> dict[str, object]:
        return {
            "routing_plan": plan,
            "subagent_artifacts": {
                self._subagent_names.get(agent_id, response.agent): response.model_dump(
                    mode="json"
                )
                for agent_id, response in responses
            },
        }

