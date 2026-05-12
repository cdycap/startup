from dataclasses import dataclass

from app.tools.public_data_client import PublicDataClient, PublicDataClientError


NTS_BUSINESS_REGISTRATION_URL = (
    "https://www.nts.go.kr/nts/cm/cntnts/cntntsView.do?cntntsId=7777&mi=2444"
)
NTS_BUSINESS_STATUS_API_URL = "https://www.data.go.kr/data/15081808/openapi.do"
HOMETAX_URL = "https://www.hometax.go.kr/"
KOSTAT_KSIC_URL = "https://kssc.mods.go.kr:8443/ksscNew_web/link.do?gubun=001"
STARTBIZ_URL = "https://www.startbiz.go.kr/index.do"
STARTBIZ_CAUTION_URL = "https://www.startbiz.go.kr/contents/intr/startBizAtpn.do"


@dataclass(frozen=True)
class BusinessRegistrationEvidenceSource:
    id: str
    source_name: str
    source_url: str
    note: str


@dataclass(frozen=True)
class BusinessRegistrationProfile:
    entity_hint: str
    needs_expert_review: bool
    registration_items: tuple[str, ...]
    entity_risks: tuple[str, ...]
    evidence_sources: tuple[BusinessRegistrationEvidenceSource, ...]


@dataclass(frozen=True)
class BusinessRegistrationStatusCheck:
    business_number: str
    checked: bool
    is_registered: bool | None
    status_name: str | None
    tax_type: str | None
    detail: str
    raw: dict[str, object] | None = None

    @property
    def needs_follow_up(self) -> bool:
        return not self.checked or self.is_registered is False


def get_business_registration_profile(
    business_type: str,
    founder_count: int,
    has_investors: bool,
    needs_limited_liability: bool,
    business_code_candidate: str | None = None,
) -> BusinessRegistrationProfile:
    entity_hint = "법인 설립 검토"
    if founder_count == 1 and not has_investors and not needs_limited_liability:
        entity_hint = "개인사업자 우선 검토"

    needs_expert_review = founder_count > 1 or has_investors or needs_limited_liability
    registration_items = (
        "상호",
        "사업장 주소",
        "사업 개시 예정일",
        "임대차계약서 또는 사용 권한 자료",
        _business_code_item(business_type, business_code_candidate),
    )
    entity_risks = (
        "사업자 형태 선택이 세무, 책임 범위, 투자 구조에 영향을 줄 수 있음",
        "업종코드가 실제 매출 구조와 맞지 않으면 세무 신고와 인허가 검토가 흔들릴 수 있음",
        "동업, 투자, 책임 제한 필요가 있으면 정관·주주계약과 법인등기 검토가 필요함",
    )
    return BusinessRegistrationProfile(
        entity_hint=entity_hint,
        needs_expert_review=needs_expert_review,
        registration_items=registration_items,
        entity_risks=entity_risks,
        evidence_sources=(
            BusinessRegistrationEvidenceSource(
                id="ev_business_registration",
                source_name="국세청 사업자등록 신청 안내",
                source_url=NTS_BUSINESS_REGISTRATION_URL,
                note="사업자등록 신청 기준, 제출서류, 세무서 또는 홈택스 신청 경로 확인 필요",
            ),
            BusinessRegistrationEvidenceSource(
                id="ev_business_code",
                source_name="통계청 한국표준산업분류 조회",
                source_url=KOSTAT_KSIC_URL,
                note="업종코드는 실제 사업 내용과 매출 구조 기준으로 표준산업분류와 세무 기준을 함께 확인 필요",
            ),
            BusinessRegistrationEvidenceSource(
                id="ev_hometax",
                source_name="국세청 홈택스",
                source_url=HOMETAX_URL,
                note="사업자등록 신청, 정정, 증명 발급 등 실제 민원 처리 경로 확인 필요",
            ),
        ),
    )


def lookup_business_registration_status(
    business_registration_number: str,
    *,
    client: PublicDataClient | None = None,
) -> BusinessRegistrationStatusCheck:
    normalized_number = _normalize_business_number(business_registration_number)
    if len(normalized_number) != 10:
        return BusinessRegistrationStatusCheck(
            business_number=normalized_number,
            checked=False,
            is_registered=None,
            status_name=None,
            tax_type=None,
            detail="사업자등록번호는 10자리 숫자로 입력해야 국세청 상태조회가 가능합니다.",
        )

    public_data_client = client or PublicDataClient()
    try:
        result = public_data_client.get_business_status([normalized_number])
    except PublicDataClientError as exc:
        return BusinessRegistrationStatusCheck(
            business_number=normalized_number,
            checked=False,
            is_registered=None,
            status_name=None,
            tax_type=None,
            detail=f"국세청 사업자등록 상태조회에 실패했습니다: {exc}",
        )

    business = result.businesses[0] if result.businesses else {}
    status_name = _optional_str(business.get("b_stt"))
    tax_type = _optional_str(business.get("tax_type"))
    is_registered = _is_registered_business(tax_type, status_name)
    return BusinessRegistrationStatusCheck(
        business_number=normalized_number,
        checked=True,
        is_registered=is_registered,
        status_name=status_name,
        tax_type=tax_type,
        detail=_business_status_detail(is_registered, status_name, tax_type),
        raw=business,
    )


def business_status_evidence_source() -> BusinessRegistrationEvidenceSource:
    return BusinessRegistrationEvidenceSource(
        id="ev_business_status_api",
        source_name="공공데이터포털 국세청 사업자등록정보 상태조회 API",
        source_url=NTS_BUSINESS_STATUS_API_URL,
        note="사업자등록번호 상태조회는 공공데이터포털 국세청 API 응답 기준으로 확인",
    )


def corporation_evidence_source() -> BusinessRegistrationEvidenceSource:
    return BusinessRegistrationEvidenceSource(
        id="ev_corporation_setup",
        source_name="온라인 법인설립시스템",
        source_url=STARTBIZ_URL,
        note="법인설립 절차, 회사 유형, 설립 정보, 등기 전 확인사항 확인 필요",
    )


def corporation_caution_evidence_source() -> BusinessRegistrationEvidenceSource:
    return BusinessRegistrationEvidenceSource(
        id="ev_corporation_caution",
        source_name="온라인 법인설립시스템 설립 유의사항",
        source_url=STARTBIZ_CAUTION_URL,
        note="상호, 목적, 자본금, 임원, 등기 보정 사유 등 법인설립 전 확인 필요",
    )


def _business_code_item(business_type: str, business_code_candidate: str | None) -> str:
    if business_code_candidate:
        return f"업종코드 후보 {business_code_candidate}의 실제 사업 내용 적합성"
    return f"{business_type} 업종코드 후보"


def _normalize_business_number(value: str) -> str:
    return "".join(character for character in str(value) if character.isdigit())


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    return str(value)


def _is_registered_business(
    tax_type: str | None, status_name: str | None
) -> bool | None:
    status_text = " ".join(value for value in (tax_type, status_name) if value)
    if not status_text:
        return None
    if "등록되지 않은" in status_text:
        return False
    return True


def _business_status_detail(
    is_registered: bool | None,
    status_name: str | None,
    tax_type: str | None,
) -> str:
    if is_registered is False:
        return "국세청 상태조회 결과 등록되지 않은 사업자등록번호로 응답되었습니다."
    if is_registered is True:
        details = []
        if status_name:
            details.append(f"영업상태: {status_name}")
        if tax_type:
            details.append(f"과세유형: {tax_type}")
        return "국세청 상태조회 결과 " + ", ".join(details) + "입니다."
    return "국세청 상태조회 응답에서 등록 여부를 명확히 판단하지 못했습니다."
