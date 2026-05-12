import json
from datetime import date
from typing import Any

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
from app.tools.marketing_gtm.brand_identity_knowledge import (
    build_brand_identity_template as _build_brand_identity_template,
    build_checklist_gap_review as _build_checklist_gap_review,
    build_knowledge_artifacts as _build_knowledge_artifacts,
    build_knowledge_summary as _build_knowledge_summary,
    build_risk_rule_review as _build_risk_rule_review,
    load_brand_identity_knowledge as _load_brand_identity_knowledge,
)
from app.tools.marketing_gtm.brand_identity_tool import (
    BrandProfile,
    build_ip_check as _build_ip_check,
    build_message_hierarchy as _build_message_hierarchy,
    build_name_candidates as _build_name_candidates,
    build_one_liner as _build_one_liner,
    build_positioning as _build_positioning,
    build_tone_guide as _build_tone_guide,
    extract_business_type_from_message as _extract_business_type_from_message,
    select_brand_name_for_copy as _select_brand_name_for_copy,
    select_brand_profile,
)


AGENT_MANIFEST: dict[str, object] = {
    "agent_id": "marketing_gtm_brand_identity",
    "name": "Brand Identity 에이전트",
    "description": "브랜드 포지셔닝, 톤앤매너, 한 문장 소개, 메시지 계층, 상표/IP handoff를 설계한다.",
    "use_when": [
        "사용자가 브랜드 이름, 메시지, 톤앤매너를 묻는다.",
        "경쟁자와 구분되는 포지션과 차별점이 필요하다.",
        "상세페이지나 콘텐츠에 쓸 브랜드 기준 문장이 필요하다.",
        "브랜드명 확정 전 상표/IP 검토가 필요하다.",
    ],
    "routing_keywords": [
        "브랜드",
        "브랜딩",
        "이름",
        "네이밍",
        "톤",
        "톤앤매너",
        "메시지",
        "슬로건",
        "차별점",
        "포지션",
        "포지셔닝",
        "정체성",
        "상표",
        "ip",
    ],
    "input_schema": {
        "brand_name": "브랜드명",
        "target_customer": "타깃 고객",
        "problem": "고객 문제",
        "offer": "핵심 제안",
        "tone": "톤앤매너",
        "differentiation": "차별점",
        "competitors": "비교할 경쟁자 목록",
        "brand_values": "브랜드가 지키고 싶은 가치",
        "use_llm": "LLM 기반 브랜드명/메시지 생성 여부",
    },
    "outputs": [
        "브랜드 포지셔닝",
        "톤앤매너 기준",
        "한 문장 소개",
        "메시지 계층",
        "상표/IP 법무 handoff",
    ],
    "handoff": ["legal_compliance_ip_check", "marketing_gtm_content_seo"],
}


def run(request: AgentRunRequest) -> AgentRunResponse:
    context = _build_context(request)
    profile = select_brand_profile(context)
    ai_result = _build_ai_brand_identity(context, profile) if context["use_llm"] else {}
    brand_name_for_copy = str(
        ai_result.get("selected_name") or _select_brand_name_for_copy(context, profile)
    )
    name_candidates = str(
        ai_result.get("name_candidates") or _build_name_candidates(context, profile)
    )
    positioning = str(
        ai_result.get("positioning")
        or _build_positioning(context, profile, brand_name_for_copy)
    )
    one_liner = str(
        ai_result.get("one_liner")
        or _build_one_liner(context, profile, brand_name_for_copy)
    )
    tone_guide = _build_tone_guide(context, profile)
    message_hierarchy = str(
        ai_result.get("message_hierarchy") or _build_message_hierarchy(context, profile)
    )
    ip_check = _build_ip_check(context, brand_name_for_copy)
    missing_questions = _build_missing_questions(context)
    checklist_gap_review = _build_checklist_gap_review(context)
    risk_rule_review = _build_risk_rule_review(context, checklist_gap_review)
    brand_identity_template = _build_brand_identity_template(
        context, brand_name_for_copy, name_candidates
    )
    knowledge_summary = _build_knowledge_summary(
        checklist_gap_review, risk_rule_review
    )

    return AgentRunResponse(
        request_id=request.request_id,
        agent="Brand Identity 에이전트",
        status="completed",
        summary=(
            f"{brand_name_for_copy}의 브랜드 정체성을 {profile.label} 관점으로 보고 "
            "포지셔닝, 톤앤매너, 한 문장 소개, 메시지 계층을 정리했습니다."
        ),
        findings=[
            AgentFinding(
                title="브랜드명 후보",
                detail=name_candidates,
                impact="high",
            ),
            AgentFinding(
                title="브랜드 포지셔닝",
                detail=positioning,
                impact="high",
            ),
            AgentFinding(
                title="한 문장 소개",
                detail=one_liner,
                impact="high",
            ),
            AgentFinding(
                title="톤앤매너 기준",
                detail=tone_guide,
                impact="medium",
            ),
            AgentFinding(
                title="메시지 계층",
                detail=message_hierarchy,
                impact="high",
            ),
            AgentFinding(
                title="상표/IP handoff",
                detail=ip_check,
                impact="high",
            ),
            AgentFinding(
                title="지식팩 기반 브랜드 준비도",
                detail=knowledge_summary,
                impact=checklist_gap_review["impact"],
                evidence_ids=_knowledge_evidence_ids(),
            ),
            AgentFinding(
                title="브랜드 브리프·네이밍 템플릿",
                detail=brand_identity_template,
                impact="medium",
                evidence_ids=_knowledge_evidence_ids(),
            ),
            AgentFinding(
                title="추가로 확인할 질문",
                detail=_format_missing_questions(missing_questions),
                impact="medium",
            ),
        ],
        risks=_dedupe_risks(
            [
                AgentRisk(
                    type="market",
                    level="medium",
                    description=profile.avoid_note,
                    recommended_action="브랜드 문구를 고객 문제, 구매 이유, 증거, 행동 요청 순서로 다시 점검합니다.",
                ),
                AgentRisk(
                    type="legal",
                    level="medium",
                    description="브랜드명, 로고, 슬로건은 상표권·저작권·도메인 사용 가능성 검토 없이 확정하면 변경 비용이 커질 수 있습니다.",
                    recommended_action="브랜드명 확정 전 법무·인허가·컴플라이언스 매니저의 IP 체크 에이전트로 넘겨 선행조사를 진행합니다.",
                ),
            ]
            + _build_knowledge_risks(risk_rule_review)
        ),
        next_actions=[
            AgentNextAction(
                title="브랜드 한 문장 소개 후보 2~3개 비교",
                owner="user",
                due_hint="다음 응답",
                priority="P1",
            ),
            AgentNextAction(
                title="상표/IP 선행조사로 이동",
                owner="agent",
                due_hint="브랜드명 확정 전",
                priority="P1",
            ),
            AgentNextAction(
                title="메시지 계층을 콘텐츠·SEO 소재로 확장",
                owner="agent",
                due_hint="브랜드 기준 문장 확정 후",
                priority="P2",
            ),
        ],
        evidence=_knowledge_evidence(),
        confidence=AgentConfidence(
            score=0.66 if missing_questions else 0.8,
            reason=(
                "일부 브랜드 핵심 정보가 비어 있어 기본 profile 기반 제안과 추가 질문을 함께 반환했습니다."
                if missing_questions
                else "브랜드명, 고객, 제안, 차별점 정보가 있어 브랜드 기준 문장을 구체화했습니다."
            ),
        ),
        handoff=AgentHandoff(
            suggested_next_manager="legal_compliance",
            suggested_next_agent="legal_compliance_ip_check",
            reason="브랜드명, 슬로건, 로고를 확정하기 전에 상표/IP 선행조사와 출원 우선순위를 확인해야 합니다.",
        ),
        artifacts={
            "knowledge_pack": _build_knowledge_artifacts(
                context,
                checklist_gap_review,
                risk_rule_review,
                brand_identity_template,
            ),
            "brand_identity_template": brand_identity_template,
        },
    )


def _build_context(request: AgentRunRequest) -> dict[str, Any]:
    inputs = request.inputs
    business_type = (
        request.business_type
        or inputs.get("business_type")
        or _extract_business_type_from_message(_text(inputs.get("user_message"), ""))
        or "미정 업종"
    )
    return {
        "business_type": business_type,
        "user_message": _text(inputs.get("user_message"), ""),
        "brand_name": _text(inputs.get("brand_name"), "브랜드명 미정"),
        "target_customer": _text(inputs.get("target_customer"), "타깃 고객 미정"),
        "problem": _text(inputs.get("problem"), "고객 문제 미정"),
        "offer": _text(inputs.get("offer"), "핵심 제안 미정"),
        "tone": _text(inputs.get("tone"), ""),
        "differentiation": _text(inputs.get("differentiation"), "차별점 미정"),
        "competitors": inputs.get("competitors") or [],
        "brand_values": inputs.get("brand_values") or [],
        "proof_assets": inputs.get("proof_assets") or inputs.get("evidence_assets") or "",
        "naming_constraints": inputs.get("naming_constraints") or "",
        "forbidden_words": inputs.get("forbidden_words") or [],
        "ip_check_needed": inputs.get("ip_check_needed"),
        "use_llm": bool(inputs.get("use_llm")),
    }


def _build_ai_brand_identity(
    context: dict[str, Any], profile: BrandProfile
) -> dict[str, str]:
    system_prompt = (
        "너는 창업지원 AI의 Brand Identity 에이전트다. "
        "사용자 입력만 바탕으로 브랜드명 후보, 포지셔닝, 한 문장 소개, 메시지 계층을 만든다. "
        "타깃 고객 미정, 차별점 미정 같은 내부 placeholder를 절대 쓰지 않는다. "
        "브랜드명은 흔한 접미사 반복을 피하고 업종의 경험을 반영한다. JSON만 반환한다."
    )
    user_prompt = (
        f"사용자 원문: {context['user_message'] or '미입력'}\n"
        f"업종: {context['business_type']}\n"
        f"브랜드 profile: {profile.label}\n"
        f"타깃 고객: {context['target_customer']}\n"
        f"고객 문제: {context['problem']}\n"
        f"핵심 제안: {context['offer']}\n"
        f"톤앤매너: {context['tone'] or profile.default_tone}\n"
        f"차별점: {context['differentiation']}\n\n"
        "주의: 업종이 로컬 매장/공간형이면 컨설팅, 전략자문, 데이터, SaaS 같은 전문서비스 이름과 메시지를 만들지 마라.\n"
        "주의: 업종과 무관한 영어 컨설팅 회사명처럼 보이는 이름을 만들지 마라.\n"
        "다음 JSON 형식으로만 답해라.\n"
        "{\n"
        '  "selected_name": "가장 추천하는 브랜드명",\n'
        '  "name_candidates": "브랜드명 후보 5개와 각 후보의 짧은 이유",\n'
        '  "positioning": "브랜드 포지셔닝 문단",\n'
        '  "one_liner": "한 문장 소개",\n'
        '  "message_hierarchy": "1. 고객 문제... 2. 핵심 약속... 3. 차별 근거... 4. 신뢰 증거... 5. 행동 요청..."\n'
        "}\n"
    )
    try:
        result = llm_client.complete(
            system_prompt=system_prompt, user_prompt=user_prompt
        )
        parsed = _parse_llm_json(result.content)
    except (LLMClientError, json.JSONDecodeError, ValueError, TypeError):
        return {}
    return {
        key: str(value).strip()
        for key, value in parsed.items()
        if key
        in {
            "selected_name",
            "name_candidates",
            "positioning",
            "one_liner",
            "message_hierarchy",
        }
        and str(value).strip()
    }


def _parse_llm_json(content: str) -> dict[str, Any]:
    stripped = content.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.startswith("json"):
            stripped = stripped[4:].strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("LLM response did not contain JSON object")
    parsed = json.loads(stripped[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("LLM brand response is not an object")
    return parsed


def _build_missing_questions(context: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    if context["target_customer"] == "타깃 고객 미정":
        questions.append("가장 먼저 설득할 고객군은 누구인가요?")
    if context["offer"] == "핵심 제안 미정":
        questions.append("고객에게 한 문장으로 약속할 핵심 제안은 무엇인가요?")
    if context["differentiation"] == "차별점 미정":
        questions.append("경쟁자와 가장 다르게 말할 수 있는 근거는 무엇인가요?")
    return questions


def _format_missing_questions(questions: list[str]) -> str:
    if not questions:
        return "현재 입력만으로 1차 브랜드 정체성 설계가 가능합니다."
    return "정확도를 높이려면 " + " / ".join(questions)


def _build_knowledge_risks(risk_rule_review: list[dict[str, str]]) -> list[AgentRisk]:
    risks: list[AgentRisk] = []
    for rule in risk_rule_review:
        risk_type = "legal" if "ip" in rule["id"] else "market"
        risks.append(
            AgentRisk(
                type=risk_type,
                level=rule["level"],  # type: ignore[arg-type]
                description=rule["message"],
                recommended_action=rule["recommended_action"],
            )
        )
    return risks


def _dedupe_risks(risks: list[AgentRisk]) -> list[AgentRisk]:
    seen: set[tuple[str, str]] = set()
    deduped: list[AgentRisk] = []
    for risk in risks:
        key = (risk.type, risk.description)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(risk)
    return deduped


def _knowledge_evidence() -> list[AgentEvidence]:
    return [
        AgentEvidence(
            id=str(source["doc_id"]),
            source_name=str(source["title"]),
            source_url="internal://agents/subagents/marketing_gtm/knowledge/brand_identity",
            checked_at=str(source.get("last_verified_at") or date.today().isoformat()),
            note=str(source["summary"]),
        )
        for source in _load_brand_identity_knowledge()["sources"]["sources"]
    ]


def _knowledge_evidence_ids() -> list[str]:
    return [
        str(source["doc_id"])
        for source in _load_brand_identity_knowledge()["sources"]["sources"]
    ]


def _text(value: object, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default
