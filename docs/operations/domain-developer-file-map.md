# 도메인 개발자 파일 분리 기준

## 목적
여러 명이 도메인별로 개발할 때 서로의 파일을 덜 건드리도록 코드 위치와 수정 책임을 분리한다.

## 기본 원칙
- 총괄은 공통 계약, 레지스트리, 오케스트레이터, 공통 selector를 관리한다.
- 도메인 개발자는 자기 도메인 매니저 구현과 자기 도메인 서브에이전트 라우팅 프로파일만 수정한다.
- 새 ID를 만들지 않는다. 매니저와 서브에이전트 ID는 `backend/app/agents/registry.py`를 따른다.
- 공통 파일 수정이 필요하면 먼저 총괄에게 요청한다.

## 총괄 관리 파일
| 파일 | 책임 |
|---|---|
| `backend/app/agents/registry.py` | 12개 매니저와 58개 서브에이전트 공식 ID |
| `backend/app/agents/manager_routing_profiles.py` | 오케스트레이터가 매니저를 고르는 12개 매니저 기준 |
| `backend/app/agents/manager_selector.py` | 매니저 점수 계산과 자동 선택/후보/제외 정책 |
| `backend/app/agents/subagent_selector.py` | 서브에이전트 점수 계산 공통 유틸 |
| `backend/app/agents/subagent_routing_profiles/__init__.py` | 도메인별 서브에이전트 프로파일 조립과 검증 |
| `backend/app/agents/subagent_routing_profiles/types.py` | 서브에이전트 프로파일 타입 |
| `backend/app/agents/orchestrator.py` | 선택된 매니저로 실행 계획 생성 |
| `backend/app/agents/runner.py` | 구현된 매니저 등록과 실행 디스패치 |
| `backend/app/schemas/*` | API와 에이전트 계약 스키마 |

## 도메인 개발자 관리 파일
| 도메인 매니저 | 매니저 구현 | 서브에이전트 라우팅 프로파일 |
|---|---|---|
| `common_ops` | `backend/app/agents/domain_managers/common_ops.py` | `backend/app/agents/subagent_routing_profiles/common_ops.py` |
| `market_validation` | `backend/app/agents/domain_managers/market_validation.py` | `backend/app/agents/subagent_routing_profiles/market_validation.py` |
| `trade_area_location` | `backend/app/agents/domain_managers/trade_area_location.py` | `backend/app/agents/subagent_routing_profiles/trade_area_location.py` |
| `legal_compliance` | `backend/app/agents/domain_managers/legal_compliance.py` | `backend/app/agents/subagent_routing_profiles/legal_compliance.py` |
| `funding_investment` | `backend/app/agents/domain_managers/funding_investment.py` | `backend/app/agents/subagent_routing_profiles/funding_investment.py` |
| `finance_tax` | `backend/app/agents/domain_managers/finance_tax.py` | `backend/app/agents/subagent_routing_profiles/finance_tax.py` |
| `people_labor` | `backend/app/agents/domain_managers/people_labor.py` | `backend/app/agents/subagent_routing_profiles/people_labor.py` |
| `marketing_gtm` | `backend/app/agents/domain_managers/marketing_gtm.py` | `backend/app/agents/subagent_routing_profiles/marketing_gtm.py` |
| `operations_it` | `backend/app/agents/domain_managers/operations_it.py` | `backend/app/agents/subagent_routing_profiles/operations_it.py` |
| `growth_risk` | `backend/app/agents/domain_managers/growth_risk.py` | `backend/app/agents/subagent_routing_profiles/growth_risk.py` |
| `document_report` | `backend/app/agents/domain_managers/document_report.py` | `backend/app/agents/subagent_routing_profiles/document_report.py` |
| `quality_evidence` | `backend/app/agents/domain_managers/quality_evidence.py` | `backend/app/agents/subagent_routing_profiles/quality_evidence.py` |

아직 매니저 구현 파일이 없는 도메인은 위 경로에 새 파일을 만들고 `runner.py` 등록은 총괄 확인 후 진행한다.

## 서브에이전트 라우팅 프로파일 작성 규칙
각 도메인 파일은 `PROFILE_OVERRIDES`만 수정한다.

```python
PROFILE_OVERRIDES = {
    "market_validation_problem_discovery": {
        "routing_order": 10,
        "objective": "고객 문제와 창업 아이템의 검증 가설을 먼저 구조화",
        "reason": "검증 질문에서는 해결책보다 고객 문제 확인이 선행되어야 합니다.",
        "keywords": ["문제", "고객", "가설", "검증"],
        "business_types": ["cafe", "restaurant"],
        "stages": ["idea", "pre_open"],
        "goals": ["validation"],
        "base_required": True,
    }
}
```

필드 의미:
- `routing_order`: 같은 도메인 안에서 실행 계획에 표시될 순서
- `objective`: 서브에이전트가 수행할 일
- `reason`: 선택 이유
- `keywords`: 사용자 입력에 직접 매칭할 단어
- `business_types`, `operation_types`, `stages`, `goals`, `constraints`: 입력 분석 결과와 매칭할 조건
- `risk_level`: `low`, `medium`, `high`
- `default_priority`: `P0`, `P1`, `P2`
- `base_required`: 해당 매니저가 선택되면 기본 포함할 서브에이전트인지 여부

## 개발자별 작업 순서
1. `docs/team-common-brief.md`와 이 문서를 읽는다.
2. 자기 도메인의 `subagent_routing_profiles/{manager_id}.py`를 먼저 수정한다.
3. 자기 도메인의 `domain_managers/{manager_id}.py`를 구현한다.
4. `backend/tests/test_{manager_id}.py`를 추가한다.
5. 로컬에서 `python -m pytest -q backend/tests/test_{manager_id}.py`를 실행한다.
6. 공통 반영 전 `bash scripts/check.sh`를 실행한다.

## 충돌을 줄이는 규칙
- 다른 도메인의 `subagent_routing_profiles/*.py`는 수정하지 않는다.
- `manager_routing_profiles.py` 수정이 필요하면 총괄에게 키워드와 이유를 전달한다.
- `registry.py`에 없는 서브에이전트 ID를 추가하지 않는다.
- 공통 selector 로직 수정은 총괄 작업으로 둔다.
