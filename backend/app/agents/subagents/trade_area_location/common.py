from typing import Any

from app.schemas.agent_contract import AgentEvidence, AgentRisk, ImpactLevel


TRADE_AREA_ANALYSIS = "trade_area_location_trade_area_analysis"
STORE_EVALUATION = "trade_area_location_store_evaluation"
LEASE_TERMS = "trade_area_location_lease_terms"
COMPETITION_FOOT_TRAFFIC = "trade_area_location_competition_foot_traffic"
SITE_RISK_CHECK = "trade_area_location_site_risk_check"


def input_evidence(inputs: dict[str, Any]) -> list[AgentEvidence]:
    evidence = [
        AgentEvidence(
            id="ev_user_input",
            source_name="사용자 제공 입력",
            source_url="",
            checked_at="",
            note="현재 응답은 사용자 입력과 주입된 상권 데이터를 기준으로 판단합니다.",
        )
    ]
    data = as_dict(inputs.get("trade_area_data"))
    meta = as_dict(data.get("_meta"))
    if meta:
        evidence.append(
            AgentEvidence(
                id="ev_trade_area_data",
                source_name=str(meta.get("provider_label") or "상권 데이터 provider"),
                source_url="",
                checked_at=str(meta.get("normalized_at") or ""),
                note=(
                    "공식/외부 조회 데이터로 표시된 입력입니다."
                    if meta.get("is_real_data")
                    else "샘플 또는 사용자 입력 데이터입니다. 최종 판단 전 공식 조회로 대체해야 합니다."
                ),
            )
        )
    return evidence


def evidence_ids(evidence: list[AgentEvidence]) -> list[str]:
    return [item.id for item in evidence]


def as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def number(value: Any) -> float:
    if isinstance(value, int | float):
        return float(value)
    return 0.0


def numeric_values(values: dict[str, Any]) -> list[int]:
    return [int(value) for value in values.values() if isinstance(value, int | float)]


def missing_fields(values: dict[str, Any], fields: list[str]) -> list[str]:
    return [field for field in fields if not values.get(field)]


def missing_required(
    values: dict[str, object], *, invalid_values: set[str]
) -> list[str]:
    return [
        field
        for field, value in values.items()
        if value in invalid_values or value is None or value == ""
    ]


def competition_level(count: int) -> ImpactLevel:
    if count >= 8:
        return "high"
    if count >= 3:
        return "medium"
    return "low"


def is_real_trade_area_data(data: dict[str, Any]) -> bool:
    return bool(as_dict(data.get("_meta")).get("is_real_data"))


def trade_area_data_detail(data: dict[str, Any]) -> str:
    if not data:
        return "외부 상권 데이터가 아직 제공되지 않았습니다."
    meta = as_dict(data.get("_meta"))
    if meta.get("is_real_data"):
        provider = meta.get("provider_label") or "상권 데이터 provider"
        period = data.get("period") or "기준월 미입력"
        return f"{provider} 기준 데이터가 제공되었습니다. 기준월: {period}."
    return "상권 데이터는 있으나 샘플 또는 사용자 입력 데이터로 표시되어 공식 조회 보강이 필요합니다."


def blocked_unknown_agent_response(
    *, request_id: str, agent_id: str
) -> tuple[list[AgentRisk], str]:
    return (
        [
            AgentRisk(
                type="operation",
                level="medium",
                description=f"지원하지 않는 agent_id입니다: {agent_id}",
                recommended_action="공식 레지스트리의 상권·부동산·입지 에이전트 ID를 사용하세요.",
            )
        ],
        "상권·부동산·입지 매니저가 지원하지 않는 에이전트입니다.",
    )
