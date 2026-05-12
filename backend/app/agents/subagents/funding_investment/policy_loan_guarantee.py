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


def run_policy_loan_guarantee(request: AgentRunRequest) -> AgentRunResponse:
    inputs = request.inputs
    required_fields = [
        "founder_type",
        "business_item",
        "loan_purpose",
        "funding_needed_amount",
    ]
    missing_fields = [field for field in required_fields if not inputs.get(field)]
    if not inputs.get("business_age_months") and request.stage is None:
        missing_fields.append("business_age_months_or_stage")
    if inputs.get("tax_arrears") is None:
        missing_fields.append("tax_arrears")
    if missing_fields:
        return needs_more_input(
            request=request,
            agent_name="정책자금·보증 Advisor 에이전트",
            detail=(
                "정책자금과 보증 가능성을 보려면 창업자 상태, 사업 내용, 자금 목적, 필요 금액, 업력 또는 단계, "
                f"체납 여부가 필요합니다. 부족한 입력: {', '.join(missing_fields)}"
            ),
        )

    founder_type = inputs.get("founder_type")
    business_item = inputs.get("business_item")
    loan_purpose = inputs.get("loan_purpose")
    amount = inputs.get("funding_needed_amount")
    needs_guarantee = inputs.get("needs_guarantee")
    tax_arrears = inputs.get("tax_arrears")
    revenue = inputs.get("annual_revenue")
    existing_loans = inputs.get("existing_loans") or []
    playbook_hints = get_playbook_hints(request)

    evidence = [
        AgentEvidence(
            id="ev_internal_policy_notice",
            source_name="프로젝트 내부 구현 상태 메모",
            source_url="",
            checked_at="2026-05-04",
            note="실제 정책자금 데이터 소스는 아직 연결되지 않았고, 현재 응답은 입력 검토 중심의 사전 점검 단계입니다.",
        )
    ]
    risk_level = "medium"
    risk_desc = "정책자금 후보는 있을 수 있으나 실제 상품 적합성과 한도는 공식 공고와 금융기관 심사를 확인해야 합니다."
    if tax_arrears or existing_loans:
        risk_level = "high"
        risk_desc = "체납 또는 기존 차입 정보 때문에 심사 제한이나 상환 부담 리스크가 커질 수 있습니다."

    return AgentRunResponse(
        request_id=request.request_id,
        agent="정책자금·보증 Advisor 에이전트",
        status="needs_expert_review",
        summary=(
            f"{founder_type} 기준으로 {business_item}의 {loan_purpose} 자금 {amount:,}원 검토는 가능해 보이지만, "
            "정책자금·보증 상품의 실제 대상 여부와 상환 부담은 공식 상품 조건과 전문가 확인이 필요합니다."
        ),
        findings=[
            AgentFinding(
                title="사전 적합성 검토 가능",
                detail=(
                    f"사업 단계, 자금 목적, 필요 금액, 보증 필요 여부({needs_guarantee})를 기준으로 "
                    "후보 상품군을 좁히는 1차 상담은 가능합니다."
                ),
                impact="medium",
                evidence_ids=["ev_internal_policy_notice"],
            ),
            AgentFinding(
                title="실심사 전 확인 필요",
                detail=(
                    "정책자금과 보증은 업력, 매출, 기존 차입, 체납 여부, 대표 신용 상태에 따라 실제 가능성이 크게 달라집니다."
                ),
                impact="high",
                evidence_ids=["ev_internal_policy_notice"],
            ),
            *(
                [
                    AgentFinding(
                        title="플레이북 기준 자금 해석",
                        detail=playbook_hints["policy_focus"],
                        impact="medium",
                        evidence_ids=["ev_internal_policy_notice"],
                    )
                ]
                if playbook_hints["policy_focus"]
                else []
            ),
            AgentFinding(
                title="매출 및 차입 구조 점검 권장",
                detail=(
                    f"최근 연매출={revenue if revenue is not None else '미입력'}, 기존 대출 건수={len(existing_loans)} 기준으로 "
                    "상환 가능성과 자금 필요성 설명 자료를 준비하는 것이 좋습니다."
                ),
                impact="medium",
                evidence_ids=["ev_internal_policy_notice"],
            ),
        ],
        risks=[
            AgentRisk(
                type="finance",
                level=risk_level,
                description=risk_desc,
                recommended_action="공식 상품 공고, 보증기관 조건, 최근 재무자료를 바탕으로 전문가와 함께 재검토합니다.",
            )
        ],
        next_actions=[
            AgentNextAction(
                title="최근 재무자료와 기존 차입 현황 정리",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="정책자금·보증 공식 조건 조회 연결",
                owner="agent",
                due_hint="개발 단계",
                priority="P0",
            ),
            AgentNextAction(
                title="상환 부담 전문가 검토",
                owner="expert",
                due_hint="신청 전",
                priority="P1",
            ),
        ],
        evidence=evidence,
        confidence=AgentConfidence(
            score=0.58,
            reason="입력 기반 사전 점검은 가능하지만 실제 상품 조건 조회와 전문가 검토가 빠져 있어 확정 판단은 어렵습니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="finance_tax",
            suggested_next_agent="finance_tax_cashflow_runway",
            reason="정책자금 검토 전에 월별 현금흐름과 상환 가능성을 함께 보면 대출 부담을 더 정확히 판단할 수 있습니다.",
        ),
    )
