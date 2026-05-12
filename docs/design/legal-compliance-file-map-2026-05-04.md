# 법무 도메인 작업 파일 맵 2026-05-04

## 목적

이 문서는 지금까지 법무 도메인 백엔드 작업에서 생성·수정·검증한 파일의 위치와 역할을 이관용으로 정리한 문서다.
다른 문서나 다른 작업자에게 내용을 옮길 때는 이 문서를 기준으로 파일 순서와 설명을 맞춘다.

## 전체 흐름

```text
1. API 진입
   POST /api/agents/run

2. 도메인 매니저
   backend/app/agents/domain_managers/legal_compliance.py

3. 법무 서브에이전트
   backend/app/agents/subagents/legal_compliance/*.py

4. 도구/출처 프로필 계층
   backend/app/tools/legal_compliance/*_tool.py

5. 응답 반환
   AgentRunResponse

6. 테스트 검증
   backend/tests/test_agent_runtime.py
   backend/tests/test_external_api_clients.py
   backend/tests/test_legal_compliance.py
   backend/tests/test_legal_compliance_operational.py
```

## 읽고 옮길 순서

### 1. 보고서와 파일 맵

| 순서 | 파일 | 설명 |
|---:|---|---|
| 1 | `docs/design/legal-compliance-domain-work-report-2026-05-04.md` | 작업 배경, 완료 범위, API 스모크 테스트, 다음 작업 가이드가 들어 있는 메인 보고서 |
| 2 | `docs/design/legal-compliance-file-map-2026-05-04.md` | 파일 위치와 역할을 순서대로 정리한 현재 문서 |

### 2. 실행 연결부

| 순서 | 파일 | 설명 |
|---:|---|---|
| 3 | `backend/app/agents/domain_managers/legal_compliance.py` | 법무 도메인 매니저. `agent_id`를 보고 7개 법무 서브에이전트 실행 함수로 분기한다. |

주의:
공통 설정 파일인 `backend/app/core/config.py`는 충돌 방지를 위해 최종 전달 대상에서 제외했다.
법무 외부 API 설정은 `backend/app/tools/legal_compliance/law_config.py`에서만 읽는다.

연결되는 에이전트 ID:

```text
legal_compliance_permit_check
legal_compliance_business_registration
legal_compliance_privacy_pipa
legal_compliance_terms_policy
legal_compliance_contract_review
legal_compliance_ip_check
legal_compliance_articles_shareholder_agreement
```

### 3. 법무 서브에이전트

| 순서 | 파일 | 연결 에이전트 | 설명 |
|---:|---|---|---|
| 4 | `backend/app/agents/subagents/legal_compliance/permit_check.py` | `legal_compliance_permit_check` | 업종별 인허가, 신고, 허가 필요 여부를 점검한다. 기존 1차 완료 기준으로 참고한 핵심 패턴 파일이다. |
| 5 | `backend/app/agents/subagents/legal_compliance/business_registration.py` | `legal_compliance_business_registration` | 개인/법인 사업자등록, 업종코드, 사업자 상태 확인 흐름을 담당한다. |
| 6 | `backend/app/agents/subagents/legal_compliance/privacy_pipa.py` | `legal_compliance_privacy_pipa` | 개인정보 처리, 민감정보, 위탁, 국외이전, 개인정보보호법 리스크를 점검한다. |
| 7 | `backend/app/agents/subagents/legal_compliance/terms_policy.py` | `legal_compliance_terms_policy` | 약관, 환불, 구독, 배송, 전자상거래 정책을 점검한다. 이번 작업에서 보강한 파일이다. |
| 8 | `backend/app/agents/subagents/legal_compliance/contract_review.py` | `legal_compliance_contract_review` | 계약 유형, 계약 원문/요약, 해지 조항, 책임 조항, 금전 조건 리스크를 점검한다. 이번 작업에서 보강한 파일이다. |
| 9 | `backend/app/agents/subagents/legal_compliance/ip_check.py` | `legal_compliance_ip_check` | 상표, 로고, 기술 주장, 외부 콘텐츠, 외주 산출물 권리 리스크를 점검한다. 이번 작업에서 보강한 파일이다. |
| 10 | `backend/app/agents/subagents/legal_compliance/articles_shareholder_agreement.py` | `legal_compliance_articles_shareholder_agreement` | 정관, 주주계약, 지분, 의사결정, 투자자, 스톡옵션 조건을 점검한다. 이번 작업에서 보강한 파일이다. |
| 11 | `backend/app/agents/subagents/legal_compliance/input_utils.py` | 공통 유틸 | 문자열 boolean, 숫자 입력 등을 안정적으로 파싱한다. 운영 수준 입력 방어를 위해 추가했다. |
| 11-1 | `backend/app/agents/subagents/legal_compliance/review_notice.py` | 공통 유틸 | 법무 응답의 confidence 문구에 법률 자문/확정 판단이 아닌 사전 점검이며 최종 확인이 필요하다는 사용자 노출 문구를 일관되게 붙인다. |

## 서브에이전트별 실행 구조

### 인허가 점검

```text
legal_compliance.py
  -> permit_check.py
  -> permit_check_tool.py
  -> 업종/지역/영업방식 기준 인허가 점검
  -> 공식 출처 evidence 포함 응답
```

### 사업자등록 점검

```text
legal_compliance.py
  -> business_registration.py
  -> business_code_tool.py
  -> 사업자 유형/업종코드/등록 상태 점검
  -> 공식 출처 evidence 포함 응답
```

### 개인정보 점검

```text
legal_compliance.py
  -> privacy_pipa.py
  -> privacy_compliance_tool.py
  -> 개인정보 처리/위탁/국외이전/민감정보 점검
  -> 고위험이면 needs_expert_review
```

### 약관 정책 점검

```text
legal_compliance.py
  -> terms_policy.py
  -> terms_policy_tool.py
  -> 약관/환불/구독/배송/전자상거래 정책 점검
  -> 고위험이면 needs_expert_review
```

### 계약서 검토

```text
legal_compliance.py
  -> contract_review.py
  -> contract_review_tool.py
  -> 계약 유형/원문/해지/책임/금전 조건 점검
  -> 고위험이면 needs_expert_review
```

### 지식재산 점검

```text
legal_compliance.py
  -> ip_check.py
  -> ip_check_tool.py
  -> 상표/로고/기술 주장/외부 콘텐츠/외주 산출물 점검
  -> 고위험이면 needs_expert_review
```

### 정관·주주계약 점검

```text
legal_compliance.py
  -> articles_shareholder_agreement.py
  -> articles_shareholder_tool.py
  -> 지분/의사결정/퇴사/투자자/스톡옵션 조건 점검
  -> 고위험이면 needs_expert_review
```

## 도구 계층 파일

도구 계층은 두 단계로 나눈다.

```text
backend/app/tools/
  -> 여러 도메인에서 공통으로 쓸 수 있는 외부 API 클라이언트

backend/app/tools/legal_compliance/
  -> 법무 도메인 전용 규칙, 공식 출처 프로필, 법무 판단 보조 로직
```

`subagents/legal_compliance/`에는 에이전트 실행 흐름과 응답 조립만 둔다.
법령·기관 출처, 업종 기준, 외부 조회 보조 로직은 `tools/legal_compliance/`에서 관리한다.

### 이번 작업에서 신규 생성한 도구

| 순서 | 파일 | 연결 서브에이전트 | 설명 |
|---:|---|---|---|
| 12 | `backend/app/tools/legal_compliance/terms_policy_tool.py` | `terms_policy.py` | 약관법, 전자상거래법, 소비자분쟁해결기준, 공정거래위원회 표준약관 등 공식 출처 프로필을 제공한다. |
| 13 | `backend/app/tools/legal_compliance/contract_review_tool.py` | `contract_review.py` | 민법, 상가건물 임대차보호법, 하도급법, 영업비밀보호법, 표준계약서 출처 프로필을 제공한다. |
| 14 | `backend/app/tools/legal_compliance/ip_check_tool.py` | `ip_check.py` | KIPRIS, 상표법, 특허법, 저작권법, 영업비밀보호법, 한국저작권위원회 출처 프로필과 조건부 상표 조회 보조 로직을 제공한다. |
| 15 | `backend/app/tools/legal_compliance/articles_shareholder_tool.py` | `articles_shareholder_agreement.py` | 상법, 벤처투자 촉진법, 온라인 법인설립시스템 출처 프로필을 제공한다. |
| 15-1 | `backend/app/tools/legal_compliance/law_reference_tool.py` | `terms_policy.py`, `contract_review.py`, `articles_shareholder_agreement.py` | 국가법령정보 OPEN API 검색 결과를 법무 evidence note로 보강한다. |

### 기존 도구 중 연결된 파일

| 순서 | 파일 | 연결 서브에이전트 | 설명 |
|---:|---|---|---|
| 16 | `backend/app/tools/legal_compliance/permit_check_tool.py` | `permit_check.py` | 업종별 인허가, 신고, 허가 관련 기준과 공식 출처를 제공한다. |
| 17 | `backend/app/tools/legal_compliance/business_code_tool.py` | `business_registration.py` | 사업자등록, 업종코드, 국세청/홈택스 관련 기준과 공식 출처를 제공한다. |
| 18 | `backend/app/tools/legal_compliance/privacy_compliance_tool.py` | `privacy_pipa.py` | 개인정보보호법, 개인정보보호위원회, KISA 등 개인정보 컴플라이언스 출처를 제공한다. |
| 18-1 | `backend/app/tools/legal_compliance/law_config.py` | 공통 API 클라이언트 | `PUBLIC_DATA_SERVICE_KEY`, `LAW_OPEN_API_OC`, `KIPRIS_TRADEMARK_SERVICE_KEY`를 법무 도메인 전용 설정으로 읽는다. 공통 `core/config.py`와 분리했다. |

## 테스트 파일

| 순서 | 파일 | 설명 |
|---:|---|---|
| 19 | `backend/tests/test_agent_runtime.py` | `/api/agents/run` 경유 실행을 검증한다. 정상, 입력 부족, 전문가 검토 응답 경로를 확인한다. |
| 20 | `backend/tests/test_external_api_clients.py` | 외부 API 클라이언트와 법무 조회 tool의 mock 응답 처리를 검증한다. 국세청, 행안부 localdata, 국가법령정보 성공/실패/빈 결과를 확인한다. |
| 21 | `backend/tests/test_legal_compliance.py` | `LegalComplianceManager`를 직접 호출해 법무 서브에이전트 응답 계약, evidence, source_url, evidence_ids 매칭을 검증한다. |
| 22 | `backend/tests/test_legal_compliance_operational.py` | 운영 수준 세부 케이스를 검증한다. 문자열 boolean, 잘못된 숫자 입력, 허용 공식 도메인, 개별 고위험 조건을 확인한다. |

## 외부 API 확인 상태

| API | 환경변수 | 현재 상태 | 다음 작업 |
|---|---|---|---|
| 국가법령정보 OPEN API | `LAW_OPEN_API_OC` | 상법 검색과 본문 조회 성공 | 약관·계약·정관 tool에 조건부 연결 완료. `verify_law_references=true` 입력 시 조회 |
| 국세청 사업자등록정보 API | `PUBLIC_DATA_SERVICE_KEY` | 상태조회 성공 | `business_registration`에 조건부 연결 완료. `business_registration_number` 입력 시 조회 |
| 행안부 통신판매업 조회 API | `PUBLIC_DATA_SERVICE_KEY` | `ecommerce_businesses/info` 호출 성공 | `permit_check`에 조건부 연결 완료. `business_name`/`store_name` 입력 시 조회. 정상영업 외 상태는 후속확인으로 분기 |
| 행안부 휴게음식점 조회 API | `PUBLIC_DATA_SERVICE_KEY` | `rest_cafes/info` HTTP 200 정상 확인 | `permit_check`에 조건부 연결 완료. `business_name`/`store_name` 입력 시 조회. 폐업/휴업/취소 등은 전문가검토로 분기 |
| 행안부 미용업 조회 API | `PUBLIC_DATA_SERVICE_KEY` | `beauty_salons/info` HTTP 200 정상 확인 | `permit_check`에 조건부 연결 완료. `business_name`/`store_name` 입력 시 조회. 정상영업 미확정 상태는 재확인 필요 |
| KIPRIS 상표 검색 API | `KIPRIS_TRADEMARK_SERVICE_KEY` 또는 `PUBLIC_DATA_SERVICE_KEY` | 현재 키로 `SERVICE KEY IS NOT REGISTERED ERROR` 확인 | `ip_check`에 조건부 연결 완료. `verify_trademark_search=true` 입력 시 조회 시도. 상품 신청/승인 필요 |

주의:

```text
API 키는 문서, 로그, 테스트 출력에 남기지 않는다.
현재 문서에는 환경변수명만 기록한다.
```

## 외부 API 연동 구현 완료 파일

외부 API 실제 연동을 위해 아래 공통 클라이언트와 테스트 파일을 구현했다.

| 순서 | 파일 | 설명 |
|---:|---|---|
| 23 | `backend/app/tools/public_data_client.py` | 공공데이터포털 공통 클라이언트. 국세청, 행안부 API 호출과 오류 처리를 담당한다. |
| 24 | `backend/app/tools/law_open_api_client.py` | 국가법령정보 OPEN API 클라이언트. 법령 검색과 본문 조회를 담당한다. |
| 25 | `backend/app/tools/kipris_trademark_client.py` | KIPRIS 상표 검색 XML 응답을 파싱한다. 현재는 `getWordSearch` 형태의 상표 단어 검색을 담당한다. |
| 26 | `scripts/legal_compliance_smoke.py` | 실제 외부 API 연결을 단위 테스트와 분리해 검증한다. 기본 smoke는 승인된 국가법령정보/공공데이터 API만 실행하고, KIPRIS는 `--include-kipris` 옵션으로 별도 실행한다. |
| 27 | `scripts/legal_compliance_source_check.py` | 법무 evidence source URL의 형식, 허용 도메인, 실제 HTTP 접근성을 운영 검증으로 확인한다. |
| 28 | `backend/tests/test_external_api_clients.py` | 외부 API 클라이언트의 성공/401/403/timeout/빈 결과/mock 응답 테스트를 담당한다. 공공데이터, 국가법령정보, KIPRIS 클라이언트 테스트를 포함한다. |

## 검증 명령

전체 검사:

```bash
./scripts/check.sh
```

법무 도메인과 외부 API 클라이언트 빠른 검사:

```bash
.venv/bin/python -m pytest -q backend/tests/test_external_api_clients.py backend/tests/test_agent_runtime.py backend/tests/test_legal_compliance.py backend/tests/test_legal_compliance_operational.py
```

현재 기대 결과:

```text
./scripts/check.sh -> 모든 검사 통과, quick test 110 passed
법무 도메인과 외부 API 클라이언트 빠른 검사 -> 109 passed
```

운영 출처 URL 점검:

```bash
.venv/bin/python scripts/legal_compliance_source_check.py
.venv/bin/python scripts/legal_compliance_source_check.py --live
```

현재 결과:

```text
정적 점검 -> source checks: 53 pass, 0 warn, 0 fail
실제 HTTP 점검 -> source checks: 49 pass, 4 warn, 0 fail
```

남은 WARN은 고유 URL 3개이며, fallback으로는 HTTP 200이 확인되어 URL 교체 대상이 아니다.

## 이관 시 요약 문구

```text
법무 도메인 백엔드 1차 보강은 완료됐다.
7개 법무 서브에이전트가 실행 가능하며, 공식 출처 evidence와 전문가 검토 분기,
입력 방어 테스트가 추가됐다.
법률 자문이나 확정 판단이 아닌 공식 출처 기반 사전 점검이라는 공통 사용자 노출 문구가 confidence reason에 포함된다.
국세청 사업자등록 상태조회는 사업자등록번호 입력 시 조건부로 연결되어 있다.
행안부 통신판매업, 휴게음식점, 미용업 조회는 사업장명 입력 시 permit_check에서 조건부로 연결되어 있다.
행안부 localdata 조회 결과는 정상영업이면 일반 완료, 폐업/휴업/취소 등 비정상 상태면 전문가검토와 재확인 액션으로 분기한다.
KIPRIS 상표 검색은 ip_check에서 `verify_trademark_search=true` 입력 시 조건부로 호출된다.
현재 키는 KIPRIS 상표 검색 서비스에 등록되지 않아 `SERVICE KEY IS NOT REGISTERED ERROR`가 확인됐으며, 서비스 신청/승인 후 재검증이 필요하다.
사용자 화면에서 현재 확인된 신청 후보는 `지식재산처_KIPRISPlus_상표 출원 속보_REST API`이며, KIPRISPlus 관리자 승인 대기 상태다.
```
