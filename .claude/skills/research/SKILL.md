---
name: research
description: 아이디어의 실현 가능성을 코드베이스 탐색과 웹 검색으로 조사. 유사 구현, 재사용 코드, 제약 분석. 기술 조사나 실현 가능성 검토 시 사용.
context: fork
agent: researcher
allowed-tools: Read Glob Grep Edit Write WebSearch WebFetch
argument-hint: "[조사 대상 설명]"
---

# 실현 가능성 조사

조사 대상: $ARGUMENTS

## 프로세스

1. `.agents/checks/failure-patterns.md` 읽기 — 유사 주제 실패 이력 확인
2. `.agents/context/architecture.md` 읽기 — 현재 아키텍처 파악
3. 코드베이스 탐색:
   - Glob으로 관련 파일 찾기
   - Grep으로 유사 구현 검색
   - 재사용 가능한 기존 코드 식별
4. 필요 시 웹 검색:
   - 기술 문서, 라이브러리, 베스트 프랙티스
   - 유사 프로젝트 사례
5. 제약사항 분석:
   - `.agents/rules/` 규칙과의 충돌 여부
   - 기술적 제약 (의존성, 호환성)

## 출력
결과를 `docs/design/research-report.md`에 저장. 형식:
- **실현가능성 점수**: 1(불가) ~ 5(즉시 가능). 2 이하이면 차단요소를 반드시 명확히 기술.
- **추천 접근법**: 구체적 구현 방향 (최소 1가지)
- **재사용 가능 코드**: 파일경로:줄번호 목록
- **리스크**: 예상 문제점
- **차단요소**: 진행 불가 사유 (있다면)
- **참고 자료**: URL 또는 문서 경로
