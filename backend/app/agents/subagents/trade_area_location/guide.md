# 상권·부동산·입지 도메인 개발 가이드

## 목적
이 문서는 `상권·부동산·입지 매니저` 소속 5개 서브에이전트를 독립 프로토타입으로 개발하면서 단계별 결정, 진행 상태, 다음 작업을 계속 업데이트하기 위한 작업 가이드다.

전체 앱 구조와 오케스트레이터가 아직 바뀔 수 있으므로, 이 디렉토리의 코드는 나중에 기존 58개 에이전트 구조 하위로 흡수될 수 있게 느슨한 결합을 유지한다.

## 새 STARTUP 구조 기준
이 파일은 과거 `BACKUP/backend/app/agents/domain_prototypes/trade_area_location/guide.md`에서 이관한 작업 기록이다.
이전 프로토타입의 구형 ID와 디렉토리 설명이 일부 남아 있을 수 있으므로, 새 구현에서는 아래 기준을 우선한다.

### 현재 도메인 위치
```text
backend/app/agents/domain_managers/trade_area_location.py
backend/app/agents/subagents/trade_area_location/
```

### 현재 공식 ID
| 구형 ID | 현재 공식 ID | 파일 |
|---|---|---|
| `trade_area_location_01` | `trade_area_location_trade_area_analysis` | `trade_area_analysis.py` |
| `trade_area_location_02` | `trade_area_location_store_evaluation` | `store_evaluation.py` |
| `trade_area_location_03` | `trade_area_location_lease_terms` | `lease_terms.py` |
| `trade_area_location_04` | `trade_area_location_competition_foot_traffic` | `competition_foot_traffic.py` |
| `trade_area_location_05` | `trade_area_location_site_risk_check` | `site_risk_check.py` |

### 확정한 전체 실행 흐름
상권 도메인의 최종 방향은 다음 구조다.

```text
사용자 입력
→ 오케스트레이터
→ 필요한 도메인 매니저 선택
→ 상권·부동산·입지 도메인 매니저 호출
→ 도메인 매니저가 입력을 분석해 필요한 서브에이전트 선택
→ 선택된 서브에이전트 실행
→ 도메인 매니저가 결과를 묶어 반환
→ 오케스트레이터가 여러 도메인 결과를 통합
```

오케스트레이터는 모든 서브에이전트를 직접 고르지 않는다.
오케스트레이터의 역할은 사용자 입력과 LLM 판단을 바탕으로 필요한 도메인 매니저를 호출하고, 해당 도메인에 필요한 입력/context를 넘기는 것이다.
서브에이전트 선택은 호출된 도메인 매니저가 담당한다.

예:
```text
"홍대에서 카페 창업하고 싶어요"
→ 오케스트레이터가 `trade_area_location` 도메인 호출
→ 상권 도메인 매니저가 후보 점포/임대료/경쟁 데이터 유무를 판단
→ 필요한 서브에이전트만 실행
```

상권 도메인 내부 선택 기준 예:
```text
후보 점포 없음
→ 상권분석, 경쟁밀도·유동인구

후보 점포 주소 있음
→ 상권분석, 입지·점포 평가

월세/권리금 입력 있음
→ 임대료·권리금·계약조건

계약 전 단계 또는 현장 방문 필요
→ 부동산 리스크·현장체크
```

### 현재 구현 상태
- `TradeAreaLocationManager`는 새 `DomainAgent` 구조에 맞춰 생성되어 있다.
- 공식 5개 서브에이전트는 `backend/app/agents/subagents/trade_area_location/` 아래 파일로 분리되어 있다.
- 현재는 `/api/agents/run` 요청의 `agent_id`가 들어오면 해당 서브에이전트를 실행한다.
- 다음 고도화 단계에서는 도메인 매니저가 입력을 분석해 필요한 서브에이전트 조합을 직접 선택하는 흐름을 추가한다.
- 공통 계약 변경은 최소화하기 위해, 우선 기존 `AgentRunRequest.agent_id` 필수 구조를 유지한다.

### 공통 파일 수정 기록 원칙
다른 디렉토리나 공통으로 사용하는 파일을 수정할 때는 반드시 이 파일의 변경 로그에 기록한다.

기록 대상 예:
```text
backend/app/agents/runner.py
backend/app/agents/orchestrator.py
backend/app/agents/registry.py
backend/app/schemas/agent_contract.py
backend/tests/agent_contract_assertions.py
backend/app/api/routes_*.py
docs/*.md
```

기록 형식:
```text
날짜:
시간:
수정 파일:
수정 이유:
변경 내용:
영향 범위:
되돌릴 때 확인할 점:
검증:
```

### 새 구조 변경 로그

#### 2026-04-30
수정 파일:
- `backend/app/agents/domain_managers/trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/__init__.py`
- `backend/app/agents/subagents/trade_area_location/common.py`
- `backend/app/agents/subagents/trade_area_location/trade_area_analysis.py`
- `backend/app/agents/subagents/trade_area_location/store_evaluation.py`
- `backend/app/agents/subagents/trade_area_location/lease_terms.py`
- `backend/app/agents/subagents/trade_area_location/competition_foot_traffic.py`
- `backend/app/agents/subagents/trade_area_location/site_risk_check.py`
- `backend/app/agents/runner.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- BACKUP의 상권·부동산·입지 프로토타입을 새 STARTUP 구조의 공식 도메인 매니저와 서브에이전트 파일 구조로 이관하기 위해서.

변경 내용:
- `trade_area_location` 도메인 매니저를 `DomainAgent` 패턴으로 추가했다.
- 공식 5개 서브에이전트 ID를 등록했다.
- 서브에이전트별 실행 로직을 `backend/app/agents/subagents/trade_area_location/` 아래 개별 파일로 분리했다.
- `runner.py`에 `TradeAreaLocationManager`를 등록해 `/api/agents/run`에서 실행 가능하게 했다.
- 테스트는 팀 공유 방향에 맞춰 `fastapi.testclient.TestClient` 대신 `httpx.ASGITransport + httpx.AsyncClient + anyio.run` 패턴으로 작성했다.
- BACKUP의 `guide.md`를 새 도메인 폴더로 이관하고, 새 실행 흐름과 기록 원칙을 추가했다.

영향 범위:
- 상권·부동산·입지 도메인 실행 경로.
- `/api/agents/registry`의 상권 5개 서브에이전트 구현 상태.
- `/api/agents/run`의 `trade_area_location` 요청.

되돌릴 때 확인할 점:
- `runner.py`의 `TradeAreaLocationManager` 등록 제거 여부.
- `backend/app/agents/subagents/trade_area_location/` 신규 파일 제거 여부.
- `backend/tests/test_trade_area_location.py` 제거 여부.
- `/api/agents/registry`에서 상권 5개 에이전트가 다시 `not_implemented`로 표시되는지 여부.

검증:
- `.venv` 기준 `python -m compileall -q backend/app backend/tests` 통과.
- `.venv` 기준 `python -m ruff format --check backend` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend/app backend/tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend/tests` 통과, 11 passed.
- `bash scripts/check.sh`는 현재 Windows Bash 실행 권한 문제(`E_ACCESSDENIED`)로 직접 실행하지 못해 동일 항목을 PowerShell에서 대체 실행했다.

#### 2026-04-30
수정 파일:
- `backend/app/agents/subagents/trade_area_location/trade_area_analysis.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- BACKUP의 상권분석 에이전트 리포트형 출력 개념을 새 `AgentRunResponse` 계약 안에서 선별 이식하기 위해서.

변경 내용:
- `상권분석 에이전트` 응답에 `종합 진단`, `상권 점수표`, `데이터 커버리지`, `수익성 예비진단` findings를 추가했다.
- 공통 계약에 없는 `diagnosis`, `scorecard`, `market_report` 확장 필드는 추가하지 않고, 현재 계약의 `findings`와 `next_actions` 안에 압축했다.
- 월평균 매출과 월 임대료가 함께 들어오면 월세/매출 비율을 예비 진단으로 표시한다.
- 업소수, 월평균 매출, 유동인구, 주거·직장·세대, 임대료·권리금 데이터 확보 여부를 `데이터 커버리지` finding으로 표시한다.
- 콘셉트와 배후시설이 없을 때 보강 액션을 추가했다.
- 관련 테스트를 추가했다.

영향 범위:
- 상권분석 서브에이전트(`trade_area_location_trade_area_analysis`) 응답 품질.
- `/api/agents/run`에서 상권분석 실행 시 findings와 next_actions 항목 증가.

되돌릴 때 확인할 점:
- `trade_area_analysis.py`의 리포트형 findings 추가 함수 제거 여부.
- `test_trade_area_location.py`의 리포트형 출력 검증 테스트 제거 여부.
- 기존 계약 응답 필수 필드가 유지되는지 여부.

검증:
- 이 변경 후 `.venv` 기준 검사를 실행한다.

#### 2026-04-30
수정 파일:
- `backend/app/agents/subagents/trade_area_location/store_evaluation.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- BACKUP의 입지·점포 평가 에이전트 판단축을 새 모듈 구조와 `AgentRunResponse` 계약에 맞게 이식하기 위해서.

변경 내용:
- 점포 품질을 `양호`, `보통`, `주의`, `낮은 신뢰도`로 판정하는 내부 기준을 추가했다.
- 가시성·간판, 접근성·동선, 공간·설비, 현장 기록 findings를 분리했다.
- 1층 여부, 최소 전면 폭, 최소 면적, 설비 확인 여부를 반영한다.
- 면적이 작은 경우와 설비 미확인 리스크를 추가했다.
- 현장 사진/메모가 없으면 점포 전면·입구·보행 동선·설비 사진 확보 액션을 반환한다.
- 월세 또는 권리금 입력이 있으면 임대료·권리금·계약조건 에이전트로 handoff한다.
- 관련 테스트를 추가했다.

영향 범위:
- 입지·점포 평가 서브에이전트(`trade_area_location_store_evaluation`) 응답 품질.
- `/api/agents/run`에서 해당 서브에이전트 실행 시 findings, risks, next_actions, handoff 항목.

되돌릴 때 확인할 점:
- `store_evaluation.py`의 점포 품질 판정, 가시성·간판, 접근성·동선, 공간·설비, 현장 기록 findings 제거 여부.
- `test_trade_area_location.py`의 입지·점포 평가 고도화 테스트 제거 여부.
- 임대료·권리금·계약조건 에이전트로 넘어가는 handoff가 기존 기대와 맞는지 여부.

검증:
- 이 변경 후 `.venv` 기준 검사를 실행한다.

#### 2026-04-30
수정 파일:
- `backend/app/agents/subagents/trade_area_location/competition_foot_traffic.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- BACKUP의 경쟁밀도·유동인구·고객권역 에이전트 판단축을 새 모듈 구조와 `AgentRunResponse` 계약에 맞게 이식하기 위해서.

변경 내용:
- 반경별 경쟁점 수가 있을 때 `300m/500m/1000m` 값을 detail에 표시한다.
- 유동 정보 품질을 `missing`, `partial`, `segmented`로 해석해 findings에 반영한다.
- 배후시설, 고객권역, 외부 조회 데이터 상태 findings를 추가했다.
- 고객권역 부재, 경쟁점/외부 데이터 동시 부재 리스크를 추가했다.
- 경쟁·유동·고객권역·상권 데이터가 충분하면 `입지·점포 평가 에이전트`로 handoff한다.
- 관련 테스트를 추가했다.

영향 범위:
- 경쟁밀도·유동인구·고객권역 서브에이전트(`trade_area_location_competition_foot_traffic`) 응답 품질.
- `/api/agents/run`에서 해당 서브에이전트 실행 시 findings, risks, next_actions, handoff 항목.

되돌릴 때 확인할 점:
- `competition_foot_traffic.py`의 유동 품질/배후수요/고객권역/조회 데이터 상태 findings 제거 여부.
- `test_trade_area_location.py`의 경쟁·유동 고도화 테스트 제거 여부.
- 상권분석으로 돌아가는 handoff와 점포평가로 넘어가는 handoff가 기존 기대와 맞는지 여부.

검증:
- 이 변경 후 `.venv` 기준 검사를 실행한다.

## 범위
새 에이전트를 추가하지 않고 `docs/agent-registry.md`의 기존 15~19번 에이전트만 다룬다.

| No | agent_id | 이름 | 상태 |
|---:|---|---|---|
| 15 | `trade_area_location_01` | 상권분석 에이전트 | 2단계 1차 완료 |
| 16 | `trade_area_location_02` | 입지·점포 평가 에이전트 | 4단계 1차 완료 |
| 17 | `trade_area_location_03` | 임대료·권리금·계약조건 에이전트 | 5단계 1차 완료 |
| 18 | `trade_area_location_04` | 경쟁밀도·유동인구·고객권역 에이전트 | 3단계 1차 완료 |
| 19 | `trade_area_location_05` | 부동산 리스크·현장체크 에이전트 | 6단계 1차 완료 |

## 설계 원칙
- 기존 58개 에이전트 체계를 유지한다.
- 전체 API 라우터와 오케스트레이터에 직접 연결하지 않는다.
- 가능하면 이 프로토타입 디렉토리 내부에서만 작업한다.
- 다른 디렉토리나 공통 파일을 수정해야 하면 변경 이유, 수정 파일, 영향 범위를 이 문서의 변경 로그에 반드시 기록한다.
- 입력은 `dict` 기반으로 유연하게 받고, 추후 Pydantic 모델로 고정할 수 있게 한다.
- 출력은 `docs/agent-contract.md`의 공통 응답 구조를 따른다.
- 외부 상권 API, DB, LLM 호출은 직접 고정하지 않고 `inputs`와 `tools` 경계로 둔다.
- 업종별 차이는 에이전트 복제가 아니라 `playbooks/*.md`에서 반영한다.
- 임대차, 권리금, 계약 리스크는 법률 확정 판단이 아니라 위험 신호와 전문가 검토 필요성을 표시한다.

## 작업 경계 규칙
- 기본 작업 위치는 `backend/app/agents/domain_prototypes/trade_area_location/`이다.
- 테스트 파일은 이 프로토타입 검증에 필요한 경우에만 `backend/tests/`에 둔다.
- 기존 API 라우터, 오케스트레이터, 공통 레지스트리, 플레이북, 도구 계층은 통합 단계 전까지 수정하지 않는다.
- 통합 준비 때문에 외부 파일 수정이 필요하면 먼저 수정 목적을 정리하고, 수정 후 이 문서의 변경 로그에 기록한다.
- 외부 파일 수정 기록에는 최소한 `수정 파일`, `수정 이유`, `영향 범위`, `되돌릴 때 확인할 점`을 남긴다.

## 좋은 에이전트의 기준
이 도메인의 에이전트는 단순히 설명을 잘하는 챗봇이 아니라, 창업자가 후보지 판단을 실제로 좁혀갈 수 있게 만드는 분석 단위여야 한다.

### 1. 입력 부족을 숨기지 않는다
상권 분석은 지역, 업종, 후보 점포, 경쟁점, 유동인구, 임대조건 같은 입력에 크게 의존한다. 필수 정보가 부족하면 임의로 결론을 내리지 않고, `risks`, `next_actions`, `confidence`에 부족한 정보를 드러낸다.

### 2. 판단과 조회를 분리한다
에이전트는 판단, 해석, 우선순위화, 질문 생성을 맡는다. 실제 상권 데이터 조회, 지도 검색, 임대료 비교, 계산은 `tools` 또는 외부 API 계층으로 분리한다.

### 3. 결과는 실행 가능해야 한다
출력은 "좋다/나쁘다"로 끝나면 안 된다. 사용자가 다음 현장 방문, 데이터 보강, 전문가 검토, 계약 전 확인을 바로 할 수 있게 `next_actions`를 구체적으로 만든다.

### 4. 업종별 기준을 주입받을 수 있어야 한다
같은 상권이라도 카페, 학원, 뷰티의 판단 기준은 다르다. 에이전트 코어는 공통으로 두고, 업종별 차이는 `playbooks/*.md` 또는 `inputs.playbook_context`로 받는 구조를 염두에 둔다.

### 5. 확정 판단과 리스크 신호를 구분한다
임대차, 권리금, 계약조건은 법률·재무 검토와 연결되는 고위험 영역이다. 에이전트는 확정적 조언이 아니라 위험 신호, 확인 질문, 전문가 검토 필요 여부를 반환한다.

### 6. 나중에 연결하기 쉬워야 한다
전체 구조가 바뀌어도 `request_id`, `agent_id`, `inputs`를 받아 공통 응답을 반환하는 최소 계약은 유지한다. API, DB, LLM, 툴 호출은 어댑터를 통해 붙일 수 있게 둔다.

## 현재 파일 구조
```text
backend/app/agents/domain_prototypes/trade_area_location/
  README.md
  guide.md
  __init__.py
  registry.py
  input_schema.py
  contracts.py
  runner.py
  integration.py
  integration_plan.md
  dev_server.py
  test_frontend.html
  run_dev_server.ps1
  agents/
    __init__.py
    trade_area_analysis.py
    site_evaluation.py
    lease_terms.py
    competition_footfall.py
    field_check.py
```

## 단계별 진행 계획

### 1단계: 독립 프로토타입 골격
상태: 완료

목표:
- 5개 에이전트가 독립적으로 호출될 수 있는 최소 실행 구조를 만든다.
- 아직 전체 오케스트레이터에 묶지 않고, 나중에 흡수 가능한 계약을 먼저 안정화한다.
- "데이터가 없을 때도 어떻게 정직하게 응답할지"를 기본 동작으로 만든다.

완료한 작업:
- 별도 디렉토리 생성
- 5개 서브에이전트 레지스트리 작성
- 공통 응답 생성 함수 작성
- 5개 에이전트별 초기 실행 함수 작성
- 기본 테스트 골격 작성
- 입력 데이터 표준안 초안 작성
- `runner.py`를 라우팅 전용으로 축소하고 에이전트별 실행 파일 분리

진행 기준:
- `registry.py`에는 기존 15~19번 에이전트만 있어야 한다.
- `runner.py`는 `agent_id`에 따라 5개 에이전트 중 하나를 실행해야 한다.
- 모든 응답은 `summary`, `findings`, `risks`, `next_actions`, `evidence`, `confidence`, `handoff`를 포함해야 한다.
- 외부 데이터가 없는 경우에도 실패하지 않고 낮은 신뢰도로 응답해야 한다.
- 지원하지 않는 `agent_id`는 `blocked` 상태로 반환해야 한다.

남은 작업:
- 입력 데이터 표준안의 필수/권장 구분을 2단계에서 더 정교화

입력 데이터 표준안 초안:
| 필드 | 의미 |
|---|---|
| `business_type` | 업종 또는 플레이북 ID |
| `region` | 후보 지역 |
| `stage` | 창업 단계 |
| `concept` | 매장 콘셉트 또는 창업 아이템 설명 |
| `target_customers` | 주요 고객군 |
| `playbook_context` | 업종별 플레이북에서 주입된 판단 기준 |
| `candidate_site` | 주소, 층수, 면적, 가시성, 주차, 임대료, 보증금, 권리금 등 후보 점포 정보 |
| `competitors` | 경쟁점 목록 |
| `competitor_counts_by_radius` | 300m, 500m, 1000m 등 반경별 경쟁점 수 |
| `footfall` | 시간대별 유동인구 또는 현장 관찰값 |
| `customer_area` | 도보권, 생활권, 차량권, 배달권 등 고객권역 메모 |
| `trade_area_data` | 외부 상권 API 또는 지도/통계 조회 결과 |
| `nearby_facilities` | 학교, 오피스, 지하철, 주거단지 등 배후시설 |
| `field_notes` | 현장 방문 사진, 메모, 관찰 내용 |

### 2단계: 상권분석 에이전트 정교화
상태: 1차 완료

목표:
- 후보 지역, 업종, 고객군, 경쟁점, 유동인구, 배후수요를 입력으로 받아 상권 리스크를 판단한다.
- 외부 데이터가 없을 때와 있을 때의 신뢰도 차이를 명확히 표시한다.

예정 작업:
완료한 작업:
- `trade_area_location_01` 입력 필드 기준을 `input_schema.py`와 실행 로직에 반영
- 수요, 경쟁, 접근성·유동, 소비 패턴, 외부 데이터 확보 상태를 findings로 분리
- 경쟁점 8개 이상을 경쟁 과밀 신호로 판단
- 외부 상권 데이터와 유동 정보가 있을 때 confidence를 높이도록 조정
- 입력 부족 시 data risk와 온보딩 진단 handoff를 반환
- 경쟁/유동 보강이 필요할 때 `경쟁밀도·유동인구·고객권역 에이전트` handoff를 반환
- `playbook_context` 입력을 받아 업종별 판단 기준 주입 가능성을 열어둠

남은 작업:
- 실제 플레이북 로더와 연결되는 시점에 `playbook_context` 구조 확정
- 외부 상권 API 결과 구조가 정해지면 `trade_area_data` 해석 로직 추가
- 현장 관찰값과 API 조회값의 출처를 evidence에서 더 세밀하게 분리

### 3단계: 경쟁밀도·유동인구·고객권역 에이전트 정교화
상태: 1차 완료

목표:
- 반경별 경쟁점 수, 시간대별 유동, 배후시설, 고객권역을 분리해서 해석한다.
- 향후 `trade_area_tool.py`와 가장 먼저 연결될 수 있게 한다.

완료한 작업:
- `competitor_counts_by_radius` 입력을 추가해 반경별 경쟁점 수를 받을 수 있게 함
- `customer_area` 입력을 추가해 도보권·생활권·차량권 판단 여지를 열어둠
- 경쟁밀도를 low/medium/high로 분류
- 시간대별 유동 정보가 없음/일부/분리됨 상태인지 구분
- 배후시설, 고객권역, 외부 조회 데이터 확보 상태를 findings로 분리
- 반경별 경쟁점 수, 유동, 고객권역, 외부 데이터 부족을 risks와 next_actions로 반환
- 경쟁·유동 해석이 충분하면 `입지·점포 평가 에이전트`로 handoff
- 데이터 보강이 필요하면 `상권분석 에이전트`로 handoff

남은 작업:
- 실제 상권 조회 도구가 확정되면 반경별 경쟁점 수 자동 산출 연결
- 업종별 경쟁 과밀 기준을 플레이북에서 주입받는 구조 정리
- 유동인구 절대값보다 전환 가능성을 보는 보정 기준 추가

### 4단계: 입지·점포 평가 에이전트 정교화
상태: 1차 완료

목표:
- 점포 단위의 가시성, 접근성, 면적, 동선, 주차, 설비 조건을 평가한다.
- 상권 전체 분석과 점포 개별 평가를 분리한다.

완료한 작업:
- `candidate_site` 세부 입력에 간판, 보행동선, 입구 접근성, 공간 구성, 설비 상태를 추가
- 점포 평가 축을 기본 조건, 가시성·간판, 접근성·동선, 공간·설비, 현장 기록으로 분리
- 후보 점포 정보가 없으면 high data risk를 반환
- 1층 여부, 면적 부족, 설비 미확인 리스크를 분리
- 현장 사진/메모가 있으면 confidence를 높이도록 반영
- 임대료 또는 권리금이 있으면 `임대료·권리금·계약조건 에이전트`로 handoff
- 입력 보강이 필요하면 `부동산 리스크·현장체크 에이전트`로 handoff

남은 작업:
- 업종별 최소 면적, 전면 폭, 주차 중요도 기준을 플레이북에서 주입받는 구조 정리
- 현장 사진/메모를 evidence에서 사용자 입력과 분리
- 실제 도면 또는 사진 분석이 붙을 경우 별도 도구/API 경계 정의

### 5단계: 임대료·권리금·계약조건 에이전트 정교화
상태: 1차 완료

목표:
- 임대료, 보증금, 권리금, 계약기간, 원상복구, 관리비를 검토한다.
- 재무 BEP와 법무 계약서 검토로 넘길 handoff 조건을 명확히 한다.

완료한 작업:
- `candidate_site` 세부 입력에 계약기간, 렌트프리, 원상복구, 갱신조건, 허용용도 추가
- 고정비, 권리금·회수 리스크, 계약기간, 원상복구·갱신·허용용도를 findings로 분리
- 월세, 권리금, 보증금이 높은 경우 high cost signal로 판단
- 비용 부담은 재무 리스크로, 계약 조항은 법무 리스크로 분리
- 고비용 조건이면 `손익분기점·BEP 에이전트`로 handoff
- 계약조건이 부족하면 `부동산 리스크·현장체크 에이전트`로 handoff
- 전문가 검토가 필요한 next action을 항상 포함

남은 작업:
- 실제 BEP 계산 도구와 연결될 때 월 고정비 산식 확정
- 상가임대차, 권리금, 원상복구 관련 공식 출처 evidence 분리
- 법무·계약서 에이전트와 handoff 조건 세분화

### 6단계: 부동산 리스크·현장체크 에이전트 정교화
상태: 1차 완료

목표:
- 앞선 분석 결과를 현장 방문 체크리스트와 계약 전 질문으로 변환한다.
- 사용자가 실제로 확인할 수 있는 액션 중심 결과를 만든다.

완료한 작업:
- 현장 기록, 설비 확인, 동선·가시성, 계약 전 질문을 findings로 분리
- 후보 점포 정보가 없으면 일반형 체크리스트와 high data risk 반환
- 설비 미확인, 계약조건 미확인, 현장 기록 부재를 각각 risk로 분리
- 시공업체, 임대인·중개사, 사용자 현장 방문 액션을 next_actions로 분리
- 계약조건이 부족하면 `계약서 에이전트`로 handoff
- 설비 리스크가 남아 있으면 `운영 SOP·프로세스 에이전트`로 handoff
- 현장 확인이 충분하면 `상권분석 에이전트`로 재반영 handoff

남은 작업:
- 현장 방문 체크리스트를 업종별 플레이북 기준으로 세분화
- 사진/메모/시간대 관찰값을 별도 evidence로 분리
- 실제 계약서/도면/사진 업로드가 붙을 때 입력 구조 재검토

### 7단계: 통합 준비
상태: 1차 완료

목표:
- 전체 구조가 확정되면 기존 런타임에 안전하게 흡수한다.

완료한 작업:
- 기존 API 라우터, 오케스트레이터, 공통 레지스트리는 수정하지 않음
- 프로토타입 내부에 `integration.py` 어댑터 추가
- `can_handle_agent()`로 manager_id/agent_id 처리 가능 여부를 확인할 수 있게 함
- `run_from_payload()`로 dict payload 기반 실행을 준비
- `run_from_agent_request()`로 향후 `AgentRunRequest` 객체 기반 실행을 준비
- `integration_plan.md`에 API 라우터, 오케스트레이터, 도구, 플레이북 연결 계획 정리
- `README.md`에 통합 계획 문서와 파일 구조 반영

남은 작업:
- 전체 팀의 API 라우팅 정책 확정 후 `/api/agents/run` 연결
- 오케스트레이터 task 생성 규칙 확정 후 5개 agent_id 호출 조건 반영
- `trade_area_tool.py` 확정 후 `trade_area_data`, `competitors`, `footfall` 주입 방식 연결
- 플레이북 로더 확정 후 `playbook_context` 구조 고정

### 프로토타입 테스트 프론트엔드
상태: 1차 완료

목표:
- 기존 앱 프론트엔드와 API 라우터를 건드리지 않고 브라우저에서 5개 에이전트를 직접 실행한다.

완료한 작업:
- `dev_server.py` 추가
- `test_frontend.html` 추가
- `run_dev_server.ps1` 추가
- 에이전트 선택, 샘플 입력, JSON 입력 수정, 실행 결과 렌더링 기능 추가
- `README.md`에 실행 명령과 접속 URL 추가

실행 방법:
```powershell
cd C:\project\STARTUP\backend
..\.venv\Scripts\python.exe -m uvicorn app.agents.domain_prototypes.trade_area_location.dev_server:app --host 127.0.0.1 --port 8123
```

브라우저에서 `http://127.0.0.1:8123`을 연다.

전용 스크립트 실행:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\project\STARTUP\backend\app\agents\domain_prototypes\trade_area_location\run_dev_server.ps1
```

주의:
- 현재 개발 도구 환경에서는 백그라운드 서버 유지가 되지 않아 foreground 명령으로 실행해야 한다.
- 이 서버는 프로토타입 전용이며 기존 `/api` 라우터와 연결되지 않는다.

### 8단계: 결과 리포트 고도화
상태: 1차 완료

목표:
- 단순 findings/risks 나열을 넘어 사용자가 읽을 수 있는 리포트형 결과를 만든다.

완료한 작업:
- 공통 응답에 `diagnosis`, `scorecard`, `assumptions`, `missing_data`, `questions`, `checklist`, `handoff_context` 추가
- `상권분석 에이전트`에 리포트형 출력 1차 적용
- 상권분석 summary를 조건별 결론형 문장으로 개선
- 수요, 경쟁, 접근성·유동, 소비패턴, 데이터 신뢰도 scorecard 추가
- 소상공인365/상권정보시스템 기준을 참고해 `market_report` 추가
- `market_report`를 개요, 업종분석, 매출분석, 인구분석, 지역현황, 경쟁분석, 수익성 예비진단으로 구성
- `market_report.detail_tabs`에 업소수, 매출, 유동인구, 소득, 소비, 세대수, 직장인구, 주거인구 8개 탭형 상세 분석 추가
- `market_report.data_freshness`에 데이터 기준월, 경과 개월, 최신성 상태, 보강 메모 추가
- 부족 데이터와 사용자/에이전트 질문을 별도 섹션으로 분리
- 테스트 프론트엔드에 Diagnosis, Scorecard, Market Report, 데이터 기준월, GIS Detail Tabs, Missing Data, Questions, Checklist, Assumptions 렌더링 추가

남은 작업:
- 나머지 4개 에이전트에도 리포트형 출력 확장
- 실제 소상공인365/API 연동 시 최신 가용 기준월을 조회해 `trade_area_data.period`로 주입
- score 기준을 업종별 플레이북에서 주입받도록 개선
- raw JSON이 아닌 최종 리포트용 문장/표 구조 정리

### 9단계: 상권 데이터 provider 경계 고도화
상태: 1차 진행

목표:
- 샘플 JSON을 직접 넣는 구조에서 벗어나, 향후 실제 상권 API가 연결될 수 있는 데이터 조회/정규화 경계를 만든다.
- 실제 데이터와 프로토타입 샘플 데이터를 결과에서 명확히 구분한다.

완료한 작업:
- `data_provider.py` 추가
- `trade_area_data.v1` 형태의 `_meta` 표준 필드 추가
- `auto_enrich_trade_area_data: true`일 때 프로토타입 provider가 `region`, `business_type` 기반 샘플 데이터를 주입하도록 연결
- `trade_area_data_provider: "semas"`일 때 공공데이터포털 소상공인시장진흥공단 상가(상권)정보 API 호출 provider 추가
- API 키가 현재 실행 프로세스에 없으면 `missing_key` 상태를 결과에 표시
- `market_report.data_source`로 provider, 공식 데이터 여부, 주의 메모를 반환
- 테스트 프론트엔드에 데이터 출처 섹션, 프로토타입 데이터 보강 버튼, 공공데이터 API 조회 버튼 추가
- SEMAS provider 다중 페이지 조회 추가
- 행정구 전체 업소수 대비 동종업소 비중, 업종 분포, 법정동 분포, 업소 샘플 반환 추가
- `market_report.data_coverage`로 확보/미확보 데이터와 보강 후보를 표시
- 테스트 프론트엔드에 Data Coverage와 Store Samples 렌더링 추가

남은 작업:
- `SEMAS_API_KEY`가 새 프로세스에 반영된 뒤 실제 호출 검증
- 공식 데이터의 항목별 기준월과 결측 필드 매핑
- 외부 조회 실패, 권한 없음, 최신월 없음 경로 테스트 추가
- 서울시 상권분석서비스 또는 서울 열린데이터광장 provider로 매출/유동/인구 지표 보강
- 서울 열린데이터광장 인증키(`SEOUL_OPEN_API_KEY`) 발급 후 실제 호출 검증

## 테스트 원칙
- 이 프로토타입 디렉토리의 로컬 개발 중에는 테스트를 수시로 실행한다.
- 사용자 승인 후 테스트 실행 원칙은 전체 팀원 공용 개발, 통합 검증, CI 게이트, 외부 서비스 연동 검증 단계에 적용한다.
- 최소 검증은 `backend/tests/test_trade_area_location_prototype.py`로 시작한다.
- 외부 API가 없는 상태에서는 deterministic 테스트를 우선한다.
- API/DB/LLM 연결 후에는 실패 경로와 데이터 없음 경로를 반드시 추가한다.

## 테스트 로그

### 2026-04-30
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 2 passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 5 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 25 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `fetch_sgis_trade_area_data(region='서울 마포구 연남동', business_type='cafe', sgisAdmCd='11040', sgisYear='2023')`
- 위치: `backend/`
- 결과: SGIS 실제 API 조회 성공, `status=ok`, `period=2023-12`, `resident_population=277683`, `households=123124`, `business_establishment_count=38167`, `worker_population=198800`, `row_counts={'population': 1, 'household': 1, 'company': 1}`, `is_real_data=True`
- 명령: `fetch_semas_sgis_trade_area_data(region='서울 마포구 연남동', business_type='cafe', key='11440', sgisAdmCd='11040')`
- 위치: `backend/`
- 결과: SEMAS+SGIS 병합 조회 성공, 동종업소/전체업소와 SGIS 주거인구·세대수·사업체수·직장인구 병합 확인
- 명령: `run_trade_area_location_agent(... trade_area_data_provider='semas_sgis' ...)`
- 위치: `backend/`
- 결과: 상권분석 리포트에 주거인구 `277,683`, 직장인구 `198,800`, 세대수 `123,124`, Data Coverage `전국 사업체 통계=확보` 반영 확인
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 25 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 25 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 24 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 24 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `fetch_seoul_trade_area_data(region='서울 마포구 연남동', business_type='cafe', seoulStart=1, seoulEnd=5)`
- 위치: `backend/`
- 결과: 서울시 매출/유동 컬럼 표시 매핑 확인, `sales_by_day`, `sales_by_time`, `sales_by_customer`, `footfall_by_time`이 한글 라벨과 값으로 변환됨
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 24 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `fetch_seoul_trade_area_data(region='서울 마포구 연남동', business_type='cafe', seoulStart=1, seoulEnd=5)`
- 위치: `backend/`
- 결과: 실제 API 조회 성공, `status=ok`, `period=2026-03`, `monthly_avg_sales=169107744.2`, `daily_footfall=2082838.4`, `resident_population=3767.2`, `worker_population=547.6`, `row_counts={'sales': 5, 'footfall': 5, 'resident': 5, 'worker': 5, 'store': 5}`, `is_real_data=True`
- 명령: `fetch_combined_trade_area_data(region='서울 마포구 연남동', business_type='cafe', key='11440', maxPages=2, seoulStart=1, seoulEnd=5)`
- 위치: `backend/`
- 결과: SEMAS+서울시 병합 조회 성공, `same_category=1773`, `district_total=30488`, `monthly_avg_sales=169107744.2`, `daily_footfall=2082838.4`, `resident_population=3767.2`, `worker_population=547.6`
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 24 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 24 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `fetch_semas_trade_area_data(region='서울 마포구 연남동', business_type='cafe', key='11440', maxPages=3)`
- 위치: `backend/`
- 결과: 실제 API 조회 성공, `same_category=1773`, `district_total=30488`, `share=0.0582`, `sample_count=300`, `pages=3`, `is_real_data=True`
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 23 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `fetch_semas_trade_area_data(region='서울 마포구 연남동', business_type='cafe', key='11440')`
- 위치: `backend/`
- 결과: 실제 API 조회 성공, `status=ok`, `store_count=1773`, `sample_count=10`, `is_real_data=True`
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 22 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 22 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 21 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 20 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 20 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 19 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 19 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 17 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 13 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 10 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed
- 명령: `..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q`
- 위치: `backend/`
- 결과: 7 passed
- 명령: `..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py`
- 위치: `backend/`
- 결과: All checks passed

## 변경 로그

### 2026-04-30
- `backend/app/agents/domain_prototypes/trade_area_location/` 생성
- 기존 15~19번 서브에이전트만 대상으로 하는 독립 프로토타입 방향 결정
- `registry.py`, `contracts.py`, `runner.py`, `README.md` 작성
- 기본 테스트 골격 추가
- `guide.md`를 단계별 진행 문서로 추가
- `input_schema.py`로 입력 표준안 초안 작성
- 5개 에이전트 실행 로직을 `agents/` 하위 파일로 분리
- `runner.py`를 `agent_id` 기반 라우팅 전용 파일로 정리
- 프로토타입 로컬 개발 중에는 테스트를 수시로 실행하고, 승인 필요 조건은 전체 팀원 공용 개발/통합 검증 단계에 적용하기로 정리
- 1단계 프로토타입 테스트 통과
- 기본 작업 위치를 이 프로토타입 디렉토리로 제한하고, 다른 디렉토리 수정 시 변경 로그에 수정 파일·이유·영향 범위·되돌릴 때 확인할 점을 기록하도록 작업 경계 규칙 추가
- `contracts.py`에 선택적 `handoff` 주입을 추가해 개별 에이전트가 다음 연결 에이전트를 추천할 수 있게 변경
- `agents/trade_area_analysis.py`에서 상권분석 판단 축을 수요, 경쟁, 접근성·유동, 소비 패턴, 데이터 확보 상태로 확장
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: 2단계 상권분석 정교화 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `trade_area_analysis.py`의 입력 부족, 경쟁 과밀, 외부 데이터 confidence 동작과 함께 되돌릴 것
- 2단계 상권분석 에이전트 테스트와 ruff 검사 통과
- `input_schema.py`에 `competitor_counts_by_radius`, `customer_area` 입력 필드 추가
- `agents/competition_footfall.py`에서 경쟁밀도·유동인구·고객권역 판단 축을 반경별 경쟁, 시간대별 유동, 배후수요, 고객권역, 조회 데이터 상태로 확장
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: 3단계 경쟁밀도·유동인구·고객권역 에이전트 정교화 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `competition_footfall.py`의 반경별 경쟁밀도, 유동 데이터, 고객권역 handoff 동작과 함께 되돌릴 것
- 3단계 경쟁밀도·유동인구·고객권역 에이전트 테스트와 ruff 검사 통과
- `input_schema.py`의 `candidate_site` 세부 필드에 간판, 보행동선, 입구 접근성, 공간 구성, 설비 상태 추가
- `agents/site_evaluation.py`에서 입지·점포 평가 판단 축을 기본 조건, 가시성·간판, 접근성·동선, 공간·설비, 현장 기록으로 확장
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: 4단계 입지·점포 평가 에이전트 정교화 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `site_evaluation.py`의 후보 점포 없음, 임대조건 handoff, 설비 누락 confidence 동작과 함께 되돌릴 것
- 4단계 입지·점포 평가 에이전트 테스트와 ruff 검사 통과
- `input_schema.py`의 `candidate_site` 세부 필드에 계약기간, 렌트프리, 원상복구, 갱신조건, 허용용도 추가
- `agents/lease_terms.py`에서 임대료·권리금·계약조건 판단 축을 고정비, 권리금·회수 리스크, 계약기간, 원상복구·갱신·허용용도로 확장
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: 5단계 임대료·권리금·계약조건 에이전트 정교화 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `lease_terms.py`의 고비용 signal, BEP handoff, 전문가 검토 next action 동작과 함께 되돌릴 것
- 5단계 임대료·권리금·계약조건 에이전트 테스트와 ruff 검사 통과
- `agents/field_check.py`에서 부동산 리스크·현장체크 판단 축을 현장 기록, 설비 확인, 동선·가시성, 계약 전 질문으로 확장
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: 6단계 부동산 리스크·현장체크 에이전트 정교화 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `field_check.py`의 후보 점포 없음, 계약서 handoff, 운영 SOP handoff, 상권분석 재반영 handoff 동작과 함께 되돌릴 것
- 6단계 부동산 리스크·현장체크 에이전트 테스트와 ruff 검사 통과
- `integration.py` 추가: 전체 런타임 연결 전 사용할 수 있는 얇은 어댑터 작성
- `integration_plan.md` 추가: `/api/agents/run`, 오케스트레이터, 도구, 플레이북 연결 계획 정리
- `README.md` 수정: 통합 계획 문서와 현재 파일 구조 반영
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: 7단계 통합 어댑터 동작 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `integration.py`의 can_handle_agent, run_from_payload 동작과 함께 되돌릴 것
- 7단계 통합 준비 어댑터 테스트와 ruff 검사 통과
- `dev_server.py` 추가: 프로토타입 전용 로컬 FastAPI 테스트 서버
- `test_frontend.html` 추가: 브라우저에서 5개 에이전트 샘플 입력을 실행하는 테스트 화면
- `run_dev_server.ps1` 추가: 테스트 서버 실행용 PowerShell 스크립트
- `README.md` 수정: 로컬 테스트 프론트엔드 실행 방법 추가
- 개발 환경에서 백그라운드 서버 유지가 되지 않아 foreground 실행 명령을 기준으로 안내
- `contracts.py`에 리포트형 선택 필드 추가
- `agents/trade_area_analysis.py`에 diagnosis, scorecard, market_report, assumptions, missing_data, questions, checklist, handoff_context 생성 로직 추가
- `test_frontend.html`에 리포트형 섹션, 소상공인365형 Market Report, GIS Detail Tabs 렌더링 추가
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: 8단계 상권분석 리포트형 출력 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `contracts.py`의 리포트형 선택 필드와 `trade_area_analysis.py`의 리포트 생성 함수, 테스트 프론트엔드 렌더링을 함께 되돌릴 것
- 8단계 상권분석 리포트형 출력 테스트와 ruff 검사 통과
- `agents/trade_area_analysis.py`에 기준월 최신성 판단 로직 추가
- `test_frontend.html`의 상권분석 샘플 기준월을 최근 예시로 조정하고 데이터 최신성 섹션 렌더링 추가
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: 상권분석 리포트의 `data_freshness` 필드 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `market_report.data_freshness` 생성 로직과 테스트 프론트엔드 렌더링을 함께 되돌릴 것
- `data_provider.py` 추가: 실제 API 연동 전 `trade_area_data.v1` 정규화 경계와 프로토타입 provider 구현
- `runner.py` 수정: `auto_enrich_trade_area_data` 입력이 있을 때 provider 보강을 거친 후 에이전트 실행
- `contracts.py` 수정: `trade_area_data._meta`가 있으면 provider 근거를 `evidence`에 추가
- `agents/trade_area_analysis.py` 수정: `market_report.data_source` 반환
- `test_frontend.html` 수정: 데이터 출처 표시와 프로토타입 데이터 보강 버튼 추가
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: 9단계 provider 경계와 샘플/실데이터 구분 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `data_provider.py`, `runner.py`의 enrich 호출, `contracts.py`의 provider evidence, `market_report.data_source`를 함께 되돌릴 것
- `data_provider.py` 수정: 공공데이터포털 소상공인시장진흥공단 상가(상권)정보 API provider 추가
- `data_provider.py` 수정: 최신 상가업소 API 코드 체계 기준으로 카페 업종 코드를 `I2/I212/I21201`로 조정
- `data_provider.py` 수정: SEMAS 다중 페이지 조회, 행정구 전체 업소수 조회, 동종업소 비중/업종분포/법정동분포/업소샘플 추가
- `agents/trade_area_analysis.py` 수정: `market_report.data_coverage`, `store_samples`, 동종업소 비중/분포 지표 추가
- `test_frontend.html` 수정: 공공데이터 API 조회 버튼과 `trade_area_data_provider: "semas"` 샘플 입력 추가
- `test_frontend.html` 수정: Data Coverage, Store Samples 렌더링 추가
- `data_provider.py` 수정: `seoul`, `semas_seoul` provider 추가. 서울시 상권분석서비스 매출/유동/상주/직장/점포 API 후보를 같은 `trade_area_data.v1` 계약으로 병합할 수 있게 준비
- `data_provider.py` 수정: 서울시 매출/유동 컬럼을 원본 컬럼명 대신 한글 라벨과 값으로 변환
- `agents/trade_area_analysis.py` 수정: dict 값을 키 목록만 보여주지 않고 `라벨: 값` 형태로 표시
- `test_frontend.html` 수정: SEMAS+서울시 보강 버튼 추가
- `test_frontend.html` 수정: 요일별/시간대별/성별·연령별 지표를 한 줄 텍스트 대신 카드 내부 행 형태로 렌더링
- `test_frontend.html` 수정: 기본 리포트 화면에서 Store Samples 섹션 제거
- `README.md` 수정: `store_samples`는 디버깅/원본 검증용으로 유지하되 기본 화면에는 표시하지 않는 정책 기록
- `data_provider.py` 수정: 통계청 SGIS provider 추가. `SGIS_CONSUMER_KEY`, `SGIS_CONSUMER_SECRET`으로 accessToken을 발급받고 population/household/company API를 조회해 전국 인구·가구·사업체 지표를 보강하는 경계 작성
- `data_provider.py` 수정: `semas_sgis` 병합 provider 추가
- `agents/trade_area_analysis.py` 수정: Data Coverage에 전국 사업체 통계 항목 추가
- `test_frontend.html` 수정: SEMAS+SGIS 전국 보강 버튼 추가
- `README.md` 수정: SGIS 환경변수와 `semas_sgis` 입력 예시 추가
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: SGIS provider 키 누락 상태 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `fetch_sgis_trade_area_data`, `fetch_semas_sgis_trade_area_data`, Data Coverage 항목, 프론트엔드 버튼, README 안내를 함께 되돌릴 것
- `handoff.md` 추가: 변경된 STARTUP 전체 구조로 이관할 때 필요한 대상 파일, provider 역할, 입력 예시, 적용 순서, 유지 정책 정리
- `README.md` 수정: 이관 시 `handoff.md` 우선 참고 안내 추가

## 다음 세션 인수인계 요약

### 현재 상황
- 이 프로토타입은 변경 전 `STARTUP` 구조 기준으로 `backend/app/agents/domain_prototypes/trade_area_location/` 아래에 있다.
- 다른 팀원이 전체 디렉토리와 프로젝트 진행 방향을 수정했으므로, 다음 세션에서는 새 `STARTUP` 구조의 최신 문서와 규칙을 먼저 읽어야 한다.
- 현재 프로토타입을 새 구조에 그대로 복사하면 안 된다. `handoff.md` 기준으로 에이전트 로직, provider/tool 로직, 테스트, 테스트 프론트엔드를 분리 이관해야 한다.
- 이관용 핵심 문서는 `handoff.md`다.

### 반드시 먼저 확인할 문서
다음 세션 시작 시 아래 순서로 최신 구조를 확인한다.
1. 루트 `AGENTS.md`
2. `docs/document-index.md`
3. `docs/team-common-brief.md`
4. `.agents/context/project-overview.md`
5. `.agents/context/architecture.md`
6. `docs/agent-contract.md`
7. `docs/agent-registry.md`
8. `docs/api-contract.md`
9. 새로 추가되었을 수 있는 `.agents/workflows/`, `.agents/rules/`, 도구 정책 문서
10. 현재 프로토타입의 `handoff.md`

### 현재 프로토타입의 핵심 파일
```text
backend/app/agents/domain_prototypes/trade_area_location/
  README.md
  guide.md
  handoff.md
  registry.py
  runner.py
  contracts.py
  input_schema.py
  data_provider.py
  integration.py
  integration_plan.md
  dev_server.py
  test_frontend.html
  run_dev_server.ps1
  agents/
    trade_area_analysis.py
    site_evaluation.py
    lease_terms.py
    competition_footfall.py
    field_check.py
```

### 새 구조로 이관할 때의 분리 원칙
- `agents/*.py`
  - 새 구조의 15~19번 하위 에이전트 로직 위치로 이관한다.
  - 외부 API 호출은 제거하고, 입력으로 받은 `trade_area_data`, `competitors`, `footfall`, `nearby_facilities`를 해석하는 역할로 둔다.
- `data_provider.py`
  - 새 구조의 `tools`, `services`, `integrations` 중 확정된 데이터 조회 계층으로 분리한다.
  - 권장 역할명: `trade_area_data_tool`, `trade_area_provider`, `trade_area_data_service` 중 새 규칙에 맞는 이름 사용.
- `contracts.py`
  - 새 공통 agent response builder가 있으면 그 구조에 맞춰 흡수한다.
  - 현재 확장 필드(`diagnosis`, `scorecard`, `market_report`, `data_coverage`)는 새 계약과 충돌하지 않게 조정한다.
- `dev_server.py`, `test_frontend.html`, `run_dev_server.ps1`
  - 프로토타입 검증 도구다.
  - 운영 구조에는 직접 넣지 않는다.
  - 필요하면 새 devtools 또는 story/test harness 위치로 옮긴다.
- `backend/tests/test_trade_area_location_prototype.py`
  - 새 테스트 구조에 맞춰 분해한다.
  - 에이전트 단위 테스트와 provider/tool 테스트를 분리한다.

### 현재 구현된 5개 에이전트
| agent_id | 이름 | 현재 구현 상태 |
|---|---|---|
| `trade_area_location_01` | 상권분석 에이전트 | 가장 많이 고도화됨. 리포트형 출력, provider 데이터 해석, data coverage 포함 |
| `trade_area_location_02` | 입지·점포 평가 에이전트 | 후보 점포 기본조건/가시성/동선/설비/현장 기록 평가 |
| `trade_area_location_03` | 임대료·권리금·계약조건 에이전트 | 고정비, 권리금, 계약기간, 원상복구, 허용용도 리스크 평가 |
| `trade_area_location_04` | 경쟁밀도·유동인구·고객권역 에이전트 | 반경별 경쟁, 유동, 배후수요, 고객권역 판단 |
| `trade_area_location_05` | 부동산 리스크·현장체크 에이전트 | 현장 체크리스트, 설비/계약 전 질문, handoff 판단 |

### 현재 데이터 계약
핵심 데이터 계약은 `trade_area_data.v1`이다.

필수 유지 필드:
```json
{
  "_meta": {
    "region": "",
    "business_type": "",
    "provider_id": "",
    "provider_label": "",
    "is_real_data": true,
    "normalized_at": "YYYY-MM-DD",
    "contract_version": "trade_area_data.v1"
  }
}
```

주요 분석 필드:
```text
period
store_count
same_category_store_count
district_total_store_count
district_category_share
category_distribution
legal_dong_distribution
monthly_avg_sales
district_monthly_avg_sales
sales_by_day
sales_by_time
sales_by_customer
daily_footfall
footfall_by_day
footfall_by_time
footfall_by_customer
resident_population
worker_population
households
business_establishment_count
company_distribution
income_level
consumption_level
rent_market
competition_warning
competition_index
store_samples
```

정책:
- `store_samples`는 원본 검증/디버깅용으로 응답에는 남길 수 있지만 기본 리포트 화면에는 노출하지 않는다.
- 샘플 데이터와 실데이터는 `_meta.is_real_data`로 반드시 구분한다.
- 실데이터가 아니면 리포트에서 실데이터처럼 표현하지 않는다.
- provider별 미제공 항목은 `market_report.data_coverage`에 표시한다.

### 현재 provider 상태
#### Prototype provider
- `trade_area_data_provider` 미지정 또는 `"prototype"`일 때 사용.
- 결정론 샘플 데이터 생성.
- `_meta.is_real_data=false`.
- 운영 이관 시 기본값으로 남길지 여부는 새 정책에 맞춰 결정한다.

#### SEMAS provider
- provider id: `semas_store_location_api`
- 사용 API: 공공데이터포털 소상공인시장진흥공단 상가(상권)정보 API
- 환경변수: `SEMAS_API_KEY`
- 역할:
  - 전국 업소/경쟁점
  - 업종코드/업종명
  - 주소/좌표
  - 동종업소 수
  - 행정구 전체 업소 수
  - 동종업소 비중
  - 업종/법정동 분포
- 검증 완료:
  - 마포구 카페 동종업소 수 `1773`
  - 마포구 전체 업소 수 `30488`
  - 동종업소 비중 `0.0582`
  - 샘플 300건 조회 가능

#### 서울시 provider
- provider id: `seoul_golmok_trade_area_api`
- 사용 API: 서울 열린데이터광장 우리마을가게 상권분석서비스
- 환경변수: `SEOUL_OPEN_API_KEY`
- 기본 서비스 후보:
  - `VwsmTrdarSelngQq`
  - `VwsmTrdarFlpopQq`
  - `VwsmTrdarRepopQq`
  - `VwsmTrdarWrcPopltnQq`
  - `VwsmTrdarStorQq`
- 역할:
  - 서울 지역 매출
  - 유동인구
  - 상주인구
  - 직장인구
  - 점포 지표
- 검증 완료:
  - `period=2026-03`
  - `monthly_avg_sales=169107744.2`
  - `daily_footfall=2082838.4`
  - `resident_population=3767.2`
  - `worker_population=547.6`
- 표시 개선 완료:
  - `MON_SELNG_AMT`, `TMZON_06_11_SELNG_AMT` 같은 원본 컬럼명을 화면에 그대로 노출하지 않음.
  - 요일/시간대/성별·연령별 매출과 유동을 한글 라벨과 값으로 변환.
  - 테스트 프론트엔드에서는 카드 내부 행 형태로 렌더링.

#### SGIS provider
- provider id: `sgis_national_stats_api`
- 사용 API: 통계청 SGIS OpenAPI
- 환경변수:
  - `SGIS_CONSUMER_KEY`
  - `SGIS_CONSUMER_SECRET`
- 역할:
  - 전국 주거인구
  - 가구수
  - 사업체수
  - 종사자수
- 검증 완료:
  - `period=2023-12`
  - `resident_population=277683`
  - `households=123124`
  - `business_establishment_count=38167`
  - `worker_population=198800`
  - `row_counts={'population': 1, 'household': 1, 'company': 1}`
- SEMAS+SGIS 병합 검증 완료:
  - 동종업소/전체업소와 SGIS 주거인구·세대수·사업체수·직장인구 병합 확인
  - 상권분석 리포트 Data Coverage에서 `전국 사업체 통계=확보` 확인

### 현재 지원 provider 입력 예시
#### SEMAS
```json
{
  "business_type": "cafe",
  "region": "서울 마포구 연남동",
  "auto_enrich_trade_area_data": true,
  "trade_area_data_provider": "semas",
  "trade_area_query": {
    "divId": "signguCd",
    "key": "11440",
    "numOfRows": 100,
    "pageNo": 1,
    "maxPages": 3
  }
}
```

#### SEMAS + 서울시
```json
{
  "business_type": "cafe",
  "region": "서울 마포구 연남동",
  "auto_enrich_trade_area_data": true,
  "trade_area_data_provider": "semas_seoul",
  "trade_area_query": {
    "divId": "signguCd",
    "key": "11440",
    "numOfRows": 100,
    "pageNo": 1,
    "maxPages": 3,
    "seoulStart": 1,
    "seoulEnd": 1000
  }
}
```

#### SEMAS + SGIS
```json
{
  "business_type": "cafe",
  "region": "서울 마포구 연남동",
  "auto_enrich_trade_area_data": true,
  "trade_area_data_provider": "semas_sgis",
  "trade_area_query": {
    "divId": "signguCd",
    "key": "11440",
    "numOfRows": 100,
    "pageNo": 1,
    "maxPages": 3,
    "sgisAdmCd": "11040",
    "sgisYear": "2023",
    "sgisLowSearch": "0"
  }
}
```

### 현재 환경변수
다음 환경변수는 실제 검증에 사용했다. 값은 문서에 기록하지 않는다.
```text
SEMAS_API_KEY
SEOUL_OPEN_API_KEY
SGIS_CONSUMER_KEY
SGIS_CONSUMER_SECRET
```

다음 세션에서 직접 확인할 때:
```powershell
if ($env:SEMAS_API_KEY) { "SEMAS_API_KEY=SET" } else { "SEMAS_API_KEY=NOT_SET" }
if ($env:SEOUL_OPEN_API_KEY) { "SEOUL_OPEN_API_KEY=SET" } else { "SEOUL_OPEN_API_KEY=NOT_SET" }
if ($env:SGIS_CONSUMER_KEY) { "SGIS_CONSUMER_KEY=SET" } else { "SGIS_CONSUMER_KEY=NOT_SET" }
if ($env:SGIS_CONSUMER_SECRET) { "SGIS_CONSUMER_SECRET=SET" } else { "SGIS_CONSUMER_SECRET=NOT_SET" }
```

### 마지막 검증 명령
```powershell
cd C:\project\STARTUP\backend
..\.venv\Scripts\python.exe -m pytest tests\test_trade_area_location_prototype.py -q
..\.venv\Scripts\python.exe -m ruff check app\agents\domain_prototypes\trade_area_location tests\test_trade_area_location_prototype.py
```

최근 결과:
```text
25 passed
All checks passed
```

### 다음 세션에서 해야 할 일
1. 새 STARTUP 구조의 최신 문서와 규칙을 먼저 읽는다.
2. `handoff.md`를 기준으로 이관 위치를 매핑한다.
3. 기존 프로토타입 디렉토리를 그대로 복사하지 않는다.
4. `data_provider.py`를 새 tools/services 계층으로 분리한다.
5. 에이전트 로직은 새 subagent 구조로 이관한다.
6. 새 공통 응답 계약에 맞춰 `contracts.py` 역할을 흡수하거나 제거한다.
7. 테스트를 새 구조에 맞게 분해한다.
8. 새 구조에서 provider 실호출 테스트는 환경변수 확인 후 실행한다.
9. 이관 중 다른 디렉토리 수정이 필요하면 새 규칙에 맞는 문서/변경 로그에 반드시 기록한다.

### 다음 세션 첫 메시지에 유용한 문장
다음 세션을 열 때 아래처럼 시작하면 좋다.

```text
이전 세션에서 상권·부동산·입지 프로토타입을 backend/app/agents/domain_prototypes/trade_area_location/에 만들었고, handoff.md와 guide.md에 이관 요약을 남겼다. 새 STARTUP 구조의 최신 AGENTS.md/docs를 먼저 읽고, handoff.md 기준으로 새 구조에 맞는 이관 계획을 세워줘.
```
- `README.md` 수정: `SEOUL_OPEN_API_KEY`, `semas_seoul` 입력 예시, 서울시 서비스 후보 안내 추가
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: 서울시 provider 키 누락 상태 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `fetch_seoul_trade_area_data`, `fetch_combined_trade_area_data`, 프론트엔드 버튼, README 안내를 함께 되돌릴 것
- `README.md` 수정: SEMAS provider 입력 예시와 `SEMAS_API_KEY` 설정 안내 추가
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: SEMAS API 키 누락 시 `missing_key` 상태 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `data_provider.py`의 `fetch_semas_trade_area_data`, 프론트엔드 버튼, README 안내를 함께 되돌릴 것
- `backend/tests/test_trade_area_location_prototype.py` 수정
  - 수정 이유: 데이터 커버리지와 심화 지표 미확보 안내 검증
  - 영향 범위: 프로토타입 전용 테스트만 영향
  - 되돌릴 때 확인할 점: `market_report.data_coverage`, `store_samples`, 테스트 프론트엔드 렌더링을 함께 되돌릴 것
## 2026-04-30 추가 진행 로그 - lease_terms 고도화

기록 시각: 2026-04-30 17:24:27 +09:00

수정 파일:
- `backend/app/agents/subagents/trade_area_location/lease_terms.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 백업 프로토타입의 임대료·권리금·계약조건 판단을 새 STARTUP 서브에이전트 구조에 맞게 이관한다.
- 공통 계약 필드는 변경하지 않고, 도메인 폴더 내부 파일에서만 비용·계약 리스크 판단을 확장한다.

변경 내용:
- 월세, 관리비, 보증금, 권리금, 계약기간을 분리해 고정비 구조와 권리금 회수 리스크를 판단한다.
- 원상복구, 갱신조건, 허용용도 누락 여부를 계약 리스크로 표시한다.
- 높은 월세/보증금/권리금이면 `finance_tax_bep_analysis`로 handoff한다.
- 비용이 과도하지 않으면 `trade_area_location_site_risk_check`로 이어지게 유지한다.
- 후보지 누락, 짧은 계약기간, 누락 조항을 검증하는 테스트를 추가한다.

영향 범위:
- 상권분석 도메인 내부 임대조건 서브에이전트와 해당 도메인 테스트에 한정된다.
- 공통 파일은 수정하지 않았다.

검증:
- `.venv` 기준 ruff, mypy, pytest 실행 예정.

검증 완료:
- `.venv` 기준 `ruff format --check backend`, `ruff check backend`, `mypy backend\app backend\tests --ignore-missing-imports`, `pytest -q backend\tests` 통과. pytest 결과: 19 passed.

## 2026-04-30 추가 진행 로그 - site_risk_check 고도화

기록 시각: 2026-04-30 17:24:27 +09:00

수정 파일:
- `backend/app/agents/subagents/trade_area_location/site_risk_check.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 백업 프로토타입의 부동산 리스크·현장체크 판단을 새 STARTUP 서브에이전트 구조에 맞게 이관한다.
- 현장 방문 전후 확인 항목을 설비, 동선·가시성, 계약 전 질문, 현장 기록으로 분리해 모듈화한다.

변경 내용:
- 후보 점포가 없을 때 일반 현장체크 입력 보강을 요구한다.
- 설비 누락은 operation 리스크로, 계약 특약 누락은 legal 리스크로, 동선·가시성 누락은 market 리스크로 분리한다.
- 계약 특약 누락 시 `legal_compliance_contract_review`로 handoff한다.
- 설비 리스크가 중심이면 `operation_sop_process`로 handoff한다.
- 현장 입력이 충분하면 `trade_area_location_trade_area_analysis`로 되돌려 상권·입지 종합 판단에 재반영한다.
- 후보지 누락, 계약 검토 우선, 현장 입력 완료 후 상권분석 재반영 테스트를 추가한다.

영향 범위:
- 상권분석 도메인 내부 현장체크 서브에이전트와 해당 도메인 테스트에 한정된다.
- 공통 파일은 수정하지 않았다.

검증:
- `.venv` 기준 ruff, mypy, pytest 실행 예정.

검증 완료:
- `.venv` 기준 `ruff format --check backend`, `ruff check backend`, `mypy backend\app backend\tests --ignore-missing-imports`, `pytest -q backend\tests` 통과. pytest 결과: 22 passed.

## 2026-04-30 추가 진행 로그 - 도메인 매니저 자동 서브에이전트 선택

기록 시각: 2026-04-30 17:24:27 +09:00

수정 파일:
- `backend/app/agents/domain_managers/trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/site_risk_check.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 오케스트레이터는 도메인을 호출하고, 호출된 도메인 매니저가 입력을 분석해 필요한 서브에이전트만 선택·실행한다는 합의 구조를 코드에 반영한다.
- LLM 도입 전에도 테스트 가능한 규칙 기반 선택기를 먼저 두어 자동 실행 계약을 안정화한다.

변경 내용:
- `inputs.auto_select_subagents=true`이면 `TradeAreaLocationManager`가 입력을 보고 서브에이전트 목록을 선택한다.
- 기본은 `trade_area_location_trade_area_analysis`를 실행한다.
- 경쟁/유동/상권 데이터가 있으면 `trade_area_location_competition_foot_traffic`을 추가한다.
- 후보 점포가 있으면 `trade_area_location_store_evaluation`을 추가한다.
- 월세, 보증금, 권리금, 계약기간, 특약 정보가 있으면 `trade_area_location_lease_terms`를 추가한다.
- 현장기록, 설비, 동선, 가시성, 계약 특약 확인 신호가 있으면 `trade_area_location_site_risk_check`를 추가한다.
- 선택된 서브에이전트 응답을 하나의 도메인 매니저 응답으로 통합한다.
- 현장체크 handoff의 운영 매니저 ID를 레지스트리 기준 `operations_it` / `operations_it_sop_process`로 정렬했다.
- 자동 선택 통합 응답 테스트를 추가한다.

LLM 적용 방향:
- 현재 단계에서는 LLM 없이 결정 규칙으로 선택한다.
- 이후 LLM은 사용자 자연어와 context를 구조화 입력으로 변환하거나, 규칙 기반 선택 결과를 보조 검토하는 레이어로 붙인다.
- 공통 계약을 바꾸지 않기 위해 우선 `inputs.auto_select_subagents` 플래그를 사용한다.

영향 범위:
- 상권분석 도메인 매니저와 도메인 내부 현장체크 handoff 정합성에 한정된다.
- 공통 API 계약과 registry 파일은 수정하지 않았다.

검증:
- `.venv` 기준 ruff, mypy, pytest 실행 예정.

검증 완료:
- `.venv` 기준 `ruff format --check backend`, `ruff check backend`, `mypy backend\app backend\tests --ignore-missing-imports`, `pytest -q backend\tests` 통과. pytest 결과: 23 passed.

## 2026-05-04 추가 진행 로그 - 상권 실데이터 provider/tool 1차 이관

기록 시각: 2026-05-04 08:37:32 +09:00

수정 파일:
- `backend/app/tools/trade_area_tool.py`
- `backend/app/agents/domain_managers/trade_area_location.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- BACKUP 프로토타입의 `data_provider.py`에 있던 SEMAS, 서울시, SGIS 상권 데이터 조회 경계를 새 STARTUP 구조의 tool 계층으로 이관한다.
- 에이전트는 외부 API를 직접 호출하지 않고, 도메인 매니저가 명시적 요청이 있을 때 tool/provider로 데이터를 보강한 뒤 기존 서브에이전트에 `inputs.trade_area_data`로 주입하는 구조를 만든다.

변경 내용:
- 기존 placeholder `backend/app/tools/trade_area_tool.py`를 상권 데이터 tool로 확장했다.
- BACKUP provider의 `trade_area_data.v1` 정규화, prototype, SEMAS, 서울시, SGIS, SEMAS+서울시, SEMAS+SGIS provider 함수를 새 tool 위치로 이관했다.
- `TradeAreaLocationManager`가 `inputs.auto_enrich_trade_area_data=true`일 때 `enrich_trade_area_inputs()`를 호출하도록 연결했다.
- `request.region`, `request.business_type`이 있을 경우 provider 입력에 보강해 기존 `/api/agents/run` 계약을 유지했다.
- provider 조회 실패 또는 API 키 누락 시 응답의 `findings`, `risks`, `next_actions`에 조회 상태가 드러나도록 했다.
- `SEMAS_API_KEY` 누락 시 실데이터 조회 실패가 응답에 표시되는 테스트를 추가했다.
- `prototype` provider 보강이 기존 서브에이전트 응답으로 주입되는 테스트를 추가했다.

현재 지원 입력 예:
```json
{
  "request_id": "manual_trade_area_real_data",
  "business_type": "cafe",
  "region": "서울 마포구 연남동",
  "manager_id": "trade_area_location",
  "agent_id": "trade_area_location_trade_area_analysis",
  "inputs": {
    "auto_enrich_trade_area_data": true,
    "trade_area_data_provider": "semas",
    "trade_area_query": {
      "divId": "signguCd",
      "key": "11440",
      "numOfRows": 100,
      "pageNo": 1,
      "maxPages": 3
    }
  }
}
```

실데이터 provider 환경변수:
- SEMAS: `SEMAS_API_KEY`
- 서울시: `SEOUL_OPEN_API_KEY`
- SGIS: `SGIS_CONSUMER_KEY`, `SGIS_CONSUMER_SECRET`

영향 범위:
- 상권분석 도메인 매니저의 `/api/agents/run` 실행 경로.
- `inputs.auto_enrich_trade_area_data=true`로 명시한 요청만 provider 조회를 수행한다.
- 기존 수동 `inputs.trade_area_data` 주입 방식과 5개 서브에이전트 파일의 판단 로직은 유지했다.
- 공통 API 계약, registry, schema는 수정하지 않았다.

되돌릴 때 확인할 점:
- `backend/app/tools/trade_area_tool.py`를 placeholder 상태로 되돌릴지 여부.
- `TradeAreaLocationManager`의 `_enrich_request`, `_with_provider_status` 호출 제거 여부.
- provider 관련 테스트 2개 제거 여부.
- `inputs.auto_enrich_trade_area_data` 요청에서 더 이상 실데이터 보강이 일어나지 않는지 확인.

검증:
- `.venv` 기준 `python -m ruff format --check backend` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 25 passed.
- `bash scripts/check.sh`는 Windows Bash 실행 권한 문제(`E_ACCESSDENIED`)로 실패해 위 개별 게이트로 대체 검증했다.

실 API 확인:
- 현재 실행 환경에서 `SEMAS_API_KEY`, `SEOUL_OPEN_API_KEY`, `SGIS_CONSUMER_KEY`, `SGIS_CONSUMER_SECRET`은 모두 설정되어 있다.
- 샌드박스 내부 네트워크에서는 SEMAS 호출이 `[WinError 10013]`으로 차단되었다.
- 네트워크 권한 승인 후 SEMAS 실제 호출 성공.
- 확인 요청: `region='서울 마포구 연남동'`, `business_type='cafe'`, `divId='signguCd'`, `key='11440'`, `numOfRows=10`, `maxPages=1`
- SEMAS 결과: `status=ok`, `is_real_data=True`, `same_category_store_count=1773`, `district_total_store_count=30488`, `period=2026-04`
- `TradeAreaLocationManager().run()` 통합 경로에서도 SEMAS 데이터가 주입되어 `상권분석 에이전트` 응답의 `데이터 출처 상태`, `데이터 커버리지`, `ev_trade_area_data`, `ev_trade_area_provider_status`에 반영됨을 확인했다.

provider 전략 결정:
- 현재 `trade_area_data_provider` 값으로 `semas`, `seoul`, `sgis`, `semas_seoul`, `semas_sgis`를 직접 지정하는 방식은 개발/검증 단계의 옵션이다.
- 이 옵션은 API 키 누락, 네트워크 실패, provider별 데이터 미제공 상태를 분리해 확인하기 위해 유지한다.
- 최종 사용자 흐름에서는 사용자가 매번 provider를 지정하지 않게 한다.
- 최종 기본 방향은 `inputs.auto_enrich_trade_area_data=true`만 있어도 도메인 매니저 또는 tool 계층이 기본 provider 전략을 선택하는 방식이다.
- 서울 지역 상권분석의 기본 전략 후보는 SEMAS + 서울시 + SGIS 병합이다.
- 병합 역할:
  - SEMAS: 업소 수, 동종업소, 경쟁점, 업종 분포, 법정동 분포
  - 서울시 상권분석서비스: 매출, 유동인구, 상주인구, 직장인구, 점포 지표
  - SGIS: 인구, 가구, 사업체, 종사자 통계
- 다음 구현 후보는 `trade_area_data_provider="auto"` 또는 `"full"` 전략을 추가해 3개 API를 한 번에 조회하고 `trade_area_data.v1`로 병합하는 것이다.
- 에이전트의 책임은 계속 조회가 아니라 병합된 `trade_area_data` 해석이며, 실제 조회/병합은 tool/provider 계층 책임으로 유지한다.

## 2026-05-04 추가 진행 로그 - 로컬 LLM 서브에이전트 선택 보조

기록 시각: 2026-05-04 13:26:10 +09:00

수정 파일:
- `backend/app/agents/domain_managers/trade_area_location.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 상권 도메인 매니저가 기존 규칙 기반 선택만으로는 자연어에 숨어 있는 임대차, 현장체크, 경쟁/유동 신호를 충분히 반영하기 어렵다.
- 로컬 LLM을 최종 결정권자가 아니라 규칙 기반 선택을 보조하는 레이어로 붙여, 공식 5개 서브에이전트 중 필요한 항목을 보강 선택하게 한다.

변경 내용:
- `inputs.use_llm_subagent_selection=true`일 때만 LLM 선택 보조를 사용한다.
- 기존 `_select_subagents()`의 규칙 기반 선택을 먼저 수행한 뒤 LLM 추천 결과를 병합한다.
- LLM system prompt는 공식 5개 서브에이전트 ID만 선택하도록 제한한다.
- LLM 응답은 JSON 객체 `{"agent_ids": [...], "reason": "..."}` 형식을 기대한다.
- JSON 응답에 코드블록이나 앞뒤 텍스트가 섞여도 가능한 범위에서 파싱한다.
- LLM이 비공식 ID를 반환하면 무시한다.
- LLM 호출 실패 또는 파싱 실패 시 기존 규칙 기반 선택으로 fallback한다.
- 도메인 매니저 통합 응답에 `서브에이전트 선택 방식` finding을 추가해 규칙 기반/LLM 보조 여부와 이유를 표시한다.
- 테스트에서는 실제 LLM 호출 대신 `llm_client.complete`를 monkeypatch해 LLM 추천 병합 경로를 검증했다.

현재 사용 예:
```json
{
  "business_type": "cafe",
  "region": "서울 마포구 연남동",
  "manager_id": "trade_area_location",
  "agent_id": "trade_area_location_trade_area_analysis",
  "inputs": {
    "auto_select_subagents": true,
    "use_llm_subagent_selection": true,
    "message": "홍대에서 카페를 열고 싶은데 월세와 권리금 계약조건, 현장 체크까지 같이 확인하고 싶어요."
  }
}
```

실 LLM 확인:
- `llm_client.py`는 `LLM_BASE_URL/chat/completions` OpenAI 호환 형식으로 호출한다.
- 현재 기본 연결값은 `LLM_PROVIDER=ollama`, `LLM_BASE_URL=http://ai.softline.co.kr:10909/v1`, `LLM_MODEL=gemma4:26b`다.
- 샌드박스 내부 네트워크에서는 LLM 호출이 `[WinError 10013]`으로 차단되었다.
- 네트워크 권한 승인 후 로컬 LLM 호출 성공, `OK` 응답 확인.
- `TradeAreaLocationManager().run()` 실 LLM 경로에서 자연어 입력의 월세/권리금/계약조건/현장체크 신호를 근거로 `trade_area_location_lease_terms`, `trade_area_location_site_risk_check`가 추가 선택되는 것을 확인했다.

영향 범위:
- `inputs.auto_select_subagents=true`이고 `inputs.use_llm_subagent_selection=true`인 상권 도메인 요청에 한정된다.
- 플래그가 없으면 기존 규칙 기반 선택만 사용한다.
- 공통 API 계약, registry, schema는 수정하지 않았다.

되돌릴 때 확인할 점:
- `TradeAreaLocationManager`의 LLM prompt, LLM 파싱, LLM 병합 선택 함수를 제거할지 여부.
- `서브에이전트 선택 방식` finding 유지 여부.
- LLM 선택 보조 테스트 제거 여부.

검증:
- `.venv` 기준 `python -m ruff format --check backend` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 26 passed.

## 2026-05-04 설계 메모 - 업종별 차이와 playbook 역할

기록 시각: 2026-05-04

핵심 결정:
- 카페, 학원, 뷰티처럼 업종이 달라져도 상권분석 에이전트를 업종별로 새로 만들지 않는다.
- `상권분석 에이전트 + playbook context` 조합으로 업종별 판단 기준을 다르게 적용한다.
- 이는 프로젝트 공통 원칙인 "업종별 차이는 `playbooks/*.md`에 작성하고, 에이전트 수를 늘리지 않는다"를 상권 도메인에 적용한 것이다.

역할 분리:
```text
에이전트 = 판단 엔진, 해석, 리스크, 우선순위, 다음 질문 생성
playbook = 업종별 판단 기준, 중요 질문, 리스크 기준, 체크리스트
tool/API = 실제 상권/매출/유동/인구/업소 데이터 조회
DB = 사용자 상태, 프로젝트, 문서, 실행 로그 저장
```

예시:
```text
카페 상권분석
- 유동인구, 가시성, 1층 여부, 간판, 테이크아웃 동선 중요
- 경쟁점 밀도와 차별화 중요
- 점심/저녁/주말 유동, 객단가, 회전율 중요

학원 상권분석
- 주거지, 학교, 아파트단지, 학부모 동선 중요
- 저녁 시간대 접근성, 픽업/드롭 동선 중요
- 과목/학년/가격대별 경쟁 구분 중요
- 소음, 용도 제한, 안전한 출입, 엘리베이터 여부 중요
```

최종 실행 흐름 후보:
```text
사용자: "서울 마포구에서 학원을 창업하고 싶어요"
→ 오케스트레이터가 business_type=academy 또는 active_playbooks=["academy"]로 분류
→ academy playbook을 읽거나 요약 context로 주입
→ trade_area_location 도메인 매니저 호출
→ 상권분석 에이전트가 같은 상권 데이터라도 학원 기준으로 해석
→ 결과는 학원식 수요/입지/동선/경쟁 기준을 강조
```

현재 상태:
- `AgentRunRequest`에는 `business_type`, `active_playbooks`, `inputs.playbook_context`를 받을 수 있는 경로가 있다.
- 상권분석 로직은 아직 playbook 내용을 강하게 반영하지는 않는다.
- 다음 고도화 후보는 `active_playbooks` 또는 `inputs.playbook_context`를 상권분석 scorecard, data coverage, next_actions, risks에 반영하는 것이다.

주의:
- `카페 상권분석 에이전트`, `학원 상권분석 에이전트`, `뷰티 상권분석 에이전트`처럼 별도 에이전트를 만들지 않는다.
- 공식 58개 에이전트 체계를 유지하고, 업종별 차이는 playbook과 입력 context로 흡수한다.

## 2026-05-04 설계 메모 - playbook 확장 전략

기록 시각: 2026-05-04

핵심 결정:
- 창업 업종은 너무 많으므로 모든 세부 업종 playbook을 미리 만들지 않는다.
- 모든 업종마다 거대한 playbook을 만들면 유지보수가 어렵고, 에이전트 판단 기준도 중복된다.
- playbook은 `공통 창업 playbook + 업종군 playbook + 세부 업종 mini-profile` 조합으로 확장한다.

권장 구조:
```text
1. 공통 창업 playbook
   - 모든 창업에 공통 적용
   - 시장성, 고객, 입지, 비용, 법무, 세무, 운영, 마케팅 기본 질문

2. 업종군 playbook
   - 음식점/카페
   - 교육/학원
   - 뷰티/서비스
   - 온라인 쇼핑몰
   - SaaS/기술창업
   - 제조/소상공인
   - 프랜차이즈
   - 의료/헬스케어 등

3. 세부 업종 mini-profile
   - 카페, 디저트 카페, 스터디카페
   - 영어학원, 수학학원
   - 네일샵, 피부관리실
   - 반찬가게 등
```

조합 예:
```text
"영어학원"
→ 공통 창업 playbook
→ 교육/학원 playbook
→ 영어학원 mini-profile

"디저트 카페"
→ 공통 창업 playbook
→ 음식점/카페 playbook
→ 디저트 카페 mini-profile
```

playbook에 담아야 할 내용:
- 긴 설명문보다 에이전트가 판단에 사용할 기준값과 질문 목록을 우선한다.
- 포함 후보:
  - 적용 업종
  - 핵심 고객
  - 상권/입지 판단 기준
  - 경쟁 판단 기준
  - 비용 판단 기준
  - 법무/인허가 체크
  - 에이전트별 우선 질문
  - 업종별 리스크 신호
  - 다음 도메인 handoff 기준

교육/학원 playbook 예:
```text
상권/입지 판단 기준
- 학교, 아파트단지, 주거 밀집도
- 학부모 이동 동선
- 저녁 시간대 접근성
- 픽업/드롭 가능성
- 안전한 출입 동선

경쟁 판단 기준
- 같은 과목 경쟁
- 같은 학년대 경쟁
- 가격대 경쟁
- 브랜드 학원과 개인 학원의 차이

법무/인허가 체크
- 학원 설립 등록
- 교습소/개인과외 구분
- 소방/안전
- 용도 적합성
- 간판/소음 민원 가능성
```

권장 초기 구축 순서:
```text
1. common.md
2. food_beverage.md
3. education.md
4. beauty_service.md
5. ecommerce.md
6. saas.md
```

현재 `playbooks/cafe.md`, `playbooks/academy.md`, `playbooks/beauty.md`, `playbooks/ecommerce.md`, `playbooks/saas.md`는 대표 업종 샘플로 유지한다.
나중에 구조를 정리할 경우 아래 형태를 검토한다.

```text
playbooks/
  common.md
  groups/
    food-beverage.md
    education.md
    beauty-service.md
    ecommerce.md
    saas.md
  profiles/
    cafe.md
    dessert-cafe.md
    study-cafe.md
    academy.md
    english-academy.md
    nail-shop.md
    beauty-salon.md
```

주의:
- 지금 당장 playbook 폴더 구조를 크게 바꾸지는 않는다.
- 먼저 설계 원칙을 확정하고, 실제 사용 로그와 반복 질문을 보며 점진적으로 추가한다.
- 에이전트는 공통 로직을 유지하고, playbook 조합으로 판단 기준만 바꾼다.

## 2026-05-04 설계 메모 - 상권분석 필요 창업 유형 분류표

기록 시각: 2026-05-04

목적:
- 모든 창업에 상권·부동산·입지 도메인을 호출하면 안 된다.
- 오케스트레이터가 사용자 입력을 보고 상권분석 도메인을 호출해야 하는지 먼저 판단할 수 있어야 한다.
- 상권분석이 필요한 경우에도 5개 서브에이전트를 모두 실행하지 않고, 창업 유형과 입력 수준에 맞게 필요한 범위를 고른다.

기본 판단 축:
```text
location_dependency
- high: 점포 위치와 지역 수요가 매출/허가/운영에 직접 영향
- medium: 지역성이나 물리 공간은 있으나 전통적 상권분석이 핵심은 아님
- low: 온라인/원격/비점포 중심으로 상권분석 우선순위가 낮음
- none: 상권·점포·임대차 판단이 거의 불필요

trade_area_relevance
- required: 상권분석 도메인 호출 권장
- optional: 조건부 호출
- not_applicable: 기본적으로 호출하지 않음
```

### A. 상권분석 필수 유형

판단 기준:
- 고객이 특정 지역/점포를 방문한다.
- 유동인구, 배후수요, 경쟁점, 점포 조건, 임대료가 매출에 직접 영향을 준다.
- 후보지 선택 전후로 입지 리스크와 임대차 검토가 필요하다.

대표 업종:
```text
카페, 음식점, 술집, 베이커리, 디저트샵
편의점, 무인점포, 소매점, 반찬가게
미용실, 네일샵, 피부관리실, 마사지샵
학원, 교습소, 공부방, 스터디카페
헬스장, 필라테스, 요가, 병원/의원, 약국
키즈카페, 실내놀이터, 반려동물 미용/호텔
```

권장 도메인/서브에이전트:
```text
trade_area_location_trade_area_analysis: 필수
trade_area_location_competition_foot_traffic: 필수에 가까움
trade_area_location_store_evaluation: 후보 점포가 있으면 필수
trade_area_location_lease_terms: 임대료/보증금/권리금/계약 검토 시 필수
trade_area_location_site_risk_check: 계약 전/현장 방문 전후 필수
```

오케스트레이터 처리:
```text
location_dependency=high
trade_area_relevance=required
trade_area_location 도메인 호출
```

### B. 상권분석 조건부 필요 유형

판단 기준:
- 물리 공간이나 지역 고객은 있지만, 전통적 보행 상권보다 운영/물류/허가/채널이 더 중요할 수 있다.
- 후보지가 있거나 지역 기반 영업을 할 때만 상권·입지 검토가 필요하다.

대표 업종:
```text
공방, 클래스룸, 스튜디오, 공유오피스 기반 창업
배달전문점, 밀키트/반찬 제조, 소규모 제조
방문 서비스, 출장 서비스, B2B 지역 영업
창고형 판매, 물류 거점, 작은 사무실이 필요한 온라인 사업
프랜차이즈 가맹 검토
```

권장 도메인/서브에이전트:
```text
trade_area_location_trade_area_analysis: 지역 고객/입지 의존도가 있으면 실행
trade_area_location_store_evaluation: 후보 공간이 있으면 실행
trade_area_location_lease_terms: 임대차가 있으면 실행
trade_area_location_site_risk_check: 설비/용도/현장 리스크가 있으면 실행
competition_foot_traffic: 배달권/고객권역/지역 경쟁이 중요할 때 실행
```

오케스트레이터 처리:
```text
location_dependency=medium
trade_area_relevance=optional
후보지, 임대차, 지역 고객, 배달권, 현장 방문 신호가 있을 때 trade_area_location 호출
```

### C. 상권분석 낮은 우선순위 유형

판단 기준:
- 매출이 오프라인 방문 상권보다 온라인 채널, 콘텐츠, 제품력, 광고, 파트너십에 더 의존한다.
- 사무실이 있더라도 고객 방문 매장이 아니라 내부 운영 공간이다.

대표 업종:
```text
온라인 쇼핑몰 단독
콘텐츠/크리에이터 사업
앱 서비스, 플랫폼, SaaS
B2B 솔루션, 원격 컨설팅
디지털 상품, 교육 콘텐츠 판매
온라인 마케팅 대행, 개발 외주, 디자인 스튜디오
```

권장 도메인:
```text
market_validation
marketing_gtm
finance_tax
legal_compliance
operations_it
```

상권 도메인 호출 조건:
```text
사무실/스튜디오/창고/촬영공간/오프라인 고객 접점이 명시된 경우에만 optional 호출
```

오케스트레이터 처리:
```text
location_dependency=low
trade_area_relevance=optional 또는 not_applicable
상권분석은 기본 호출하지 않음
```

### D. 상권분석 제외 유형

판단 기준:
- 점포, 지역, 임대차, 고객 방문 공간이 현재 의사결정에 거의 없다.
- 상권분석보다 시장검증, 기술타당성, 법무, GTM, 재무가 먼저다.

대표 업종:
```text
순수 SaaS
순수 앱/웹 플랫폼
온라인 구독 서비스
IP/콘텐츠 라이선싱
원격 B2B 컨설팅
기술 R&D 중심 창업
```

오케스트레이터 처리:
```text
location_dependency=none
trade_area_relevance=not_applicable
trade_area_location 도메인 기본 미호출
```

### 분류 결과 예시

| 사용자 입력 | location_dependency | trade_area_relevance | 처리 |
|---|---|---|---|
| "홍대에서 디저트 카페 창업" | high | required | 상권분석 도메인 호출 |
| "마포구에서 수학학원 창업" | high | required | 상권분석 + 임대/현장체크 호출 |
| "배달전문 치킨집 창업" | medium | optional | 배달권/임대/설비 중심 조건부 호출 |
| "온라인 쇼핑몰 창업" | low | optional | 기본 미호출, 창고/사무실 있으면 조건부 호출 |
| "AI 회계 SaaS 창업" | none | not_applicable | 상권분석 미호출 |
| "유튜브 콘텐츠 사업" | none | not_applicable | 상권분석 미호출 |

### 다음 구현 후보

1. `business_type`, `active_playbooks`, `inputs.message`를 보고 `location_dependency`를 분류하는 helper 추가.
2. 오케스트레이터가 도메인 호출 전에 `trade_area_relevance`를 확인하도록 설계.
3. 상권 도메인 내부에서는 `trade_area_relevance=optional`일 때 후보지/임대차/현장 신호가 있는 경우만 세부 에이전트를 실행.
4. LLM 도메인 선택 prompt에도 이 분류표를 요약해 넣는다.
5. 분류 결과를 응답 또는 실행 로그에 남겨, 왜 상권분석을 호출했는지 설명 가능하게 한다.

주의:
- 이 분류표는 오케스트레이터와 playbook 설계의 기준이며, 에이전트 수를 늘리는 근거가 아니다.
- 애매한 업종은 사용자에게 "고객 방문 점포가 필요한가?", "후보지가 있는가?", "임대차 계약을 검토 중인가?"를 먼저 물어본다.

## 2026-05-04 추가 진행 로그 - 상권분석 호출 필요도 helper 구현

기록 시각: 2026-05-04 16:31:41 +09:00

수정 파일:
- `backend/app/agents/subagents/trade_area_location/relevance.py`
- `backend/app/agents/orchestrator.py`
- `backend/tests/test_trade_area_location.py`
- `backend/tests/test_agent_runtime.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 창업이라고 해서 모든 경우에 상권·부동산·입지 도메인이 필요한 것은 아니다.
- 오케스트레이터가 상권 도메인을 호출하기 전에 `location_dependency`와 `trade_area_relevance`를 판단할 수 있는 기준 함수가 필요하다.

변경 내용:
- `classify_trade_area_relevance()` helper를 추가했다.
- helper는 `business_type`, `active_playbooks`, `message`, `inputs`를 보고 다음 값을 반환한다.
```json
{
  "location_dependency": "high|medium|low|none",
  "trade_area_relevance": "required|optional|not_applicable",
  "should_call_trade_area": true,
  "reason": "판단 이유"
}
```
- 카페, 음식점, 학원, 뷰티, 헬스장, 병원/약국 등 고객 방문형 업종은 `required`로 분류한다.
- SaaS, 소프트웨어, 온라인 구독, R&D 중심 창업은 `not_applicable`로 분류한다.
- 온라인 쇼핑몰, 콘텐츠, 앱/플랫폼 등은 기본적으로 낮은 우선순위지만, 창고/사무실/후보지/임대차 같은 물리 공간 신호가 있으면 `optional` 호출로 분류한다.
- 오케스트레이터가 기존 `business_type in {cafe, academy, beauty}` 조건 대신 helper의 `should_call_trade_area` 값을 보고 `trade_area_location` 매니저를 선택하도록 변경했다.
- 오케스트레이션 응답에 `trade_area_relevance` 판단 결과를 포함했다.

검증한 대표 사례:
```text
"홍대에서 디저트 카페 창업"
→ location_dependency=high
→ trade_area_relevance=required
→ trade_area_location 호출

"AI 회계 SaaS"
→ location_dependency=none
→ trade_area_relevance=not_applicable
→ trade_area_location 미호출

"온라인 쇼핑몰인데 작은 창고와 사무실 후보지 검토"
→ location_dependency=medium
→ trade_area_relevance=optional
→ trade_area_location 호출
```

영향 범위:
- `/api/agents/orchestrate`의 `selected_manager_ids`에 영향을 준다.
- `/api/agents/run`으로 직접 `trade_area_location`을 호출하는 경로는 변경하지 않았다.
- 공통 registry, schema, API 계약은 수정하지 않았다.

되돌릴 때 확인할 점:
- `backend/app/agents/orchestrator.py`에서 helper 사용을 제거하고 기존 business_type 조건으로 되돌릴지 여부.
- `trade_area_relevance` 응답 필드 제거 여부.
- helper 테스트와 오케스트레이터 테스트 제거 여부.

검증:
- `.venv` 기준 `python -m ruff format --check backend` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 31 passed.

## 2026-05-04 마감 요약

기록 시각: 2026-05-04 17:45:08 +09:00

오늘 완료한 큰 흐름:
1. 상권 실데이터 provider/tool 1차 이관
2. 로컬 LLM 기반 서브에이전트 선택 보조 추가
3. 상권분석 필요 창업 유형 분류표 설계
4. 상권분석 호출 필요도 helper 구현 및 오케스트레이터 연결
5. playbook 역할과 확장 전략 설계 기록

현재 동작 상태:
```text
/api/agents/run
→ trade_area_location 직접 실행 가능
→ auto_enrich_trade_area_data=true면 provider/tool로 trade_area_data 보강
→ auto_select_subagents=true면 도메인 매니저가 필요한 서브에이전트 선택
→ use_llm_subagent_selection=true면 로컬 LLM이 규칙 기반 선택을 보조

/api/agents/orchestrate
→ classify_trade_area_relevance()로 상권분석 호출 필요도 판단
→ required/optional 중 호출 필요가 있으면 trade_area_location 포함
→ SaaS 등 not_applicable이면 trade_area_location 미호출
```

주요 플래그:
```text
inputs.auto_enrich_trade_area_data=true
  - SEMAS/서울시/SGIS 등 provider 조회 후 trade_area_data 주입

inputs.trade_area_data_provider="semas" | "seoul" | "sgis" | "semas_seoul" | "semas_sgis" | "prototype"
  - 현재는 개발/검증용 수동 provider 선택 옵션
  - 최종은 "auto" 또는 "full" 전략으로 3개 API 병합 예정

inputs.auto_select_subagents=true
  - 도메인 매니저가 입력을 보고 5개 서브에이전트 중 필요한 항목 선택

inputs.use_llm_subagent_selection=true
  - 로컬 LLM이 자연어/context 기반으로 서브에이전트 선택을 보조
```

오늘 확인한 실데이터/LLM:
```text
SEMAS 실제 호출 성공
- region: 서울 마포구 연남동
- business_type: cafe
- same_category_store_count: 1773
- district_total_store_count: 30488
- period: 2026-04
- is_real_data: true

로컬 LLM 호출 성공
- provider: ollama
- model: gemma4:26b
- base_url: http://ai.softline.co.kr:10909/v1
- 자연어의 월세/권리금/계약조건/현장체크 신호를 보고 lease_terms, site_risk_check 추가 선택 확인
```

오늘 수정/추가한 핵심 파일:
```text
backend/app/tools/trade_area_tool.py
backend/app/agents/domain_managers/trade_area_location.py
backend/app/agents/subagents/trade_area_location/relevance.py
backend/app/agents/orchestrator.py
backend/tests/test_trade_area_location.py
backend/tests/test_agent_runtime.py
backend/app/agents/subagents/trade_area_location/guide.md
Daily.md
```

검증 최종 상태:
```text
ruff format --check backend : 통과
ruff check backend : 통과
mypy backend\app backend\tests --ignore-missing-imports : 통과
pytest -q backend\tests : 31 passed
```

남은 주요 다음 단계:
1. `trade_area_data_provider="auto"` 또는 `"full"` 전략 추가
   - 서울 지역이면 SEMAS + 서울시 + SGIS를 한 번에 병합
   - 실패한 provider는 상태를 남기고 가능한 데이터는 계속 사용
2. playbook context를 상권분석 판단에 실제 반영
   - cafe/academy/beauty 기준이 scorecard, risks, next_actions에 다르게 반영되도록 고도화
3. 오케스트레이터 LLM 도메인 선택 prompt에 `location_dependency` 분류표 반영
4. `.env.example`과 `docs/env-guide.md`에 `SEOUL_OPEN_API_KEY`, `SGIS_CONSUMER_KEY`, `SGIS_CONSUMER_SECRET` 정리
5. `bash scripts/check.sh`의 Windows Bash `E_ACCESSDENIED` 문제는 별도 환경 이슈로 남아 있음

주의:
- 현재 실 API 키 값은 문서에 기록하지 않는다.
- 상권분석 에이전트는 조회 주체가 아니라 `trade_area_data` 해석 주체다.
- provider/API 조회와 병합은 계속 `tools` 계층 책임으로 유지한다.
- 상권분석이 모든 창업에 필요한 것은 아니며, 오케스트레이터는 `classify_trade_area_relevance()` 결과를 기준으로 호출 여부를 판단한다.

## 2026-05-06 추가 진행 로그 - full/auto 상권 provider 병합 전략

기록 시각: 2026-05-06 11:15:54 +09:00

수정 파일:
- `backend/app/tools/trade_area_tool.py`
- `backend/tests/test_trade_area_location.py`
- `.env.example`
- `docs/env-guide.md`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 최종 사용자 흐름에서는 `semas`, `seoul`, `sgis`를 매번 직접 고르지 않고, 기본 전략으로 여러 provider를 병합해야 한다.
- 서울 지역 상권분석의 기본 후보는 SEMAS + 서울시 + SGIS 병합이다.
- provider 중 일부가 실패하더라도 가능한 데이터는 계속 사용하고, 실패 상태는 응답/상태에 남겨야 한다.

변경 내용:
- `fetch_full_trade_area_data()`를 추가했다.
- `trade_area_data_provider="auto"` 또는 `"full"`이면 SEMAS, 서울시, SGIS provider를 모두 시도한다.
- provider 하나 이상이 성공하면 성공한 데이터만 병합해 `trade_area_data.v1`로 반환한다.
- 실패한 provider 상태는 `provider_status.related_statuses`와 `trade_area_data.provider_statuses`에 남긴다.
- 세 provider가 모두 실패하면 `no_provider_data` 상태를 반환한다.
- `auto_enrich_trade_area_data=true`이고 provider를 지정하지 않으면 기본값으로 `auto` 전략을 사용한다.
- 병합 시 SGIS의 과거 기준연도(`2023-12`)가 전체 `period`를 덮어쓰지 않도록 보정했다.
- 전체 `period`는 base provider 기준을 유지하고, provider별 기준시점은 `provider_periods`에 분리 저장한다.
- `.env.example`과 `docs/env-guide.md`에 `SEOUL_OPEN_API_KEY`, `SGIS_CONSUMER_KEY`, `SGIS_CONSUMER_SECRET`를 추가했다.

실 API 확인:
```text
요청:
- region: 서울 마포구 연남동
- business_type: cafe
- provider: full
- SEMAS key: 11440
- seoulStart/seoulEnd: 1/5
- sgisAdmCd: 11040
- sgisYear: 2023

결과:
- status: ok
- provider_id: semas_store_location_api+seoul_golmok_trade_area_api+sgis_national_stats_api
- period: 2026-04
- provider_periods:
  - SEMAS: 2026-04
  - 서울시: 2026-04
  - SGIS: 2023-12
- same_category_store_count: 1734
- monthly_avg_sales: 169107744.2
- daily_footfall: 2082838.4
- resident_population: 277683.0
- business_establishment_count: 38167.0
```

영향 범위:
- `inputs.auto_enrich_trade_area_data=true` 경로의 기본 provider 전략이 `prototype`에서 `auto`로 바뀌었다.
- 기존처럼 수동 검증이 필요하면 `trade_area_data_provider="prototype"`, `"semas"`, `"seoul"`, `"sgis"`, `"semas_seoul"`, `"semas_sgis"`를 명시할 수 있다.
- 공통 API 계약, registry, schema는 수정하지 않았다.

되돌릴 때 확인할 점:
- `enrich_trade_area_inputs()`의 기본 provider를 다시 `prototype`으로 되돌릴지 여부.
- `fetch_full_trade_area_data()`와 관련 테스트 제거 여부.
- `.env.example`, `docs/env-guide.md` 환경변수 추가 항목 유지 여부.

검증:
- `.venv` 기준 `python -m ruff format --check backend` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 32 passed.

## 2026-05-06 추가 진행 로그 - 지역 정규화 1차 helper

기록 시각: 2026-05-06 13:27:29 +09:00

수정 파일:
- `backend/app/tools/trade_area_location/region_normalizer.py`
- `backend/app/tools/trade_area_tool.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 사용자가 입력하는 지역명은 "서울 마포구 연남동", "연남동", "강남구"처럼 자유 텍스트에 가깝다.
- SEMAS, SGIS, 서울시 상권 API는 서로 다른 코드/조회 파라미터를 요구하므로, provider 호출 전에 지역명을 표준화하고 `trade_area_query`를 자동 생성하는 계층이 필요하다.
- 행정동/법정동 코드, 좌표, 서울시 상권 코드처럼 아직 확보하지 못한 값은 추정하지 않고 `missing`에 남겨야 한다.

변경 내용:
- `RegionNormalizationResult` TypedDict를 추가했다.
- 작은 로컬 `REGION_HINTS`를 추가해 1차로 마포구, 연남동, 강남구, 역삼동, 서대문구를 지원한다.
- `normalize_trade_area_region()`은 다음 값을 반환한다.
```json
{
  "raw_region": "서울 마포구 연남동",
  "normalized_region": "서울 마포구 연남동",
  "sido": "서울특별시",
  "sigungu": "마포구",
  "sigungu_code": "11440",
  "admin_dong": "연남동",
  "legal_dong": "연남동",
  "sgis_adm_cd": "11040",
  "provider_query": {
    "semas": {"divId": "signguCd", "key": "11440"},
    "seoul": {},
    "sgis": {"sgisAdmCd": "11040"}
  },
  "missing": ["admin_dong_code", "legal_dong_code", "lat", "lon", "seoul_trdar_cd"],
  "match_level": "dong",
  "source": "local_region_hints"
}
```
- `enrich_trade_area_inputs()`가 자동 보강 시 `region_normalization`을 생성하고, 그 결과로 flat `trade_area_query`를 만든다.
- 명시적으로 들어온 `inputs.trade_area_query` 값은 보존한다. 예를 들어 사용자가 `key=99999`, `sgisAdmCd=88888`을 직접 넣으면 helper가 덮어쓰지 않는다.
- 기존 provider 직접 호출 경로도 `_region_code()`, `_sgis_adm_code()` fallback을 통해 새 normalizer를 사용한다.

현재 한계:
- 동 단위 명칭은 인식하되 `admin_dong_code`, `legal_dong_code`는 아직 채우지 않는다.
- 서울시 상권분석서비스의 `trdar_cd`는 아직 로컬 힌트에 없으므로 `missing`에 `seoul_trdar_cd`로 남긴다.
- 좌표(`lat`, `lon`)는 아직 지오코딩 API를 연결하지 않아 `None`으로 둔다.
- 지금 단계는 실시간/전국 지역 정규화가 아니라, 개발 흐름 검증용 로컬 힌트 기반 1차 구현이다.

다음 단계:
1. 행정동/법정동 CSV 코드표를 추가해 동 코드와 시군구 코드를 안정적으로 매핑한다.
2. 서울시 상권 코드표 또는 별도 매핑 테이블을 추가해 `seoul_trdar_cd`를 생성한다.
3. 마지막 단계에서 지오코딩 API를 붙여 주소/역세권/좌표 기반 검색을 지원한다.

영향 범위:
- `inputs.auto_enrich_trade_area_data=true` 경로에서 `region_normalization`, `trade_area_query`가 자동으로 보강된다.
- SEMAS는 `divId=signguCd`, `key=시군구 코드`를 우선 받는다.
- SGIS는 `sgisAdmCd`를 우선 받는다.
- 서울시 provider는 아직 자동 상권 코드 없이 기존 `trade_area_query` 옵션을 그대로 사용한다.

되돌리기 확인 지점:
- `backend/app/tools/trade_area_location/region_normalizer.py` 삭제 여부.
- `trade_area_tool.py`에서 `normalize_trade_area_region()` 사용 및 `_merge_trade_area_query()` 호출 제거 여부.
- 지역 정규화 관련 테스트 4개 제거 여부.

검증:
- `.venv` 기준 `python -m ruff format backend/app/tools/trade_area_location/region_normalizer.py backend/app/tools/trade_area_tool.py backend/tests/test_trade_area_location.py` 통과.
- `.venv` 기준 `python -m compileall -q backend/app backend/tests` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 36 passed.

## 2026-05-06 추가 진행 로그 - 지역 코드 CSV 1차 추가

기록 시각: 2026-05-06 13:32:58 +09:00

수정 파일:
- `backend/app/tools/trade_area_location/data/trade_area_region_codes.csv`
- `backend/app/tools/trade_area_location/region_normalizer.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 지역 코드가 코드 안의 dict에 고정되어 있으면 전국 확장과 코드표 교체가 어렵다.
- SEMAS/SGIS/서울시 provider가 같은 지역 입력을 서로 다른 코드 체계로 조회해야 하므로, 지역 정규화의 데이터 원천을 CSV로 분리해야 한다.

변경 내용:
- `trade_area_region_codes.csv`를 추가했다.
- CSV 1차 범위는 마포구, 연남동, 강남구, 역삼1동, 역삼동, 서대문구다.
- `region_normalizer.py`가 CSV를 `csv.DictReader`로 읽고, alias 중 가장 긴 매칭을 우선 선택한다.
- CSV가 있으면 `source=local_region_code_csv`로 결과를 반환하고, 기존 `REGION_HINTS`는 fallback으로 남겼다.
- 연남동은 다음 코드를 채운다.
```text
sigungu_code=11440
admin_dong_code=11440710
legal_dong_code=1144012400
sgis_adm_cd=11040
```
- 역삼1동은 다음 코드를 채운다.
```text
sigungu_code=11680
admin_dong_code=11680640
legal_dong_code=1168010100
sgis_adm_cd=11230
```
- 역삼동처럼 법정동 하나가 여러 행정동으로 나뉠 수 있는 입력은 `legal_dong_code`만 채우고 `admin_dong_code`는 `missing`에 남긴다.

현재 한계:
- CSV는 아직 전국 코드표가 아니라 개발 검증용 소규모 코드표다.
- SGIS 코드는 현재 시군구 단위 코드만 채운다.
- 서울시 상권 코드(`seoul_trdar_cd`)와 좌표(`lat`, `lon`)는 아직 비어 있다.
- 실제 주소/좌표 기반으로 역삼1동/역삼2동을 가르는 작업은 이후 지오코딩 또는 상세 주소 정규화 단계에서 처리한다.

다음 단계:
1. 공식 행정동/법정동 코드 CSV를 프로젝트 데이터로 추가하거나 외부 파일 경로 설정을 만든다.
2. 서울시 상권 코드표를 추가해 `provider_query.seoul`을 채운다.
3. 지오코딩 API를 마지막에 붙여 상세 주소, 역세권, 좌표 기반 정규화를 지원한다.

검증:
- `.venv` 기준 `python -m ruff format --check backend` 통과.
- `.venv` 기준 `python -m compileall -q backend/app backend/tests` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 38 passed.

## 2026-05-06 추가 진행 로그 - 서울시 상권 코드 CSV 1차 추가

기록 시각: 2026-05-06 13:48:59 +09:00

수정 파일:
- `backend/app/tools/trade_area_location/data/seoul_trade_area_codes.csv`
- `backend/app/tools/trade_area_location/region_normalizer.py`
- `backend/app/tools/trade_area_tool.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 서울시 상권분석서비스는 행정동 코드와 별개로 `TRDAR_CD` 상권 코드를 사용한다.
- 같은 행정동 안에도 골목상권, 발달상권, 전통시장 등 여러 상권이 존재하므로 `행정동=상권`으로 단순 치환하면 안 된다.
- provider 호출 전에 대표 서울시 상권 코드를 자동 보강하되, 이후 후보 리스트/좌표 기반 선택으로 확장 가능한 구조가 필요하다.

공식 데이터 확인:
- 서울 열린데이터광장 `TbgisTrdarRelm` sample 호출로 상권영역 서비스명과 컬럼을 확인했다.
- 확인 컬럼:
```text
TRDAR_SE_CD
TRDAR_SE_CD_NM
TRDAR_CD
TRDAR_CD_NM
SIGNGU_CD
ADSTRD_CD
ADSTRD_CD_NM
```
- 서울시 상권분석서비스 안내에 따르면 상권분석 데이터는 서울 열린데이터광장에서 CSV/Open API/SHP 형태로 제공된다.

변경 내용:
- `seoul_trade_area_codes.csv`를 추가했다.
- 1차 대표 매핑:
```text
서울 마포구 연남동
  seoul_trdar_se_cd=D
  seoul_trdar_se_name=발달상권
  seoul_trdar_cd=3120104
  seoul_trdar_name=연남동(홍대)

서울 강남구 역삼1동
  seoul_trdar_se_cd=D
  seoul_trdar_se_name=발달상권
  seoul_trdar_cd=3120197
  seoul_trdar_name=역삼역
```
- `RegionNormalizationResult`에 서울시 상권 필드를 추가했다.
```text
seoul_trdar_se_cd
seoul_trdar_se_name
seoul_trdar_cd
seoul_trdar_name
```
- `provider_query.seoul`을 자동 생성한다.
```json
{
  "trdarSeCd": "D",
  "trdarSeCdNm": "발달상권",
  "trdarCd": "3120104",
  "trdarCdNm": "연남동(홍대)"
}
```
- `trade_area_tool._merge_trade_area_query()`가 서울시 상권 query 값을 `trade_area_query`에 병합한다.
- 사용자가 직접 입력한 `trdarSeCd`, `trdarCd`는 덮어쓰지 않는다.

중요한 설계 결정:
- 서울시 상권 코드는 행정동과 1:1 매핑이 아니다.
- 이번 구현은 개발 검증용 대표 상권 1개를 자동 지정하는 1차 구현이다.
- 같은 행정동 안의 여러 상권 후보를 모두 다루려면 `seoul_trdar_candidates` 또는 좌표 기반 선택 로직을 추가해야 한다.
- 상세 주소/좌표가 없는 경우, 역삼동처럼 행정동이 애매하거나 행정동 내 상권이 많은 입력은 대표값 자동 지정에 신중해야 한다.

현재 한계:
- `provider_query.seoul`은 생성되지만, 서울시 provider의 OpenAPI path 필터는 아직 `trdarCd`까지 강제하지 않는다.
- 이유는 서울시 상권분석 서비스별 OpenAPI path 필터 순서가 서비스마다 다를 수 있기 때문이다.
- 다음 단계에서 `TbgisTrdarRelm` 기반 후보 선택과 각 서비스별 path args 생성 규칙을 분리해야 한다.

다음 단계:
1. `seoul_trdar_candidates` 구조를 추가해 행정동 내 여러 상권 후보를 보존한다.
2. 후보지가 주소/좌표를 가진 경우 가장 가까운 상권을 선택한다.
3. 서울시 provider별 `seoulPathArgs` 생성 규칙을 명시적으로 분리한다.
4. 마지막으로 지오코딩 API를 연결해 주소/역세권 기반 상권 선택을 자동화한다.

검증:
- `.venv` 기준 `python -m ruff format --check backend` 통과.
- `.venv` 기준 `python -m compileall -q backend/app backend/tests` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 38 passed.

## 2026-05-06 추가 진행 로그 - 서울시 상권 후보 구조 추가

기록 시각: 2026-05-06 13:54:59 +09:00

수정 파일:
- `backend/app/tools/trade_area_location/data/seoul_trade_area_codes.csv`
- `backend/app/tools/trade_area_location/region_normalizer.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 서울시 상권 코드는 행정동과 1:1이 아니다.
- 연남동 하나에도 `연남동(홍대)`, `연트럴파크(연남동주민센터)`, `동진시장`처럼 여러 상권이 존재한다.
- 대표 상권 하나만 저장하면 이후 주소/좌표 기반 선택, 후보 비교, 사용자 확인 흐름으로 확장하기 어렵다.

변경 내용:
- `seoul_trade_area_codes.csv`에 후보 상권을 확장했다.
```text
연남동 후보:
- 3120104 / 연남동(홍대) / 발달상권 / priority 10
- 3110562 / 연트럴파크(연남동주민센터) / 골목상권 / priority 8
- 3130192 / 동진시장 / 전통시장 / priority 6

역삼1동 후보:
- 3120197 / 역삼역 / 발달상권 / priority 10
- 3120192 / 뱅뱅사거리 / 발달상권 / priority 8
- 3120204 / 르네상스호텔사거리 / 발달상권 / priority 7
- 3130306 / 강남언주로 / 전통시장 / priority 5
```
- `RegionNormalizationResult`에 `seoul_trdar_candidates`를 추가했다.
- 후보 항목 구조:
```json
{
  "trdar_se_cd": "D",
  "trdar_se_name": "발달상권",
  "trdar_cd": "3120104",
  "trdar_name": "연남동(홍대)",
  "priority": 10,
  "source": "local_seoul_trade_area_csv"
}
```
- 대표 상권은 후보 목록의 첫 번째 항목으로 선택한다.
- `provider_query.seoul`에는 대표 상권 1개만 넣는다.
- 전체 후보는 `region_normalization.seoul_trdar_candidates`에 보존한다.
- 입력에 `동진시장`, `역삼역`처럼 구체 상권명이 들어오면 해당 후보를 대표값으로 우선 선택한다.

중요한 설계 결정:
- `seoul_trdar_cd`는 현재 실행에 사용할 대표 상권이다.
- `seoul_trdar_candidates`는 사용자 확인, 후보 비교, 좌표 기반 선택을 위한 후보 목록이다.
- 행정동만 입력된 경우 priority가 높은 후보가 대표값이 된다.
- 구체 상권명 또는 alias가 입력에 포함된 경우 해당 후보가 대표값이 된다.
- 후보 목록은 provider 호출보다 상위의 정규화/선택 계층 책임으로 둔다.

현재 한계:
- 후보 선택은 아직 keyword/priority 기반이다.
- 후보 간 거리 계산, 상세주소 포함 여부, 상권 영역 polygon 포함 여부는 아직 없다.
- 서울시 provider는 여전히 대표 `trdarCd`를 query에 보강만 하고, 서비스별 path args 생성은 다음 단계로 분리해야 한다.

다음 단계:
1. 후보지 주소/좌표가 들어오면 `seoul_trdar_candidates` 중 하나를 선택하는 selector를 추가한다.
2. 좌표가 없으면 사용자에게 후보를 선택하게 하는 응답/질문 구조를 설계한다.
3. 서울시 provider별 `seoulPathArgs` 생성 규칙을 분리한다.
4. 마지막으로 지오코딩 API를 연결한다.

검증:
- `.venv` 기준 `python -m ruff format --check backend` 통과.
- `.venv` 기준 `python -m compileall -q backend/app backend/tests` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 39 passed.

## 2026-05-06 추가 진행 로그 - 서울시 provider path args 생성 규칙 분리

기록 시각: 2026-05-06 13:57:26 +09:00

수정 파일:
- `backend/app/tools/trade_area_tool.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 지역 정규화가 `trdarCd` 대표 상권 코드를 만들더라도, 서울시 provider가 OpenAPI path args에 반영하지 않으면 실제 조회 범위가 좁혀지지 않는다.
- 서울시 상권분석서비스는 서비스별로 필터 순서와 필요한 값이 다를 수 있으므로 path args 생성 규칙을 분리해야 한다.

변경 내용:
- `SEOUL_SERVICE_FILTER_FIELDS`를 추가했다.
- 기본 서비스별 path args 규칙:
```text
sales   : stdrYyCd, stdrQuCd, trdarSeCd, trdarCd, svcIndutyCd
store   : stdrYyCd, stdrQuCd, trdarSeCd, trdarCd, svcIndutyCd
footfall: stdrYyCd, stdrQuCd, trdarSeCd, trdarCd
resident: stdrYyCd, stdrQuCd, trdarSeCd, trdarCd
worker  : stdrYyCd, stdrQuCd, trdarSeCd, trdarCd
```
- `_seoul_path_args(query, service_name=...)`가 서비스별 path args를 생성한다.
- `trdarCd`는 `trdarCd` 또는 `seoulTrdarCd` alias로 받을 수 있다.
- `year`, `quarter` alias는 기존처럼 유지한다.
- `seoulPathArgs`를 list로 넣으면 전역 override로 사용한다.
- `seoulPathArgs`를 dict로 넣으면 서비스별 override로 사용한다.
```json
{
  "seoulPathArgs": {
    "sales": ["2025", "1", "A", "3110562"]
  }
}
```
- `fetch_seoul_trade_area_data()`는 서비스별로 다른 path args를 만들어 요청하고, provider 상태의 `request.path_args`에 서비스별 args를 남긴다.

현재 한계:
- 서울시 OpenAPI 서비스별 필터 순서는 공식 문서/샘플을 더 확인해야 한다.
- 이번 구현은 기존 generic path args에 `trdarCd`를 포함시키는 1차 분리다.
- 실제 서비스별 API가 특정 path args 조합을 거부하면 `seoulPathArgs` override로 우회할 수 있다.

다음 단계:
1. 실제 서울시 API를 서비스별로 호출해 `sales`, `footfall`, `resident`, `worker`, `store` path args 순서를 검증한다.
2. 검증된 순서를 guide와 테스트에 고정한다.
3. 후보지 주소/좌표 기반으로 `seoul_trdar_candidates` 중 대표 상권을 고르는 selector를 추가한다.
4. 지오코딩 API 연결은 마지막 단계로 진행한다.

검증:
- `.venv` 기준 `python -m ruff format backend/app/tools/trade_area_tool.py backend/tests/test_trade_area_location.py` 통과.
- `.venv` 기준 `python -m compileall -q backend/app backend/tests` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 41 passed.

## 2026-05-06 추가 진행 로그 - 서울시 API path 검증 및 후처리 필터 보정

기록 시각: 2026-05-06 14:04:01 +09:00

수정 파일:
- `backend/app/tools/trade_area_tool.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

검증 배경:
- 앞 단계에서는 `year/quarter/trdarSeCd/trdarCd` 순서로 서울시 OpenAPI path args를 생성하도록 만들었다.
- 실제 API 검증 결과, 서울시 상권분석서비스의 주요 서비스는 `STDR_YYQU_CD` 형태의 기준년분기(`20251`)는 안정적으로 받지만, 뒤의 `trdarSeCd/trdarCd`는 서비스별로 무시되거나 `INFO-200`으로 반환될 수 있음을 확인했다.

실제 API 확인 결과:
- `VwsmTrdarSelngQq`, `VwsmTrdarFlpopQq`, `VwsmTrdarStorQq` 등에서 `/2025/1/D/3120104` 방식은 유효하지 않았다.
- `STDR_YYQU_CD=20251` 방식은 정상 응답을 반환했다.
- `VwsmTrdarFlpopQq`에서 `20251 + D + 3120104` 조건을 client-side 필터로 적용하자 다음 결과를 확인했다.
```text
raw rows: 1650
filtered rows: 1
TRDAR_CD: 3120104
TRDAR_CD_NM: 연남동(홍대)
TOT_FLPOP_CO: 5,024,504
```

변경 내용:
- 서울시 기본 path args는 `STDR_YYQU_CD` 중심으로 보정했다.
- `year=2025`, `quarter=1` 입력은 `20251`로 자동 결합한다.
- `trdarSeCd`, `trdarCd`, `svcIndutyCd`는 path args에 과신하지 않고 응답 row 후처리 필터로 적용한다.
- `_filter_seoul_rows()`를 추가했다.
```text
STDR_YYQU_CD
TRDAR_SE_CD
TRDAR_CD
SVC_INDUTY_CD(sales/store만)
```
- `_request_seoul_rows()`에 paging을 추가했다.
- `trdarCd`가 있으면 기본 `seoulMaxPages=30`으로 여러 페이지를 조회할 수 있게 했다.
- 사용자가 직접 제어하려면 `inputs.trade_area_query.seoulMaxPages` 또는 `maxPages`를 넣을 수 있다.
- `_extract_seoul_period()`가 `STDR_YYQU_CD`를 해석해 `2025-03` 같은 period를 만들도록 보정했다.

중요한 설계 결정:
- 서울시 API에서는 상권 코드 필터를 path args만으로 신뢰하지 않는다.
- 기준년분기 path 조회 후 row 단위 후처리 필터를 기본 전략으로 둔다.
- 성능과 호출량은 `seoulMaxPages`로 제어한다.
- 서비스별 path args가 확실히 검증되기 전까지는 `seoulPathArgs` override를 열어둔다.

현재 한계:
- client-side 필터는 여러 페이지를 가져와야 하므로 호출량이 늘 수 있다.
- `seoulMaxPages`가 부족하면 원하는 상권 row가 뒤 페이지에 있을 때 누락될 수 있다.
- 완전한 해결은 서울시 서비스별 공식 인자 순서 확인 또는 별도 다운로드 CSV/DB 적재 후 내부 조회로 가는 것이다.

다음 단계:
1. 서울시 `sales`, `store`에 대해서도 대표 상권+업종 필터가 실제 row를 찾는지 확인한다.
2. 호출량이 많아지면 서울시 상권 데이터는 외부 API 실시간 조회보다 CSV/DB 적재 전략을 검토한다.
3. 후보지 주소/좌표 기반 `seoul_trdar_candidates` selector를 추가한다.
4. 마지막 단계에서 지오코딩 API를 연결한다.

검증:
- `.venv` 기준 `python -m ruff format --check backend` 통과.
- `.venv` 기준 `python -m compileall -q backend/app backend/tests` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 42 passed.
- 실제 서울시 `VwsmTrdarFlpopQq` API에서 `연남동(홍대)` 2025년 1분기 row 필터링 확인.

## 2026-05-06 추가 진행 로그 - 서울시 업종 코드 자동 보강 및 sales/footfall smoke

기록 시각: 2026-05-06 14:13:55 +09:00

수정 파일:
- `backend/app/tools/trade_area_tool.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`

수정 이유:
- 서울시 매출/점포 데이터는 `TRDAR_CD`만으로는 업종별 지표가 충분히 좁혀지지 않는다.
- 카페 창업 분석에서는 서울시 서비스 업종 코드 `CS100010 / 커피-음료`를 자동으로 넣어야 매출 row를 정확히 필터링할 수 있다.

변경 내용:
- `SEOUL_BUSINESS_TYPE_CODES`를 추가했다.
```text
cafe / 카페 / coffee
  svcIndutyCd=CS100010
  svcIndutyCdNm=커피-음료
```
- `trade_area_query` 자동 생성 시 서울시 업종 코드를 보강한다.
- 사용자가 `svcIndutyCd`를 직접 입력하면 자동값이 덮어쓰지 않는다.
- `sales`와 `store` 후처리 필터에서 `SVC_INDUTY_CD`를 사용할 수 있게 했다.

실제 API 확인:
```text
provider: seoul
region: 서울 마포구 연남동
business_type: cafe
query:
  year=2025
  quarter=1
  trdarSeCd=D
  trdarCd=3120104
  svcIndutyCd=CS100010
services:
  sales=VwsmTrdarSelngQq
  footfall=VwsmTrdarFlpopQq

status: ok
period: 2025-03
row_counts:
  sales: 1
  footfall: 1
monthly_avg_sales: 7,573,190,302
daily_footfall: 5,024,504
```

store 확인 메모:
- `VwsmTrdarStorQq`는 전체 row 수가 매우 커서 `seoulMaxPages=30` 범위 안에서는 연남동(홍대)+커피-음료 row를 찾지 못했다.
- 이는 해당 row가 없다는 뜻으로 확정하면 안 된다.
- store는 실시간 OpenAPI paging보다 CSV/DB 적재 또는 더 정교한 API 필터 검증이 필요하다.

중요한 설계 결정:
- 서울시 업종 코드는 provider query 보강 계층에서 관리한다.
- 현재는 검증된 카페/커피만 자동 보강한다.
- 학원, 뷰티 등은 공식 서비스 업종 코드 확인 후 추가한다.
- store는 비용이 큰 실시간 paging에 의존하지 않도록 별도 전략을 검토한다.

검증:
- `.venv` 기준 `python -m ruff format backend/app/tools/trade_area_tool.py backend/tests/test_trade_area_location.py` 통과.
- `.venv` 기준 `python -m compileall -q backend/app backend/tests` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 42 passed.
- 실제 서울시 provider smoke에서 `sales=1`, `footfall=1` 확인.

## 2026-05-06 추가 진행 로그 - trade_area_location tool helper 디렉토리 분리

기록 시각: 2026-05-06 15:40:53 +09:00

수정 파일:
- `backend/app/tools/trade_area_location/__init__.py`
- `backend/app/tools/trade_area_location/region_normalizer.py`
- `backend/app/tools/trade_area_location/data/trade_area_region_codes.csv`
- `backend/app/tools/trade_area_location/data/seoul_trade_area_codes.csv`
- `backend/app/tools/trade_area_tool.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`
- `Daily.md`

수정 이유:
- 지역 정규화 helper와 코드표 CSV가 `backend/app/tools` 루트 및 `backend/app/data`에 흩어져 있어 도메인 소유 경계가 흐렸다.
- 상권분석 전용 helper/data는 `tools/trade_area_location/` 아래에 모아야 유지보수와 확장이 쉽다.

변경 내용:
- `backend/app/tools/trade_area_location/` 패키지를 추가했다.
- `region_normalizer.py`를 다음 위치로 이동했다.
```text
backend/app/tools/trade_area_location/region_normalizer.py
```
- 지역 코드 CSV와 서울시 상권 코드 CSV를 다음 위치로 이동했다.
```text
backend/app/tools/trade_area_location/data/trade_area_region_codes.csv
backend/app/tools/trade_area_location/data/seoul_trade_area_codes.csv
```
- `region_normalizer.py`의 CSV 경로 기준을 자기 패키지의 `data/` 디렉토리로 변경했다.
- import 경로를 다음으로 정리했다.
```python
from app.tools.trade_area_location.region_normalizer import normalize_trade_area_region
```
- `backend/app/tools/trade_area_location/__init__.py`에서 대표 export를 제공한다.

새 기준:
- 상권분석 도메인 전용 tool helper는 `backend/app/tools/trade_area_location/` 아래에 둔다.
- 범용 tool은 기존처럼 `backend/app/tools/` 루트에 둘 수 있다.
- 향후 지오코딩 helper, 서울시 후보 선택 selector, 상권 CSV/DB loader도 이 패키지 아래에 추가한다.

검증:
- `.venv` 기준 `python -m ruff format backend/app/tools/trade_area_location backend/app/tools/trade_area_tool.py backend/tests/test_trade_area_location.py` 통과.
- `.venv` 기준 `python -m compileall -q backend/app backend/tests` 통과.
- `.venv` 기준 `python -m ruff check backend` 통과.
- `.venv` 기준 `python -m mypy backend\app backend\tests --ignore-missing-imports` 통과.
- `.venv` 기준 `python -m pytest -q backend\tests` 통과, 42 passed.

## 2026-05-06 STARTUP 재현행화 기록

기록 시각: 2026-05-06 17:35:37 +09:00

- 새로 업데이트된 `STARTUP` 기준 구조를 다시 확인하고, `BACKUP_20260506/`의 상권분석 작업을 재이관했다.
- 새 기준에는 `input_analyzer`, `manager_selector`, `subagent_selector`, `orchestration_engine`, `subagent_routing_profiles`가 추가되어 있어 예전 `orchestrator.py`를 덮지 않고 현재 구조에 맞게 병합했다.
- 재이관 파일:
  - `backend/app/agents/domain_managers/trade_area_location.py`
  - `backend/app/agents/subagents/trade_area_location/`
  - `backend/app/tools/trade_area_tool.py`
  - `backend/app/tools/trade_area_location/`
  - `backend/tests/test_trade_area_location.py`
- 새 구조 반영:
  - `TradeAreaLocationManager.plan_subagents()`를 추가해 `subagent_selector` 기반 서브에이전트 계획 흐름에 연결했다.
  - `backend/app/agents/runner.py`에 `TradeAreaLocationManager`를 등록했다.
  - 새 폴더에 이미 있던 `backend/app/agents/subagent_routing_profiles/trade_area_location.py`는 유지했다.
  - 상권분석 구현으로 `/api/agents/orchestrate`의 task 목록에 상권분석 task가 추가되므로 `backend/tests/test_agent_runtime.py` 기대값을 새 동작에 맞게 조정했다.
- 이관 중 확인된 새 폴더 누락:
  - `LegalComplianceManager` 구현은 있었지만 runner 등록이 빠져 법무 테스트가 501로 실패했다.
  - `backend/app/agents/runner.py`에 `LegalComplianceManager`를 등록하고, 새 구조에 맞게 `LegalComplianceManager.plan_subagents()`도 추가했다.
- 환경 문서:
  - `.env.example`에는 이미 `SEOUL_OPEN_API_KEY`, `SGIS_CONSUMER_KEY`, `SGIS_CONSUMER_SECRET`가 있었다.
  - `docs/env-guide.md`에는 누락되어 있어 위 3개 항목을 추가했다.

검증 결과:
```text
python -m compileall -q backend\app backend\tests : 통과
python -m ruff check backend : 통과
python -m ruff format --check backend : 통과, 101 files already formatted
python -m mypy backend\app backend\tests --ignore-missing-imports : 통과, 101 source files
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 34 passed
python -m pytest -q backend\tests -k "LLM 의존 4개 제외" : 통과, 123 passed, 4 deselected
```

주의:
- 전체 pytest는 현재 실제 LLM 호출 테스트 4개가 포함되어 있어 일반 샌드박스에서는 네트워크 제한으로 실패하거나, 권한 상승 후에도 LLM 응답 대기 때문에 타임아웃될 수 있다.
- 이번 재현행화 기준 코드/상권분석/법무 runner 등록 검증은 LLM 의존 테스트를 제외하고 통과했다.

## 2026-05-06 새 오케스트레이션 계약 재정독 및 상권분석 계획 출력 보정

기록 시각: 2026-05-06 17:45:44 +09:00

정독/확인 문서:
- `docs/agent-registry.md`
- `docs/agent-contract.md`
- `docs/api-contract.md`
- `docs/team-common-brief.md`
- `docs/operations/domain-developer-file-map.md`

숙지한 새 구조:
- 오케스트레이터는 도메인 매니저까지만 선택하고, 서브에이전트 선택은 각 도메인 매니저의 `plan_subagents()`가 담당한다.
- `plan_subagents()`는 `subagent_selector`와 `subagent_routing_profiles/{manager_id}.py`를 사용해 `agent_id`, `objective`, `reason`, `selection_status`, `routing_score`, `routing_order`, `matched_signals`를 반환한다.
- `/api/agents/orchestrate` 응답의 `manager_plans[].selected_subagents[]`와 `tasks[]`는 이 계획 출력을 기반으로 구성된다.
- `/api/agents/orchestration/run`은 계획된 implemented 서브에이전트만 실행하고, `objective`, `reason`, `input_analysis` 등을 agent input으로 전달한다.

반영 내용:
- `backend/app/agents/subagent_routing_profiles/trade_area_location.py`의 5개 상권분석 서브에이전트 routing profile에 명시적 `objective`, `reason`, 한국어 keywords, 고위험 우선순위 일부를 추가했다.
- 기존 기본 문구인 “상권분석 에이전트 작업 수행” 대신 API 계획 응답에서 실제 목적과 선택 이유가 드러나도록 했다.
- `backend/tests/test_trade_area_location.py`에 `TradeAreaLocationManager.plan_subagents()` 출력 계약 테스트를 추가했다.

검증 결과:
```text
python -m compileall -q backend\app backend\tests : 통과
python -m ruff check backend : 통과
python -m mypy backend\app backend\tests --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 35 passed
python -m pytest -q backend\tests -k "LLM 의존 4개 제외" : 통과, 124 passed, 4 deselected
```

주의:
- 전체 pytest는 아직 실제 LLM 호출 테스트 4개가 포함되어 있어 현재 환경에서는 별도 LLM 연결 안정화 후 확인해야 한다.

## 2026-05-07 도메인 매니저 선택 정보 계약 보강

기록 시각: 2026-05-07 09:18:32 +09:00

확인 내용:
- 오케스트레이터는 서브에이전트를 직접 고르지 않지만, 먼저 도메인 매니저를 선택해야 한다.
- 따라서 서브에이전트 routing profile뿐 아니라 도메인 매니저 선택용 정보도 계약과 코드에 명시되어야 한다.
- 매니저 선택 정보의 기준 위치는 `docs/operations/json-contracts/02-orchestrator-manager-selection.jsonc`와 `backend/app/agents/manager_routing_profiles.py`다.
- `03-orchestrator-to-manager.jsonc`는 이미 선택된 매니저에게 넘기는 실행 context 계약이므로, 매니저 후보 정보 전체를 넣기보다는 선택 결과와 context를 전달하는 역할로 유지한다.

반영 내용:
- `02-orchestrator-manager-selection.jsonc`를 보강해 `manager_selection_input`, `available_domain_managers`, `capabilities`, `trigger_signals`, `candidate_when`, `exclude_when`, `required_context`, `optional_context`, `scoring_policy` 예시를 추가했다.
- `backend/app/agents/manager_routing_profiles.py`의 `ManagerRoutingProfile` 타입에 위 메타 필드를 추가했다.
- 상권분석 도메인 매니저 profile에 capabilities, trigger/exclude 조건, required/optional context를 추가했다.

검증 결과:
```text
python -m compileall -q backend\app backend\tests : 통과
python -m ruff check backend : 통과
python -m mypy backend\app backend\tests --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_manager_selector.py backend\tests\test_registry.py -k "not orchestrator_can_use_real_llm_manager_selection" : 통과, 4 passed, 1 deselected
```

주의:
- `test_orchestrator_can_use_real_llm_manager_selection`는 실제 LLM 연결 의존 테스트라 현재 환경에서는 `llm_fallback`이 반환되어 제외 검증했다.

## 2026-05-07 권한 상승 기준 LLM 포함 전체 테스트 통과

기록 시각: 2026-05-07 09:35:43 +09:00

확인 내용:
- 기본 샌드박스 실행에서는 `ai.softline.co.kr:10909` TCP 연결이 차단되어 LLM 의존 테스트가 `llm_fallback`으로 떨어질 수 있다.
- 권한 상승 실행에서는 `ai.softline.co.kr:10909` TCP 연결, `/v1/models`, `/v1/chat/completions`가 정상 응답한다.
- 모델 목록에 `.env`의 `LLM_MODEL=gemma4:26b`가 존재한다.

검증 결과:
```text
python -m pytest -q backend\tests : 통과, 128 passed in 159.48s
```

운영 메모:
- LLM 의존 테스트를 포함한 실제 검증은 권한 상승 기준으로 실행한다.
- 일반 샌드박스 기준 테스트에서는 LLM 네트워크 제한 때문에 fallback 결과가 나올 수 있으므로, mock/fallback 테스트와 실제 LLM smoke test를 구분한다.

## 2026-05-07 추가 진행 로그 - 상권 도메인 자동 선택과 통합 응답 고도화

기록 시각: 2026-05-07 10:40:30 +09:00

수정 파일:
- `backend/app/agents/domain_managers/trade_area_location.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`
- `Daily.md`

수정 이유:
- 오늘 상권분석 에이전트를 마무리 수준으로 올리기 위해, `auto_select_subagents=true` 실행 시 자연어 입력만으로도 경쟁/유동, 점포, 임대조건, 현장체크 신호를 더 잘 잡아야 한다.
- 프론트 테스트 화면에서 도메인 매니저 통합 결과를 볼 때, 어떤 지역 정규화와 provider 상태로 분석했는지 findings에 바로 드러나야 한다.

변경 내용:
- 규칙 기반 서브에이전트 자동 선택이 `inputs.message`, `inputs.original_message`, `inputs.problem`, `inputs.objective`, `inputs.reason`의 자연어를 함께 본다.
- 자연어에 `경쟁`, `유동인구`, `고객권역` 등이 있으면 `trade_area_location_competition_foot_traffic`을 추가한다.
- 자연어에 `후보 점포`, `점포`, `매장`, `입지`, `가시성`, `동선` 등이 있으면 `trade_area_location_store_evaluation`을 추가한다.
- 자연어에 `월세`, `보증금`, `권리금`, `임대`, `계약조건`, `원상복구` 등이 있으면 `trade_area_location_lease_terms`를 추가한다.
- 자연어에 `현장`, `체크`, `설비`, `전기`, `수도`, `배기`, `소음`, `민원` 등이 있으면 `trade_area_location_site_risk_check`를 추가한다.
- 도메인 매니저 통합 응답 findings에 `도메인 실행 컨텍스트`, `지역 정규화 상태`, `상권 데이터 provider 상태`를 추가했다.
- 통합 응답의 `risks`, `next_actions`는 중복 항목을 제거해 프론트 화면에서 과도하게 반복되지 않게 했다.

현재 완료 기준:
- 상권 도메인 5개 서브에이전트는 모두 공식 ID로 구현되어 있다.
- `/api/agents/run`에서 개별 서브에이전트 직접 실행이 가능하다.
- `/api/agents/run`에서 `auto_select_subagents=true`로 도메인 매니저가 5개 서브에이전트를 자동 선택·통합 실행할 수 있다.
- `auto_enrich_trade_area_data=true`이면 region normalization과 provider/tool 결과를 사용한다.
- 실데이터 provider 실패/키 누락/부분 성공 상태가 응답에 드러난다.
- 오케스트레이터 실행 경로에서는 `plan_subagents()`가 공통 selector 기반 계획을 제공한다.

검증 결과:
```text
python -m ruff format --check backend : 통과, 101 files already formatted
python -m ruff check backend : 통과
python -m mypy backend\app backend\tests --ignore-missing-imports : 통과, 101 source files
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 37 passed
```

LLM 포함 전체 검증 메모:
```text
python -m pytest -q backend\tests : 1 failed, 129 passed
```
- 실패 1건은 상권 도메인이 아니라 `market_validation`의 실제 LLM 호출 테스트에서 `ai.softline.co.kr:10909` 응답 타임아웃이 난 일시 문제였다.
- 실패한 단일 테스트 재시도 결과:
```text
python -m pytest -q backend\tests\test_agent_runtime.py::test_sample_market_validation_agent_returns_contract_response : 통과, 1 passed
```
- 나머지 묶음 권한 상승 재검증:
```text
python -m pytest -q backend\tests -k "not sample_market_validation_agent_returns_contract_response and not orchestrator_can_use_real_llm_manager_selection" : 통과, 128 passed, 2 deselected
```

주의:
- LLM 의존 테스트는 현재 환경에서 네트워크/모델 응답 지연에 따라 간헐 타임아웃이 날 수 있다.
- 상권 도메인 자체 검증은 37개 테스트 기준으로 통과했다.
- 오늘 변경은 공통 파일을 수정하지 않았다.

## 2026-05-07 추가 진행 로그 - 상권분석 서브에이전트 고도화

기록 시각: 2026-05-07 10:58:21 +09:00

수정 파일:
- `backend/app/agents/subagents/trade_area_location/trade_area_analysis.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/summary.md`
- `backend/app/agents/subagents/trade_area_location/guide.md`
- `Daily.md`

수정 이유:
- 첫 번째 서브에이전트인 상권분석 에이전트가 단순 입력 개수 중심 진단에 머물지 않고, 업종별 판단 기준과 실데이터 지표를 함께 해석해야 한다.
- 카페, 학원, 뷰티처럼 업종별로 상권을 보는 관점이 달라야 하므로 playbook 관점을 결과에 반영해야 한다.
- 실데이터 provider가 붙은 상태에서는 기준월, 공식성, provider 부분 실패, 월세/매출 비율 같은 데이터 품질과 리스크를 더 명확히 드러내야 한다.

변경 내용:
- `업종별 판단 기준` finding을 추가했다.
  - `inputs.playbook_context`가 있으면 입력된 플레이북 기준을 우선 사용한다.
  - 없으면 `business_type`/`active_playbooks`를 기준으로 카페, 학원, 뷰티, 일반 업종 렌즈를 적용한다.
- `실데이터 핵심 지표` finding을 추가했다.
  - `period`, `same_category_store_count`, `store_count`, `monthly_avg_sales`, `daily_footfall`, `resident_population`, `worker_population`, `households`, `business_establishment_count`를 요약한다.
- `지역 정규화` finding을 추가했다.
  - `region_normalization`의 match level, 시군구, 행정동, 법정동, 서울시 상권명, missing 항목을 표시한다.
- `데이터 품질 경고` finding을 추가했다.
  - 샘플/사용자 입력 데이터, 오래된 기준월, 일부 provider 실패를 별도 경고로 표시한다.
- `상권 점수표` 산식을 보강했다.
  - 수요, 경쟁, 접근성·유동, 소비 패턴 적합성, 데이터 신뢰도 점수가 실제 지표와 업종 렌즈를 더 많이 반영한다.
- 리스크를 보강했다.
  - 샘플 데이터 사용, 오래된 기준월, 지역 정규화 코드 부족, 월세/월평균 매출 비율 15% 이상을 리스크로 표시한다.
- 다음 액션을 보강했다.
  - 서울시 상권 후보 중 실제 후보지와 가까운 상권 선택.
  - 업종별 추가 질문 확인.

검증 결과:
```text
python -m ruff format --check backend : 통과, 101 files already formatted
python -m ruff check backend : 통과
python -m mypy backend\app backend\tests --ignore-missing-imports : 통과, 101 source files
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 39 passed
```

주의:
- 이번 변경은 첫 번째 서브에이전트 `trade_area_analysis.py` 중심이다.
- 도메인 매니저, 공통 selector, 공통 contract 파일은 수정하지 않았다.
- 업종별 세부 기준은 장기적으로 `playbooks/*.md` 또는 `inputs.playbook_context`에서 더 촘촘히 주입하는 방향으로 확장한다.

## 2026-05-07 추가 진행 로그 - 상권 API 키 .env 저장 및 참조

기록 시각: 2026-05-07 11:06:41 +09:00

수정 파일:
- `.env`
- `backend/app/tools/trade_area_tool.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`
- `Daily.md`

수정 이유:
- 현재 환경변수에 있는 상권 실데이터 API 키를 `.env`에 저장하고, 이후 실행에서는 `.env` 기준으로도 조회가 가능해야 한다.
- 새 라이브러리 추가 없이 상권 도메인 tool 계층에서만 `.env` fallback을 읽도록 해 공통 설정 파일 변경을 피한다.

변경 내용:
- `.env`에 상권 실데이터 provider용 항목을 저장했다.
  - `SEMAS_API_KEY`
  - `SEOUL_OPEN_API_KEY`
  - `SGIS_CONSUMER_KEY`
  - `SGIS_CONSUMER_SECRET`
- SGIS는 API 하나지만 인증에 key/secret 두 값이 필요하므로 2개 항목을 저장했다.
- `trade_area_tool._read_env()`가 프로세스 환경변수를 먼저 보고, 없으면 프로젝트 `.env`를 fallback으로 읽도록 변경했다.
- `.env` 파싱은 `backend/app/tools/trade_area_tool.py` 내부에만 두어 상권 도메인 tool 경계를 유지했다.
- 테스트에 `.env` fallback 확인 케이스를 추가했다.

실제 조회 확인:
```text
프로세스 환경변수 SEMAS_API_KEY/SEOUL_OPEN_API_KEY/SGIS_CONSUMER_KEY/SGIS_CONSUMER_SECRET를 빈 값으로 둔 상태
→ .env만 참조
→ fetch_full_trade_area_data(region="서울 마포구 연남동", business_type="cafe")
→ status=ok
→ SEMAS, 서울시, SGIS API 병합 조회 완료
→ period=2026-04
→ same_category_store_count=1734
→ monthly_avg_sales=837413285.029
→ daily_footfall=795743.81
→ is_real_data=True
```

검증 결과:
```text
python -m ruff format --check backend : 통과, 101 files already formatted
python -m ruff check backend : 통과
python -m mypy backend\app backend\tests --ignore-missing-imports : 통과, 101 source files
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 40 passed
```

주의:
- API 키 실제 값은 문서나 응답에 출력하지 않는다.
- `.env`는 개인 로컬 비밀값 파일로 관리하고 공유 저장소에 커밋하지 않는다.
- 이번 변경은 공통 `config.py`를 수정하지 않고 상권 도메인 tool의 `_read_env()`만 확장했다.

## 2026-05-07 추가 진행 로그 - 장위동·동덕여대 상권 보강

기록 시각: 2026-05-07 11:32:41 +09:00

확인한 문제:
- 사용자가 `서울 장위동`, 타깃을 `동덕여대 학생`으로 입력하면 상권분석 결과가 부실했다.
- 원인은 `서울 장위동`이 지역 정규화 코드표에 없어 `match_level=unknown`으로 떨어진 점이었다.
- 이 경우 SEMAS/SGIS는 지역 코드가 없어 실패하고, 서울시 provider만 넓은 기본 조회로 일부 응답하여 결과가 얇아졌다.
- 또한 `동덕여대 학생`이라는 배후수요 신호가 수요 finding에서 충분히 해석되지 않았다.

수정 파일:
- `backend/app/tools/trade_area_location/data/trade_area_region_codes.csv`
- `backend/app/tools/trade_area_location/data/seoul_trade_area_codes.csv`
- `backend/app/tools/trade_area_tool.py`
- `backend/app/agents/subagents/trade_area_location/trade_area_analysis.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`
- `Daily.md`

변경 내용:
- 지역 코드표에 성북구와 장위동을 추가했다.
  - `서울 성북구`: `sigungu_code=11290`, `sgis_adm_cd=11080`
  - `서울 성북구 장위동`: 법정동 `장위동`, `legal_dong_code=1129013800`
- 서울시 상권 코드표에 장위동·동덕여대 주변 후보를 추가했다.
  - `3110321 / 동덕여대 / 골목상권`
  - `3110322 / 장위1동주민센터 / 골목상권`
  - `3110326 / 장위동성당 / 골목상권`
- `enrich_trade_area_inputs()`가 지역 정규화 시 `target_customers`, `nearby_facilities`의 텍스트도 함께 보도록 했다.
  - `region=서울 장위동`
  - `target_customers=동덕여대 학생`
  - `nearby_facilities=동덕여자대학교`
  - 위 조합이면 서울시 대표 상권을 `동덕여대`로 선택한다.
- 상권분석 에이전트의 수요 finding을 보강했다.
  - 대학/학생/여대 신호가 있으면 `대학 배후수요 신호`로 표시한다.
  - 등하교, 공강, 시험기간, 저가 테이크아웃 수요를 시간대별로 확인하라고 안내한다.
- `monthly_avg_sales=0`이면 `월평균 매출=미확보`로 표시하고 데이터 품질 경고에 남긴다.
- provider 데이터에서 동종업소 수가 매우 많을 때도 경쟁 과밀 리스크를 표시하도록 했다.

보강 후 실제 데이터 확인:
```text
입력:
region=서울 장위동
target_customers=동덕여대 학생
nearby_facilities=동덕여자대학교
provider=full

결과:
status=completed
summary=서울 장위동의 cafe 상권은 경쟁 과밀과 차별화 검증이 우선
confidence=0.80
지역 정규화: match_level=dong, 시군구=성북구, 법정동=장위동, 서울상권=동덕여대
실데이터 핵심 지표:
  기준월=2026-04
  동종업소=784개
  상권 업소수=784개
  월평균 매출=미확보
  유동인구=27,649명
  상주인구=432,874명
  직장인구=122,794명
  가구=184,404세대
  사업체=32,204개
데이터 품질 경고=월평균 매출 지표가 0원 또는 미확보 상태
수요 신호=대학 배후수요 신호, 동덕여대 학생, 동덕여자대학교
```

검증 결과:
```text
python -m ruff format --check backend : 통과, 101 files already formatted
python -m ruff check backend : 통과
python -m mypy backend\app backend\tests --ignore-missing-imports : 통과, 101 source files
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 43 passed
```

주의:
- 장위동은 행정동이 여러 개라 현재 `서울 장위동`은 법정동 중심으로 정규화한다.
- `동덕여대`라는 타깃/시설 신호가 있으면 서울시 상권 후보는 `동덕여대`를 우선 선택한다.
- 월평균 매출이 0원으로 오는 경우는 실제 매출이 0원이라는 결론이 아니라, 해당 조건의 서울시 매출 row가 미확보된 것으로 표시한다.
## 2026-05-07 추가 진행 로그 - 서울 상권영역 코드 자동 캐시

기록 시각: 2026-05-07 12:00:03 +09:00

배경:
- 상권분석 지역 정규화에서 `서울 장위동`, `동덕여대` 같은 누락 케이스를 매번 수동 CSV에 추가하는 방식은 확장성이 낮다.
- 전국 행정코드와 서울 상권영역 코드는 장기적으로 공식 코드표/캐시를 기반으로 가져와야 한다.
- 오늘은 우선 상권분석 도메인 범위 안에서 서울시 상권영역 코드 자동 캐시를 먼저 도입했다.

변경 내용:
- `backend/app/tools/trade_area_location/code_cache_loader.py`를 추가했다.
  - 서울시 `TbgisTrdarRelm` API에서 상권영역 목록을 조회한다.
  - 결과를 `backend/app/tools/trade_area_location/data/seoul_trade_area_codes.generated.csv`로 저장한다.
  - 생성 캐시는 현재 1,650건이며 `3110321 / 동덕여대 / 골목상권`을 포함한다.
- `region_normalizer.py`가 수동 `seoul_trade_area_codes.csv`와 생성 `seoul_trade_area_codes.generated.csv`를 함께 읽도록 변경했다.
  - 수동 CSV는 우선 적용한다.
  - generated CSV는 수동 매칭이 없을 때 보조 캐시로 사용한다.
  - `서울 강남구 역삼동`처럼 행정동/법정동만 애매하게 입력된 경우 상권코드를 임의 추측하지 않도록 짧은 별칭 매칭을 제한했다.
- 생성 캐시 별칭 규칙을 조정했다.
  - `역`, `강남`처럼 너무 짧거나 광범위한 토큰이 잘못 매칭되지 않도록 했다.
  - `동덕여대`는 `동덕여자대학교` 별칭도 함께 생성한다.

확인 결과:
```text
서울 상권영역 generated CSV row_count=1650
서울 장위동 동덕여대 학생 -> seoul_trdar_cd=3110321, seoul_trdar_name=동덕여대
서울 강남구 역삼동 -> seoul_trdar_cd 미선택, seoul_trdar_cd missing 유지
```

검증 결과:
```text
python -m ruff format --check backend : 통과, 102 files already formatted
python -m ruff check backend : 통과
python -m mypy backend\app backend\tests --ignore-missing-imports : 통과, 102 source files
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 45 passed
python -m pytest -q backend\tests : 124초 제한에서 timeout
```

주의:
- 이번 작업은 전국 행정동 전체 코드표 도입이 아니라, 서울시 상권영역 코드 캐시 자동화 1단계다.
- 다음 단계에서 전국 행정동/법정동 코드표와 SGIS/SEMAS 코드 매핑 캐시를 별도로 도입해야 한다.
- generated CSV는 API 키를 포함하지 않는 코드표 캐시이므로 저장 가능하지만, 갱신 시점과 출처는 계속 기록해야 한다.

## 2026-05-07 추가 진행 로그 - 전국 지역 정규화/SEMAS/SGIS/지오코딩 확장

기록 시각: 2026-05-07 12:16:25 +09:00

이번 단계의 목적:
- 서울 상권코드 자동화 이후 남아 있던 전국 행정구역 정규화, SEMAS 코드 매핑, SGIS 코드 매핑, 지오코딩 fallback을 상권분석 도메인 도구 안에 추가했다.
- 공통 파일은 수정하지 않고, 상권분석 도메인 하위 tool/data와 상권 테스트만 수정했다.

변경 파일:
- `backend/app/tools/trade_area_location/code_cache_loader.py`
- `backend/app/tools/trade_area_location/geocoder.py`
- `backend/app/tools/trade_area_location/region_normalizer.py`
- `backend/app/tools/trade_area_tool.py`
- `backend/app/tools/trade_area_location/data/sgis_admin_codes.generated.csv`
- `backend/app/tools/trade_area_location/data/semas_region_codes.generated.csv`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/guide.md`
- `Daily.md`

추가된 구조:
- SGIS 행정구역 generated cache
  - SGIS `addr/stage.json` 단계별 주소 API를 사용한다.
  - 생성 파일: `sgis_admin_codes.generated.csv`
  - 생성 결과: 3,828건
  - 주 용도: 전국 시도/시군구/읍면동 SGIS 행정구역 코드 후보 확보
- SEMAS 지역 generated cache
  - SEMAS 상가업소 API 샘플에서 시도/시군구/행정동/법정동 코드를 추출한다.
  - 생성 파일: `semas_region_codes.generated.csv`
  - 이번 생성 결과: 샘플 6,000건 기반, 지역 매핑 2,446건
  - 주 용도: SEMAS `signguCd`, `adongCd`, `ldongCd` 후보 확보
- SGIS 지오코딩 fallback
  - 신규 파일: `geocoder.py`
  - SGIS `addr/geocodewgs84.json`을 사용한다.
  - 로컬/생성 CSV에 없거나 SGIS 코드가 비어 있는 경우 보강한다.
  - `leg_cd` 앞 5자리로 SEMAS 시군구코드를 만들고, `adm_cd`는 SGIS 통계 조회 코드로 사용한다.

중요 보정:
- 비서울 지역에서 서울시 provider가 `trdarCd` 없이 기본 서울 데이터를 가져와 병합하는 문제가 확인되었다.
- `fetch_seoul_trade_area_data()`는 이제 `trdarCd` 또는 명시적 `seoulPathArgs`가 없으면 `missing_region_code`로 반환한다.
- 따라서 부산/대구/광주 등 비서울 지역은 SEMAS + SGIS만 병합하고, 서울시 상권분석서비스 결과를 잘못 섞지 않는다.

실제 확인:
```text
입력: 부산 해운대구 우동 / cafe / full provider
region_normalization.provider_query:
  semas: signguCd=26350
  sgis: sgisAdmCd=21090740
  seoul: {}

provider_status:
  SEMAS: ok
  SGIS: ok
  Seoul: missing_region_code
  full: 2/3 provider ok

trade_area_data:
  period=2026-04
  same_category_store_count=732
  resident_population=29092.0
  is_real_data=True
```

검증 결과:
```text
python -m ruff format --check backend : 통과, 103 files already formatted
python -m ruff check backend : 통과
python -m mypy backend\app backend\tests --ignore-missing-imports : 통과, 103 source files
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 50 passed
```

현재 도달 범위:
- 서울 상권영역 코드 자동 캐시: 완료
- SGIS 전국 행정구역 코드 캐시: 완료
- SEMAS 샘플 기반 지역 코드 캐시: 완료
- SGIS 지오코딩 fallback: 완료
- 비서울 지역에서 서울 provider 오병합 방지: 완료

남는 한계:
- SEMAS generated cache는 API 전체 원장을 모두 내려받은 것이 아니라 샘플 기반이다.
- 그래도 지오코딩 fallback으로 `leg_cd`에서 SEMAS 시군구코드를 만들 수 있으므로, 전국 입력은 최소 시군구 단위 SEMAS 조회와 SGIS 조회까지 가능하다.
- 향후 운영형으로 가려면 SEMAS 지역 캐시를 별도 배치 작업으로 더 넓게 갱신하거나, 공식 원장 CSV/DB 적재 방식으로 바꾸는 것이 좋다.
## 2026-05-07 추가 진행 로그 - 상권분석 에이전트 응답 품질 1차 고도화

기록 시각: 2026-05-07 12:32:38 +09:00

확인한 문제:
- 실데이터 숫자는 들어오지만 응답이 지표 나열형에 가까웠다.
- 사용자 입장에서는 “그래서 입점해도 되는지, 무엇을 먼저 확인해야 하는지”가 부족했다.
- provider가 만든 경쟁 샘플을 `입력된 경쟁 후보`처럼 표현해 사용자 입력과 외부 조회 결과가 섞여 보였다.

변경 내용:
- `trade_area_analysis.py`에 `의사결정 권고` finding을 추가했다.
  - 예: `판정=조건부 보류`
  - 월평균 매출 미확보 + 경쟁 과밀이면 객단가, 일판매잔수, 후보 점포 월세를 다음 게이트로 제시한다.
- `고객·시간대 가설` finding을 추가했다.
  - 대학 배후수요가 있으면 등교 전, 점심·공강, 하교 후 시간대를 나누어 테이크아웃 전환율을 검증하도록 안내한다.
  - provider의 시간대/고객층 지표가 있으면 함께 요약한다.
- `경쟁 강도` finding을 보강했다.
  - 사용자 입력 경쟁점과 provider 경쟁 샘플을 구분해 표현한다.
  - 동종/상권 업소수, 경쟁 샘플 대표 이름, 과밀 상권 차별화 조건을 같이 제시한다.
- summary를 보강했다.
  - 경쟁 과밀 + 월평균 매출 미확보이면 `조건부 보류`로 시작하게 했다.
- next_actions를 보강했다.
  - 월평균 매출 미확보 시 대체 매출 시나리오 작성
  - 경쟁점 10곳 포지션 비교
  - 대학 배후수요 3개 시간대 현장 카운팅

실제 확인:
```text
입력:
서울 장위동 / cafe / 동덕여대 학생 / 동덕여자대학교 / 학생 대상 테이크아웃 카페 / full provider

핵심 결과:
summary=조건부 보류. 경쟁 과밀은 확인됐지만 월평균 매출이 미확보라 객단가·일판매잔수·후보 점포 월세 검증 필요
의사결정 권고=조건부 보류, 다음 게이트 제시
경쟁 강도=동종 784개, 전체 784개, 경쟁 샘플 50개, 과밀 상권 차별화 필요
고객·시간대 가설=등교 전, 점심·공강, 하교 후 시간대 분리 검증
next_actions=P0 대체 매출 시나리오, P0 경쟁점 10곳 포지션 비교
```

검증 결과:
```text
python -m ruff format --check backend : 통과, 103 files already formatted
python -m ruff check backend : 통과
python -m mypy backend\app backend\tests --ignore-missing-imports : 통과, 103 source files
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 51 passed
```

남는 과제:
- 아직 최종 리포트처럼 “표/순위/가중치/입점 점수”를 풍부하게 보여주는 단계는 아니다.
- 다음 고도화에서는 업종별 playbook별로 점수 가중치를 분리하고, 매출 미확보 시 객단가 기반 예상 매출 시나리오를 계산해 finding으로 보여주는 것이 좋다.
## 2026-05-07 추가 진행 로그 - 테스트 화면 실데이터 보강 연결
기록 시각: 2026-05-07 12:41:05 +09:00

확인한 문제:
- 프런트 테스트 화면에서 상권분석 도메인을 실행할 때 `inputs.auto_enrich_trade_area_data`가 전달되지 않았다.
- 따라서 도메인 매니저의 provider 보강 경로가 실행되지 않아 `trade_area_data`, `region_normalization`, `data_provider_status`가 비어 있었고, 화면에는 "미입력/없음" 중심의 결과가 표시됐다.
- 화면 입력의 타깃 고객은 `target_customer` 단수 필드로만 전달됐는데, 상권 정규화/분석 로직은 주로 `target_customers` 목록을 사용한다.

변경 내용:
- `frontend/src/App.tsx`의 요청 생성 로직을 보강했다.
  - `manager_id === "trade_area_location"`이면 `auto_enrich_trade_area_data=true`를 자동 포함한다.
  - 기본 provider는 `trade_area_data_provider="full"`로 설정해 SEMAS, 서울시, SGIS provider를 모두 시도한다.
  - 화면의 `target_customer` 값을 `target_customers` 목록에도 넣는다.
  - `region`, `concept`, `original_message`를 함께 넣어 지역 정규화와 분석 컨텍스트를 보강한다.
- `backend/app/tools/trade_area_tool.py`의 지역 정규화 입력 텍스트 생성 시 `target_customer` 단수 필드도 함께 참조하도록 보완했다.

검증 결과:
```text
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 51 passed
python -m ruff check backend\app\tools\trade_area_tool.py : 통과
npm.cmd run build (frontend) : 통과
```

주의:
- 이 변경은 사용자가 시각적으로 검증하는 테스트 화면을 상권분석 실데이터 흐름에 맞추기 위한 최소 공통 파일 수정이다.
- 실제 화면에서 상권 도메인을 선택하면 요청 JSON에 실데이터 보강 옵션이 자동으로 보이며, 실행 시 provider 호출 시간이 추가로 걸릴 수 있다.
## 2026-05-07 추가 진행 로그 - 상권분석 결과 해석 1~3번 보강
기록 시각: 2026-05-07 12:52:54 +09:00

진행 범위:
1. 지역 정규화 해석 개선
2. 실데이터 핵심 지표 카드 강화
3. 데이터 미확보 사유 구분

변경 내용:
- `trade_area_analysis.py`의 `지역 정규화` finding을 보강했다.
  - `서울 마포구`처럼 시군구까지만 확인된 입력은 실패가 아니라 `시군구 단위까지 부분 정규화`로 표시한다.
  - SEMAS/SGIS는 구 단위 조회가 가능하고, 서울시 상권 API는 동 또는 상권명/상권코드가 필요하다는 차이를 명시한다.
  - `missing` 원시 필드명 대신 `행정동 코드`, `법정동 코드`, `서울시 상권 코드`, `위도`, `경도`처럼 사용자에게 읽히는 이름으로 표시한다.
- `실데이터 핵심 지표` finding을 보강했다.
  - 출처, 기준월, 동종업소, 전체업소, 월평균 매출, 유동인구, 상주인구, 직장인구, 가구, 사업체를 한 줄 요약한다.
  - 월평균 매출이 0 또는 미확보이면 `API 또는 상권코드 기준 매출 미제공`으로 사유를 붙인다.
  - 유동인구/상주인구/직장인구 등 주요 지표 중 비어 있는 항목은 `미확보지표`로 별도 표시한다.
- `데이터 품질 경고` finding을 보강했다.
  - 데이터 없음, 샘플 데이터, 월평균 매출 미확보, 오래된 기준월, 일부 provider 실패, 지역코드 부족을 구분해 표시한다.
  - `서울시 상권코드 미확보`처럼 구 단위 입력의 한계를 별도 원인으로 보여준다.

확인 예시:
```text
입력: 서울 마포구
지역 정규화:
시군구 단위까지 부분 정규화 / 시군구=마포구(11440) /
조회범위=SEMAS/SGIS는 구 단위 조회 가능, 서울시 상권 API는 동 또는 상권명 추가 필요

데이터 품질 경고:
월평균 매출 지표가 0원 또는 미확보 상태 /
일부 provider 미확보: seoul_golmok_trade_area_api /
서울시 상권코드 미확보: 구 단위 입력은 SEMAS/SGIS 조회는 가능하지만 서울시 상권 매출·유동 지표는 동/상권명 추가가 필요합니다.
```

검증 결과:
```text
python -m ruff format --check backend\app\agents\subagents\trade_area_location\trade_area_analysis.py backend\tests\test_trade_area_location.py : 통과
python -m ruff check backend\app\agents\subagents\trade_area_location\trade_area_analysis.py backend\tests\test_trade_area_location.py : 통과
python -m mypy backend\app\agents\subagents\trade_area_location\trade_area_analysis.py --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 52 passed
```

다음 단계:
- 4번 업종별 판단 로직을 playbook lens와 더 강하게 연결한다.
- 5번 점수화/판정 구조를 화면에서 바로 읽히는 종합 점수/항목 점수로 정리한다.
- 6번 월평균 매출 미확보 시 대체 매출 시나리오를 계산한다.
- 7번 현장 검증 액션을 업종/고객군/입지별로 더 구체화한다.
## 2026-05-07 추가 진행 로그 - 상권분석 결과 해석 4~7번 보강
기록 시각: 2026-05-07 12:56:51 +09:00

진행 범위:
4. 업종별 판단 로직
5. 점수화/판정 구조
6. 매출 데이터 없을 때 대체 시나리오
7. 다음 검증 액션 구체화

변경 내용:
- `업종별 실데이터 해석` finding을 추가했다.
  - 카페·외식: 유동인구, 테이크아웃 동선, 체류/회전 목적, 경쟁 밀도를 중심으로 해석한다.
  - 학원·교육: 학생·학부모 배후수요, 학교·아파트 접근성, 하교 후/저녁 시간대 수요를 중심으로 해석한다.
  - 뷰티·서비스: 예약 반복성, 직장/주거 고객 재방문 가능성, 접근 편의와 경쟁점 시술가를 중심으로 해석한다.
- `상권 점수표`를 종합 점수와 판정으로 보강했다.
  - 수요, 경쟁, 접근성·유동, 소비 패턴 적합성, 데이터 신뢰도 점수를 가중 평균해 `종합=NN점(판정)`으로 표시한다.
  - 판정 단계는 `진행 검토`, `조건부 검토`, `추가 검증`, `보류`로 구분한다.
- `의사결정 권고`에 종합점수와 판정을 함께 표시한다.
- `대체 매출 시나리오` finding을 추가했다.
  - 월평균 매출이 확보되어 있으면 공식 매출을 우선 사용하고 대체 시나리오는 보조로 표시한다.
  - 월평균 매출이 0 또는 미확보이면 업종별 기본 산식으로 보수/기준/낙관 매출 시나리오를 계산한다.
  - 카페: 일 유동인구 x 전환율 x 객단가 x 영업일
  - 학원: 상주인구 x 획득률 x 월수강료
  - 뷰티: 일 유동인구 x 방문전환율 x 객단가 x 영업일
- `next_actions`에 업종별 현장 검증 액션을 추가했다.
  - 카페: 등교·출근 전, 점심, 하교·퇴근 후 3개 시간대 유동과 테이크아웃 대기 동선 확인
  - 학원: 하교 후 학생 동선, 학부모 대기 동선, 학교·아파트 출입 동선 확인
  - 뷰티: 예약 피크 시간, 간판 노출, 여성 고객 접근 동선, 경쟁점 시술가 비교

확인 예시:
```text
입력: 서울 장위동 / 동덕여대 학생 / 학생 대상 테이크아웃 카페

업종별 실데이터 해석:
카페·외식 업종은 유동인구, 테이크아웃 동선, 체류/회전 목적, 경쟁 밀도가 핵심입니다.
유동인구 27,649명, 동종 업소 784개, 고객군=동덕여대 학생, 배후시설=동덕여자대학교.

상권 점수표:
종합=63점(조건부 검토) / 수요=74점(양호) / 경쟁=30점(취약) /
접근성·유동=68점(주의) / 소비 패턴 적합성=78점(양호) / 데이터 신뢰도=69점(주의)

대체 매출 시나리오:
카페 대체 산식: 일 유동인구 27,649 x 전환율/획득률 x 객단가 5,500원 x 26일.
시나리오: 보수=19,769,035원, 기준=39,538,070원, 낙관=71,168,526원.
```

검증 결과:
```text
python -m ruff format --check backend\app\agents\subagents\trade_area_location\trade_area_analysis.py backend\tests\test_trade_area_location.py : 통과
python -m ruff check backend\app\agents\subagents\trade_area_location\trade_area_analysis.py backend\tests\test_trade_area_location.py : 통과
python -m mypy backend\app\agents\subagents\trade_area_location\trade_area_analysis.py --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 52 passed
```

주의:
- 대체 매출 시나리오는 공식 매출 데이터가 아니라 검증용 가정값이다.
- 다음 고도화에서는 객단가, 전환율, 영업일을 입력값 또는 playbook 설정값으로 빼서 업종별 튜닝 가능하게 만드는 것이 좋다.
## 2026-05-07 추가 진행 로그 - 소상공인365 대비 갭 분석표 작성
기록 시각: 2026-05-07 13:30:11 +09:00

진행 내용:
- 소상공인365/상권정보시스템 상세분석 리포트와 현재 상권분석 에이전트 출력 간의 1차 갭 분석표를 작성했다.
- 새 문서: `backend/app/agents/subagents/trade_area_location/benchmark.md`

작성 기준:
- 실제 `마포구 연남동 + 카페/커피` 상세분석 PDF/캡처 수치는 아직 확보되지 않았으므로, 이번 문서는 공식 서비스 설명과 현재 에이전트 출력 구조 기준의 1차 구조 갭 분석이다.
- 참조:
  - 소상공인 상권정보시스템 서비스 개요: https://sg.sbiz.or.kr/godo/noticeInfo/serviceDef.sg
  - 공공데이터포털 소상공인365 상권분석 설명: https://www.data.go.kr/data/15143517/fileData.do

핵심 결론:
- 결과 품질 차이의 가장 큰 원인은 데이터 소스의 폭, 분석 공간 기준, 업종 코드 depth, 2차 가공지표, 시계열/비교군 부재다.
- 현재 에이전트는 실데이터 일부를 해석하는 MVP 수준이고, 소상공인365는 상권분석 전용 데이터 제품에 가깝다.
- 개선은 `analysis_area` 표준화, 업종코드 매핑, metric별 출처/기간/공간기준/신뢰도 메타, provider 확장, report payload 분리 순서로 진행하는 것이 좋다.

다음 작업 후보:
1. `benchmark_sbiz365_fields.csv` 작성
2. `TradeAreaMetric` / `TradeAreaAnalysisArea` 타입 추가
3. `trade_area_report.v1` 구조 설계
4. 마포구 연남동 카페 기준 실제 PDF/캡처 확보 후 숫자 비교표 작성

## 2026-05-07 추가 진행 로그 - 마포구 연남동 카페 소상공인365 PDF 분석
기록 시각: 2026-05-07 13:45:59 +09:00

진행 내용:
- 사용자가 제공한 `마포구 연남동 + 카페` 소상공인365 상세분석 PDF를 확인했다.
- 원본 파일:
  - `backend/app/agents/subagents/trade_area_location/reference_reports/mapo_yeonnam_cafe/sbiz365_mapo_yeonnam_cafe_20260507.pdf`
- PDF가 이미지 기반이라 텍스트 추출은 되지 않았고, PyMuPDF로 페이지를 렌더링해 핵심 수치를 정리했다.
- 분석 메모를 새로 작성했다.
  - `backend/app/agents/subagents/trade_area_location/reference_reports/mapo_yeonnam_cafe/analysis.md`
- 기존 갭 분석표에도 실제 PDF 기준 수치를 추가했다.
  - `backend/app/agents/subagents/trade_area_location/benchmark.md`

핵심 확인:
- 선택 영역 업소수 50개, 월평균 매출액 1,501만원, 월평균 매출건수 1,247건.
- 일평균 유동인구 7,396명, 주거인구 2,835명, 직장인구 2,328명.
- 매출은 주말 62.1%, 토요일 23.1%, 14~18시 46.5%, 여성 65.0%, 20대 38.1% 중심이다.
- 유동인구는 남성·중장년·고령층 비중이 높지만 실제 카페 매출 고객은 여성·20~30대 중심이라, 유동인구와 소비고객을 분리해서 해석해야 한다.
- 배달 매출은 합계 6,542만원, 여성 비중 74.5%로 확인됐다.

다음 구현 기준:
- 이 PDF를 benchmark fixture로 삼아 `TradeAreaAnalysisArea`, `TradeAreaMetric`, `trade_area_report.v1`을 우선 설계한다.
- 상권분석 에이전트는 "없음" 카드 대신 metric별 `source`, `period`, `area_basis`, `confidence`, `missing_reason`을 보여줘야 한다.

## 2026-05-07 추가 진행 로그 - 상권분석 리포트 구조 1차 구현
기록 시각: 2026-05-07 14:15:13 +09:00

진행 내용:
- 상권분석 도메인 내부에 리포트형 출력 구조를 추가했다.
- 새 파일:
  - `backend/app/agents/subagents/trade_area_location/report_schema.py`
- 추가 구조:
  - `TradeAreaAnalysisArea`: 선택 영역, 서울 상권, 행정동, 시군구 등 분석 공간 기준을 분리하는 TypedDict.
  - `TradeAreaMetric`: 지표값, 단위, 기준기간, 공간 기준, 출처, 신뢰도, 미확보 사유를 담는 TypedDict.
  - `TradeAreaReport`: `trade_area_report.v1` 리포트 payload 구조.
- `build_trade_area_report()` builder를 추가해 기존 `trade_area_data`, `region_normalization`, `scorecard`, `data_coverage`로 리포트 payload를 생성하게 했다.
- `trade_area_analysis.py`에서 builder를 호출하고, 기존 공통 계약을 깨지 않도록 `리포트 payload v1` finding으로 준비 상태를 요약해 표시한다.

설계 원칙:
- 공통 `AgentRunResponse` 스키마는 수정하지 않았다.
- 현재는 상권분석 서브에이전트 내부 구조로만 둔다.
- 나중에 프런트/도메인 매니저에서 구조화 payload를 직접 받을 필요가 생기면 공통 계약 변경을 별도 협의한다.

검증:
```text
python -m ruff format --check backend\app\agents\subagents\trade_area_location\trade_area_analysis.py backend\app\agents\subagents\trade_area_location\report_schema.py backend\tests\test_trade_area_location.py : 통과
python -m ruff check backend\app\agents\subagents\trade_area_location\trade_area_analysis.py backend\app\agents\subagents\trade_area_location\report_schema.py backend\tests\test_trade_area_location.py : 통과
python -m mypy backend\app\agents\subagents\trade_area_location\trade_area_analysis.py backend\app\agents\subagents\trade_area_location\report_schema.py --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 53 passed
```

## 2026-05-07 추가 진행 로그 - trade_area_report.v1 응답 및 테스트 화면 연결
기록 시각: 2026-05-07 14:34:03 +09:00

진행 내용:
- `trade_area_report.v1`을 기존 findings 요약에만 두지 않고 실제 API 응답 payload로 노출했다.
- 공통 `AgentRunResponse`에 선택 확장 필드 `artifacts: dict[str, Any]`를 추가했다.
  - 공통 파일 수정 사유: 표/차트/계산 payload처럼 findings만으로 표현하기 어려운 구조화 데이터를 프런트와 도메인 매니저가 안정적으로 받을 필요가 있다.
  - 필수 계약은 기존 `summary`, `findings`, `risks`, `next_actions`, `evidence`, `confidence`, `handoff` 그대로 유지한다.
  - 공통 UI가 모르는 artifact는 무시해도 된다.
- 상권분석 서브에이전트는 `artifacts.trade_area_report`에 리포트 payload를 넣는다.
- 상권 도메인 매니저 aggregate 응답은 서브에이전트 artifact를 `artifacts.subagent_artifacts`로 보존한다.
- 프런트 테스트 화면은 `trade_area_report.v1`이 있으면 별도 리포트 패널을 표시한다.
  - 분석영역 수
  - 확보 지표 수
  - 미확보 지표 수
  - 분석영역 chip
  - 핵심 지표 table
  - 해석 목록
  - 소상공인365 대비 미확보 지표 목록
- 계약 문서도 optional `artifacts` 설명을 반영했다.

수정 파일:
- `backend/app/schemas/agent_contract.py`
- `backend/app/agents/subagents/trade_area_location/trade_area_analysis.py`
- `backend/app/agents/domain_managers/trade_area_location.py`
- `frontend/src/types/agent.ts`
- `frontend/src/App.tsx`
- `frontend/src/styles.css`
- `docs/agent-contract.md`
- `docs/operations/json-contracts/06-subagent-to-manager.jsonc`
- `backend/tests/test_trade_area_location.py`
- `backend/tests/agent_contract_assertions.py`

검증:
```text
python -m ruff format --check backend\app\schemas\agent_contract.py backend\app\agents\subagents\trade_area_location\trade_area_analysis.py backend\app\agents\domain_managers\trade_area_location.py backend\tests\test_trade_area_location.py backend\tests\agent_contract_assertions.py : 통과
python -m ruff check backend\app\schemas\agent_contract.py backend\app\agents\subagents\trade_area_location\trade_area_analysis.py backend\app\agents\domain_managers\trade_area_location.py backend\tests\test_trade_area_location.py backend\tests\agent_contract_assertions.py : 통과
python -m mypy backend\app\schemas\agent_contract.py backend\app\agents\subagents\trade_area_location\trade_area_analysis.py backend\app\agents\subagents\trade_area_location\report_schema.py backend\app\agents\domain_managers\trade_area_location.py --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 53 passed
npm run build (frontend) : 통과
```

주의:
- `python -m pytest -q backend\tests\test_trade_area_location.py backend\tests\test_agent_runtime.py`를 같이 실행했을 때 `test_agent_runtime.py`의 LLM 사용 테스트 3개가 실패했다.
- 실패 원인은 로컬 LLM endpoint 접속이 현재 샌드박스 네트워크 권한에서 차단된 것으로 보이며, 이번 `artifacts`/프런트 리포트 변경과 직접 관련은 없다.

## 2026-05-07 추가 진행 로그 - 테스트 화면 Failed to fetch 해결
기록 시각: 2026-05-07 14:47:55 +09:00

문제:
- 프런트 테스트 화면에서 `Failed to fetch`가 표시되고 도메인 매니저/서브에이전트 목록이 비어 있었다.

원인:
- 백엔드는 정상 동작 중이었지만 CORS 허용 origin이 `FRONTEND_URL` 단일 값 중심이었다.
- 현재 Vite 테스트 화면은 `http://127.0.0.1:5173` 또는 `http://localhost:5173`에서 열리므로 브라우저 요청이 차단됐다.

조치:
- `backend/app/core/config.py`에 `Settings.cors_origins()`를 추가했다.
  - `FRONTEND_URLS`가 있으면 쉼표 구분 origin을 읽는다.
  - 로컬 개발 기본 origin으로 `localhost/127.0.0.1`의 3000, 5173 포트를 허용한다.
- `backend/app/main.py`에서 `allow_origins=settings.cors_origins()`를 사용하도록 변경했다.
- 백엔드 dev server를 재시작했다.

확인:
```text
GET http://127.0.0.1:8000/api/agents/registry Origin=http://127.0.0.1:5173 : 200, Access-Control-Allow-Origin=http://127.0.0.1:5173
GET http://127.0.0.1:8000/api/agents/registry Origin=http://localhost:5173 : 200, Access-Control-Allow-Origin=http://localhost:5173
```

검증:
```text
python -m ruff format --check backend\app\core\config.py backend\app\main.py : 통과
python -m ruff check backend\app\core\config.py backend\app\main.py : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 53 passed
npm run build : 통과
```

## 2026-05-07 추가 진행 로그 - trade_area_report.v1 표/차트 프런트 표시
기록 시각: 2026-05-07 14:58:59 +09:00

진행 내용:
- 테스트 화면의 `trade_area_report.v1` 패널에 차트 표시를 추가했다.
- 기존 표시는 유지:
  - 분석영역 수
  - 확보 지표 수
  - 미확보 지표 수
  - 분석영역 chip
  - 핵심 지표 table
  - 해석
  - 소상공인365 대비 미확보 지표
- 추가 표시:
  - `핵심 지표 차트`: 확보된 숫자 지표를 정규화 막대 차트로 표시.
  - `미확보 사유 차트`: `missing_reason`별 미확보 지표 수를 막대 차트로 표시.

구현 방식:
- 별도 차트 라이브러리는 추가하지 않았다.
- `frontend/src/App.tsx`에 `MetricBarChart`, `MissingReasonChart`, `countMissingReasons()`를 추가했다.
- `frontend/src/styles.css`에 리포트 차트 레이아웃과 막대 스타일을 추가했다.

검증:
```text
npm run build : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 53 passed
127.0.0.1:5173 프런트 dev server 포트 확인 : 성공
127.0.0.1:8000 백엔드 dev server 포트 확인 : 성공
```

## 2026-05-07 추가 진행 로그 - 서울시 상권분석 API 세부 필드 매핑
기록 시각: 2026-05-07 15:28:11 +09:00

진행 내용:
- 서울시 우리마을가게 상권분석서비스 API row를 `trade_area_report.v1`에서 바로 사용할 수 있는 세부 지표로 매핑했다.
- 매출 지표:
  - `monthly_avg_transactions`
  - `weekday_weekend_sales_ratio`
  - `day_of_week_sales`
  - `time_band_sales`
  - `gender_age_sales`
- 유동 지표:
  - `day_of_week_footfall`
  - `time_band_footfall`
  - `gender_age_footfall`
- 점포 지표:
  - 서울시 점포 row의 `SIMILR_INDUTY_STOR_CO` 등 후보 필드를 `store_count`, `same_category_store_count`로 매핑했다.
- 기존 호환용 필드(`sales_by_day`, `sales_by_time`, `sales_by_customer`, `footfall_by_day`, `footfall_by_time`, `footfall_by_customer`)는 유지했다.

중요 결정:
- 소상공인365 대비 미확보 지표 중 서울시 API로 확보 가능한 매출 세부 지표는 `not_mapped`에서 제거했다.
- `visitor_profile`, `delivery_sales`는 현재 서울시/SEMAS/SGIS provider만으로 직접 확보하기 어려우므로 `provider_unavailable`로 남긴다.
- 리포트 지표 값은 숫자뿐 아니라 요일/시간대/성별·연령별 dict 형태도 허용한다.

수정 파일:
- `backend/app/tools/trade_area_tool.py`
- `backend/app/agents/subagents/trade_area_location/report_schema.py`
- `backend/tests/test_trade_area_location.py`
- `frontend/src/types/agent.ts`
- `frontend/src/App.tsx`

검증:
```text
python -m ruff format backend\app\tools\trade_area_tool.py backend\app\agents\subagents\trade_area_location\report_schema.py backend\tests\test_trade_area_location.py : 통과
python -m ruff check backend\app\tools\trade_area_tool.py backend\app\agents\subagents\trade_area_location\report_schema.py backend\tests\test_trade_area_location.py : 통과
python -m mypy backend\app\tools\trade_area_tool.py backend\app\agents\subagents\trade_area_location\report_schema.py --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 54 passed
npm run build : 통과
```

## 2026-05-07 추가 진행 로그 - 방문고객 추정/배달 수요 신호 슬롯 추가
기록 시각: 2026-05-07 15:44:35 +09:00

진행 내용:
- 소상공인365 대비 미확보 지표 중 `visitor_profile`은 완전 미확보로 두지 않고 서울시 세부 매출/유동 지표 기반 추정값으로 생성하도록 했다.
- `visitor_profile` 추정 기준:
  - `gender_age_sales`
  - `gender_age_footfall`
  - `time_band_sales`
  - `time_band_footfall`
- 정확한 배달 매출액인 `delivery_sales`는 계속 `provider_unavailable`로 둔다.
- 대신 배달 수요지수, 주문량, 피크타임, 접근성, 기준일자를 받을 수 있는 `delivery_market_signal` 지표 슬롯을 추가했다.

공공데이터 최신성:
- 공공데이터포털 `소상공인시장진흥공단_소상공인365_배달상권_20250831`은 데이터 기준일자 2025년 8월, 등록일 2025-11-03, 수정일 2025-11-10로 확인했다.
- 2026-05-07 기준 실시간 데이터는 아니지만 공개 파일데이터 중 최신 배포본 성격으로 보인다.
- 향후 연동 시 리포트에 `source_period=2025-08` 같은 기준일자를 반드시 표시한다.

수정 파일:
- `backend/app/agents/subagents/trade_area_location/report_schema.py`
- `backend/tests/test_trade_area_location.py`
- `backend/app/agents/subagents/trade_area_location/benchmark.md`

검증:
```text
python -m ruff format backend\app\agents\subagents\trade_area_location\report_schema.py backend\tests\test_trade_area_location.py : 통과
python -m ruff check backend\app\agents\subagents\trade_area_location\report_schema.py backend\tests\test_trade_area_location.py : 통과
python -m mypy backend\app\agents\subagents\trade_area_location\report_schema.py --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 54 passed
```

## 2026-05-07 추가 진행 로그 - 광역시 Provider Inventory 작성
기록 시각: 2026-05-07 15:54:23 +09:00

진행 내용:
- 서울 외 광역시/특별자치시의 상권분석 보강 가능성을 정리하기 위해 `metro_provider_inventory.md`를 추가했다.
- provider 계층을 `seoul_provider`, `metro_provider`, `base_national_provider`로 구분했다.
- 광역시별 상태를 `확보 가능`, `일부 가능`, `확인 필요`, `현재 불가` 기준으로 분류했다.

초기 판단:
- 서울: 상세 provider 확보 가능, 이미 연동 중.
- 대전: 매출분석/유동/성별·연령대 비율 서비스 근거가 있어 서울 외 최우선 조사 후보.
- 부산: 집객시설 API가 명확해 입지 보강 provider로 우선 적용 가능.
- 대구: 수성구 유동/차량통행량 API 사례와 서비스인구 체계가 있어 추가 조사 가치 있음.
- 광주: 광산구 창폐업/생존율/고객경쟁률 사례가 있어 상권 안정성 보강 후보.
- 인천/울산/세종: 포털·일부 데이터는 있으나 상권분석 직접 지표/API 공개 여부는 추가 확인 필요.

수정 파일:
- `backend/app/agents/subagents/trade_area_location/metro_provider_inventory.md`
- `backend/app/agents/subagents/trade_area_location/guide.md`
- `Daily.md`

## 2026-05-07 추가 진행 로그 - 부산 metro provider 1차 연동
기록 시각: 2026-05-07 16:00:28 +09:00

진행 내용:
- `backend/app/tools/trade_area_tool.py`에 `fetch_metro_trade_area_data()`를 추가했다.
- 첫 metro provider로 `부산광역시_상권 집객시설 현황` API를 연결했다.
- `fetch_full_trade_area_data()`의 병합 대상에 metro provider를 추가했다.
- 부산 provider 정규화 지표:
  - `data_scope=metro_enriched`
  - `anchor_facility_count`
  - `anchor_facility_mix`
  - `anchor_facilities`
  - `metro_facility_distribution`
  - `metro_samples`
- `trade_area_report.v1` 핵심 지표에 `집객시설 수`, `집객시설 구성`을 추가했다.

실제 호출 확인:
- 현재 환경에는 공공데이터포털 키가 존재한다.
- 샌드박스 내부 호출은 네트워크 권한으로 차단됐다.
- 권한상승 후 실제 부산 API 호출 결과: `HTTP Error 403: Forbidden`.
- 판단: 현재 키는 SEMAS에는 쓰이더라도 부산 집객시설 API에 대해 별도 활용신청/승인이 필요할 가능성이 높다.

검증:
```text
python -m ruff format backend\app\tools\trade_area_tool.py backend\app\agents\subagents\trade_area_location\report_schema.py backend\tests\test_trade_area_location.py : 통과
python -m ruff check backend\app\tools\trade_area_tool.py backend\app\agents\subagents\trade_area_location\report_schema.py backend\tests\test_trade_area_location.py : 통과
python -m mypy backend\app\tools\trade_area_tool.py backend\app\agents\subagents\trade_area_location\report_schema.py --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 56 passed
```

## 2026-05-07 추가 진행 로그 - tools 도메인 폴더 기준 모듈화
기록 시각: 2026-05-07 16:31:01 +09:00

배경:
- 사용자 지시: 여러 팀원이 같은 `STARTUP` 프로젝트를 공유하므로, 개별 도메인 작업은 반드시 해당 도메인 폴더 안에서 진행해야 한다.
- 기존 1차 구현에서는 metro/부산 provider 코드가 `backend/app/tools/trade_area_tool.py`에 직접 들어가 공유 tools 파일이 비대해지는 문제가 있었다.

조치:
- `backend/app/tools/trade_area_location/providers/` 디렉토리를 추가했다.
- provider 공통 유틸을 `backend/app/tools/trade_area_location/providers/common.py`로 분리했다.
- metro provider 구현을 `backend/app/tools/trade_area_location/providers/metro.py`로 이동했다.
- `backend/app/tools/trade_area_tool.py`는 기존 호환을 위해 `fetch_metro_trade_area_data`를 import해서 호출하는 facade 역할만 유지한다.
- 중단된 대전 provider 진행분도 root tools 파일에 남기지 않고 `providers/metro.py` 안에서 정리했다.

현재 provider 파일 배치:
```text
backend/app/tools/trade_area_location/providers/__init__.py
backend/app/tools/trade_area_location/providers/common.py
backend/app/tools/trade_area_location/providers/metro.py
```

검증:
```text
python -m ruff check backend\app\tools\trade_area_tool.py backend\app\tools\trade_area_location\providers backend\tests\test_trade_area_location.py : 통과
python -m mypy backend\app\tools\trade_area_tool.py backend\app\tools\trade_area_location\providers --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 57 passed
```

운영 원칙:
- 앞으로 상권·입지 도메인 provider, 캐시, 정규화, 지오코딩, 파일데이터 연동은 `backend/app/tools/trade_area_location/` 하위에서 작업한다.
- `backend/app/tools/trade_area_tool.py`는 기존 API 호환을 위한 facade로만 사용하고 신규 구현 본문을 추가하지 않는다.
- 공통 파일 수정이 꼭 필요하면 guide.md와 Daily.md에 사유, 수정 범위, 되돌릴 때 확인할 점을 기록한다.
## 2026-05-08 추가 진행 로그 - fetch_full_trade_area_data 통합 검증
기록 시각: 2026-05-08 09:11:13 +09:00

진행 내용:
- `fetch_full_trade_area_data()` 통합 결과에 서울 현재 지표와 서울 시계열 지표가 함께 병합되는지 확인했다.
- 테스트 기준으로는 SEMAS + 서울 현재 provider + 서울 시계열 provider 병합이 정상이다.
- 확인 테스트: `python -m pytest -q backend\tests\test_trade_area_location.py -k "full_trade_area"` 통과, `1 passed, 57 deselected`.

실데이터 확인 결과:
- 2026-05-08 09시 기준 서울 열린데이터광장 API가 `TbgisTrdarRelm`, `VwsmTrdarSelngQq`, `VwsmTrdarFlpopQq`, `VwsmTrdarStorQq` 모두 30~60초 timeout을 반환했다.
- 따라서 현재 시점의 실제 `fetch_full_trade_area_data()` 호출은 SEMAS/SGIS만 성공하고 서울 현재/시계열 provider는 `request_failed: timed out`으로 빠져 `monthly_avg_sales`, `daily_footfall`, `trend_summary`가 통합 결과에 들어오지 않았다.
- 판단: 병합 로직 문제라기보다 서울 열린데이터광장 API 응답 지연/장애 또는 일시 접속 문제 가능성이 높다.

다음 조치:
- 서울 API가 정상 응답할 때 같은 조건으로 실데이터 통합 호출을 재검증한다.
- 서울 provider는 외부 API 지연에 취약하므로 추후 캐시, service별 부분 성공 허용, timeout/retry 정책을 검토한다.

## 2026-05-08 추가 진행 로그 - trade_area_tool 도메인 폴더 이관
기록 시각: 2026-05-08 09:26:23 +09:00

배경:
- 팀 공통 서버에서 `domain_managers/trade_area_location.py`는 최신인데 `app.tools.trade_area_tool`이 구버전이면 `enrich_trade_area_inputs` import error가 발생한다.
- 상권분석 도메인 전용 tool 구현 본문이 공유 `backend/app/tools/` 바로 아래에 있으면 팀원 공통 파일과 섞여 배포/모듈화 기준이 흔들린다.

조치:
- 구현 본문을 `backend/app/tools/trade_area_location/trade_area_tool.py`로 이동했다.
- 도메인 매니저 import를 `app.tools.trade_area_location.trade_area_tool` 기준으로 변경했다.
- `code_cache_loader.py`와 상권 테스트도 새 도메인 tool 경로를 바라보도록 변경했다.
- 기존 `backend/app/tools/trade_area_tool.py` facade는 최종적으로 제거했다. 상권 도메인 코드는 root tools 파일을 참조하지 않는다.

현재 tool 배치:
```text
backend/app/tools/trade_area_location/trade_area_tool.py
backend/app/tools/trade_area_location/region_normalizer.py
backend/app/tools/trade_area_location/geocoder.py
backend/app/tools/trade_area_location/code_cache_loader.py
backend/app/tools/trade_area_location/providers/common.py
backend/app/tools/trade_area_location/providers/metro.py
backend/app/tools/trade_area_location/providers/seoul_trend.py
```

검증:
```text
python -m ruff check backend\app\tools\trade_area_location backend\app\agents\domain_managers\trade_area_location.py backend\tests\test_trade_area_location.py : 통과
python -m mypy backend\app\tools\trade_area_location backend\app\agents\domain_managers\trade_area_location.py --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 58 passed
```

서버 반영 주의:
- 서버에는 `backend/app/agents/domain_managers/trade_area_location.py`만 올리면 안 되고 `backend/app/tools/trade_area_location/` 전체를 함께 반영해야 한다.
- `backend/app/tools/trade_area_tool.py`는 더 이상 필요하지 않다.

## 2026-05-08 추가 진행 로그 - root tools 파일 제거 기준 정정
기록 시각: 2026-05-08 09:31:10 +09:00

정정 내용:
- 사용자 지시 기준은 `backend/app/tools/` 바로 아래에 상권 도메인 파일을 만들지 않는 것이다.
- 따라서 root `backend/app/tools/trade_area_tool.py` 호환 facade도 삭제했다.
- 상권 도메인에서 사용하는 모든 tool 관련 파일은 `backend/app/tools/trade_area_location/` 아래에만 둔다.

현재 상권 도메인 import 기준:
```text
from app.tools.trade_area_location.trade_area_tool import enrich_trade_area_inputs
```

검증:
```text
rg "app\.tools\.trade_area_tool|from app\.tools import trade_area_tool" backend\app backend\tests : 상권 코드 참조 없음
python -m ruff check backend\app\tools\trade_area_location backend\app\agents\domain_managers\trade_area_location.py backend\tests\test_trade_area_location.py : 통과
python -m mypy backend\app\tools\trade_area_location backend\app\agents\domain_managers\trade_area_location.py --ignore-missing-imports : 통과
python -m pytest -q backend\tests\test_trade_area_location.py : 통과, 58 passed
```

주의:
- 상권 도메인은 root tools 파일 없이 동작한다.
- 단, 법무 도메인 쪽은 현재 `app.tools.public_data_client`, `app.tools.law_open_api_client`, `app.tools.kipris_trademark_client`를 참조한다. `backend/app/tools/` 바로 아래 파일 전체를 삭제해도 전체 프로그램이 안전하려면 법무 도메인 tool 이관은 별도 담당 영역에서 추가로 진행해야 한다.
