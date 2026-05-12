---
name: error-learning
description: 실패 패턴을 캡처하고 failure-patterns.md에 기록. 반복 실패 시 규칙→스크립트→훅으로 에스컬레이션. 에러 학습이나 실패 기록 시 사용.
user-invocable: true
allowed-tools: Read Glob Grep Edit Write
argument-hint: "[에러 내용 또는 세션 요약]"
---

# 에러 학습 피드백 루프

에러/세션 정보: $ARGUMENTS

> **이 스킬만 failure-patterns.md를 수정할 수 있습니다.**

## 프로세스

### 1. 에러 캡처
다음 정보를 수집:
- Phase명 (어느 단계에서 발생했는지)
- 실행한 명령어
- 에러 출력 (핵심만)
- 근본 원인 분석

### 2. 기존 패턴 조회
`.agents/checks/failure-patterns.md` 읽기.
- 유사 패턴이 있는지 검색 (키워드, 증상 기준)

### 3-A. 기존 패턴인 경우
- 발생 횟수 증가
- 에스컬레이션 판단:
  - **2회차**: `.agents/rules/coding-rules.md`에 예방 규칙 추가
  - **3회차**: `scripts/check.sh`에 자동 검사 추가
  - **4회차**: `settings.json`에 PreToolUse 훅 제안 (사용자 승인 필요)

### 3-B. 새 패턴인 경우
failure-patterns.md에 새 엔트리 추가:

```markdown
## [FP-NNN] 패턴명
- 최초 발견: YYYY-MM-DD
- 발생 횟수: 1
- Phase: [파이프라인 단계]
- 증상: [무엇이 잘못됐는지]
- 근본 원인: [왜 발생했는지]
- 예방 규칙: [추가할 규칙]
- 자동 검사: yes/no
- 검사 명령: [자동 검사 가능한 경우]
- 상태: active
```

### 4. 수정 파일 목록
이 스킬이 수정할 수 있는 파일:
- `.agents/checks/failure-patterns.md` (항상)
- `.agents/rules/coding-rules.md` (2회차 에스컬레이션)
- `scripts/check.sh` (3회차 에스컬레이션)

이 스킬이 **절대** 수정하지 않는 파일:
- 소스 코드 (src/, app/, tests/)
- AGENTS.md
- settings.json (제안만, 직접 수정 X)

## FP 번호 부여
기존 패턴 중 가장 큰 번호 + 1. 첫 패턴은 FP-001.
