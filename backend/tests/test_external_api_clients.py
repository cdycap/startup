from urllib.parse import parse_qs

import httpx
import pytest

from app.tools.law_open_api_client import LawOpenApiClient, LawOpenApiClientError
from app.tools.kipris_trademark_client import (
    KiprisTrademarkClient,
    KiprisTrademarkClientError,
)
from app.tools.legal_compliance import (
    articles_shareholder_tool,
    contract_review_tool,
    terms_policy_tool,
)
from app.tools.legal_compliance.business_code_tool import (
    lookup_business_registration_status,
)
from app.tools.legal_compliance.law_reference_tool import (
    LawReferenceCheck,
    lookup_law_reference,
)
from app.tools.legal_compliance.permit_check_tool import lookup_local_permit
from app.tools.public_data_client import PublicDataClient, PublicDataClientError


def test_public_data_client_gets_business_status() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/api/nts-businessman/v1/status"
        assert parse_qs(request.url.query.decode())["serviceKey"] == ["test-key"]
        assert request.read() == b'{"b_no":["0000000000"]}'
        return httpx.Response(
            200,
            json={
                "status_code": "OK",
                "request_cnt": 1,
                "data": [{"b_no": "0000000000", "tax_type": "not registered"}],
            },
        )

    client = PublicDataClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    result = client.get_business_status(["0000000000"])

    assert result.status_code == "OK"
    assert result.request_count == 1
    assert result.businesses == [{"b_no": "0000000000", "tax_type": "not registered"}]


def test_kipris_trademark_client_searches_word() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert (
            request.url.path
            == "/openapi/service/trademarkInfoSearchService/getWordSearch"
        )
        params = parse_qs(request.url.query.decode())
        assert params["ServiceKey"] == ["test-key"]
        assert params["searchString"] == ["테스트브랜드"]
        assert params["searchRecentYear"] == ["0"]
        assert params["pageNo"] == ["1"]
        assert params["numOfRows"] == ["10"]
        return httpx.Response(
            200,
            text="""
            <response>
              <header>
                <resultCode>00</resultCode>
                <resultMsg>NORMAL SERVICE.</resultMsg>
              </header>
              <body>
                <totalCount>1</totalCount>
                <items>
                  <item>
                    <applicationNumber>4020260000000</applicationNumber>
                    <title>테스트브랜드</title>
                    <applicationStatus>등록</applicationStatus>
                    <classificationCode>35</classificationCode>
                    <applicantName>테스트회사</applicantName>
                  </item>
                </items>
              </body>
            </response>
            """,
        )

    client = KiprisTrademarkClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    result = client.search_word("테스트브랜드")

    assert result.result_code == "00"
    assert result.total_count == 1
    assert len(result.items) == 1
    assert result.items[0].application_number == "4020260000000"
    assert result.items[0].trademark_name == "테스트브랜드"
    assert result.items[0].application_status == "등록"


def test_kipris_trademark_client_raises_without_key() -> None:
    client = KiprisTrademarkClient(service_key="")

    with pytest.raises(KiprisTrademarkClientError, match="KIPRIS_TRADEMARK"):
        client.search_word("테스트브랜드")


def test_public_data_client_gets_localdata_info() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.scheme == "http"
        assert request.url.host == "apis.data.go.kr"
        assert request.url.path == "/1741000/ecommerce_businesses/info"
        params = parse_qs(request.url.query.decode())
        assert params["serviceKey"] == ["test-key"]
        assert params["pageNo"] == ["2"]
        assert params["numOfRows"] == ["1"]
        assert params["returnType"] == ["JSON"]
        assert params["cond[SALS_STTS_CD::EQ]"] == ["01"]
        return httpx.Response(
            200,
            json={
                "response": {
                    "header": {"resultCode": "0", "resultMsg": "정상"},
                    "body": {
                        "totalCount": "1",
                        "items": {"item": [{"BPLC_NM": "테스트상점"}]},
                    },
                }
            },
        )

    client = PublicDataClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    result = client.get_localdata_info(
        "ecommerce_businesses",
        page_no=2,
        num_of_rows=1,
        conditions={"cond[SALS_STTS_CD::EQ]": "01"},
    )

    assert result.result_code == "0"
    assert result.result_msg == "정상"
    assert result.total_count == 1
    assert result.items == [{"BPLC_NM": "테스트상점"}]


@pytest.mark.parametrize("status_code", [401, 403, 429, 500])
def test_public_data_client_raises_for_http_failures(status_code: int) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, text="failure")

    client = PublicDataClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(PublicDataClientError) as exc_info:
        client.get_localdata_info("rest_cafes")

    assert exc_info.value.status_code == status_code


def test_public_data_client_raises_when_service_key_is_missing() -> None:
    client = PublicDataClient(service_key="")

    with pytest.raises(PublicDataClientError) as exc_info:
        client.get_business_status(["0000000000"])

    assert "PUBLIC_DATA_SERVICE_KEY" in str(exc_info.value)


def test_public_data_client_raises_for_localdata_failure_result() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "response": {
                    "header": {"resultCode": "-4", "resultMsg": "등록되지 않은 인증키"},
                    "body": {},
                }
            },
        )

    client = PublicDataClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(PublicDataClientError) as exc_info:
        client.get_localdata_info("beauty_salons")

    assert exc_info.value.status_code == 200
    assert exc_info.value.result_code == "-4"


def test_public_data_client_raises_for_invalid_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not-json")

    client = PublicDataClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(PublicDataClientError) as exc_info:
        client.get_localdata_info("ecommerce_businesses")

    assert exc_info.value.status_code == 200


def test_business_registration_status_lookup_uses_public_data_client() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "status_code": "OK",
                "request_cnt": 1,
                "data": [
                    {
                        "b_no": "1234567890",
                        "b_stt": "계속사업자",
                        "tax_type": "부가가치세 일반과세자",
                    }
                ],
            },
        )

    client = PublicDataClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    result = lookup_business_registration_status("123-45-67890", client=client)

    assert result.business_number == "1234567890"
    assert result.checked is True
    assert result.is_registered is True
    assert result.status_name == "계속사업자"
    assert result.tax_type == "부가가치세 일반과세자"
    assert result.needs_follow_up is False


def test_business_registration_status_lookup_handles_unregistered_number() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "status_code": "OK",
                "request_cnt": 1,
                "data": [
                    {
                        "b_no": "0000000000",
                        "tax_type": "국세청에 등록되지 않은 사업자등록번호입니다.",
                    }
                ],
            },
        )

    client = PublicDataClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    result = lookup_business_registration_status("000-00-00000", client=client)

    assert result.checked is True
    assert result.is_registered is False
    assert result.needs_follow_up is True
    assert "등록되지 않은" in result.detail


def test_business_registration_status_lookup_rejects_invalid_number_format() -> None:
    result = lookup_business_registration_status("123")

    assert result.checked is False
    assert result.is_registered is None
    assert result.needs_follow_up is True
    assert "10자리" in result.detail


def test_ecommerce_permit_lookup_uses_localdata_client() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/1741000/ecommerce_businesses/info"
        params = parse_qs(request.url.query.decode())
        assert params["serviceKey"] == ["test-key"]
        assert params["cond[BPLC_NM::LIKE]"] == ["테스트상점"]
        return httpx.Response(
            200,
            json={
                "response": {
                    "header": {"resultCode": "0", "resultMsg": "정상"},
                    "body": {
                        "totalCount": "1",
                        "items": {
                            "item": [
                                {
                                    "BPLC_NM": "테스트상점",
                                    "SALS_STTS_NM": "영업/정상",
                                }
                            ]
                        },
                    },
                }
            },
        )

    client = PublicDataClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    result = lookup_local_permit("ecommerce_businesses", "테스트상점", client=client)

    assert result.checked is True
    assert result.total_count == 1
    assert result.matched_name == "테스트상점"
    assert result.status_name == "영업/정상"
    assert result.status_category == "active"
    assert result.needs_follow_up is False


def test_local_permit_lookup_flags_inactive_business_status() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/1741000/rest_cafes/info"
        return httpx.Response(
            200,
            json={
                "response": {
                    "header": {"resultCode": "0", "resultMsg": "정상"},
                    "body": {
                        "totalCount": "1",
                        "items": {
                            "item": [
                                {
                                    "BPLC_NM": "테스트카페",
                                    "SALS_STTS_NM": "폐업",
                                }
                            ]
                        },
                    },
                }
            },
        )

    client = PublicDataClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    result = lookup_local_permit("rest_cafes", "테스트카페", client=client)

    assert result.checked is True
    assert result.total_count == 1
    assert result.status_name == "폐업"
    assert result.status_category == "inactive"
    assert result.needs_follow_up is True
    assert "정상영업 상태가 아니므로" in result.detail


def test_ecommerce_permit_lookup_handles_empty_result() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "response": {
                    "header": {"resultCode": "0", "resultMsg": "정상"},
                    "body": {"totalCount": "0", "items": {"item": []}},
                }
            },
        )

    client = PublicDataClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    result = lookup_local_permit("ecommerce_businesses", "없는상점", client=client)

    assert result.checked is True
    assert result.total_count == 0
    assert result.status_category == "not_found"
    assert result.needs_follow_up is True
    assert "찾지 못했습니다" in result.detail


@pytest.mark.parametrize(
    ("service_path", "label"),
    [
        ("rest_cafes", "휴게음식점"),
        ("beauty_salons", "미용업"),
    ],
)
def test_local_permit_lookup_supports_food_and_beauty_services(
    service_path: str,
    label: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == f"/1741000/{service_path}/info"
        params = parse_qs(request.url.query.decode())
        assert params["cond[BPLC_NM::LIKE]"] == ["테스트매장"]
        return httpx.Response(
            200,
            json={
                "response": {
                    "header": {"resultCode": "0", "resultMsg": "정상"},
                    "body": {
                        "totalCount": "1",
                        "items": {
                            "item": [
                                {
                                    "BPLC_NM": "테스트매장",
                                    "SALS_STTS_NM": "영업/정상",
                                }
                            ]
                        },
                    },
                }
            },
        )

    client = PublicDataClient(
        service_key="test-key",
        transport=httpx.MockTransport(handler),
    )

    result = lookup_local_permit(service_path, "테스트매장", client=client)

    assert result.service == service_path
    assert result.checked is True
    assert result.needs_follow_up is False
    assert result.detail.startswith(f"{label} 조회서비스에서 1건")


def test_law_open_api_client_searches_laws() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/DRF/lawSearch.do"
        params = parse_qs(request.url.query.decode())
        assert params["OC"] == ["test-oc"]
        assert params["target"] == ["law"]
        assert params["type"] == ["JSON"]
        assert params["query"] == ["상법"]
        assert params["display"] == ["100"]
        return httpx.Response(
            200,
            json={
                "LawSearch": {
                    "totalCnt": "1",
                    "law": [
                        {
                            "법령ID": "001702",
                            "법령명한글": "상법",
                            "소관부처명": "법무부",
                            "시행일자": "20260306",
                        }
                    ],
                }
            },
        )

    client = LawOpenApiClient(oc="test-oc", transport=httpx.MockTransport(handler))

    result = client.search_laws("상법", display=100)

    assert result.total_count == 1
    assert len(result.items) == 1
    assert result.items[0].law_id == "001702"
    assert result.items[0].law_name == "상법"
    assert result.items[0].ministry == "법무부"
    assert result.items[0].effective_date == "20260306"


def test_law_open_api_client_gets_law_detail() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/DRF/lawService.do"
        params = parse_qs(request.url.query.decode())
        assert params["OC"] == ["test-oc"]
        assert params["target"] == ["law"]
        assert params["type"] == ["JSON"]
        assert params["ID"] == ["001702"]
        return httpx.Response(
            200,
            json={
                "법령": {
                    "기본정보": {
                        "법령ID": "001702",
                        "법령명_한글": "상법",
                    },
                    "조문": [
                        {"조문번호": "1", "조문제목": "상인의 의의"},
                        {"조문번호": "2", "조문제목": "공법인의 상행위"},
                    ],
                }
            },
        )

    client = LawOpenApiClient(oc="test-oc", transport=httpx.MockTransport(handler))

    result = client.get_law_detail("001702")

    assert result.law_id == "001702"
    assert result.law_name == "상법"
    assert result.article_count == 2


@pytest.mark.parametrize("status_code", [401, 403, 429, 500])
def test_law_open_api_client_raises_for_http_failures(status_code: int) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, text="failure")

    client = LawOpenApiClient(oc="test-oc", transport=httpx.MockTransport(handler))

    with pytest.raises(LawOpenApiClientError) as exc_info:
        client.search_laws("상법")

    assert exc_info.value.status_code == status_code


def test_law_open_api_client_raises_when_oc_is_missing() -> None:
    client = LawOpenApiClient(oc="")

    with pytest.raises(LawOpenApiClientError) as exc_info:
        client.search_laws("상법")

    assert "LAW_OPEN_API_OC" in str(exc_info.value)


def test_law_open_api_client_raises_for_invalid_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not-json")

    client = LawOpenApiClient(oc="test-oc", transport=httpx.MockTransport(handler))

    with pytest.raises(LawOpenApiClientError) as exc_info:
        client.search_laws("상법")

    assert exc_info.value.status_code == 200


def test_law_reference_lookup_returns_best_match() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "LawSearch": {
                    "totalCnt": "1",
                    "law": [
                        {
                            "법령ID": "001706",
                            "법령명한글": "민법",
                            "소관부처명": "법무부",
                            "시행일자": "20260101",
                        }
                    ],
                }
            },
        )

    client = LawOpenApiClient(oc="test-oc", transport=httpx.MockTransport(handler))

    result = lookup_law_reference("민법", client=client)

    assert result.checked is True
    assert result.law_id == "001706"
    assert result.law_name == "민법"
    assert result.ministry == "법무부"
    assert result.effective_date == "20260101"


def test_law_reference_lookup_handles_empty_result() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"LawSearch": {"totalCnt": "0", "law": []}})

    client = LawOpenApiClient(oc="test-oc", transport=httpx.MockTransport(handler))

    result = lookup_law_reference("없는법", client=client)

    assert result.checked is True
    assert result.law_id is None
    assert "찾지 못했습니다" in result.detail


def test_law_reference_lookup_handles_api_failure() -> None:
    client = LawOpenApiClient(oc="")

    result = lookup_law_reference("민법", client=client)

    assert result.checked is False
    assert "실패" in result.detail


def test_legal_tools_attach_law_reference_when_requested(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_lookup(query: str) -> LawReferenceCheck:
        return LawReferenceCheck(
            query=query,
            checked=True,
            law_id="001",
            law_name=query,
            ministry="테스트부처",
            effective_date="20260101",
            detail=f"국가법령정보 검색 결과, 법령명: {query}",
        )

    monkeypatch.setattr(terms_policy_tool, "lookup_law_reference", fake_lookup)
    monkeypatch.setattr(contract_review_tool, "lookup_law_reference", fake_lookup)
    monkeypatch.setattr(articles_shareholder_tool, "lookup_law_reference", fake_lookup)

    terms_profile = terms_policy_tool.get_terms_policy_profile(
        service_type="ecommerce",
        refund_policy="7일 이내",
        subscription_enabled=False,
        delivery_required=False,
        marketplace_enabled=False,
        digital_content=False,
        verify_law_references=True,
    )
    contract_profile = contract_review_tool.get_contract_review_profile(
        contract_type="임대차",
        has_contract_text=True,
        missing_clauses=[],
        deposit_or_fee=None,
        verify_law_references=True,
    )
    shareholder_profile = articles_shareholder_tool.get_articles_shareholder_profile(
        equity_split="50:50",
        has_investors=True,
        vesting_needed=False,
        decision_rule_exists=True,
        founder_exit_clause_exists=True,
        stock_option_plan=False,
        verify_law_references=True,
    )

    assert any(
        source.id.startswith("ev_law_reference_")
        for source in terms_profile.evidence_sources
    )
    assert any(
        source.id.startswith("ev_law_reference_")
        for source in contract_profile.evidence_sources
    )
    assert any(
        source.id.startswith("ev_law_reference_")
        for source in shareholder_profile.evidence_sources
    )
