from datetime import date
from typing import Any

from app.agents.subagents.trade_area_location.common import (
    COMPETITION_FOOT_TRAFFIC,
    STORE_EVALUATION,
    as_dict,
    as_list,
    competition_level,
    evidence_ids,
    input_evidence,
    is_real_trade_area_data,
    missing_required,
    number,
    trade_area_data_detail,
)
from app.agents.subagents.trade_area_location.report_schema import (
    build_trade_area_report,
    summarize_trade_area_report,
)
from app.schemas.agent_contract import (
    AgentConfidence,
    AgentFinding,
    AgentHandoff,
    AgentNextAction,
    AgentRisk,
    AgentRunRequest,
    AgentRunResponse,
    ImpactLevel,
)


def run_trade_area_analysis(request: AgentRunRequest) -> AgentRunResponse:
    inputs = request.inputs
    region = request.region or inputs.get("region") or "후보 지역 미입력"
    business_type = (
        request.business_type or inputs.get("business_type") or "업종 미입력"
    )
    competitors = as_list(inputs.get("competitors"))
    footfall = as_dict(inputs.get("footfall"))
    trade_area_data = as_dict(inputs.get("trade_area_data"))
    candidate_site = as_dict(inputs.get("candidate_site"))
    region_normalization = as_dict(inputs.get("region_normalization"))
    data_provider_status = as_dict(inputs.get("data_provider_status"))
    nearby_facilities = as_list(inputs.get("nearby_facilities"))
    target_customers = as_list(inputs.get("target_customers"))
    concept = str(inputs.get("concept") or "")
    playbook_lens = _playbook_lens(
        business_type=str(business_type),
        active_playbooks=request.active_playbooks,
        playbook_context=as_dict(inputs.get("playbook_context")),
    )
    missing = missing_required(
        {"business_type": business_type, "region": region},
        invalid_values={"업종 미입력", "후보 지역 미입력"},
    )
    current_competition_level = competition_level(len(competitors))
    scorecard = _scorecard(
        competitors=competitors,
        target_customers=target_customers,
        nearby_facilities=nearby_facilities,
        footfall=footfall,
        concept=concept,
        trade_area_data=trade_area_data,
        playbook_lens=playbook_lens,
    )
    data_coverage = _data_coverage(
        trade_area_data=trade_area_data,
        footfall=footfall,
        candidate_site=candidate_site,
    )
    trade_area_report = build_trade_area_report(
        region=region,
        business_type=business_type,
        trade_area_data=trade_area_data,
        region_normalization=region_normalization,
        scorecard=scorecard,
        data_coverage=data_coverage,
    )
    evidence = input_evidence(inputs)

    return AgentRunResponse(
        request_id=request.request_id,
        agent="상권분석 에이전트",
        status="completed",
        summary=_summary(
            region=region,
            business_type=business_type,
            missing=missing,
            current_competition_level=current_competition_level,
            trade_area_data=trade_area_data,
        ),
        findings=[
            AgentFinding(
                title="종합 진단",
                detail=_diagnosis_detail(
                    region=region,
                    business_type=business_type,
                    concept=concept,
                    missing=missing,
                    current_competition_level=current_competition_level,
                    confidence_score=_confidence_score(
                        missing=missing,
                        competitors=competitors,
                        footfall=footfall,
                        trade_area_data=trade_area_data,
                        region_normalization=region_normalization,
                        playbook_lens=playbook_lens,
                    ),
                    trade_area_data=trade_area_data,
                ),
                impact="high"
                if missing or current_competition_level == "high"
                else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="상권 범위",
                detail=f"분석 대상은 {region}이며, 행정동·역세권·반경 기준을 분리해 비교해야 합니다.",
                impact="medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="업종별 판단 기준",
                detail=_playbook_lens_detail(playbook_lens),
                impact="medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="업종별 실데이터 해석",
                detail=_business_lens_data_detail(
                    playbook_lens=playbook_lens,
                    trade_area_data=trade_area_data,
                    target_customers=target_customers,
                    nearby_facilities=nearby_facilities,
                ),
                impact="medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="실데이터 핵심 지표",
                detail=_market_metrics_detail(trade_area_data),
                impact="low" if _has_market_metrics(trade_area_data) else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="지역 정규화",
                detail=_region_normalization_detail(region_normalization),
                impact="low" if _has_region_codes(region_normalization) else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="데이터 품질 경고",
                detail=_data_quality_detail(
                    trade_area_data=trade_area_data,
                    region_normalization=region_normalization,
                    data_provider_status=data_provider_status,
                ),
                impact="medium"
                if _data_quality_warnings(
                    trade_area_data=trade_area_data,
                    region_normalization=region_normalization,
                    data_provider_status=data_provider_status,
                )
                else "low",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="의사결정 권고",
                detail=_decision_recommendation_detail(
                    scorecard=scorecard,
                    trade_area_data=trade_area_data,
                    region_normalization=region_normalization,
                    playbook_lens=playbook_lens,
                ),
                impact=_decision_recommendation_impact(
                    scorecard=scorecard,
                    trade_area_data=trade_area_data,
                ),
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="수요 신호",
                detail=_demand_signal_detail(
                    target_customers=target_customers,
                    nearby_facilities=nearby_facilities,
                ),
                impact="medium" if target_customers or nearby_facilities else "high",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="경쟁 강도",
                detail=_competition_detail(
                    competitors=competitors,
                    trade_area_data=trade_area_data,
                    current_competition_level=current_competition_level,
                ),
                impact=current_competition_level,
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="고객·시간대 가설",
                detail=_customer_time_hypothesis_detail(
                    target_customers=target_customers,
                    nearby_facilities=nearby_facilities,
                    trade_area_data=trade_area_data,
                ),
                impact="medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="접근성·유동",
                detail=(
                    "시간대별 유동 또는 현장 관찰값이 제공되었습니다."
                    if footfall
                    else "시간대별 유동, 역·버스 접근성, 보행 동선 확인이 필요합니다."
                ),
                impact="low" if footfall else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="데이터 출처 상태",
                detail=trade_area_data_detail(trade_area_data),
                impact="low" if is_real_trade_area_data(trade_area_data) else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="상권 점수표",
                detail=_format_scorecard(scorecard),
                impact=_scorecard_impact(scorecard),
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="데이터 커버리지",
                detail=_format_coverage(data_coverage),
                impact="low"
                if all(item["status"] == "확보" for item in data_coverage)
                else "medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="리포트 payload v1",
                detail=summarize_trade_area_report(trade_area_report),
                impact="medium" if trade_area_report.get("warnings") else "low",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="수익성 예비진단",
                detail=_profitability_probe(
                    trade_area_data=trade_area_data,
                    candidate_site=candidate_site,
                ),
                impact="medium",
                evidence_ids=evidence_ids(evidence),
            ),
            AgentFinding(
                title="대체 매출 시나리오",
                detail=_sales_scenario_detail(
                    trade_area_data=trade_area_data,
                    playbook_lens=playbook_lens,
                ),
                impact="medium"
                if number(trade_area_data.get("monthly_avg_sales")) <= 0
                else "low",
                evidence_ids=evidence_ids(evidence),
            ),
        ],
        risks=_risks(
            missing=missing,
            current_competition_level=current_competition_level,
            competitors=competitors,
            footfall=footfall,
            trade_area_data=trade_area_data,
            candidate_site=candidate_site,
            region_normalization=region_normalization,
        ),
        next_actions=_next_actions(
            missing=missing,
            competitors=competitors,
            footfall=footfall,
            trade_area_data=trade_area_data,
            nearby_facilities=nearby_facilities,
            concept=concept,
            region_normalization=region_normalization,
            playbook_lens=playbook_lens,
        ),
        evidence=evidence,
        confidence=AgentConfidence(
            score=_confidence_score(
                missing=missing,
                competitors=competitors,
                footfall=footfall,
                trade_area_data=trade_area_data,
                region_normalization=region_normalization,
                playbook_lens=playbook_lens,
            ),
            reason=_confidence_reason(
                missing=missing,
                footfall=footfall,
                trade_area_data=trade_area_data,
                region_normalization=region_normalization,
            ),
        ),
        handoff=_handoff(missing, competitors, footfall, trade_area_data),
        artifacts={"trade_area_report": trade_area_report},
    )


def _summary(
    *,
    region: object,
    business_type: object,
    missing: list[str],
    current_competition_level: ImpactLevel,
    trade_area_data: dict[str, Any],
) -> str:
    if missing:
        return f"{region}의 {business_type} 상권은 핵심 입력이 부족해 정보 보강이 먼저 필요합니다."
    if (
        current_competition_level == "high"
        and number(trade_area_data.get("monthly_avg_sales")) <= 0
    ):
        return (
            f"{region}의 {business_type} 상권은 조건부 보류입니다. 경쟁 과밀은 확인됐지만 "
            "월평균 매출이 미확보라 객단가·일판매잔수·후보 점포 월세를 먼저 검증해야 합니다."
        )
    if current_competition_level == "high":
        return (
            f"{region}의 {business_type} 상권은 경쟁 과밀과 차별화 검증이 우선입니다."
        )
    return f"{region}의 {business_type} 상권은 1차 검토 가능하며 점포 조건과 비용 리스크를 이어서 봐야 합니다."


def _diagnosis_detail(
    *,
    region: object,
    business_type: object,
    concept: str,
    missing: list[str],
    current_competition_level: ImpactLevel,
    confidence_score: float,
    trade_area_data: dict[str, Any],
) -> str:
    if missing:
        verdict = "정보 보강 필요"
        detail = (
            "후보지 판단보다 업종, 지역, 콘셉트, 기본 상권 데이터 정리가 우선입니다."
        )
    elif current_competition_level == "high":
        verdict = "주의 검토"
        detail = "경쟁 과밀 신호가 있어 차별화, 임대료 부담, 객단가 방어 가능성을 먼저 검증해야 합니다."
    elif confidence_score >= 0.7:
        verdict = "검토 가능"
        detail = "기초 데이터가 일부 확보되어 다음 단계의 점포·비용 검토로 넘어갈 수 있습니다."
    else:
        verdict = "보수적 검토"
        detail = "외부 상권 데이터와 시간대별 현장 유동이 부족해 현장 확인 후 재판단해야 합니다."

    data_mode = "외부 데이터 포함" if trade_area_data else "사용자 입력 중심"
    concept_label = concept or "콘셉트 미입력"
    return (
        f"판정: {verdict}. 지역: {region}. 업종: {business_type}. "
        f"콘셉트: {concept_label}. 데이터 모드: {data_mode}. {detail}"
    )


def _scorecard(
    *,
    competitors: list[Any],
    target_customers: list[Any],
    nearby_facilities: list[Any],
    footfall: dict[str, Any],
    concept: str,
    trade_area_data: dict[str, Any],
    playbook_lens: dict[str, Any],
) -> list[dict[str, object]]:
    demand_score = _demand_score(
        target_customers=target_customers,
        nearby_facilities=nearby_facilities,
        trade_area_data=trade_area_data,
    )
    competition_score = _competition_score(
        competitors=competitors,
        trade_area_data=trade_area_data,
    )
    access_score = _access_score(footfall=footfall, trade_area_data=trade_area_data)
    pattern_score = _pattern_score(concept=concept, playbook_lens=playbook_lens)
    data_score = _data_score(trade_area_data)
    return [
        _score_item(
            "수요", demand_score, "고객군과 배후시설 입력 여부 기준의 1차 점수입니다."
        ),
        _score_item(
            "경쟁", competition_score, "경쟁점 수가 많을수록 보수적으로 점수화했습니다."
        ),
        _score_item(
            "접근성·유동",
            access_score,
            "시간대별 유동 또는 현장 관찰값 여부를 반영했습니다.",
        ),
        _score_item(
            "소비 패턴 적합성",
            pattern_score,
            "콘셉트가 있어야 체류/회전/목적방문 판단이 가능합니다.",
        ),
        _score_item(
            "데이터 신뢰도", data_score, "외부 상권 데이터 확보 여부를 반영했습니다."
        ),
    ]


def _score_item(title: str, score: int, rationale: str) -> dict[str, object]:
    if score >= 70:
        level = "양호"
    elif score >= 50:
        level = "주의"
    else:
        level = "취약"
    return {"title": title, "score": score, "level": level, "rationale": rationale}


def _demand_score(
    *,
    target_customers: list[Any],
    nearby_facilities: list[Any],
    trade_area_data: dict[str, Any],
) -> int:
    score = 40
    if target_customers:
        score += 12
    if nearby_facilities:
        score += 12
    if number(trade_area_data.get("daily_footfall")):
        score += 10
    if number(trade_area_data.get("resident_population")) or number(
        trade_area_data.get("worker_population")
    ):
        score += 10
    if number(trade_area_data.get("monthly_avg_sales")):
        score += 8
    return min(score, 85)


def _competition_score(
    *, competitors: list[Any], trade_area_data: dict[str, Any]
) -> int:
    competitor_count = len(competitors)
    same_category_count = int(
        number(
            trade_area_data.get("same_category_store_count")
            or trade_area_data.get("store_count")
        )
    )
    warning = str(trade_area_data.get("competition_warning") or "")
    if competitor_count >= 8 or warning == "위험" or same_category_count >= 80:
        return 30
    if competitor_count >= 3 or warning == "주의" or same_category_count >= 30:
        return 55
    if competitor_count or same_category_count:
        return 68
    return 45


def _access_score(*, footfall: dict[str, Any], trade_area_data: dict[str, Any]) -> int:
    if len(footfall) >= 4:
        return 78
    if footfall or number(trade_area_data.get("daily_footfall")):
        return 68
    return 45


def _pattern_score(*, concept: str, playbook_lens: dict[str, Any]) -> int:
    score = 40
    if concept:
        score += 18
    if playbook_lens.get("source") != "generic":
        score += 12
    if playbook_lens.get("fit_checks"):
        score += 8
    return min(score, 78)


def _data_score(trade_area_data: dict[str, Any]) -> int:
    if not trade_area_data:
        return 35
    score = 58
    if is_real_trade_area_data(trade_area_data):
        score += 15
    if _has_market_metrics(trade_area_data):
        score += 8
    if _data_quality_warnings(trade_area_data):
        score -= 12
    return max(35, min(score, 85))


def _format_scorecard(scorecard: list[dict[str, object]]) -> str:
    overall = _overall_score(scorecard)
    verdict = _score_verdict(overall)
    items = " / ".join(
        f"{item['title']}={item['score']}점({item['level']})" for item in scorecard
    )
    return f"종합={overall}점({verdict}) / {items}"


def _overall_score(scorecard: list[dict[str, object]]) -> int:
    if not scorecard:
        return 0
    weights = {
        "수요": 0.28,
        "경쟁": 0.22,
        "접근성·유동": 0.2,
        "소비 패턴 적합성": 0.15,
        "데이터 신뢰도": 0.15,
    }
    total = 0.0
    used_weight = 0.0
    for item in scorecard:
        title = str(item.get("title"))
        weight = weights.get(title, 0.2)
        total += number(item.get("score")) * weight
        used_weight += weight
    if used_weight <= 0:
        return 0
    return round(total / used_weight)


def _score_verdict(score: int) -> str:
    if score >= 70:
        return "진행 검토"
    if score >= 55:
        return "조건부 검토"
    if score >= 45:
        return "추가 검증"
    return "보류"


def _scorecard_impact(scorecard: list[dict[str, object]]) -> ImpactLevel:
    weak_count = sum(1 for item in scorecard if item["level"] == "취약")
    if weak_count >= 2:
        return "high"
    if weak_count == 1:
        return "medium"
    return "low"


def _decision_recommendation_detail(
    *,
    scorecard: list[dict[str, object]],
    trade_area_data: dict[str, Any],
    region_normalization: dict[str, Any],
    playbook_lens: dict[str, Any],
) -> str:
    weak_items = [
        str(item["title"]) for item in scorecard if item.get("level") == "취약"
    ]
    caution_items = [
        str(item["title"]) for item in scorecard if item.get("level") == "주의"
    ]
    monthly_sales_missing = number(trade_area_data.get("monthly_avg_sales")) <= 0
    high_competition = _same_category_store_count(trade_area_data) >= 80
    has_region_code = _has_region_codes(region_normalization)
    overall_score = _overall_score(scorecard)
    overall_verdict = _score_verdict(overall_score)

    if high_competition and monthly_sales_missing:
        decision = "조건부 보류"
        reason = "동종 업소 밀도는 높지만 월평균 매출이 미확보라 매출 방어력을 아직 판단할 수 없습니다."
        gate = "객단가·일판매잔수 가정, 경쟁점 10곳 가격대, 후보 점포 월세를 먼저 채워야 합니다."
    elif weak_items:
        decision = "추가 검증 후 판단"
        reason = f"취약 항목은 {', '.join(weak_items)}입니다."
        gate = "취약 항목을 현장 조사 또는 추가 provider 데이터로 보강해야 합니다."
    elif not has_region_code:
        decision = "지역 정규화 보강"
        reason = "행정/상권 코드가 충분하지 않아 조회 단위가 흔들릴 수 있습니다."
        gate = (
            "후보지 주소 또는 좌표를 확보해 행정동·법정동·상권영역을 확정해야 합니다."
        )
    else:
        decision = "입지 검증 진행"
        reason = "기초 데이터 기준으로 다음 단계 검증은 가능합니다."
        gate = "점포 후보의 임대료, 면적, 전면 가시성, 시간대별 유동을 붙여야 합니다."

    lens_label = str(playbook_lens.get("label") or "일반 업종")
    caution_text = f" 주의 항목: {', '.join(caution_items)}." if caution_items else ""
    return (
        f"판정={decision}. 종합점수={overall_score}점({overall_verdict}). 기준={lens_label}. {reason}{caution_text} "
        f"다음 게이트: {gate}"
    )


def _decision_recommendation_impact(
    *, scorecard: list[dict[str, object]], trade_area_data: dict[str, Any]
) -> ImpactLevel:
    if (
        _same_category_store_count(trade_area_data) >= 80
        and number(trade_area_data.get("monthly_avg_sales")) <= 0
    ):
        return "high"
    return _scorecard_impact(scorecard)


def _competition_detail(
    *,
    competitors: list[Any],
    trade_area_data: dict[str, Any],
    current_competition_level: ImpactLevel,
) -> str:
    same_category_count = _same_category_store_count(trade_area_data)
    store_count = int(number(trade_area_data.get("store_count")))
    samples = _competitor_sample_names(competitors)
    parts = [
        f"현재 경쟁 강도는 {current_competition_level}입니다.",
        f"provider에서 확인된 동종/상권 업소 지표는 동종 {same_category_count}개, 전체 {store_count}개입니다.",
    ]
    if competitors:
        parts.append(
            f"경쟁 후보 샘플은 {len(competitors)}개이며 대표 샘플은 {samples}입니다."
        )
    if same_category_count >= 80:
        parts.append(
            "과밀 상권으로 보며, 메뉴·가격·회전율·픽업 동선 중 최소 2개 이상의 차별화가 필요합니다."
        )
    elif same_category_count >= 30:
        parts.append("주의 상권으로 보며, 직접 경쟁점과 간접 대체재를 분리해야 합니다.")
    else:
        parts.append("숫자상 과밀 신호는 제한적이지만 현장 경쟁점 확인은 필요합니다.")
    return " ".join(parts)


def _competitor_sample_names(competitors: list[Any], *, limit: int = 5) -> str:
    names = []
    for competitor in competitors[:limit]:
        if isinstance(competitor, dict):
            names.append(
                str(competitor.get("name") or competitor.get("category") or "미상")
            )
        elif competitor:
            names.append(str(competitor))
    return ", ".join(names) if names else "미확보"


def _customer_time_hypothesis_detail(
    *,
    target_customers: list[Any],
    nearby_facilities: list[Any],
    trade_area_data: dict[str, Any],
) -> str:
    customer_text = _join_limited(target_customers, limit=3)
    facility_text = _facility_summary(nearby_facilities)
    time_metrics = _metric_dict_summary(
        trade_area_data.get("footfall_by_time") or trade_area_data.get("sales_by_time")
    )
    customer_metrics = _metric_dict_summary(
        trade_area_data.get("footfall_by_customer")
        or trade_area_data.get("sales_by_customer")
    )
    if _has_university_signal(target_customers, nearby_facilities):
        hypothesis = "등교 전, 점심·공강, 하교 후 시간대를 분리해 테이크아웃 전환율을 봐야 합니다."
    else:
        hypothesis = "평일/주말과 점심/저녁 피크를 나누어 방문 목적을 검증해야 합니다."
    return (
        f"고객군={customer_text}. 배후시설={facility_text}. {hypothesis} "
        f"시간대 데이터={time_metrics}. 고객층 데이터={customer_metrics}."
    )


def _metric_dict_summary(value: Any, *, limit: int = 4) -> str:
    if not isinstance(value, dict) or not value:
        return "미확보"
    return ", ".join(f"{key}:{item}" for key, item in list(value.items())[:limit])


def _data_coverage(
    *,
    trade_area_data: dict[str, Any],
    footfall: dict[str, Any],
    candidate_site: dict[str, Any],
) -> list[dict[str, str]]:
    return [
        _coverage_item(
            label="업소수·경쟁점",
            has_data=bool(
                trade_area_data.get("store_count")
                or trade_area_data.get("store_samples")
            ),
            source=_coverage_source(trade_area_data, "SEMAS 상가업소 API"),
            next_action="반경/법정동 단위로 세분화하면 경쟁 과밀 구간을 더 잘 볼 수 있습니다.",
        ),
        _coverage_item(
            label="월평균 매출",
            has_data=bool(trade_area_data.get("monthly_avg_sales")),
            source="서울시 상권분석서비스 또는 카드/상권 매출 데이터 필요",
            next_action="서울 지역이면 우리마을가게 상권분석서비스 매출 데이터를 추가 연결합니다.",
        ),
        _coverage_item(
            label="유동인구",
            has_data=bool(trade_area_data.get("daily_footfall") or footfall),
            source="서울 생활인구/상권 유동인구 또는 현장 관찰 필요",
            next_action="요일·시간대별 유동을 분리해서 구매 전환 가능성을 보강합니다.",
        ),
        _coverage_item(
            label="주거·직장·세대",
            has_data=bool(
                trade_area_data.get("resident_population")
                or trade_area_data.get("worker_population")
                or trade_area_data.get("households")
            ),
            source="서울시 상권분석서비스 또는 통계청 인구 데이터 필요",
            next_action="평일/주말, 주거형/오피스형 상권 구분에 사용합니다.",
        ),
        _coverage_item(
            label="임대료·권리금",
            has_data=bool(
                candidate_site.get("monthly_rent") or trade_area_data.get("rent_market")
            ),
            source="후보 점포 입력 또는 부동산 매물/현장 조사 필요",
            next_action="BEP와 월세 부담률 진단으로 연결합니다.",
        ),
    ]


def _coverage_item(
    *, label: str, has_data: bool, source: str, next_action: str
) -> dict[str, str]:
    return {
        "label": label,
        "status": "확보" if has_data else "미확보",
        "source": source,
        "next_action": next_action,
    }


def _coverage_source(data: dict[str, Any], default: str) -> str:
    meta = as_dict(data.get("_meta"))
    return str(meta.get("provider_label") or default)


def _format_coverage(data_coverage: list[dict[str, str]]) -> str:
    return " / ".join(
        f"{item['label']}={item['status']}({item['source']})" for item in data_coverage
    )


def _playbook_lens(
    *,
    business_type: str,
    active_playbooks: list[str],
    playbook_context: dict[str, Any],
) -> dict[str, Any]:
    if playbook_context:
        return {
            "source": "input_playbook_context",
            "label": str(playbook_context.get("label") or business_type),
            "fit_checks": _string_list(playbook_context.get("fit_checks")),
            "risk_checks": _string_list(playbook_context.get("risk_checks")),
            "next_questions": _string_list(playbook_context.get("next_questions")),
        }

    keys = [business_type.lower(), *[key.lower() for key in active_playbooks]]
    joined = " ".join(keys)
    if "academy" in joined or "학원" in joined or "교육" in joined:
        return _static_lens(
            label="학원·교육",
            source="academy",
            fit_checks=[
                "학생·학부모 배후수요",
                "학교·아파트 접근성",
                "차량·보행 안전성",
            ],
            risk_checks=["교육청 등록 요건", "정원·수강료 과대 추정", "강사 의존도"],
            next_questions=["교육 대상과 과목", "정원과 수강료", "차량 운행 여부"],
        )
    if (
        "beauty" in joined
        or "뷰티" in joined
        or "미용" in joined
        or "네일" in joined
        or "피부" in joined
    ):
        return _static_lens(
            label="뷰티·헬스케어",
            source="beauty",
            fit_checks=["예약 방문 편의", "재방문 가능 고객층", "프라이버시·시술 동선"],
            risk_checks=["면허·신고 요건", "리뷰·클레임 관리", "회원권 환불정책"],
            next_questions=["서비스와 가격대", "예약제 여부", "면허·신고 준비 상태"],
        )
    if "cafe" in joined or "coffee" in joined or "카페" in joined or "음식" in joined:
        return _static_lens(
            label="카페·음식점",
            source="cafe",
            fit_checks=[
                "유동인구",
                "체류·회전 수요",
                "경쟁 카페 수",
                "오피스·학교·주거 비중",
            ],
            risk_checks=[
                "임대료 대비 예상 매출",
                "경쟁 과밀",
                "원가율·폐기율",
                "인허가 누락",
            ],
            next_questions=[
                "좌석형·테이크아웃형 여부",
                "대표 메뉴와 객단가",
                "직접 근무 여부",
            ],
        )
    return _static_lens(
        label=business_type or "일반 업종",
        source="generic",
        fit_checks=["입지 의존도", "방문 고객 특성", "경쟁 대체재"],
        risk_checks=["상권 데이터 부족", "고정비 부담", "업종별 인허가 누락"],
        next_questions=["오프라인 공간 필요 여부", "주요 고객군", "후보 점포 유무"],
    )


def _static_lens(
    *,
    label: str,
    source: str,
    fit_checks: list[str],
    risk_checks: list[str],
    next_questions: list[str],
) -> dict[str, Any]:
    return {
        "label": label,
        "source": source,
        "fit_checks": fit_checks,
        "risk_checks": risk_checks,
        "next_questions": next_questions,
    }


def _string_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if item]
    if isinstance(value, str) and value:
        return [value]
    return []


def _playbook_lens_detail(lens: dict[str, Any]) -> str:
    return (
        f"{lens.get('label') or '일반 업종'} 기준으로 봅니다. "
        f"적합성 체크: {_join_limited(lens.get('fit_checks'))}. "
        f"주요 리스크: {_join_limited(lens.get('risk_checks'))}."
    )


def _business_lens_data_detail(
    *,
    playbook_lens: dict[str, Any],
    trade_area_data: dict[str, Any],
    target_customers: list[Any],
    nearby_facilities: list[Any],
) -> str:
    source = str(playbook_lens.get("source") or "generic")
    same_category_count = _same_category_store_count(trade_area_data)
    daily_footfall = number(trade_area_data.get("daily_footfall"))
    resident_population = number(trade_area_data.get("resident_population"))
    worker_population = number(trade_area_data.get("worker_population"))
    customer_text = _join_limited(target_customers, limit=3)
    facility_text = _facility_summary(nearby_facilities)

    if source == "academy":
        demand_base = (
            f"상주인구 {resident_population:,.0f}명"
            if resident_population
            else "주거/학생 배후수요 미확보"
        )
        return (
            "학원·교육 업종은 단순 유동보다 학생·학부모 배후수요, 학교·아파트 접근성, "
            f"하교 후/저녁 시간대 수요가 핵심입니다. {demand_base}, "
            f"동종 업소 {same_category_count}개, 고객군={customer_text}, 배후시설={facility_text}. "
            "다음 판단은 교육 대상 학년, 수강료, 차량 운행 여부를 붙여야 선명해집니다."
        )
    if source == "beauty":
        demand_base = (
            f"직장인구 {worker_population:,.0f}명"
            if worker_population
            else "직장/주거 반복수요 미확보"
        )
        return (
            "뷰티·서비스 업종은 예약 반복성, 여성/직장인·주거 고객의 재방문 가능성, "
            f"노출보다 접근 편의가 중요합니다. {demand_base}, 동종 업소 {same_category_count}개, "
            f"고객군={customer_text}. 다음 판단은 객단가, 재방문 주기, 예약 채널을 붙여야 합니다."
        )
    if source == "cafe":
        demand_base = (
            f"유동인구 {daily_footfall:,.0f}명"
            if daily_footfall
            else "시간대별 유동 미확보"
        )
        return (
            "카페·외식 업종은 유동인구, 테이크아웃 동선, 체류/회전 목적, 경쟁 밀도가 핵심입니다. "
            f"{demand_base}, 동종 업소 {same_category_count}개, 고객군={customer_text}, 배후시설={facility_text}. "
            "다음 판단은 등교/출근 전, 점심, 하교/퇴근 후 시간대를 나눠 봐야 합니다."
        )
    return (
        f"{playbook_lens.get('label') or '일반 업종'} 기준으로 고객군={customer_text}, "
        f"배후시설={facility_text}, 동종 업소 {same_category_count}개를 우선 해석합니다. "
        "업종별 핵심 지표가 불명확하면 playbook_context로 적합성 기준을 보강해야 합니다."
    )


def _market_metrics_detail(trade_area_data: dict[str, Any]) -> str:
    if not trade_area_data:
        return (
            "실데이터가 아직 주입되지 않았습니다. 테스트 화면에서는 "
            "auto_enrich_trade_area_data=true와 trade_area_data_provider=full이 "
            "요청 JSON에 포함되는지 먼저 확인해야 합니다."
        )

    metrics = []
    meta = as_dict(trade_area_data.get("_meta"))
    provider = str(meta.get("provider_label") or "provider 미확인")
    if provider:
        metrics.append(f"출처={provider}")
    for key, label, suffix in [
        ("period", "기준월", ""),
        ("same_category_store_count", "동종업소", "개"),
        ("store_count", "전체업소", "개"),
        ("monthly_avg_sales", "월평균 매출", "원"),
        ("daily_footfall", "유동인구", "명"),
        ("resident_population", "상주인구", "명"),
        ("worker_population", "직장인구", "명"),
        ("households", "가구", "세대"),
        ("business_establishment_count", "사업체", "개"),
    ]:
        value = trade_area_data.get(key)
        if value in (None, "", [], {}):
            continue
        if key == "monthly_avg_sales" and number(value) <= 0:
            metrics.append(f"{label}=미확보(API 또는 상권코드 기준 매출 미제공)")
            continue
        metrics.append(f"{label}={_format_metric(value, suffix)}")

    missing_metrics = _missing_market_metric_labels(trade_area_data)
    if missing_metrics:
        metrics.append(f"미확보지표={', '.join(missing_metrics)}")
    return " / ".join(metrics)


def _format_metric(value: Any, suffix: str) -> str:
    if isinstance(value, int | float):
        return f"{value:,.0f}{suffix}"
    return f"{value}{suffix}"


def _has_market_metrics(trade_area_data: dict[str, Any]) -> bool:
    return any(
        trade_area_data.get(field)
        for field in [
            "same_category_store_count",
            "store_count",
            "monthly_avg_sales",
            "daily_footfall",
            "resident_population",
            "worker_population",
            "households",
            "business_establishment_count",
        ]
    )


def _missing_market_metric_labels(trade_area_data: dict[str, Any]) -> list[str]:
    required_metrics = [
        ("monthly_avg_sales", "월평균 매출"),
        ("daily_footfall", "유동인구"),
        ("resident_population", "상주인구"),
        ("worker_population", "직장인구"),
    ]
    missing = []
    for key, label in required_metrics:
        value = trade_area_data.get(key)
        if value in (None, "", [], {}) or (
            key == "monthly_avg_sales" and number(value) <= 0
        ):
            missing.append(label)
    return missing


def _region_normalization_detail(region_normalization: dict[str, Any]) -> str:
    if not region_normalization:
        return (
            "지역 정규화 결과가 없습니다. 지역명, 행정동/법정동, 후보지 주소 중 "
            "하나를 보강해야 provider 조회 기준을 만들 수 있습니다."
        )

    match_level = str(region_normalization.get("match_level") or "unknown")
    sigungu = str(region_normalization.get("sigungu") or "미확보")
    sigungu_code = str(region_normalization.get("sigungu_code") or "")
    admin_dong = str(region_normalization.get("admin_dong") or "")
    legal_dong = str(region_normalization.get("legal_dong") or "")
    seoul_trdar_name = str(region_normalization.get("seoul_trdar_name") or "")
    missing_labels = _region_missing_labels(region_normalization)

    if seoul_trdar_name:
        status = "상권코드까지 정규화 완료"
        query_scope = "서울시 상권 API, SEMAS, SGIS 조회 가능"
    elif admin_dong or legal_dong:
        status = "동 단위까지 부분 정규화"
        query_scope = "SEMAS/SGIS 조회 가능, 서울시 상권코드는 후보 상권 선택 필요"
    elif sigungu_code:
        status = "시군구 단위까지 부분 정규화"
        query_scope = (
            "SEMAS/SGIS는 구 단위 조회 가능, 서울시 상권 API는 동 또는 상권명 추가 필요"
        )
    else:
        status = "정규화 미완료"
        query_scope = "지역명 또는 후보지 주소 보강 필요"

    parts = [
        f"{status}",
        f"match_level={match_level}",
        f"시군구={sigungu}{f'({sigungu_code})' if sigungu_code else ''}",
        f"행정동={admin_dong or '미확보'}",
        f"법정동={legal_dong or '미확보'}",
        f"서울상권={seoul_trdar_name or '미확보'}",
        f"조회범위={query_scope}",
    ]
    if missing_labels:
        parts.append(f"보강필요={', '.join(missing_labels)}")
    return " / ".join(parts)


def _region_missing_labels(region_normalization: dict[str, Any]) -> list[str]:
    raw_missing = region_normalization.get("missing")
    if not isinstance(raw_missing, list):
        return []
    labels = {
        "admin_dong_code": "행정동 코드",
        "legal_dong_code": "법정동 코드",
        "seoul_trdar_cd": "서울시 상권 코드",
        "lat": "위도",
        "lon": "경도",
        "sigungu_code": "시군구 코드",
        "sgis_adm_cd": "SGIS 행정코드",
    }
    return [labels.get(str(item), str(item)) for item in raw_missing]


def _region_query_gap(region_normalization: dict[str, Any]) -> str:
    if not region_normalization:
        return "지역 정규화 미완료로 provider 조회 기준이 부족합니다."
    if region_normalization.get("seoul_trdar_cd"):
        return ""
    if region_normalization.get("sigungu_code"):
        return (
            "서울시 상권코드 미확보: 구 단위 입력은 SEMAS/SGIS 조회는 가능하지만 "
            "서울시 상권 매출·유동 지표는 동/상권명 추가가 필요합니다."
        )
    return "시군구 코드 미확보로 SEMAS/SGIS 조회 기준도 부족합니다."


def _has_region_codes(region_normalization: dict[str, Any]) -> bool:
    return bool(
        region_normalization.get("sigungu_code")
        and (
            region_normalization.get("admin_dong_code")
            or region_normalization.get("legal_dong_code")
        )
    )


def _data_quality_detail(
    *,
    trade_area_data: dict[str, Any],
    region_normalization: dict[str, Any],
    data_provider_status: dict[str, Any],
) -> str:
    warnings = _data_quality_warnings(
        trade_area_data=trade_area_data,
        region_normalization=region_normalization,
        data_provider_status=data_provider_status,
    )
    if not trade_area_data:
        return (
            "상권 데이터가 없습니다. 원인 후보: 테스트 요청에 실데이터 보강 옵션이 없음, "
            "지역/업종 입력 부족, provider 키 또는 네트워크 문제."
        )
    if not warnings:
        return "제공된 상권 데이터에서 즉시 조치해야 할 품질 경고는 없습니다."
    return " / ".join(warnings)


def _data_quality_warnings(
    trade_area_data: dict[str, Any],
    region_normalization: dict[str, Any] | None = None,
    data_provider_status: dict[str, Any] | None = None,
) -> list[str]:
    if not trade_area_data:
        return ["상권 데이터 미확보"]
    warnings = []
    if not is_real_trade_area_data(trade_area_data):
        warnings.append("샘플 또는 사용자 입력 데이터이므로 공식 데이터로 대체 필요")
    if (
        "monthly_avg_sales" in trade_area_data
        and number(trade_area_data.get("monthly_avg_sales")) <= 0
    ):
        warnings.append("월평균 매출 지표가 0원 또는 미확보 상태")
    period = str(trade_area_data.get("period") or "")
    if _period_age_months(period) > 12:
        warnings.append(f"기준월이 오래됨({period})")
    provider_statuses = trade_area_data.get("provider_statuses")
    if isinstance(provider_statuses, list):
        failed = [
            str(status.get("provider_id") or "unknown")
            for status in provider_statuses
            if isinstance(status, dict) and status.get("status") != "ok"
        ]
        if failed:
            warnings.append(f"일부 provider 미확보: {', '.join(failed)}")
    if data_provider_status and data_provider_status.get("status") not in {
        None,
        "",
        "ok",
    }:
        warnings.append(
            "provider 조회 상태="
            f"{data_provider_status.get('status')}({data_provider_status.get('message') or '상세 없음'})"
        )
    if region_normalization:
        region_gap = _region_query_gap(region_normalization)
        if region_gap:
            warnings.append(region_gap)
    return warnings


def _period_age_months(period: str) -> int:
    if len(period) < 7:
        return 0
    try:
        year = int(period[:4])
        month = int(period[5:7])
    except ValueError:
        return 0
    today = date.today()
    return (today.year - year) * 12 + today.month - month


def _join_limited(value: Any, *, limit: int = 4) -> str:
    items = _string_list(value)
    if not items:
        return "미입력"
    return ", ".join(items[:limit])


def _profitability_probe(
    *, trade_area_data: dict[str, Any], candidate_site: dict[str, Any]
) -> str:
    monthly_sales = number(trade_area_data.get("monthly_avg_sales"))
    monthly_rent = number(candidate_site.get("monthly_rent"))
    if not monthly_sales or not monthly_rent:
        return "월매출 또는 월세가 없어 수익성 예비 진단은 보류합니다."
    rent_ratio = monthly_rent / monthly_sales
    if rent_ratio >= 0.15:
        interpretation = "월세 부담이 높아 BEP와 회수기간 검토가 필요합니다."
    else:
        interpretation = "입력값 기준 월세 부담은 과도하지 않은 편입니다."
    return f"월 평균 매출 {monthly_sales:,.0f}원, 월 임대료 {monthly_rent:,.0f}원, 월세/매출 비율 {rent_ratio:.1%}. {interpretation}"


def _sales_scenario_detail(
    *, trade_area_data: dict[str, Any], playbook_lens: dict[str, Any]
) -> str:
    official_sales = number(trade_area_data.get("monthly_avg_sales"))
    if official_sales > 0:
        return (
            f"공식/외부 월평균 매출 {official_sales:,.0f}원이 있어 대체 시나리오는 보조지표로만 사용합니다. "
            "후보지 임대료와 객단가를 입력하면 BEP 기준으로 다시 비교할 수 있습니다."
        )

    profile = _scenario_profile(str(playbook_lens.get("source") or "generic"))
    base_value = _scenario_base_value(
        trade_area_data=trade_area_data,
        profile=profile,
    )
    if base_value <= 0:
        return (
            "월평균 매출이 미확보이고 대체 계산에 쓸 유동인구/상주인구도 부족합니다. "
            "최소 입력: 시간대별 유동인구, 예상 객단가, 전환율 또는 업종별 상담/방문 전환율."
        )

    scenarios = []
    for label, rate in profile["rates"]:
        monthly_sales = base_value * rate * profile["ticket"] * profile["days"]
        scenarios.append(f"{label}={monthly_sales:,.0f}원")
    return (
        f"{profile['label']} 대체 산식: {profile['base_label']} {base_value:,.0f} x "
        f"전환율/획득률 x 객단가 {profile['ticket']:,.0f}원 x {profile['days']}일. "
        f"시나리오: {', '.join(scenarios)}. 공식 매출이 아니므로 후보지 임대료 입력 후 BEP 검증이 필요합니다."
    )


def _scenario_profile(source: str) -> dict[str, Any]:
    if source == "academy":
        return {
            "label": "학원",
            "base_field": "resident_population",
            "base_label": "상주인구",
            "ticket": 250_000,
            "days": 1,
            "rates": [("보수", 0.0015), ("기준", 0.003), ("낙관", 0.006)],
        }
    if source == "beauty":
        return {
            "label": "뷰티",
            "base_field": "daily_footfall",
            "base_label": "일 유동인구",
            "ticket": 45_000,
            "days": 26,
            "rates": [("보수", 0.0008), ("기준", 0.0015), ("낙관", 0.003)],
        }
    return {
        "label": "카페",
        "base_field": "daily_footfall",
        "base_label": "일 유동인구",
        "ticket": 5_500,
        "days": 26,
        "rates": [("보수", 0.005), ("기준", 0.01), ("낙관", 0.018)],
    }


def _scenario_base_value(
    *, trade_area_data: dict[str, Any], profile: dict[str, Any]
) -> float:
    base_value = number(trade_area_data.get(str(profile["base_field"])))
    if base_value:
        return base_value
    return number(trade_area_data.get("daily_footfall")) or number(
        trade_area_data.get("resident_population")
    )


def _confidence_score(
    *,
    missing: list[str],
    competitors: list[Any],
    footfall: dict[str, Any],
    trade_area_data: dict[str, Any],
    region_normalization: dict[str, Any],
    playbook_lens: dict[str, Any],
) -> float:
    score = 0.35
    if not missing:
        score += 0.1
    if competitors:
        score += 0.1
    if footfall:
        score += 0.1
    if trade_area_data:
        score += 0.15
    if is_real_trade_area_data(trade_area_data):
        score += 0.05
    if _has_region_codes(region_normalization):
        score += 0.05
    if playbook_lens.get("source") != "generic":
        score += 0.03
    if _data_quality_warnings(trade_area_data):
        score -= 0.03
    return max(0.2, min(score, 0.86))


def _confidence_reason(
    *,
    missing: list[str],
    footfall: dict[str, Any],
    trade_area_data: dict[str, Any],
    region_normalization: dict[str, Any],
) -> str:
    if missing:
        return "권장 입력값이 부족해 초기 방향성 판단 수준입니다."
    if (
        is_real_trade_area_data(trade_area_data)
        and (footfall or trade_area_data.get("daily_footfall"))
        and _has_region_codes(region_normalization)
    ):
        return "공식/외부 상권 데이터, 유동 정보, 지역 정규화가 함께 있어 중간 수준 이상으로 판단했습니다."
    if trade_area_data:
        return "상권 데이터는 있으나 공식 데이터 여부와 시간대별 현장 유동 확인이 더 필요합니다."
    return "외부 상권 데이터 연동 전 단계이므로 사용자 입력 중심의 보수적 판단입니다."


def _risks(
    *,
    missing: list[str],
    current_competition_level: ImpactLevel,
    competitors: list[Any],
    footfall: dict[str, Any],
    trade_area_data: dict[str, Any],
    candidate_site: dict[str, Any],
    region_normalization: dict[str, Any],
) -> list[AgentRisk]:
    risks = [
        AgentRisk(
            type="market",
            level="medium" if not trade_area_data else current_competition_level,
            description="유동인구, 배후수요, 업소 수 데이터가 부족하면 상권 매출 추정이 흔들릴 수 있습니다.",
            recommended_action="상권 API 또는 현장 조사로 시간대별 유동, 경쟁점, 배후시설 데이터를 보강하세요.",
        )
    ]
    if missing:
        risks.append(
            AgentRisk(
                type="data",
                level="medium",
                description=f"권장 입력값이 부족합니다: {', '.join(missing)}",
                recommended_action="후보 지역과 업종을 먼저 확정하세요.",
            )
        )
    if not footfall:
        risks.append(
            AgentRisk(
                type="data",
                level="medium",
                description="시간대별 유동 정보가 없어 구매 전환 가능성 판단이 제한됩니다.",
                recommended_action="평일/주말과 점심/저녁 시간대를 나눠 현장 관찰하세요.",
            )
        )
    if len(competitors) >= 8 or _same_category_store_count(trade_area_data) >= 80:
        risks.append(
            AgentRisk(
                type="market",
                level="high",
                description="확인된 경쟁점 수가 많아 차별화와 임대료 부담을 함께 검토해야 합니다.",
                recommended_action="경쟁점 가격, 메뉴, 리뷰, 피크타임 대기 여부를 비교하세요.",
            )
        )
    if trade_area_data and not is_real_trade_area_data(trade_area_data):
        risks.append(
            AgentRisk(
                type="data",
                level="medium",
                description="현재 상권 데이터가 샘플 또는 사용자 입력 데이터로 표시되어 공식성 확인이 필요합니다.",
                recommended_action="SEMAS, 서울시, SGIS 등 공식 provider 조회 결과로 교체하세요.",
            )
        )
    if (
        trade_area_data
        and _period_age_months(str(trade_area_data.get("period") or "")) > 12
    ):
        risks.append(
            AgentRisk(
                type="data",
                level="medium",
                description="상권 데이터 기준월이 오래되어 최근 매출·유동·경쟁 변화를 반영하지 못할 수 있습니다.",
                recommended_action="최근 분기 또는 최근 월 기준 데이터로 다시 조회하세요.",
            )
        )
    rent_ratio = _rent_to_sales_ratio(
        trade_area_data=trade_area_data,
        candidate_site=candidate_site,
    )
    if rent_ratio >= 0.15:
        risks.append(
            AgentRisk(
                type="finance",
                level="high",
                description=f"월세/월평균 매출 비율이 {rent_ratio:.1%}로 높아 고정비 부담이 큽니다.",
                recommended_action="재무·세무 매니저에서 BEP와 회수기간을 별도로 검토하세요.",
            )
        )
    if region_normalization and not _has_region_codes(region_normalization):
        risks.append(
            AgentRisk(
                type="data",
                level="medium",
                description="지역 정규화 코드가 충분하지 않아 행정동·상권 단위 조회가 흔들릴 수 있습니다.",
                recommended_action="행정동, 법정동, 서울시 상권 코드 또는 후보지 좌표를 보강하세요.",
            )
        )
    return risks


def _same_category_store_count(trade_area_data: dict[str, Any]) -> int:
    return int(
        number(
            trade_area_data.get("same_category_store_count")
            or trade_area_data.get("store_count")
        )
    )


def _demand_signal_detail(
    *, target_customers: list[Any], nearby_facilities: list[Any]
) -> str:
    if not target_customers and not nearby_facilities:
        return "고객군과 배후시설 정보가 부족해 수요 판단은 보수적으로 봅니다."

    customer_text = _join_limited(target_customers, limit=3)
    facility_text = _facility_summary(nearby_facilities)
    if _has_university_signal(target_customers, nearby_facilities):
        return (
            f"대학 배후수요 신호가 있습니다. 고객군: {customer_text}. "
            f"배후시설: {facility_text}. 등하교·공강·시험기간·저가 테이크아웃 수요를 "
            "시간대별로 분리해 확인해야 합니다."
        )
    return (
        f"고객군 {len(target_customers)}개와 배후시설 {len(nearby_facilities)}개가 입력되었습니다. "
        f"고객군: {customer_text}. 배후시설: {facility_text}."
    )


def _facility_summary(facilities: list[Any]) -> str:
    labels = []
    for facility in facilities:
        if isinstance(facility, dict):
            name = facility.get("name") or facility.get("type") or facility
            labels.append(str(name))
        elif facility:
            labels.append(str(facility))
    return _join_limited(labels, limit=4)


def _has_university_signal(
    target_customers: list[Any], nearby_facilities: list[Any]
) -> bool:
    text = " ".join(
        [
            *[str(customer) for customer in target_customers],
            *[
                " ".join(str(value) for value in facility.values())
                if isinstance(facility, dict)
                else str(facility)
                for facility in nearby_facilities
            ],
        ]
    )
    return any(keyword in text for keyword in ["대학교", "대학", "여대", "학생"])


def _next_actions(
    *,
    missing: list[str],
    competitors: list[Any],
    footfall: dict[str, Any],
    trade_area_data: dict[str, Any],
    nearby_facilities: list[Any],
    concept: str,
    region_normalization: dict[str, Any],
    playbook_lens: dict[str, Any],
) -> list[AgentNextAction]:
    actions = []
    if missing:
        actions.append(
            AgentNextAction(
                title=f"필수 입력 보강: {', '.join(missing)}",
                owner="user",
                due_hint="상권 비교 전",
                priority="P0",
            )
        )
    if not trade_area_data:
        actions.append(
            AgentNextAction(
                title="상권 API 또는 지도 기반 업소·배후수요 데이터 확보",
                owner="agent",
                due_hint="후보지 확정 전",
                priority="P0",
            )
        )
    if trade_area_data and number(trade_area_data.get("monthly_avg_sales")) <= 0:
        actions.append(
            AgentNextAction(
                title="월평균 매출 미확보 보완: 객단가·일판매잔수·피크타임 회전율로 대체 매출 시나리오 작성",
                owner="agent",
                due_hint="후보지 판단 전",
                priority="P0",
            )
        )
    if _same_category_store_count(trade_area_data) >= 80:
        actions.append(
            AgentNextAction(
                title="경쟁점 10곳 포지션 비교: 가격대, 대표메뉴, 좌석/테이크아웃, 리뷰 약점 정리",
                owner="agent",
                due_hint="후보지 판단 전",
                priority="P0",
            )
        )
    if not competitors:
        actions.append(
            AgentNextAction(
                title="반경 300m/500m 경쟁점 목록화",
                owner="agent",
                due_hint="후보지 확정 전",
                priority="P0",
            )
        )
    if not footfall:
        actions.append(
            AgentNextAction(
                title="평일·주말·점심·저녁 유동 차이 확인",
                owner="user",
                due_hint="현장 방문 시",
                priority="P1",
            )
        )
    if not nearby_facilities:
        actions.append(
            AgentNextAction(
                title="학교·오피스·주거 등 배후시설 정리",
                owner="agent",
                due_hint="상권 데이터 보강 시",
                priority="P1",
            )
        )
    if _has_university_signal([], nearby_facilities):
        actions.append(
            AgentNextAction(
                title="대학 배후수요 현장 검증: 등교 전·공강·하교 후 3개 시간대 유동 카운팅",
                owner="user",
                due_hint="현장 방문 시",
                priority="P1",
            )
        )
    if not concept:
        actions.append(
            AgentNextAction(
                title="체류형·회전형·목적방문형 중 매장 콘셉트 확정",
                owner="user",
                due_hint="입지 비교 전",
                priority="P1",
            )
        )
    if region_normalization and region_normalization.get("seoul_trdar_candidates"):
        actions.append(
            AgentNextAction(
                title="서울시 상권 후보 중 실제 후보지와 가장 가까운 상권 선택",
                owner="agent",
                due_hint="실데이터 재조회 전",
                priority="P1",
            )
        )
    if playbook_lens.get("next_questions"):
        actions.append(
            AgentNextAction(
                title=f"업종별 추가 질문 확인: {_join_limited(playbook_lens.get('next_questions'), limit=3)}",
                owner="user",
                due_hint="상권 재평가 전",
                priority="P1",
            )
        )
    field_action = _playbook_field_validation_action(playbook_lens)
    if field_action:
        actions.append(field_action)
    actions.append(
        AgentNextAction(
            title="업종 플레이북 기준으로 상권 적합성 재평가",
            owner="agent",
            due_hint="기초 데이터 보강 후",
            priority="P2",
        )
    )
    return actions or [
        AgentNextAction(
            title="후보 점포의 개별 입지 조건 평가",
            owner="agent",
            due_hint="상권 데이터 검토 후",
            priority="P1",
        )
    ]


def _playbook_field_validation_action(
    playbook_lens: dict[str, Any],
) -> AgentNextAction | None:
    source = str(playbook_lens.get("source") or "generic")
    if source == "academy":
        return AgentNextAction(
            title="학원 현장 검증: 하교 후 15-19시 학생 동선, 학부모 대기 동선, 주변 학교·아파트 출입 동선 확인",
            owner="user",
            due_hint="후보지 방문 시",
            priority="P1",
        )
    if source == "beauty":
        return AgentNextAction(
            title="뷰티 현장 검증: 예약 피크 시간, 간판 노출, 여성 고객 접근 동선, 인근 경쟁점 시술가 비교",
            owner="user",
            due_hint="후보지 방문 시",
            priority="P1",
        )
    if source == "cafe":
        return AgentNextAction(
            title="카페 현장 검증: 등교·출근 전, 점심, 하교·퇴근 후 3개 시간대 유동과 테이크아웃 대기 동선 확인",
            owner="user",
            due_hint="후보지 방문 시",
            priority="P1",
        )
    return None


def _handoff(
    missing: list[str],
    competitors: list[Any],
    footfall: dict[str, Any],
    trade_area_data: dict[str, Any],
) -> AgentHandoff:
    if missing:
        return AgentHandoff(
            suggested_next_manager="common_ops",
            suggested_next_agent="common_ops_onboarding_diagnosis",
            reason="상권분석 필수 입력이 부족해 온보딩 보강이 필요합니다.",
        )
    if competitors or footfall or not trade_area_data:
        return AgentHandoff(
            suggested_next_manager="trade_area_location",
            suggested_next_agent=COMPETITION_FOOT_TRAFFIC,
            reason="경쟁점과 유동인구를 반경·시간대 기준으로 더 세밀하게 해석해야 합니다.",
        )
    return AgentHandoff(
        suggested_next_manager="trade_area_location",
        suggested_next_agent=STORE_EVALUATION,
        reason="상권 단위 판단 후 후보 점포의 개별 조건을 확인할 차례입니다.",
    )


def _rent_to_sales_ratio(
    *, trade_area_data: dict[str, Any], candidate_site: dict[str, Any]
) -> float:
    monthly_sales = number(trade_area_data.get("monthly_avg_sales"))
    monthly_rent = number(candidate_site.get("monthly_rent"))
    if not monthly_sales or not monthly_rent:
        return 0.0
    return monthly_rent / monthly_sales
