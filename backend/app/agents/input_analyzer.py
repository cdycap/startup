import json
import re
from typing import Any

from app.schemas.agent_contract import OrchestrateRequest
from app.schemas.orchestration import StartupInputAnalysis
from app.services.llm_client import LLMClientError, llm_client


_BUSINESS_KEYWORDS = {
    "cafe": ["카페", "커피", "테이크아웃", "음료", "디저트"],
    "ecommerce": ["이커머스", "커머스", "온라인몰", "스마트스토어", "쇼핑몰"],
    "saas": ["saas", "앱", "소프트웨어", "구독", "플랫폼"],
    "academy": ["학원", "교육", "강의", "클래스"],
    "beauty": ["뷰티", "미용", "네일", "헤어", "피부"],
    "restaurant": ["식당", "음식점", "분식", "배달", "외식"],
    "fitness": ["헬스", "피트니스", "pt", "요가", "필라테스"],
}

_BUSINESS_ALIASES = {
    "카페": "cafe",
    "커피": "cafe",
    "테이크아웃 카페": "cafe",
    "온라인몰": "ecommerce",
    "쇼핑몰": "ecommerce",
    "스마트스토어": "ecommerce",
    "이커머스": "ecommerce",
    "앱": "saas",
    "소프트웨어": "saas",
    "플랫폼": "saas",
    "학원": "academy",
    "교육": "academy",
    "뷰티": "beauty",
    "미용": "beauty",
    "식당": "restaurant",
    "음식점": "restaurant",
    "피트니스": "fitness",
    "헬스": "fitness",
}

_STAGE_ALIASES = {
    "아이디어": "idea",
    "아이디어 단계": "idea",
    "검토": "idea",
    "준비": "pre_open",
    "오픈 준비": "pre_open",
    "개업 준비": "pre_open",
    "운영": "operation",
    "운영 중": "operation",
    "성장": "growth",
    "확장": "growth",
}

_OPERATION_TYPE_ALIASES = {
    "테이크아웃": "takeout",
    "포장": "takeout",
    "오프라인": "offline_store",
    "매장": "offline_store",
    "점포": "offline_store",
    "온라인": "online",
}

_GOAL_ALIASES = {
    "검증": "validation",
    "시장검증": "validation",
    "시장 검증": "validation",
    "확인": "validation",
    "재무": "finance_check",
    "비용": "finance_check",
    "손익": "finance_check",
    "수익": "finance_check",
    "상권": "location_check",
    "입지": "location_check",
}

_CONSTRAINT_ALIASES = {
    "저예산": "low_budget",
    "낮은 예산": "low_budget",
    "시간 부족": "time_sensitive",
    "빠른 검토": "time_sensitive",
    "전문가 검토": "expert_review_possible",
    "채용": "hiring",
    "직원": "hiring",
    "정책자금": "funding_needed",
    "지원금": "funding_needed",
    "대출": "funding_needed",
    "투자": "funding_needed",
}


def analyze_input(request: OrchestrateRequest) -> StartupInputAnalysis:
    fallback_analysis = _build_fallback_analysis(request)
    if request.context.get("use_llm_input_analysis") is False:
        return _apply_required_field_rules(fallback_analysis)
    return _apply_required_field_rules(_build_llm_analysis(request, fallback_analysis))


def _build_fallback_analysis(request: OrchestrateRequest) -> StartupInputAnalysis:
    message = request.message
    context = request.context
    business_type = _context_str(context, "business_type") or _detect_business_type(
        message
    )
    stage = _context_str(context, "stage") or _detect_stage(message)
    region = _context_str(context, "region") or _detect_region(message)
    budget = _context_int(context, "budget") or _detect_budget(message)
    operation_type = _context_str(context, "operation_type") or _detect_operation_type(
        message, business_type
    )
    goal = _context_str(context, "goal") or _detect_goal(message)
    constraints = _detect_constraints(message, context)
    confidence = {
        "business_type": 1.0 if context.get("business_type") else 0.76,
        "stage": 1.0 if context.get("stage") else 0.68,
        "region": 1.0 if context.get("region") else (0.82 if region else 0.2),
        "budget": 1.0 if context.get("budget") else (0.72 if budget else 0.2),
        "operation_type": 1.0 if context.get("operation_type") else 0.66,
    }
    missing_fields = [
        field_name
        for field_name, value in {
            "business_type": business_type if business_type != "general" else None,
            "region": region,
            "budget": budget,
            "operation_type": operation_type,
        }.items()
        if value in {None, ""}
    ]
    return StartupInputAnalysis(
        business_type=business_type,
        stage=stage,
        region=region,
        budget=budget,
        operation_type=operation_type,
        goal=goal,
        constraints=constraints,
        confidence=confidence,
        missing_fields=missing_fields,
        source="context" if context else "fallback",
        notes=["규칙 기반 fallback으로 입력을 구조화했습니다."],
    )


def _build_llm_analysis(
    request: OrchestrateRequest, fallback_analysis: StartupInputAnalysis
) -> StartupInputAnalysis:
    system_prompt = (
        "너는 창업지원 AI의 입력 분석기다. 사용자 문장에서 업종, 창업 단계, 지역, 예산, "
        "운영 방식, 목표, 제약을 JSON으로만 추출한다. 확실하지 않은 값은 null로 둔다. "
        "창업 업종/종목과 지역은 필수 입력이다. 문장에 창업 업종/종목이 없으면 missing_fields에 business_type을 넣고, "
        "지역이 없으면 missing_fields에 region을 넣는다. "
        "business_type은 cafe, ecommerce, saas, academy, beauty, restaurant, fitness, general 중 하나를 쓴다. "
        "stage는 idea, pre_open, operation, growth 중 하나를 쓴다. "
        "operation_type은 takeout, offline_store, online 중 하나를 쓴다. "
        "goal은 validation, finance_check, location_check 중 하나를 쓴다."
    )
    user_prompt = (
        f"사용자 입력:\n{request.message}\n\n"
        f"기존 context:\n{json.dumps(request.context, ensure_ascii=False)}\n\n"
        "반드시 다음 JSON 키만 사용한다: business_type, stage, region, budget, "
        "operation_type, goal, constraints, confidence, missing_fields, notes."
    )
    provider_override = _resolve_provider_override(request.context)
    try:
        result = llm_client.complete(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            provider=provider_override,
        )
        data = _extract_json_object(result.content)
        return _merge_llm_data(data, fallback_analysis)
    except (LLMClientError, ValueError, TypeError, json.JSONDecodeError) as exc:
        fallback_analysis.source = "llm_fallback"
        fallback_analysis.notes.append(f"LLM 입력 분석 실패로 fallback 사용: {exc}")
        return fallback_analysis


def _resolve_provider_override(context: dict) -> str | None:
    raw = context.get("llm_provider")
    if isinstance(raw, str) and raw.strip():
        return raw.strip().lower()
    return None


def _merge_llm_data(
    data: dict[str, Any], fallback_analysis: StartupInputAnalysis
) -> StartupInputAnalysis:
    merged = fallback_analysis.model_dump()
    for key in [
        "business_type",
        "stage",
        "region",
        "budget",
        "operation_type",
        "goal",
    ]:
        value = data.get(key)
        if value is not None and value != "" and value != []:
            merged[key] = value
    confidence = data.get("confidence")
    if isinstance(confidence, dict):
        merged["confidence"] = {
            str(key): float(value)
            for key, value in confidence.items()
            if isinstance(value, (int, float))
        }
    missing_fields = _normalize_string_list(data.get("missing_fields"))
    if missing_fields:
        merged["missing_fields"] = missing_fields
    notes = _normalize_string_list(data.get("notes"))
    if notes:
        merged["notes"] = notes
    merged["business_type"] = _normalize_code(
        merged.get("business_type"), _BUSINESS_ALIASES, fallback_analysis.business_type
    )
    merged["stage"] = _normalize_code(
        merged.get("stage"), _STAGE_ALIASES, fallback_analysis.stage
    )
    merged["operation_type"] = _normalize_optional_code(
        merged.get("operation_type"), _OPERATION_TYPE_ALIASES
    )
    merged["goal"] = _normalize_optional_code(merged.get("goal"), _GOAL_ALIASES)
    merged["constraints"] = _normalize_constraints(merged.get("constraints"))
    merged["source"] = "llm"
    return StartupInputAnalysis(**merged)


def _apply_required_field_rules(
    analysis: StartupInputAnalysis,
) -> StartupInputAnalysis:
    missing_fields = list(analysis.missing_fields)
    if analysis.business_type in {"", "general"}:
        missing_fields.append("business_type")
    if not analysis.region:
        missing_fields.append("region")
    analysis.missing_fields = sorted(set(missing_fields))
    return analysis


def _normalize_string_list(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str) and item.strip()]


def _normalize_code(value: object, aliases: dict[str, str], fallback: str) -> str:
    if not isinstance(value, str):
        return fallback
    normalized = value.strip()
    if not normalized:
        return fallback
    return aliases.get(normalized.lower(), aliases.get(normalized, normalized))


def _normalize_optional_code(value: object, aliases: dict[str, str]) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    if not normalized:
        return None
    return aliases.get(normalized.lower(), aliases.get(normalized, normalized))


def _normalize_constraints(value: object) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []

    constraints = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            continue
        normalized = item.strip()
        constraints.append(
            _CONSTRAINT_ALIASES.get(
                normalized.lower(), _CONSTRAINT_ALIASES.get(normalized, normalized)
            )
        )
    return sorted(set(constraints))


def _extract_json_object(content: str) -> dict[str, Any]:
    start = content.find("{")
    end = content.rfind("}")
    if start < 0 or end < start:
        raise ValueError("LLM response does not contain a JSON object")
    data = json.loads(content[start : end + 1])
    if not isinstance(data, dict):
        raise TypeError("LLM JSON response must be an object")
    return data


def _detect_business_type(message: str) -> str:
    lowered = message.lower()
    for business_type, keywords in _BUSINESS_KEYWORDS.items():
        if any(keyword.lower() in lowered for keyword in keywords):
            return business_type
    return "general"


def _detect_stage(message: str) -> str:
    if _contains(message, ["오픈준비", "오픈 준비", "임대", "점포", "인테리어"]):
        return "pre_open"
    if _contains(message, ["운영", "매출", "재방문", "직원"]):
        return "operation"
    if _contains(message, ["확장", "2호점", "스케일"]):
        return "growth"
    return "idea"


def _detect_region(message: str) -> str | None:
    match = re.search(
        r"((?:서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주)"
        r"(?:특별시|광역시|특별자치시|특별자치도|도)?\s*[가-힣]{1,12}(?:구|군|시))",
        message,
    )
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip()
    return None


def _detect_budget(message: str) -> int | None:
    eok_match = re.search(r"(\d+(?:\.\d+)?)\s*억", message)
    if eok_match:
        return int(float(eok_match.group(1)) * 100_000_000)
    manwon_match = re.search(r"(\d+(?:,\d{3})*|\d+)\s*만\s*원?", message)
    if manwon_match:
        return int(manwon_match.group(1).replace(",", "")) * 10_000
    won_match = re.search(r"(\d{5,}(?:,\d{3})*)\s*원", message)
    if won_match:
        return int(won_match.group(1).replace(",", ""))
    return None


def _detect_operation_type(message: str, business_type: str) -> str | None:
    if _contains(message, ["테이크아웃", "포장"]):
        return "takeout"
    if _contains(message, ["매장", "오프라인", "점포"]):
        return "offline_store"
    if _contains(message, ["온라인", "쇼핑몰", "스마트스토어"]):
        return "online"
    if business_type in {"cafe", "restaurant", "beauty", "fitness", "academy"}:
        return "offline_store"
    return None


def _detect_goal(message: str) -> str | None:
    if _contains(message, ["검증", "먼저", "확인"]):
        return "validation"
    if _contains(message, ["비용", "손익", "수익"]):
        return "finance_check"
    if _contains(message, ["상권", "입지"]):
        return "location_check"
    return None


def _detect_constraints(message: str, context: dict[str, Any]) -> list[str]:
    constraints = list(context.get("constraints", []))
    if _contains(message, ["저예산", "예산이 적", "돈이 많지"]):
        constraints.append("low_budget")
    if _contains(message, ["빠르게", "급하게", "이번 달"]):
        constraints.append("time_sensitive")
    if _contains(message, ["전문가", "법무", "세무", "인허가"]):
        constraints.append("expert_review_possible")
    if _contains(message, ["직원", "채용", "알바", "노무"]):
        constraints.append("hiring")
    if _contains(message, ["정책자금", "지원금", "투자", "대출"]):
        constraints.append("funding_needed")
    return sorted(set(constraints))


def _context_str(context: dict[str, Any], key: str) -> str | None:
    value = context.get(key)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _context_int(context: dict[str, Any], key: str) -> int | None:
    value = context.get(key)
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdecimal():
        return int(value)
    return None


def _contains(message: str, keywords: list[str]) -> bool:
    lowered = message.lower()
    return any(keyword.lower() in lowered for keyword in keywords)
