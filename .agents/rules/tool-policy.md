# 도구 정책

## 에이전트별 도구 권한 매트릭스

| 스킬 | Read/Grep/Glob | Edit/Write | Bash | WebSearch/Fetch |
|---|---|---|---|---|
| orchestrator | O | X | scripts만 | X |
| idea-intake | O | .agents/ideas만 | X | X |
| research | O | docs/design만 | X | O |
| planning | O | docs/product, docs/design만 | X | X |
| verification | O | X (읽기 전용 게이트) | X | X |
| development | O | O (backend/, frontend/, tests/) | O | X |
| code-review | O | X | 린트/타입만 | X |
| testing | O | X | 테스트만 | X |
| doc-sync | O | 문서 파일만 | X | X |
| garbage-cleanup | O | O (정리 대상) | O | X |
| error-learning | O | .agents/, scripts만 | X | X |
| skill-creator | O | .claude/skills만 | X | X |

## 실행 순서
1. 읽기 (코드, 문서, failure-patterns.md)
2. 분석 (패턴 확인, 규칙 대조)
3. 최소 수정 (필요한 변경만)
4. 로컬 검사 (scripts/check.sh)
5. 결과 요약 (성공/실패 판정)

## 제한 도구
- 네트워크 호출: research 스킬에서만 허용
- 패키지 설치: 사용자 승인 필요
- 시스템 전역 변경: 원칙적 금지

## 디렉터리 규칙
- development 스킬의 쓰기 범위: `backend/`, `frontend/`, `tests/` (프로젝트 루트 쓰기 금지)
- planning 스킬은 `docs/product/`, `docs/design/`에만 쓰기
- doc-sync 스킬은 `CLAUDE.md`, `docs/`, `.agents/`에만 쓰기
