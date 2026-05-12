from dataclasses import dataclass

from app.tools.public_data_client import PublicDataClient, PublicDataClientError


GOV24_MAIN_URL = "https://www.gov.kr/portal/main"
GOV24_ORG_INFO_URL = "https://www.gov.kr/portal/orgInfo"
GOV24_FOOD_BUSINESS_REPORT_URL = (
    "https://www.gov.kr/mw/AA020InfoCappView.do?"
    "CappBizCD=14600000021&HighCtgCD=A09006&tp_seq=02"
)
GOV24_ACADEMY_REGISTRATION_URL = (
    "https://www.gov.kr/mw/AA020InfoCappView.do?CappBizCD=13404000081&HighCtgCD=A04002"
)
GOV24_ECOMMERCE_REPORT_URL = (
    "https://www.gov.kr/mw/AA020InfoCappView.do?CappBizCD=11300000006&HighCtg="
)
LOCALDATA_ECOMMERCE_API_URL = "https://www.data.go.kr/data/15154963/openapi.do"
LOCALDATA_REST_CAFES_API_URL = "https://www.data.go.kr/data/15154921/openapi.do"
LOCALDATA_BEAUTY_SALONS_API_URL = "https://www.data.go.kr/data/15154918/openapi.do"
LAW_FOOD_SANITATION_FACILITY_URL = (
    "https://www.law.go.kr/LSW/lumLsLinkPop.do?chrClsCd=010202&lspttninfSeq=115900"
)
LAW_PUBLIC_HEALTH_BUSINESS_URL = "https://www.law.go.kr/법령/공중위생관리법"
PRIVACY_PORTAL_URL = "https://www.privacy.go.kr/front/main/main.do"


@dataclass(frozen=True)
class PermitEvidenceSource:
    id: str
    source_name: str
    source_url: str
    note: str


@dataclass(frozen=True)
class PermitProfile:
    category: str
    check_items: tuple[str, ...]
    primary_risks: tuple[str, ...]
    evidence_sources: tuple[PermitEvidenceSource, ...]


@dataclass(frozen=True)
class LocalPermitLookup:
    service: str
    query: str
    checked: bool
    total_count: int | None
    matched_name: str | None
    status_name: str | None
    detail: str
    raw_item: dict[str, object] | None = None

    @property
    def status_category(self) -> str:
        return _local_permit_status_category(
            self.checked,
            self.total_count,
            self.status_name,
        )

    @property
    def needs_follow_up(self) -> bool:
        return self.status_category != "active"


def get_permit_profile(business_type: str) -> PermitProfile:
    normalized = business_type.lower()
    if _matches(normalized, business_type, ["cafe", "카페", "음식점", "식당"]):
        return PermitProfile(
            category="food_service",
            check_items=(
                "휴게음식점 또는 일반음식점 해당 여부",
                "영업신고",
                "위생교육",
                "시설 기준",
                "원산지 표시",
            ),
            primary_risks=(
                "업태 구분 오류",
                "위생교육 또는 시설 기준 누락",
                "관할 지자체 신고 전 영업 개시",
            ),
            evidence_sources=(
                PermitEvidenceSource(
                    id="ev_permit_authority",
                    source_name="정부24 식품관련영업신고 민원 안내",
                    source_url=GOV24_FOOD_BUSINESS_REPORT_URL,
                    note="식품관련 영업신고 신청방법, 처리기관, 구비서류 확인 필요",
                ),
                PermitEvidenceSource(
                    id="ev_local_authority",
                    source_name="국가법령정보센터 식품위생법 시행규칙 제36조",
                    source_url=LAW_FOOD_SANITATION_FACILITY_URL,
                    note="업종별 시설기준은 식품위생법 시행규칙과 관할 지자체 기준 확인 필요",
                ),
            ),
        )
    if _matches(normalized, business_type, ["academy", "학원", "교육", "교습"]):
        return PermitProfile(
            category="academy",
            check_items=(
                "학원 또는 교습소 등록 구분",
                "관할 교육지원청 등록",
                "강사 요건",
                "시설 기준",
                "환불규정",
            ),
            primary_risks=(
                "교육지원청 등록 요건 미충족",
                "시설 기준 또는 강사 요건 누락",
                "환불규정 고지 부족",
            ),
            evidence_sources=(
                PermitEvidenceSource(
                    id="ev_permit_authority",
                    source_name="정부24 학원설립 운영등록 민원 안내",
                    source_url=GOV24_ACADEMY_REGISTRATION_URL,
                    note="학원 설립·운영 등록 신청방법, 접수/처리기관, 구비서류 확인 필요",
                ),
                PermitEvidenceSource(
                    id="ev_local_authority",
                    source_name="정부24 기관정보",
                    source_url=GOV24_ORG_INFO_URL,
                    note="학원 시설·강사 요건은 관할 교육지원청 기준 확인 필요",
                ),
            ),
        )
    if _matches(normalized, business_type, ["beauty", "뷰티", "미용", "네일"]):
        return PermitProfile(
            category="beauty",
            check_items=(
                "면허 또는 자격 요건",
                "공중위생영업 신고",
                "위생 기준",
                "의료행위 해당 가능성",
                "회원권 환불정책",
            ),
            primary_risks=(
                "면허·신고 누락",
                "위생 기준 미준수",
                "의료행위와의 경계 불명확",
            ),
            evidence_sources=(
                PermitEvidenceSource(
                    id="ev_permit_authority",
                    source_name="국가법령정보센터 공중위생관리법",
                    source_url=LAW_PUBLIC_HEALTH_BUSINESS_URL,
                    note="미용업 등 공중위생영업 신고와 영업 범위 확인 필요",
                ),
                PermitEvidenceSource(
                    id="ev_local_authority",
                    source_name="정부24 기관정보",
                    source_url=GOV24_ORG_INFO_URL,
                    note="공중위생영업 신고는 관할 시·군·구 처리 가능 여부 확인 필요",
                ),
            ),
        )
    if _matches(normalized, business_type, ["ecommerce", "쇼핑몰", "커머스", "스토어"]):
        return PermitProfile(
            category="ecommerce",
            check_items=(
                "사업자등록",
                "통신판매업 신고",
                "전자상거래 고지",
                "반품·환불 정책",
                "개인정보 처리방침",
            ),
            primary_risks=(
                "통신판매업 신고 누락",
                "청약철회·환불 고지 부족",
                "개인정보 처리 고지 누락",
            ),
            evidence_sources=(
                PermitEvidenceSource(
                    id="ev_permit_authority",
                    source_name="정부24 통신판매업신고 민원 안내",
                    source_url=GOV24_ECOMMERCE_REPORT_URL,
                    note="통신판매업 신고 신청방법, 처리기관, 구비서류 확인 필요",
                ),
                PermitEvidenceSource(
                    id="ev_local_authority",
                    source_name="개인정보 포털",
                    source_url=PRIVACY_PORTAL_URL,
                    note="온라인 판매 개인정보 처리방침, 동의, 위탁 여부 확인 필요",
                ),
            ),
        )
    if _matches(normalized, business_type, ["saas", "앱", "소프트웨어"]):
        return PermitProfile(
            category="saas",
            check_items=(
                "이용약관",
                "개인정보 처리방침",
                "결제·구독 정책",
                "개인정보 처리위탁",
                "데이터 보관·파기 기준",
            ),
            primary_risks=(
                "개인정보 동의와 처리방침 불일치",
                "구독 해지·환불 기준 불명확",
                "처리위탁 또는 국외이전 고지 누락",
            ),
            evidence_sources=(
                PermitEvidenceSource(
                    id="ev_permit_authority",
                    source_name="개인정보보호위원회",
                    source_url="https://www.pipc.go.kr/",
                    note="개인정보 처리방침, 동의, 처리위탁, 국외이전 기준 확인 필요",
                ),
                PermitEvidenceSource(
                    id="ev_local_authority",
                    source_name="개인정보 포털",
                    source_url=PRIVACY_PORTAL_URL,
                    note="개인정보 열람·정정·삭제 등 정보주체 권리와 처리방침 작성 기준 확인 필요",
                ),
            ),
        )
    return PermitProfile(
        category="general",
        check_items=(
            "사업자등록",
            "업종별 신고·허가 여부",
            "관할기관 확인",
            "소비자 고지 의무",
            "개인정보 처리 여부",
        ),
        primary_risks=(
            "업종 분류 불명확",
            "관할기관 확인 누락",
            "필수 신고·허가 누락",
        ),
        evidence_sources=(
            PermitEvidenceSource(
                id="ev_permit_authority",
                source_name="정부24 민원서비스",
                source_url=GOV24_MAIN_URL,
                note="업종별 신고·허가 민원은 정부24와 관할기관에서 재확인 필요",
            ),
            PermitEvidenceSource(
                id="ev_local_authority",
                source_name="정부24 기관정보",
                source_url=GOV24_ORG_INFO_URL,
                note="관할기관별 처리 가능 여부와 지역 기준 확인 필요",
            ),
        ),
    )


def expert_review_source() -> PermitEvidenceSource:
    return PermitEvidenceSource(
        id="ev_expert_review",
        source_name="정부24 기관정보",
        source_url=GOV24_ORG_INFO_URL,
        note="고위험 항목은 관할기관, 변호사, 세무사, 행정사 등 전문가 확인 필요",
    )


def localdata_ecommerce_source() -> PermitEvidenceSource:
    return localdata_permit_source("ecommerce_businesses")


def localdata_permit_source(service_path: str) -> PermitEvidenceSource:
    labels = _localdata_service_labels(service_path)
    return PermitEvidenceSource(
        id=labels["evidence_id"],
        source_name=f"공공데이터포털 {labels['source_name']}",
        source_url=labels["source_url"],
        note=f"{labels['label']} 인허가 현황은 행정안전부 localdata {labels['label']} 조회서비스 응답 기준으로 확인",
    )


def lookup_ecommerce_permit(
    business_name: str,
    *,
    client: PublicDataClient | None = None,
) -> LocalPermitLookup:
    return lookup_local_permit(
        "ecommerce_businesses",
        business_name,
        client=client,
    )


def lookup_local_permit(
    service_path: str,
    business_name: str,
    *,
    client: PublicDataClient | None = None,
) -> LocalPermitLookup:
    labels = _localdata_service_labels(service_path)
    query = str(business_name).strip()
    if not query:
        return LocalPermitLookup(
            service=service_path,
            query=query,
            checked=False,
            total_count=None,
            matched_name=None,
            status_name=None,
            detail=f"{labels['label']} 조회를 위해 사업장명 또는 상호가 필요합니다.",
        )

    public_data_client = client or PublicDataClient()
    try:
        result = public_data_client.get_localdata_info(
            service_path,
            page_no=1,
            num_of_rows=1,
            conditions={"cond[BPLC_NM::LIKE]": query},
        )
    except PublicDataClientError as exc:
        return LocalPermitLookup(
            service=service_path,
            query=query,
            checked=False,
            total_count=None,
            matched_name=None,
            status_name=None,
            detail=f"{labels['label']} 조회서비스 호출에 실패했습니다: {exc}",
        )

    item = result.items[0] if result.items else {}
    matched_name = _optional_str(item.get("BPLC_NM"))
    status_name = _optional_str(
        item.get("SALS_STTS_NM") or item.get("DTL_SALS_STTS_NM")
    )
    status_category = _local_permit_status_category(
        True,
        result.total_count,
        status_name,
    )
    return LocalPermitLookup(
        service=service_path,
        query=query,
        checked=True,
        total_count=result.total_count,
        matched_name=matched_name,
        status_name=status_name,
        detail=_local_permit_detail(
            labels["label"],
            result.total_count,
            matched_name,
            status_name,
            status_category,
        ),
        raw_item=item,
    )


def _matches(normalized: str, original: str, keywords: list[str]) -> bool:
    return any(keyword in normalized or keyword in original for keyword in keywords)


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    return str(value)


def _local_permit_detail(
    label: str,
    total_count: int | None,
    matched_name: str | None,
    status_name: str | None,
    status_category: str,
) -> str:
    if not total_count:
        return f"{label} 조회서비스에서 일치하는 인허가 정보를 찾지 못했습니다."
    details = [f"{label} 조회서비스에서 {total_count}건이 조회되었습니다."]
    if matched_name:
        details.append(f"대표 조회 사업장명: {matched_name}")
    if status_name:
        details.append(f"영업상태: {status_name}")
    if status_category == "inactive":
        details.append(
            "정상영업 상태가 아니므로 영업 개시 전 재신고 또는 신규 신고 필요 여부를 관할 지자체에서 확인해야 합니다."
        )
    elif status_category == "unknown":
        details.append(
            "영업상태를 정상영업으로 확정할 수 없어 관할 지자체 재확인이 필요합니다."
        )
    return " ".join(details)


def _local_permit_status_category(
    checked: bool,
    total_count: int | None,
    status_name: str | None,
) -> str:
    if not checked:
        return "unchecked"
    if not total_count:
        return "not_found"
    if not status_name:
        return "unknown"

    normalized = status_name.replace(" ", "")
    inactive_keywords = ("폐업", "휴업", "취소", "말소", "정지", "중지", "종료", "폐쇄")
    active_keywords = ("정상", "영업중", "운영중", "영업")
    if any(keyword in normalized for keyword in inactive_keywords):
        return "inactive"
    if any(keyword in normalized for keyword in active_keywords):
        return "active"
    return "unknown"


def _localdata_service_labels(service_path: str) -> dict[str, str]:
    labels = {
        "ecommerce_businesses": {
            "label": "통신판매업",
            "evidence_id": "ev_localdata_ecommerce",
            "source_name": "행정안전부 통신판매업 조회서비스",
            "source_url": LOCALDATA_ECOMMERCE_API_URL,
        },
        "rest_cafes": {
            "label": "휴게음식점",
            "evidence_id": "ev_localdata_rest_cafes",
            "source_name": "행정안전부 휴게음식점 조회서비스",
            "source_url": LOCALDATA_REST_CAFES_API_URL,
        },
        "beauty_salons": {
            "label": "미용업",
            "evidence_id": "ev_localdata_beauty_salons",
            "source_name": "행정안전부 미용업 조회서비스",
            "source_url": LOCALDATA_BEAUTY_SALONS_API_URL,
        },
    }
    if service_path not in labels:
        raise ValueError(f"Unsupported localdata service path: {service_path}")
    return labels[service_path]
