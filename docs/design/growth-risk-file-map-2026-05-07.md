# 성장·스케일업·위기관리 도메인 작업 파일 맵 2026-05-07

## 목적

이 문서는 성장·스케일업·위기관리 도메인 백엔드 작업에서 생성한 파일의 위치와 역할을 이관용으로 정리한 문서다.
다른 문서나 다른 작업자에게 내용을 옮길 때는 이 문서를 기준으로 파일 순서와 설명을 맞춘다.

## 전체 흐름

```text
1. 도메인 매니저
   backend/app/agents/domain_managers/growth_risk.py

2. 성장 도메인 서브에이전트
   backend/app/agents/subagents/growth_risk/*.py

3. 도구/프로필 계층
   backend/app/tools/growth_risk/*_tool.py

4. 응답 반환
   AgentRunResponse

5. 테스트 검증
   backend/tests/test_growth_risk.py
   backend/tests/test_growth_risk_operational.py
```

## 읽고 옮길 순서

### 1. 보고서와 파일 맵

| 순서 | 파일 | 설명 |
|---:|---|---|
| 1 | `docs/design/growth-risk-domain-work-report-2026-05-07.md` | 작업 배경, 완료 범위, 응답 상태 기준, 다음 작업 가이드가 들어 있는 메인 보고서 |
| 2 | `docs/design/growth-risk-file-map-2026-05-07.md` | 파일 위치와 역할을 순서대로 정리한 현재 문서 |

### 2. 실행 연결부

| 순서 | 파일 | 설명 |
|---:|---|---|
| 3 | `backend/app/agents/domain_managers/growth_risk.py` | 성장 도메인 매니저. `agent_id`를 보고 3개 서브에이전트 실행 함수로 분기한다. |

연결되는 에이전트 ID:

```text
growth_risk_kpi_performance
growth_risk_data_dashboard
growth_risk_scale_crisis
```

### 3. 성장 서브에이전트

| 순서 | 파일 | 연결 에이전트 | 설명 |
|---:|---|---|---|
| 4 | `backend/app/agents/subagents/growth_risk/kpi_performance.py` | `growth_risk_kpi_performance` | 북극성 지표, KPI 트리, 점검 주기와 실행 액션을 생성한다. |
| 5 | `backend/app/agents/subagents/growth_risk/data_dashboard.py` | `growth_risk_data_dashboard` | 매출, 고객, 마케팅, 운영 대시보드 섹션과 이벤트 수집 계획을 생성한다. |
| 6 | `backend/app/agents/subagents/growth_risk/scale_crisis.py` | `growth_risk_scale_crisis` | 확장 로드맵과 위기 신호를 점검하고 고위험이면 전문가 검토로 분기한다. |
| 7 | `backend/app/agents/subagents/growth_risk/input_utils.py` | 공통 유틸 | boolean, 숫자, 문자열, 문자열 목록 입력을 안정적으로 파싱한다. |
| 8 | `backend/app/agents/subagents/growth_risk/__init__.py` | 패키지 | 성장 서브에이전트 패키지 표식이다. |

## 서브에이전트별 실행 구조

### KPI·성과관리

```text
growth_risk.py
  -> kpi_performance.py
  -> kpi_tool.py
  -> 북극성 지표와 KPI 트리 생성
  -> 내부 evidence 포함 응답
```

### 데이터스택·대시보드

```text
growth_risk.py
  -> data_dashboard.py
  -> dashboard_tool.py
  -> 데이터 소스, 이벤트, 대시보드 섹션 생성
  -> data 리스크 포함 응답
```

### 성장확장·위기관리

```text
growth_risk.py
  -> scale_crisis.py
  -> scale_crisis_tool.py
  -> 확장 로드맵, 위기 신호, 전문가 검토 분기
  -> finance 또는 operation 리스크 포함 응답
```

## 도구 계층 파일

`subagents/growth_risk/`에는 에이전트 실행 흐름과 응답 조립만 둔다.
성장 판단 프로필, evidence 소스, 리스크 노트는 `tools/growth_risk/`에서 관리한다.

| 순서 | 파일 | 연결 서브에이전트 | 설명 |
|---:|---|---|---|
| 9 | `backend/app/tools/growth_risk/common.py` | 공통 | 내부 문서 evidence 소스와 전문가 검토 evidence 소스를 정의한다. |
| 10 | `backend/app/tools/growth_risk/kpi_tool.py` | `kpi_performance.py` | 업종과 목표 기준 북극성 지표, KPI 트리, 점검 주기를 생성한다. |
| 11 | `backend/app/tools/growth_risk/dashboard_tool.py` | `data_dashboard.py` | 대시보드 섹션, 이벤트 수집 계획, 데이터 운영 리스크를 생성한다. |
| 12 | `backend/app/tools/growth_risk/scale_crisis_tool.py` | `scale_crisis.py` | 확장 로드맵, 위기 신호, 고위험 분기를 생성한다. |
| 13 | `backend/app/tools/growth_risk/__init__.py` | 패키지 | 성장 도구 패키지 표식이다. |

## 테스트 파일

| 순서 | 파일 | 설명 |
|---:|---|---|
| 14 | `backend/tests/test_growth_risk.py` | `GrowthRiskManager`를 직접 호출해 응답 계약, evidence, 고위험 분기를 검증한다. |
| 15 | `backend/tests/test_growth_risk_operational.py` | 문자열 boolean, 잘못된 숫자 입력, 내부 evidence 연결을 검증한다. |

## API 연결 공통 파일

법무 도메인과 같은 API 검증 범위를 맞추기 위해 아래 공통 파일을 연결했다.

| 파일 | 변경 내용 |
|---|---|
| `backend/app/agents/runner.py` | `GrowthRiskManager` 등록 |
| `backend/tests/test_agent_runtime.py` | `/api/agents/registry`, `/api/agents/run` 성장 도메인 테스트 추가 |

아래 파일은 공식 ID가 이미 존재하므로 수정하지 않았다.

```text
docs/agent-registry.md
backend/app/agents/registry.py
```

## 검증 명령

```bash
.venv/bin/python -m pytest -q backend/tests/test_growth_risk.py backend/tests/test_growth_risk_operational.py
.venv/bin/python -m pytest -q backend/tests/test_agent_runtime.py
.venv/bin/python -m compileall -q backend/app backend/tests
./scripts/check.sh
```
