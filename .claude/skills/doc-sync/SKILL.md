---
name: doc-sync
description: 코드 변경에 맞춰 CLAUDE.md, 로드맵, API 문서, .agents/ 문서를 동기화. 문서 업데이트나 코드-문서 일치 확인 시 사용.
user-invocable: true
allowed-tools: Read Glob Grep Edit Write
argument-hint: "[동기화 대상 또는 변경 내용]"
---

# 문서 동기화

변경 내용: $ARGUMENTS

## 동기화 대상 문서

### 1. CLAUDE.md
- 현재 개발 현황 섹션 업데이트
- 최근 작업 로그에 날짜와 작업 내용 추가
- 연관 문서 테이블에 새 문서 추가 (있다면)

### 2. docs/product/roadmap.md
- Phase 상태 업데이트 (완료/진행중/대기)
- 통과 기준 달성 여부 기록
- 변경 이력 추가

### 3. docs/design/ui-spec.md
- UI 설계 변경 반영 (있다면)
- 컴포넌트/라우팅 변경 사항 갱신

### 4. API 문서
- `docs/api/endpoints.md` — API 엔드포인트 변경 반영
- 파일이 없으면 API가 구현된 시점에 생성

### 5. .agents/context/project-overview.md
- 현재 우선순위 업데이트

### 6. .agents/context/architecture.md
- 구조 변경 반영 (있다면)

### 7. .agents/context/active-decisions.md
- 새 설계 결정 추가 (있다면)

### 8. .agents/ideas/backlog.md
- 아이디어 상태 업데이트 (진행→완료 등)

### 9. 메모리 업데이트
- auto memory 시스템에 주요 결정/발견사항 저장
- 프로젝트 진행 상태, 기술적 결정, 발견된 제약사항 등

## 실행 시점
- **매 Phase 전환 시** (development 내부)
- **파이프라인 최종 단계** (Step 8)
- **사용자가 직접 호출할 때**

## 핵심 규칙
- **AGENTS.md는 절대 60줄 초과 금지** (넘으면 세부 내용을 .agents/ 문서로 분리)
- 문서에 없는 동작을 그대로 두고 종료 금지
- 코드와 문서가 불일치하면 코드를 기준으로 문서를 수정
- API 문서 파일이 없으면 생성할 것
