---
name: orchestrator
description: 아이디어를 받아 파이프라인을 순차 실행하는 총괄 컨트롤러. 매 Phase 전환 시 error-learning, garbage-cleanup, doc-sync를 자동 실행. 아이디어 기반 자동 개발 시 사용.
disable-model-invocation: true
user-invocable: true
allowed-tools: Bash(bash scripts/*) Read Grep Glob
argument-hint: "[아이디어 설명]"
---

# 파이프라인 오케스트레이터

아이디어: $ARGUMENTS

## 실행 전 필수 확인
1. `.agents/checks/failure-patterns.md` 읽기 — 기존 실패 패턴 숙지
2. `.agents/context/project-overview.md` 읽기 — 프로젝트 맥락 확인
3. `.agents/rules/safety-boundary.md` 읽기 — 안전 경계 확인

## 전체 재시도 한도 (무한루프 방지)
- 파이프라인 1회 실행 내 **총 되돌림 최대 5회**. 초과 시 즉시 중단 + 사용자 보고.
- 재시도 카운터는 파이프라인 시작 시 0으로 초기화.

## 환경 초기화 (Step 0)
- 프로젝트 루트에 `backend/`, `frontend/` 디렉터리 생성
- `backend/` 내에 `python -m venv .venv` 실행 (Python 3.11 필수)
- 가상환경 활성화 후 기본 의존성 설치

## 파이프라인 실행 순서

### Step 1: 아이디어 구조화
`/idea-intake $ARGUMENTS` 실행하여 아이디어를 구조화된 문서로 변환.
- 출력: `.agents/ideas/backlog.md`에 새 항목 추가

### Step 2: 리서치
`/research` 실행하여 실현 가능성을 조사.
- 실현가능성 점수 2 이하 → 사용자에게 보고 후 **즉시 중단**
- 출력: `docs/design/research-report.md`

### Step 3: 계획 수립 + UI 설계
`/planning` 실행하여 Phase 기반 로드맵 생성.
- 프론트엔드가 포함된 경우 `docs/design/ui-spec.md`도 함께 생성
- Phase 순서: 환경설정 → 백엔드 API → 프론트엔드 레이아웃 → 프론트엔드 연동 → 통합 테스트
- 출력: `docs/product/roadmap.md`, `docs/design/ui-spec.md`

### Step 4: 계획 검증 (필수 게이트 — 절대 스킵 금지)
`/verification` 실행.
- PASS → Step 5로 진행
- PASS WITH CONDITIONS → **조건을 roadmap.md에 반영한 뒤** Step 5로 진행
- FAIL → Step 3(planning)으로 되돌림. **재시도 카운터 +1**
  - 2회 연속 FAIL 시 → 사용자에게 구체적 실패 사유 보고 후 중단

### Step 5: 개발 (Phase별 반복)
각 Phase에 대해 직접 코드를 구현한다.
- 구현 전 `.agents/checks/failure-patterns.md` 확인 필수
- 코드는 반드시 `backend/` 또는 `frontend/` 하위에만 생성
- FastAPI 앱 생성 시 CORSMiddleware 필수 포함

**각 Phase 완료 시 전환 프로토콜 (필수):**
1. 사용자에게 Phase 테스트 실행 알림 → **승인 후** 테스트 실행
2. `/error-learning` — 실패 패턴 캡처 (실패 없으면 "패턴 없음" 기록)
3. `/garbage-cleanup` — 미사용 코드 정리
4. `/doc-sync` — 로드맵 상태 갱신 + CLAUDE.md 작업 로그 추가
5. 메모리 업데이트 — auto memory 시스템에 주요 결정/발견사항 저장
6. 다음 Phase로 이동

- Phase 실패 시 → `/error-learning` 호출 → 1회 재시도. **재시도 카운터 +1**
- 2회 연속 실패 시 → 사용자에게 보고 후 중단

### Step 6: 코드 리뷰 (필수 게이트 — 절대 스킵 금지)
`/code-review` 실행.
- APPROVED → Step 7로 진행
- CHANGES_REQUESTED → Step 5(해당 Phase)로 되돌림. **재시도 카운터 +1** (최대 2회)
- REJECTED → Step 3(planning)으로 되돌림. **재시도 카운터 +1** (최대 1회)

### Step 7: 최종 통합 테스트 (사용자 승인 필수)
사용자에게 알린 후 `/testing` 실행.
- PASS → Step 8로 진행
- FAIL → `/error-learning` 호출 → Step 5(해당 Phase)로 되돌림. **재시도 카운터 +1**

### Step 8: 최종 정리
1. `/doc-sync` — CLAUDE.md, 로드맵, API 문서 최종 동기화
2. `/error-learning` — 세션 전체 실패 패턴 요약 + 에스컬레이션 판단
3. 메모리 최종 업데이트

## 파이프라인 완료
모든 Step이 성공하면 사용자에게 전체 요약 보고:
- 생성/수정된 파일 목록
- 통과한 테스트 수
- 새로 발견된 실패 패턴 (있다면)
- 재시도 횟수 (0이면 "클린 실행")
- 로드맵 상태 (완료된 Phase 수 / 전체)
- 다음 단계 제안
