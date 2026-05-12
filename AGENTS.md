# AGENTS.md

## 목적
이 저장소에서 Codex가 일관되게 작업하도록 공통 행동 원칙과 문서 진입점을 정의한다.
세부 규칙은 `.agents/` 아래 문서를 따르고, 앱 설계 원본은 `docs/`와 `playbooks/`를 따른다.

## 최우선 원칙
1. 추측으로 구현하지 말고 기존 코드와 문서를 먼저 확인한다.
2. 큰 변경 전에 영향 범위를 파악한다.
3. 불필요한 파일 생성, 중복 구현, 죽은 코드 추가를 피한다.
4. 게이트와 검사 절차를 스킵하지 않는다.
5. 법무, 세무, 금융, 인허가 답변은 출처와 전문가 검토 필요 여부를 표시한다.

## 시작 시 반드시 확인
1. 문서 전체 지도: `docs/document-index.md`
2. 팀 공통 브리프: `docs/team-common-brief.md`
3. 현재 유효한 결정: `.agents/context/active-decisions.md`
4. 프로젝트 개요: `.agents/context/project-overview.md`
5. 아키텍처 요약: `.agents/context/architecture.md`
6. 실패 패턴: `.agents/checks/failure-patterns.md`
7. 작업 유형별 workflow: `.agents/workflows/`

## 창업지원 AI 핵심 규칙
1. 기본 구현 범위는 12개 도메인 매니저와 58개 서브에이전트다.
2. 110개/133개 후보는 별도 에이전트로 늘리지 않고 세부능력, 플레이북, 옵션 모듈로 흡수한다.
3. 업종별 차이는 `playbooks/*.md`에 작성한다.
4. 계산, 조회, 저장, 알림, 파일 생성은 에이전트가 아니라 도구/API/DB 계층에서 처리한다.
5. 에이전트 간 데이터 교환은 `docs/agent-contract.md`의 JSON 계약을 따른다.

## 주요 설계 문서
- 4단 구조: `docs/agent-architecture.md`
- 에이전트 계약: `docs/agent-contract.md`
- 58개 레지스트리: `docs/agent-registry.md`
- API 계약: `docs/api-contract.md`
- 환경변수: `docs/env-guide.md`, `.env.example`
- 플레이북 가이드: `docs/playbook-guide.md`
- 팀 공통 작업 기준: `docs/team-common-brief.md`

## 작업 순서
1. 관련 문서 확인
2. 작업 범위와 수정 가능 파일 확인
3. 구현 또는 문서 수정
4. 필요한 검사 실행
5. 변경 요약 작성

## 금지 사항
- 승인 없이 대규모 구조 변경 금지
- 근거 없는 라이브러리 추가 금지
- 테스트 없이 핵심 로직 교체 금지
- 문서와 다른 동작을 그대로 두고 종료 금지
- `failure-patterns.md` 직접 수정 금지
