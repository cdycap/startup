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

from .common import get_playbook_hints, needs_more_input


def run_valuation_termsheet(request: AgentRunRequest) -> AgentRunResponse:
    inputs = request.inputs
    missing_fields = []
    if not inputs.get("fundraising_stage"):
        missing_fields.append("fundraising_stage")
    if inputs.get("target_raise_amount") in (None, ""):
        missing_fields.append("target_raise_amount")
    if inputs.get("pre_money_valuation") in (None, "") and inputs.get("post_money_valuation") in (None, ""):
        missing_fields.append("pre_or_post_money_valuation")
    if inputs.get("current_founder_equity") in (None, ""):
        missing_fields.append("current_founder_equity")
    if missing_fields:
        return needs_more_input(
            request=request,
            agent_name="밸류에이션·텀시트 에이전트",
            detail=(
                "밸류에이션과 텀시트 해석을 보려면 투자 단계, 목표 조달 금액, 밸류에이션 정보, 현재 창업자 지분 정보가 필요합니다. "
                f"부족한 입력: {', '.join(missing_fields)}"
            ),
        )

    stage = str(inputs.get("fundraising_stage"))
    raise_amount = _to_float(inputs.get("target_raise_amount")) or 0.0
    pre_money = _to_float(inputs.get("pre_money_valuation"))
    post_money = _to_float(inputs.get("post_money_valuation"))
    founder_equity = _to_float(inputs.get("current_founder_equity")) or 0.0
    option_pool = _to_float(inputs.get("option_pool_percent")) or 0.0
    liquidation_pref = str(inputs.get("liquidation_preference") or "미입력")
    board_terms = str(inputs.get("board_terms") or "미입력")
    anti_dilution = str(inputs.get("anti_dilution") or "미입력")
    playbook_hints = get_playbook_hints(request)

    if pre_money is None and post_money is not None:
        pre_money = max(post_money - raise_amount, 0.0)
    if post_money is None and pre_money is not None:
        post_money = pre_money + raise_amount

    investor_ownership = _safe_percent(raise_amount, post_money)
    diluted_founder_equity = founder_equity * (1 - investor_ownership / 100.0)
    after_option_pool = max(diluted_founder_equity - option_pool, 0.0)
    dilution_percent = max(founder_equity - after_option_pool, 0.0)

    evidence = [
        AgentEvidence(
            id="ev_term_internal",
            source_name="프로젝트 내부 텀시트 해석 가이드",
            source_url="",
            checked_at="2026-05-04",
            note="현재 응답은 입력값 기반의 해석용 초안이며, 법률·투자 자문을 대체하지 않습니다.",
        )
    ]
    risk_level = "medium"
    risk_desc = "기본 희석 구조는 해석 가능하지만 실제 텀시트는 조항 문구에 따라 경제적 효과가 크게 달라질 수 있습니다."
    if _is_high_term_risk(liquidation_pref, anti_dilution, option_pool):
        risk_level = "high"
        risk_desc = "청산우선권, 희석방지, 옵션풀 조건 중 하나 이상이 불리할 수 있어 실제 지분가치와 통제권에 큰 영향을 줄 수 있습니다."

    findings = [
        AgentFinding(
            title="희석 영향 요약",
            detail=(
                f"목표 조달 금액 {raise_amount:,.0f} 기준 투자자 지분은 약 {investor_ownership:.1f}%로 해석됩니다. "
                f"창업자 지분은 {founder_equity:.1f}%에서 약 {after_option_pool:.1f}% 수준까지 희석될 수 있습니다."
            ),
            impact="high",
            evidence_ids=["ev_term_internal"],
        ),
        AgentFinding(
            title="밸류에이션 기준 정리",
            detail=(
                f"Pre-money={_fmt_money(pre_money)} / Post-money={_fmt_money(post_money)} / "
                f"희석률 영향={dilution_percent:.1f}%p"
            ),
            impact="medium",
            evidence_ids=["ev_term_internal"],
        ),
        AgentFinding(
            title="주요 조항 점검 포인트",
            detail=(
                f"청산우선권={liquidation_pref}, anti-dilution={anti_dilution}, "
                f"board terms={board_terms}, option pool={option_pool:.1f}%"
            ),
            impact="high",
            evidence_ids=["ev_term_internal"],
        ),
    ]
    if playbook_hints.get("investor_focus"):
        findings.append(
            AgentFinding(
                title="플레이북 기준 반영",
                detail=str(playbook_hints["investor_focus"]),
                impact="medium",
                evidence_ids=["ev_term_internal"],
            )
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="밸류에이션·텀시트 에이전트",
        status="needs_expert_review",
        summary=(
            f"{stage} 단계의 투자 조건은 입력값 기준으로 1차 해석이 가능하지만, "
            "실제 텀시트 조항과 법적 문구는 전문가 검토가 필요합니다."
        ),
        findings=findings,
        risks=[
            AgentRisk(
                type="finance",
                level=risk_level,
                description=risk_desc,
                recommended_action="투자계약서 초안, 캡테이블, 옵션풀 계획을 기준으로 투자/법률 전문가와 함께 재검토합니다.",
            )
        ],
        next_actions=[
            AgentNextAction(
                title="캡테이블과 조달 구조 정리",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="텀시트 핵심 조항 전문가 검토",
                owner="expert",
                due_hint="서명 전",
                priority="P1",
            ),
            AgentNextAction(
                title="IR deck 및 투자 스토리 업데이트",
                owner="agent",
                due_hint="다음 단계",
                priority="P2",
            ),
        ],
        evidence=evidence,
        confidence=AgentConfidence(
            score=0.63,
            reason="입력값 기반 희석 해석은 가능하지만 실제 조항 문구와 협상 맥락에 따라 결과가 크게 달라질 수 있습니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="document_report",
            suggested_next_agent="document_report_ir_pitch_deck",
            reason="밸류에이션과 조달 구조가 정리되면 투자자용 자료와 스토리라인을 함께 보정하는 것이 좋습니다.",
        ),
    )


def _to_float(value: object) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_percent(numerator: float, denominator: float | None) -> float:
    if denominator in (None, 0):
        return 0.0
    return round((numerator / denominator) * 100.0, 1)


def _is_high_term_risk(liquidation_pref: str, anti_dilution: str, option_pool: float) -> bool:
    text = f"{liquidation_pref} {anti_dilution}".lower()
    return option_pool >= 15.0 or "participating" in text or "full ratchet" in text


def _fmt_money(value: float | None) -> str:
    if value is None:
        return "미입력"
    return f"{value:,.0f}"
