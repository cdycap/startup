# 법무 도메인 작업 보고서 2026-05-04

## 목적
이 문서는 법무·인허가·컴플라이언스 도메인에서 2026-05-04에 작업한 내용을 파일 기준으로 정리한 보고용 문서다.
기존 공통 설계 문서와 운영 문서의 혼선을 피하기 위해 별도 신규 문서로 작성한다.

## 작업 범위 요약

이번 작업은 법무 도메인 7개 서브에이전트 중 기존 1차 완료 상태였던 3개를 기준 패턴으로 삼아, 남은 4개 서브에이전트를 같은 품질 기준으로 보강하는 작업이었다.

보강한 4개 서브에이전트:

| 에이전트 ID | 담당 기능 |
|---|---|
| `legal_compliance_terms_policy` | 약관, 환불, 구독, 배송 정책 점검 |
| `legal_compliance_contract_review` | 계약서 유형, 해지, 책임, 원문/요약 점검 |
| `legal_compliance_ip_check` | 상표, 로고, 콘텐츠, 기술 주장, 외주 산출물 권리 점검 |
| `legal_compliance_articles_shareholder_agreement` | 정관, 주주계약, 지분, 의사결정, 투자자 조건 점검 |

기존 완료 기준으로 참고한 3개 서브에이전트:

| 에이전트 ID | 참고한 구현 기준 |
|---|---|
| `legal_compliance_permit_check` | 공식 출처 프로필, 고위험 분기, evidence 매칭 |
| `legal_compliance_business_registration` | 도구 계층 분리, 공식 URL 연결, 전문가 검토 분기 |
| `legal_compliance_privacy_pipa` | 조건별 출처 추가, 고위험 개인정보 분기 |

## 전체 실행 흐름

```text
사용자 또는 프론트엔드
  |
  v
POST /api/agents/run
  |
  v
backend/app/agents/runner.py
  |
  v
LegalComplianceManager
  |
  v
법무 서브에이전트 실행 함수
  |
  v
backend/app/tools/*_tool.py
  |
  v
공식 출처 URL, 체크 항목, 위험 문구 프로필 생성
  |
  v
AgentRunResponse 반환
  |
  v
테스트에서 status, evidence, source_url, evidence_ids 매칭 검증
```

## 중심 연결 프로그램

### 1. 도메인 매니저

| 파일 | 역할 |
|---|---|
| `backend/app/agents/domain_managers/legal_compliance.py` | 법무 도메인의 실행 분기 담당. `agent_id`에 따라 7개 서브에이전트 실행 함수로 연결한다. |

이 파일은 다음 실행 함수를 호출한다.

```text
run_business_registration()
run_articles_shareholder_agreement()
run_ip_check()
run_contract_review()
run_terms_policy()
run_privacy_pipa()
run_permit_check()
```

### 2. 서브에이전트 프로그램

| 파일 | 연결 에이전트 | 이번 작업 여부 | 역할 |
|---|---|---:|---|
| `backend/app/agents/subagents/legal_compliance/terms_policy.py` | `legal_compliance_terms_policy` | 신규 보강 | 약관, 환불정책, 전자상거래, 구독, 배송 정책을 점검하고 응답 계약으로 변환 |
| `backend/app/agents/subagents/legal_compliance/contract_review.py` | `legal_compliance_contract_review` | 신규 보강 | 계약 유형, 원문/요약, 해지 조항, 손해배상·책임 조항을 점검 |
| `backend/app/agents/subagents/legal_compliance/ip_check.py` | `legal_compliance_ip_check` | 신규 보강 | 브랜드, 로고, 기술 주장, 외부 콘텐츠, 외주 산출물 권리 리스크를 점검 |
| `backend/app/agents/subagents/legal_compliance/articles_shareholder_agreement.py` | `legal_compliance_articles_shareholder_agreement` | 신규 보강 | 공동창업, 지분율, 의사결정, 퇴사, 투자자, 스톡옵션 조건을 점검 |
| `backend/app/agents/subagents/legal_compliance/permit_check.py` | `legal_compliance_permit_check` | 기존 완료 참고 | 인허가 체크 기준 패턴 |
| `backend/app/agents/subagents/legal_compliance/business_registration.py` | `legal_compliance_business_registration` | 기존 완료 참고 | 사업자등록·법인설립 기준 패턴 |
| `backend/app/agents/subagents/legal_compliance/privacy_pipa.py` | `legal_compliance_privacy_pipa` | 기존 완료 참고 | 개인정보·PIPA 기준 패턴 |
| `backend/app/agents/subagents/legal_compliance/review_notice.py` | 법무 공통 | 신규 추가 | 법무 응답이 법률 자문이나 확정 판단이 아닌 사전 점검임을 confidence 문구에 공통 반영 |

## 신규 생성한 도구 프로그램

이번 작업에서 새로 생성한 도구 계층 파일은 법무 전용 프로필 도구와 공통 외부 API 클라이언트로 나뉜다.

| 신규 파일 | 연결 서브에이전트 | 주요 함수 | 역할 |
|---|---|---|---|
| `backend/app/tools/legal_compliance/terms_policy_tool.py` | `terms_policy.py` | `get_terms_policy_profile()` | 약관법, 전자상거래법, 소비자분쟁해결기준, 공정거래위원회 표준약관 출처 제공 |
| `backend/app/tools/legal_compliance/contract_review_tool.py` | `contract_review.py` | `get_contract_review_profile()` | 민법, 상가건물 임대차보호법, 하도급법, 영업비밀보호법, 표준계약서 출처 제공 |
| `backend/app/tools/legal_compliance/ip_check_tool.py` | `ip_check.py` | `get_ip_check_profile()` | KIPRIS, 상표법, 특허법, 저작권법, 영업비밀보호법 출처 제공 |
| `backend/app/tools/legal_compliance/articles_shareholder_tool.py` | `articles_shareholder_agreement.py` | `get_articles_shareholder_profile()` | 상법, 벤처투자 촉진법, 온라인 법인설립시스템 출처 제공 |
| `backend/app/tools/legal_compliance/law_config.py` | 공통 API 클라이언트 | `legal_compliance_settings` | 공통 `core/config.py`와 충돌하지 않도록 법무 외부 API 키만 별도 관리 |
| `backend/app/tools/kipris_trademark_client.py` | `ip_check.py` | `search_word()` | KIPRIS 상표 검색 XML 응답 파싱. `verify_trademark_search=true`일 때 조건부 사용 |
| `scripts/legal_compliance_smoke.py` | 운영 검증 | `main()` | 실제 외부 API smoke test를 단위 테스트와 분리해 실행 |

기존 참고 도구:

| 기존 파일 | 연결 서브에이전트 |
|---|---|
| `backend/app/tools/legal_compliance/permit_check_tool.py` | `permit_check.py` |
| `backend/app/tools/legal_compliance/business_code_tool.py` | `business_registration.py` |
| `backend/app/tools/legal_compliance/privacy_compliance_tool.py` | `privacy_pipa.py` |

## 서브에이전트별 처리 흐름

### 1. 약관 에이전트

```text
terms_policy.py
  -> service_type, refund_policy, subscription_enabled, delivery_required 입력 확인
  -> terms_policy_tool.get_terms_policy_profile()
  -> 약관·환불·구독·배송 정책 체크 항목 생성
  -> 고위험이면 needs_expert_review
  -> 공식 출처 evidence 포함 응답 반환
```

주요 공식 출처:

| 출처 | 용도 |
|---|---|
| 국가법령정보센터 약관의 규제에 관한 법률 | 약관 기본 리스크 |
| 국가법령정보센터 전자상거래법 | 온라인 판매, 청약철회, 사업자 고지 |
| 국가법령정보센터 소비자분쟁해결기준 | 환불, 교환, 분쟁 기준 |
| 공정거래위원회 표준약관 | 업종별 표준약관 참고 |

### 2. 계약서 에이전트

```text
contract_review.py
  -> contract_type, contract_text/summary, termination_clause, liability_clause 입력 확인
  -> contract_review_tool.get_contract_review_profile()
  -> 계약 유형별 필수 조항과 누락 조항 확인
  -> 원문 부재, 금전 조건, 핵심 조항 누락이면 needs_expert_review
  -> 공식 출처 evidence 포함 응답 반환
```

주요 공식 출처:

| 출처 | 용도 |
|---|---|
| 국가법령정보센터 민법 | 계약, 해제, 손해배상 일반 기준 |
| 국가법령정보센터 상가건물 임대차보호법 | 임대차 계약 |
| 국가법령정보센터 하도급거래 공정화에 관한 법률 | 외주, 용역, 공급 계약 |
| 국가법령정보센터 부정경쟁방지 및 영업비밀보호에 관한 법률 | NDA, 영업비밀 |
| 공정거래위원회 표준계약서 | 유형별 표준계약서 참고 |

### 3. IP 체크 에이전트

```text
ip_check.py
  -> brand_name, product_name, has_logo, technology_claim 입력 확인
  -> ip_check_tool.get_ip_check_profile()
  -> 상표, 로고, 특허, 저작권, 외주 산출물 권리 체크
  -> 로고, 기술 주장, 외부 콘텐츠, 외주 산출물이 있으면 needs_expert_review
  -> 공식 출처 evidence 포함 응답 반환
```

주요 공식 출처:

| 출처 | 용도 |
|---|---|
| KIPRIS | 상표, 특허, 디자인 선행검색 |
| 국가법령정보센터 상표법 | 상표 등록·침해 |
| 국가법령정보센터 특허법 | 기술 아이디어·특허 |
| 국가법령정보센터 저작권법 | 콘텐츠·외주 산출물 권리 |
| 한국저작권위원회 | 저작권 상담·등록 자료 |

### 4. 정관·주주계약 에이전트

```text
articles_shareholder_agreement.py
  -> founder_count, equity_split, investors, vesting, decision_rule 입력 확인
  -> articles_shareholder_tool.get_articles_shareholder_profile()
  -> 지분, 의사결정, 퇴사, 투자자 권리, 스톡옵션 조건 점검
  -> 지분 미정, 의사결정 기준 부재, 투자자 포함이면 needs_expert_review
  -> 공식 출처 evidence 포함 응답 반환
```

주요 공식 출처:

| 출처 | 용도 |
|---|---|
| 국가법령정보센터 상법 | 정관, 주식회사, 주주총회, 이사회 |
| 국가법령정보센터 벤처투자 촉진에 관한 법률 | 투자자 조건 |
| 온라인 법인설립시스템 | 법인설립 절차, 정관, 설립 유의사항 |

## 응답 상태 기준

| 상태 | 의미 | 적용 예 |
|---|---|---|
| `completed` | 기본 입력이 충분하고 고위험 조건이 없는 1차 점검 완료 | 브랜드명만 있는 IP 선행조사 |
| `needs_more_input` | 필수 입력 부족 | 계약 유형 없음, 브랜드명 없음, 서비스 유형 없음 |
| `needs_expert_review` | 법무·계약·IP·지분상 고위험 조건 존재 | 구독/배송 정책, 계약 원문 부재, 기술 주장, 투자자 포함 |

## 테스트 프로그램

| 파일 | 테스트 목적 |
|---|---|
| `backend/tests/test_legal_compliance.py` | `LegalComplianceManager`를 직접 호출해 계약 응답과 공식 출처 매칭 검증 |
| `backend/tests/test_agent_runtime.py` | `/api/agents/run` API 경유로 정상, 입력부족, 전문가검토 경로 검증 |
| `backend/tests/test_legal_compliance_operational.py` | 운영 수준 입력 방어, 출처 도메인, 개별 고위험 조건 검증 |

이번 작업에서 추가한 테스트 기준:

```text
1. 응답이 AgentRunResponse 계약을 지키는지 확인
2. 정상 또는 전문가검토 응답에 evidence가 있는지 확인
3. evidence.source_url이 빈 문자열이 아닌지 확인
4. findings[].evidence_ids가 실제 evidence[].id와 매칭되는지 확인
5. 고위험 케이스에는 expert owner 액션이 포함되는지 확인
```

추가 운영 테스트 기준:

```text
1. 공식 출처 URL이 허용 도메인인지 확인
2. "false", "true" 같은 문자열 boolean 입력이 오동작하지 않는지 확인
3. founder_count="abc" 같은 잘못된 숫자 입력이 500 오류로 이어지지 않는지 확인
4. 고위험 조건을 하나씩 켰을 때 needs_expert_review가 발생하는지 확인
5. needs_expert_review 응답에는 expert 담당 next_action이 포함되는지 확인
```

## 검증 결과

실행한 명령:

```bash
.venv/bin/python -m pytest -q backend/tests/test_agent_runtime.py backend/tests/test_legal_compliance.py
```

결과:

```text
40 passed
```

운영 테스트 포함 실행:

```bash
.venv/bin/python -m pytest -q backend/tests/test_external_api_clients.py backend/tests/test_agent_runtime.py backend/tests/test_legal_compliance.py backend/tests/test_legal_compliance_operational.py
```

결과:

```text
109 passed
```

실행한 전체 검사:

```bash
./scripts/check.sh
```

결과:

```text
format check 통과
lint 통과
type check 통과
quick test 110 passed
모든 검사 통과
```

## 현재 완료 상태

```text
법무 7개 서브에이전트
  -> /api/agents/run 실행 가능
  -> 정상/입력부족/전문가검토 경로 1차 검증
  -> 정상/전문가검토 응답에 공식 source_url 포함
  -> findings.evidence_ids와 evidence.id 매칭 검증
  -> 행안부 localdata 정상영업/폐업/휴업/취소 상태 분기 반영
  -> 법률 자문/확정 판단이 아닌 사전 점검이라는 공통 사용자 노출 문구 반영
```

## 아직 남은 백엔드 작업

이번 작업은 백엔드 1차 보강이다. 프론트엔드 입력 화면은 별도 담당 범위로 두고, 운영 완성으로 보려면 백엔드 기준으로 아래 작업이 남아 있다.

| 우선순위 | 남은 작업 |
|---:|---|
| 1 | KIPRIS 상표 검색 API 상품 신청/승인 후 `--include-kipris` smoke test 재실행 |
| 2 | `scripts/legal_compliance_source_check.py --live` WARN 4건 운영 전 수동 확인 |
| 3 | 운영 전 `needs_expert_review` 실제 화면 문구와 프론트 표시 위치 최종 확인 |

## API 연동 지원 사항

현재 국가법령정보와 공공데이터포털 인증값은 `.env` 기준으로 확보됐다. 추가 운영 보강 시 아래 항목을 기준으로 관리한다.

| 영역 | 필요한 지원 | 비고 |
|---|---|---|
| 법령·행정규칙 조회 | 국가법령정보 공동활용 OPEN API 인증값 `OC` | 확보 완료. `.env`의 `LAW_OPEN_API_OC`로 관리 |
| 사업자등록 상태·진위 확인 | 공공데이터포털 국세청 사업자등록정보 API 서비스키 | 확보 완료. `.env`의 `PUBLIC_DATA_SERVICE_KEY`로 관리 |
| 상표·특허·디자인 선행검색 | KIPRISPlus 또는 공공데이터포털 KIPRIS 상표 검색 API 신청 | 현재 키로 KIPRIS smoke 실행 시 `SERVICE KEY IS NOT REGISTERED ERROR` 확인 |
| 인허가·업종별 민원 조회 | 대상 업종과 지역 우선순위 확정 | 통신판매업, 휴게음식점, 미용업은 1차 연결 완료 |
| 운영 환경 | API 키를 넣을 환경변수명과 배포 환경 비밀값 관리 방식 | 예: `.env`, 서버 secret, CI secret 등 |
| 테스트 데이터 | 실제 API 호출 테스트에 사용할 샘플 사업자번호, 상표명, 업종, 지역 | 운영 데이터나 개인정보가 섞이지 않은 테스트용 값 필요 |

추가 API 연동 우선순위는 다음 순서가 현실적이다.

```text
1. KIPRISPlus 상표 검색 API 상품 신청/승인
2. `scripts/legal_compliance_smoke.py --include-kipris` 재검증
3. `scripts/legal_compliance_source_check.py --live` WARN URL 수동 확인
4. 업종별 인허가 API 추가 확장
```

## 국가법령정보 API 스모크 테스트

2026-05-04에 `.env`의 `LAW_OPEN_API_OC` 값을 사용해 국가법령정보 OPEN API 연결을 확인했다.

테스트한 API:

| API | 요청 대상 | 결과 |
|---|---|---|
| 법령 목록 조회 | `lawSearch.do`, `target=law`, `type=JSON`, `query=상법` | HTTP 200, JSON 응답 확인 |
| 법령 목록 조회 | `display=100` 추가 후 정확한 `상법` 항목 확인 | `법령ID=001702`, 소관부처 `법무부`, 시행일자 `20260306` 확인 |
| 법령 본문 조회 | `lawService.do`, `target=law`, `type=JSON`, `ID=001702` | HTTP 200, `상법` 본문 JSON 응답 확인 |

확인된 응답:

```text
목록 조회 totalCnt=56
상법 법령ID=001702
상법 시행일자=20260306
본문 조회 조문 수=1308
```

참고:

```text
국가법령정보 API는 간헐적으로 연결 실패가 발생할 수 있어 smoke 스크립트에 재시도 옵션을 둔다.
현재 httpx 기반 클라이언트와 curl --http1.1 방식 모두 정상 응답을 확인했다.
```

## 공공데이터 API 스모크 테스트

2026-05-04에 `.env`의 `PUBLIC_DATA_SERVICE_KEY` 값을 사용해 공공데이터포털 신청 API의 실제 응답을 확인했다.
인증키 값은 문서에 기록하지 않는다.

테스트한 API:

| API | 공공데이터포털 서비스 | 호출 결과 | 판단 |
|---|---|---|---|
| 국세청 사업자등록 상태조회 | `국세청_사업자등록정보 진위확인 및 상태조회 서비스` | HTTP 200, `status_code=OK`, 테스트 사업자번호 1건 응답 | 인증키와 API 권한 정상 |
| 행안부 통신판매업 조회 | `행정안전부_생활_통신판매업 조회서비스` | HTTP 200, `resultCode=0`, `resultMsg=정상`, `totalCount=3018127` | 인증키와 API 권한 정상 |
| 행안부 휴게음식점 조회 | `행정안전부_식품_휴게음식점 조회서비스` | HTTP 200, `resultCode=0`, `resultMsg=정상`, `totalCount=634214` | reference_docs URL 목록 기준 호출 정상 |
| 행안부 미용업 조회 | `행정안전부_생활_미용업 조회서비스` | HTTP 200, `resultCode=0`, `resultMsg=정상`, `totalCount=451960` | reference_docs URL 목록 기준 호출 정상 |

확인한 행안부 gateway URL:

| 서비스 | gateway URL |
|---|---|
| 통신판매업 | `http://apis.data.go.kr/1741000/ecommerce_businesses/info` |
| 휴게음식점 | `http://apis.data.go.kr/1741000/rest_cafes/info` |
| 미용업 | `http://apis.data.go.kr/1741000/beauty_salons/info` |

`reference_docs/붙임2. 공공데이터포털 지방행정 인허가정보 API 호출 URL 목록.xlsx` 기준으로 세 서비스의 공식 호출 URL을 재확인했다.
해당 문서 기준 URL은 `http://apis.data.go.kr/1741000/{service}/info` 형식이며, 이 기준으로 재호출한 결과 휴게음식점과 미용업도 정상 응답을 받았다.

승인 상태 확인 후 재검증:

```text
2026-05-04 reference_docs 확인 후 재호출 결과
- 휴게음식점: HTTP 200, resultCode=0, totalCount=634214
- 미용업: HTTP 200, resultCode=0, totalCount=451960
- 통신판매업: HTTP 200, resultCode=0, totalCount=3018127

판단:
PUBLIC_DATA_SERVICE_KEY와 세 서비스 호출 권한은 정상이다.
백엔드 localdata 클라이언트는 reference_docs의 URL 목록에 맞춰 `http://apis.data.go.kr/1741000`을 base URL로 사용한다.
```

## 외부 API Smoke Test 스크립트

실제 외부 API 호출은 단위 테스트와 분리해 아래 스크립트로 실행한다.
이 스크립트는 `.env`를 읽지만 인증키 값은 출력하지 않는다.

```bash
.venv/bin/python scripts/legal_compliance_smoke.py
```

2026-05-04 실행 결과:

```text
국가법령정보 법령 검색 PASS
국가법령정보 법령 본문 PASS
국세청 사업자등록 상태조회 PASS
행안부 통신판매업 조회 PASS
행안부 휴게음식점 조회 PASS
행안부 미용업 조회 PASS
```

KIPRIS 상표 검색 API는 서비스 신청/승인 후 별도 옵션으로 확인한다.

```bash
.venv/bin/python scripts/legal_compliance_smoke.py --include-kipris
```

현재 KIPRIS 별도 smoke 결과:

```text
KIPRIS 상표 검색 FAIL
resultCode=30
resultMsg=SERVICE KEY IS NOT REGISTERED ERROR.
```

판단:
현재 `PUBLIC_DATA_SERVICE_KEY`는 KIPRIS 상표 검색 서비스에 등록되지 않은 상태다.
KIPRIS 상표 검색을 운영 검증에 포함하려면 해당 상품 신청/승인 후 `KIPRIS_TRADEMARK_SERVICE_KEY` 또는 같은 공공데이터 인증키 권한을 재확인해야 한다.

KIPRISPlus 신청 상태:

| 구분 | 확인한 명칭/상품 | 비고 |
|---|---|---|
| 사용자 화면에서 확인한 국내 후보 | `지식재산처_KIPRISPlus_상표 출원 속보_REST API` | 관리자 승인 필요. 승인 후 실제 endpoint와 응답 필드 기준으로 코드 재검증 |
| 사용자 화면에서 확인한 해외 후보 | `지식재산처_KIPRISPlus_해외상표_REST API` | 국내 상표 선행검색 우선순위가 아니므로 보류 |

주의:
이전에 언급된 공공데이터포털 상세 페이지는 현재 사용자 환경에서 페이지 없음으로 확인되어 신청 대상으로 사용하지 않는다.
KIPRISPlus는 관리자 승인 후 제공되는 실제 서비스 URL과 명세를 기준으로 최종 조정한다.

## 공식 출처 URL 점검

공식 출처 URL 점검은 단위 테스트와 분리해 아래 스크립트로 실행한다.

정적 점검:

```bash
.venv/bin/python scripts/legal_compliance_source_check.py
```

확인 항목:

```text
1. URL 형식
2. 허용 공식 도메인 여부
3. 법무 도구 프로필에 포함된 evidence source 전체 수집
```

2026-05-04 실행 결과:

```text
source checks: 53 pass, 0 warn, 0 fail
```

실제 HTTP 접근성 점검:

```bash
.venv/bin/python scripts/legal_compliance_source_check.py --live
```

2026-05-04 실행 결과:

```text
source checks: 49 pass, 4 warn, 0 fail
```

판단:
실제 접근성 점검의 WARN 4건은 404가 아니라 `ConnectError`로 분류됐다.
브라우저 User-Agent와 TLS fallback으로는 HTTP 200이 확인되므로 URL 교체 대상은 아니며, 운영 전 수동 확인 대상에 포함한다.

남은 WARN URL:

```text
https://www.ftc.go.kr/www/index.do?key=3057
https://www.privacy.go.kr/front/main/main.do
https://www.privacy.go.kr/front/wcp/spl/splRptInfo.do
```

중복 evidence 때문에 WARN 항목은 4건이지만 고유 URL은 3개다.

사용자 마이페이지 endpoint 표기 대조:

```text
휴게음식점 마이페이지 표기:
- End Point: https://apis.data.go.kr/1741000/rest_cafes
- reference_docs 기준 상세 기능 경로는 http://apis.data.go.kr/1741000/rest_cafes/info
- 현재 HTTP 200 정상 응답 확인
- 공식 Swagger host도 apis.data.go.kr/1741000/rest_cafes 이므로 endpoint 표기는 맞다.

미용업 마이페이지 표기:
- End Point: https://apis.data.go.kr/1741000/ecommerce_businesses
- 해당 endpoint는 HTTP 200이지만 통신판매업 데이터를 반환한다.
- reference_docs 및 공식 Swagger 기준 미용업 host는 apis.data.go.kr/1741000/beauty_salons 이다.
- 현재 http://apis.data.go.kr/1741000/beauty_salons/info 호출은 HTTP 200 정상 응답 확인

판단:
미용업 화면에 ecommerce_businesses가 표시된다면 미용업 API가 아니라 통신판매업 endpoint가 연결된 상태로 보인다.
실제 백엔드 연동은 reference_docs 기준 beauty_salons/info를 사용한다.
```

다음 확인 필요:

```text
1. 공공데이터포털 마이페이지에 미용업 endpoint가 ecommerce_businesses로 표시되는 문제는 포털 표기 오류 가능성이 있으므로 별도 문의
2. 실제 API 호출은 단위 테스트와 분리된 smoke test 또는 수동 검증 명령으로 관리
3. 운영 전 공식 출처 URL 최신성 확인 절차 추가
```

## 보고 시 표현 기준

보고 문구는 다음처럼 정리하는 것이 안전하다.

```text
법무 도메인 7개 서브에이전트의 백엔드 1차 보강을 완료했다.
남은 4개 서브에이전트에 대해 공식 출처 프로필, evidence 매칭,
입력부족/정상/전문가검토 상태 분기, API 경유 테스트를 추가했다.
현재는 내부 규칙 프로필 기반 사전 점검 단계이며,
운영 전에는 실제 기관 조회와 최신 법령 검증이 추가로 필요하다.
```

## 다음 작업 인수인계 가이드

다음 세션은 이 문서를 진입점으로 삼아 시작한다.
기존 공통 문서, 설계 원본 문서, 팀 공통 브리프는 승인 없이 수정하지 않는다.

### 1. 시작 시 먼저 확인할 파일

```text
docs/design/legal-compliance-domain-work-report-2026-05-04.md
backend/app/agents/domain_managers/legal_compliance.py
backend/app/agents/subagents/legal_compliance/
backend/app/tools/
backend/tests/test_legal_compliance.py
backend/tests/test_legal_compliance_operational.py
backend/tests/test_agent_runtime.py
.env
```

### 2. 현재 기준 정상 확인 명령

```bash
./scripts/check.sh
```

기대 결과:

```text
format check 통과
lint 통과
type check 통과
quick test 110 passed
모든 검사 통과
```

법무 도메인만 빠르게 확인할 때:

```bash
.venv/bin/python -m pytest -q backend/tests/test_external_api_clients.py backend/tests/test_agent_runtime.py backend/tests/test_legal_compliance.py backend/tests/test_legal_compliance_operational.py
```

기대 결과:

```text
109 passed
```

### 3. 다음 작업 추천 순서

```text
1. 국가법령정보 조회가 필요한 요청에는 `verify_law_references=true` 입력을 사용한다.
2. KIPRIS 상표 조회가 필요한 요청에는 `verify_trademark_search=true` 입력을 사용한다.
3. 실제 API 호출은 `scripts/legal_compliance_smoke.py`로 분리한다.
4. 단위 테스트는 mock/fake 응답으로 구성한다.
5. legal_compliance_* 서브에이전트에는 API 결과를 직접 붙이지 말고 tool 계층 결과만 주입한다.
6. 공식 출처 URL 최신성 확인 절차를 운영 전 검증 항목으로 분리한다.
```

### 4. 바로 이어서 할 백엔드 구현 단위

현재 구현된 백엔드 외부 API 클라이언트 공통 구조는 아래와 같다.

구현한 파일:

```text
backend/app/tools/public_data_client.py
backend/app/tools/law_open_api_client.py
backend/app/tools/kipris_trademark_client.py
backend/app/tools/legal_compliance/law_reference_tool.py
backend/tests/test_external_api_clients.py
scripts/legal_compliance_smoke.py
scripts/legal_compliance_source_check.py
```

법무 도메인 전용 규칙·출처 프로필 도구는 공통 API 클라이언트와 섞지 않고 아래 패키지에서 관리한다.

```text
backend/app/tools/legal_compliance/
```

추천 환경변수:

```text
LAW_OPEN_API_OC
PUBLIC_DATA_SERVICE_KEY
```

처리해야 할 공통 실패 케이스:

```text
1. 환경변수 누락
2. HTTP 401 Unauthorized
3. HTTP 403 Forbidden
4. HTTP 429 또는 트래픽 초과
5. HTTP 5xx
6. 연결 timeout
7. JSON/XML 파싱 실패
8. 정상 응답이지만 결과 0건
```

### 5. 현재 API별 이어받기 상태

| API | 현재 상태 | 다음 액션 |
|---|---|---|
| 국가법령정보 | `LAW_OPEN_API_OC`로 상법 검색/본문 조회 성공 | 약관·계약·정관 tool에 조건부 연결 완료. `verify_law_references=true` 입력 시 조회 |
| 국세청 사업자등록 상태조회 | `PUBLIC_DATA_SERVICE_KEY`로 상태조회 성공 | `business_registration`에 조건부 연결 완료. `business_registration_number` 입력 시 조회 |
| 행안부 통신판매업 조회 | `ecommerce_businesses/info` 성공 | `permit_check`에 조건부 연결 완료. `business_name`/`store_name` 입력 시 조회. 정상영업 외 상태는 후속확인 |
| 행안부 휴게음식점 조회 | `rest_cafes/info` HTTP 200 정상 확인 | `permit_check`에 조건부 연결 완료. `business_name`/`store_name` 입력 시 조회. 폐업/휴업/취소 등은 전문가검토 |
| 행안부 미용업 조회 | `beauty_salons/info` HTTP 200 정상 확인. 마이페이지 표기 endpoint는 통신판매업으로 보임 | `permit_check`에 조건부 연결 완료. `business_name`/`store_name` 입력 시 조회. 정상영업 미확정 상태는 재확인 필요 |
| KIPRIS 상표 검색 | 현재 키로 `SERVICE KEY IS NOT REGISTERED ERROR` 확인 | `ip_check`에 조건부 연결 완료. `verify_trademark_search=true` 입력 시 조회 시도. 서비스 신청/승인 필요 |

### 6. 공공데이터포털 문의 후 재검증 명령

인증키는 `.env`에서 읽고 출력하지 않는다.

```bash
bash -lc 'set -a; . ./.env; set +a; curl -sS --http1.1 -G "http://apis.data.go.kr/1741000/rest_cafes/info" --data-urlencode "serviceKey=${PUBLIC_DATA_SERVICE_KEY}" --data-urlencode "pageNo=1" --data-urlencode "numOfRows=1" --data-urlencode "returnType=JSON"'
```

```bash
bash -lc 'set -a; . ./.env; set +a; curl -sS --http1.1 -G "http://apis.data.go.kr/1741000/beauty_salons/info" --data-urlencode "serviceKey=${PUBLIC_DATA_SERVICE_KEY}" --data-urlencode "pageNo=1" --data-urlencode "numOfRows=1" --data-urlencode "returnType=JSON"'
```

정상화 기준:

```text
HTTP 200
response.header.resultCode = 0
response.header.resultMsg = 정상
response.body.totalCount 존재
```

### 7. 작업 시 주의 사항

```text
1. 기존 공통 문서는 승인 없이 수정하지 않는다.
2. API 키는 문서, 테스트 출력, 로그에 남기지 않는다.
3. 법무 도메인은 MVP 종료 범위가 아니라 실제 API 테스트로 계속 보강해야 한다.
4. 법령·세무·인허가 판단은 공식 출처와 전문가 검토 필요 여부를 응답에 남긴다.
5. 외부 API 장애가 사용자 응답 전체 실패로 이어지지 않도록 fallback 상태를 설계한다.
```
