---
name: testing
description: ci-gates.md에 따라 2단계 테스트(Pre-save, Pre-merge) 실행. 실패 시 에러학습과 연동. 테스트 실행이나 검증 시 사용.
context: fork
agent: general-purpose
allowed-tools: Read Glob Grep Bash
argument-hint: "[테스트 대상 또는 범위]"
---

# 테스트 실행

테스트 대상: $ARGUMENTS

## 테스트 전 확인
1. `.agents/checks/ci-gates.md` 읽기 — 테스트 단계 확인
2. `.agents/checks/failure-patterns.md` 읽기 — 기존 테스트 실패 패턴 확인

## 2단계 테스트

### Stage 1: Pre-save 검사
```bash
bash scripts/check.sh
```
- format check (ruff format)
- lint (ruff check)
- type check (mypy)
- 빠른 단위 테스트 (pytest tests/unit)

### Stage 2: Pre-merge 검사
```bash
pytest --tb=short
```
- 전체 테스트 스위트
- 빌드 검증 (해당 시)

## 실패 처리

### 기존 패턴 매칭
failure-patterns.md에서 유사 에러 검색.
- **매칭됨**: 기록된 수정 방법 적용 후 재실행
- **매칭 안됨**: 새 패턴으로 분류

### 결과 보고
- **PASS**: 모든 테스트 통과 → 다음 단계로 진행
- **FAIL**: 실패 테스트 목록 + 에러 메시지 + 추천 수정 방향
  - 새 실패 패턴이면 → error-learning 호출 요청
  - 코드 수정 필요하면 → development로 반환
