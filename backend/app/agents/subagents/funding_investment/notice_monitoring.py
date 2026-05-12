from datetime import date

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
from app.tools.funding_investment.grant_search_tool import parse_date_safe

from .common import get_playbook_hints, needs_more_input


def run_notice_monitoring(request: AgentRunRequest) -> AgentRunResponse:
    inputs = request.inputs
    missing_fields = []
    if (
        not inputs.get("monitor_keywords")
        and not inputs.get("target_agencies")
        and not inputs.get("support_categories")
    ):
        missing_fields.append("monitor_keywords_or_scope")
    if not inputs.get("alert_frequency"):
        missing_fields.append("alert_frequency")
    if not inputs.get("target_region") and not request.region:
        missing_fields.append("target_region")
    if missing_fields:
        return needs_more_input(
            request=request,
            agent_name="공고 모니터링·알림 에이전트",
            detail=(
                "모니터링 범위와 알림 정책을 정하려면 키워드, 기관/카테고리 범위, 알림 주기가 더 필요합니다. "
                f"부족한 입력: {', '.join(missing_fields)}"
            ),
        )

    keywords = inputs.get("monitor_keywords") or []
    agencies = inputs.get("target_agencies") or []
    frequency = inputs.get("alert_frequency")
    playbook_hints = get_playbook_hints(request)
    query_inputs = dict(inputs)
    if not query_inputs.get("support_categories") and playbook_hints["preferred_support_types"]:
        query_inputs["support_categories"] = playbook_hints["preferred_support_types"]
    if not query_inputs.get("target_agencies") and playbook_hints["preferred_agencies"]:
        query_inputs["target_agencies"] = playbook_hints["preferred_agencies"]
    if not query_inputs.get("monitor_keywords") and playbook_hints["monitor_keywords"]:
        query_inputs["monitor_keywords"] = playbook_hints["monitor_keywords"]
    grant_result = search_grants(
        build_grant_query(
            query_inputs,
            business_type=request.business_type or "",
            region=request.region or "",
        )
    )
    items = grant_result["items"]
    ranked_items = _rank_notice_items(items)
    grouped_items = _group_notice_items(ranked_items)
    evidence = [
        AgentEvidence(
            id=f"ev_notice_{index + 1}",
            source_name=str(item["source_name"]),
            source_url=str(item["source_url"]),
            checked_at="2026-05-04",
            note=f"{item['title']} 모니터링 후보",
        )
        for index, item in enumerate(ranked_items)
    ]
    top_items = ranked_items[:3]
    if not items:
        return AgentRunResponse(
            request_id=request.request_id,
            agent="공고 모니터링·알림 에이전트",
            status="completed",
            summary="현재 모니터링 조건으로는 추적할 후보 공고를 찾지 못했습니다.",
            findings=[
                AgentFinding(
                    title="모니터링 범위 재조정 필요",
                    detail="키워드나 기관 범위를 조금 더 넓히거나 지원 카테고리를 조정하면 후보를 찾을 가능성이 높아집니다.",
                    impact="medium",
                ),
                *(
                    [
                        AgentFinding(
                            title="플레이북 기준 반영",
                            detail=(
                                f"활성 플레이북: {', '.join(playbook_hints['labels'])}. "
                                f"우선 키워드: {', '.join(playbook_hints['monitor_keywords'])}"
                            ),
                            impact="medium",
                        )
                    ]
                    if playbook_hints["labels"]
                    else []
                ),
            ],
            risks=[
                AgentRisk(
                    type="finance",
                    level="medium",
                    description="모니터링 조건이 너무 좁으면 실제 기회를 놓칠 수 있습니다.",
                    recommended_action="키워드, 기관, 지역 범위를 다시 조정해 탐색합니다.",
                )
            ],
            next_actions=[
                AgentNextAction(
                    title="모니터링 키워드 또는 기관 범위 확장",
                    owner="user",
                    due_hint="다음 응답",
                    priority="P1",
                )
            ],
            evidence=[],
            confidence=AgentConfidence(
                score=0.5,
                reason="샘플 카탈로그 탐색은 수행했지만 현재 조건으로는 후보가 조회되지 않았습니다.",
            ),
            handoff=AgentHandoff(
                suggested_next_manager="funding_investment",
                suggested_next_agent="funding_investment_notice_monitoring",
                reason="모니터링 범위를 조정한 뒤 같은 에이전트에서 다시 탐색하는 것이 적절합니다.",
            ),
        )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="공고 모니터링·알림 에이전트",
        status="completed",
        summary=(
            f"키워드={keywords or ['미지정']} 기관={agencies or ['미지정']} 기준으로 "
            f"탐색 결과 {grant_result['total_matches']}건을 확인했고 상위 {len(top_items)}건을 모니터링 후보로 정리했습니다."
        ),
        findings=[
            AgentFinding(
                title="모니터링 조건 정리",
                detail=(
                    f"키워드={keywords or ['미지정']}, 기관={agencies or ['미지정']}, "
                    f"알림 주기={frequency} 기준으로 추적 규칙을 만들 수 있습니다."
                ),
                impact="medium",
            ),
            AgentFinding(
                title="신규 공고",
                detail=(
                    ", ".join(
                        f"{item['title']}({item['deadline_hint']})"
                        for item in grouped_items["new_notices"][:3]
                    )
                    or "해당 없음"
                ),
                impact="high" if grouped_items["new_notices"] else "medium",
            ),
            AgentFinding(
                title="중요 공고",
                detail=(
                    ", ".join(
                        f"{item['title']}({item['notice_priority']})"
                        for item in grouped_items["important_notices"][:3]
                    )
                    or "해당 없음"
                ),
                impact="high" if grouped_items["important_notices"] else "medium",
            ),
            AgentFinding(
                title="준비서류 많은 공고",
                detail=(
                    ", ".join(
                        item["title"] for item in grouped_items["document_heavy_notices"][:3]
                    )
                    or "해당 없음"
                ),
                impact="medium",
            ),
            *(
                [
                    AgentFinding(
                        title="플레이북 기준 반영",
                        detail=(
                            f"활성 플레이북: {', '.join(playbook_hints['labels'])} / "
                            f"우선 기관: {', '.join(query_inputs.get('target_agencies', [])) or '미설정'} / "
                            f"우선 카테고리: {', '.join(query_inputs.get('support_categories', [])) or '미설정'}"
                        ),
                        impact="medium",
                    )
                ]
                if playbook_hints["labels"]
                else []
            ),
            *[
                AgentFinding(
                    title=f"모니터링 후보 {index + 1}",
                    detail=(
                        f"{item['title']} / {item['provider']} / {item['support_type']} / "
                        f"마감 힌트: {item['deadline_hint']} / "
                        f"중요도: {item['notice_priority']} / "
                        f"사유: {', '.join(item['match_reasons']) or '기본 조건 일치'}"
                    ),
                    impact="high" if index == 0 else "medium",
                    evidence_ids=[f"ev_notice_{index + 1}"],
                )
                for index, item in enumerate(top_items)
            ],
        ],
        risks=[
            AgentRisk(
                type="finance",
                level="medium",
                description="현재는 샘플 카탈로그 기준이라 실시간 신규 공고와 실제 마감일 변동은 다시 확인해야 합니다.",
                recommended_action="실제 공고 조회와 알림 채널을 연결한 뒤 최신 공고 기준으로 모니터링을 자동화합니다.",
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
                title="알림 주기와 마감 임박 기준 확정",
                owner="user",
                due_hint="이번 주",
                priority="P1",
            ),
            AgentNextAction(
                title="실시간 공고 조회 및 알림 도구 연동",
                owner="agent",
                due_hint="개발 단계",
                priority="P0",
            ),
        ],
        evidence=evidence,
        confidence=AgentConfidence(
            score=0.64,
            reason="모니터링 규칙과 샘플 기반 후보 탐색은 가능하지만 실시간 공고 최신성은 별도 데이터 연동이 필요합니다.",
        ),
        handoff=AgentHandoff(
            suggested_next_manager="funding_investment",
            suggested_next_agent="funding_investment_grant_matching",
            reason="모니터링 결과 중 신청 우선순위를 더 구체화하려면 지원사업 매칭 에이전트에서 적합도를 다시 정리하는 것이 좋습니다.",
        ),
    )


def _rank_notice_items(items: list[dict[str, object]]) -> list[dict[str, object]]:
    ranked = [dict(item) for item in items]
    for item in ranked:
        attachment_signals = [
            reason
            for reason in item.get("match_reasons", [])
            if isinstance(reason, str) and reason.startswith("첨부문서")
        ]
        has_submission_signal = any(
            isinstance(reason, str) and "제출서류 확인 가능" in reason
            for reason in item.get("match_reasons", [])
        )
        priority_score = int(item.get("match_score", 0))
        if attachment_signals:
            priority_score += 2
        if has_submission_signal:
            priority_score += 1
        item["notice_priority_score"] = priority_score
        item["notice_priority"] = _priority_label(priority_score, attachment_signals, has_submission_signal)

    ranked.sort(
        key=lambda item: (
            int(item.get("notice_priority_score", 0)),
            int(item.get("match_score", 0)),
            str(item.get("title", "")),
        ),
        reverse=True,
    )
    return ranked


def _priority_label(
    priority_score: int, attachment_signals: list[str], has_submission_signal: bool
) -> str:
    if attachment_signals and has_submission_signal:
        return "high"
    if priority_score >= 9 or attachment_signals:
        return "high"
    if priority_score >= 6:
        return "medium"
    return "low"


def _group_notice_items(items: list[dict[str, object]]) -> dict[str, list[dict[str, object]]]:
    return {
        "new_notices": [item for item in items if _looks_new_notice(item)],
        "important_notices": [item for item in items if str(item.get("notice_priority")) == "high"],
        "document_heavy_notices": [
            item
            for item in items
            if any(
                isinstance(reason, str) and "제출서류 확인 가능" in reason
                for reason in item.get("match_reasons", [])
            )
        ],
    }


def _looks_new_notice(item: dict[str, object]) -> bool:
    published_at = parse_date_safe(str(item.get("published_at", "")))
    if published_at is not None:
        return (date.today() - published_at).days <= 7

    deadline_hint = str(item.get("deadline_hint", ""))
    deadline_start = parse_date_safe(deadline_hint.split("~", 1)[0].strip())
    if deadline_start is not None:
        return (date.today() - deadline_start).days <= 7
    return False
