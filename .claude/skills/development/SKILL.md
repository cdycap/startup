---
name: development
description: 검증된 계획(로드맵)에 따라 Phase별 코드를 구현. failure-patterns.md를 반드시 사전 확인. 코드 구현이나 기능 개발 시 사용.
user-invocable: true
allowed-tools: Read Glob Grep Edit Write Bash
argument-hint: "[구현할 Phase 또는 작업 설명]"
---

# 코드 구현

구현 대상: $ARGUMENTS

## 구현 전 필수 확인
1. `.agents/checks/failure-patterns.md` 읽기 — **절대 생략 금지**
2. `.agents/workflows/feature-workflow.md` 읽기 — 워크플로우 확인
3. `.agents/rules/coding-rules.md` 읽기 — 코딩 규칙 확인
4. `docs/product/roadmap.md` 읽기 — 현재 Phase 확인

## 환경 확인
- `backend/.venv` 가상환경이 존재하는지 확인. 없으면 생성 (`python -m venv .venv`)
- 패키지 설치는 항상 `python -m pip install` 사용 (bare `pip` 금지)
- Python 3.11 확인

## 디렉터리 규칙
- 백엔드 코드: `backend/` 하위에만 생성
- 프론트엔드 코드: `frontend/` 하위에만 생성
- 프로젝트 루트에 소스코드 파일 생성 금지

## 구현 프로세스

### Phase별 순차 구현
1. 현재 Phase의 목표와 통과 기준 확인
2. 관련 기존 코드 탐색 (재사용 우선)
3. 최소 변경으로 구현
4. PostToolUse 훅이 자동 린트 실행 — 실패 시 즉시 수정
5. Phase 테스트 준비 → **사용자에게 알리고 승인 후 실행**
6. 검사 실패 시:
   - failure-patterns.md에서 유사 패턴 검색
   - 알려진 패턴이면 기록된 수정 적용
   - 새 패턴이면 수정 후 진행

### Phase 전환 프로토콜 (매 Phase 완료 시 필수)
```
Phase 테스트 통과 (사용자 승인)
  → /error-learning (실패 패턴 캡처)
  → /garbage-cleanup (미사용 코드 정리)
  → /doc-sync (로드맵 상태 갱신 + CLAUDE.md 업데이트)
  → 메모리 업데이트
  → 다음 Phase 시작
```

## 규칙
- 한 Phase에 하나의 목표만 구현
- Phase당 파일 5개 이하 수정 (초과 시 Phase 분할)
- failure-patterns.md 직접 수정 금지 (error-learning만 가능)
- AGENTS.md 직접 수정 금지
- 에러 메시지에 서비스/모듈 컨텍스트 포함 (예: `[TODO API] Todo not found`)
- 새 파일 생성 시 목적을 주석에 남김
- FastAPI 앱 생성 시 CORSMiddleware 필수 포함
- 기능별 파일 분리 유지 (한 파일에 몰아넣기 금지)

## 실패 처리
- Phase 실패 시 → 즉시 중단하고 에러 내용 보고
- 2회 연속 실패 시 → 사용자에게 보고 후 대기
