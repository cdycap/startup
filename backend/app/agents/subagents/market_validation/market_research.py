import os
from datetime import date
from pathlib import Path
from typing import Any

from app.agents.subagents.market_validation.playbooks.loader import (
    get_market_validation_rules,
)
from app.agents.subagents.market_validation.market_research_brief import (
    build_manager_brief,
    build_manager_handoff_action,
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
)
from app.tools.market_validation.local_market_interpreter import (
    interpret_local_cafe_market,
)
from app.tools.market_validation.seoul_region_mapper import resolve_seoul_district
from app.tools.market_validation.seoul_sales_api import (
    SeoulSalesApiError,
    fetch_sales_rows_from_api,
)
from app.tools.market_validation.seoul_sales_csv import (
    SeoulSalesCsvError,
    refresh_sales_csv,
    summarize_sales_market,
)
from app.tools.market_validation.seoul_store_csv import keywords_for_business
from app.tools.market_validation.trend_query_builder import (
    TrendQueryInput,
    build_food_trend_query_plan,
)
from app.tools.market_validation.trend_research_client import (
    TrendEvidenceItem,
    build_trend_research_result,
)

PROJECT_ROOT = Path(__file__).resolve().parents[5]


def run_market_research(request: AgentRunRequest) -> AgentRunResponse:
    region_resolution = resolve_seoul_district(_region(request))
    if region_resolution.district is None:
        return _needs_more_input(
            request,
            detail=region_resolution.note,
            action="서울시 자치구, 행정동 또는 동 이름 입력",
        )

    api_key = _seoul_openapi_key(request)
    if not api_key:
        return _blocked(
            request,
            summary="서울시 API 인증키가 없어 시장분석 데이터를 수집할 수 없습니다.",
            detail=".env 또는 환경변수에 SEOUL_OPENAPI_KEY를 설정해야 합니다.",
            action="SEOUL_OPENAPI_KEY 설정",
        )

    csv_path = _sales_csv_path(request)
    fallback_used = False
    try:
        fetch_result = fetch_sales_rows_from_api(
            api_key, stdr_yyqu_cd=_input_text(request, "stdr_yyqu_cd") or None
        )
        refresh_sales_csv(csv_path, fetch_result)
        api_refresh: dict[str, Any] = {
            "status": "completed",
            "fetched_at": fetch_result.fetched_at,
            "list_total_count": fetch_result.list_total_count,
            "result_code": fetch_result.result_code,
            "result_message": fetch_result.result_message,
        }
    except SeoulSalesApiError as exc:
        if not csv_path.exists():
            return _blocked(
                request,
                summary="서울시 추정매출 API 호출에 실패했고 사용할 기존 CSV도 없습니다.",
                detail=f"서울시 추정매출 API 실패 원인: {exc}",
                action="API 키와 네트워크 상태 확인 후 다시 실행",
            )
        fallback_used = True
        api_refresh = {
            "status": "failed_fallback_csv_used",
            "error": str(exc),
        }

    try:
        summary = summarize_sales_market(
            csv_path,
            requested_region=region_resolution.input_region,
            business_keywords=_business_keywords(request),
            api_refresh=api_refresh,
            fallback_used=fallback_used,
        )
    except SeoulSalesCsvError as exc:
        return _blocked(
            request,
            summary="서울시 추정매출 CSV를 시장분석에 사용할 수 없습니다.",
            detail=str(exc),
            action="CSV 컬럼, 행정동명, 업종 매핑 확인",
        )

    totals = summary.totals
    derived = summary.derived
    local_interpretation = _local_market_interpretation(
        request,
        summary.requested_region,
        region_resolution.district,
        totals,
        derived,
    )
    playbook_finding = _playbook_finding(request, "market_research")
    source_note = (
        "시장분석 실행 시 서울시 추정매출 API를 호출해 CSV를 갱신한 뒤 분석했습니다."
        if not fallback_used
        else "서울시 추정매출 API 갱신에 실패해 기존 CSV로 분석했습니다."
    )
    local_summary = (
        f" {local_interpretation.requested_region} 내부 세부 상권은 후보 입지 유형별로 따로 검증해야 합니다."
        if local_interpretation
        else ""
    )
    manager_brief = build_manager_brief(summary, local_interpretation)
    manager_handoff_action = build_manager_handoff_action(summary)
    recommendation_findings, trend_evidence = _recommendation_outputs(request, summary)

    return AgentRunResponse(
        request_id=request.request_id,
        agent="시장조사 에이전트",
        status="completed",
        summary=(
            f"{summary.requested_region}의 {', '.join(summary.business_keywords)} 관련 "
            f"업종 추정매출을 서울시 행정동 데이터 기준으로 요약했습니다."
            f"{local_summary}"
        ),
        findings=[
            manager_brief,
            *recommendation_findings,
            AgentFinding(
                title="추정매출 규모",
                detail=(
                    f"기준 년분기 {summary.latest_period}에서 분석 행정동 "
                    f"{', '.join(summary.analyzed_admin_dongs)}의 관련 업종 "
                    f"당월 추정매출은 {totals['sales_amount']:,.0f}원, "
                    f"매출 건수는 {totals['sales_count']:,.0f}건입니다."
                ),
                impact="high",
                evidence_ids=["ev_seoul_sales_csv"],
            ),
            AgentFinding(
                title="객단가와 요일 구조",
                detail=(
                    f"추정 객단가는 약 {derived['average_ticket']:,.0f}원입니다. "
                    f"주중 매출 비중은 {derived['weekday_share'] * 100:.1f}%, "
                    f"주말 매출 비중은 {derived['weekend_share'] * 100:.1f}%입니다."
                ),
                impact="medium",
                evidence_ids=["ev_seoul_sales_csv"],
            ),
            AgentFinding(
                title="시간대·고객층 신호",
                detail=(
                    f"매출이 가장 큰 시간대는 {derived['top_time_slot']}이고, "
                    f"가장 큰 연령대 신호는 {derived['top_age_group']}입니다. "
                    f"여성 매출 비중은 {derived['female_share'] * 100:.1f}%입니다."
                ),
                impact="medium",
                evidence_ids=["ev_seoul_sales_csv"],
            ),
            AgentFinding(
                title="분석 단위 한계",
                detail=(
                    f"{summary.region_note} 골목·역세권·후보 점포 반경 단위 매출은 "
                    "별도 상권/좌표 데이터 확인이 필요합니다."
                ),
                impact="medium",
                evidence_ids=["ev_seoul_sales_csv"],
            ),
        ]
        + _local_market_findings(local_interpretation)
        + ([playbook_finding] if playbook_finding else []),
        risks=[
            AgentRisk(
                type="market",
                level="medium",
                description=(
                    "행정동 추정매출은 후보 점포 반경의 실제 매출, 임대료, 경쟁 강도를 대체하지 못합니다."
                ),
                recommended_action=(
                    "후보지 반경 300~500m의 실제 경쟁 점포, 가격대, 임대료, 시간대별 유동 동선을 별도로 확인합니다."
                ),
            )
        ]
        + _local_market_risks(local_interpretation),
        next_actions=[
            manager_handoff_action,
            AgentNextAction(
                title="후보지 반경 경쟁 점포 현장 확인",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="상권·입지 분석으로 후보지 단위 검증",
                owner="agent",
                due_hint="시장 신호 확인 후",
                priority="P2",
            ),
        ]
        + _local_market_actions(local_interpretation),
        evidence=[
            AgentEvidence(
                id="ev_seoul_sales_csv",
                source_name="서울시 상권분석서비스 추정매출-행정동 데이터",
                source_url="http://openapi.seoul.go.kr:8088",
                checked_at=date.today().isoformat(),
                note=source_note,
            )
        ]
        + trend_evidence,
        confidence=AgentConfidence(
            score=0.82 if not fallback_used and not local_interpretation else 0.78,
            reason=(
                "서울시 추정매출 API 갱신 데이터와 행정동 단위 CSV 집계를 사용했습니다."
                if not local_interpretation
                else "서울시 추정매출 API 갱신 데이터와 행정동 단위 CSV 집계를 사용했고, 세부 입지는 수치 신호 기반 검증 가설로 보강했습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="market_validation",
            suggested_next_agent="market_validation_competitive_positioning",
            reason="시장 신호를 경쟁자·대체재 포지셔닝과 연결해야 합니다.",
        ),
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


def _seoul_openapi_key(request: AgentRunRequest) -> str:
    from_input = _input_text(request, "seoul_openapi_key")
    if from_input:
        return from_input
    env_value = os.getenv("SEOUL_OPENAPI_KEY") or os.getenv("SEOUL_OEPNAPI_KEY")
    if env_value:
        return env_value
    return _read_env_file_key("SEOUL_OPENAPI_KEY") or _read_env_file_key(
        "SEOUL_OEPNAPI_KEY"
    )


def _sales_csv_path(request: AgentRunRequest) -> Path:
    configured = (
        _input_text(request, "sales_csv_path")
        or os.getenv("SEOUL_SALES_CSV_PATH")
        or _read_env_file_key("SEOUL_SALES_CSV_PATH")
        or "backend/app/data/market_validation/VwsmAdstrdSelngW.csv"
    )
    return _project_path(configured)


def _business_keywords(request: AgentRunRequest) -> list[str]:
    input_keywords = _as_list(request.inputs.get("business_keywords"))
    if input_keywords:
        return input_keywords
    return keywords_for_business(
        _business_idea(request),
        _business_type(request),
        _input_text(request, "business_type"),
    )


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


def _local_market_interpretation(
    request: AgentRunRequest,
    requested_region: str,
    district: str,
    totals: dict[str, float],
    derived: dict[str, Any],
) -> Any | None:
    if _business_type(request) != "cafe":
        return None
    return interpret_local_cafe_market(
        requested_region=requested_region,
        district=district,
        sales_amount=totals.get("sales_amount", 0.0),
        sales_count=totals.get("sales_count", 0.0),
        average_ticket=derived.get("average_ticket", 0.0),
        weekday_share=derived.get("weekday_share", 0.0),
        top_time_slot=str(derived.get("top_time_slot", "")),
        top_age_group=str(derived.get("top_age_group", "")),
    )


def _local_market_findings(local_interpretation: Any | None) -> list[AgentFinding]:
    if local_interpretation is None:
        return []
    submarket_detail = " / ".join(
        f"{item.name}: {item.character} "
        f"타깃은 {item.target_customer}, 검증 초점은 {item.validation_focus}"
        for item in local_interpretation.submarket_hypotheses
    )
    return [
        AgentFinding(
            title=f"{local_interpretation.requested_region} 세부 상권 가설",
            detail=f"{local_interpretation.summary} {submarket_detail}",
            impact="high",
            evidence_ids=[],
        ),
        AgentFinding(
            title="경쟁 환경 해석",
            detail=" / ".join(local_interpretation.competition_notes),
            impact="high",
            evidence_ids=["ev_seoul_sales_csv"],
        ),
        AgentFinding(
            title="MVP 검증 제안",
            detail=" / ".join(local_interpretation.mvp_suggestions),
            impact="high",
            evidence_ids=[],
        ),
        AgentFinding(
            title="출처 확인 필요 항목",
            detail=" / ".join(local_interpretation.source_check_items),
            impact="medium",
            evidence_ids=[],
        ),
    ]


def _recommendation_outputs(
    request: AgentRunRequest,
    summary: Any,
) -> tuple[list[AgentFinding], list[AgentEvidence]]:
    recommendations = getattr(summary, "recommendations", [])
    if not recommendations:
        return [], []
    top_items = recommendations[:5]
    matrix_detail = " / ".join(
        f"{item.admin_dong_name}×{item.service_name}: "
        f"{item.sales_amount:,.0f}원, {item.sales_count:,.0f}건, "
        f"객단가 {item.average_ticket:,.0f}원, "
        f"{item.top_time_slot}, {item.top_age_group}"
        for item in top_items
    )
    item_detail = " / ".join(
        f"{item.admin_dong_name}: {item.recommended_item} - {item.rationale}"
        for item in top_items[:3]
    )
    trend_plan = _trend_query_plan(summary.requested_region, top_items[0])
    trend_result = build_trend_research_result(
        trend_plan,
        request.inputs.get("trend_evidence"),
    )
    trend_findings = _trend_findings(trend_plan, trend_result.accepted_evidence)
    trend_evidence = _trend_agent_evidence(trend_result.accepted_evidence)
    findings = [
        AgentFinding(
            title="행정동·업종 추천 매트릭스",
            detail=matrix_detail,
            impact="high",
            evidence_ids=["ev_seoul_sales_csv"],
        ),
        AgentFinding(
            title="추천 아이템 후보",
            detail=item_detail,
            impact="high",
            evidence_ids=["ev_seoul_sales_csv"],
        ),
    ]
    findings.extend(trend_findings)
    return findings, trend_evidence


def _trend_query_plan(region: str, item: Any) -> Any:
    return build_food_trend_query_plan(
        TrendQueryInput(
            region=region,
            admin_dong=item.admin_dong_name,
            service_name=item.service_name,
            top_time_slot=item.top_time_slot,
            top_age_group=item.top_age_group,
            positioning=item.recommended_item,
        )
    )


def _trend_findings(
    plan: Any,
    accepted_evidence: list[TrendEvidenceItem],
) -> list[AgentFinding]:
    if not accepted_evidence:
        return [
            AgentFinding(
                title="추천 후보별 트렌드 조회 계획",
                detail=(
                    f"우선 조회 주제는 '{plan.topic}'입니다. "
                    f"검색 질의 후보: {' / '.join(plan.queries[:3])}. "
                    "조회된 출처가 있을 때만 메뉴 트렌드를 최종 추천으로 승격합니다."
                ),
                impact="medium",
                evidence_ids=[],
            )
        ]
    evidence_ids = [
        f"ev_trend_{index}" for index, _ in enumerate(accepted_evidence, start=1)
    ]
    trend_detail = " / ".join(
        f"{item.source_name}: {item.title}"
        + (f" ({', '.join(item.trend_keywords)})" if item.trend_keywords else "")
        + (f" - {item.relevance_reason}" if item.relevance_reason else "")
        for item in accepted_evidence
    )
    return [
        AgentFinding(
            title="출처 기반 트렌드 근거",
            detail=(
                f"'{plan.topic}' 후보와 연결되는 외부 트렌드 근거입니다. "
                f"{trend_detail}"
            ),
            impact="high",
            evidence_ids=evidence_ids,
        )
    ]


def _trend_agent_evidence(items: list[TrendEvidenceItem]) -> list[AgentEvidence]:
    return [
        AgentEvidence(
            id=f"ev_trend_{index}",
            source_name=item.source_name,
            source_url=item.url,
            checked_at=date.today().isoformat(),
            note=(
                f"추천 후보 트렌드 근거"
                + (f", 발행일 {item.published_at}" if item.published_at else "")
            ),
        )
        for index, item in enumerate(items, start=1)
    ]


def _local_market_risks(local_interpretation: Any | None) -> list[AgentRisk]:
    if local_interpretation is None:
        return []
    return [
        AgentRisk(
            type="market",
            level="high",
            description=(
                f"{local_interpretation.requested_region} 안에서도 입지 유형별 고객과 경쟁 구도가 달라 "
                "자치구 평균만 보고 입지를 고르면 판단이 빗나갈 수 있습니다."
            ),
            recommended_action=(
                "후보 구역을 하나로 좁힌 뒤 반경 경쟁 점포, 임대료, 유동 동선, 리뷰 키워드를 확인합니다."
            ),
        )
    ]


def _local_market_actions(local_interpretation: Any | None) -> list[AgentNextAction]:
    if local_interpretation is None:
        return []
    return [
        AgentNextAction(
            title=f"{local_interpretation.requested_region} 후보 입지 유형 1개 선택",
            owner="user",
            due_hint="다음 단계",
            priority="P1",
        ),
        AgentNextAction(
            title="구역별 타깃 고객과 대표 메뉴 MVP 분리",
            owner="agent",
            due_hint="후보 구역 선택 후",
            priority="P1",
        ),
    ]


def _needs_more_input(
    request: AgentRunRequest,
    *,
    detail: str,
    action: str,
) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="시장조사 에이전트",
        status="needs_more_input",
        summary="시장분석을 위해 추가 입력이 필요합니다.",
        findings=[
            AgentFinding(title="추가 입력 필요", detail=detail, impact="medium")
        ],
        risks=[],
        next_actions=[
            AgentNextAction(
                title=action,
                owner="user",
                due_hint="다음 응답",
                priority="P1",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.30,
            reason="시장분석에 필요한 지역 또는 업종 단서가 부족합니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="market_validation",
            suggested_next_agent="market_validation_market_research",
            reason="입력이 보강되면 시장조사 서브에이전트를 다시 실행할 수 있습니다.",
        ),
    )


def _blocked(
    request: AgentRunRequest,
    *,
    summary: str,
    detail: str,
    action: str,
) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent="시장조사 에이전트",
        status="blocked",
        summary=summary,
        findings=[AgentFinding(title="시장 데이터 사용 불가", detail=detail, impact="high")],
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


def _as_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    if not text:
        return []
    return [item.strip() for item in text.split(",") if item.strip()]


def _read_env_file_key(key: str) -> str:
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return ""
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if not line or line.lstrip().startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            if name.strip() == key:
                return value.strip().strip("\"'")
    except OSError:
        return ""
    return ""


def _project_path(configured: str) -> Path:
    path = Path(configured)
    if path.is_absolute():
        return path
    return PROJECT_ROOT / path
