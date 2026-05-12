#!/usr/bin/env python
"""Manual runner for completed domain manager flows.

Usage examples:
  .venv/bin/python scripts/manual_completed_domain_flow.py \
    --request-file docs/manual/operations-it-request.json

  .venv/bin/python scripts/manual_completed_domain_flow.py \
    --domain marketing_gtm \
    --inputs-json '{"business_type":"베이커리 카페","monthly_ad_budget":500000}' \
    --raw-json \
    "브랜드, 콘텐츠, 광고, 재방문 CRM까지 잡아줘"
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.domain_managers.marketing_gtm import MarketingGtmManager  # noqa: E402
from app.agents.domain_managers.operations_it import OperationsItManager  # noqa: E402
from app.agents.domain_managers.people_labor import PeopleLaborManager  # noqa: E402
from app.agents.subagent_routing_profiles import SUBAGENT_ROUTING_PROFILES  # noqa: E402
from app.schemas.agent_contract import (  # noqa: E402
    AgentConstraints,
    AgentRunRequest,
    AgentRunResponse,
    AgentTask,
)


ManagerFactory = Callable[[], Any]


@dataclass(frozen=True)
class DomainConfig:
    manager_id: str
    manager_factory: ManagerFactory
    default_sample: str
    display_name: str


DOMAIN_CONFIGS: dict[str, DomainConfig] = {
    "people_labor": DomainConfig(
        manager_id="people_labor",
        manager_factory=PeopleLaborManager,
        default_sample="bakery_people",
        display_name="인력·조직·노무 매니저",
    ),
    "marketing_gtm": DomainConfig(
        manager_id="marketing_gtm",
        manager_factory=MarketingGtmManager,
        default_sample="cafe_marketing",
        display_name="마케팅·브랜드·GTM 매니저",
    ),
    "operations_it": DomainConfig(
        manager_id="operations_it",
        manager_factory=OperationsItManager,
        default_sample="operations_cafe",
        display_name="운영·SOP·IT 매니저",
    ),
}


SAMPLE_INPUTS: dict[str, dict[str, Any]] = {
    "bakery_people": {
        "business_type": "빵집",
        "stage": "pre_open",
        "region": "서울 마포구",
        "founder_role": "대표가 직접 초기 운영과 품질관리를 담당",
        "production_type": "직접 제조",
        "opening_hours": "주 6일, 08:00-20:00",
        "team_size": 1,
        "monthly_people_budget": 3500000,
        "role": "판매·포장 파트타이머",
        "employment_type": "part_time",
        "required_skills": ["고객응대", "포장", "POS"],
        "schedule": "평일 오후와 주말 피크타임",
        "compensation_range": "시급 12000원",
        "weekly_hours": 20,
        "daily_hours": 5,
        "weekly_days": 4,
        "hourly_wage": 12000,
        "work_schedule": "월/수/금/토 13:00-18:00",
        "break_minutes": 30,
        "contract_period": "3개월",
        "business_employee_count": 2,
        "worker_type": "part_time",
        "fixed_schedule": True,
        "work_location_controlled": True,
        "uses_company_tools": True,
        "can_substitute": False,
        "payment_type": "hourly",
        "supervision_level": "medium",
    },
    "cafe_marketing": {
        "business_type": "카페",
        "stage": "pre_open",
        "target_customer": "근처 직장인과 주말 방문객",
        "channel": "인스타그램과 네이버 플레이스",
        "offer": "출근 전 빠르게 받을 수 있는 시그니처 커피와 디저트 세트",
        "brand_name": "Morning Batch",
        "tone": "따뜻하지만 실용적인",
        "differentiation": "아침 피크타임에 빠른 픽업과 신선한 디저트를 함께 제공",
        "content_topic": "출근길 커피 루틴과 디저트 페어링",
        "keyword": "마포 아침 커피",
        "cadence": "주 3회",
        "monthly_ad_budget": 500000,
        "conversion_goal": "네이버 플레이스 저장과 쿠폰 사용",
        "customer_segment": "첫 방문 고객",
        "funnel_stage": "재방문",
        "crm_channel": "카카오 채널",
        "retention_goal": "첫 방문 후 7일 내 재방문",
    },
    "operations_cafe": {
        "business_type": "베이커리 카페",
        "stage": "pre_open",
        "operation_type": "매장과 포장 병행",
        "opening_tasks": ["쇼케이스 진열", "원두 세팅"],
        "closing_tasks": ["매출 마감", "냉장 재고 확인"],
        "quality_check": ["빵 진열 상태", "음료 맛"],
        "exception_flow": ["품절", "고객 클레임"],
        "owner": "점장",
        "inventory_items": ["원두", "우유", "컵"],
        "order_cycle": "주 2회",
        "suppliers": ["A 공급처", "B 공급처"],
        "waste_risk": "유통기한 임박 재고",
        "lead_time": "2일",
        "minimum_stock": "원두 3kg",
        "reorder_point": "원두 5kg",
        "safety_stock": "원두 2kg",
        "tools": ["POS", "키오스크", "카카오 채널"],
        "pos_type": "클라우드 POS",
        "kiosk_needed": "피크타임 셀프 주문 필요",
        "reservation_tool": "네이버 플레이스",
        "order_flow": "키오스크 주문 후 픽업",
        "cs_channel": "카카오 채널",
        "review_process": "방문 다음 날 리뷰 요청",
        "refund_policy": "제조 전 취소 가능, 제조 후 점장 승인",
        "escalation_owner": "점장",
        "customer_data": ["휴대전화번호", "주문 이력"],
        "access_roles": ["점장", "CS 담당"],
    },
}


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Manually test completed domain routing with "
            "03-orchestrator-to-manager JSON and 05-manager-to-subagent requests."
        )
    )
    parser.add_argument("message", nargs="?", help="사용자 질문")
    parser.add_argument(
        "--domain",
        choices=sorted(DOMAIN_CONFIGS),
        help="테스트할 완료 도메인. request JSON에 manager_id가 있으면 생략 가능합니다.",
    )
    parser.add_argument(
        "--sample",
        choices=sorted(SAMPLE_INPUTS),
        help="샘플 context 이름. 생략하면 도메인 기본 샘플을 사용합니다.",
    )
    parser.add_argument(
        "--request-json",
        help="03-orchestrator-to-manager 형식의 JSON 문자열입니다.",
    )
    parser.add_argument(
        "--request-file",
        help="03-orchestrator-to-manager 형식의 JSON 파일 경로입니다.",
    )
    parser.add_argument(
        "--inputs-json",
        default="{}",
        help="context override JSON. sample 또는 request.context 위에 덮어씁니다.",
    )
    parser.add_argument(
        "--llm-route",
        action="store_true",
        help="도메인 매니저의 LLM 기반 서브에이전트 선택을 사용합니다.",
    )
    parser.add_argument(
        "--agent-llm",
        action="store_true",
        help="선택된 서브에이전트에도 inputs.use_llm=true를 전달합니다.",
    )
    parser.add_argument(
        "--raw-json",
        action="store_true",
        help="각 서브에이전트의 전체 JSON 응답을 출력합니다.",
    )
    parser.add_argument(
        "--show-run-requests",
        action="store_true",
        help="매니저가 서브에이전트에게 보내는 05-manager-to-subagent 실행 JSON을 출력합니다.",
    )
    args = parser.parse_args()

    manager_request = _build_manager_request(args)
    config = DOMAIN_CONFIGS[manager_request["manager_id"]]
    context = dict(manager_request["context"])
    if args.agent_llm:
        context["use_llm"] = True
        manager_request["context"] = context
    manager = config.manager_factory()
    plan = manager.plan_subagents_from_message(
        message=str(manager_request["message"]),
        inputs=context,
        use_llm=args.llm_route,
    )

    print("\n=== 도메인 ===")
    print(config.manager_id)
    print("\n=== 오케스트레이터 → 매니저 요청 JSON ===")
    print(json.dumps(manager_request, ensure_ascii=False, indent=2))
    print("\n=== 도메인 매니저 라우팅 계획 ===")
    print(json.dumps(plan, ensure_ascii=False, indent=2))

    run_requests, responses = _run_selected_agents(
        config, manager, plan, manager_request, context
    )
    if args.show_run_requests:
        print("\n=== 매니저 → 서브에이전트 실행 요청 JSON ===")
        for request in run_requests:
            print(request.model_dump_json(indent=2))
    print("\n=== 서브에이전트 실행 결과 ===")
    for response in responses:
        _print_response(response, raw_json=args.raw_json)

    print("\n=== 도메인 매니저 취합 요약(수동 테스트용) ===")
    print(_build_aggregate_summary(responses))


def _build_manager_request(args: argparse.Namespace) -> dict[str, Any]:
    request = _load_manager_request(args.request_json, args.request_file)
    overrides = _load_json_object(args.inputs_json, "--inputs-json")
    if request:
        if args.domain and request.get("manager_id") != args.domain:
            raise SystemExit("--domain 값과 request.manager_id가 다릅니다.")
        context = {**dict(request.get("context", {})), **overrides}
        request["context"] = context
        return _normalize_manager_request(request)

    if not args.domain:
        raise SystemExit("--request-json/--request-file이 없으면 --domain이 필요합니다.")
    if not args.message:
        raise SystemExit("--request-json/--request-file이 없으면 message 인자가 필요합니다.")

    config = DOMAIN_CONFIGS[args.domain]
    sample_name = args.sample or config.default_sample
    context = {**SAMPLE_INPUTS[sample_name], **overrides}
    context.setdefault("input_analysis", _build_input_analysis(context))
    return _normalize_manager_request(
        {
            "project_id": str(context.get("project_id", "manual_project")),
            "message": args.message,
            "manager_id": config.manager_id,
            "context": context,
        }
    )


def _load_manager_request(
    request_json: str | None, request_file: str | None
) -> dict[str, Any] | None:
    if request_json and request_file:
        raise SystemExit("--request-json과 --request-file은 동시에 사용할 수 없습니다.")
    if request_file:
        path = Path(request_file)
        try:
            return _load_json_object(path.read_text(encoding="utf-8"), "--request-file")
        except OSError as exc:
            raise SystemExit(f"--request-file 읽기 실패: {exc}") from exc
    if request_json:
        return _load_json_object(request_json, "--request-json")
    return None


def _load_json_object(raw_json: str, label: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{label} 파싱 실패: {exc}") from exc
    if not isinstance(parsed, dict):
        raise SystemExit(f"{label}은 JSON object여야 합니다.")
    return parsed


def _normalize_manager_request(request: dict[str, Any]) -> dict[str, Any]:
    manager_id = str(request.get("manager_id") or "")
    if manager_id not in DOMAIN_CONFIGS:
        raise SystemExit(
            f"지원하지 않는 manager_id입니다: {manager_id}. "
            f"지원 목록: {', '.join(sorted(DOMAIN_CONFIGS))}"
        )
    message = str(request.get("message") or "").strip()
    if not message:
        raise SystemExit("request.message가 필요합니다.")
    context = request.get("context", {})
    if not isinstance(context, dict):
        raise SystemExit("request.context는 JSON object여야 합니다.")
    context = dict(context)
    context.setdefault("input_analysis", _build_input_analysis(context))
    return {
        "project_id": str(request.get("project_id") or "manual_project"),
        "message": message,
        "manager_id": manager_id,
        "context": context,
    }


def _build_input_analysis(context: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "business_type",
        "stage",
        "region",
        "budget",
        "operation_type",
        "goal",
        "constraints",
    ]
    return {key: context.get(key) for key in keys if key in context}


def _run_selected_agents(
    config: DomainConfig,
    manager: Any,
    plan: dict[str, object],
    manager_request: dict[str, Any],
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
            manager_request=manager_request,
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
    manager_request: dict[str, Any],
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
        "original_message": manager_request["message"],
        "input_analysis": context.get("input_analysis", _build_input_analysis(context)),
        "objective": objective,
        "reason": reason,
    }
    budget = context.get("budget")
    return AgentRunRequest(
        request_id=f"manual_{config.manager_id}_{index:02d}_{agent_id}",
        project_id=str(manager_request.get("project_id") or "manual_project"),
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
        constraints=AgentConstraints(
            must_cite_sources=False,
            needs_expert_review=False,
            language="ko",
        ),
    )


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


def _print_response(response: AgentRunResponse, *, raw_json: bool) -> None:
    print(f"\n--- {response.agent} / {response.status} ---")
    print(response.summary)
    if raw_json:
        print(response.model_dump_json(indent=2))
        return

    for finding in response.findings[:4]:
        print(f"\n[{finding.title}]")
        print(finding.detail)
    if response.risks:
        print("\n[주요 리스크]")
        for risk in response.risks[:2]:
            print(f"- {risk.level}: {risk.description}")
            print(f"  조치: {risk.recommended_action}")
    if response.next_actions:
        print("\n[다음 액션]")
        for action in response.next_actions[:3]:
            print(f"- {action.priority} {action.title} ({action.owner})")


def _build_aggregate_summary(responses: list[AgentRunResponse]) -> str:
    if not responses:
        return "선택된 서브에이전트가 없습니다."

    lines = ["호출된 서브에이전트:"]
    lines.extend(f"- {response.agent}: {response.status}" for response in responses)

    high_risks = [
        risk.description
        for response in responses
        for risk in response.risks
        if risk.level == "high"
    ]
    if high_risks:
        lines.append("\n우선 확인할 high 리스크:")
        lines.extend(f"- {risk}" for risk in high_risks[:5])

    next_actions = [
        action.title
        for response in responses
        for action in response.next_actions
        if action.priority in {"P0", "P1"}
    ]
    if next_actions:
        lines.append("\n우선 실행 액션:")
        lines.extend(f"- {action}" for action in next_actions[:8])
    return "\n".join(lines)


if __name__ == "__main__":
    main()
