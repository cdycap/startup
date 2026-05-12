from app.playbooks.loader import load_playbook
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

from .common import maybe_run_llm_assist, needs_more_input


_TECH_SIGNAL_KEYWORDS = {
    "saas",
    "app",
    "ai",
    "rag",
    "software",
    "api",
    "데이터",
    "기술",
    "자동화",
    "플랫폼",
    "클라우드",
    "서비스형",
}


def run_rd_grant_navigation(request: AgentRunRequest) -> AgentRunResponse:
    inputs = request.inputs
    missing_fields = []
    if not inputs.get("business_item") and not request.business_type:
        missing_fields.append("business_item")
    if not inputs.get("research_area") and not inputs.get("industry_keywords"):
        missing_fields.append("research_area_or_industry_keywords")
    if not inputs.get("startup_stage_detail") and request.stage is None:
        missing_fields.append("startup_stage_detail_or_stage")
    if missing_fields:
        return needs_more_input(
            request=request,
            agent_name="R&D Grant Navigator 에이전트",
            detail=(
                "R&D 지원사업 적합성을 보려면 사업 내용, 기술 분야, 창업 단계 정보가 더 필요합니다. "
                f"부족한 입력: {', '.join(missing_fields)}"
            ),
        )

    tech_signal, signal_reasons = _detect_rd_signal(request)
    query_inputs = dict(inputs)
    query_inputs.setdefault("support_categories", ["R&D"])
    query_inputs.setdefault("target_agencies", ["K-Startup"])
    if inputs.get("research_area"):
        keywords = list(inputs.get("industry_keywords") or [])
        keywords.append(str(inputs["research_area"]))
        query_inputs["industry_keywords"] = keywords

    grant_result = search_grants(
        build_grant_query(
            query_inputs,
            business_type=request.business_type or "",
            region=request.region or "",
        )
    )
    rd_items = [item for item in grant_result["items"] if item["support_type"] == "R&D"]
    top_items = rd_items[:3]
    evidence = [
        AgentEvidence(
            id=f"ev_rd_{index + 1}",
            source_name=str(item["source_name"]),
            source_url=str(item["source_url"]),
            checked_at="2026-05-04",
            note=f"{item['title']} R&D 지원사업 샘플 후보",
        )
        for index, item in enumerate(top_items)
    ]

    if not tech_signal:
        llm_note, llm_evidence = maybe_run_llm_assist(
            request,
            evidence_id="ev_rd_llm",
            evidence_label="R&D 적합성 보강 메모",
            system_prompt=(
                "너는 창업지원 AI의 R&D 지원사업 코치다. "
                "기술형 신호가 부족한 경우 왜 일반 사업화 지원과 병행 검토해야 하는지 3문장 이내로 설명한다."
            ),
            user_prompt=(
                f"사업 내용: {request.inputs.get('business_item') or request.business_type or '미정'}\n"
                f"기술 분야: {request.inputs.get('research_area') or request.inputs.get('industry_keywords') or '미정'}\n"
                f"창업 단계: {request.inputs.get('startup_stage_detail') or request.stage or '미정'}\n"
                f"기술형 신호 판단 근거: {', '.join(signal_reasons) if signal_reasons else '부족'}\n\n"
                "R&D형보다 일반 사업화형과 병행 검토해야 하는 이유와, 기술형으로 전환하려면 무엇을 더 명확히 해야 하는지 설명해줘."
            ),
        )
        evidence = [llm_evidence] if llm_evidence is not None else []
        return AgentRunResponse(
            request_id=request.request_id,
            agent="R&D Grant Navigator 에이전트",
            status="completed",
            summary="현재 입력만 보면 전형적인 R&D형 창업 신호가 강하지 않아 일반 사업화 지원과 함께 비교 검토하는 것이 더 적절해 보입니다.",
            findings=[
                AgentFinding(
                    title="R&D 적합성 재확인 필요",
                    detail="업종, 사업 설명, 기술 분야 입력 기준으로는 기술개발 과제형 지원사업보다 일반 사업화형 지원사업이 더 적합할 수 있습니다.",
                    impact="medium",
                ),
                AgentFinding(
                    title="기술형 신호 부족",
                    detail=f"현재 판단 근거: {', '.join(signal_reasons) if signal_reasons else '기술형 플레이북 또는 키워드 신호 부족'}",
                    impact="medium",
                ),
                *(
                    [
                        AgentFinding(
                            title="LLM R&D 코멘트",
                            detail=llm_note,
                            impact="medium",
                            evidence_ids=["ev_rd_llm"],
                        )
                    ]
                    if llm_note
                    else []
                ),
            ],
            risks=[
                AgentRisk(
                    type="finance",
                    level="medium",
                    description="R&D 적합성이 낮은데 기술개발형 과제만 우선 탐색하면 실제 신청 가능성이 낮아질 수 있습니다.",
                    recommended_action="일반 지원사업 매칭과 병행하고, 기술개발 요소가 있다면 구체적인 연구 범위를 보강합니다.",
                )
            ],
            next_actions=[
                AgentNextAction(
                    title="연구개발 범위와 기술 차별점 보강",
                    owner="user",
                    due_hint="다음 응답",
                    priority="P1",
                ),
                AgentNextAction(
                    title="일반 지원사업과 병행 검토",
                    owner="agent",
                    due_hint="다음 단계",
                    priority="P1",
                ),
            ],
            evidence=evidence,
            confidence=AgentConfidence(
                score=0.59 if llm_note else 0.55,
                reason=(
                    "규칙 기반 기술 신호 판단에 더해 LLM 보강 설명을 제공했지만, 현재 입력에서는 기술형 신호가 충분하지 않습니다."
                    if llm_note
                    else "R&D 지원사업 전용 탐색은 가능하지만 현재 입력에서는 기술형 신호가 충분하지 않습니다."
                ),
            ),
            handoff=AgentHandoff(
                suggested_next_manager="funding_investment",
                suggested_next_agent="funding_investment_grant_matching",
                reason="일반 사업화 지원사업까지 포함해 다시 비교하는 것이 더 현실적입니다.",
            ),
        )

    if not rd_items:
        llm_note, llm_evidence = maybe_run_llm_assist(
            request,
            evidence_id="ev_rd_llm",
            evidence_label="R&D 후보 부재 해설",
            system_prompt=(
                "너는 창업지원 AI의 R&D 지원사업 코치다. "
                "기술형 신호는 있지만 바로 맞는 R&D 후보가 없을 때, 다음 탐색 방향을 3문장 이내로 설명한다."
            ),
            user_prompt=(
                f"사업 내용: {request.inputs.get('business_item') or request.business_type or '미정'}\n"
                f"기술형 신호: {', '.join(signal_reasons)}\n"
                f"검색 기관/카테고리: {query_inputs.get('target_agencies', [])} / {query_inputs.get('support_categories', [])}\n\n"
                "현재 왜 후보가 부족할 수 있는지와 다음에 어떤 정보를 보강하면 좋을지 설명해줘."
            ),
        )
        evidence = [llm_evidence] if llm_evidence is not None else []
        return AgentRunResponse(
            request_id=request.request_id,
            agent="R&D Grant Navigator 에이전트",
            status="completed",
            summary="기술형 창업 신호는 확인됐지만 현재 조건에 바로 맞는 R&D 후보를 찾지 못했습니다.",
            findings=[
                AgentFinding(
                    title="R&D 방향성은 확인됨",
                    detail=f"기술형 신호: {', '.join(signal_reasons)}",
                    impact="medium",
                ),
                AgentFinding(
                    title="후보 데이터 확대 필요",
                    detail="현재 연동된 소스 범위만으로는 후보가 충분하지 않아 TIPS 운영사, 부처별 기술개발 사업, 지역 테크 프로그램까지 추가 연동이 필요할 수 있습니다.",
                    impact="high",
                ),
                *(
                    [
                        AgentFinding(
                            title="LLM R&D 코멘트",
                            detail=llm_note,
                            impact="medium",
                            evidence_ids=["ev_rd_llm"],
                        )
                    ]
                    if llm_note
                    else []
                ),
            ],
            risks=[
                AgentRisk(
                    type="finance",
                    level="medium",
                    description="샘플 카탈로그가 좁으면 실제 신청 가능한 R&D 과제를 놓칠 수 있습니다.",
                    recommended_action="R&D 전용 데이터 소스를 추가하고 기술분야 키워드를 더 구체화합니다.",
                )
            ],
            next_actions=[
                AgentNextAction(
                    title="TRL 또는 기술개발 범위 구체화",
                    owner="user",
                    due_hint="다음 응답",
                    priority="P1",
                ),
                AgentNextAction(
                    title="R&D 전용 데이터 소스 확장",
                    owner="agent",
                    due_hint="개발 단계",
                    priority="P0",
                ),
            ],
            evidence=evidence,
            confidence=AgentConfidence(
                score=0.64 if llm_note else 0.6,
                reason=(
                    "기술형 방향과 보강 포인트는 정리했지만, 현재 연동된 소스 범위만으로는 직접 후보를 충분히 제시하진 못했습니다."
                    if llm_note
                    else "기술형 방향은 보이지만 현재 연동된 소스 범위만으로는 직접 후보를 충분히 제시하진 못했습니다."
                ),
            ),
            handoff=AgentHandoff(
                suggested_next_manager="document_report",
                suggested_next_agent="document_report_business_plan_application",
                reason="R&D형 사업은 기술개발 목표와 사업화 계획을 문서로 정리해두면 다음 탐색 정확도가 높아집니다.",
            ),
        )

    llm_note, llm_evidence = maybe_run_llm_assist(
        request,
        evidence_id="ev_rd_llm",
        evidence_label="R&D 후보 우선순위 해설",
        system_prompt=(
            "너는 창업지원 AI의 R&D 지원사업 코치다. "
            "주어진 후보와 기술형 신호만 바탕으로 왜 상위 R&D 후보가 맞는지와 신청 전 확인 포인트를 4문장 이내로 설명한다."
        ),
        user_prompt=(
            f"사업 내용: {request.inputs.get('business_item') or request.business_type or '미정'}\n"
            f"기술형 신호: {', '.join(signal_reasons)}\n"
            "상위 R&D 후보:\n"
            + "\n".join(
                [
                    f"- {item['title']} / {item['provider']} / 사유: {', '.join(item['match_reasons']) or '기본 조건 일치'}"
                    for item in top_items
                ]
            )
            + "\n\n가장 먼저 볼 후보와 신청 전에 검증할 기술 적합성 포인트 1개를 정리해줘."
        ),
    )
    if llm_evidence is not None:
        evidence.append(llm_evidence)

    return AgentRunResponse(
        request_id=request.request_id,
        agent="R&D Grant Navigator 에이전트",
        status="completed",
        summary=(
            f"기술형 창업 신호를 바탕으로 R&D 지원사업 후보 {len(rd_items)}건을 탐색했고 "
            f"상위 {len(top_items)}건을 정리했습니다."
            + (" LLM 보강 코멘트도 함께 포함했습니다." if llm_note else "")
        ),
        findings=[
            AgentFinding(
                title="R&D 적합성 신호",
                detail=f"현재 판단 근거: {', '.join(signal_reasons)}",
                impact="medium",
            ),
            *(
                [
                    AgentFinding(
                        title="LLM R&D 코멘트",
                        detail=llm_note,
                        impact="medium",
                        evidence_ids=["ev_rd_llm"],
                    )
                ]
                if llm_note
                else []
            ),
            *[
                AgentFinding(
                    title=f"R&D 후보 {index + 1}",
                    detail=(
                        f"{item['title']} / {item['provider']} / 마감 힌트: {item['deadline_hint']} / "
                        f"매칭 사유: {', '.join(item['match_reasons']) or '기본 조건 일치'}"
                    ),
                    impact="high" if index == 0 else "medium",
                    evidence_ids=[f"ev_rd_{index + 1}"],
                )
                for index, item in enumerate(top_items)
            ],
        ],
        risks=[
            AgentRisk(
                type="finance",
                level="medium",
                description="현재 추천은 연동된 데이터 소스 기준이므로 실제 공고 일정, 기술 적합성, 가점 요건은 다시 검증해야 합니다.",
                recommended_action="공식 R&D 공고와 운영사 조건, 기술개발 계획서를 함께 검토합니다.",
            )
        ],
        next_actions=[
            AgentNextAction(
                title="기술개발 목표와 사업화 계획 문서화",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="상위 R&D 공고 원문 확인",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
        ],
        evidence=evidence,
        confidence=AgentConfidence(
            score=0.73 if llm_note else 0.69,
            reason=(
                "기술 신호 판단과 후보 탐색에 더해 LLM 보강 해설을 제공했지만 실시간 공고 최신성은 추가 검증이 필요합니다."
                if llm_note
                else "플레이북과 기술 키워드 기반 적합성 판단 및 연동 소스 탐색은 수행했지만 실시간 공고 최신성은 추가 검증이 필요합니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="document_report",
            suggested_next_agent="document_report_business_plan_application",
            reason="R&D형 지원사업은 기술개발 목표, 사업화 계획, 팀 역량을 문서화해두면 신청 준비에 바로 연결할 수 있습니다.",
        ),
    )


def _detect_rd_signal(request: AgentRunRequest) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    active_playbooks = request.active_playbooks or []
    loaded_playbooks = {
        playbook_id: load_playbook(playbook_id) or ""
        for playbook_id in active_playbooks
    }

    if "saas" in active_playbooks:
        reasons.append("saas 플레이북 활성")

    business_text_parts = [
        str(request.business_type or ""),
        str(request.inputs.get("business_item", "")),
        str(request.inputs.get("research_area", "")),
        " ".join(str(item) for item in request.inputs.get("industry_keywords", [])),
    ]
    business_text = " ".join(business_text_parts).lower()
    matched_keywords = [keyword for keyword in _TECH_SIGNAL_KEYWORDS if keyword in business_text]
    if matched_keywords:
        reasons.append(f"기술 키워드: {', '.join(sorted(matched_keywords))}")

    if any("R&D" in content or "AI" in content or "기술" in content for content in loaded_playbooks.values()):
        reasons.append("활성 플레이북에 기술/R&D 문맥 존재")

    return bool(reasons), reasons
