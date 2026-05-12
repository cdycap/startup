---
name: verification
description: 계획(로드맵)을 모든 규칙/아키텍처/실패패턴과 대조 검증하는 필수 게이트. PASS/FAIL 판정. 계획 검증이나 품질 게이트 시 사용.
context: fork
agent: reviewer
allowed-tools: Read Glob Grep
argument-hint: "[검증할 계획 또는 로드맵 경로]"
---

# 계획 검증 (필수 게이트)

검증 대상: $ARGUMENTS

> **이 게이트는 절대 스킵할 수 없습니다.**

## 검증 체크리스트 (7항목)

### 1. 규칙 위반 여부
`.agents/rules/coding-rules.md`, `.agents/rules/safety-boundary.md`, `.agents/rules/tool-policy.md`, `.agents/rules/change-policy.md` 를 읽고 계획이 위반하는 항목이 있는지 확인.

### 2. 아키텍처 충돌 여부
`.agents/context/architecture.md` 를 읽고 계획이 현재 아키텍처와 충돌하는지 확인.

### 3. 실패 패턴 반복 여부
`.agents/checks/failure-patterns.md` 를 읽고 계획이 기존 실패 패턴을 반복할 위험이 있는지 확인.

### 4. Phase 단일 책임 원칙
각 Phase가 하나의 목표만 가지고 있는지 확인.

### 5. Phase별 테스트 명령 존재
모든 Phase에 구체적 테스트 명령이 포함되어 있는지 확인.

### 6. Phase 의존성 순서 정확성
Phase 간 의존성이 올바르게 정렬되어 있는지 확인.

### 7. Phase별 독립 롤백 가능 여부
각 Phase를 독립적으로 되돌릴 수 있는지 확인.

## 판정
- **PASS**: 7항목 모두 통과
- **PASS WITH CONDITIONS**: 경미한 수정 필요 (구체적 조건 명시)
- **FAIL**: 1개 이상 항목 위반 (위반 항목과 수정 방향 명시)

## 출력 형식
각 항목별 통과/위반 여부 + 최종 판정 + 수정 필요 사항
