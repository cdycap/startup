from dataclasses import dataclass

from app.tools.legal_compliance.law_reference_tool import lookup_law_reference


LAW_CIVIL_ACT_URL = "https://law.go.kr/LSW/lsInfoP.do?ancYnChk=0&lsId=001706"
LAW_COMMERCIAL_LEASE_URL = "https://www.law.go.kr/lsInfoP.do?lsiSeq=279651"
LAW_SUBCONTRACT_URL = "https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=268661"
LAW_TRADE_SECRET_URL = "https://www.law.go.kr/lsInfoP.do?lsId=000308"
FTC_STANDARD_CONTRACTS_URL = "https://www.ftc.go.kr/www/index.do?key=3057"


@dataclass(frozen=True)
class ContractEvidenceSource:
    id: str
    source_name: str
    source_url: str
    note: str


@dataclass(frozen=True)
class ContractReviewProfile:
    required_checks: tuple[str, ...]
    risk_notes: tuple[str, ...]
    evidence_sources: tuple[ContractEvidenceSource, ...]
    needs_expert_review: bool


def get_contract_review_profile(
    contract_type: str,
    has_contract_text: bool,
    missing_clauses: list[str],
    deposit_or_fee: object,
    verify_law_references: bool = False,
) -> ContractReviewProfile:
    checks = [
        "계약 당사자와 서명권한",
        "계약기간과 갱신 조건",
        "대금, 지급일, 지연손해금",
        "해지와 손해배상",
        "비밀유지와 지식재산권 귀속",
    ]
    risk_notes = [
        "계약서 원문 없이 주요 조항만 확인하면 실제 권리·의무를 확정할 수 없음",
    ]
    sources = [
        ContractEvidenceSource(
            id="ev_contract_civil",
            source_name="국가법령정보센터 민법",
            source_url=LAW_CIVIL_ACT_URL,
            note="계약, 채무불이행, 해제, 손해배상 일반 기준 확인 필요",
        ),
        ContractEvidenceSource(
            id="ev_standard_contract",
            source_name="공정거래위원회 표준계약서",
            source_url=FTC_STANDARD_CONTRACTS_URL,
            note="계약 유형별 표준계약서와 표준약관 목록 확인 필요",
        ),
    ]

    if _matches(contract_type, ["임대차", "상가", "lease", "rent"]):
        checks.extend(["보증금과 권리금", "원상복구", "계약갱신과 해지 통지"])
        sources.append(
            ContractEvidenceSource(
                id="ev_contract_type",
                source_name="국가법령정보센터 상가건물 임대차보호법",
                source_url=LAW_COMMERCIAL_LEASE_URL,
                note="상가 임대차 보증금, 갱신, 대항력, 원상복구 조건 확인 필요",
            )
        )
    elif _matches(contract_type, ["외주", "용역", "개발", "공급", "subcontract"]):
        checks.extend(["검수 기준", "하자보수", "납품물 권리 귀속"])
        sources.append(
            ContractEvidenceSource(
                id="ev_contract_type",
                source_name="국가법령정보센터 하도급거래 공정화에 관한 법률",
                source_url=LAW_SUBCONTRACT_URL,
                note="원사업자·수급사업자 관계, 서면, 대금 지급, 부당특약 여부 확인 필요",
            )
        )
    elif _matches(contract_type, ["nda", "비밀", "영업비밀"]):
        checks.extend(["비밀정보 범위", "예외 정보", "반환·폐기", "위반 시 구제수단"])
        sources.append(
            ContractEvidenceSource(
                id="ev_contract_type",
                source_name="국가법령정보센터 부정경쟁방지 및 영업비밀보호에 관한 법률",
                source_url=LAW_TRADE_SECRET_URL,
                note="영업비밀 요건, 침해 행위, 보호 조치 확인 필요",
            )
        )
    else:
        sources.append(
            ContractEvidenceSource(
                id="ev_contract_type",
                source_name="국가법령정보센터 민법",
                source_url=LAW_CIVIL_ACT_URL,
                note="계약 유형이 일반으로 분류되어 민법상 기본 계약 조항 확인 필요",
            )
        )

    high_risk = bool(missing_clauses) or bool(deposit_or_fee) or not has_contract_text
    if missing_clauses:
        risk_notes.append("누락 의심 조항: " + ", ".join(missing_clauses))
    if deposit_or_fee:
        risk_notes.append("보증금, 위약금, 선급금 등 금전 조건은 분쟁 영향이 큼")

    if verify_law_references:
        sources.extend(_law_reference_sources(contract_type))

    return ContractReviewProfile(
        required_checks=tuple(dict.fromkeys(checks)),
        risk_notes=tuple(risk_notes),
        evidence_sources=tuple(sources),
        needs_expert_review=high_risk,
    )


def expert_review_source() -> ContractEvidenceSource:
    return ContractEvidenceSource(
        id="ev_contract_expert_review",
        source_name="공정거래위원회 분쟁조정 통합시스템",
        source_url="https://fair.ftc.go.kr/home.do",
        note="서명 전 원문, 부속합의, 금전 조항은 변호사 또는 분야별 전문가 검토 필요",
    )


def _law_reference_sources(contract_type: str) -> list[ContractEvidenceSource]:
    queries = ["민법"]
    if _matches(contract_type, ["임대차", "상가", "lease", "rent"]):
        queries.append("상가건물 임대차보호법")
    elif _matches(contract_type, ["외주", "용역", "개발", "공급", "subcontract"]):
        queries.append("하도급거래 공정화에 관한 법률")
    elif _matches(contract_type, ["nda", "비밀", "영업비밀"]):
        queries.append("부정경쟁방지 및 영업비밀보호에 관한 법률")
    sources: list[ContractEvidenceSource] = []
    for query in queries:
        reference = lookup_law_reference(query)
        sources.append(
            ContractEvidenceSource(
                id=f"ev_law_reference_{len(sources) + 1}",
                source_name=f"국가법령정보 OPEN API {query}",
                source_url=f"https://www.law.go.kr/법령/{query}",
                note=reference.detail,
            )
        )
    return sources


def _matches(value: str, keywords: list[str]) -> bool:
    normalized = value.lower()
    return any(keyword in normalized or keyword in value for keyword in keywords)
