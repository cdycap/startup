# API 계약 초안

## 목적
창업지원 AI 앱의 백엔드와 프론트엔드, 에이전트 실행 계층 사이의 기본 API 이름과 요청/응답 구조를 고정한다.

## 기본 규칙
- 모든 API는 `/api` prefix를 사용한다.
- JSON 요청/응답을 기본으로 한다.
- 리소스 경로는 복수형을 사용한다.
- 에러 응답은 공통 에러 형식을 따른다.
- 에이전트 실행 결과는 `docs/agent-contract.md`의 구조를 따른다.

## 공통 에러 응답

```json
{
  "error": {
    "code": "string",
    "message": "string",
    "details": {},
    "request_id": "uuid"
  }
}
```

## Health

### GET `/api/health`
서비스 상태를 확인한다.

응답:
```json
{
  "status": "ok",
  "app": "StartupAgent",
  "version": "0.1.0"
}
```

## Projects

### POST `/api/projects`
창업 프로젝트를 생성한다.

요청:
```json
{
  "name": "홍대 카페 창업",
  "business_type": "cafe",
  "region": "서울 마포구",
  "budget": 50000000,
  "stage": "idea"
}
```

응답:
```json
{
  "project_id": "project_001",
  "name": "홍대 카페 창업",
  "business_type": "cafe",
  "stage": "idea",
  "created_at": "2026-04-29T00:00:00Z"
}
```

### GET `/api/projects/{project_id}`
프로젝트 상세 정보를 조회한다.

### PATCH `/api/projects/{project_id}`
프로젝트 정보를 수정한다.

## Chat

### POST `/api/chat/sessions`
채팅 세션을 생성한다.

요청:
```json
{
  "project_id": "project_001"
}
```

응답:
```json
{
  "session_id": "session_001",
  "project_id": "project_001"
}
```

### POST `/api/chat/sessions/{session_id}/messages`
사용자 메시지를 보내고 오케스트레이터 응답을 받는다.

요청:
```json
{
  "message": "홍대 근처에 테이크아웃 카페를 창업하고 싶어",
  "attachments": []
}
```

응답:
```json
{
  "message_id": "msg_001",
  "reply": "먼저 예산과 후보 점포 여부를 확인하겠습니다.",
  "requested_fields": ["budget", "location_candidates"],
  "agent_trace_id": "trace_001"
}
```

## Agents

### GET `/api/agents/registry`
12개 도메인 매니저와 58개 서브에이전트 목록을 반환한다.

응답:
```json
{
  "domain_managers": [],
  "subagents": []
}
```

### POST `/api/agents/orchestrate`
사용자 입력을 바탕으로 필요한 도메인 매니저를 고르고, 구현된 도메인 매니저에게 서브에이전트 선택을 위임해 호출 계획을 만든다.

요청:
```json
{
  "project_id": "project_001",
  "message": "카페 창업을 준비 중입니다.",
  "context": {
    "use_llm_input_analysis": true,
    "use_llm_manager_selection": true
  }
}
```

응답:
```json
{
  "plan_id": "plan_001",
  "business_type": "cafe",
  "stage": "idea",
  "region": "서울 마포구",
  "active_playbooks": ["cafe"],
  "selected_managers": [
    "공통 운영 매니저",
    "사업아이템·시장검증 매니저",
    "상권·부동산·입지 매니저",
    "법무·인허가·컴플라이언스 매니저",
    "재무·세무·손익 매니저",
    "운영·SOP·IT 매니저",
    "검증·출처·품질관리 매니저"
  ],
  "selected_manager_ids": [
    "common_ops",
    "market_validation",
    "trade_area_location",
    "legal_compliance",
    "finance_tax",
    "operations_it",
    "quality_evidence"
  ],
  "manager_selection_source": "llm",
  "manager_selection_notes": [
    "카페 창업 검증에 필요한 매니저를 우선 선택했습니다."
  ],
  "rule_selected_manager_ids": [
    "common_ops",
    "market_validation",
    "trade_area_location",
    "legal_compliance",
    "finance_tax",
    "operations_it",
    "quality_evidence"
  ],
  "candidate_manager_ids": [
    "marketing_gtm"
  ],
  "excluded_manager_ids": [
    "growth_risk"
  ],
  "manager_scores": [
    {
      "manager_id": "market_validation",
      "manager_name": "사업아이템·시장검증 매니저",
      "status": "auto_selected",
      "score": 0.92,
      "score_parts": {
        "rule": 1.0,
        "profile": 0.85,
        "llm": 0.9,
        "risk": 0.0
      },
      "matched_signals": ["rule:selected", "business_type:cafe"],
      "risk_level": "medium",
      "default_priority": "P1"
    }
  ],
  "manager_routing": {
    "auto_selected_manager_ids": [
      "common_ops",
      "market_validation",
      "trade_area_location",
      "legal_compliance",
      "finance_tax",
      "operations_it",
      "quality_evidence"
    ],
    "candidate_manager_ids": ["marketing_gtm"],
    "excluded_manager_ids": ["growth_risk"],
    "thresholds": {
      "auto_select": 0.75,
      "candidate": 0.45
    },
    "weights": {
      "rule": 0.35,
      "profile": 0.30,
      "llm": 0.25,
      "risk": 0.10
    }
  },
  "manager_plans": [
    {
      "manager_id": "market_validation",
      "manager_name": "사업아이템·시장검증 매니저",
      "reason": "고객 문제, 수요, 검증 가설을 먼저 확인해야 합니다.",
      "implementation_status": "implemented",
      "selected_subagents": [
        {
          "manager_id": "market_validation",
          "agent_id": "market_validation_problem_discovery",
          "objective": "고객 문제와 창업 아이템의 검증 가설을 먼저 구조화",
          "reason": "검증 질문에서는 해결책보다 고객 문제, 빈도, 현재 대안 확인이 선행되어야 합니다.",
          "implementation_status": "implemented"
        }
      ]
    }
  ],
  "tasks": [
    {
      "manager_id": "market_validation",
      "agent_id": "market_validation_problem_discovery",
      "objective": "고객 문제와 창업 아이템의 검증 가설을 먼저 구조화"
    }
  ]
}
```

### POST `/api/agents/orchestration/run`
사용자 입력을 분석하고, 도메인 매니저 계획을 만든 뒤, 구현된 서브에이전트만 실제 실행한다. 미구현 또는 골격 상태의 서브에이전트는 실행하지 않고 `skipped`로 표시한다.

요청:
```json
{
  "project_id": "project_001",
  "message": "서울 마포구에서 테이크아웃 중심의 카페를 창업하려고 합니다. 먼저 어떤 검증을 해야 할까요?",
  "context": {
    "use_llm_input_analysis": true,
    "use_llm_manager_selection": true
  },
  "execute": true
}
```

응답:
```json
{
  "run_id": "run_001",
  "project_id": "project_001",
  "input_analysis": {
    "business_type": "cafe",
    "stage": "idea",
    "region": "서울 마포구",
    "budget": null,
    "operation_type": "takeout",
    "goal": "validation",
    "constraints": [],
    "source": "llm"
  },
  "plan": {
    "manager_selection_source": "llm",
    "manager_selection_notes": []
  },
  "steps": [
    {
      "order": 1,
      "manager_id": "market_validation",
      "agent_id": "market_validation_problem_discovery",
      "objective": "고객 문제와 창업 아이템의 검증 가설을 먼저 구조화",
      "implementation_status": "implemented",
      "execution_status": "completed",
      "result": {}
    },
    {
      "order": 2,
      "manager_id": "market_validation",
      "agent_id": "market_validation_customer_persona",
      "objective": "주요 고객군과 구매 상황을 구체화",
      "implementation_status": "stub",
      "execution_status": "skipped",
      "result": null
    }
  ],
  "logs": [],
  "final_summary": "실행 완료 1개, 미구현/건너뜀 3개, 실패 0개입니다."
}
```

오케스트레이션 라우팅 응답 필드:
```json
{
  "candidate_manager_ids": [
    "legal_compliance",
    "finance_tax"
  ],
  "excluded_manager_ids": [
    "growth_risk"
  ],
  "manager_scores": [
    {
      "manager_id": "legal_compliance",
      "manager_name": "법무·인허가·컴플라이언스 매니저",
      "status": "candidate",
      "score": 0.68,
      "score_parts": {
        "rule": 0.25,
        "profile": 0.13,
        "llm": 0.3,
        "risk": 0.8
      },
      "matched_signals": ["risk_keyword:인허가"],
      "risk_level": "high",
      "default_priority": "P0"
    }
  ],
  "manager_routing": {
    "thresholds": {
      "auto_select": 0.75,
      "candidate": 0.45
    },
    "auto_selected_manager_ids": [
      "common_ops",
      "market_validation",
      "trade_area_location",
      "quality_evidence"
    ],
    "candidate_manager_ids": [
      "legal_compliance",
      "finance_tax"
    ],
    "excluded_manager_ids": [
      "growth_risk"
    ]
  }
}
```

이 구조는 LLM 단독 선택을 대체하기 위한 후보 구조다. 기존 호환 필드인 `selected_manager_ids`, `manager_selection_source`, `manager_selection_notes`, `rule_selected_manager_ids`도 계속 유지한다.

### POST `/api/agents/run`
특정 에이전트 작업을 실행한다.

요청:
```json
{
  "project_id": "project_001",
  "manager_id": "trade_area_location",
  "agent_id": "trade_area_location_trade_area_analysis",
  "inputs": {}
}
```

응답은 `docs/agent-contract.md`의 공통 응답 형식을 따른다.

## Playbooks

### GET `/api/playbooks`
사용 가능한 업종별 플레이북 목록을 반환한다.

응답:
```json
{
  "playbooks": [
    {"id": "cafe", "name": "카페·음식점"},
    {"id": "ecommerce", "name": "온라인 쇼핑몰"},
    {"id": "saas", "name": "SaaS·앱 창업"}
  ]
}
```

### GET `/api/playbooks/{business_type}`
특정 업종 플레이북을 조회한다.

## Reports

### POST `/api/reports`
프로젝트와 에이전트 결과를 바탕으로 리포트를 생성한다.

요청:
```json
{
  "project_id": "project_001",
  "report_type": "startup_diagnosis"
}
```

응답:
```json
{
  "report_id": "report_001",
  "status": "created",
  "download_url": "/api/reports/report_001"
}
```

### GET `/api/reports/{report_id}`
생성된 리포트를 조회하거나 다운로드한다.

## Tools

### GET `/api/tools/business-codes`
업종코드 후보를 조회한다.

쿼리:
```text
q=카페
```

### GET `/api/tools/grants`
지원사업·정책자금 후보를 조회한다.

쿼리:
```text
business_type=cafe&region=서울&stage=pre_open
```

### GET `/api/tools/permits`
업종별 인허가 후보를 조회한다.

쿼리:
```text
business_type=cafe&region=서울
```

### POST `/api/tools/financial/bep`
손익분기점을 계산한다.

요청:
```json
{
  "monthly_fixed_cost": 8000000,
  "average_order_value": 5000,
  "variable_cost_rate": 0.35
}
```

응답:
```json
{
  "monthly_bep_sales": 12307692,
  "daily_bep_sales": 410256,
  "assumptions": {}
}
```

### POST `/api/tools/financial/runway`
현금흐름과 런웨이를 계산한다.

요청:
```json
{
  "initial_cash": 50000000,
  "monthly_net_burn": 7000000
}
```

응답:
```json
{
  "runway_months": 7.1,
  "risk_level": "medium"
}
```

## 추후 확장 후보
- `/api/documents`
- `/api/tasks`
- `/api/notifications`
- `/api/evidence`
- `/api/admin/agent-runs`
