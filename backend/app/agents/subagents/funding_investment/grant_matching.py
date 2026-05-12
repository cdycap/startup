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

from .common import get_playbook_hints, maybe_run_llm_assist, needs_more_input


def run_grant_matching(request: AgentRunRequest) -> AgentRunResponse:
    inputs = request.inputs
    founder_type = str(inputs.get("founder_type") or "예비창업자")
    missing_fields = []
    if not inputs.get("business_item") and not request.business_type:
        missing_fields.append("business_item")
    if not inputs.get("target_region") and not request.region:
        missing_fields.append("target_region")
    if (
        inputs.get("funding_needed_min") is None
        and inputs.get("funding_needed_max") is None
        and request.budget is None
    ):
        missing_fields.append("funding_needed_min_or_max")
    if missing_fields:
        return needs_more_input(
            request=request,
            agent_name="정부지원사업 매칭 에이전트",
            detail=(
                "지원사업 후보를 좁히려면 창업자 상태, 사업 내용, 지역, 필요 자금 범위가 더 필요합니다. "
                f"부족한 입력: {', '.join(missing_fields)}"
            ),
        )

    region = inputs.get("target_region") or request.region or "미정 지역"
    business_item = inputs.get("business_item") or request.business_type or "미정 아이템"
    playbook_hints = get_playbook_hints(request)
    query_inputs = dict(inputs)
    query_inputs["founder_type"] = founder_type
    if not query_inputs.get("preferred_support_types") and playbook_hints["preferred_support_types"]:
        query_inputs["preferred_support_types"] = playbook_hints["preferred_support_types"]
    if not query_inputs.get("target_agencies") and playbook_hints["preferred_agencies"]:
        query_inputs["target_agencies"] = playbook_hints["preferred_agencies"]
    grant_result = search_grants(
        build_grant_query(
            query_inputs,
            business_type=request.business_type or "",
            region=request.region or "",
        )
    )
    items = grant_result["items"]
    evidence = [
        AgentEvidence(
            id=f"ev_grant_{index + 1}",
            source_name=str(item["source_name"]),
            source_url=str(item["source_url"]),
            checked_at="2026-05-04",
            note=(
                f"{item['title']} 내부 샘플 fallback 후보 프로그램"
                if item.get("is_fallback")
                else f"{item['title']} 연동 데이터 소스 기준 후보 프로그램"
            ),
        )
        for index, item in enumerate(items)
    ]
    top_items = items[:3]
    llm_note = None
    llm_evidence = None
    if top_items:
        llm_note, llm_evidence = maybe_run_llm_assist(
            request,
            evidence_id="ev_grant_llm",
            evidence_label="지원사업 추천 해설",
            system_prompt=(
                "너는 창업지원 AI의 정부지원사업 매칭 코치다. "
                "새로운 사실을 만들지 말고, 주어진 후보와 매칭 사유만 바탕으로 "
                "왜 상위 후보가 맞는지와 무엇을 먼저 확인할지 4문장 이내 한국어로 설명한다."
            ),
            user_prompt=(
                f"사업 아이템: {business_item}\n"
                f"창업자 유형: {founder_type}\n"
                f"지역: {region}\n"
                f"플레이북: {', '.join(playbook_hints['labels']) or '없음'}\n"
                f"상위 후보:\n"
                + "\n".join(
                    [
                        f"- {item['title']} / {item['provider']} / {item['support_type']} / "
                        f"사유: {', '.join(item['match_reasons']) or '기본 조건 일치'}"
                        for item in top_items
                    ]
                )
                + "\n\n가장 먼저 검토할 후보 1개와 그 이유, 그리고 신청 전에 다시 볼 체크포인트 1개를 정리해줘."
            ),
        )
        if llm_evidence is not None:
            evidence.append(llm_evidence)
    if not items:
        return AgentRunResponse(
            request_id=request.request_id,
            agent="정부지원사업 매칭 에이전트",
            status="completed",
            summary=(
                f"{founder_type} 조건의 {business_item}에 대해 {region} 기준으로 연동 데이터 소스를 탐색했지만 "
                "현재 입력에 바로 맞는 후보를 찾지 못했습니다."
            ),
            findings=[
                AgentFinding(
                    title="검색 조건은 구성됨",
                    detail="창업자 유형, 사업 내용, 지역, 자금 범위를 기준으로 후보 탐색을 시도했습니다.",
                    impact="medium",
                ),
                *(
                    [
                        AgentFinding(
                            title="플레이북 기준 반영",
                            detail=(
                                f"활성 플레이북: {', '.join(playbook_hints['labels'])}. "
                                f"우선 지원 형태: {', '.join(playbook_hints['preferred_support_types'])}"
                            ),
                            impact="medium",
                        )
                    ]
                    if playbook_hints["labels"]
                    else []
                ),
                AgentFinding(
                    title="추가 세분화 필요",
                    detail="업종 키워드, 선호 지원 형태, 창업 단계 정보를 더 구체화하면 매칭 정확도를 높일 수 있습니다.",
                    impact="medium",
                ),
            ],
            risks=[
                AgentRisk(
                    type="finance",
                    level="medium",
                    description="조건이 넓거나 애매하면 실제 지원 가능한 사업을 놓치거나 낮은 적합도 후보가 섞일 수 있습니다.",
                    recommended_action="창업 단계와 선호 지원 형태를 구체화해 다시 탐색합니다.",
                )
            ],
            next_actions=[
                AgentNextAction(
                    title="업종 키워드와 창업 단계 보강",
                    owner="user",
                    due_hint="다음 응답",
                    priority="P1",
                )
            ],
            evidence=[],
            confidence=AgentConfidence(
                score=0.52,
                reason="연동 데이터 소스 기준 탐색은 수행했지만 입력 세분화와 실제 공고 데이터 확장이 더 필요합니다.",
            ),
            handoff=AgentHandoff(
                suggested_next_manager="funding_investment",
                suggested_next_agent="funding_investment_grant_matching",
                reason="탐색 조건을 더 구체화한 뒤 같은 에이전트에서 다시 매칭하는 것이 적절합니다.",
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="정부지원사업 매칭 에이전트",
        status="completed",
        summary=(
            f"{founder_type} 조건의 {business_item}에 대해 {region} 기준 연동 데이터 소스를 탐색해 "
            f"{grant_result['total_matches']}건의 후보 중 상위 {len(top_items)}건을 정리했습니다."
            + (
                " live 후보가 부족한 일부 구간은 내부 샘플 fallback으로 보완했습니다."
                if any(item.get("is_fallback") for item in top_items)
                else ""
            )
            + (" LLM 추천 해설도 함께 포함했습니다." if llm_note else "")
        ),
        findings=[
            AgentFinding(
                title="플레이북 기준 반영",
                detail=(
                    f"활성 플레이북: {', '.join(playbook_hints['labels'])} / "
                    f"우선 지원 형태: {', '.join(query_inputs.get('preferred_support_types', [])) or '미설정'} / "
                    f"우선 기관: {', '.join(query_inputs.get('target_agencies', [])) or '미설정'}"
                ),
                impact="medium",
            ),
            AgentFinding(
                title="지원대상 일치",
                detail=_summarize_support_target_matches(top_items),
                impact="high" if _has_support_target_match(top_items) else "medium",
            ),
            AgentFinding(
                title="제외대상 경고",
                detail=_summarize_exclusion_warnings(top_items),
                impact="medium",
            ),
            AgentFinding(
                title="제출서류 많은 후보",
                detail=_summarize_document_heavy_items(top_items),
                impact="medium",
            ),
            *(
                [
                    AgentFinding(
                        title="LLM 추천 해설",
                        detail=llm_note,
                        impact="medium",
                        evidence_ids=["ev_grant_llm"],
                    )
                ]
                if llm_note
                else []
            ),
            *[
                AgentFinding(
                    title=f"추천 후보 {index + 1}",
                    detail=(
                        f"{item['title']} / {item['provider']} / {item['support_type']} / "
                        f"마감 힌트: {item['deadline_hint']} / "
                        f"매칭 사유: {', '.join(item['match_reasons']) or '기본 조건 일치'}"
                        + (" / 데이터 유형: 내부 샘플 fallback" if item.get("is_fallback") else " / 데이터 유형: 연동 소스")
                    ),
                    impact="high" if index == 0 else "medium",
                    evidence_ids=[f"ev_grant_{index + 1}"],
                )
                for index, item in enumerate(top_items)
            ],
        ],
        risks=[
            AgentRisk(
                type="finance",
                level="medium",
                description="현재 추천은 샘플 카탈로그 기반이라 실제 공고 마감일과 자격 요건은 다시 검증해야 합니다.",
                recommended_action="실공고 조회 도구를 연결하거나 공식 공고 페이지에서 최신 조건과 마감일을 확인합니다.",
            )
        ],
        next_actions=[
            AgentNextAction(
                title="상위 후보 공고 원문 확인",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="사업계획서 초안과 제출 문서 보강",
                owner="user",
                due_hint="신청 전",
                priority="P1",
            ),
        ],
        evidence=evidence,
        confidence=AgentConfidence(
            score=0.72 if llm_note else 0.68,
            reason=(
                "입력 기반 탐색과 후보 정리에 더해 LLM 보강 해설을 제공하지만, 실시간 공고 데이터 최신성 검증은 여전히 추가로 필요합니다."
                if llm_note
                else "입력 기반 탐색과 샘플 카탈로그 매칭은 수행했지만 실시간 공고 데이터 연결 전이라 최신성 검증은 추가로 필요합니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="document_report",
            suggested_next_agent="document_report_business_plan_application",
            reason="상위 후보가 정리됐으므로 신청 전 사업계획서 초안과 제출 문서를 함께 준비하는 것이 좋습니다.",
        ),
    )


def _has_support_target_match(items: list[dict[str, object]]) -> bool:
    return any(
        any(
            isinstance(reason, str)
            and ("지원대상 일치" in reason or "창업자 유형 일치" in reason)
            for reason in item.get("match_reasons", [])
        )
        for item in items
    )


def _summarize_support_target_matches(items: list[dict[str, object]]) -> str:
    matched = []
    for item in items:
        reasons = [
            reason
            for reason in item.get("match_reasons", [])
            if isinstance(reason, str)
            and ("지원대상 일치" in reason or "창업자 유형 일치" in reason)
        ]
        if reasons:
            matched.append(f"{item['title']}({', '.join(reasons[:2])})")
    return ", ".join(matched[:3]) or "상위 후보 중 명시적 지원대상 일치 신호는 제한적입니다."


def _summarize_exclusion_warnings(items: list[dict[str, object]]) -> str:
    warnings = []
    for item in items:
        exclusions = item.get("exclusion_target_summary", [])
        if exclusions:
            warnings.append(f"{item['title']}({'; '.join(exclusions[:2])})")
    return ", ".join(warnings[:3]) or "상위 후보에서 확인된 제외대상 경고는 없습니다."


def _summarize_document_heavy_items(items: list[dict[str, object]]) -> str:
    document_items = [
        f"{item['title']}(제출서류 {int(item.get('submission_document_count', 0))}건)"
        for item in items
        if int(item.get("submission_document_count", 0)) > 0
    ]
    return ", ".join(document_items[:3]) or "상위 후보 중 제출서류 신호가 많은 공고는 아직 없습니다."
