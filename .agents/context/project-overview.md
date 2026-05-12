# 프로젝트 개요

## 한 줄 설명
신규 창업자가 업종만 입력해도 준비, 계획, 실행 단계에서 필요한 창업 컨설팅을 받을 수 있는 AI 창업지원 에이전트 앱.

## 목표
- 사용자 입력을 바탕으로 창업 단계와 업종 유형을 진단한다.
- 4단 구조로 오케스트레이터, 도메인 매니저, 서브에이전트를 분리한다.
- 기본 구현 범위는 12개 도메인 매니저와 58개 서브에이전트로 둔다.
- 110개/133개 후보 아이디어는 세부능력, 업종별 플레이북, 옵션 모듈로 흡수한다.
- 법무, 세무, 금융, 인허가 답변은 출처와 전문가 검토 필요 여부를 표시한다.

## 하지 않는 것
- 업종별로 에이전트를 무한히 복제하지 않는다.
- 계산, 조회, 저장, 알림, 파일 생성을 LLM 에이전트 책임으로 두지 않는다.
- 출처 없이 법무, 세무, 금융, 인허가 결론을 확정하지 않는다.

## 주요 사용자
- 예비창업자
- 소상공인 창업자
- 기술창업·SaaS 창업자
- 온라인 쇼핑몰·프랜차이즈·교육·뷰티 창업자

## 핵심 설계 문서
- 문서 전체 지도: `docs/document-index.md`
- 팀 공통 브리프: `docs/team-common-brief.md`
- 앱 구조: `docs/agent-architecture.md`
- 에이전트 입출력 계약: `docs/agent-contract.md`
- 에이전트 레지스트리: `docs/agent-registry.md`
- API 계약: `docs/api-contract.md`
- 환경변수 가이드: `docs/env-guide.md`
- 플레이북 작성 규칙: `docs/playbook-guide.md`
- 대표 업종 플레이북: `playbooks/*.md`

## 현재 우선순위
1. 에이전트 구조와 규칙 문서 안정화
2. 58개 에이전트 레지스트리 기준으로 MVP 범위 확정
3. 대표 업종 플레이북을 개발 입력 자료로 사용 가능하게 정리
4. 이후 개발계획서, API, DB, 화면 설계로 확장

## 현재 작업 기억
- 12개 도메인 매니저와 58개 서브에이전트는 공식 구현 범위다.
- 서브에이전트 ID는 번호형이 아니라 의미형 공식 영문 ID를 사용한다.
- 공식 ID의 코드 기준은 `backend/app/agents/registry.py`이고 문서 기준은 `docs/agent-registry.md`다.
- `market_validation_01` 같은 번호형 ID는 더 이상 사용하지 않는다.
- 현재 실제 구현된 샘플 서브에이전트는 `market_validation_problem_discovery`다.
- `input_analyzer`는 LLM 우선으로 자연어 입력을 구조화하고 실패 시 규칙 fallback을 사용한다.
- `manager_selector`는 `manager_routing_profiles.py`의 12개 매니저 기준을 사용해 규칙 점수, LLM 점수, 프로파일 점수, 위험 보정을 합산하고 자동 선택/후보/제외를 반환한다.
- `subagent_selector`는 `subagent_routing_profiles/{manager_id}.py`의 도메인별 서브에이전트 기준을 사용해 선택된 도메인 매니저 내부의 서브에이전트 실행 후보를 고른다.
- 최근 검증은 `.venv` 기준 `bash scripts/check.sh`, 백엔드 테스트 11개까지 통과했다.
- 중요한 후속 작업: 후보 매니저를 사용자가 켜고 끄는 UI 정책과 매니저 간 실행 순서/의존성 정책을 실제 실행 엔진에 연결한다.
