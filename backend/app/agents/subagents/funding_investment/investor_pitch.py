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

from .common import get_playbook_hints, maybe_run_llm_assist, needs_more_input


def run_investor_pitch(request: AgentRunRequest) -> AgentRunResponse:
    inputs = request.inputs
    missing_fields = []
    if not inputs.get("business_item") and not request.business_type:
        missing_fields.append("business_item")
    if not inputs.get("fundraising_stage"):
        missing_fields.append("fundraising_stage")
    if inputs.get("target_customer") is None:
        missing_fields.append("target_customer")
    if inputs.get("traction_summary") is None and inputs.get("monthly_revenue") is None:
        missing_fields.append("traction_summary_or_monthly_revenue")
    if missing_fields:
        return needs_more_input(
            request=request,
            agent_name="투자자 매칭·피치 에이전트",
            detail=(
                "투자자 유형과 피치 전략을 보려면 사업 내용, 투자 단계, 타깃 고객, 초기 지표 정보가 더 필요합니다. "
                f"부족한 입력: {', '.join(missing_fields)}"
            ),
        )

    playbook_hints = get_playbook_hints(request)
    fundraising_stage = str(inputs.get("fundraising_stage", "미정"))
    business_item = str(inputs.get("business_item") or request.business_type or "미정 아이템")
    target_customer = str(inputs.get("target_customer", "미정 고객"))
    traction_summary = str(
        inputs.get("traction_summary")
        or _build_traction_summary(
            inputs.get("monthly_revenue"),
            inputs.get("active_users"),
            inputs.get("paying_customers"),
        )
    )
    investor_targets = _pick_investor_targets(playbook_hints["investor_targets"], fundraising_stage)
    investor_focus = str(playbook_hints.get("investor_focus") or _default_investor_focus(fundraising_stage))
    llm_note, llm_evidence = maybe_run_llm_assist(
        request,
        evidence_id="ev_investor_llm",
        evidence_label="투자자 피치 보강 메모",
        system_prompt=(
            "너는 창업지원 AI의 투자자 매칭·피치 코치다. "
            "사실을 새로 만들지 말고, 주어진 입력과 규칙 기반 투자자 추천을 바탕으로 "
            "창업자가 바로 써먹을 수 있는 피치 방향만 3문장 이내 한국어로 제안한다."
        ),
        user_prompt=(
            f"사업 아이템: {business_item}\n"
            f"투자 단계: {fundraising_stage}\n"
            f"타깃 고객: {target_customer}\n"
            f"현재 traction: {traction_summary}\n"
            f"우선 투자자 유형: {', '.join(investor_targets)}\n"
            f"핵심 피치 포인트 초안: {investor_focus}\n"
            f"활성 플레이북: {', '.join(playbook_hints['labels']) or '없음'}\n\n"
            "위 정보를 바탕으로 투자자 미팅 첫 1분에서 강조할 포인트와 보완이 필요한 약점 1가지를 간결하게 정리해줘."
        ),
    )
    evidence = [
        AgentEvidence(
            id="ev_investor_internal",
            source_name="프로젝트 내부 투자 피치 가이드",
            source_url="",
            checked_at="2026-05-04",
            note="현재 응답은 입력값과 플레이북 기반 초기 분류이며 외부 투자자 DB 매칭은 아직 연결되지 않았습니다.",
        )
    ]
    if llm_evidence is not None:
        evidence.append(llm_evidence)
    risk_level = "medium"
    risk_desc = "초기 지표와 투자 스토리가 약하면 적합한 투자자 유형을 잘못 잡거나 미팅 전환율이 낮을 수 있습니다."
    if _is_low_signal(inputs):
        risk_level = "high"
        risk_desc = "투자 단계 대비 견고한 traction 또는 확장 스토리가 부족해 피치 전환율이 낮을 가능성이 큽니다."

    return AgentRunResponse(
        request_id=request.request_id,
        agent="투자자 매칭·피치 에이전트",
        status="completed",
        summary=(
            f"{fundraising_stage} 단계의 {business_item}에 대해 현재 입력 기준으로 "
            f"{', '.join(investor_targets)} 유형 투자자를 우선 검토하는 것이 적절해 보입니다."
            + (" LLM 보강 코멘트도 함께 정리했습니다." if llm_note else "")
        ),
        findings=[
            AgentFinding(
                title="우선 투자자 유형",
                detail=f"추천 대상: {', '.join(investor_targets)}",
                impact="high",
                evidence_ids=["ev_investor_internal"],
            ),
            AgentFinding(
                title="핵심 피치 포인트",
                detail=investor_focus,
                impact="high",
                evidence_ids=["ev_investor_internal"],
            ),
            AgentFinding(
                title="현재 traction 요약",
                detail=f"타깃 고객={target_customer} / 현재 지표={traction_summary}",
                impact="medium",
                evidence_ids=["ev_investor_internal"],
            ),
            *(
                [
                    AgentFinding(
                        title="LLM 피치 코멘트",
                        detail=llm_note,
                        impact="medium",
                        evidence_ids=["ev_investor_llm"],
                    )
                ]
                if llm_note
                else []
            ),
            *(
                [
                    AgentFinding(
                        title="플레이북 기준 반영",
                        detail=f"활성 플레이북: {', '.join(playbook_hints['labels'])}",
                        impact="medium",
                        evidence_ids=["ev_investor_internal"],
                    )
                ]
                if playbook_hints["labels"]
                else []
            ),
        ],
        risks=[
            AgentRisk(
                type="finance",
                level=risk_level,
                description=risk_desc,
                recommended_action="투자 단계에 맞는 traction 정리와 스토리라인 보강 후 투자자 세분화를 다시 검토합니다.",
            )
        ],
        next_actions=[
            AgentNextAction(
                title="핵심 지표와 성장 스토리 1페이지 정리",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="피치덱 초안 작성",
                owner="agent",
                due_hint="다음 단계",
                priority="P1",
            ),
            AgentNextAction(
                title="외부 투자자 DB 또는 파트너 소스 연동",
                owner="agent",
                due_hint="개발 단계",
                priority="P0",
            ),
        ],
        evidence=evidence,
        confidence=AgentConfidence(
            score=0.7 if llm_note else 0.66,
            reason=(
                "플레이북과 입력 기반 분류에 더해 LLM 보강 코멘트로 피치 스토리라인을 다듬었지만 실제 투자자 데이터 매칭은 아직 연결되지 않았습니다."
                if llm_note
                else "플레이북과 입력 기반으로 투자자 유형 및 피치 방향성은 정리할 수 있지만 실제 투자자 데이터 매칭은 아직 연결되지 않았습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="document_report",
            suggested_next_agent="document_report_ir_pitch_deck",
            reason="투자자 유형과 피치 포인트가 정리됐으므로 IR deck 초안으로 바로 연결하는 것이 효율적입니다.",
        ),
    )


def _pick_investor_targets(playbook_targets: object, fundraising_stage: str) -> list[str]:
    stage = fundraising_stage.lower()
    base_targets = list(playbook_targets or [])
    if "pre-seed" in stage or "seed" in stage:
        return _dedupe(["엔젤", "액셀러레이터"] + base_targets)
    if "series a" in stage or "series-a" in stage:
        return _dedupe(["초기 VC", "전략적 파트너"] + base_targets)
    if "bridge" in stage:
        return _dedupe(["기존 투자자", "전략적 파트너"] + base_targets)
    return _dedupe(base_targets or ["엔젤", "액셀러레이터"])


def _default_investor_focus(fundraising_stage: str) -> str:
    stage = fundraising_stage.lower()
    if "series a" in stage or "series-a" in stage:
        return "반복 매출, 성장 효율, 확장 가능성, 팀 실행력을 중심으로 설명하는 것이 적절합니다."
    if "seed" in stage or "pre-seed" in stage:
        return "문제의 크기, 초기 고객 반응, 팀 역량, 왜 지금 해결해야 하는지에 초점을 맞추는 것이 적절합니다."
    return "시장성, 초기 지표, 팀 역량, 다음 단계 자금 사용 계획을 분명히 보여주는 것이 적절합니다."


def _build_traction_summary(
    monthly_revenue: object, active_users: object, paying_customers: object
) -> str:
    parts = []
    if monthly_revenue not in (None, ""):
        parts.append(f"월매출 {monthly_revenue}")
    if active_users not in (None, ""):
        parts.append(f"활성 사용자 {active_users}")
    if paying_customers not in (None, ""):
        parts.append(f"유료 고객 {paying_customers}")
    return ", ".join(parts) if parts else "정량 traction 미입력"


def _is_low_signal(inputs: dict[str, object]) -> bool:
    monthly_revenue = inputs.get("monthly_revenue")
    active_users = inputs.get("active_users")
    traction_summary = inputs.get("traction_summary")
    return not any(value not in (None, "", 0, "0") for value in [monthly_revenue, active_users, traction_summary])


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        lowered = item.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        result.append(item)
    return result
