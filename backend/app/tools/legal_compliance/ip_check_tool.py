from dataclasses import dataclass

from app.tools.kipris_trademark_client import (
    KiprisTrademarkClient,
    KiprisTrademarkClientError,
    TrademarkSearchItem,
)


KIPRIS_URL = "https://www.kipris.or.kr/khome/main.do?cs=ko"
KIPRISPLUS_TRADEMARK_API_URL = (
    "https://plus.kipris.or.kr/eng/data/service/DBII_000000000000012/view.do"
)
LAW_TRADEMARK_URL = "https://www.law.go.kr/법령/상표법"
LAW_PATENT_URL = "https://www.law.go.kr/법령/특허법"
LAW_COPYRIGHT_URL = "https://www.law.go.kr/법령/저작권법"
LAW_TRADE_SECRET_URL = "https://www.law.go.kr/lsInfoP.do?lsId=000308"
COPYRIGHT_OR_KR_URL = "https://www.copyright.or.kr/"


@dataclass(frozen=True)
class IPEvidenceSource:
    id: str
    source_name: str
    source_url: str
    note: str


@dataclass(frozen=True)
class IPCheckProfile:
    required_checks: tuple[str, ...]
    risk_notes: tuple[str, ...]
    evidence_sources: tuple[IPEvidenceSource, ...]
    needs_expert_review: bool


@dataclass(frozen=True)
class TrademarkLookup:
    query: str
    checked: bool
    total_count: int | None
    representative_name: str | None
    representative_status: str | None
    detail: str
    items: tuple[TrademarkSearchItem, ...] = ()

    @property
    def needs_follow_up(self) -> bool:
        return not self.checked or bool(self.total_count)


def get_ip_check_profile(
    has_logo: bool,
    technology_claim: bool,
    uses_external_content: bool,
    outsourced_creative: bool,
) -> IPCheckProfile:
    checks = [
        "브랜드명·상품명의 동일·유사 상표 선행조사",
        "상품·서비스 분류 확인",
        "도메인, 앱 이름, SNS 계정명 사용 가능성 확인",
    ]
    risk_notes = [
        "선행조사 없이 브랜드를 공개하면 리브랜딩, 판매 중지, 손해배상 리스크가 생김",
    ]
    sources = [
        IPEvidenceSource(
            id="ev_kipris",
            source_name="KIPRIS 지식재산정보 검색 서비스",
            source_url=KIPRIS_URL,
            note="상표, 특허·실용신안, 디자인 선행검색과 행정상태 확인 필요",
        ),
        IPEvidenceSource(
            id="ev_trademark",
            source_name="국가법령정보센터 상표법",
            source_url=LAW_TRADEMARK_URL,
            note="상표 등록요건, 침해, 상품·서비스 분류 확인 필요",
        ),
    ]

    high_risk = False
    if has_logo:
        checks.append("로고의 상표·디자인·저작권 권리 범위 확인")
        risk_notes.append("로고는 상표와 저작권 쟁점이 함께 생길 수 있음")
        high_risk = True

    if technology_claim:
        checks.extend(["기술 아이디어의 특허·영업비밀 보호 가능성", "공개 전 비밀유지"])
        risk_notes.append(
            "기술 내용을 공개하면 신규성 또는 영업비밀 보호에 불리할 수 있음"
        )
        sources.extend(
            [
                IPEvidenceSource(
                    id="ev_patent",
                    source_name="국가법령정보센터 특허법",
                    source_url=LAW_PATENT_URL,
                    note="특허 출원 전 공개, 신규성, 권리범위 판단은 변리사 검토 필요",
                ),
                IPEvidenceSource(
                    id="ev_trade_secret",
                    source_name="국가법령정보센터 부정경쟁방지 및 영업비밀보호에 관한 법률",
                    source_url=LAW_TRADE_SECRET_URL,
                    note="영업비밀 보호 요건과 비밀관리 조치 확인 필요",
                ),
            ]
        )
        high_risk = True

    if uses_external_content or outsourced_creative or has_logo:
        checks.append("외주 산출물과 외부 콘텐츠의 권리 귀속·이용허락 확인")
        sources.extend(
            [
                IPEvidenceSource(
                    id="ev_copyright",
                    source_name="국가법령정보센터 저작권법",
                    source_url=LAW_COPYRIGHT_URL,
                    note="저작물 이용허락, 양도, 2차적저작물 작성권, 업무상저작물 확인 필요",
                ),
                IPEvidenceSource(
                    id="ev_copyright_center",
                    source_name="한국저작권위원회",
                    source_url=COPYRIGHT_OR_KR_URL,
                    note="저작권 상담, 등록, 교육 자료 확인 필요",
                ),
            ]
        )
        if uses_external_content or outsourced_creative:
            high_risk = True

    return IPCheckProfile(
        required_checks=tuple(dict.fromkeys(checks)),
        risk_notes=tuple(risk_notes),
        evidence_sources=tuple(dict.fromkeys(sources)),
        needs_expert_review=high_risk,
    )


def expert_review_source() -> IPEvidenceSource:
    return IPEvidenceSource(
        id="ev_ip_expert_review",
        source_name="KIPRIS 지식재산정보 검색 서비스",
        source_url=KIPRIS_URL,
        note="상표 등록 가능성, 특허성, 저작권 권리 귀속은 변리사 또는 전문가 검토 필요",
    )


def kipris_trademark_api_source() -> IPEvidenceSource:
    return IPEvidenceSource(
        id="ev_kipris_trademark_api",
        source_name="KIPRISPlus Trademarks REST API",
        source_url=KIPRISPLUS_TRADEMARK_API_URL,
        note="상표명 선행검색은 KIPRISPlus Trademarks API 또는 KIPRIS 검색 결과를 기준으로 재확인 필요",
    )


def lookup_trademark(
    query: str,
    *,
    client: KiprisTrademarkClient | None = None,
) -> TrademarkLookup:
    normalized = query.strip()
    if not normalized:
        return TrademarkLookup(
            query=normalized,
            checked=False,
            total_count=None,
            representative_name=None,
            representative_status=None,
            detail="상표 실시간 조회를 위해 브랜드명 또는 상품명이 필요합니다.",
        )

    kipris_client = client or KiprisTrademarkClient()
    try:
        result = kipris_client.search_word(normalized, num_of_rows=5)
    except KiprisTrademarkClientError as exc:
        return TrademarkLookup(
            query=normalized,
            checked=False,
            total_count=None,
            representative_name=None,
            representative_status=None,
            detail=f"KIPRIS 상표 실시간 조회에 실패했습니다: {exc}",
        )

    representative = result.items[0] if result.items else None
    representative_name = representative.trademark_name if representative else None
    representative_status = (
        representative.application_status if representative else None
    )
    return TrademarkLookup(
        query=normalized,
        checked=True,
        total_count=result.total_count,
        representative_name=representative_name,
        representative_status=representative_status,
        detail=_trademark_lookup_detail(
            normalized,
            result.total_count,
            representative_name,
            representative_status,
        ),
        items=tuple(result.items),
    )


def _trademark_lookup_detail(
    query: str,
    total_count: int | None,
    representative_name: str | None,
    representative_status: str | None,
) -> str:
    if total_count is None:
        return f"{query} 상표 조회 결과 건수를 확인하지 못했습니다."
    if total_count == 0:
        return (
            f"{query} 상표 실시간 조회에서 일치 결과가 0건으로 확인되었습니다. "
            "다만 유사 상표와 상품분류 판단은 별도 검토가 필요합니다."
        )

    details = [
        f"{query} 상표 실시간 조회에서 {total_count}건이 확인되었습니다.",
        "동일·유사 상표와 지정상품 충돌 가능성을 검토해야 합니다.",
    ]
    if representative_name:
        details.append(f"대표 상표명: {representative_name}")
    if representative_status:
        details.append(f"대표 출원상태: {representative_status}")
    return " ".join(details)
