---
paths:
  - ".claude/skills/**"
  - ".agents/**"
---
# 파이프라인 규칙

- 구현 전 반드시 `.agents/checks/failure-patterns.md` 확인
- 게이트(verification, code-review) 스킵 절대 금지
- Phase 출력은 자유 텍스트가 아닌 구조화된 마크다운
- 스킬 간 통신은 파일 기반 (대화 스레드 X)
- 한 Phase에 하나의 목표만 수행
