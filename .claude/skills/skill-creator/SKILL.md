---
name: skill-creator
description: 반복되는 수동 작업이 감지되면 자동으로 새 스킬(SKILL.md)을 생성. 스킬 생성이나 자동화 요청 시 사용.
disable-model-invocation: true
user-invocable: true
allowed-tools: Read Glob Grep Write
argument-hint: "[자동화할 작업 설명]"
---

# 새 스킬 자동 생성

자동화 대상: $ARGUMENTS

## 프로세스

### 1. 필요성 분석
- 어떤 작업이 반복되고 있는지 파악
- 수동 단계를 자동화할 수 있는지 평가
- 기존 스킬로 해결 가능한지 확인

### 2. 중복 확인
`.claude/skills/` 디렉터리의 기존 스킬 목록을 확인:
- 동일한 역할의 스킬이 이미 있으면 기존 스킬 확장 제안
- 유사하지만 다른 역할이면 새 스킬 생성 진행

### 3. 스킬 설계
- name: 소문자와 하이픈만 사용 (예: data-migration)
- description: 250자 이하, 핵심 사용 사례 먼저
- 필요한 도구 목록 (최소 권한 원칙)
- context: fork 여부 (격리 필요 시)
- agent: 적합한 서브에이전트 (researcher, reviewer, cleaner 또는 general-purpose)
- disable-model-invocation: 부작용이 있으면 true

### 4. SKILL.md 생성
`.claude/skills/[새스킬명]/SKILL.md` 파일 생성

### 5. 문서 업데이트
CLAUDE.md 연관 문서 테이블에 새 스킬 추가

## 규칙
- 기존 스킬과 역할이 겹치는 스킬 생성 금지
- 스킬 이름은 동사 또는 명사형 (예: fix-issue, data-migration)
- description에 "언제 사용하는지"를 반드시 포함
- 새 스킬 생성 후 `/` 메뉴에서 확인 가능한지 검증
