# 성장·스케일업·위기관리 도메인 작업 보고서 2026-05-07

## 목적
이 문서는 성장·스케일업·위기관리 도메인에서 신규로 추가한 백엔드 작업 범위와 파일 구조를 정리한 보고용 문서다.
기존 공통 파일을 직접 수정하지 않고, 성장 도메인 전용 구현 묶음과 테스트를 별도 파일로 구성했다.

## 작업 범위 요약

이번 작업은 `growth_risk` 매니저 소속 공식 서브에이전트 3개를 구현하는 작업이다.

| 에이전트 ID | 담당 기능 |
|---|---|
| `growth_risk_kpi_performance` | 북극성 지표, KPI 트리, 월간 점검 지표 설계 |
| `growth_risk_data_dashboard` | 매출, 고객, 마케팅, 운영 데이터를 대시보드 구조로 정리 |
| `growth_risk_scale_crisis` | 2호점, 글로벌, 자동화, 피벗, 철수, 위기 대응 로드맵 |

새 에이전트 ID는 만들지 않았다. `docs/agent-registry.md`와 `backend/app/agents/registry.py`에 이미 정의된 공식 ID만 사용했다.

## 전체 실행 흐름

```text
도메인 직접 호출 또는 향후 runner 등록
  |
  v
GrowthRiskManager
  |
  v
성장 도메인 서브에이전트 실행 함수
  |
  v
backend/app/tools/growth_risk/*_tool.py
  |
  v
성장 판단 프로필, 리스크 문구, 내부 evidence 생성
  |
  v
AgentRunResponse 반환
```

## 중심 연결 프로그램

| 파일 | 역할 |
|---|---|
| `backend/app/agents/domain_managers/growth_risk.py` | `agent_id`에 따라 3개 성장 서브에이전트 실행 함수로 분기한다. |

이 파일은 다음 실행 함수를 호출한다.

```text
run_kpi_performance()
run_data_dashboard()
run_scale_crisis()
```

## 서브에이전트 프로그램

| 파일 | 연결 에이전트 | 역할 |
|---|---|---|
| `backend/app/agents/subagents/growth_risk/kpi_performance.py` | `growth_risk_kpi_performance` | 성장 목표를 북극성 지표와 KPI 트리, 월간 점검 구조로 변환 |
| `backend/app/agents/subagents/growth_risk/data_dashboard.py` | `growth_risk_data_dashboard` | 데이터 소스, 이벤트, 대시보드 섹션, 데이터 운영 리스크 정리 |
| `backend/app/agents/subagents/growth_risk/scale_crisis.py` | `growth_risk_scale_crisis` | 확장 로드맵, 위기 신호, 전문가 검토 필요 여부 판단 |
| `backend/app/agents/subagents/growth_risk/input_utils.py` | 공통 유틸 | 문자열 boolean, 숫자, 문자열 목록 입력을 안정적으로 파싱 |

## 도구 프로그램

| 파일 | 연결 서브에이전트 | 주요 함수 | 역할 |
|---|---|---|---|
| `backend/app/tools/growth_risk/kpi_tool.py` | `kpi_performance.py` | `get_kpi_performance_profile()` | 업종과 목표 기준 KPI 트리와 리스크 노트 생성 |
| `backend/app/tools/growth_risk/dashboard_tool.py` | `data_dashboard.py` | `get_data_dashboard_profile()` | 대시보드 섹션, 이벤트 수집 계획, 데이터 리스크 생성 |
| `backend/app/tools/growth_risk/scale_crisis_tool.py` | `scale_crisis.py` | `get_scale_crisis_profile()` | 확장 로드맵, 위기 신호, 전문가 검토 분기 생성 |
| `backend/app/tools/growth_risk/common.py` | 성장 도메인 공통 | `GrowthRiskEvidenceSource` | 내부 문서 evidence 소스 정의 |

## 서브에이전트별 처리 흐름

### KPI·성과관리

```text
kpi_performance.py
  -> business_type, strategic_goal, north_star_metric 입력 확인
  -> kpi_tool.get_kpi_performance_profile()
  -> 북극성 지표, KPI 트리, 점검 주기 생성
  -> AgentRunResponse 반환
```

### 데이터스택·대시보드

```text
data_dashboard.py
  -> business_type, data_sources, tracking_tool 입력 확인
  -> dashboard_tool.get_data_dashboard_profile()
  -> 매출, 고객, 마케팅, 운영 대시보드 섹션 생성
  -> 데이터 리스크는 data 타입으로 표시
  -> AgentRunResponse 반환
```

### 성장확장·위기관리

```text
scale_crisis.py
  -> growth_objective, expansion_target, crisis_signal 입력 확인
  -> scale_crisis_tool.get_scale_crisis_profile()
  -> 런웨이, 매출 감소, 이탈률, 단위경제성 조건 점검
  -> 고위험이면 needs_expert_review
  -> AgentRunResponse 반환
```

## 응답 상태 기준

| 상태 | 의미 | 적용 예 |
|---|---|---|
| `completed` | 기본 입력이 충분하고 고위험 조건이 없는 1차 점검 완료 | KPI 구조화, 대시보드 초안, 통제된 2호점 파일럿 |
| `needs_more_input` | 필수 입력 부족 | 성장 목표 없음, 데이터 소스 없음, 확장 목표 또는 위기 신호 없음 |
| `needs_expert_review` | 확장 또는 위기 대응상 고위험 조건 존재 | 런웨이 3개월 미만, 매출 20% 이상 감소, 이탈률 10% 이상, 단위경제성 미확인 |

## 테스트 프로그램

| 파일 | 테스트 목적 |
|---|---|
| `backend/tests/test_growth_risk.py` | `GrowthRiskManager` 직접 호출로 계약 응답, 정상/입력부족/고위험 분기 검증 |
| `backend/tests/test_growth_risk_operational.py` | 문자열 boolean, 잘못된 숫자 입력, 내부 evidence 연결 검증 |

## API 실행 연결

초기 작업에서는 성장 도메인 전용 파일만 추가했지만, 법무 도메인과 같은 API 검증 범위를 맞추기 위해 아래 공통 파일을 추가로 연결했다.

| 파일 | 변경 내용 |
|---|---|
| `backend/app/agents/runner.py` | `GrowthRiskManager`를 `_MANAGERS`에 등록해 `/api/agents/run` 실행 가능하게 연결 |
| `backend/tests/test_agent_runtime.py` | registry 구현 상태와 성장 도메인 API 경유 실행 테스트 추가 |

`docs/agent-registry.md`와 `backend/app/agents/registry.py`는 이미 공식 ID가 존재하므로 수정하지 않았다.

## 검증 명령

```bash
.venv/bin/python -m pytest -q backend/tests/test_growth_risk.py backend/tests/test_growth_risk_operational.py
.venv/bin/python -m pytest -q backend/tests/test_agent_runtime.py
.venv/bin/python -m compileall -q backend/app backend/tests
./scripts/check.sh
```
