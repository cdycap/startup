import json
from collections.abc import Callable
from typing import Any

from app.agents.base import DomainAgent
from app.agents.subagents.marketing_gtm import (
    brand_identity_manifest,
    content_seo_manifest,
    growth_crm_manifest,
    performance_marketing_manifest,
    run_brand_identity,
    run_content_seo,
    run_growth_crm,
    run_performance_marketing,
    run_strategy,
    strategy_manifest,
)
from app.agents.subagent_routing_profiles import SUBAGENT_ROUTING_PROFILES
from app.agents.subagent_selector import select_subagents
from app.schemas.agent_contract import (
    AgentConfidence,
    AgentFinding,
    AgentHandoff,
    AgentRunRequest,
    AgentRunResponse,
    AgentTask,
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


class MarketingGtmManager(DomainAgent):
    manager_id = "marketing_gtm"
    supported_agent_ids = {
        "marketing_gtm_strategy",
        "marketing_gtm_brand_identity",
        "marketing_gtm_performance_marketing",
        "marketing_gtm_content_seo",
        "marketing_gtm_growth_crm",
    }
    implemented_agent_ids = supported_agent_ids

    _subagent_runners: dict[str, Callable[[AgentRunRequest], AgentRunResponse]] = {
        "marketing_gtm_strategy": run_strategy,
        "marketing_gtm_brand_identity": run_brand_identity,
        "marketing_gtm_performance_marketing": run_performance_marketing,
        "marketing_gtm_content_seo": run_content_seo,
        "marketing_gtm_growth_crm": run_growth_crm,
    }
    _subagent_manifests: dict[str, dict[str, object]] = {
        "marketing_gtm_strategy": strategy_manifest,
        "marketing_gtm_brand_identity": brand_identity_manifest,
        "marketing_gtm_performance_marketing": performance_marketing_manifest,
        "marketing_gtm_content_seo": content_seo_manifest,
        "marketing_gtm_growth_crm": growth_crm_manifest,
    }
    _subagent_names = {
        "marketing_gtm_strategy": "GTM Strategy 에이전트",
        "marketing_gtm_brand_identity": "Brand Identity 에이전트",
        "marketing_gtm_performance_marketing": "Performance Marketing 에이전트",
        "marketing_gtm_content_seo": "Content & SEO 에이전트",
        "marketing_gtm_growth_crm": "Growth & CRM 에이전트",
    }
    _workflow_order = {
        "marketing_gtm_strategy": 0,
        "marketing_gtm_brand_identity": 1,
        "marketing_gtm_performance_marketing": 2,
        "marketing_gtm_content_seo": 3,
        "marketing_gtm_growth_crm": 4,
    }
    _meaningful_input_fields_by_agent = {
        "marketing_gtm_strategy": {
            "budget",
            "channel",
            "launch_goal",
            "monthly_marketing_budget",
            "offer",
            "sales_model",
            "target_customer",
            "traction_goal",
        },
        "marketing_gtm_brand_identity": {
            "brand_name",
            "brand_values",
            "competitors",
            "differentiation",
            "offer",
            "problem",
            "target_customer",
            "tone",
        },
        "marketing_gtm_performance_marketing": {
            "average_order_value",
            "channel",
            "conversion_goal",
            "experiment_duration_days",
            "gross_margin_rate",
            "landing_page_status",
            "monthly_ad_budget",
            "target_cac",
            "target_customer",
            "tracking_events",
        },
        "marketing_gtm_content_seo": {
            "active_playbooks",
            "cadence",
            "channel",
            "content_topic",
            "conversion_goal",
            "keyword",
            "offer",
            "target_customer",
        },
        "marketing_gtm_growth_crm": {
            "consent_status",
            "coupon_offer",
            "crm_channel",
            "customer_segment",
            "funnel_stage",
            "message_timing",
            "personal_data_used",
            "retention_goal",
            "review_goal",
        },
    }

    def run(self, request: AgentRunRequest) -> AgentRunResponse:
        if request.inputs.get("auto_select_subagents") is True:
            return self._run_auto_selected(request)
        handler = self._subagent_runners.get(request.agent_id)
        if handler is None:
            return self._blocked_unknown_agent(request)
        return handler(request)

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
        return self._plan_subagents_by_llm(
            message=message,
            inputs=inputs or {},
            fallback_plan=rule_plan,
        )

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
            matched_keywords = [
                keyword for keyword in keywords if keyword and keyword in route_text
            ]
            input_score = self._score_input_fields(profile, inputs)
            score = len(matched_keywords) + input_score
            if score > 0:
                scored_agents.append((agent_id, score, matched_keywords))

        selected_agents = sorted(
            [agent_id for agent_id, _score, _matches in scored_agents],
            key=lambda agent_id: self._workflow_order.get(agent_id, 99),
        )
        if not selected_agents:
            reason = "마케팅·브랜드·GTM 도메인에 해당하는 라우팅 키워드나 입력 필드가 없어 선택된 서브에이전트가 없습니다."
            confidence = 0.0
        else:
            matched_summary = [
                f"{agent_id}: {', '.join(matches) if matches else '입력 필드 매칭'}"
                for agent_id, _score, matches in scored_agents
            ]
            reason = "규칙 기반 라우팅으로 선택했습니다. " + " / ".join(matched_summary)
            confidence = min(0.9, 0.55 + 0.08 * len(selected_agents))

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
            "너는 마케팅·브랜드·GTM 도메인 매니저다. "
            "사용자 질문과 입력값을 보고 호출할 서브에이전트를 고른다. "
            "반드시 제공된 routing profile 목록 안의 agent_id만 사용한다. JSON만 반환한다."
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
            '  "selected_agents": ["marketing_gtm_strategy"],\n'
            '  "reason": "선택 이유",\n'
            '  "confidence": 0.0\n'
            "}\n"
            "복합 질문이면 필요한 에이전트를 실행 순서대로 여러 개 선택해라. "
            "마케팅·브랜드·GTM 도메인 질문이 아니면 selected_agents는 빈 배열 []로 반환해라."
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
            return {
                "routing_mode": "llm",
                "selected_agents": selected_agents,
                "reason": str(
                    raw_plan.get("reason")
                    or "LLM이 routing profile 기반으로 선택했습니다."
                ),
                "confidence": self._coerce_confidence(raw_plan.get("confidence")),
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
        self, profile: dict[str, object], inputs: dict[str, Any]
    ) -> int:
        input_key_by_profile_key = {
            "business_types": "business_type",
            "operation_types": "operation_type",
            "stages": "stage",
            "goals": "goal",
            "constraints": "constraints",
        }
        score = 0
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
        agent_id = str(profile.get("agent_id") or "")
        profile_input_fields = self._meaningful_input_fields_by_agent.get(
            agent_id, set()
        )
        meaningful_fields = [
            field
            for field in inputs
            if field not in ROUTING_IGNORED_INPUT_FIELDS
            and field in profile_input_fields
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

    def _routing_profiles(self) -> dict[str, dict[str, object]]:
        return {
            agent_id: dict(SUBAGENT_ROUTING_PROFILES[agent_id])
            for agent_id in self.supported_agent_ids
        }

    def _blocked_unknown_agent(self, request: AgentRunRequest) -> AgentRunResponse:
        return AgentRunResponse(
            request_id=request.request_id,
            agent="마케팅·브랜드·GTM 매니저",
            status="failed",
            summary=f"지원하지 않는 marketing_gtm 서브에이전트입니다: {request.agent_id}",
            findings=[],
            risks=[],
            next_actions=[],
            evidence=[],
            confidence=AgentConfidence(
                score=0.0,
                reason="지원하지 않는 서브에이전트 ID가 요청되었습니다.",
            ),
            handoff=AgentHandoff(
                suggested_next_manager="marketing_gtm",
                suggested_next_agent="",
                reason="지원 가능한 marketing_gtm 서브에이전트 ID로 다시 호출해야 합니다.",
            ),
        )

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
            handler = self._subagent_runners.get(agent_id)
            if handler is None:
                continue
            child_request = self._build_auto_subagent_request(
                parent=request,
                agent_id=agent_id,
                sequence=len(responses) + 1,
            )
            responses.append((agent_id, handler(child_request)))

        response_kwargs: dict[str, Any] = {
            "request_id": request.request_id,
            "agent": "마케팅·브랜드·GTM 매니저",
            "status": self._aggregate_status(responses),
            "summary": self._aggregate_summary(plan, responses),
            "findings": self._prefixed_findings(responses),
            "risks": self._dedupe_risks(responses),
            "next_actions": self._dedupe_next_actions(responses),
            "evidence": self._dedupe_evidence(responses),
            "confidence": AgentConfidence(
                score=self._aggregate_confidence(plan, responses),
                reason=str(plan.get("reason") or "자동 선택된 서브에이전트 결과를 통합했습니다."),
            ),
            "handoff": self._pick_handoff(responses),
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
            domain="마케팅·브랜드·GTM",
            manager="마케팅·브랜드·GTM 매니저",
            agent="마케팅·브랜드·GTM 매니저",
            objective="마케팅·브랜드·GTM 세부 검토",
        )
        task = base_task.model_copy(
            update={
                "agent": str(manifest.get("name") or agent_id),
                "objective": str(
                    manifest.get("objective")
                    or base_task.objective
                    or "마케팅·브랜드·GTM 세부 검토"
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

    def _prefixed_findings(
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
            return f"마케팅·브랜드·GTM 매니저가 실행할 서브에이전트를 찾지 못했습니다. {reason}"
        summaries = [response.summary for _agent_id, response in responses]
        return "마케팅·브랜드·GTM 매니저가 선택한 서브에이전트 결과를 통합했습니다. " + " / ".join(summaries)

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

    def _dedupe_risks(self, responses: list[tuple[str, AgentRunResponse]]) -> list[Any]:
        seen: set[tuple[str, str, str]] = set()
        deduped: list[Any] = []
        for _agent_id, response in responses:
            for risk in response.risks:
                key = (risk.type, risk.level, risk.description)
                if key in seen:
                    continue
                seen.add(key)
                deduped.append(risk)
        return deduped

    def _dedupe_next_actions(
        self,
        responses: list[tuple[str, AgentRunResponse]],
    ) -> list[Any]:
        seen: set[tuple[str, str, str]] = set()
        deduped: list[Any] = []
        for _agent_id, response in responses:
            for action in response.next_actions:
                key = (action.title, action.owner, action.priority)
                if key in seen:
                    continue
                seen.add(key)
                deduped.append(action)
        return deduped

    def _dedupe_evidence(
        self,
        responses: list[tuple[str, AgentRunResponse]],
    ) -> list[Any]:
        seen: set[str] = set()
        deduped: list[Any] = []
        for _agent_id, response in responses:
            for evidence in response.evidence:
                if evidence.id in seen:
                    continue
                seen.add(evidence.id)
                deduped.append(evidence)
        return deduped

    def _aggregate_confidence(
        self,
        plan: dict[str, object],
        responses: list[tuple[str, AgentRunResponse]],
    ) -> float:
        scores = [response.confidence.score for _agent_id, response in responses]
        if scores:
            return round(sum(scores) / len(scores), 2)
        return self._coerce_confidence(plan.get("confidence"))

    def _pick_handoff(self, responses: list[tuple[str, AgentRunResponse]]) -> AgentHandoff:
        for _agent_id, response in reversed(responses):
            handoff = response.handoff
            if handoff.suggested_next_manager or handoff.suggested_next_agent:
                return handoff
        return AgentHandoff(
            suggested_next_manager="marketing_gtm",
            suggested_next_agent="",
            reason="마케팅·브랜드·GTM 매니저가 선택한 서브에이전트 결과를 통합했습니다.",
        )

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

