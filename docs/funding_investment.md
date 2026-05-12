# 금융·정책자금·투자 도메인

## 목적
이 문서는 `funding_investment` 도메인 매니저의 설계 기준, 구현 범위, 진행 현황을 관리하는 중앙 문서다. 이 문서의 역할은 아이디어 정리가 아니라 실제 코드, 레지스트리, 테스트 계획을 한곳에서 맞추는 것이다.

## 현재 기준 상태
- 공식 도메인 매니저 ID는 `funding_investment`다.
- 공식 서브에이전트 범위는 현재 레지스트리 기준 7개다.
- 입력/출력 스키마와 우선 구현 에이전트의 상세 입력 기준이 정리되었다.
- 실제 도메인 매니저 구현 파일이 생성되어 `runner.py`에 등록되었다.
- 서브에이전트 로직은 `agents/subagents/funding_investment/` 아래 개별 파일로 분리되었다.
- 공식 서브에이전트 7개는 모두 실행 가능한 초기 구현 상태다.
- 구현된 서브에이전트들은 `active_playbooks` 기반 업종 힌트를 일부 반영한다.
- `tools/funding_investment/` 아래 실사용 도구 구조가 정리되었다.
- `K-Startup` 실연동과 `BizInfo` 웹 공고 크롤링이 연결되었다.
- `경기스타트업플랫폼`과 `서울창업허브 M+`를 묶는 지역 플랫폼 provider가 추가되었다.
- `BizInfo` 첨부문서(`pdf`, `hwpx`, `hwp`) 파싱과 공고문 우선 선택 로직이 추가되었다.
- `grant_matching`과 `notice_monitoring`은 첨부문서 기반 신호를 일부 반영한다.
- `investor_pitch`, `grant_matching`, `rd_grant_navigation`은 `use_llm` 입력이 있을 때 설명/요약 보강 코멘트를 추가한다.
- Python 3.11 기반 `startup/.venv` 환경에서 관련 테스트가 통과했다.

## 현재 구현 요약
현재 실제 코드 기준 구현 상태는 아래와 같다.

| 항목 | 상태 | 비고 |
|---|---|---|
| `funding_investment.py` 매니저 파일 | 완료 | 현재는 라우팅 전용으로 경량화됨 |
| `runner.py` 매니저 등록 | 완료 | `/api/agents/run` 경로에서 실행 가능 |
| `funding_investment_grant_matching` | 구현 완료 | 개별 subagent 파일 + 샘플 카탈로그 기반 검색 결과 반환 |
| `funding_investment_notice_monitoring` | 구현 완료 | 개별 subagent 파일 + 샘플 카탈로그 기반 모니터링 후보 반환 |
| `funding_investment_policy_loan_guarantee` | 구현 완료 | 개별 subagent 파일 + 입력 검증 + 전문가 검토 필요 응답 |
| `funding_investment_rd_grant_navigation` | 구현 완료 | 개별 subagent 파일 + 플레이북/기술 신호 기반 R&D 적합성 판단 |
| `funding_investment_local_grant` | 구현 완료 | 개별 subagent 파일 + 지역 지원사업 후보 반환 |
| `funding_investment_investor_pitch` | 구현 완료 | 개별 subagent 파일 + 플레이북/단계/traction 기반 투자자 유형 및 피치 포인트 정리 |
| `funding_investment_valuation_termsheet` | 구현 완료 | 개별 subagent 파일 + 희석/텀시트 해석 + 전문가 검토 필요 응답 |
| `grant_search_tool.py` | 구현 완료 | 실연동 provider registry, 점수화, 첨부문서 기반 가점/제외 신호 포함 |
| `test_funding_investment.py` | 작성 완료 | 금융 도메인 최소 테스트 추가 |

## 구현 파일
- `backend/app/agents/domain_managers/funding_investment.py`
- `backend/app/agents/subagents/funding_investment/common.py`
- `backend/app/agents/subagents/funding_investment/grant_matching.py`
- `backend/app/agents/subagents/funding_investment/notice_monitoring.py`
- `backend/app/agents/subagents/funding_investment/policy_loan_guarantee.py`
- `backend/app/agents/subagents/funding_investment/rd_grant_navigation.py`
- `backend/app/agents/subagents/funding_investment/local_grant.py`
- `backend/app/agents/subagents/funding_investment/investor_pitch.py`
- `backend/app/tools/grant_search_tool.py`
- `backend/app/tools/funding_investment/grant_search_tool.py`
- `backend/app/tools/funding_investment/grant_search_models.py`
- `backend/app/tools/funding_investment/bizinfo_attachment_parser.py`
- `backend/app/tools/funding_investment/grant_providers/base.py`
- `backend/app/tools/funding_investment/grant_providers/sample.py`
- `backend/app/tools/funding_investment/grant_providers/kstartup.py`
- `backend/app/tools/funding_investment/grant_providers/bizinfo.py`
- `backend/app/tools/funding_investment/grant_providers/regional_platform.py`
- `backend/app/agents/runner.py`
- `backend/tests/test_funding_investment.py`

## 현재 코드 구조
현재 구조는 아래처럼 나뉜다.

- `domain_managers/funding_investment.py`
  도메인 매니저. `agent_id`에 따라 각 서브에이전트 실행 함수로 라우팅한다.
- `subagents/funding_investment/*.py`
  서브에이전트별 실제 응답 로직을 담당한다.
- `subagents/funding_investment/common.py`
  `needs_more_input`, 미구현 기본 응답, 플레이북 힌트 공통 로직을 담당한다.
- `tools/funding_investment/*.py`
  금융 도메인 전용 검색, provider, 첨부문서 파싱 도구를 담당한다.
- `tools/grant_search_tool.py`
  기존 경로 호환을 위한 얇은 wrapper다.

## 구조도
현재 실제 파일 경로와 라이브 데이터 흐름은 아래처럼 보면 된다.

- `backend/app/agents/domain_managers/funding_investment.py`
  `agent_id`를 받아 각 서브에이전트 파일로 라우팅한다.
- `backend/app/agents/subagents/funding_investment/*.py`
  각 서브에이전트가 공통 검색 도구 또는 규칙 로직을 호출해 응답을 만든다.
- `backend/app/tools/funding_investment/grant_search_tool.py`
  검색 오케스트레이션, provider registry, 점수화 로직을 담당한다.
- `backend/app/tools/funding_investment/grant_providers/kstartup.py`
  K-Startup OpenAPI를 `GrantProgram`으로 정규화한다.
- `backend/app/tools/funding_investment/grant_providers/bizinfo.py`
  기업마당 웹 공고 목록/상세를 크롤링하고 `GrantProgram`으로 정규화한다.
- `backend/app/tools/funding_investment/grant_providers/regional_platform.py`
  경기스타트업플랫폼과 서울창업허브 M+ 공개 소스를 수집해 지역 공고를 `GrantProgram`으로 정규화한다.
- `backend/app/tools/funding_investment/bizinfo_attachment_parser.py`
  기업마당, 경기스타트업플랫폼, 서울창업허브 M+ 첨부문서(`pdf`, `hwpx`, `hwp`)를 읽고 섹션 구조를 추출한다.

데이터 흐름:
- `K-Startup OpenAPI -> KStartupProvider -> GrantProgram -> score_grant_match() -> funding_investment subagent 응답`
- `BizInfo 웹 공고 -> BizInfoProvider -> 첨부문서 파싱 -> structured_sections 반영 -> score_grant_match() -> funding_investment subagent 응답`
- `경기스타트업플랫폼/서울창업허브 M+ -> RegionalPlatformProvider -> 첨부문서 파싱 -> structured_sections 반영 -> score_grant_match() -> funding_investment subagent 응답`

## 구조도
현재 실제 파일 경로와 라이브 데이터 흐름은 아래처럼 보면 된다.

- `backend/app/agents/domain_managers/funding_investment.py`
  `agent_id`를 받아 각 서브에이전트 파일로 라우팅한다.
- `backend/app/agents/subagents/funding_investment/*.py`
  각 서브에이전트가 공통 검색 도구 또는 규칙 로직을 호출해 응답을 만든다.
- `backend/app/tools/funding_investment/grant_search_tool.py`
  검색 오케스트레이션, provider registry, 점수화 로직을 담당한다.
- `backend/app/tools/funding_investment/grant_providers/kstartup.py`
  K-Startup OpenAPI를 `GrantProgram`으로 정규화한다.
- `backend/app/tools/funding_investment/grant_providers/bizinfo.py`
  기업마당 웹 공고 목록/상세를 크롤링하고 `GrantProgram`으로 정규화한다.
- `backend/app/tools/funding_investment/bizinfo_attachment_parser.py`
  기업마당 첨부문서(`pdf`, `hwpx`, `hwp`)를 읽고 섹션 구조를 추출한다.

데이터 흐름:
- `K-Startup OpenAPI -> KStartupProvider -> GrantProgram -> score_grant_match() -> funding_investment subagent 응답`
- `BizInfo 웹 공고 -> BizInfoProvider -> 첨부문서 파싱 -> structured_sections 반영 -> score_grant_match() -> funding_investment subagent 응답`

## 구현된 에이전트 동작 요약
### 1. `funding_investment_grant_matching`
- 핵심 입력이 부족하면 `needs_more_input`
- 입력이 충분하면 `grant_search_tool.py`를 호출해 샘플 카탈로그를 탐색
- 결과가 있으면 `completed`로 상위 후보, 매칭 사유, 출처를 반환
- 결과가 없으면 조건 재정의를 권하는 `completed` 응답을 반환

### 2. `funding_investment_notice_monitoring`
- 핵심 입력이 부족하면 `needs_more_input`
- 입력이 충분하면 `grant_search_tool.py`를 호출해 모니터링 후보를 탐색
- 결과가 있으면 `completed`로 상위 후보, 기관/키워드 기준, 출처를 반환
- 첨부문서 기반 `지원대상`, `지원내용`, `제출서류` 신호가 있으면 중요도를 높여 우선순위를 조정한다
- 결과가 없으면 모니터링 범위 재조정을 권하는 `completed` 응답을 반환

### 3. `funding_investment_policy_loan_guarantee`
- 핵심 입력이 부족하면 `needs_more_input`
- 입력이 충분하면 정책자금·보증 가능성을 사전 해석
- 실제 상품 확정이 아니라 사전 검토 성격이므로 `needs_expert_review`를 반환
- `finance_tax_cashflow_runway`로 handoff 가능하게 설계됨

### 4. `funding_investment_local_grant`
- 지역 정보가 없으면 `needs_more_input`
- 입력이 충분하면 `grant_search_tool.py` 결과 중 해당 지역의 비전국 사업만 추린다
- 결과가 있으면 `completed`로 지역 지원사업 상위 후보와 출처를 반환
- 결과가 없으면 지역 데이터 소스 확대 필요성을 설명하는 `completed` 응답을 반환

### 5. `funding_investment_rd_grant_navigation`
- 사업 내용, 기술 분야, 창업 단계 정보가 부족하면 `needs_more_input`
- `active_playbooks`와 기술 키워드를 바탕으로 R&D 적합성 신호를 판단한다
- SaaS/기술형 신호가 강하면 R&D 후보를 `completed`로 반환한다
- 기술형 신호가 약하면 일반 사업화 지원과 병행 검토를 권한다

### 6. `funding_investment_investor_pitch`
- 사업 내용, 투자 단계, 타깃 고객, traction 정보가 부족하면 `needs_more_input`
- `active_playbooks`, 투자 단계, 기초 지표를 바탕으로 우선 투자자 유형을 정리한다
- 플레이북 기준 투자 포인트를 `findings`에 반영한다
- 외부 투자자 DB 매칭은 아직 없고, 현재는 투자자 유형과 피치 방향 정리 중심이다

### 7. `funding_investment_valuation_termsheet`
- 투자 단계, 조달 금액, pre/post money, 창업자 지분 정보가 부족하면 `needs_more_input`
- 입력값 기준으로 투자자 지분율, 창업자 희석 영향, 옵션풀 반영 후 지분 변화를 해석한다
- 청산우선권, anti-dilution, board terms 같은 핵심 조항을 요약한다
- 실제 계약 문구와 법적 효력은 별도 검토가 필요하므로 기본 상태값은 `needs_expert_review`다

## 플레이북 반영 현황
현재 구현된 서브에이전트들은 `common.py`의 플레이북 힌트 로직을 통해 `active_playbooks`를 일부 반영한다.

- `grant_matching`
  업종별 우선 지원 형태와 우선 기관을 기본 검색 조건에 보정한다.
- `notice_monitoring`
  업종별 우선 키워드, 기관, 지원 카테고리를 기본 모니터링 조건에 보정한다.
- `policy_loan_guarantee`
  업종별 자금 해석 관점을 `findings`에 반영한다.
- `local_grant`
  업종별로 지역사업 적합성 메모를 응답에 반영한다.
- `rd_grant_navigation`
  `saas` 플레이북과 기술 키워드를 바탕으로 R&D/TIPS 적합성을 판단한다.
- `investor_pitch`
  업종별 투자 포인트와 우선 투자자 유형을 응답에 반영한다.
  `use_llm`이 활성화되면 피치 스토리라인 보강 코멘트를 추가한다.
- `valuation_termsheet`
  업종별 투자 포인트를 보조 기준으로 사용하면서 희석 해석과 텀시트 조항 요약을 제공한다.

## 도구 구현 상태
`tools/funding_investment/grant_search_tool.py`는 현재 다음을 제공한다.

- `GrantSearchQuery`: 검색 조건 정규화 모델
- `GrantProgram`: 지원사업 내부 표현 모델
- `build_grant_query()`: `request.inputs`를 검색 질의로 변환
- `search_grants()`: 샘플 카탈로그 탐색 및 결과 포맷 반환
- `score_grant_match()`: 지역, 기관, 지원유형, 단계, 키워드, 자금 범위 기준 점수화
- `GrantDataProvider` registry: `SampleGrantProvider`, `KStartupProvider`, `BizInfoProvider`, `RegionalPlatformProvider`
- `BizInfoAttachmentParser`: `pdf`, `hwpx`, `hwp` 첨부문서 텍스트 추출 및 섹션 구조화

현재 연동 상태:
- `KStartupProvider`
  공공데이터포털 기반 실연동. XML `<col name="...">` 응답 구조 매핑 완료.
- `BizInfoProvider`
  기업마당 웹 공고 목록/상세 크롤링 기반 실연동.
  첨부문서가 있으면 공고문형 파일을 우선 선택하고 `pdf`, `hwpx`, `hwp`를 파싱한다.
- `RegionalPlatformProvider`
  경기스타트업플랫폼과 서울창업허브 M+ 공개 소스 기반 실연동.
  경기는 메인 `지원사업현황` + 상세 공고를, 서울은 공개 목록 API + 상세 공고를 사용한다.
  기본적으로는 지역 요청(`서울`, `경기` 등)이 있을 때만 provider registry에 포함된다.
- `SampleGrantProvider`
  fallback 및 테스트용 샘플 카탈로그.

샘플 카탈로그에는 다음 유형의 예시 데이터가 들어 있다.
- K-Startup 예비창업패키지
- 소상공인 경영안정 지원사업
- TIPS 연계 R&D 프로그램
- 서울시 창업도약 지원사업
- 경기도 초기창업 성장지원

첨부문서 반영 현황:
- `BizInfoAttachmentParser`는 `support_target`, `support_details`, `submission_documents`, `exclusion_target`, `application_method`, `inquiry` 섹션을 구조화한다.
- `grant_matching`은 이 섹션을 이용해 지원대상/단계/키워드/제출서류 신호를 점수에 반영하고, 제외대상에 걸리면 매칭에서 제외할 수 있다.
- `notice_monitoring`은 첨부문서 기반 신호가 있는 공고를 더 높은 중요도로 우선 배치한다.

주의:
- `K-Startup`은 실연동 상태다.
- `BizInfo`도 웹 크롤링 + 첨부문서 파싱 기준으로 최신 공고를 반영한다.
- 지역 플랫폼은 현재 `경기스타트업플랫폼`, `서울창업허브 M+`까지 연결되었다.
- 다만 `hwp` 문서는 공고문이 아닌 신청서/양식만 첨부된 경우도 있어, 첨부파일 선택 품질과 섹션 인식 규칙은 계속 고도화가 필요하다.

## 범위와 책임
`funding_investment` 매니저는 창업자의 자금 조달 가능성을 해석하고, 적합한 지원사업·정책자금·투자 경로를 정리하며, 신청 또는 투자 준비의 우선순위를 제안한다.

이 도메인의 책임:
- 사용자 조건과 지원사업·정책자금·투자 경로의 적합성 판단
- 신청 가능성, 준비도, 리스크, 다음 액션 정리
- 투자 유치 초기 단계에서 피치 방향과 조건 해석 지원

이 도메인이 직접 하지 말아야 할 일:
- 조회 결과를 만든 것처럼 추정해서 답하지 않기
- 계산 로직을 LLM 추론만으로 처리하기
- 출처 없이 정책자금, 투자조건, 금융 판단을 확정하기
- 알림 발송, 저장, 외부 조회를 에이전트 내부 로직으로 직접 처리하기

## 공식 서브에이전트
아래 목록이 현재 구현 대상의 공식 범위다. 기준 소스는 `backend/app/agents/registry.py`다.

| 공식 ID | 이름 | 역할 |
|---|---|---|
| `funding_investment_grant_matching` | 정부지원사업 매칭 | K-Startup, BizInfo, 공공 지원사업과 사용자 조건 매칭 |
| `funding_investment_notice_monitoring` | 공고 모니터링·알림 | 신규 공고, 마감 임박 공고, 관심 키워드 기반 추적 |
| `funding_investment_policy_loan_guarantee` | 정책자금·보증 Advisor | 정책자금, 보증, 융자 대상 가능성 및 준비 항목 정리 |
| `funding_investment_rd_grant_navigation` | R&D Grant Navigator | 기술개발 과제, R&D 사업, TIPS류 적합성 정리 |
| `funding_investment_local_grant` | Local Grant | 지역 기반 지원사업과 지자체 자금 기회 정리 |
| `funding_investment_investor_pitch` | 투자자 매칭·피치 | VC, AC, 엔젤 대상 적합도와 피치 준비 방향 정리 |
| `funding_investment_valuation_termsheet` | 밸류에이션·텀시트 | 기업가치, 희석, 투자조건, 텀시트 리스크 해석 |

## 범위 밖이지만 추후 검토할 후보
- `funding_investment_investor_relations`

위 항목은 기존 초안 문서에는 있었지만 현재 공식 레지스트리에는 없다. 따라서 지금 당장 구현 대상으로 취급하지 않고, 필요 시 총괄과 협의 후 별도 반영 여부를 결정한다.

## 공통 구현 규칙
- 모든 응답은 `AgentRunResponse` 계약을 따라야 한다.
- `summary`, `findings`, `risks`, `next_actions`, `confidence`는 항상 포함한다.
- 금융·정책자금·투자 도메인이므로 `evidence`는 사실상 필수다.
- 확정할 수 없는 내용은 추정 또는 조건부 판단으로 표시한다.
- 고위험 판단은 `needs_expert_review` 또는 전문가 검토 권고를 포함한다.
- 계산이 필요한 경우 계산식, 입력값, 가정을 함께 보여준다.
- 업종 특화 판단이 필요한 경우 플레이북을 먼저 확인한다.

## 입력/출력 설계 현황
현재 단계는 "우선 구현 5개 에이전트 중 3개에 대한 상세 입력 키, 예시 요청, 기본 응답 방향까지 정리"된 상태다. 다만 아직 7개 전체 에이전트의 상세 계약이 모두 확정된 것은 아니다.

### 1. 정부지원사업 매칭
입력 초안:
- 사용자 ID
- 지역 정보
- 필요 자금 범위
- 창업 단계
- 업종 또는 아이템 설명

출력 초안:
- 매칭된 지원사업 목록
- 각 지원사업의 핵심 조건
- 신청 기한
- 추천 우선순위
- 준비해야 할 서류 또는 선행 액션

`request.inputs` 상세 키 초안:

| key | 타입 | 필수 | 설명 |
|---|---|---|---|
| `founder_type` | `str` | 선택 | 예: `예비창업자`, `개인사업자`, `법인` |
| `business_item` | `str` | 권장 | 창업 아이템 또는 서비스 설명 |
| `business_model` | `str` | 선택 | 수익 구조 또는 운영 방식 요약 |
| `industry_keywords` | `list[str]` | 선택 | 업종 분류가 애매할 때 검색 보조 키워드 |
| `target_region` | `str` | 권장 | 지원사업 탐색 기준 지역. 없으면 상위 `region` 사용 |
| `funding_needed_min` | `int` | 선택 | 필요한 최소 자금 |
| `funding_needed_max` | `int` | 선택 | 필요한 최대 자금 |
| `startup_stage_detail` | `str` | 선택 | 예: `아이디어`, `MVP`, `사업자등록 완료`, `매출 발생` |
| `team_size` | `int` | 선택 | 대표 포함 인원 수 |
| `has_corporation` | `bool` | 선택 | 법인 여부 |
| `has_revenue` | `bool` | 선택 | 매출 발생 여부 |
| `preferred_support_types` | `list[str]` | 선택 | 예: `보조금`, `사업화`, `바우처`, `멘토링` |
| `exclude_support_types` | `list[str]` | 선택 | 제외할 지원 형태 |
| `application_deadline_window_days` | `int` | 선택 | 마감일 필터 범위 |
| `documents_ready` | `list[str]` | 선택 | 보유 문서 예: 사업계획서, 법인등기부, 재무자료 |
| `search_limit` | `int` | 선택 | 반환 후보 수 제한 |

### 2. 공고 모니터링·알림
입력 초안:
- 사용자 ID
- 관심 공고 키워드
- 지역 또는 기관 범위
- 알림 주기

출력 초안:
- 최신 공고 목록
- 마감 임박 공고
- 사용자 적합도가 높은 공고 후보
- 다음 확인 시점 또는 알림 기준

`request.inputs` 상세 키 초안:

| key | 타입 | 필수 | 설명 |
|---|---|---|---|
| `monitor_keywords` | `list[str]` | 권장 | 공고 추적 키워드 |
| `target_region` | `str` | 선택 | 지역 제한이 있을 때 사용 |
| `target_agencies` | `list[str]` | 선택 | 예: `K-Startup`, `중기부`, `소진공`, `지자체` |
| `support_categories` | `list[str]` | 선택 | 예: `정책자금`, `R&D`, `사업화`, `보증` |
| `startup_stage_detail` | `str` | 선택 | 현재 창업 단계 |
| `alert_frequency` | `str` | 권장 | 예: `daily`, `weekly`, `deadline_only` |
| `deadline_threshold_days` | `int` | 선택 | 마감 임박 기준 일수 |
| `only_high_fit` | `bool` | 선택 | 적합도 높은 공고만 보고 싶은지 여부 |
| `exclude_closed` | `bool` | 선택 | 마감 공고 제외 여부 |
| `max_results` | `int` | 선택 | 반환 건수 제한 |
| `notification_channel` | `str` | 선택 | 예: `in_app`, `email`, `kakao` |
| `last_checked_at` | `str` | 선택 | 마지막 확인 시점. 중복 알림 방지용 |

### 3. 정책자금·보증 Advisor
입력 초안:
- 사용자 ID
- 사업 유형
- 사업자 상태
- 대출 또는 보증 필요 여부
- 필요 자금 규모

출력 초안:
- 추천 정책자금 또는 보증 상품
- 신청 가능성 판단 근거
- 준비 절차와 필요 자료
- 주의할 금융 리스크

`request.inputs` 상세 키 초안:

| key | 타입 | 필수 | 설명 |
|---|---|---|---|
| `founder_type` | `str` | 권장 | 예: `예비창업자`, `개인사업자`, `법인` |
| `business_item` | `str` | 권장 | 사업 내용 요약 |
| `business_age_months` | `int` | 선택 | 업력 개월 수 |
| `industry_keywords` | `list[str]` | 선택 | 업종 판별 및 상품 적합도 보조 |
| `target_region` | `str` | 선택 | 지역 요건 확인용 |
| `loan_purpose` | `str` | 권장 | 예: `운전자금`, `시설자금`, `브릿지자금` |
| `funding_needed_amount` | `int` | 권장 | 필요한 자금 총액 |
| `needs_guarantee` | `bool` | 선택 | 보증 필요 여부 |
| `annual_revenue` | `int` | 선택 | 최근 연매출 |
| `operating_profit` | `int` | 선택 | 최근 영업이익 또는 적자 규모 |
| `existing_loans` | `list[dict]` | 선택 | 기존 대출 현황 요약 |
| `credit_status_note` | `str` | 선택 | 대표 또는 회사 신용 관련 메모 |
| `collateral_available` | `bool` | 선택 | 담보 제공 가능 여부 |
| `tax_arrears` | `bool` | 선택 | 국세/지방세 체납 여부 |
| `documents_ready` | `list[str]` | 선택 | 재무제표, 부가세 신고서, 사업자등록증 등 |
| `needs_expert_review_focus` | `list[str]` | 선택 | 사용자가 특히 점검받고 싶은 항목 |

권장 최소 입력 조합:
- `founder_type`
- `business_item`
- `loan_purpose`
- `funding_needed_amount`

## 우선 구현 에이전트 상세 기준
이 섹션은 현재 우선 구현 중인 핵심 에이전트들의 요청 예시, 추가 입력 요구 조건, 기본 응답 방향을 정의한다.

### 1. `funding_investment_grant_matching`
예시 요청 JSON:

```json
{
  "request_id": "req_funding_001",
  "user_id": "user_001",
  "project_id": "project_001",
  "business_type": "카페",
  "stage": "idea",
  "region": "서울 마포구",
  "budget": 50000000,
  "active_playbooks": ["cafe"],
  "manager_id": "funding_investment",
  "agent_id": "funding_investment_grant_matching",
  "inputs": {
    "founder_type": "예비창업자",
    "business_item": "홍대 테이크아웃 특화 카페 창업",
    "business_model": "오프라인 매장 기반 음료 판매",
    "industry_keywords": ["카페", "외식", "소매"],
    "target_region": "서울",
    "funding_needed_min": 30000000,
    "funding_needed_max": 70000000,
    "startup_stage_detail": "사업계획 수립 중",
    "team_size": 2,
    "has_corporation": false,
    "has_revenue": false,
    "preferred_support_types": ["사업화", "보조금", "멘토링"],
    "documents_ready": ["사업계획서 초안"],
    "search_limit": 5
  },
  "constraints": {
    "must_cite_sources": true,
    "needs_expert_review": false,
    "language": "ko"
  }
}
```

`needs_more_input` 기준:
- `business_item`이 없고 `business_type`만으로도 지원사업 적합도 판단이 어려운 경우
- `founder_type`가 없어서 예비창업자/기창업자 구분이 불가능한 경우
- `target_region`과 상위 `region`이 모두 비어 있어 지역 사업 매칭이 어려운 경우
- 자금 필요 범위 정보가 전혀 없어 우선순위 추천이 어려운 경우

기본 응답 방향:
- 가능한 지원사업을 무조건 단정하지 말고 “조건상 우선 검토 후보”로 제시
- `findings`에는 매칭 사유, 신청 적합도, 준비도 부족 항목을 분리
- `risks`에는 자격 미충족 가능성, 마감 임박, 서류 미비 리스크 포함
- `handoff`는 필요 시 `document_report_business_plan_application`으로 연결

현재 구현 메모:
- 샘플 카탈로그 기반으로 실제 검색 결과를 반환하도록 연결됨
- 상태값은 입력 부족 시 `needs_more_input`, 검색 성공 시 `completed`
- 출처는 샘플 카탈로그의 `source_name`, `source_url`을 `evidence`에 매핑

### 2. `funding_investment_notice_monitoring`
예시 요청 JSON:

```json
{
  "request_id": "req_funding_002",
  "user_id": "user_001",
  "project_id": "project_001",
  "business_type": "SaaS",
  "stage": "mvp",
  "region": "서울 강남구",
  "budget": 80000000,
  "active_playbooks": ["saas"],
  "manager_id": "funding_investment",
  "agent_id": "funding_investment_notice_monitoring",
  "inputs": {
    "monitor_keywords": ["창업", "SaaS", "사업화", "TIPS"],
    "target_region": "전국",
    "target_agencies": ["K-Startup", "중기부", "창진원"],
    "support_categories": ["사업화", "R&D"],
    "startup_stage_detail": "MVP 출시 완료",
    "alert_frequency": "weekly",
    "deadline_threshold_days": 7,
    "only_high_fit": true,
    "exclude_closed": true,
    "max_results": 10,
    "notification_channel": "in_app"
  },
  "constraints": {
    "must_cite_sources": true,
    "needs_expert_review": false,
    "language": "ko"
  }
}
```

`needs_more_input` 기준:
- `monitor_keywords`가 비어 있고 기관/카테고리 조건도 없어 모니터링 범위가 너무 넓은 경우
- `alert_frequency`가 없어 알림 정책을 정할 수 없는 경우
- 사용자가 전국 기준인지 특정 지역 기준인지 판단할 수 없는 경우

기본 응답 방향:
- 현재 시점 공고 요약과 함께 “계속 추적할 조건”을 같이 반환
- `findings`에는 신규 공고, 마감 임박 공고, 적합도 높은 공고를 나눠서 정리
- `next_actions`에는 알림 주기 확정, 관심 기관 추가, 신청 준비 시작 같은 실행 항목 포함
- 외부 조회가 비활성 상태면 `blocked` 또는 제한된 더미 응답이 아니라 명시적 차단 상태를 반환

현재 구현 메모:
- 샘플 카탈로그 기반으로 모니터링 후보를 반환하도록 연결됨
- 기관(`target_agencies`), 지원 카테고리(`support_categories`), 키워드(`monitor_keywords`) 조건이 검색 도구에 반영됨
- 상태값은 입력 부족 시 `needs_more_input`, 검색 성공 시 `completed`

### 3. `funding_investment_policy_loan_guarantee`
예시 요청 JSON:

```json
{
  "request_id": "req_funding_003",
  "user_id": "user_001",
  "project_id": "project_001",
  "business_type": "온라인 쇼핑몰",
  "stage": "open_ready",
  "region": "경기 성남시",
  "budget": 100000000,
  "active_playbooks": ["ecommerce"],
  "manager_id": "funding_investment",
  "agent_id": "funding_investment_policy_loan_guarantee",
  "inputs": {
    "founder_type": "개인사업자",
    "business_item": "친환경 생활용품 온라인 쇼핑몰",
    "business_age_months": 8,
    "industry_keywords": ["이커머스", "소매", "생활용품"],
    "target_region": "경기",
    "loan_purpose": "운전자금",
    "funding_needed_amount": 50000000,
    "needs_guarantee": true,
    "annual_revenue": 120000000,
    "operating_profit": -10000000,
    "existing_loans": [
      {
        "type": "신용대출",
        "balance": 15000000,
        "monthly_payment": 450000
      }
    ],
    "credit_status_note": "연체 없음",
    "collateral_available": false,
    "tax_arrears": false,
    "documents_ready": ["사업자등록증", "부가세 신고서", "매출 자료"],
    "needs_expert_review_focus": ["보증 가능성", "상환 부담"]
  },
  "constraints": {
    "must_cite_sources": true,
    "needs_expert_review": true,
    "language": "ko"
  }
}
```

`needs_more_input` 기준:
- `founder_type`, `business_item`, `loan_purpose`, `funding_needed_amount` 중 핵심 값이 빠진 경우
- 사업자 상태나 업력 정보가 없어 정책자금 대상군을 좁히기 어려운 경우
- 기존 대출 또는 세금 체납 여부가 불명확해 리스크 판단이 어려운 경우

기본 응답 방향:
- 승인 가능 여부를 단정하지 말고 “조건상 검토 가능”, “추가 확인 필요”, “제한 가능성 높음” 수준으로 표현
- `findings`에는 자금 목적 적합성, 가능 후보 상품군, 준비도 부족 항목을 포함
- `risks`에는 상환 부담, 체납/신용, 기존 차입, 매출 변동 리스크를 반영
- `next_actions`에는 준비 서류 보강, 금융기관 상담, 전문가 검토 연결을 포함
- `handoff`는 필요 시 `finance_tax_cashflow_runway` 또는 `quality_evidence_source_freshness`로 연결

현재 구현 메모:
- 아직 실상품 조회는 연결하지 않았고 입력 기반 사전 해석 중심이다.
- 상태값은 입력 부족 시 `needs_more_input`, 입력 충족 시 `needs_expert_review`
- 내부 상태 메모를 `evidence`에 포함해 “실데이터 미연결”임을 명시한다

## 공통 `needs_more_input` 응답 템플릿
우선 구현 에이전트에서 입력이 부족할 때는 아래 방향으로 응답한다.

상태:
- `status = "needs_more_input"`

요약 규칙:
- 무엇을 하려 했는지
- 왜 지금 판단이 어려운지
- 어떤 입력이 추가되면 다음 단계로 갈 수 있는지

필수 포함 요소:
- `findings` 1개 이상
- `next_actions` 1개 이상
- `confidence.score`는 낮게 설정
- 금융 도메인이므로 가능하면 `evidence`는 빈 배열이더라도 이유가 summary 또는 confidence에 드러나야 함

권장 응답 형태:

```json
{
  "request_id": "same-as-request",
  "agent": "에이전트명",
  "status": "needs_more_input",
  "summary": "정확한 추천을 위해 핵심 입력이 더 필요합니다.",
  "findings": [
    {
      "title": "추가 입력 필요",
      "detail": "창업자 상태, 자금 목적, 지역 정보가 부족해 적합한 후보를 좁히기 어렵습니다.",
      "impact": "medium",
      "evidence_ids": []
    }
  ],
  "risks": [
    {
      "type": "finance",
      "level": "medium",
      "description": "입력이 부족한 상태에서 추천하면 부적합한 지원사업이나 상품을 안내할 수 있습니다.",
      "recommended_action": "핵심 입력값을 보완한 뒤 다시 실행합니다."
    }
  ],
  "next_actions": [
    {
      "title": "필수 입력값 보완",
      "owner": "user",
      "due_hint": "다음 응답",
      "priority": "P1"
    }
  ],
  "evidence": [],
  "confidence": {
    "score": 0.4,
    "reason": "사용자 조건이 충분히 구조화되지 않아 후보 판단의 정확도가 낮습니다."
  },
  "handoff": {
    "suggested_next_manager": "funding_investment",
    "suggested_next_agent": "현재 요청 agent_id",
    "reason": "필수 입력이 보완되면 같은 에이전트에서 다시 판단할 수 있습니다."
  }
}
```

### 4. R&D Grant Navigator
입력 초안:
- 사용자 ID
- 연구개발 분야
- 기술 성숙도 또는 TRL
- 팀 구성 또는 기술 역량

출력 초안:
- 적합한 R&D 사업 목록
- 신청 자격과 우대 조건
- 과제 준비 포인트
- 기술·사업화 측면 리스크

### 5. Local Grant
입력 초안:
- 사용자 ID
- 지역 정보
- 사업 규모
- 업종 또는 창업 유형

출력 초안:
- 지역별 지원사업 목록
- 신청 조건과 기한
- 지역 가점 또는 제한사항
- 우선 검토 순서

### 6. 투자자 매칭·피치
입력 초안:
- 사용자 ID
- 투자 유치 단계
- 필요 투자 금액
- 업종 또는 제품 유형
- 핵심 성장 지표 또는 traction

출력 초안:
- 적합한 투자자 유형
- 피치 핵심 메시지
- 보완이 필요한 자료
- 다음 연결 대상 문서 또는 액션

### 7. 밸류에이션·텀시트
입력 초안:
- 사용자 ID
- 현재 재무 데이터
- 예상 성장률
- 투자 희망 금액
- 제안받은 조건이 있다면 그 요약

출력 초안:
- 밸류에이션 해석
- 희석 영향 요약
- 텀시트 주요 조항 리스크
- 전문가 검토 필요 포인트

## 문서와 실제 구현의 차이
현재 파악된 차이는 아래와 같다.

- 문서 초안에는 `investor_relations`가 있었지만 공식 레지스트리에는 없다.
- `grant_matching`, `notice_monitoring` 설명은 원래 “도구 미연결 시 blocked” 관점이었지만 현재 코드는 샘플 카탈로그 기반 `completed` 응답까지 구현됐다.
- `grant_search_tool.py`는 더 이상 placeholder가 아니며, 실데이터 연동 + 샘플 fallback 제어 구조가 구현됐다.
- 테스트 파일도 추가되어 금융 도메인 최소 검증이 가능하다.

## 구현 우선순위
초기 구현은 전부 동시에 진행하기보다 아래 순서로 들어가는 것이 현실적이다.

이 순서를 추천하는 이유:
- 현재 공식 서브에이전트 7개가 모두 초기 구현 완료 상태다.
- 이후 작업은 “새 구현 추가”보다 “실데이터 연동, 응답 품질 고도화, 테스트 확장” 중심이 된다.

## 구현 단계 체크리스트
### 1단계. 입력/출력 스키마 정의
- [x] 서브에이전트별 개념적 입력/출력 초안 작성
- [x] `request.inputs` 세부 필드명 정의
- [x] 필수값/선택값 구분
- [x] 응답 필드와 `AgentRunResponse` 매핑 방향 정의
- [x] 우선 3개 에이전트 예시 요청 작성
- [ ] 7개 전체 에이전트 예시 요청/응답 작성

### 2단계. 도메인 매니저 구현
- [x] `backend/app/agents/domain_managers/funding_investment.py` 생성
- [x] `supported_agent_ids` 정의
- [x] `implemented_agent_ids` 정의
- [x] `run()` 분기 구조 구현
- [x] 미구현 서브에이전트 기본 응답 정책 정의
- [x] `valuation_termsheet` 세부 구현

### 3단계. 도구/API 연동
- [x] 지원사업 조회 도구 구조 정의
- [x] 공고 모니터링 입력 조건 정의
- [ ] 정책자금/보증 조회 데이터 소스 정의
- [ ] 지역 지원사업 조회 전략 정의
- [x] 외부 의존성 없을 때 샘플 카탈로그 기반 응답과 주의 문구 기준 정의
- [x] 실시간 외부 데이터 소스 연동

### 4단계. 테스트 및 검증
- [x] `backend/tests/test_funding_investment.py` 작성
- [x] 계약 응답 형식 검증
- [x] 구현된 서브에이전트 정상 응답 테스트
- [x] 미구현 서브에이전트 상태값 테스트
- [x] `runner.py` 등록 이후 런타임 테스트 보강
- [x] 모든 구현 서브에이전트 기본 테스트 추가

## 최근 검증 결과
- Python 3.11 가상환경: `startup/.venv`
- 문법 검사: `startup/.venv/bin/python -m compileall -q startup/backend/app startup/backend/tests` 통과
- 테스트:
  `startup/.venv/bin/python -m pytest -q startup/backend/tests/test_funding_investment.py startup/backend/tests/test_grant_providers.py startup/backend/tests/test_agent_runtime.py startup/backend/tests/test_registry.py`
- 최근 결과: `42 passed`

## 운영 전환 체크리스트
- [x] `ENABLE_SAMPLE_PROVIDER` 설정 추가
- [x] 기본 런타임 `.env`에서는 `ENABLE_SAMPLE_PROVIDER=false` 유지
- [x] 자동 테스트에서는 샘플 provider를 명시적으로 활성화
- [ ] 운영 전환 전 실제 배포 환경에서 `ENABLE_SAMPLE_PROVIDER=false` 재확인
- [ ] 운영 전환 전 `grant_matching` / `local_grant` / `notice_monitoring` 수동 검증 재실시
- [ ] 운영 전환 전 live 소스 장애 시 응답 문구가 샘플 없이도 자연스러운지 확인

## 관련 코드 위치
- `backend/app/agents/registry.py`
- `backend/app/agents/runner.py`
- `backend/app/agents/base.py`
- `backend/app/schemas/agent_contract.py`
- `backend/app/tools/grant_search_tool.py`
- `backend/tests/test_agent_runtime.py`
- `backend/tests/test_registry.py`

## 다음 작업 기준
이 문서 기준으로 현재 가장 먼저 해야 할 일은 다음 두 가지다.

1. `grant_search_tool.py`의 샘플 카탈로그를 실제 데이터 소스 어댑터 구조로 교체한다.
2. 투자자 DB 또는 운영사/VC 후보 소스 연동 방식을 설계한다.
3. 텀시트·정책자금 영역의 계산/해석 근거를 더 구조화하고 전문가 검토 흐름을 강화한다.

## 문서 관리 원칙
- 공식 ID는 반드시 `registry.py`를 기준으로 유지한다.
- 구현 범위가 바뀌면 먼저 이 문서와 레지스트리를 함께 확인한다.
- “아이디어 후보”와 “공식 구현 범위”를 같은 레벨로 섞어 쓰지 않는다.
- 실제 구현 상태가 바뀌면 체크리스트와 현재 기준 상태를 바로 업데이트한다.
