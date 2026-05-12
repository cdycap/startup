from typing import Any, Literal, TypedDict

from app.agents.subagents.trade_area_location.common import as_dict, number


AnalysisAreaLevel = Literal[
    "selected_area",
    "seoul_trade_area",
    "admin_dong",
    "legal_dong",
    "sigungu",
    "sido",
    "national",
    "unknown",
]
MetricConfidence = Literal["high", "medium", "low"]
MissingReason = Literal[
    "not_requested",
    "missing_area_code",
    "provider_unavailable",
    "not_supported",
    "api_failed",
    "not_mapped",
]
TradeAreaReportSchemaVersion = Literal["trade_area_report.v1"]


class TradeAreaAnalysisArea(TypedDict, total=False):
    area_id: str
    level: AnalysisAreaLevel
    label: str
    name: str
    sido: str
    sigungu: str
    admin_dong: str
    admin_dong_code: str
    legal_dong: str
    legal_dong_code: str
    seoul_trdar_cd: str
    seoul_trdar_name: str
    radius_m: int
    provider_query: dict[str, Any]
    source: str
    confidence: MetricConfidence


class TradeAreaMetric(TypedDict, total=False):
    metric_id: str
    label: str
    value: Any
    unit: str
    period: str
    area_id: str
    area_basis: AnalysisAreaLevel
    source: str
    confidence: MetricConfidence
    missing_reason: MissingReason
    note: str


class TradeAreaReportTable(TypedDict, total=False):
    table_id: str
    title: str
    metric_ids: list[str]


class TradeAreaReport(TypedDict, total=False):
    schema_version: TradeAreaReportSchemaVersion
    title: str
    analysis_context: dict[str, Any]
    areas: list[TradeAreaAnalysisArea]
    metrics: list[TradeAreaMetric]
    tables: list[TradeAreaReportTable]
    interpretations: list[str]
    warnings: list[str]
    next_actions: list[str]


_METRIC_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("store_count", "전체 업소수", "개"),
    ("same_category_store_count", "동종 업소수", "개"),
    ("monthly_avg_sales", "월평균 매출액", "원"),
    ("monthly_avg_transactions", "월평균 매출건수", "건"),
    ("weekday_weekend_sales_ratio", "주중/주말 매출 비율", "%"),
    ("day_of_week_sales", "요일별 매출", "원"),
    ("time_band_sales", "시간대별 매출", "원"),
    ("gender_age_sales", "성별/연령별 매출", "원"),
    ("daily_footfall", "일평균 유동인구", "명"),
    ("day_of_week_footfall", "요일별 유동인구", "명"),
    ("time_band_footfall", "시간대별 유동인구", "명"),
    ("gender_age_footfall", "성별/연령별 유동인구", "명"),
    ("visitor_profile", "방문고객 추정 프로필", ""),
    ("delivery_market_signal", "배달 수요 신호", ""),
    ("anchor_facility_count", "집객시설 수", "개"),
    ("anchor_facility_mix", "집객시설 구성", "개"),
    ("metro_footfall_time_ratio", "광역시 시간대별 유동 비율", "%"),
    ("metro_footfall_gender_ratio", "광역시 성별 유동 비율", "%"),
    ("metro_footfall_age_gender_ratio", "광역시 연령·성별 유동 비율", "%"),
    ("metro_footfall_trade_area_ratio", "광역시 상권별 유동 비율", "%"),
    ("trend_summary", "상권 시계열 요약", ""),
    ("sales_trend_direction", "매출 추세", ""),
    ("footfall_trend_direction", "유동인구 추세", ""),
    ("resident_population", "주거인구", "명"),
    ("worker_population", "직장인구", "명"),
)

_SBIZ365_GAP_FIELDS: tuple[tuple[str, str, str, MissingReason], ...] = (
    ("delivery_sales", "배달 매출", "원", "provider_unavailable"),
)


def build_trade_area_report(
    *,
    region: object,
    business_type: object,
    trade_area_data: dict[str, Any],
    region_normalization: dict[str, Any],
    scorecard: list[dict[str, object]],
    data_coverage: list[dict[str, str]],
) -> TradeAreaReport:
    areas = _analysis_areas(region=region, region_normalization=region_normalization)
    default_area = areas[0]["area_id"] if areas else "area_unknown"
    metrics = _metrics(
        trade_area_data=trade_area_data,
        region_normalization=region_normalization,
        default_area=default_area,
    )
    return TradeAreaReport(
        schema_version="trade_area_report.v1",
        title=f"{region} {business_type} 상권분석 리포트",
        analysis_context={
            "region": str(region),
            "business_type": str(business_type),
            "score": _overall_score(scorecard),
            "coverage": data_coverage,
        },
        areas=areas,
        metrics=metrics,
        tables=[
            {
                "table_id": "core_metrics",
                "title": "실데이터 핵심 지표",
                "metric_ids": [
                    metric["metric_id"]
                    for metric in metrics
                    if metric.get("value") is not None
                ],
            },
            {
                "table_id": "missing_sbiz365_metrics",
                "title": "소상공인365 대비 미확보 지표",
                "metric_ids": [
                    metric["metric_id"]
                    for metric in metrics
                    if metric.get("missing_reason")
                ],
            },
        ],
        interpretations=_report_interpretations(
            trade_area_data=trade_area_data,
            scorecard=scorecard,
        ),
        warnings=_report_warnings(metrics),
        next_actions=[
            "선택영역·행정동·시군구 비교군을 분리해 재조회",
            "매출/유동/방문고객/배달 지표 provider 매핑",
            "프런트 리포트 화면용 표·차트 데이터 바인딩",
        ],
    )


def summarize_trade_area_report(report: TradeAreaReport) -> str:
    metrics = report.get("metrics", [])
    available = [metric for metric in metrics if metric.get("value") is not None]
    missing = [metric for metric in metrics if metric.get("missing_reason")]
    areas = report.get("areas", [])
    area_labels = ", ".join(area.get("label", "") for area in areas[:4])
    missing_labels = ", ".join(metric.get("label", "") for metric in missing[:5])
    return (
        f"{report.get('schema_version')} 준비: 분석영역 {len(areas)}개({area_labels}), "
        f"확보 지표 {len(available)}개, 미확보 지표 {len(missing)}개"
        f"{f'({missing_labels})' if missing_labels else ''}."
    )


def _analysis_areas(
    *, region: object, region_normalization: dict[str, Any]
) -> list[TradeAreaAnalysisArea]:
    provider_query = as_dict(region_normalization.get("provider_query"))
    areas: list[TradeAreaAnalysisArea] = [
        {
            "area_id": "selected_area",
            "level": "selected_area",
            "label": "선택 영역",
            "name": str(region),
            "provider_query": provider_query,
            "source": "user_input",
            "confidence": "medium",
        }
    ]
    seoul_trdar_cd = str(region_normalization.get("seoul_trdar_cd") or "")
    seoul_trdar_name = str(region_normalization.get("seoul_trdar_name") or "")
    if seoul_trdar_cd or seoul_trdar_name:
        areas.append(
            {
                "area_id": f"seoul_trade_area:{seoul_trdar_cd or seoul_trdar_name}",
                "level": "seoul_trade_area",
                "label": "서울 상권",
                "name": seoul_trdar_name or seoul_trdar_cd,
                "seoul_trdar_cd": seoul_trdar_cd,
                "seoul_trdar_name": seoul_trdar_name,
                "provider_query": provider_query,
                "source": str(region_normalization.get("source") or "unknown"),
                "confidence": "high" if seoul_trdar_cd else "medium",
            }
        )
    admin_dong = str(region_normalization.get("admin_dong") or "")
    if admin_dong:
        areas.append(
            {
                "area_id": f"admin_dong:{region_normalization.get('admin_dong_code') or admin_dong}",
                "level": "admin_dong",
                "label": "행정동",
                "name": admin_dong,
                "sido": str(region_normalization.get("sido") or ""),
                "sigungu": str(region_normalization.get("sigungu") or ""),
                "admin_dong": admin_dong,
                "admin_dong_code": str(
                    region_normalization.get("admin_dong_code") or ""
                ),
                "provider_query": provider_query,
                "source": str(region_normalization.get("source") or "unknown"),
                "confidence": "high"
                if region_normalization.get("admin_dong_code")
                else "medium",
            }
        )
    sigungu = str(region_normalization.get("sigungu") or "")
    if sigungu:
        areas.append(
            {
                "area_id": f"sigungu:{region_normalization.get('sigungu_code') or sigungu}",
                "level": "sigungu",
                "label": "시군구",
                "name": sigungu,
                "sido": str(region_normalization.get("sido") or ""),
                "sigungu": sigungu,
                "provider_query": provider_query,
                "source": str(region_normalization.get("source") or "unknown"),
                "confidence": "high"
                if region_normalization.get("sigungu_code")
                else "medium",
            }
        )
    return areas


def _metrics(
    *,
    trade_area_data: dict[str, Any],
    region_normalization: dict[str, Any],
    default_area: str,
) -> list[TradeAreaMetric]:
    meta = as_dict(trade_area_data.get("_meta"))
    period = str(trade_area_data.get("period") or "")
    source = str(meta.get("provider_label") or "상권 데이터 provider")
    real_data = bool(meta.get("is_real_data"))
    metrics: list[TradeAreaMetric] = []
    for field, label, unit in _METRIC_FIELDS:
        value, resolved_source, note = _metric_value(
            field=field,
            trade_area_data=trade_area_data,
            default_source=source,
        )
        has_value = _has_metric_value(value)
        metric: TradeAreaMetric = {
            "metric_id": field,
            "label": label,
            "value": value if has_value else None,
            "unit": unit,
            "period": period,
            "area_id": default_area,
            "area_basis": _primary_area_basis(region_normalization),
            "source": resolved_source,
            "confidence": "high" if real_data and has_value else "medium",
        }
        if note:
            metric["note"] = note
            if has_value:
                metric["confidence"] = "medium"
        if not has_value:
            metric["missing_reason"] = _default_missing_reason(region_normalization)
            metric["confidence"] = "low"
        metrics.append(metric)
    for metric_id, label, unit, reason in _SBIZ365_GAP_FIELDS:
        metrics.append(
            {
                "metric_id": metric_id,
                "label": label,
                "value": None,
                "unit": unit,
                "period": period,
                "area_id": default_area,
                "area_basis": _primary_area_basis(region_normalization),
                "source": "소상공인365 benchmark gap",
                "confidence": "low",
                "missing_reason": reason,
                "note": "소상공인365 상세분석 리포트에는 있으나 현재 provider 매핑이 없는 지표입니다.",
            }
        )
    return metrics


def _metric_value(
    *,
    field: str,
    trade_area_data: dict[str, Any],
    default_source: str,
) -> tuple[Any, str, str]:
    explicit = trade_area_data.get(field)
    if _has_metric_value(explicit):
        return explicit, default_source, ""
    if field == "visitor_profile":
        estimated = _estimated_visitor_profile(trade_area_data)
        if estimated:
            return (
                estimated,
                "서울시 상권분석서비스 세부 매출/유동 기반 추정",
                "성별·연령별 매출/유동과 시간대 지표로 추정한 값이며, 실제 방문고객 원천 데이터와는 다를 수 있습니다.",
            )
    if field == "delivery_market_signal":
        delivery_signal = _delivery_market_signal(trade_area_data)
        if delivery_signal:
            return (
                delivery_signal,
                "소상공인365 배달상권 또는 사용자 제공 배달 지표",
                "정확한 배달 매출액이 아니라 배달 수요·피크타임·접근성 신호입니다.",
            )
    return explicit, default_source, ""


def _estimated_visitor_profile(trade_area_data: dict[str, Any]) -> dict[str, Any]:
    sales_profile = _top_metric_item(as_dict(trade_area_data.get("gender_age_sales")))
    footfall_profile = _top_metric_item(
        as_dict(trade_area_data.get("gender_age_footfall"))
    )
    sales_peak_time = _top_metric_item(as_dict(trade_area_data.get("time_band_sales")))
    footfall_peak_time = _top_metric_item(
        as_dict(trade_area_data.get("time_band_footfall"))
    )
    profile: dict[str, Any] = {}
    if sales_profile:
        profile["sales_core"] = sales_profile
    if footfall_profile:
        profile["footfall_core"] = footfall_profile
    if sales_peak_time:
        profile["sales_peak_time"] = sales_peak_time
    if footfall_peak_time:
        profile["footfall_peak_time"] = footfall_peak_time
    if profile:
        profile["basis"] = "gender_age_sales + gender_age_footfall + time_band metrics"
    return profile


def _delivery_market_signal(trade_area_data: dict[str, Any]) -> dict[str, Any]:
    explicit = as_dict(trade_area_data.get("delivery_market_signal"))
    if explicit:
        return explicit
    signal = {}
    for source_field, target_field in (
        ("delivery_demand_index", "demand_index"),
        ("delivery_order_volume", "order_volume"),
        ("delivery_peak_time", "peak_time"),
        ("delivery_accessibility", "accessibility"),
        ("delivery_source_period", "source_period"),
    ):
        value = trade_area_data.get(source_field)
        if _has_metric_value(value):
            signal[target_field] = value
    return signal


def _top_metric_item(values: dict[str, Any]) -> dict[str, Any]:
    candidates = [
        (label, number(value))
        for label, value in values.items()
        if isinstance(value, int | float)
    ]
    if not candidates:
        return {}
    label, value = max(candidates, key=lambda item: item[1])
    return {"label": label, "value": value}


def _has_metric_value(value: Any) -> bool:
    if isinstance(value, int | float):
        return bool(value)
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, dict | list):
        return bool(value)
    return value is not None


def _primary_area_basis(
    region_normalization: dict[str, Any],
) -> AnalysisAreaLevel:
    if region_normalization.get("seoul_trdar_cd"):
        return "seoul_trade_area"
    if region_normalization.get("admin_dong_code"):
        return "admin_dong"
    if region_normalization.get("legal_dong_code"):
        return "legal_dong"
    if region_normalization.get("sigungu_code"):
        return "sigungu"
    return "unknown"


def _default_missing_reason(
    region_normalization: dict[str, Any],
) -> MissingReason:
    if not region_normalization:
        return "not_requested"
    missing = set(region_normalization.get("missing") or [])
    if {"admin_dong_code", "legal_dong_code", "seoul_trdar_cd"} & missing:
        return "missing_area_code"
    return "provider_unavailable"


def _overall_score(scorecard: list[dict[str, object]]) -> int:
    for item in scorecard:
        if item.get("title") == "종합":
            return int(number(item.get("score")))
    if not scorecard:
        return 0
    scores = [number(item.get("score")) for item in scorecard]
    return round(sum(scores) / len(scores))


def _report_interpretations(
    *, trade_area_data: dict[str, Any], scorecard: list[dict[str, object]]
) -> list[str]:
    interpretations = []
    monthly_sales = number(trade_area_data.get("monthly_avg_sales"))
    daily_footfall = number(trade_area_data.get("daily_footfall"))
    same_category_count = number(
        trade_area_data.get("same_category_store_count")
        or trade_area_data.get("store_count")
    )
    if monthly_sales:
        interpretations.append(
            f"월평균 매출 {monthly_sales:,.0f}원을 기준 지표로 사용합니다."
        )
    if daily_footfall:
        interpretations.append(
            f"일평균 유동인구 {daily_footfall:,.0f}명을 확보했습니다."
        )
    if same_category_count:
        interpretations.append(
            f"동종 업소수 {same_category_count:,.0f}개를 경쟁 강도 판단에 반영합니다."
        )
    score = _overall_score(scorecard)
    if score:
        interpretations.append(f"현재 상권 점수표 평균은 {score}점입니다.")
    return interpretations


def _report_warnings(metrics: list[TradeAreaMetric]) -> list[str]:
    warnings = []
    missing_labels = [
        str(metric.get("label"))
        for metric in metrics
        if metric.get("missing_reason")
        and metric.get("metric_id") in {item[0] for item in _SBIZ365_GAP_FIELDS}
    ]
    if missing_labels:
        warnings.append(
            "소상공인365 수준의 리포트 재현을 위해 추가 지표가 필요합니다: "
            + ", ".join(missing_labels[:6])
        )
    return warnings
