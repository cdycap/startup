---
name: code-review
description: 구현된 코드를 8개 차원(요구사항, 구조, 에러처리, 테스트, 문서, 복잡도, 보안, 실패패턴)으로 리뷰하는 필수 게이트. APPROVED/CHANGES_REQUESTED/REJECTED 판정.
context: fork
agent: reviewer
allowed-tools: Read Glob Grep Bash(python -m ruff *) Bash(python -m mypy *)
argument-hint: "[리뷰할 코드 경로 또는 변경 설명]"
---

# 코드 리뷰 (필수 게이트)

리뷰 대상: $ARGUMENTS

> **이 게이트는 절대 스킵할 수 없습니다.**

## 리뷰 전 필수 확인
1. `.agents/checks/failure-patterns.md` 읽기
2. `.agents/rules/coding-rules.md` 읽기
3. `.agents/workflows/review-workflow.md` 읽기

## 8개 리뷰 차원

### 1. 요구사항 충족
로드맵의 Phase 목표와 통과 기준을 실제 코드가 만족하는가?

### 2. 구조 일관성
기존 코드 구조, 네이밍 컨벤션, 패턴과 일관되는가?

### 3. 에러 처리
예외 상황이 적절히 처리되고, 에러 메시지가 원인 파악 가능한가?

### 4. 테스트 충분성
핵심 경로와 경계값이 테스트되었는가? 회귀 테스트가 있는가?

### 5. 문서 반영
코드 변경에 맞춰 관련 문서가 업데이트되었는가?

### 6. 불필요 복잡도
사용되지 않는 추상화, 중복 구현, 과도한 설계가 없는가?

### 7. 보안
SQL 인젝션, XSS, 하드코딩된 비밀키 등 보안 취약점이 없는가?

### 8. 실패 패턴 회피
failure-patterns.md에 기록된 패턴을 반복하고 있지 않은가?

## 판정
- **APPROVED**: 8개 차원 모두 통과
- **CHANGES_REQUESTED**: 수정 필요 항목 존재 (development로 반환)
- **REJECTED**: 근본적 재설계 필요 (planning으로 반환)

## 출력 형식
- 치명적 문제 (반드시 수정)
- 수정 권장 (개선 사항)
- 선택 개선안 (참고용)
- **최종 판정**: APPROVED / CHANGES_REQUESTED / REJECTED
