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
from app.services.llm_client import LLMClientError, llm_client


_PLAYBOOK_HINTS = {
    "saas": {
        "label": "SaaS·앱",
        "preferred_support_types": ["R&D", "사업화"],
        "preferred_agencies": ["K-Startup"],
        "monitor_keywords": ["SaaS", "AI", "R&D", "TIPS"],
        "policy_focus": "개발비, 클라우드 비용, 인건비, 유료전환 전 런웨이 관점으로 자금 부담을 본다.",
        "local_grant_note": "지역사업보다 전국형 사업화·R&D 지원이 더 적합할 수 있다.",
        "investor_targets": ["엔젤", "액셀러레이터", "초기 VC", "TIPS 운영사"],
        "investor_focus": "문제의 크기, 반복 사용성, 기술 차별점, 초기 지표와 향후 확장성을 강조한다.",
    },
    "cafe": {
        "label": "카페·음식점",
        "preferred_support_types": ["사업화", "보조금", "멘토링"],
        "preferred_agencies": ["중소벤처기업부", "서울시", "경기도"],
        "monitor_keywords": ["소상공인", "창업", "사업화"],
        "policy_focus": "보증금, 인테리어, 장비, 초기 운영자금과 고정비 부담을 함께 본다.",
        "local_grant_note": "오프라인 업종은 지역 창업지원과 지자체 사업의 실효성이 높다.",
        "investor_targets": ["엔젤", "전략적 파트너"],
        "investor_focus": "단일 매장 수익성보다 확장 모델, 브랜드화 가능성, 가맹·제품화 여부를 분명히 해야 한다.",
    },
    "ecommerce": {
        "label": "온라인 쇼핑몰",
        "preferred_support_types": ["사업화", "보조금"],
        "preferred_agencies": ["K-Startup", "중소벤처기업부"],
        "monitor_keywords": ["이커머스", "판로", "사업화"],
        "policy_focus": "재고, 광고비, 반품비, 플랫폼 수수료를 반영한 운전자금 부담을 본다.",
        "local_grant_note": "전국형 사업이 많지만 물류·지역 특화사업은 지역 사업과 함께 검토할 수 있다.",
        "investor_targets": ["엔젤", "액셀러레이터", "커머스 특화 VC"],
        "investor_focus": "반복 구매율, CAC 대비 LTV, 브랜드 차별화, 재고 회전과 채널 확장성을 강조한다.",
    },
    "academy": {
        "label": "학원·교육",
        "preferred_support_types": ["사업화", "보조금", "멘토링"],
        "preferred_agencies": ["지자체", "중소벤처기업부"],
        "monitor_keywords": ["교육", "창업", "사업화"],
        "policy_focus": "시설비, 초기 모집비, 강사 인건비, 학원 인허가 리스크를 함께 본다.",
        "local_grant_note": "지역 기반 창업지원과 소상공인 사업의 적합도가 상대적으로 높다.",
        "investor_targets": ["엔젤", "전략적 파트너"],
        "investor_focus": "단순 학원 운영보다 콘텐츠 확장성, 반복 매출 구조, 온라인화 가능성을 보여줘야 한다.",
    },
    "beauty": {
        "label": "뷰티",
        "preferred_support_types": ["사업화", "보조금", "멘토링"],
        "preferred_agencies": ["지자체", "중소벤처기업부"],
        "monitor_keywords": ["뷰티", "브랜드", "창업"],
        "policy_focus": "시설비, 장비, 재고, 재시술·CS 비용과 규제 리스크를 함께 본다.",
        "local_grant_note": "오프라인 매장형이면 지역 사업 적합도가 높고 브랜드형이면 전국 사업도 병행 검토가 필요하다.",
        "investor_targets": ["엔젤", "브랜드 특화 VC", "전략적 파트너"],
        "investor_focus": "재방문율, 객단가, 제품화 가능성, 브랜딩과 채널 확장성을 강조한다.",
    },
}


def needs_more_input(
    request: AgentRunRequest, agent_name: str, detail: str
) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent=agent_name,
        status="needs_more_input",
        summary="정확한 추천을 위해 핵심 입력이 더 필요합니다.",
        findings=[
            AgentFinding(
                title="추가 입력 필요",
                detail=detail,
                impact="medium",
            )
        ],
        risks=[
            AgentRisk(
                type="finance",
                level="medium",
                description="입력이 부족한 상태에서 추천하면 부적합한 지원사업이나 금융 상품을 안내할 수 있습니다.",
                recommended_action="핵심 입력값을 보완한 뒤 다시 실행합니다.",
            )
        ],
        next_actions=[
            AgentNextAction(
                title="필수 입력값 보완",
                owner="user",
                due_hint="다음 응답",
                priority="P1",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.4,
            reason="사용자 조건이 충분히 구조화되지 않아 후보 판단의 정확도가 낮습니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="funding_investment",
            suggested_next_agent=request.agent_id,
            reason="필수 입력이 보완되면 같은 에이전트에서 다시 판단할 수 있습니다.",
        ),
    )


def generic_funding_response(request: AgentRunRequest) -> AgentRunResponse:
    return AgentRunResponse(
        request_id=request.request_id,
        agent=request.agent_id,
        status="needs_more_input",
        summary="이 서브에이전트는 아직 상세 구현 전 단계입니다.",
        findings=[
            AgentFinding(
                title="구현 대기",
                detail="현재는 우선 구현 대상 외 서브에이전트에 대해 기본 응답만 제공합니다.",
                impact="medium",
            )
        ],
        risks=[
            AgentRisk(
                type="finance",
                level="medium",
                description="상세 로직이 없는 상태에서 금융 판단을 단정할 수 없습니다.",
                recommended_action="우선 구현 순서에 따라 세부 로직과 도구 연동을 추가합니다.",
            )
        ],
        next_actions=[
            AgentNextAction(
                title="세부 입력 또는 구현 우선순위 확정",
                owner="user",
                due_hint="다음 작업",
                priority="P2",
            )
        ],
        evidence=[],
        confidence=AgentConfidence(
            score=0.33,
            reason="공식 레지스트리에는 등록되어 있지만 세부 로직은 아직 구현되지 않았습니다.",
        ),
        handoff=AgentHandoff(),
    )


def region_applies_to_local_item(target_region: str, item_region: str) -> bool:
    return item_region in target_region or target_region in item_region


def get_playbook_hints(request: AgentRunRequest) -> dict[str, object]:
    active_playbooks = list(request.active_playbooks or [])
    lower_business_type = str(request.business_type or "").lower()
    inferred = []
    for playbook_id in _PLAYBOOK_HINTS:
        if playbook_id in active_playbooks:
            inferred.append(playbook_id)
        elif playbook_id in lower_business_type:
            inferred.append(playbook_id)
    if not inferred:
        return {
            "active_ids": [],
            "labels": [],
            "preferred_support_types": [],
            "preferred_agencies": [],
            "monitor_keywords": [],
            "policy_focus": "",
            "local_grant_note": "",
            "investor_targets": [],
            "investor_focus": "",
        }

    labels = []
    support_types: list[str] = []
    agencies: list[str] = []
    monitor_keywords: list[str] = []
    policy_focus_parts: list[str] = []
    local_notes: list[str] = []
    investor_targets: list[str] = []
    investor_focus_parts: list[str] = []
    for playbook_id in inferred:
        hint = _PLAYBOOK_HINTS[playbook_id]
        labels.append(hint["label"])
        support_types.extend(hint["preferred_support_types"])
        agencies.extend(hint["preferred_agencies"])
        monitor_keywords.extend(hint["monitor_keywords"])
        policy_focus_parts.append(hint["policy_focus"])
        local_notes.append(hint["local_grant_note"])
        investor_targets.extend(hint["investor_targets"])
        investor_focus_parts.append(hint["investor_focus"])

    return {
        "active_ids": _dedupe_strings(inferred),
        "labels": _dedupe_strings(labels),
        "preferred_support_types": _dedupe_strings(support_types),
        "preferred_agencies": _dedupe_strings(agencies),
        "monitor_keywords": _dedupe_strings(monitor_keywords),
        "policy_focus": " ".join(_dedupe_strings(policy_focus_parts)),
        "local_grant_note": " ".join(_dedupe_strings(local_notes)),
        "investor_targets": _dedupe_strings(investor_targets),
        "investor_focus": " ".join(_dedupe_strings(investor_focus_parts)),
    }


def maybe_run_llm_assist(
    request: AgentRunRequest,
    *,
    evidence_id: str,
    evidence_label: str,
    system_prompt: str,
    user_prompt: str,
    checked_at: str = "2026-05-07",
) -> tuple[str | None, AgentEvidence | None]:
    if not request.inputs.get("use_llm"):
        return None, None

    try:
        result = llm_client.complete(system_prompt=system_prompt, user_prompt=user_prompt)
    except LLMClientError as exc:
        return (
            f"LLM 보강 코멘트는 연결 실패로 생략하고 규칙 기반 판단을 유지합니다. 실패 원인: {exc}",
            AgentEvidence(
                id=evidence_id,
                source_name="Funding LLM Assist",
                source_url="",
                checked_at=checked_at,
                note=f"{evidence_label} 생성 시도는 있었지만 LLM 호출이 실패했습니다.",
            ),
        )

    return (
        result.content.strip(),
        AgentEvidence(
            id=evidence_id,
            source_name="Funding LLM Assist",
            source_url="",
            checked_at=checked_at,
            note=f"{evidence_label} 생성을 위해 {result.provider}/{result.model} 응답을 보조적으로 반영했습니다.",
        ),
    )


def _dedupe_strings(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        lowered = item.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        result.append(item)
    return result
