from dataclasses import dataclass

from app.tools.legal_compliance.law_reference_tool import lookup_law_reference


LAW_COMMERCIAL_ACT_URL = "https://www.law.go.kr/법령/상법"
LAW_VENTURE_INVESTMENT_URL = "https://www.law.go.kr/법령/벤처투자촉진에관한법률"
STARTBIZ_URL = "https://www.startbiz.go.kr/index.do"
STARTBIZ_CAUTION_URL = "https://www.startbiz.go.kr/contents/intr/startBizAtpn.do"
STARTBIZ_MANUAL_URL = "https://www.startbiz.go.kr/html/startBizManualPop.html"


@dataclass(frozen=True)
class ArticlesShareholderEvidenceSource:
    id: str
    source_name: str
    source_url: str
    note: str


@dataclass(frozen=True)
class ArticlesShareholderProfile:
    required_checks: tuple[str, ...]
    risk_notes: tuple[str, ...]
    evidence_sources: tuple[ArticlesShareholderEvidenceSource, ...]
    needs_expert_review: bool


def get_articles_shareholder_profile(
    equity_split: object,
    has_investors: bool,
    vesting_needed: bool,
    decision_rule_exists: bool,
    founder_exit_clause_exists: bool,
    stock_option_plan: bool,
    verify_law_references: bool = False,
) -> ArticlesShareholderProfile:
    checks = [
        "창업자별 역할과 지분율",
        "대표 권한과 주요 의사결정 기준",
        "주식 양도 제한과 우선매수권",
        "퇴사·해임·장기 부재 시 지분 처리",
    ]
    risk_notes = [
        "정관과 주주간계약이 없으면 지분, 의결권, 퇴사 상황에서 분쟁이 생길 수 있음",
    ]
    sources = [
        ArticlesShareholderEvidenceSource(
            id="ev_commercial_act",
            source_name="국가법령정보센터 상법",
            source_url=LAW_COMMERCIAL_ACT_URL,
            note="주식회사 정관, 주식, 주주총회, 이사회 관련 기준 확인 필요",
        ),
        ArticlesShareholderEvidenceSource(
            id="ev_startbiz",
            source_name="온라인 법인설립시스템",
            source_url=STARTBIZ_URL,
            note="법인 유형, 설립 정보, 정관과 설립 절차 확인 필요",
        ),
        ArticlesShareholderEvidenceSource(
            id="ev_startbiz_caution",
            source_name="온라인 법인설립시스템 설립 유의사항",
            source_url=STARTBIZ_CAUTION_URL,
            note="상호, 목적, 자본금, 임원, 정관 인증 예외 등 설립 전 확인사항 점검 필요",
        ),
    ]

    high_risk = False
    if not equity_split:
        high_risk = True
        risk_notes.append("지분율이 정리되지 않으면 의결권과 경제적 권리 기준이 흔들림")
    if not decision_rule_exists:
        high_risk = True
        risk_notes.append("주요 의사결정 기준이 없으면 교착 상태가 생길 수 있음")
    if not founder_exit_clause_exists or vesting_needed:
        high_risk = True
        risk_notes.append("퇴사·베스팅 조항이 없으면 이탈 창업자 지분 분쟁 가능성이 큼")
    if has_investors:
        high_risk = True
        checks.extend(["투자자 동의권", "희석 방지", "동반매도·우선매수권"])
        sources.append(
            ArticlesShareholderEvidenceSource(
                id="ev_venture_investment",
                source_name="국가법령정보센터 벤처투자 촉진에 관한 법률",
                source_url=LAW_VENTURE_INVESTMENT_URL,
                note="투자 조건, 벤처투자 구조, 이해관계자 권리 확인 필요",
            )
        )
    if stock_option_plan:
        high_risk = True
        checks.append("스톡옵션 부여 대상, 행사 조건, 주주총회 결의 필요성")
        sources.append(
            ArticlesShareholderEvidenceSource(
                id="ev_startbiz_manual",
                source_name="온라인 법인설립시스템 매뉴얼",
                source_url=STARTBIZ_MANUAL_URL,
                note="정관, 주식발행사항, 주주총회·이사회 문서 작성 흐름 확인 필요",
            )
        )

    if verify_law_references:
        sources.extend(_law_reference_sources(has_investors))

    return ArticlesShareholderProfile(
        required_checks=tuple(dict.fromkeys(checks)),
        risk_notes=tuple(risk_notes),
        evidence_sources=tuple(sources),
        needs_expert_review=high_risk,
    )


def expert_review_source() -> ArticlesShareholderEvidenceSource:
    return ArticlesShareholderEvidenceSource(
        id="ev_shareholder_expert_review",
        source_name="온라인 법인설립시스템 설립 유의사항",
        source_url=STARTBIZ_CAUTION_URL,
        note="정관, 주주간계약, 투자자 권리 조항은 법무 전문가 검토 필요",
    )


def _law_reference_sources(
    has_investors: bool,
) -> list[ArticlesShareholderEvidenceSource]:
    queries = ["상법"]
    if has_investors:
        queries.append("벤처투자 촉진에 관한 법률")
    sources: list[ArticlesShareholderEvidenceSource] = []
    for query in queries:
        reference = lookup_law_reference(query)
        sources.append(
            ArticlesShareholderEvidenceSource(
                id=f"ev_law_reference_{len(sources) + 1}",
                source_name=f"국가법령정보 OPEN API {query}",
                source_url=f"https://www.law.go.kr/법령/{query}",
                note=reference.detail,
            )
        )
    return sources
