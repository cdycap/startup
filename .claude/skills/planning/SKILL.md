---
name: planning
description: 리서치 결과를 바탕으로 Phase 기반 로드맵과 UI 설계를 수립. 각 Phase는 독립 검증, 성공/실패 판단, 실패원인 특정이 가능해야 함. 로드맵 작성이나 작업 계획 시 사용.
context: fork
agent: general-purpose
allowed-tools: Read Glob Grep Edit Write
argument-hint: "[리서치 결과 또는 계획 대상]"
---

# 로드맵 수립

계획 대상: $ARGUMENTS

## Phase 원칙 (3가지 필수 충족)
각 Phase는 반드시:
1. 단계 종료 후 **독립적으로 검증 가능**해야 함
2. **성공/실패를 명확히** 판단할 수 있어야 함
3. **실패 원인을 좁게** 특정할 수 있어야 함

## 프로세스

1. `docs/design/research-report.md` 읽기 — 리서치 결과 확인 (입력)
2. `.agents/context/architecture.md` 읽기 — 현재 구조 파악
3. `.agents/rules/change-policy.md` 읽기 — 변경 크기 기준 확인
4. `.agents/checks/failure-patterns.md` 읽기 — 실패 이력 반영
5. 리서치 결과를 Phase로 분해:
   - 한 Phase에 하나의 목표만
   - Phase당 파일 5개 이하 수정
   - Phase 간 의존성 명시
6. 각 Phase에 필수 항목 작성:
   - 목표
   - 핵심 작업
   - 테스트 명령 (구체적 커맨드 — 통과 기준과 반드시 정합)
   - 통과 기준
   - 변경 크기 (소/중/대)

## Phase 순서 가이드 (백엔드 + 프론트엔드 프로젝트)
```
Phase 1: 프로젝트 초기화 (venv, 의존성, 디렉터리 구조)
Phase 2~N: 백엔드 API (모델 → 저장소 → 엔드포인트 순)
Phase N+1: 프론트엔드 초기화 (React + TailwindCSS 설정)
Phase N+2~: 프론트엔드 페이지/컴포넌트 구현
Phase 마지막: 통합 테스트
```

## 디렉터리 규칙
- 모든 백엔드 코드는 `backend/` 하위에 생성
- 모든 프론트엔드 코드는 `frontend/` 하위에 생성
- 메인 엔트리는 `backend/app/main.py` (FastAPI 앱)

## UI 설계 (프론트엔드가 포함된 경우)
프론트엔드가 있는 프로젝트에서는 로드맵과 함께 UI 설계 문서를 생성한다:

### `docs/design/ui-spec.md` 포함 항목:
1. **화면 목록**: 각 페이지의 목적과 라우팅 경로
2. **컴포넌트 구조**: 주요 컴포넌트 트리와 역할
3. **사용자 흐름**: 핵심 시나리오별 화면 전환 흐름
4. **API 매핑**: 각 화면에서 호출하는 백엔드 엔드포인트
5. **상태 관리**: 전역/로컬 상태 설계
6. **디자인 방향**: TailwindCSS 기반 스타일 가이드 (색상, 레이아웃 등)

> UI 설계는 사용자와 상의하여 결정. 자의적으로 디자인을 확정하지 않는다.

## 출력 형식
`.agents/prompts/roadmap-template.md` 형식을 따라 `docs/product/roadmap.md`에 저장:

| Phase | 제목 | 목표 | 핵심 작업 | 테스트 명령 | 통과 기준 | 크기 | 상태 | 비고 |
|---|---|---|---|---|---|---|---|---|

상태 초기값은 모두 "대기". 변경 이력 섹션도 포함할 것.
일정 추적: 소규모=1세션, 중규모=2~3세션, 대규모=3+세션 기준으로 예상 기간 비고에 기록.
