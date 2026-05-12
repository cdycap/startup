from typing import Any

from app.agents.base import DomainAgent
from app.agents.subagents.market_validation.market_research import run_market_research
from app.schemas.agent_contract import (
    AgentConfidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
    OrchestrateRequest,
)
from app.agents.subagents.market_validation.playbooks.loader import (
    get_market_validation_rules,
)


MVP_SEQUENCE = [
    {
        "agent_id": "market_validation_problem_discovery",
        "objective": "고객 문제와 창업 아이템의 검증 가설을 구조화",
        "reason": "시장검증은 해결책보다 고객 문제, 빈도, 현재 대안 확인이 선행되어야 합니다.",
        "routing_order": 10,
    },
    {
        "agent_id": "market_validation_market_research",
        "objective": "지역·업종 시장 수요와 데이터 기반 검증 신호를 확인",
        "reason": "사용자가 시장, 수요, 상권, 트렌드 또는 매출 데이터를 요청했으므로 시장조사 결과를 다음 검증 단계에 반영해야 합니다.",
        "routing_order": 15,
        "conditional": True,
    },
    {
        "agent_id": "market_validation_customer_persona",
        "objective": "초기 고객군과 구매 상황을 정의",
        "reason": "문제 가설을 실제 구매 상황과 인터뷰 대상 고객군으로 좁혀야 합니다.",
        "routing_order": 20,
    },
    {
        "agent_id": "market_validation_competitive_positioning",
        "objective": "경쟁자와 대체재 대비 차별화 가설을 정리",
        "reason": "고객은 기존 선택지와 비교하므로 직접 경쟁자와 대체재 확인이 필요합니다.",
        "routing_order": 30,
    },
    {
        "agent_id": "market_validation_mvp_scope",
        "objective": "최소 검증 범위와 1차 실험을 설계",
        "reason": "큰 비용을 쓰기 전 가장 작은 단위로 구매 의사와 반복 사용 가능성을 확인합니다.",
        "routing_order": 40,
    },
]


class MarketValidationManager(DomainAgent):
    manager_id = "market_validation"
    supported_agent_ids = {
        "market_validation_problem_discovery",
        "market_validation_market_research",
        "market_validation_customer_persona",
        "market_validation_experiment_design",
        "market_validation_competitive_positioning",
        "market_validation_mvp_scope",
        "market_validation_business_model",
        "market_validation_pricing_revenue",
        "market_validation_technical_feasibility",
    }
    implemented_agent_ids = {
        "market_validation_problem_discovery",
        "market_validation_market_research",
        "market_validation_customer_persona",
        "market_validation_competitive_positioning",
        "market_validation_mvp_scope",
    }

    def plan_subagents(
        self, request: OrchestrateRequest, context: dict[str, Any]
    ) -> list[dict[str, Any]]:
        matched_signals = _matched_plan_signals(request, context)
        include_market_research = _needs_market_research(request, context)
        return [
            {
                "agent_id": item["agent_id"],
                "objective": item["objective"],
                "reason": item["reason"],
                "selection_status": "auto_selected",
                "routing_score": 1.0,
                "routing_order": item["routing_order"],
                "matched_signals": matched_signals,
            }
            for item in MVP_SEQUENCE
            if not item.get("conditional") or include_market_research
        ]

    def run(self, request: AgentRunRequest) -> AgentRunResponse:
        if request.agent_id == "market_validation_problem_discovery":
            return self._run_problem_discovery(request)
        if request.agent_id == "market_validation_market_research":
            return run_market_research(request)
        if request.agent_id == "market_validation_customer_persona":
            return self._run_customer_persona(request)
        if request.agent_id == "market_validation_competitive_positioning":
            return self._run_competitive_positioning(request)
        if request.agent_id == "market_validation_mvp_scope":
            return self._run_mvp_scope(request)
        return self._needs_more_input(request)

    def _run_problem_discovery(self, request: AgentRunRequest) -> AgentRunResponse:
        idea = _business_idea(request)
        business_type = _business_type(request)
        region = _region(request)
        if not idea and not business_type:
            return self._needs_more_input(
                request,
                detail="문제발굴을 시작하려면 사업 아이템 또는 업종 정보가 필요합니다.",
                action="사업 아이템과 해결하려는 고객 문제 입력",
            )

        customer = _input_text(request, "target_customer") or _default_customer(
            business_type, region
        )
        problem = _input_text(request, "problem") or _default_problem(
            business_type, region
        )
        alternative = _input_text(request, "current_alternative") or _default_alternative(
            business_type
        )
        confidence_score = 0.74 if _input_text(request, "problem") else 0.62
        playbook_finding = _playbook_finding(request, "problem_discovery")

        return AgentRunResponse(
            request_id=request.request_id,
            agent="문제 발굴 에이전트",
            status="completed",
            summary=f"{_display_idea(idea, business_type)}의 고객 문제를 검증 가능한 가설로 정리했습니다.",
            findings=[
                AgentFinding(
                    title="고객 문제 가설",
                    detail=f"{customer}이 겪는 핵심 문제를 '{problem}'로 두고 빈도와 강도를 확인합니다.",
                    impact="high",
                ),
                AgentFinding(
                    title="현재 대안",
                    detail=f"현재 대안은 '{alternative}'로 가정하고, 고객이 왜 이 대안에 만족하지 못하는지 확인합니다.",
                    impact="medium",
                ),
                AgentFinding(
                    title="첫 검증 질문",
                    detail="최근 같은 문제를 겪은 시점, 현재 해결 방식, 불편 비용, 더 나은 대안에 지불할 의사를 묻습니다.",
                    impact="medium",
                ),
            ]
            + ([playbook_finding] if playbook_finding else []),
            risks=[
                AgentRisk(
                    type="market",
                    level="medium",
                    description="문제가 넓게 표현되면 실제 구매 상황과 연결되지 않을 수 있습니다.",
                    recommended_action="타깃 고객 5명 이상에게 문제 경험, 현재 대안, 지불 의사를 확인합니다.",
                )
            ],
            next_actions=[
                AgentNextAction(
                    title="문제 인터뷰 질문 작성",
                    owner="user",
                    due_hint="이번 주",
                    priority="P1",
                ),
                AgentNextAction(
                    title="고객군 후보 구체화",
                    owner="agent",
                    due_hint="문제 가설 정리 후",
                    priority="P1",
                ),
            ],
            evidence=[],
            confidence=AgentConfidence(
                score=confidence_score,
                reason="외부 조회 없이 입력값과 업종 플레이북 단서로 만든 초기 문제 가설입니다.",
            ),
            handoff=AgentHandoff(
                suggested_next_manager="market_validation",
                suggested_next_agent="market_validation_customer_persona",
                reason="문제 가설을 검증할 우선 고객군과 구매 상황을 정의해야 합니다.",
            ),
        )

    def _run_customer_persona(self, request: AgentRunRequest) -> AgentRunResponse:
        idea = _business_idea(request)
        business_type = _business_type(request)
        region = _region(request)
        target_customer = _input_text(request, "target_customer")
        if not any([business_type, region, idea, target_customer]):
            return self._needs_more_input(
                request,
                detail="고객정의를 하려면 업종, 지역, 사업 아이템, 타깃 고객 중 최소 하나가 필요합니다.",
                action="업종, 지역, 사업 아이템 또는 타깃 고객 입력",
            )

        customers = _customer_segments(business_type, region, target_customer)
        purchase_context = _input_text(request, "purchase_context") or _purchase_context(
            business_type, region
        )
        confidence_score = 0.76 if target_customer else 0.58
        playbook_finding = _playbook_finding(request, "customer_persona")
        market_context_finding = _market_context_finding(
            request,
            "고객정의 반영",
            "시장조사 브리핑의 시간대·연령대·추천 후보를 고객군과 인터뷰 우선순위에 반영합니다.",
        )

        return AgentRunResponse(
            request_id=request.request_id,
            agent="고객 공감·페르소나 에이전트",
            status="completed",
            summary="초기 고객군과 구매 상황을 가설로 정의했습니다.",
            findings=[
                AgentFinding(
                    title="우선 고객군",
                    detail=f"1차 후보는 {', '.join(customers)}입니다.",
                    impact="high",
                ),
                AgentFinding(
                    title="구매 상황",
                    detail=purchase_context,
                    impact="medium",
                ),
                AgentFinding(
                    title="인터뷰 우선순위",
                    detail="최근 2주 안에 비슷한 구매나 대체 행동을 한 사람부터 인터뷰합니다.",
                    impact="medium",
                ),
            ]
            + ([market_context_finding] if market_context_finding else [])
            + ([playbook_finding] if playbook_finding else []),
            risks=[
                AgentRisk(
                    type="market",
                    level="medium",
                    description="고객군을 너무 넓게 잡으면 메뉴, 가격, 채널 검증 결과가 흐려질 수 있습니다.",
                    recommended_action="고객군별로 구매 시간대, 지불 기준, 대체재를 분리해 검증합니다.",
                )
            ],
            next_actions=[
                AgentNextAction(
                    title="고객군별 인터뷰 대상 5명 선정",
                    owner="user",
                    due_hint="3일 이내",
                    priority="P1",
                ),
                AgentNextAction(
                    title="경쟁자와 대체재 목록 작성",
                    owner="agent",
                    due_hint="고객군 확정 후",
                    priority="P1",
                ),
            ],
            evidence=[],
            confidence=AgentConfidence(
                score=confidence_score,
                reason=(
                    "명시된 타깃 고객을 기준으로 정리했습니다."
                    if target_customer
                    else "타깃 고객이 없어 업종과 지역 단서로 만든 낮은 확신도의 고객군 후보입니다."
                ),
            ),
            handoff=AgentHandoff(
                suggested_next_manager="market_validation",
                suggested_next_agent="market_validation_competitive_positioning",
                reason="정의한 고객군이 비교하는 경쟁자와 대체재를 확인해야 합니다.",
            ),
        )

    def _run_competitive_positioning(
        self, request: AgentRunRequest
    ) -> AgentRunResponse:
        idea = _business_idea(request)
        business_type = _business_type(request)
        region = _region(request)
        if not idea and not business_type:
            return self._needs_more_input(
                request,
                detail="경쟁사분석을 하려면 사업 아이템 또는 업종 정보가 필요합니다.",
                action="사업 아이템, 업종, 알려진 경쟁자 또는 대체재 입력",
            )

        competitors = _as_list(request.inputs.get("known_competitors")) or _competitors(
            business_type
        )
        alternatives = _as_list(request.inputs.get("alternatives")) or _alternatives(
            business_type
        )
        differentiation = _input_text(request, "differentiation") or _differentiation(
            business_type
        )
        playbook_finding = _playbook_finding(request, "competitive_positioning")
        market_context_finding = _market_context_finding(
            request,
            "경쟁분석 반영",
            "시장조사 브리핑의 추천 행정동·업종·트렌드 근거를 직접 경쟁자와 대체재 확인 기준에 반영합니다.",
        )

        return AgentRunResponse(
            request_id=request.request_id,
            agent="경쟁·포지셔닝 에이전트",
            status="completed",
            summary=f"{_display_idea(idea, business_type)}의 경쟁자와 대체재를 규칙 기반으로 정리했습니다.",
            findings=[
                AgentFinding(
                    title="직접 경쟁자 후보",
                    detail=f"{region or '후보 지역'}에서 우선 확인할 직접 경쟁자는 {', '.join(competitors)}입니다.",
                    impact="high",
                ),
                AgentFinding(
                    title="대체재 후보",
                    detail=f"고객이 실제로 비교할 대체재는 {', '.join(alternatives)}입니다.",
                    impact="medium",
                ),
                AgentFinding(
                    title="차별화 가설",
                    detail=differentiation,
                    impact="medium",
                ),
            ]
            + ([market_context_finding] if market_context_finding else [])
            + ([playbook_finding] if playbook_finding else []),
            risks=[
                AgentRisk(
                    type="market",
                    level="medium",
                    description="외부 상권 데이터 없이 경쟁 강도를 확정하면 과소평가할 수 있습니다.",
                    recommended_action="실제 경쟁 업체 수, 가격대, 리뷰, 유동인구는 출처 검증 에이전트나 상권분석으로 확인합니다.",
                )
            ],
            next_actions=[
                AgentNextAction(
                    title="현장 경쟁자 10곳 관찰 항목 기록",
                    owner="user",
                    due_hint="이번 주",
                    priority="P1",
                ),
                AgentNextAction(
                    title="MVP 검증 범위 확정",
                    owner="agent",
                    due_hint="경쟁 가설 정리 후",
                    priority="P1",
                ),
            ],
            evidence=[],
            confidence=AgentConfidence(
                score=0.68,
                reason="경쟁 범주는 규칙 기반 후보이며 실제 업체 수와 수요 데이터는 조회하지 않았습니다.",
            ),
            handoff=AgentHandoff(
                suggested_next_manager="market_validation",
                suggested_next_agent="market_validation_mvp_scope",
                reason="경쟁자와 대체재 대비 가장 작은 검증 단위를 정해야 합니다.",
            ),
        )

    def _run_mvp_scope(self, request: AgentRunRequest) -> AgentRunResponse:
        idea = _business_idea(request)
        business_type = _business_type(request)
        core_problem = _input_text(request, "core_problem") or _input_text(
            request, "problem"
        )
        if not idea and not business_type and not core_problem:
            return self._needs_more_input(
                request,
                detail="MVP검증을 하려면 사업 아이템 또는 검증할 핵심 문제가 필요합니다.",
                action="사업 아이템, 핵심 문제, 대표 메뉴 또는 최소 기능 입력",
            )

        must_have = _as_list(request.inputs.get("must_have_features")) or _mvp_units(
            business_type
        )
        nice_to_have = _as_list(request.inputs.get("nice_to_have_features")) or [
            "자동화",
            "확장 기능",
            "대규모 마케팅",
        ]
        success_metric = _success_metric(business_type)
        playbook_finding = _playbook_finding(request, "mvp_scope")
        market_context_finding = _market_context_finding(
            request,
            "MVP검증 반영",
            "시장조사 브리핑의 추천 후보와 트렌드 근거를 메뉴·가격·시간대 MVP 실험 설계에 반영합니다.",
        )

        return AgentRunResponse(
            request_id=request.request_id,
            agent="MVP·제품범위 에이전트",
            status="completed",
            summary="최소 검증 범위와 1차 실험 기준을 정리했습니다.",
            findings=[
                AgentFinding(
                    title="MVP 범위",
                    detail=f"첫 검증은 {', '.join(must_have)}에 집중합니다.",
                    impact="high",
                ),
                AgentFinding(
                    title="뒤로 미룰 항목",
                    detail=f"{', '.join(nice_to_have)}는 구매 의사 확인 뒤로 미룹니다.",
                    impact="medium",
                ),
                AgentFinding(
                    title="성공 기준",
                    detail=success_metric,
                    impact="high",
                ),
            ]
            + ([market_context_finding] if market_context_finding else [])
            + ([playbook_finding] if playbook_finding else []),
            risks=[
                AgentRisk(
                    type="market",
                    level="medium",
                    description="MVP 범위가 커지면 고객 반응보다 실행 비용 검증으로 흐를 수 있습니다.",
                    recommended_action="대표 고객군 하나와 핵심 구매 상황 하나에 맞춘 저비용 실험부터 진행합니다.",
                )
            ],
            next_actions=[
                AgentNextAction(
                    title="1차 MVP 실험 실행",
                    owner="user",
                    due_hint="1~2주",
                    priority="P1",
                ),
                AgentNextAction(
                    title="상권 수치와 실제 경쟁 밀도 검증",
                    owner="agent",
                    due_hint="MVP 반응 확인 후",
                    priority="P2",
                ),
            ],
            evidence=[],
            confidence=AgentConfidence(
                score=0.70 if core_problem else 0.60,
                reason="외부 조회 없이 입력값과 업종 플레이북 기준으로 최소 검증 범위를 제안했습니다.",
            ),
            handoff=AgentHandoff(
                suggested_next_manager="trade_area_location",
                suggested_next_agent="trade_area_location_trade_area_analysis",
                reason="MVP 반응이 있으면 후보 상권의 수요와 경쟁 밀도를 별도로 확인해야 합니다.",
            ),
        )

    def _needs_more_input(
        self,
        request: AgentRunRequest,
        detail: str | None = None,
        action: str | None = None,
    ) -> AgentRunResponse:
        return AgentRunResponse(
            request_id=request.request_id,
            agent=request.agent_id,
            status="needs_more_input",
            summary="추가 입력이 필요합니다.",
            findings=[
                AgentFinding(
                    title="추가 입력 필요",
                    detail=detail
                    or "이 서브에이전트를 실행하려면 사업 아이템, 업종, 고객, 검증 가설 중 최소 정보가 필요합니다.",
                    impact="medium",
                )
            ],
            risks=[],
            next_actions=[
                AgentNextAction(
                    title=action or "사업 아이템과 검증 가설 입력",
                    owner="user",
                    due_hint="다음 응답",
                    priority="P1",
                )
            ],
            evidence=[],
            confidence=AgentConfidence(
                score=0.30,
                reason="핵심 판단을 할 만큼의 입력 단서가 부족합니다.",
            ),
            handoff=AgentHandoff(
                suggested_next_manager="market_validation",
                suggested_next_agent="",
                reason="입력이 보강되면 시장검증 순서로 다시 실행할 수 있습니다.",
            ),
        )

    def _blocked(
        self,
        request: AgentRunRequest,
        *,
        summary: str,
        detail: str,
        action: str,
    ) -> AgentRunResponse:
        return AgentRunResponse(
            request_id=request.request_id,
            agent=request.agent_id,
            status="blocked",
            summary=summary,
            findings=[
                AgentFinding(
                    title="시장 데이터 사용 불가",
                    detail=detail,
                    impact="high",
                )
            ],
            risks=[
                AgentRisk(
                    type="data",
                    level="high",
                    description="시장분석에 필요한 최신 서울시 상권 데이터를 확보하지 못했습니다.",
                    recommended_action=action,
                )
            ],
            next_actions=[
                AgentNextAction(
                    title=action,
                    owner="user",
                    due_hint="다음 실행 전",
                    priority="P1",
                )
            ],
            evidence=[],
            confidence=AgentConfidence(
                score=0.10,
                reason="필수 데이터 수집 또는 CSV 분석이 실패했습니다.",
            ),
            handoff=AgentHandoff(
                suggested_next_manager="quality_evidence",
                suggested_next_agent="quality_evidence_source_freshness",
                reason="데이터 출처와 최신성 확인이 필요합니다.",
            ),
        )


def _matched_plan_signals(
    request: OrchestrateRequest, context: dict[str, Any]
) -> list[str]:
    signals = ["market_validation_mvp_default_sequence"]
    message = request.message.lower()
    if "커피" in message or "카페" in message:
        signals.append("business_type:cafe")
    if "마포" in message:
        signals.append("region:마포구")
    input_analysis = context.get("input_analysis")
    if isinstance(input_analysis, dict):
        business_type = input_analysis.get("business_type")
        region = input_analysis.get("region")
        if business_type:
            signals.append(f"business_type:{business_type}")
        if region:
            signals.append(f"region:{region}")
    if _needs_market_research(request, context):
        signals.append("conditional:market_research")
    return signals


def _needs_market_research(
    request: OrchestrateRequest, context: dict[str, Any]
) -> bool:
    if context.get("use_sales_market_data") or context.get("sales_csv_path"):
        return True
    input_analysis = context.get("input_analysis")
    if isinstance(input_analysis, dict) and input_analysis.get("use_sales_market_data"):
        return True

    business_type = str(context.get("business_type") or "").lower()
    region = str(context.get("region") or "")
    if isinstance(input_analysis, dict):
        business_type = (
            str(input_analysis.get("business_type") or business_type).lower()
        )
        region = str(input_analysis.get("region") or region)
    if _is_cafe_seoul_signal(request.message, business_type, region):
        return True

    searchable_parts = [
        request.message,
        str(context.get("goal") or ""),
        str(context.get("objective") or ""),
        str(context.get("analysis_focus") or ""),
    ]
    if isinstance(input_analysis, dict):
        searchable_parts.extend(
            str(input_analysis.get(key) or "")
            for key in ("goal", "operation_type", "notes")
        )
    searchable = " ".join(searchable_parts).lower()
    return any(
        keyword in searchable
        for keyword in (
            "시장",
            "수요",
            "상권",
            "트렌드",
            "매출",
            "데이터",
            "market",
            "demand",
            "trend",
            "sales",
        )
    )


def _is_cafe_seoul_signal(message: str, business_type: str, region: str) -> bool:
    text = f"{message} {business_type} {region}".lower()
    has_cafe_signal = business_type == "cafe" or any(
        keyword in text for keyword in ("카페", "커피", "cafe", "coffee")
    )
    if not has_cafe_signal:
        return False
    return any(
        keyword in text
        for keyword in (
            "서울",
            "강남",
            "강동",
            "강북",
            "강서",
            "관악",
            "광진",
            "구로",
            "금천",
            "노원",
            "도봉",
            "동대문",
            "동작",
            "마포",
            "서대문",
            "서초",
            "성동",
            "성북",
            "송파",
            "양천",
            "영등포",
            "용산",
            "은평",
            "종로",
            "중구",
            "중랑",
        )
    )


def _input_text(request: AgentRunRequest, key: str) -> str:
    value = request.inputs.get(key)
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(str(item) for item in value if str(item).strip())
    return str(value).strip()


def _business_idea(request: AgentRunRequest) -> str:
    return _input_text(request, "business_idea") or _input_text(request, "idea")


def _business_type(request: AgentRunRequest) -> str:
    return (
        request.business_type
        or _input_text(request, "business_type")
        or ("cafe" if "cafe" in request.active_playbooks else "")
    )


def _region(request: AgentRunRequest) -> str:
    return request.region or _input_text(request, "region")


def _playbook_finding(request: AgentRunRequest, section: str) -> AgentFinding | None:
    rules = get_market_validation_rules(_playbook_ids(request), section)
    if not rules:
        return None
    return AgentFinding(
        title="전용 플레이북 기준",
        detail=" / ".join(rules[:3]),
        impact="medium",
    )


def _playbook_ids(request: AgentRunRequest) -> list[str]:
    ids = [item for item in request.active_playbooks if item]
    business_type = _business_type(request)
    if business_type and business_type not in ids:
        ids.append(business_type)
    return ids


def _market_context_finding(
    request: AgentRunRequest,
    title_suffix: str,
    usage_note: str,
) -> AgentFinding | None:
    snippets = _market_context_snippets(request)
    if not snippets:
        return None
    return AgentFinding(
        title=f"시장조사 브리핑 {title_suffix}",
        detail=f"{usage_note} 핵심 신호: {' / '.join(snippets)}",
        impact="high",
        evidence_ids=[],
    )


def _market_context_snippets(request: AgentRunRequest) -> list[str]:
    previous_results = request.inputs.get("previous_results")
    if not isinstance(previous_results, list):
        return []
    wanted_titles = {
        "매니저 전달 브리핑",
        "행정동·업종 추천 매트릭스",
        "추천 아이템 후보",
        "출처 기반 트렌드 근거",
    }
    snippets: list[str] = []
    for previous in previous_results:
        if not isinstance(previous, dict):
            continue
        if previous.get("agent_id") != "market_validation_market_research":
            continue
        result = previous.get("result")
        if not isinstance(result, dict):
            continue
        for finding in result.get("findings", []):
            if not isinstance(finding, dict):
                continue
            title = str(finding.get("title") or "").strip()
            detail = str(finding.get("detail") or "").strip()
            if title not in wanted_titles or not detail:
                continue
            snippets.append(f"{title}: {_shorten(detail)}")
            if len(snippets) >= 3:
                return snippets
    return snippets


def _shorten(text: str, limit: int = 180) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _display_idea(idea: str, business_type: str) -> str:
    if idea:
        return idea
    if business_type == "cafe":
        return "카페 창업 아이템"
    return f"{business_type or '사업 아이템'}"


def _default_customer(business_type: str, region: str) -> str:
    if business_type == "cafe":
        return f"{region or '후보 지역'}의 직장인, 거주민, 방문객"
    return "초기 타깃 고객"


def _default_problem(business_type: str, region: str) -> str:
    if business_type == "cafe":
        return f"{region or '후보 지역'}에서 빠르게 들를 수 있고 재방문할 만한 커피 선택지가 부족하다"
    return "현재 대안으로 충분히 해결되지 않는 반복 문제"


def _default_alternative(business_type: str) -> str:
    if business_type == "cafe":
        return "프랜차이즈 카페, 개인 카페, 편의점 커피"
    return "수기 처리, 기존 서비스, 지인 추천"


def _customer_segments(
    business_type: str, region: str, target_customer: str
) -> list[str]:
    if target_customer:
        return [target_customer]
    if business_type == "cafe":
        location = region or "후보 지역"
        return [
            f"{location} 출근·점심 동선의 직장인",
            f"{location} 거주민",
            f"{location} 방문객과 학생",
        ]
    return ["초기 구매 가능성이 높은 고객", "문제를 반복적으로 겪는 고객"]


def _purchase_context(business_type: str, region: str) -> str:
    if business_type == "cafe":
        return f"{region or '후보 지역'}에서 출근 전, 점심 직후, 오후 휴식 시간에 빠르게 구매하는 상황을 우선 검증합니다."
    return "문제가 반복적으로 발생하고 고객이 현재 대안을 찾는 순간을 우선 확인합니다."


def _as_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    if not text:
        return []
    return [item.strip() for item in text.split(",") if item.strip()]


def _competitors(business_type: str) -> list[str]:
    if business_type == "cafe":
        return ["프랜차이즈 카페", "개인 카페", "베이커리 카페"]
    return ["동일 고객군을 대상으로 하는 기존 사업자", "인접 카테고리 서비스"]


def _alternatives(business_type: str) -> list[str]:
    if business_type == "cafe":
        return ["편의점 커피", "배달 음료", "사무실 탕비실 커피"]
    return ["수기 처리", "엑셀", "메신저", "기존 거래처"]


def _differentiation(business_type: str) -> str:
    if business_type == "cafe":
        return "대표 메뉴의 일관성, 짧은 대기 시간, 재방문 이유가 되는 동네 맞춤 경험을 차별화 가설로 둡니다."
    return "고객이 현재 대안에서 느끼는 불편을 더 빠르고 단순하게 해결하는 것을 차별화 가설로 둡니다."


def _mvp_units(business_type: str) -> list[str]:
    if business_type == "cafe":
        return ["대표 메뉴 2~3개", "테이크아웃 동선", "가격 반응", "재방문 의사"]
    return ["핵심 문제 해결 기능", "수동 운영 가능한 검증 절차"]


def _success_metric(business_type: str) -> str:
    if business_type == "cafe":
        return "테스트 고객 20명 중 6명 이상이 재구매 의사를 보이고, 대표 메뉴 가격에 큰 저항이 없는지 확인합니다."
    return "인터뷰 또는 테스트 고객 중 30% 이상이 명확한 사용 의사나 지불 의사를 보이는지 확인합니다."
