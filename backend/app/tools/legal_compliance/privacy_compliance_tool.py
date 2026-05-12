from dataclasses import dataclass


PIPC_MAIN_URL = "https://www.pipc.go.kr/"
PIPC_GUIDE_LIST_URL = "https://www.pipc.go.kr/np/cop/bbs/selectBoardList.do?bbsId=BS217"
PIPC_PRIVACY_POLICY_GUIDE_URL = (
    "https://www.pipc.go.kr/np/cop/bbs/selectBoardArticle.do?"
    "bbsId=BS217&mCode=G010030020&nttId=11134"
)
PIPC_SMALL_BUSINESS_HANDBOOK_URL = (
    "https://www.pipc.go.kr/np/cop/bbs/selectBoardArticle.do?"
    "bbsId=BS217&mCode=G010030000&nttId=10897"
)
PIPC_CHILDREN_GUIDE_URL = (
    "https://www.pipc.go.kr/np/cop/bbs/selectBoardArticle.do?"
    "bbsId=BS217&mCode=D010030000&nttId=10896"
)
PRIVACY_PORTAL_URL = "https://www.privacy.go.kr/front/main/main.do"
PRIVACY_BREACH_REPORT_URL = "https://www.privacy.go.kr/front/wcp/spl/splRptInfo.do"


@dataclass(frozen=True)
class PrivacyEvidenceSource:
    id: str
    source_name: str
    source_url: str
    note: str


@dataclass(frozen=True)
class PrivacyComplianceProfile:
    required_checks: tuple[str, ...]
    risk_notes: tuple[str, ...]
    evidence_sources: tuple[PrivacyEvidenceSource, ...]


def get_privacy_compliance_profile(
    data_items: list[object],
    uses_processors: bool,
    stores_sensitive: bool,
    serves_children: bool,
    uses_marketing_consent: bool,
) -> PrivacyComplianceProfile:
    checks = [
        "수집 목적별 최소 개인정보 항목",
        "수집·이용 동의 문구와 개인정보 처리방침의 일치",
        "보유기간과 파기 기준",
        "정보주체 권리 행사 절차",
    ]
    risk_notes = [
        "개인정보 고지, 동의, 위탁, 보관기간이 실제 처리 흐름과 다르면 법적 리스크가 생김",
    ]
    sources = [
        PrivacyEvidenceSource(
            id="ev_pipa",
            source_name="개인정보보호위원회",
            source_url=PIPC_MAIN_URL,
            note="개인정보 보호 정책, 안내서, 신고·상담 경로 확인 필요",
        ),
        PrivacyEvidenceSource(
            id="ev_privacy_policy",
            source_name="개인정보 처리방침 작성지침",
            source_url=PIPC_PRIVACY_POLICY_GUIDE_URL,
            note="개인정보 처리방침 작성 항목, 공개 방식, 작성 사례 확인 필요",
        ),
        PrivacyEvidenceSource(
            id="ev_small_business_privacy",
            source_name="소상공인을 위한 개인정보 보호 핸드북",
            source_url=PIPC_SMALL_BUSINESS_HANDBOOK_URL,
            note="고객 개인정보를 처리하는 소상공인 기준의 실무 수칙 확인 필요",
        ),
    ]
    if data_items:
        checks.append("수집 항목별 필수·선택 구분")
    if uses_processors:
        checks.append("처리위탁 업체, 위탁 업무, 재위탁 여부 고지")
        risk_notes.append("처리위탁 계약과 처리방침 고지가 불일치할 수 있음")
        sources.append(
            PrivacyEvidenceSource(
                id="ev_processor",
                source_name="개인정보보호위원회 안내서 게시판",
                source_url=PIPC_GUIDE_LIST_URL,
                note="처리위탁, 안전조치, 분야별 안내서 최신 목록 확인 필요",
            )
        )
    if stores_sensitive:
        checks.append("민감정보 또는 고유식별정보 처리 필요성과 별도 동의")
        risk_notes.append("민감정보 처리는 고위험 영역이므로 전문가 검토 필요")
    if serves_children:
        checks.append("아동·청소년 정보 처리와 법정대리인 동의 절차")
        risk_notes.append("아동·청소년 대상 서비스는 별도 보호 기준 검토 필요")
        sources.append(
            PrivacyEvidenceSource(
                id="ev_children_privacy",
                source_name="아동·청소년 개인정보 보호 안내서",
                source_url=PIPC_CHILDREN_GUIDE_URL,
                note="아동·청소년 정보 처리, 고지, 동의, 권리 보장 기준 확인 필요",
            )
        )
    if uses_marketing_consent:
        checks.append("마케팅 수신 동의와 일반 서비스 이용 동의의 분리")
    sources.append(
        PrivacyEvidenceSource(
            id="ev_privacy_portal",
            source_name="개인정보 포털",
            source_url=PRIVACY_PORTAL_URL,
            note="개인정보자가진단, 정보주체 권리행사, 침해신고 등 실무 서비스 확인 필요",
        )
    )
    sources.append(
        PrivacyEvidenceSource(
            id="ev_breach_report",
            source_name="개인정보 포털 유출신고 안내",
            source_url=PRIVACY_BREACH_REPORT_URL,
            note="개인정보 유출이 발생한 경우 신고 대상, 신고기관, 신고 방법 확인 필요",
        )
    )
    return PrivacyComplianceProfile(
        required_checks=tuple(checks),
        risk_notes=tuple(risk_notes),
        evidence_sources=tuple(sources),
    )
