---
name: idea-intake
description: 사용자의 원시 아이디어를 구조화된 문서(.agents/ideas/idea-template.md 형식)로 변환. 아이디어 정리나 백로그 추가 시 사용.
context: fork
agent: researcher
allowed-tools: Read Glob Grep Edit Write
argument-hint: "[원시 아이디어 설명]"
---

# 아이디어 구조화

원시 아이디어: $ARGUMENTS

## 프로세스

1. `.agents/ideas/idea-template.md` 읽기 — 출력 형식 확인
2. `.agents/context/project-overview.md` 읽기 — 프로젝트 맥락 확인
3. `.agents/checks/failure-patterns.md` 읽기 — 유사 실패 이력 확인
4. 아이디어를 템플릿 형식으로 구조화:
   - 아이디어 이름
   - 한 줄 설명
   - 왜 필요한가 (문제 정의)
   - 기대 효과
   - 구현 후보 (최소 2가지)
   - 영향 범위 (코드, 문서, 테스트, 운영)
   - 위험요소
   - 바로 추가할 규칙 후보
5. `.agents/ideas/backlog.md`에 새 항목 추가

## 출력
구조화된 아이디어 문서를 반환. orchestrator가 다음 단계(research)에 전달.
