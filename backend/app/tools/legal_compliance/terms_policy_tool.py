from dataclasses import dataclass

from app.tools.legal_compliance.law_reference_tool import lookup_law_reference


FTC_STANDARD_TERMS_URL = "https://www.ftc.go.kr/www/index.do?key=3057"
LAW_TERMS_REGULATION_URL = "https://www.law.go.kr/LSW/lsInfoP.do?ancYnChk=0&lsId=000667"
LAW_ECOMMERCE_ACT_URL = "https://www.law.go.kr/LSW/lsInfoP.do?ancYnChk=0&lsId=009318"
LAW_ECOMMERCE_RULE_URL = "https://law.go.kr/lsInfoP.do?lsiSeq=256905"
LAW_CONSUMER_DISPUTE_URL = (
    "https://law.go.kr/LSW/admRulLsInfoP.do?admRulId=36810&efYd=0"
)


@dataclass(frozen=True)
class TermsPolicyEvidenceSource:
    id: str
    source_name: str
    source_url: str
    note: str


@dataclass(frozen=True)
class TermsPolicyProfile:
    policy_items: tuple[str, ...]
    risk_notes: tuple[str, ...]
    evidence_sources: tuple[TermsPolicyEvidenceSource, ...]
    needs_expert_review: bool


def get_terms_policy_profile(
    service_type: str,
    refund_policy: object,
    subscription_enabled: bool,
    delivery_required: bool,
    marketplace_enabled: bool,
    digital_content: bool,
    verify_law_references: bool = False,
) -> TermsPolicyProfile:
    policy_items = [
        "이용약관",
        "환불정책",
        "개인정보 처리방침",
        "고객 문의와 분쟁 처리 절차",
    ]
    risk_notes = [
        "약관과 실제 결제·환불·배송 운영 방식이 다르면 소비자 분쟁 리스크가 생김",
    ]
    sources = [
        TermsPolicyEvidenceSource(
            id="ev_terms_regulation",
            source_name="국가법령정보센터 약관의 규제에 관한 법률",
            source_url=LAW_TERMS_REGULATION_URL,
            note="불공정 약관, 설명 의무, 고객에게 불리한 조항 여부 확인 필요",
        ),
        TermsPolicyEvidenceSource(
            id="ev_standard_terms",
            source_name="공정거래위원회 표준약관",
            source_url=FTC_STANDARD_TERMS_URL,
            note="업종별 표준약관과 표준계약서 목록 확인 필요",
        ),
    ]
    high_risk = False

    if not refund_policy:
        high_risk = True
        risk_notes.append("환불정책이 없으면 청약철회, 환급, 위약금 기준이 불명확함")
    sources.append(
        TermsPolicyEvidenceSource(
            id="ev_consumer_dispute",
            source_name="국가법령정보센터 소비자분쟁해결기준",
            source_url=LAW_CONSUMER_DISPUTE_URL,
            note="업종별 환급, 교환, 배상 기준은 최신 고시와 실제 상품 특성 기준 확인 필요",
        )
    )

    if delivery_required or marketplace_enabled or _is_ecommerce(service_type):
        policy_items.extend(["배송·교환 정책", "청약철회 제한 사유 고지"])
        sources.append(
            TermsPolicyEvidenceSource(
                id="ev_ecommerce_act",
                source_name="국가법령정보센터 전자상거래 등에서의 소비자보호에 관한 법률",
                source_url=LAW_ECOMMERCE_ACT_URL,
                note="통신판매, 청약철회, 사업자 신원정보, 주문 확인 절차 확인 필요",
            )
        )
        high_risk = True
        risk_notes.append(
            "온라인 판매는 청약철회, 배송, 사업자 정보 고지 확인이 필요함"
        )

    if subscription_enabled or digital_content:
        policy_items.append("구독 해지·자동결제·유료전환 정책")
        sources.append(
            TermsPolicyEvidenceSource(
                id="ev_ecommerce_rule",
                source_name="국가법령정보센터 전자상거래법 시행규칙",
                source_url=LAW_ECOMMERCE_RULE_URL,
                note="정기결제, 유료전환, 통신판매 고지 세부 방식 확인 필요",
            )
        )
        high_risk = True
        risk_notes.append(
            "구독·디지털 콘텐츠는 해지, 유료전환, 환불 예외 고지가 중요함"
        )

    if verify_law_references:
        sources.extend(_law_reference_sources(service_type))

    return TermsPolicyProfile(
        policy_items=tuple(dict.fromkeys(policy_items)),
        risk_notes=tuple(risk_notes),
        evidence_sources=tuple(sources),
        needs_expert_review=high_risk,
    )


def expert_review_source() -> TermsPolicyEvidenceSource:
    return TermsPolicyEvidenceSource(
        id="ev_terms_expert_review",
        source_name="공정거래위원회 상담 및 신고 안내",
        source_url="https://www.ftc.go.kr/www/index.do?key=3057",
        note="약관 문안, 환불 제한, 정기결제 조건은 공개 전 법률 전문가 검토 필요",
    )


def _law_reference_sources(service_type: str) -> list[TermsPolicyEvidenceSource]:
    queries = ["약관의 규제에 관한 법률"]
    if _is_ecommerce(service_type):
        queries.append("전자상거래 등에서의 소비자보호에 관한 법률")
    sources: list[TermsPolicyEvidenceSource] = []
    for query in queries:
        reference = lookup_law_reference(query)
        sources.append(
            TermsPolicyEvidenceSource(
                id=f"ev_law_reference_{len(sources) + 1}",
                source_name=f"국가법령정보 OPEN API {query}",
                source_url=f"https://www.law.go.kr/법령/{query}",
                note=reference.detail,
            )
        )
    return sources


def _is_ecommerce(service_type: str) -> bool:
    normalized = service_type.lower()
    return any(
        keyword in normalized or keyword in service_type
        for keyword in ["ecommerce", "commerce", "쇼핑몰", "커머스", "온라인 판매"]
    )
