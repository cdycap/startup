# 문서·리포트 생성 도메인 작업 보고서 2026-05-07

## 목적
이 문서는 문서·리포트 생성 도메인에서 신규로 추가한 백엔드 작업 범위와 파일 구조를 정리한 보고용 문서다.
DB 조회, 파일 생성, 외부 공고 API 조회 없이 `/api/agents/run` 입력값만 사용해 `AgentRunResponse` JSON으로 문서 초안 구조를 반환한다.

## 작업 범위 요약

이번 작업은 `document_report` 매니저 소속 공식 서브에이전트 3개를 구현하는 작업이다.

| 에이전트 ID | 담당 기능 |
|---|---|
| `document_report_business_plan_application` | 사업계획서와 지원사업 신청서 항목별 답변 초안 생성 |
| `document_report_ir_pitch_deck` | 투자자용 피치덱 구조, 스토리라인, 예상 Q&A 대비 포인트 생성 |
| `document_report_final_onepager_qa` | 상담 결과를 최종 리포트, 원페이지, 예상 Q&A로 정리 |

새 에이전트 ID는 만들지 않았다. `docs/agent-registry.md`와 `backend/app/agents/registry.py`에 이미 정의된 공식 ID만 사용했다.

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
DocumentReportManager
  |
  v
문서·리포트 서브에이전트 실행 함수
  |
  v
backend/app/tools/document_report/*_tool.py
  |
  v
문서 구조, 초안 블록, 리스크, 내부 evidence 생성
  |
  v
AgentRunResponse 반환
```

## 중심 연결 프로그램

| 파일 | 역할 |
|---|---|
| `backend/app/agents/domain_managers/document_report.py` | `agent_id`에 따라 3개 문서·리포트 서브에이전트 실행 함수로 분기한다. |
| `backend/app/agents/runner.py` | `DocumentReportManager`를 `_MANAGERS`에 등록해 `/api/agents/run` 실행 경로에 연결한다. |

## 서브에이전트 프로그램

| 파일 | 연결 에이전트 | 역할 |
|---|---|---|
| `backend/app/agents/subagents/document_report/business_plan_application.py` | `document_report_business_plan_application` | 사업계획서·지원사업 신청서 목차와 항목별 답변 초안 생성 |
| `backend/app/agents/subagents/document_report/ir_pitch_deck.py` | `document_report_ir_pitch_deck` | IR Deck 슬라이드 구성, 피치 스토리라인, Q&A 대비 포인트 생성 |
| `backend/app/agents/subagents/document_report/final_onepager_qa.py` | `document_report_final_onepager_qa` | 최종 리포트 목차, 원페이지 블록, 예상 Q&A 생성 |
| `backend/app/agents/subagents/document_report/input_utils.py` | 공통 유틸 | 문자열, 문자열 목록, boolean 입력을 안정적으로 파싱 |

## 도구 프로그램

| 파일 | 연결 서브에이전트 | 주요 함수 | 역할 |
|---|---|---|---|
| `backend/app/tools/document_report/common.py` | 공통 | `DocumentReportEvidenceSource` | 내부 문서 evidence 소스 정의 |
| `backend/app/tools/document_report/business_plan_tool.py` | `business_plan_application.py` | `get_business_plan_profile()` | 사업계획서 목차, 답변 초안, 보강 리스크 생성 |
| `backend/app/tools/document_report/ir_pitch_tool.py` | `ir_pitch_deck.py` | `get_ir_pitch_profile()` | IR 슬라이드, 스토리라인, 투자자 Q&A 리스크 생성 |
| `backend/app/tools/document_report/final_report_tool.py` | `final_onepager_qa.py` | `get_final_report_profile()` | 최종 리포트, 원페이지, Q&A, 전문가 검토 분기 생성 |

## 응답 상태 기준

| 상태 | 의미 | 적용 예 |
|---|---|---|
| `completed` | 기본 입력이 충분하고 고위험 도메인이 없는 문서 구조화 완료 | 사업계획서 초안, IR 구조, 일반 최종 리포트 |
| `needs_more_input` | 문서 생성을 위한 핵심 입력 부족 | 사업명/문제/해결방안 없음, 상담 요약 없음 |
| `needs_expert_review` | 최종 리포트에 법무, 세무, 금융, 인허가 등 고위험 도메인이 포함됨 | `high_risk_domains` 입력이 있는 최종 리포트 |

## 명시적으로 하지 않은 것

```text
DB 조회
DB 저장
docx/pdf/pptx 실제 파일 생성
외부 지원사업 공고 API 조회
문서 템플릿 저장소 연결
```

현재 구현은 문서 초안 구조와 문안을 `AgentRunResponse` JSON으로 반환한다.

## 테스트 프로그램

| 파일 | 테스트 목적 |
|---|---|
| `backend/tests/test_document_report.py` | `DocumentReportManager` 직접 호출로 계약 응답, 정상/입력부족/고위험 분기 검증 |
| `backend/tests/test_document_report_operational.py` | 문자열 목록 입력, 고위험 도메인 파싱, 내부 evidence 연결 검증 |
| `backend/tests/test_document_report_runtime.py` | `/api/agents/registry`, `/api/agents/run` 경유 실행 검증 |

## 검증 명령

```bash
.venv/bin/python -m pytest -q backend/tests/test_document_report.py backend/tests/test_document_report_operational.py backend/tests/test_document_report_runtime.py
.venv/bin/python -m compileall -q backend/app backend/tests
./scripts/check.sh
```
