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
from app.tools.funding_investment.grant_search_tool import build_grant_query, search_grants

from .common import get_playbook_hints, needs_more_input, region_applies_to_local_item


def run_local_grant(request: AgentRunRequest) -> AgentRunResponse:
    inputs = request.inputs
    target_region = str(inputs.get("target_region") or request.region or "").strip()
    if not target_region:
        return needs_more_input(
            request=request,
            agent_name="Local Grant 에이전트",
            detail="지역 지원사업은 지역 조건이 핵심이므로 `target_region` 또는 상위 `region` 정보가 필요합니다.",
        )

    playbook_hints = get_playbook_hints(request)
    grant_result = search_grants(
        build_grant_query(
            inputs,
            business_type=request.business_type or "",
            region=request.region or "",
        )
    )
    local_items = [
        item
        for item in grant_result["items"]
        if item["region"] != "전국"
        and region_applies_to_local_item(target_region, str(item["region"]))
    ]
    top_items = local_items[:3]
    evidence = [
        AgentEvidence(
            id=f"ev_local_{index + 1}",
            source_name=str(item["source_name"]),
            source_url=str(item["source_url"]),
            checked_at="2026-05-04",
            note=f"{item['title']} 지역 지원사업 후보",
        )
        for index, item in enumerate(top_items)
    ]

    if not local_items:
        return AgentRunResponse(
            request_id=request.request_id,
            agent="Local Grant 에이전트",
            status="completed",
            summary=f"{target_region} 기준으로 지역 지원사업을 탐색했지만 현재 조건에 바로 맞는 후보를 찾지 못했습니다.",
            findings=[
                AgentFinding(
                    title="지역 조건은 확인됨",
                    detail=f"탐색 기준 지역은 {target_region}로 설정되었습니다.",
                    impact="medium",
                ),
                *(
                    [
                        AgentFinding(
                            title="플레이북 기준 반영",
                            detail=playbook_hints["local_grant_note"],
                            impact="medium",
                        )
                    ]
                    if playbook_hints["local_grant_note"]
                    else []
                ),
                AgentFinding(
                    title="후보 추가 필요",
                    detail="현재 연동된 지역 소스 범위에서는 해당 조건에 맞는 후보가 적어, 지자체·산하기관 소스 확장이나 조건 재조정이 필요할 수 있습니다.",
                    impact="high",
                ),
            ],
            risks=[
                AgentRisk(
                    type="finance",
                    level="medium",
                    description="지역 지원사업 데이터가 충분하지 않으면 실제 기회를 놓칠 수 있습니다.",
                    recommended_action="지자체 창업포털과 지역 재단 공고를 추가 데이터 소스로 연결합니다.",
                )
            ],
            next_actions=[
                AgentNextAction(
                    title="세부 지역 또는 기관 범위 보강",
                    owner="user",
                    due_hint="다음 응답",
                    priority="P1",
                ),
                AgentNextAction(
                    title="지역 지원사업 데이터 소스 확대",
                    owner="agent",
                    due_hint="개발 단계",
                    priority="P0",
                ),
            ],
            evidence=[],
            confidence=AgentConfidence(
                score=0.51,
                reason="지역 조건은 확인했지만 현재 연동된 지역 소스 범위에서는 직접 후보가 충분하지 않습니다.",
            ),
            handoff=AgentHandoff(
                suggested_next_manager="funding_investment",
                suggested_next_agent="funding_investment_grant_matching",
                reason="지역사업이 부족하면 전국 단위 지원사업까지 포함해 다시 매칭하는 것이 현실적입니다.",
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="Local Grant 에이전트",
        status="completed",
        summary=(
            f"{target_region} 기준으로 지역 지원사업 후보 {len(local_items)}건을 탐색했고 "
            f"상위 {len(top_items)}건을 정리했습니다."
        ),
        findings=[
            *(
                [
                    AgentFinding(
                        title="플레이북 기준 반영",
                        detail=playbook_hints["local_grant_note"],
                        impact="medium",
                    )
                ]
                if playbook_hints["local_grant_note"]
                else []
            ),
            *[
                AgentFinding(
                    title=f"지역 후보 {index + 1}",
                    detail=(
                        f"{item['title']} / {item['provider']} / 지역={item['region']} / "
                        f"지원 형태={item['support_type']} / 마감 힌트: {item['deadline_hint']} / "
                        f"매칭 사유: {', '.join(item['match_reasons']) or '지역 조건 일치'}"
                    ),
                    impact="high" if index == 0 else "medium",
                    evidence_ids=[f"ev_local_{index + 1}"],
                )
                for index, item in enumerate(top_items)
            ]
        ],
        risks=[
            AgentRisk(
                type="finance",
                level="medium",
                description="현재 추천은 연동된 지역 소스 기준이므로 실제 지자체 공고 일정과 세부 자격은 다시 확인해야 합니다.",
                recommended_action="지자체 또는 지역 창업기관 공식 페이지에서 최신 공고 원문을 확인합니다.",
            )
        ],
        next_actions=[
            AgentNextAction(
                title="상위 지역 공고 원문 확인",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="지역 가점과 제출 문서 확인",
                owner="user",
                due_hint="신청 전",
                priority="P1",
            ),
        ],
        evidence=evidence,
        confidence=AgentConfidence(
            score=0.66,
            reason="지역 조건 기반 후보 탐색은 가능하지만 실제 지자체 공고 최신성은 별도 확인이 필요합니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="document_report",
            suggested_next_agent="document_report_business_plan_application",
            reason="지역사업 신청 전에 제출용 사업계획서와 필수 문서를 정리하는 것이 좋습니다.",
        ),
    )
