# [티켓] 도메인 매니저 통합 실행 모드(`_run_auto_selected`) 추가 요청

발행 시각: 2026-05-08
발행자: 총괄
대상: 도메인 개발자 7명 (각 도메인 매니저 담당자)

---

## 한 줄 요약

> 오케스트레이션 엔진이 **매니저 단위로만** 1번 호출하도록 리팩토링됐다. 매니저가 자기 안 서브에이전트를 통제·실행·종합하는 통합 모드(`_run_auto_selected`)를 갖춰야 새 흐름이 정상 동작한다. **trade_area_location 매니저의 패턴을 그대로 따라 9개 매니저에 적용해주세요.**

---

## 배경

### 명문화된 책임 분리 원칙 (2026-04-30 active-decisions)

> "오케스트레이터는 사용자 입력을 분석해 도메인 매니저만 선택하고, **서브에이전트 선택과 순서는 각 도메인 매니저의 `plan_subagents()`가 결정**한다."
>
> "매니저는 자기 도메인의 서브에이전트 계획과 실행 결과를 오케스트레이터에게 보고"

### 그동안 깨져 있던 부분

- 오케스트레이션 엔진(`backend/app/agents/orchestration_engine.py`)이 서브에이전트 단위 step을 만들어 `run_agent`를 직접 호출하고 있었다.
- 매니저는 plan만 제공하고 실제 실행은 엔진이 — 매니저가 "조언자 + 라우터"로 강등된 상태였다.
- 결과: 결과 화면에 매니저 종합 진단 없이 서브에이전트별 결과가 그대로 펼쳐지고, 도메인 컨텍스트 finding이 누락되었다.

### 2026-05-08 총괄 리팩토링 진행

- `OrchestrationRunStep.agent_id` 필드 제거 → 매니저 단위 step만 유지
- step에 `subagent_monitors: list[SubagentMonitor]` 필드 추가 (관찰 전용)
- 엔진이 `inputs.auto_select_subagents=True`로 매니저 통합 모드를 트리거
- 매니저 응답에서 `_update_subagent_monitors`가 서브에이전트별 모니터 정보를 합성

### 검증 결과 (2026-05-08 기준)

`trade_area_location` 매니저는 이미 `_run_auto_selected` 패턴을 갖고 있어 새 흐름이 **완전 동작 확인됨**:

- step 1개 (매니저 단위), `agent_id` 필드 없음
- `result.agent = "상권·부동산·입지 도메인 매니저"` (매니저 통합 응답)
- `result.findings = 33개` (서브에이전트별 결과 prefix로 통합)
- `step.subagent_monitors[i].executed/has_artifact/finding_count` 정확 매칭
- SGIS 실데이터까지 흘러옴 (주거 277,683명 / 직장 198,800명)

**나머지 8개 매니저는 통합 모드를 지원하지 않아** `auto_select_subagents=True` 깃발이 무시되고 단일 서브에이전트만 응답되는 상태입니다.

---

## 요청 작업

다음 8개 매니저 파일에 `trade_area_location.py`의 `_run_auto_selected` 패턴을 적용해주세요:

| 매니저 파일 | 담당 도메인 |
|---|---|
| `backend/app/agents/domain_managers/market_validation.py` | 사업아이템·시장검증 |
| `backend/app/agents/domain_managers/finance_tax.py` | 재무·세무·손익 |
| `backend/app/agents/domain_managers/legal_compliance.py` | 법무·인허가·컴플라이언스 |
| `backend/app/agents/domain_managers/document_report.py` | 문서·리포트 생성 |
| `backend/app/agents/domain_managers/marketing_gtm.py` | 마케팅·브랜드·GTM |
| `backend/app/agents/domain_managers/growth_risk.py` | 성장·스케일업·위기관리 |
| `backend/app/agents/domain_managers/operations_it.py` | 운영·SOP·IT |
| `backend/app/agents/domain_managers/people_labor.py` | 인력·조직·노무 |
| `backend/app/agents/domain_managers/common_ops.py` | 공통 운영 |

> **공통 운영(common_ops)** 매니저의 `common_ops_final_synthesis` 서브에이전트는 종합 분석이라 단일 서브에이전트만 호출하는 패턴이 맞을 수 있습니다. 통합 모드가 필요한지 도메인 측에서 판단 부탁드립니다.

---

## 인터페이스 합의 (총괄 측 약속)

### 호출 측 (오케스트레이션 엔진)

엔진은 매니저별 1회만 호출하며 다음과 같이 인자를 보냅니다:

```python
agent_request = AgentRunRequest(
    request_id=f"{step.order}_{step.manager_id}",
    manager_id=step.manager_id,
    agent_id=<placeholder>,      # 첫 서브에이전트 ID 또는 매니저 ID. 통합 모드라 의미 없음.
    inputs={
        ...,
        "auto_select_subagents": True,        # ← 통합 모드 트리거
        "previous_manager_results": {...},     # 이전 wave의 upstream 매니저 응답들
        "upstream_handoffs": [...],            # upstream의 handoff 추천
    },
)
result = run_agent(agent_request)   # → manager.run(request) 호출
```

### 매니저가 갖춰야 할 것 (도메인 측 작업)

```python
class XxxManager(DomainAgent):
    manager_id = "..."
    supported_agent_ids = {...}
    implemented_agent_ids = supported_agent_ids

    def plan_subagents(self, request, context) -> list[dict]:
        # 기존 그대로
        ...

    def run(self, request: AgentRunRequest) -> AgentRunResponse:
        # 1. (선택) request enrich (도메인이 필요로 하는 입력 보강)
        request = _enrich_request(request)  # 매니저별로 다를 수 있음

        # 2. 통합 모드 분기 (★ 여기가 핵심 추가 ★)
        if request.inputs.get("auto_select_subagents"):
            return self._run_auto_selected(request, _handlers())

        # 3. 단일 dispatch (기존 패턴 유지 — 수동 테스트 호환)
        handler = _handlers().get(request.agent_id)
        if handler is None:
            return self._blocked_unknown_agent(request)
        return handler(request)

    def _run_auto_selected(
        self,
        request: AgentRunRequest,
        handlers: dict[str, SubagentHandler],
    ) -> AgentRunResponse:
        selected_agent_ids, selection_note = _select_subagents(request)
        responses = [
            handlers[agent_id](request.model_copy(update={"agent_id": agent_id}))
            for agent_id in selected_agent_ids
        ]
        return _aggregate_responses(
            request=request,
            selected_agent_ids=selected_agent_ids,
            responses=responses,
            selection_note=selection_note,
        )
```

### 응답 형식 합의 (★ 모니터 매칭에 필수 ★)

매니저 통합 응답은 다음 형식을 만족해야 엔진의 `_update_subagent_monitors`가 정확히 매칭됩니다:

| 필드 | 형식 | 사용처 |
|---|---|---|
| `agent` | `"<도메인 매니저 한글명>"` | UI 표시 |
| `findings[i].title` | `"{서브에이전트_한글명}: {원본 title}"` (prefix 패턴) | 모니터의 `finding_count` 매칭 |
| `artifacts.subagent_artifacts` | `{서브에이전트_한글명: {...}}` (서브에이전트 이름 키) | 모니터의 `has_artifact` 매칭 |
| `risks` / `next_actions` / `evidence` | 통합·중복 제거 | 종합 진단 |
| `confidence` | 서브에이전트 평균 또는 자체 산정 | 종합 |
| `handoff` | 다음 매니저/서브에이전트 추천 (1개) | wave 핸드오프 |

→ **서브에이전트 한글 이름은 `backend/app/agents/registry.py:SUBAGENTS`의 `name` 필드와 일치**해야 합니다. (엔진이 registry 기반으로 agent_id↔한글명 매핑하기 때문)

---

## 참조 구현

`backend/app/agents/domain_managers/trade_area_location.py:66-114` 의 `run()`/`_blocked_unknown_agent()`/`_run_auto_selected()` 흐름과 같은 파일 line 360~570 의 `_aggregate_responses`, `_prefixed_findings`, `_dedupe_risks`, `_dedupe_next_actions`, `_dedupe_evidence`, `_aggregate_artifacts`, `_aggregate_confidence`, `_pick_handoff` 헬퍼들을 참고해주세요.

특히 다음 헬퍼들은 **도메인별로 그대로 복사·재사용 가능**합니다:

```python
def _prefixed_findings(responses): ...        # 서브에이전트 응답의 findings에 "{agent}: " prefix 부착
def _flatten_risks(responses): ...
def _flatten_next_actions(responses): ...
def _dedupe_risks(risks): ...
def _dedupe_next_actions(actions): ...
def _dedupe_evidence(responses): ...
def _aggregate_artifacts(responses): ...      # {response.agent: response.artifacts}
def _aggregate_confidence(responses): ...
def _pick_handoff(responses): ...             # 우선순위 매니저 또는 마지막 handoff 선택
```

`_aggregate_responses`는 매니저별로 종합 메시지/컨텍스트 finding이 다를 수 있으니 도메인 특성에 맞게 조정해주세요. 예: 법무 매니저는 "법령·인허가 종합 진단", 재무 매니저는 "BEP·수익성 종합 진단" 같은 매니저 자체 finding 추가.

---

## 영역 분담 (재확인)

| 영역 | 작업 |
|---|---|
| 🟢 **총괄(완료)** | `schemas/orchestration.py` (스키마), `agents/orchestration_engine.py` (엔진 회로), 프런트 (P3) |
| 🔵 **도메인 개발자(이 티켓)** | 8개 매니저 파일에 `_run_auto_selected` + 헬퍼들 추가. 다른 도메인 영역 파일(서브에이전트, 도메인 도구, 라우팅 프로파일)은 변경 불필요 |

총괄은 도메인 매니저 파일을 직접 수정하지 않습니다. 이 티켓은 도메인 개발자 분담 영역에 명시적 작업 요청입니다.

---

## 검증 방법

각 매니저 작업 완료 후 아래 명령으로 단독 검증 가능합니다:

### 1. 백엔드 단위 호출 (예: market_validation 매니저)

```bash
curl -X POST http://localhost:8009/api/agents/orchestration/run \
  -H "Content-Type: application/json" \
  -d '{
    "message": "서울 마포구에서 카페 창업 시장 검증, 예산 50000000",
    "manager_id_overrides": ["<your_manager_id>"],
    "execute": true,
    "context": {
      "use_llm_input_analysis": false,
      "use_llm_manager_selection": false,
      "use_llm": false
    }
  }'
```

### 2. 응답 점검 항목

```python
assert len(response["steps"]) == 1                          # 매니저 단위 1개 step
assert "agent_id" not in response["steps"][0]               # 필드 제거
assert response["steps"][0]["execution_status"] == "completed"
assert response["steps"][0]["result"]["agent"] == "<매니저 한글명>"   # 단일 서브에이전트가 아닌 매니저 통합
assert response["steps"][0]["monitorCount"] >= 1
for monitor in response["steps"][0]["subagent_monitors"]:
    if monitor["implementation_status"] == "implemented":
        assert monitor["executed"] is True or monitor["finding_count"] > 0
```

### 3. 매니저 단위 테스트 (선택)

`backend/tests/test_<manager_id>.py`에 통합 모드 케이스 추가 권장.

---

## 마감/협조

- 우선순위: 자동 분석 흐름이 모든 도메인에서 동작하려면 9개 매니저 모두 필요. 단계적 머지 가능.
- 머지 전 총괄에게 PR 리뷰 요청 (공통 계약 영향 확인용).
- 막히는 부분이나 인터페이스 추가 합의 필요한 점 있으면 즉시 공유 부탁드립니다.

---

## 참고 자료

- `.agents/context/active-decisions.md` 2026-05-08 결정 (총괄 리팩토링 본문)
- `backend/app/agents/domain_managers/trade_area_location.py` (참조 구현)
- `backend/app/schemas/orchestration.py` (`OrchestrationRunStep`, `SubagentMonitor`)
- `backend/app/agents/orchestration_engine.py:_update_subagent_monitors` (모니터 매칭 로직)
- `backend/app/agents/registry.py:SUBAGENTS` (agent_id ↔ 한글명 매핑)
