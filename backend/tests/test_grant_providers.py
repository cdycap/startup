import httpx

from app.tools.funding_investment.bizinfo_attachment_parser import BizInfoAttachmentParser
from app.tools.funding_investment.grant_providers.bizinfo import BizInfoProvider
from app.tools.funding_investment.grant_providers.kstartup import KStartupProvider
from app.tools.funding_investment.grant_providers.regional_platform import RegionalPlatformProvider
from app.tools.funding_investment.grant_search_models import GrantProgram, GrantSearchQuery
from app.tools.funding_investment.grant_search_tool import get_grant_providers, score_grant_match


def test_kstartup_provider_builds_request_params() -> None:
    provider = KStartupProvider(api_key="test-key", api_url="https://example.com/api")
    query = GrantSearchQuery(
        region="서울",
        target_agencies=["중소벤처기업부"],
        support_types=["R&D", "사업화"],
        keywords=["SaaS", "AI"],
        startup_stage="MVP",
        founder_type="법인",
        limit=3,
    )

    params = provider.build_request_params(query)

    assert params["serviceKey"] == "test-key"
    assert params["pageNo"] == "1"
    assert params["numOfRows"] == "15"
    assert params["keyword"] == "SaaS AI"
    assert params["region"] == "서울"
    assert params["agency"] == "중소벤처기업부"
    assert params["support_type"] == "R&D,사업화"
    assert params["startup_stage"] == "MVP"
    assert params["founder_type"] == "법인"


def test_kstartup_provider_maps_remote_item() -> None:
    provider = KStartupProvider()

    program = provider._map_item(
        {
            "bizPbancSn": "12345",
            "businessName": "AI 창업 사업화 지원",
            "agency": "중소벤처기업부",
            "area": "전국",
            "category": "사업화",
            "founder_types": "예비창업자,법인",
            "stages": ["MVP", "매출 발생"],
            "tags": "AI,SaaS,사업화",
            "support_min_amount": "10000000",
            "support_max_amount": "50000000",
            "deadline": "2026-06 예정",
            "detail_url": "https://www.k-startup.go.kr/sample/12345",
        }
    )

    assert program is not None
    assert program.id == "12345"
    assert program.title == "AI 창업 사업화 지원"
    assert program.provider == "중소벤처기업부"
    assert program.region == "전국"
    assert program.support_type == "사업화"
    assert program.target_founder_types == ["예비창업자", "법인"]
    assert program.target_stages == ["MVP", "매출 발생"]
    assert program.keywords == ["AI", "SaaS", "사업화"]
    assert program.min_amount == 10000000
    assert program.max_amount == 50000000
    assert program.deadline_hint == "2026-06 예정"
    assert program.source_name == "K-Startup"


def test_kstartup_provider_fetch_returns_empty_without_api_config() -> None:
    provider = KStartupProvider(api_key="", api_url="")
    query = GrantSearchQuery(keywords=["AI"])

    assert provider.fetch(query) == []


def test_kstartup_provider_fetches_json_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "serviceKey=test-key" in str(request.url)
        return httpx.Response(
            200,
            json={
                "response": {
                    "body": {
                        "items": {
                            "item": [
                                {
                                    "bizPbancSn": "999",
                                    "pbancNm": "초기창업 패키지",
                                    "instNm": "창업진흥원",
                                    "bizTypeNm": "사업화",
                                    "areaNm": "전국",
                                    "rcptBgngYmd": "2026-05-01",
                                    "rcptEndYmd": "2026-05-31",
                                }
                            ]
                        }
                    }
                }
            },
        )

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    provider = KStartupProvider(
        api_key="test-key",
        api_url="https://apis.data.go.kr/mock/kstartup",
        client=client,
    )

    programs = provider.fetch(GrantSearchQuery(keywords=["초기창업"]))

    assert len(programs) == 1
    assert programs[0].id == "999"
    assert programs[0].title == "초기창업 패키지"
    assert programs[0].provider == "창업진흥원"
    assert programs[0].support_type == "사업화"
    assert programs[0].deadline_hint == "2026-05-01~2026-05-31"


def test_kstartup_provider_fetches_xml_col_payload() -> None:
    xml_body = """
    <results>
      <data>
        <item>
          <col name="pbanc_sn">177498</col>
          <col name="biz_pbanc_nm">2026년 하반기 IBK창공 모집 공고</col>
          <col name="pbanc_ntrp_nm">IBK기업은행</col>
          <col name="supt_regin">전국</col>
          <col name="supt_biz_clsfc">사업화</col>
          <col name="aply_trgt">대학생,일반인</col>
          <col name="biz_enyy">예비창업자,1년미만</col>
          <col name="pbanc_rcpt_bgng_dt">20260507</col>
          <col name="pbanc_rcpt_end_dt">20260611</col>
          <col name="detl_pg_url">https://www.k-startup.go.kr/web/contents/bizpbanc-ongoing.do?schM=view&amp;pbancSn=177498</col>
          <col name="pbanc_ctnt">혁신창업기업 모집</col>
        </item>
      </data>
    </results>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text=xml_body,
            headers={"content-type": "application/xml; charset=UTF-8"},
        )

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    provider = KStartupProvider(
        api_key="test-key",
        api_url="https://apis.data.go.kr/mock/kstartup",
        client=client,
    )

    programs = provider.fetch(GrantSearchQuery(limit=1))

    assert len(programs) == 1
    assert programs[0].id == "177498"
    assert programs[0].title == "2026년 하반기 IBK창공 모집 공고"
    assert programs[0].provider == "IBK기업은행"
    assert programs[0].region == "전국"
    assert programs[0].support_type == "사업화"
    assert programs[0].target_founder_types == ["대학생", "일반인"]
    assert programs[0].target_stages == ["예비창업자", "1년미만"]
    assert programs[0].deadline_hint == "20260507~20260611"


def test_bizinfo_provider_builds_list_params() -> None:
    provider = BizInfoProvider(list_url="https://example.com/list")
    query = GrantSearchQuery(
        region="경기",
        target_agencies=["중소벤처기업부"],
        support_types=["보조금"],
        keywords=["소상공인", "매장"],
        startup_stage="매출 발생",
        founder_type="개인사업자",
        limit=4,
    )

    params = provider.build_list_params(query)

    assert params["rows"] == "20"
    assert params["cpage"] == "1"
    assert params["schEndAt"] == "N"
    assert params["condition"] == "searchPblancNm"
    assert params["keyword"] == "소상공인 매장"


def test_bizinfo_provider_parses_detail_page() -> None:
    provider = BizInfoProvider()
    summary = {
        "id": "PBLN_0001",
        "title": "소상공인 경영안정 지원사업",
        "category": "창업",
        "period": "2026.05.01 ~ 2026.05.31",
        "region": "전국",
        "provider": "소상공인시장진흥공단",
        "posted_at": "2026.05.01",
        "detail_url": "https://www.bizinfo.go.kr/sii/siia/selectSIIA200Detail.do?pblancId=PBLN_0001",
    }
    html = """
    <div class="support_project_detail">
      <div class="title_area"><h2 class="title">소상공인 경영안정 지원사업</h2></div>
      <div class="view_cont">
        <ul>
          <li><span class="s_title">소관부처·지자체</span><div class="txt">전국</div></li>
          <li><span class="s_title">사업수행기관</span><div class="txt">소상공인시장진흥공단</div></li>
          <li><span class="s_title">신청기간</span><div class="txt">2026.05.01 ~ 2026.05.31</div></li>
          <li><span class="s_title">사업개요</span><div class="txt"><p>☞ 예비창업자, 개인사업자 누구나</p><p>☞ 운영자금 및 멘토링 지원</p></div></li>
          <li><span class="s_title">사업신청 방법</span><div class="txt">온라인 접수</div></li>
          <li><span class="s_title">문의처</span><div class="txt">02-0000-0000</div></li>
        </ul>
      </div>
      <span>#소상공인</span><span>#운영자금</span>
      <a href="/cmm/fms/fileDown.do?atchFileId=FILE_1&fileSn=0">다운로드</a>
    </div>
    """

    program = provider._parse_detail_page(summary, html)

    assert program is not None
    assert program.id == "PBLN_0001"
    assert program.title == "소상공인 경영안정 지원사업"
    assert program.provider == "소상공인시장진흥공단"
    assert program.region == "전국"
    assert program.support_type == "창업"
    assert "예비창업자" in program.target_founder_types
    assert "개인사업자" in program.target_founder_types
    assert program.deadline_hint == "2026.05.01 ~ 2026.05.31"
    assert program.source_name == "기업마당"
    assert program.source_url.endswith("fileSn=0")
    assert "support_target" in program.structured_sections


def test_bizinfo_provider_fetches_listing_and_detail_pages() -> None:
    listing_html = """
    <table>
      <tr>
        <td>1</td>
        <td>창업</td>
        <td class="txt_l">
          <a href="/sii/siia/selectSIIA200Detail.do?hashCode=09&pblancId=PBLN_0001">소상공인 경영안정 지원사업</a>
        </td>
        <td>2026-05-01 ~ 2026-05-31</td>
        <td>전국</td>
        <td>소상공인시장진흥공단</td>
        <td>2026-05-01</td>
      </tr>
    </table>
    """
    detail_html = """
    <div class="support_project_detail">
      <div class="title_area"><h2 class="title">소상공인 경영안정 지원사업</h2></div>
      <div class="view_cont">
        <ul>
          <li><span class="s_title">소관부처·지자체</span><div class="txt">전국</div></li>
          <li><span class="s_title">사업수행기관</span><div class="txt">소상공인시장진흥공단</div></li>
          <li><span class="s_title">신청기간</span><div class="txt">2026.05.01 ~ 2026.05.31</div></li>
          <li><span class="s_title">사업개요</span><div class="txt"><p>☞ 개인사업자, 법인 대상</p><p>☞ 운영자금 지원</p></div></li>
        </ul>
      </div>
    </div>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        if "selectSIIA200View.do" in str(request.url):
            return httpx.Response(200, text=listing_html)
        return httpx.Response(200, text=detail_html)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    provider = BizInfoProvider(
        list_url="https://www.bizinfo.go.kr/sii/siia/selectSIIA200View.do",
        client=client,
    )

    programs = provider.fetch(GrantSearchQuery(keywords=["소상공인"], limit=1))

    assert len(programs) == 1
    assert programs[0].id == "PBLN_0001"
    assert programs[0].title == "소상공인 경영안정 지원사업"
    assert programs[0].provider == "소상공인시장진흥공단"
    assert programs[0].support_type == "창업"


def test_bizinfo_attachment_parser_extracts_hwpx_text() -> None:
    from io import BytesIO
    from zipfile import ZipFile

    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr(
            "Contents/section0.xml",
            (
                "<root>"
                "<p>지원대상</p><p>예비창업자</p>"
                "<p>지원내용</p><p>사업화 자금 및 멘토링</p>"
                "<p>제출서류</p><p>사업계획서</p>"
                "</root>"
            ),
        )
    hwpx_bytes = buffer.getvalue()

    html = """
    <a href="javascript:void(0);" class="directViewBtn"
       onclick="fileBlank('/webapp/upload/sample.hwpx', '공고문.hwpx')">바로보기</a>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=hwpx_bytes)

    parser = BizInfoAttachmentParser(httpx.Client(transport=httpx.MockTransport(handler)))
    result = parser.parse_from_detail_html(html)

    assert result.selected_attachment is not None
    assert result.selected_attachment.extension == "hwpx"
    assert "지원대상" in result.text
    assert "예비창업자" in result.text
    assert result.sections["support_target"] == ["예비창업자"]
    assert result.sections["support_details"] == ["사업화 자금 및 멘토링"]
    assert result.sections["submission_documents"] == ["사업계획서"]


def test_bizinfo_attachment_parser_prefers_pdf_over_hwp() -> None:
    parser = BizInfoAttachmentParser(httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b""))))
    parser._download_and_parse = lambda attachment: "pdf 본문 텍스트" if attachment.extension == "pdf" else ""

    html = """
    <a href="javascript:void(0);" class="directViewBtn"
       onclick="fileBlank('/webapp/upload/sample.hwp', '공고문.hwp')">바로보기</a>
    <a href="javascript:void(0);" class="directViewBtn"
       onclick="fileBlank('/webapp/upload/sample.pdf', '공고문.pdf')">바로보기</a>
    """

    result = parser.parse_from_detail_html(html)

    assert result.selected_attachment is not None
    assert result.selected_attachment.extension == "pdf"
    assert result.text == "pdf 본문 텍스트"


def test_bizinfo_attachment_parser_prefers_announcement_style_files() -> None:
    parser = BizInfoAttachmentParser(
        httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"")))
    )
    parser._download_and_parse = (
        lambda attachment: f"TEXT::{attachment.name}"
        if "공고" in attachment.name or "안내" in attachment.name
        else ""
    )

    html = """
    <a href="javascript:void(0);" class="directViewBtn"
       onclick="fileBlank('/webapp/upload/sample_form.hwp', '신청서 양식.hwp')">바로보기</a>
    <a href="javascript:void(0);" class="directViewBtn"
       onclick="fileBlank('/webapp/upload/sample_notice.hwp', '창업 지원사업 공고.hwp')">바로보기</a>
    <a href="javascript:void(0);" class="directViewBtn"
       onclick="fileBlank('/webapp/upload/sample_consent.pdf', '개인정보 동의서.pdf')">바로보기</a>
    """

    result = parser.parse_from_detail_html(html)

    assert result.selected_attachment is not None
    assert result.selected_attachment.name == "창업 지원사업 공고.hwp"
    assert result.text == "TEXT::창업 지원사업 공고.hwp"


def test_bizinfo_attachment_parser_excludes_form_files_when_notice_exists() -> None:
    parser = BizInfoAttachmentParser(
        httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"")))
    )

    attachments = parser.extract_attachments(
        """
        <a href="javascript:void(0);" class="directViewBtn"
           onclick="fileBlank('/webapp/upload/sample_form.hwp', '신청서 양식.hwp')">바로보기</a>
        <a href="javascript:void(0);" class="directViewBtn"
           onclick="fileBlank('/webapp/upload/sample_plan.pdf', '사업계획 안내.pdf')">바로보기</a>
        <a href="javascript:void(0);" class="directViewBtn"
           onclick="fileBlank('/webapp/upload/sample_consent.pdf', '개인정보 동의서.pdf')">바로보기</a>
        """
    )

    ranked = parser._rank_attachments(attachments)

    assert [item.name for item in ranked] == ["사업계획 안내.pdf"]


def test_bizinfo_attachment_parser_uses_hwp_when_only_hwp_exists() -> None:
    parser = BizInfoAttachmentParser(
        httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"")))
    )
    parser._download_and_parse = (
        lambda attachment: "지원대상\n예비창업자\n제출서류\n사업계획서"
        if attachment.extension == "hwp"
        else ""
    )

    html = """
    <a href="javascript:void(0);" class="directViewBtn"
       onclick="fileBlank('/webapp/upload/sample.hwp', '공고문.hwp')">바로보기</a>
    """

    result = parser.parse_from_detail_html(html)

    assert result.selected_attachment is not None
    assert result.selected_attachment.extension == "hwp"
    assert result.sections["support_target"] == ["예비창업자"]
    assert result.sections["submission_documents"] == ["사업계획서"]


def test_bizinfo_attachment_parser_extracts_structured_sections_from_text() -> None:
    parser = BizInfoAttachmentParser(
        httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"")))
    )

    text = "\n".join(
        [
            "지원대상",
            "예비창업자 및 3년 미만 창업기업",
            "지원내용",
            "사업화 자금, 멘토링 지원",
            "제출서류: 사업계획서, 발표자료",
            "지원제외",
            "휴폐업 기업",
            "문의처 02-1111-2222",
        ]
    )

    sections = parser._extract_sections(text)

    assert sections["support_target"] == ["예비창업자 및 3년 미만 창업기업"]
    assert sections["support_details"] == ["사업화 자금, 멘토링 지원"]
    assert sections["submission_documents"] == ["사업계획서, 발표자료"]
    assert sections["exclusion_target"] == ["휴폐업 기업"]
    assert sections["inquiry"] == ["02-1111-2222"]


def test_bizinfo_attachment_parser_extracts_regional_platform_links() -> None:
    parser = BizInfoAttachmentParser(
        httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"")))
    )

    attachments = parser.extract_attachments(
        """
        <a href="javascript:void(0)" data-fileFn="경기 공고문.pdf"
           data-href="/common/download.do?path=/data/test/&fileName=test.pdf">다운로드</a>
        <a href="/api/common/download?attachFilePath=%2fproject%2fattachment%2fnotice.hwp"
           class="attachment-btn">서울 공고문.hwp</a>
        """
    )

    assert len(attachments) == 2
    assert attachments[0].name == "경기 공고문.pdf"
    assert attachments[0].extension == "pdf"
    assert attachments[0].url.endswith("test.pdf")
    assert attachments[1].name == "서울 공고문.hwp"
    assert attachments[1].extension == "hwp"


def test_regional_platform_provider_fetches_gsp_listing_and_detail() -> None:
    listing_html = """
    <div class="support-list" id="support">
      <ul id="projectListAllId">
        <li>
          <a href="/supportProject/UVSD0001.do?sportSeq=6201">2026년 경기스타트업브릿지 신규 입주기업 모집</a>
        </li>
      </ul>
    </div>
    """
    detail_html = """
    <div class="column width-12 supportContent">
      <div class="spt_title">
        <h3 class="supportSubTitle">2026년 경기스타트업브릿지 신규 입주기업 모집</h3>
      </div>
      <div class="table portrait responsive mt-20">
        <table>
          <tbody>
            <tr>
              <th scope="row">지원대상</th><td>스타트업, 예비창업자</td>
              <th scope="row">모집기간</th><td>2026.04.20 00:00 ~ 2026.05.18 17:00</td>
            </tr>
            <tr>
              <th scope="row">지원자격</th><td>개인 예비창업자 및 스타트업 회원</td>
              <th scope="row">사업기간</th><td>2026.04.20 ~ 2026.05.18</td>
            </tr>
            <tr>
              <th scope="row">담당자</th><td>서부창업허브팀</td>
              <th scope="row">연락처</th><td>031-604-0004</td>
            </tr>
            <tr>
              <th scope="row">주관기관</th><td colspan="3">경기도경제과학진흥원</td>
            </tr>
            <tr>
              <th scope="row">모집분야</th><td colspan="3">혁신·신산업</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="text-left supportSubCon">
        <p>지원내용</p>
        <p>입주 공간 및 사업화 멘토링 지원</p>
      </div>
      <h6>자료 다운로드</h6>
      <a href="javascript:void(0)" data-fileFn="경기 브릿지 공고문.pdf"
         data-href="/common/download.do?path=/data/test/&fileName=gsp_notice.pdf">다운로드</a>
    </div>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "main/index.do" in url:
            return httpx.Response(200, text=listing_html)
        if "gsp_notice.pdf" in url:
            return httpx.Response(200, content=b"")
        return httpx.Response(200, text=detail_html)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = RegionalPlatformProvider(
        gsp_list_url="https://gsp.or.kr/main/index.do",
        seoul_api_url="https://mplus.startup-plus.kr/api/project/list",
        client=client,
    )

    programs = provider.fetch(GrantSearchQuery(region="경기", limit=1))

    assert len(programs) == 1
    assert programs[0].id == "GSP_6201"
    assert programs[0].title == "2026년 경기스타트업브릿지 신규 입주기업 모집"
    assert programs[0].region == "경기"
    assert programs[0].provider == "경기도경제과학진흥원"
    assert "예비창업자" in programs[0].structured_sections["support_target"][0]


def test_regional_platform_provider_fetches_seoul_api_and_detail() -> None:
    api_payload = {
        "result": True,
        "data": {
            "contents": [
                {
                    "projectCode": "PRJ006454",
                    "projectName": "2026년 상반기 서울경제진흥원-기술보증기금 혁신스타트업 특례보증",
                    "businessCategory": {"code": "ACC", "name": "액셀러레이팅"},
                    "receiptBeginDate": "2026-05-09 09:00:00.0",
                    "receiptEndDate": "2026-06-05 15:00:00.0",
                    "createDateTime": "2026-05-05 15:43:43",
                    "guide": "<p>서울 소재 창업 7년 미만 스타트업 대상</p>",
                }
            ]
        },
    }
    detail_html = """
    <section class="res-detail bx-max">
      <div class="detail-header clearfix">
        <p class="title">2026년 상반기 서울경제진흥원-기술보증기금 혁신스타트업 특례보증</p>
      </div>
      <table class="table table-B mb10 ta-lt">
        <tbody>
          <tr class="response-row">
            <th>분야</th><td>액셀러레이팅</td>
            <th>사업유형</th><td>투자·정책자금</td>
          </tr>
          <tr class="response-row">
            <th>사업대상</th><td>스타트업</td>
            <th>문의처</th><td>istartup@kibo.or.kr / 0232155996</td>
          </tr>
          <tr class="response-row">
            <th>접수기간</th><td>2026-05-09 09:00 ~ 2026-06-05 15:00</td>
            <th>기관명</th><td>서울경제진흥원-기술보증기금</td>
          </tr>
          <tr class="response-row">
            <th>첨부파일</th>
            <td colspan="3" class="download">
              <a href="/api/common/download?attachFilePath=%2fproject%2fattachment%2fnotice.hwp"
                 class="common__button attachment-btn">혁신스타트업 특례보증 공고.hwp</a>
            </td>
          </tr>
          <tr>
            <td colspan="4">
              <div class="bx-detail">
                <div class="cts-editor-content">
                  <p>지원대상</p>
                  <p>서울 소재 창업 7년 미만 스타트업</p>
                  <p>지원내용</p>
                  <p>보증 및 금융지원</p>
                </div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </section>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "/api/project/list" in url:
            return httpx.Response(200, json=api_payload)
        if "attachFilePath" in url:
            return httpx.Response(200, content=b"")
        return httpx.Response(200, text=detail_html)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = RegionalPlatformProvider(client=client)

    programs = provider.fetch(GrantSearchQuery(region="서울", limit=1))

    assert len(programs) == 1
    assert programs[0].id == "SEOUL_PRJ006454"
    assert programs[0].region == "서울"
    assert programs[0].provider == "서울경제진흥원-기술보증기금"
    assert programs[0].support_type == "투자·정책자금"
    assert programs[0].published_at == "2026-05-05"
    assert programs[0].source_url.endswith("notice.hwp")


def test_regional_provider_is_used_only_for_specific_regions(monkeypatch) -> None:
    from app.tools.funding_investment import grant_search_tool

    monkeypatch.setattr(
        grant_search_tool,
        "settings",
        grant_search_tool.settings.__class__(
            **{
                **grant_search_tool.settings.__dict__,
                "regional_platform_enabled": True,
            }
        ),
    )

    no_region_providers = get_grant_providers(GrantSearchQuery(limit=1))
    nationwide_providers = get_grant_providers(GrantSearchQuery(region="전국", limit=1))
    local_region_providers = get_grant_providers(GrantSearchQuery(region="경기", limit=1))

    assert all(provider.provider_id != "regional_platforms" for provider in no_region_providers)
    assert all(provider.provider_id != "regional_platforms" for provider in nationwide_providers)
    assert any(provider.provider_id == "regional_platforms" for provider in local_region_providers)


def test_grant_score_uses_structured_support_sections() -> None:
    program = GrantProgram(
        id="bizinfo_test",
        title="창업 사업화 지원",
        provider="기업마당",
        region="전국",
        support_type="창업",
        target_founder_types=[],
        target_stages=[],
        keywords=["창업"],
        min_amount=None,
        max_amount=None,
        deadline_hint="2026.05.01 ~ 2026.05.31",
        source_name="기업마당",
        source_url="https://www.bizinfo.go.kr/sample",
        structured_sections={
            "support_target": ["예비창업자 및 3년 미만 창업기업"],
            "support_details": ["사업화 자금 및 멘토링 지원"],
            "submission_documents": ["사업계획서, 발표자료"],
            "exclusion_target": [],
            "application_method": [],
            "inquiry": [],
        },
    )
    query = GrantSearchQuery(
        founder_type="예비창업자",
        startup_stage="3년미만",
        keywords=["멘토링", "사업계획서"],
    )

    score, reasons = score_grant_match(program, query)

    assert score > 0
    assert any("첨부문서 지원대상 일치" in reason for reason in reasons)
    assert any("첨부문서 단계 조건 일치" in reason for reason in reasons)
    assert any("첨부문서 키워드 일치" in reason for reason in reasons)
    assert any("제출서류 확인 가능" in reason for reason in reasons)


def test_grant_score_excludes_when_section_says_not_eligible() -> None:
    program = GrantProgram(
        id="bizinfo_test_excluded",
        title="특정 대상 제외 공고",
        provider="기업마당",
        region="전국",
        support_type="창업",
        target_founder_types=[],
        target_stages=[],
        keywords=["창업"],
        min_amount=None,
        max_amount=None,
        deadline_hint="2026.05.01 ~ 2026.05.31",
        source_name="기업마당",
        source_url="https://www.bizinfo.go.kr/sample",
        structured_sections={
            "support_target": ["법인 사업자 대상"],
            "support_details": [],
            "submission_documents": [],
            "exclusion_target": ["예비창업자 제외"],
            "application_method": [],
            "inquiry": [],
        },
    )
    query = GrantSearchQuery(founder_type="예비창업자")

    score, reasons = score_grant_match(program, query)

    assert score == 0
    assert reasons == []
