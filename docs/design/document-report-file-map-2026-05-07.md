# 문서·리포트 생성 도메인 작업 파일 맵 2026-05-07

## 목적

이 문서는 문서·리포트 생성 도메인 백엔드 작업에서 생성·수정한 파일의 위치와 역할을 이관용으로 정리한 문서다.
다른 문서나 다른 작업자에게 내용을 옮길 때는 이 문서를 기준으로 파일 순서와 설명을 맞춘다.

## 전체 흐름

```text
1. API 진입
   POST /api/agents/run

2. 도메인 매니저
   backend/app/agents/domain_managers/document_report.py

3. 문서·리포트 서브에이전트
   backend/app/agents/subagents/document_report/*.py

4. 도구/프로필 계층
   backend/app/tools/document_report/*_tool.py

5. 응답 반환
   AgentRunResponse

6. 테스트 검증
   backend/tests/test_document_report.py
   backend/tests/test_document_report_operational.py
   backend/tests/test_document_report_runtime.py
```

## 읽고 옮길 순서

### 1. 보고서와 파일 맵

| 순서 | 파일 | 설명 |
|---:|---|---|
| 1 | `docs/design/document-report-domain-work-report-2026-05-07.md` | 작업 배경, 완료 범위, API 검증, 다음 작업 가이드가 들어 있는 메인 보고서 |
| 2 | `docs/design/document-report-file-map-2026-05-07.md` | 파일 위치와 역할을 순서대로 정리한 현재 문서 |

### 2. 실행 연결부

| 순서 | 파일 | 설명 |
|---:|---|---|
| 3 | `backend/app/agents/domain_managers/document_report.py` | 문서·리포트 도메인 매니저. `agent_id`를 보고 3개 서브에이전트 실행 함수로 분기한다. |
| 4 | `backend/app/agents/runner.py` | `DocumentReportManager`를 API 실행 경로에 등록한다. |

연결되는 에이전트 ID:

```text
document_report_business_plan_application
document_report_ir_pitch_deck
document_report_final_onepager_qa
```

### 3. 문서·리포트 서브에이전트

| 순서 | 파일 | 연결 에이전트 | 설명 |
|---:|---|---|---|
| 5 | `backend/app/agents/subagents/document_report/business_plan_application.py` | `document_report_business_plan_application` | 사업계획서와 지원사업 신청서 목차, 항목별 답변 초안, 보강 리스크를 생성한다. |
| 6 | `backend/app/agents/subagents/document_report/ir_pitch_deck.py` | `document_report_ir_pitch_deck` | IR Deck 슬라이드 구성, 피치 스토리라인, 투자자 Q&A 대비 포인트를 생성한다. |
| 7 | `backend/app/agents/subagents/document_report/final_onepager_qa.py` | `document_report_final_onepager_qa` | 최종 리포트 목차, 원페이지 블록, 예상 Q&A와 전문가 검토 분기를 생성한다. |
| 8 | `backend/app/agents/subagents/document_report/input_utils.py` | 공통 유틸 | 문자열, 문자열 목록, boolean 입력을 안정적으로 파싱한다. |
| 9 | `backend/app/agents/subagents/document_report/__init__.py` | 패키지 | 문서·리포트 서브에이전트 패키지 표식이다. |

## 서브에이전트별 실행 구조

### 사업계획서·지원사업 신청서

```text
document_report.py
  -> business_plan_application.py
  -> business_plan_tool.py
  -> 문서 목차, 답변 초안, 보강 리스크 생성
  -> 내부 evidence 포함 응답
```

### IR Deck·Pitch 자료

```text
document_report.py
  -> ir_pitch_deck.py
  -> ir_pitch_tool.py
  -> 슬라이드 구성, 스토리라인, 투자자 Q&A 대비 포인트 생성
  -> finance 리스크 포함 응답
```

### 최종 리포트·원페이지·Q&A

```text
document_report.py
  -> final_onepager_qa.py
  -> final_report_tool.py
  -> 최종 리포트 목차, 원페이지 블록, Q&A 생성
  -> 고위험 도메인이 있으면 needs_expert_review
```

## 도구 계층 파일

`subagents/document_report/`에는 에이전트 실행 흐름과 응답 조립만 둔다.
문서 구조 프로필, evidence 소스, 리스크 노트는 `tools/document_report/`에서 관리한다.

| 순서 | 파일 | 연결 서브에이전트 | 설명 |
|---:|---|---|---|
| 10 | `backend/app/tools/document_report/common.py` | 공통 | 내부 문서 evidence 소스와 전문가 검토 evidence 소스를 정의한다. |
| 11 | `backend/app/tools/document_report/business_plan_tool.py` | `business_plan_application.py` | 사업계획서 목차, 답변 초안, 보강 리스크를 생성한다. |
| 12 | `backend/app/tools/document_report/ir_pitch_tool.py` | `ir_pitch_deck.py` | IR 슬라이드 구성, 스토리라인, 투자자 Q&A 대비 포인트를 생성한다. |
| 13 | `backend/app/tools/document_report/final_report_tool.py` | `final_onepager_qa.py` | 최종 리포트 구조와 고위험 전문가 검토 분기를 생성한다. |
| 14 | `backend/app/tools/document_report/__init__.py` | 패키지 | 문서·리포트 도구 패키지 표식이다. |

## 테스트 파일

| 순서 | 파일 | 설명 |
|---:|---|---|
| 15 | `backend/tests/test_document_report.py` | `DocumentReportManager`를 직접 호출해 응답 계약, evidence, 고위험 분기를 검증한다. |
| 16 | `backend/tests/test_document_report_operational.py` | 문자열 목록 입력, 고위험 도메인 파싱, 내부 evidence 연결을 검증한다. |
| 17 | `backend/tests/test_document_report_runtime.py` | `/api/agents/registry`, `/api/agents/run` 경유 실행을 검증한다. |

## 검증 명령

```bash
.venv/bin/python -m pytest -q backend/tests/test_document_report.py backend/tests/test_document_report_operational.py backend/tests/test_document_report_runtime.py
.venv/bin/python -m compileall -q backend/app backend/tests
./scripts/check.sh
```
