# CI 게이트

## 저장 전 (Pre-save)
- formatter (예: ruff format --check .)
- linter (예: ruff check .)
- type check (예: mypy backend/)
- 빠른 단위 테스트 (예: pytest -q backend/tests/)

## PR/병합 전 (Pre-merge)
- 전체 테스트 (예: pytest backend/tests/ -v)
- 보안 점검
- 빌드 검증
- 스모크 테스트

## 테스트 경로 규칙
- 백엔드 테스트: `backend/tests/` (없으면 `backend/` 전체에서 탐색)
- 프론트엔드 테스트: `frontend/` 내 vitest
- `tests/unit` 고정 경로 사용 금지 — 프로젝트 구조에 맞게 유연 탐색

## 실패 처리 원칙
- 실패 로그는 짧고 명확하게 남김 (조용한 성공, 시끄러운 실패)
- 동일 실패가 반복되면 failure-patterns.md에 기록 후 규칙 문서 보강
- 실패 원인이 불분명하면 즉시 사용자에게 보고
- **테스트 실행 전 반드시 사용자 승인** (에이전트 단독 진행 금지)
