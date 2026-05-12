# 담당 도메인 작업일지

## 목적
이 문서는 현재 담당 5개 도메인 작업 내역을 팀원에게 공유하기 위해 누적 기록한다.
공식 설계와 계약은 `docs/` 문서를 따르고, 담당 범위는 `.agents/context/assigned-scope.md`를 따른다.

## 2026-05-08: LLM 기반 Dycho 수동 오케스트레이터 테스트 스크립트 추가

### 작업 요약
`scripts/test_dycho.py`를 추가해 사용자 자연어 질문만으로 LLM이 context를 분석하고, 완료 도메인 매니저를 선택하며, 매니저가 서브에이전트를 선택·실행한 뒤 서브에이전트 JSON 결과를 최종 자연어 답변으로 합성하는 수동 테스트 흐름을 만들었다.
대상 도메인은 현재 완료된 `people_labor`, `marketing_gtm`, `operations_it`로 제한했다.
이후 `fast` 모델의 context 누락과 최종 합성 400 오류를 줄이기 위해 사용자 메시지 기반 generic context 보강, 최종 합성 모델 분리(`--final-model`), compact/tiny 합성 payload, 서브에이전트 응답 기반 generic fallback 답변을 추가했다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `scripts/test_dycho.py` | 자연어 질문 → LLM context 분석 → LLM 매니저 선택 → 매니저/서브에이전트 실행 → LLM 최종 답변 합성을 수행하는 수동 오케스트레이터 실험 스크립트. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 selector, registry, runner, orchestration, config 파일은 수정하지 않았다. | 이번 작업은 별도 수동 테스트 스크립트 추가로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check scripts/test_dycho.py
# All checks passed

.venv/bin/python scripts/test_dycho.py --model fast --no-agent-llm "북아현동에서 빵집을 하고 싶어. 제빵사 1명을 구해야 하는데 어떻게 할까?"
# people_labor 선택, 최종 자연어 답변 합성 성공
```

### 참고
기본 모델 `gemma4:26b`로 실제 실행 시 여러 번 LLM을 호출해 응답이 길어질 수 있다.
빠른 수동 테스트는 `--model fast` 옵션 사용을 권장한다.

## 2026-05-07: 완료 도메인 manual JSON flow runner 통합

### 작업 요약
완료된 3개 도메인(`people_labor`, `marketing_gtm`, `operations_it`)을 JSON 입력으로 수동 통합 테스트할 수 있는 공통 manual runner를 추가했다.
이후 입력 형식을 `docs/operations/json-contracts/03-orchestrator-to-manager.jsonc` 기준으로 맞추고, 선택된 서브에이전트 실행 전 `docs/operations/json-contracts/05-manager-to-subagent.jsonc`에 해당하는 `AgentRunRequest`를 생성하도록 보강했다.
사용자는 `--request-json`, `--request-file`, 샘플 입력, context override, LLM 라우팅 여부, 서브에이전트 LLM 여부, raw JSON 출력 여부를 CLI 옵션으로 선택할 수 있다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `scripts/manual_completed_domain_flow.py` | 완료 도메인 공통 manual runner. 03 오케스트레이터→매니저 JSON 입력을 받아 도메인 매니저가 서브에이전트를 선별하고, 05 매니저→서브에이전트 실행 JSON을 만들어 실행한 뒤 요약 또는 raw JSON을 출력한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `scripts/manual_people_labor_flow.py` | deprecated wrapper로 전환하고 `manual_completed_domain_flow.py --domain people_labor`로 위임하게 했다. | 기존 실행 경로는 유지하되 새 공통 runner 사용을 유도하기 위해서다. |
| `scripts/manual_marketing_gtm_flow.py` | deprecated wrapper로 전환하고 `manual_completed_domain_flow.py --domain marketing_gtm`로 위임하게 했다. | 기존 실행 경로는 유지하되 새 공통 runner 사용을 유도하기 위해서다. |

### 참고
중간 작업 중 생성된 `scripts/manual_people_labor_flow.py.del`, `scripts/manual_marketing_gtm_flow.py.del` 파일은 삭제 승인이 거절되어 그대로 두었다.

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 selector, registry, runner, orchestration, config 파일은 수정하지 않았다. | 이번 작업은 수동 테스트 스크립트 정리로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check scripts/manual_completed_domain_flow.py scripts/manual_people_labor_flow.py scripts/manual_marketing_gtm_flow.py
# All checks passed

.venv/bin/python scripts/manual_completed_domain_flow.py --domain operations_it --sample operations_cafe "카페 오픈 전에 SOP, 재고, POS와 CS까지 정리하고 싶어"
# operations_it_sop_process, operations_it_inventory_supplier, operations_it_pos_kiosk_cs 선택 및 실행 완료

.venv/bin/python scripts/manual_marketing_gtm_flow.py --sample cafe_marketing "브랜드, 콘텐츠, 광고, 재방문 CRM까지 잡아줘"
# deprecated 안내 출력 후 marketing_gtm 공통 runner로 위임, 5개 서브에이전트 선택 및 실행 완료

.venv/bin/python scripts/manual_completed_domain_flow.py --request-json '{"project_id":"manual_project","message":"카페 오픈 전에 SOP와 POS를 정리하고 싶어","manager_id":"operations_it","context":{"business_type":"베이커리 카페","stage":"pre_open","operation_type":"매장형","tools":["POS"],"cs_channel":"카카오 채널","input_analysis":{"business_type":"베이커리 카페","stage":"pre_open","operation_type":"offline_store"}}}'
# 03 형식 request JSON 입력으로 operations_it_sop_process, operations_it_pos_kiosk_cs 선택 및 실행 완료
```

## 2026-05-07: Operations IT POS Kiosk CS playbook/tools/LLM 구조 분리

### 작업 요약
`operations_it_pos_kiosk_cs`를 초기 MVP 응답 조립 수준에서 업종별 playbook, deterministic tool, 선택적 LLM 보조 메모 구조로 고도화했다.
외식·카페, 온라인 커머스, 교육·클래스, 공간·예약, 로컬 서비스 POS·주문·예약·CS profile을 기반으로 도구 조합, 주문·결제·예약 흐름, 연동 체크리스트, CS·리뷰·환불 기준, 데이터·권한·개인정보 점검, SOP 반영 메모를 생성한다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/operations_it/playbooks/pos_kiosk_cs_profiles.json` | 업종별 POS·키오스크·예약·주문·CS profile, 권장 도구, 주문 흐름, 연동 점검 항목, CS playbook, 리뷰 후속 기준, 데이터 접근 항목을 담는 JSON playbook. |
| `backend/app/tools/operations_it/pos_kiosk_cs_tool.py` | POS·CS playbook 로딩/분류, 도구 조합, 주문·결제·예약 흐름, 연동 체크리스트, CS·리뷰 흐름, 환불·상위 대응 기준, 데이터·권한 점검, SOP handoff 생성을 담당한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/operations_it/pos_kiosk_cs.py` | `AGENT_MANIFEST`, playbook/tool 호출, `use_llm` 입력, `AI POS·CS 보조 메모`, 연동/환불/개인정보/SOP handoff finding을 추가했다. | 서브에이전트가 playbook/tools/LLM 원칙을 따르면서 도구 선택과 고객 접점 운영 흐름을 상세하게 반환하게 하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 외식·카페 POS·CS playbook 적용 테스트와 `use_llm=True` AI 보조 메모 테스트를 추가했다. | playbook 분류와 LLM 분기가 유지되는지 회귀 테스트로 고정하기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 selector, registry, runner, orchestration, config 파일은 수정하지 않았다. | 이번 작업은 담당 도메인 POS·키오스크·IT도구·CS 서브에이전트 구조 정리로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/subagents/operations_it/pos_kiosk_cs.py backend/app/tools/operations_it backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py backend/tests/test_llm_client.py
# 97 passed
```

## 2026-05-07: Operations IT Inventory Supplier playbook/tools/LLM 구조 분리

### 작업 요약
`operations_it_inventory_supplier`를 초기 MVP 응답 조립 수준에서 업종별 playbook, deterministic tool, 선택적 LLM 보조 메모 구조로 고도화했다.
외식·카페, 온라인 커머스, 교육·클래스, 공간·예약, 로컬 서비스 재고 profile을 기반으로 관리 품목, 발주 주기, 안전재고, 공급처 비교, 폐기·손실 관리, 재고 기록 방식을 생성한다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/operations_it/playbooks/inventory_supplier_profiles.json` | 업종별 발주·재고 profile, 핵심 품목, 발주 주기 힌트, 공급처 비교 기준, 손실 관리 기준, 기록 도구를 담는 JSON playbook. |
| `backend/app/tools/operations_it/inventory_supplier_tool.py` | inventory playbook 로딩/분류, 재고 기준, 공급처 비교, 폐기·손실 관리, 기록 방식, 누락 질문 생성을 담당한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/operations_it/inventory_supplier.py` | `AGENT_MANIFEST`, playbook/tool 호출, `use_llm` 입력, `AI 발주·재고 보조 메모`, 재고 기록 방식/누락 질문 finding을 추가했다. | 서브에이전트가 playbook/tools/LLM 원칙을 따르면서 발주·재고 기준과 POS·IT handoff를 더 구체적으로 반환하게 하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 외식·카페 inventory playbook 적용 테스트와 `use_llm=True` AI 보조 메모 테스트를 추가했다. | playbook 분류와 LLM 분기가 유지되는지 회귀 테스트로 고정하기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 selector, registry, runner, orchestration, config 파일은 수정하지 않았다. | 이번 작업은 담당 도메인 발주·재고 서브에이전트 구조 정리로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/subagents/operations_it/inventory_supplier.py backend/app/tools/operations_it backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py backend/tests/test_llm_client.py
# 95 passed
```

## 2026-05-07: Operations IT SOP Process playbook/tools/LLM 구조 분리

### 작업 요약
`operations_it_sop_process`를 초기 MVP 응답 조립 수준에서 업종별 playbook, deterministic tool, 선택적 LLM 보조 메모 구조로 고도화했다.
외식·카페, 온라인 커머스, 교육·클래스, 공간·예약, 로컬 서비스 운영 profile을 기반으로 오픈·마감 업무, 품질 기준, 예외 처리, 담당자 매트릭스, 추가 확인 질문을 생성한다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/operations_it/playbooks/sop_process_profiles.json` | 업종별 SOP profile, 기본 오픈·마감 업무, 품질 기준, handoff 포커스, 운영 리스크를 담는 JSON playbook. |
| `backend/app/tools/operations_it/__init__.py` | 운영·SOP·IT 도구 패키지 진입점. |
| `backend/app/tools/operations_it/sop_process_tool.py` | SOP playbook 로딩/분류, 운영 흐름, 품질 체크, 예외 처리, 담당자 매트릭스, 누락 질문 생성을 담당한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/operations_it/sop_process.py` | `AGENT_MANIFEST`, playbook/tool 호출, `use_llm` 입력, `AI 운영 SOP 보조 메모`, 예외 처리/담당자/누락 질문 finding을 추가했다. | 서브에이전트가 playbook/tools/LLM 원칙을 따르면서 실제 운영 SOP 초안을 더 구체적으로 반환하게 하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 외식·카페 playbook 적용 테스트와 `use_llm=True` AI 보조 메모 테스트를 추가했다. | playbook 분류와 LLM 분기가 유지되는지 회귀 테스트로 고정하기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 selector, registry, runner, orchestration, config 파일은 수정하지 않았다. | 이번 작업은 담당 도메인 SOP 서브에이전트 구조 정리로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/subagents/operations_it/sop_process.py backend/app/tools/operations_it backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py backend/tests/test_llm_client.py
# 93 passed
```

## 2026-05-07: Operations IT 도메인 매니저 routing/LLM 계획 고도화

### 작업 요약
`operations_it` 도메인 매니저에 메시지·입력 기반 서브에이전트 계획 기능을 추가했다.
규칙 기반 라우팅, routing profile 기반 LLM 라우팅, LLM 실패 시 rules fallback을 지원하며, 입력 필드는 각 서브에이전트의 운영 영역에 맞춰 별도로 점수화한다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/domain_managers/operations_it.py` | `plan_subagents_from_message()`, rules/LLM/fallback 라우팅, workflow 순서, 서브에이전트별 meaningful input field 매핑을 추가했다. | 운영·SOP·IT 매니저도 routing profile을 읽고 필요한 서브에이전트를 선택할 수 있게 하기 위해서다. |
| `backend/app/agents/subagent_routing_profiles/operations_it.py` | SOP, 발주·재고·공급처, POS·키오스크·IT도구·CS profile의 description/objective/keywords/operation_types를 보강했다. | 규칙 기반 키워드 매칭과 LLM 라우팅 판단에 충분한 설명 신호를 제공하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 운영·SOP·IT 매니저의 rules 라우팅, 입력 필드 라우팅, LLM 라우팅, LLM 실패 fallback, 무관 질문 빈 plan 테스트를 추가했다. | 매니저 라우팅 동작을 회귀 테스트로 고정하기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 selector, registry, runner, orchestration, config 파일은 수정하지 않았다. | 이번 작업은 담당 도메인 매니저와 해당 도메인 routing profile 고도화로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/domain_managers/operations_it.py backend/app/agents/subagent_routing_profiles/operations_it.py backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py backend/tests/test_llm_client.py
# 91 passed
```

## 2026-05-07: Marketing GTM 매니저 routing/profile 정합성 점검

### 작업 요약
마케팅·브랜드·GTM 매니저의 서브에이전트 실행 순서, 규칙 기반 입력 필드 점수화, routing profile description/keywords/operation_types를 최근 playbook/tools/LLM 구조와 맞췄다.
공통 selector나 routing type은 수정하지 않고, 담당 도메인 매니저와 마케팅 GTM 라우팅 프로필만 조정했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/domain_managers/marketing_gtm.py` | 내부 workflow 순서를 `strategy → brand_identity → performance_marketing → content_seo → growth_crm`으로 routing profile 순서와 맞췄다. 입력 필드 점수화도 각 서브에이전트의 input_schema별 필드에만 반응하도록 분리했다. | 매니저 계획 결과와 routing profile 순서가 어긋나지 않게 하고, 새로 추가한 LLM/playbook 입력 필드가 정확한 서브에이전트로 라우팅되게 하기 위해서다. |
| `backend/app/agents/subagent_routing_profiles/marketing_gtm.py` | 5개 서브에이전트의 description/objective/keywords를 manifest와 맞추고, `content_seo`의 operation_types에 `offline_store`, `takeout`을 추가했다. | 각 서브에이전트가 고도화된 기능을 라우팅 단계에서 LLM과 규칙 모두가 읽을 수 있게 하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 마케팅 GTM 라우팅 기대 순서를 최신 workflow에 맞추고, 신규 input_schema 필드 기반 라우팅 회귀 테스트를 추가했다. | 입력 필드만 들어온 경우에도 performance/growth 서브에이전트가 정확히 선택되는지 고정하기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 selector, registry, runner, orchestration, config 파일은 수정하지 않았다. | 이번 작업은 담당 도메인 routing/profile 정합성 점검으로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/domain_managers/marketing_gtm.py backend/app/agents/subagent_routing_profiles/marketing_gtm.py backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py backend/tests/test_llm_client.py
# 86 passed
```

## 2026-05-07: Marketing GTM Growth CRM playbook/tools/LLM 구조 분리

### 작업 요약
`marketing_gtm_growth_crm` 내부에 직접 들어 있던 CRM profile, 키워드 분류, 퍼널 진단, 재방문·리뷰 루프, 메시지 흐름, 개인정보/PIPA handoff 문구 생성을 playbook과 도구 계층으로 분리했다.
또한 `use_llm=True`일 때 첫 CRM 시나리오, 메시지 첫 문장, 세그먼트 분리 기준, 성공 지표, 발송 전 동의/개인정보 확인 항목을 정리하는 LLM 보조 메모를 추가했다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/marketing_gtm/playbooks/growth_crm_profiles.json` | 로컬, 커머스, SaaS, 교육, 전문 서비스 CRM profile과 키워드, 퍼널, 리텐션 루프, 메시지 채널, 쿠폰 전략, 핵심 지표를 담는 JSON playbook. |
| `backend/app/tools/marketing_gtm/growth_crm_tool.py` | CRM profile 로딩/분류, 퍼널 진단, 리텐션·리뷰 루프, 메시지 흐름, 개인정보/PIPA handoff 문구 생성을 담당한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/growth_crm.py` | 내부 `CRM_PROFILES`, `PROFILE_KEYWORDS`, 퍼널/메시지/privacy helper를 제거하고 `growth_crm_tool.py` 호출로 대체했다. `use_llm` 입력과 `AI Growth·CRM 보조 메모` finding을 추가했다. | CRM 기준 데이터와 반복 문구 생성 로직을 playbook/tools로 분리하고, 세그먼트별 실행 메모를 LLM으로 고도화하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | `use_llm=True`일 때 AI 보조 메모가 추가되는 테스트를 추가했다. | LLM 분기가 유지되는지 테스트로 고정하기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 orchestration, registry, runner, config 파일은 수정하지 않았다. | 이번 작업은 담당 도메인 growth/CRM 서브에이전트 구조 정리로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/subagents/marketing_gtm/growth_crm.py backend/app/tools/marketing_gtm backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py backend/tests/test_llm_client.py
# 85 passed
```

## 2026-05-07: Marketing GTM Content SEO playbook/tools/LLM 구조 분리

### 작업 요약
`marketing_gtm_content_seo`가 사용하던 전역 `app.playbooks.loader.load_playbook` 의존을 제거하고, 마케팅·브랜드·GTM 전용 JSON playbook과 도구 계층으로 전환했다.
콘텐츠 profile, 업종 alias, 플레이북 반영 메모, 검색 의도, 콘텐츠 축, 캘린더, 랜딩 메시지 조립 로직을 `backend/app/tools/marketing_gtm/`로 분리하고, `use_llm=True`일 때 콘텐츠 제목·키워드 묶음·랜딩 첫 문장·CRM 전환 신호를 정리하는 LLM 보조 메모를 추가했다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/marketing_gtm/playbooks/content_seo_profiles.json` | SaaS, 카페, 로컬, 커머스, 교육, 뷰티 콘텐츠 profile과 업종 alias, 플레이북 메모를 담는 JSON playbook. |
| `backend/app/tools/marketing_gtm/content_seo_tool.py` | 콘텐츠 profile 로딩/선택, 검색 의도, 콘텐츠 축, 4주 캘린더, 랜딩 메시지, 플레이북 메모 포맷을 담당한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/content_seo.py` | `from app.playbooks.loader import load_playbook` 의존과 내부 profile/helper 로직을 제거하고 `content_seo_tool.py` 호출로 대체했다. `use_llm` 입력과 `AI 콘텐츠·SEO 보조 메모` finding을 추가했다. | 담당 도메인 전용 playbook/tools 구조로 일원화하고, 콘텐츠 실행 문장과 CRM 연결 신호를 LLM으로 고도화하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | `use_llm=True`일 때 AI 보조 메모가 추가되는 테스트를 추가했다. | LLM 분기가 유지되는지 테스트로 고정하기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 orchestration, registry, runner, config 파일은 수정하지 않았다. | 이번 작업은 담당 도메인 content/SEO 서브에이전트 구조 정리로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/subagents/marketing_gtm/content_seo.py backend/app/tools/marketing_gtm backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py backend/tests/test_llm_client.py
# 84 passed
```

## 2026-05-07: Marketing GTM Performance Marketing playbook/tools/LLM 구조 분리

### 작업 요약
`marketing_gtm_performance_marketing` 내부에 직접 들어 있던 광고 채널 profile, 키워드 분류, 예산·CAC 계산, 전환 이벤트, 랜딩 점검, 실험 설계 로직을 playbook과 도구 계층으로 분리했다.
또한 `use_llm=True`일 때 캠페인 가설, 소재 메시지, 랜딩 첫 화면 문장, 기록 이벤트, 중단/수정 기준을 정리하는 LLM 보조 메모를 추가했다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/marketing_gtm/playbooks/performance_marketing_profiles.json` | 검색, SNS, 로컬, B2B 광고 채널 profile과 키워드, 분류 우선순위, 전환 이벤트, 랜딩 기준, 실험 기준을 담는 JSON playbook. |
| `backend/app/tools/marketing_gtm/performance_marketing_tool.py` | 채널 profile 로딩/분류, 예산·CAC 계산, 전환 이벤트, 랜딩 점검, 실험 계획, 금액·비율 parsing을 담당한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/performance_marketing.py` | 내부 `CHANNEL_PROFILES`, `CHANNEL_KEYWORDS`, 계산/helper 로직을 제거하고 `performance_marketing_tool.py` 호출로 대체했다. `use_llm` 입력과 `AI 퍼포먼스 마케팅 보조 메모` finding을 추가했다. | 광고 채널 기준과 계산 로직을 playbook/tools로 분리하고, 실행자가 바로 쓸 수 있는 캠페인 보조 메모를 LLM으로 생성하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | `use_llm=True`일 때 AI 보조 메모가 추가되는 테스트를 추가했다. | LLM 분기가 유지되는지 테스트로 고정하기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 orchestration, registry, runner, config 파일은 수정하지 않았다. | 이번 작업은 담당 도메인 performance marketing 서브에이전트 구조 정리로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/subagents/marketing_gtm/performance_marketing.py backend/app/tools/marketing_gtm backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py backend/tests/test_llm_client.py
# 83 passed
```

## 2026-05-07: Marketing GTM Brand Identity playbook/tools 구조 분리

### 작업 요약
`marketing_gtm_brand_identity` 내부에 직접 들어 있던 브랜드 profile, 키워드 분류, 기본 네이밍 후보, 포지셔닝/원라이너/메시지 계층 조립, 상표/IP handoff 문구 생성을 playbook과 도구 계층으로 분리했다.
서브에이전트는 입력 context 구성, LLM JSON 생성, `AgentRunResponse` 조립을 담당하고, 반복 가능한 브랜드 기준/문구 생성 로직은 `backend/app/tools/marketing_gtm/`가 담당한다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/marketing_gtm/playbooks/brand_identity_profiles.json` | B2B, 로컬, 커머스, B2C, 전문 서비스 브랜드 profile과 키워드, 톤, 메시지 각도, 증거 기준, 기본 네이밍 템플릿을 담는 JSON playbook. |
| `backend/app/tools/marketing_gtm/brand_identity_tool.py` | 브랜드 profile 로딩/분류, 기본 브랜드명 후보 생성, 포지셔닝/원라이너/톤/메시지 계층/IP handoff 문구 생성을 담당한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/brand_identity.py` | 내부 `BRAND_PROFILES`, `PROFILE_KEYWORDS`, 기본 네이밍/문구 helper를 제거하고 `brand_identity_tool.py` 호출로 대체했다. LLM JSON 생성과 응답 조립은 유지했다. | 브랜드 기준 데이터와 반복 문구 생성 로직을 코드에서 분리해 playbook/tools 원칙에 맞추기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 orchestration, registry, runner, config 파일은 수정하지 않았다. | 이번 작업은 담당 도메인 brand identity 서브에이전트 구조 정리로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/subagents/marketing_gtm/brand_identity.py backend/app/tools/marketing_gtm backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py backend/tests/test_llm_client.py
# 82 passed
```

## 2026-05-07: Marketing GTM Strategy playbook/tools 구조 분리

### 작업 요약
`marketing_gtm_strategy` 내부에 직접 들어 있던 GTM 유형 profile, 키워드 분류, ICP/offer/channel/experiment 조립 로직을 playbook과 도구 계층으로 분리했다.
서브에이전트는 입력 context 구성, LLM 보조 메모, `AgentRunResponse` 조립을 담당하고, 반복 가능한 GTM 분류/계산 로직은 `backend/app/tools/marketing_gtm/`가 담당한다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/marketing_gtm/playbooks/gtm_strategy_profiles.json` | B2B SaaS, 로컬 오프라인, 커머스·D2C, B2C 앱, 전문 서비스 GTM profile과 키워드, 채널, 출시 순서, 실험 후보를 담는 JSON playbook. |
| `backend/app/tools/marketing_gtm/__init__.py` | 마케팅·브랜드·GTM 도구 패키지 진입점. |
| `backend/app/tools/marketing_gtm/gtm_strategy_tool.py` | GTM strategy playbook 로딩, 유형 분류, profile 객체 생성, ICP/offer/channel/experiment plan 조립을 담당한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/strategy.py` | 내부 `GTM_PROFILES`, `MODEL_KEYWORDS`, 분류/helper 로직을 제거하고 `gtm_strategy_tool.py` 호출로 대체했다. LLM 보조 메모와 응답 조립은 유지했다. | profile 데이터와 반복 판단 로직을 코드에서 분리해 playbook/tools 원칙에 맞추기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 orchestration, registry, runner, config 파일은 수정하지 않았다. | 이번 작업은 담당 도메인 strategy 서브에이전트 구조 정리로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/subagents/marketing_gtm/strategy.py backend/app/tools/marketing_gtm backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py backend/tests/test_llm_client.py
# 82 passed
```

## 2026-05-07: 로컬 LLM 보조 모델 설정 추가

### 작업 요약
기본 로컬 LLM `gemma4:26b`는 유지하면서, 경량/빠른 작업용 모델 `gemma4_2b:latest`를 함께 사용할 수 있도록 LLM 설정과 클라이언트 모델 선택 기능을 추가했다.
기본 호출은 기존처럼 `LLM_MODEL`을 사용하고, 필요한 호출에서 `llm_client.complete(..., model="fast")` 또는 허용된 실제 모델명을 넘기면 다른 모델을 선택할 수 있다.

### 수정한 공통 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/core/config.py` | `LLM_FAST_MODEL`, `LLM_AVAILABLE_MODELS` 환경변수와 `allowed_llm_models` property를 추가했다. | 기본 모델 외에 허용된 로컬 모델 목록을 설정에서 관리하기 위해서다. |
| `backend/app/services/llm_client.py` | `LLMClient.complete()`에 선택 인자 `model`을 추가하고 `default/primary/fast/small/light` alias를 해석하도록 했다. 허용 목록 밖 모델은 `LLMClientError`로 거부한다. | 호출별로 `gemma4:26b`와 `gemma4_2b:latest`를 선택할 수 있게 하기 위해서다. |
| `.env.example` | `LLM_FAST_MODEL=gemma4_2b:latest`, `LLM_AVAILABLE_MODELS=gemma4:26b,gemma4_2b:latest` 샘플을 추가했다. | 팀원이 동일한 모델 선택 환경변수를 알 수 있게 하기 위해서다. |
| `.env` | 로컬 설정에 `LLM_FAST_MODEL`, `LLM_AVAILABLE_MODELS`를 추가했다. | 현재 로컬 실행에서 `gemma4_2b:latest`를 사용할 수 있게 하기 위해서다. |
| `docs/env-guide.md` | `LLM_FAST_MODEL`, `LLM_AVAILABLE_MODELS` 설명을 추가했다. | 환경변수 계약 문서와 구현을 맞추기 위해서다. |
| `backend/tests/test_llm_client.py` | `model="fast"` alias가 `gemma4_2b:latest`로 전송되는지, 허용되지 않은 모델을 거부하는지 테스트를 추가했다. | 모델 선택 기능의 회귀를 막기 위해서다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/core/config.py backend/app/services/llm_client.py backend/tests/test_llm_client.py
# All checks passed

.venv/bin/pytest backend/tests/test_llm_client.py backend/tests/test_assigned_domain_managers.py
# 82 passed
```

## 2026-05-07: 조직설계·JD 서브에이전트 LLM 보조 메모 추가

### 작업 요약
`people_labor_org_jd`에 `use_llm` 입력이 켜졌을 때만 동작하는 LLM 기반 조직설계·JD 보조 메모를 추가했다.
기존 playbook/규칙 기반 창업 유형 분류, 업무 덩어리, 최소/권장/확장 인력 구성, JD 초안은 그대로 유지하고, LLM은 대표 위임 우선순위와 JD 실행 포인트를 자연어로 보강한다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/people_labor/org_jd.py` | `use_llm` 입력 스키마와 `_build_ai_org_jd_note()`를 추가하고, LLM 결과를 `AI 조직설계·JD 보조 메모` finding으로 삽입했다. | 대표가 직접 맡을 일, 먼저 위임할 일, 매뉴얼화 후 넘길 일, JD 성과 기준을 사용자 상황에 맞게 더 구체화하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | `use_llm=True`일 때 AI 보조 메모가 추가되는 테스트를 추가했다. | LLM 분기가 유지되는지 테스트로 고정하기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 orchestration, registry, runner 파일은 수정하지 않았다. | 이번 작업은 담당 서브에이전트 내부 기능 추가로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/subagents/people_labor/org_jd.py backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py
# 80 passed
```

## 2026-05-07: 채용전략·소싱 서브에이전트 LLM 보조 메모 추가

### 작업 요약
`people_labor_recruiting_sourcing`에 `use_llm` 입력이 켜졌을 때만 동작하는 LLM 기반 채용 실행 보조 메모를 추가했다.
기존 playbook/규칙 기반 채용 유형 분류, 채널 우선순위, 공고 초안, 평가 기준은 그대로 유지하고, LLM은 그 결과를 바탕으로 실제 공고·면접 실행에 필요한 자연어 보강만 담당한다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/people_labor/recruiting_sourcing.py` | `use_llm` 입력 스키마와 `_build_ai_recruiting_note()`를 추가하고, LLM 결과를 `AI 채용 실행 보조 메모` finding으로 삽입했다. | 채용 공고 메시지, 채널별 강조점, 면접 질문, 좋은/위험 후보 신호를 사용자 상황에 맞게 더 자연스럽게 제시하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | `use_llm=True`일 때 AI 보조 메모가 추가되는 테스트를 추가했다. | LLM 분기가 유지되는지 테스트로 고정하기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 orchestration, registry, runner 파일은 수정하지 않았다. | 이번 작업은 담당 서브에이전트 내부 기능 추가로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/agents/subagents/people_labor/recruiting_sourcing.py backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py
# 79 passed
```

## 2026-05-07: 인력·조직·노무 서브에이전트 도구 계층 분리

### 작업 요약
`people_labor` 서브에이전트 안에 있던 창업 유형 분류, 근로계약·임금·4대보험 규칙 검토, 근로자성 신호 계산, 공식 출처 발췌 로직을 `backend/app/tools/people_labor/`로 분리했다.
서브에이전트는 응답 조립과 에이전트 계약 유지에 집중하고, 반복 가능한 계산·조회·참조 데이터 처리는 도구 계층이 담당하도록 정리했다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/tools/people_labor/__init__.py` | 인력·조직·노무 도구 패키지 진입점. |
| `backend/app/tools/people_labor/playbook_loader.py` | 8개 창업 유형 playbook 로딩과 키워드 기반 창업 유형 선택을 담당한다. |
| `backend/app/tools/people_labor/labor_contract_tool.py` | 근로계약 필수항목, 최저임금·주휴수당·휴게시간·4대보험 검토와 공식 출처 evidence 생성을 담당한다. |
| `backend/app/tools/people_labor/worker_status_tool.py` | 근로자성/독립사업자성 신호 계산, 리스크 점수화, 공식 출처 evidence 생성을 담당한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/people_labor/org_jd.py` | playbook 로딩·창업 유형 분류 함수를 제거하고 `playbook_loader.select_startup_playbook()`을 사용하도록 변경했다. | 창업 유형 분류와 참조 데이터 로딩은 도구 계층에서 재사용하기 위해서다. |
| `backend/app/agents/subagents/people_labor/recruiting_sourcing.py` | playbook 로딩·창업 유형 분류 함수를 제거하고 `playbook_loader.select_startup_playbook()`을 사용하도록 변경했다. | `org_jd`와 같은 분류 기준을 공유하고 중복 로직을 줄이기 위해서다. |
| `backend/app/agents/subagents/people_labor/contract_insurance.py` | 근로계약·임금·근무시간·4대보험 검토 및 evidence 생성 로직을 `labor_contract_tool.py` 호출로 대체했다. | 에이전트 내부 하드코딩을 줄이고 계산/조회 성격의 로직을 도구 계층으로 분리하기 위해서다. |
| `backend/app/agents/subagents/people_labor/hr_compliance_classification.py` | 근로자성 신호 계산, 리스크 점수화, 공식 출처 발췌, evidence 생성 로직을 `worker_status_tool.py` 호출로 대체했다. | 근로자성 판단 규칙을 다른 서브에이전트나 도메인 흐름에서도 재사용 가능하게 하기 위해서다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| 없음 | 공통 orchestration, registry, runner 파일은 수정하지 않았다. | 이번 작업은 담당 도메인 전용 도구 추가와 people_labor 서브에이전트 내부 리팩터링으로 제한했다. |

### 검증 결과
```text
.venv/bin/ruff check backend/app/tools/people_labor backend/app/agents/subagents/people_labor/org_jd.py backend/app/agents/subagents/people_labor/recruiting_sourcing.py backend/app/agents/subagents/people_labor/contract_insurance.py backend/app/agents/subagents/people_labor/hr_compliance_classification.py backend/tests/test_assigned_domain_managers.py
# All checks passed

.venv/bin/pytest backend/tests/test_assigned_domain_managers.py
# 78 passed
```

## 2026-04-30: 담당 5개 도메인 매니저 실행 골격 추가

### 작업 요약
담당 5개 도메인 매니저의 실행 골격을 추가했다.
아직 세부 서브에이전트 로직을 구현한 단계는 아니며, `/api/agents/run`으로 호출 가능한 기본 stub 응답 구조를 만든 상태다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/domain_managers/people_labor.py` | 인력·조직·노무 매니저 골격. `people_labor_*` 서브에이전트 4개를 지원하며, 조직설계, 채용, 근로계약, 근로자성 관련 추가 입력 요청 응답을 반환한다. |
| `backend/app/agents/domain_managers/marketing_gtm.py` | 마케팅·브랜드·GTM 매니저 골격. `marketing_gtm_*` 서브에이전트 5개를 지원하며, 타깃 고객, 채널, 메시지, 예산 등 추가 입력 요청 응답을 반환한다. |
| `backend/app/agents/domain_managers/operations_it.py` | 운영·SOP·IT 매니저 골격. `operations_it_*` 서브에이전트 3개를 지원하며, 운영 절차, 재고, POS/IT 도구 관련 추가 입력 요청 응답을 반환한다. |
| `backend/app/agents/domain_managers/growth_risk.py` | 성장·스케일업·위기관리 매니저 골격. `growth_risk_*` 서브에이전트 3개를 지원하며, KPI, 데이터 대시보드, 확장/위기관리 관련 추가 입력 요청 응답을 반환한다. |
| `backend/app/agents/domain_managers/document_report.py` | 문서·리포트 생성 매니저 골격. `document_report_*` 서브에이전트 3개를 지원하며, 사업계획서, IR, 최종 리포트 작성 목적과 자료 입력 요청 응답을 반환한다. |
| `backend/tests/test_assigned_domain_managers.py` | 담당 5개 도메인이 `AgentRunResponse` 계약을 지키는지 확인하는 테스트. 각 도메인 대표 서브에이전트가 `needs_more_input` 상태의 정상 계약 응답을 반환하는지 검증한다. |

### 공통 파일 수정 내용과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/runner.py` | 새로 만든 5개 도메인 매니저를 `_MANAGERS`에 등록했다. | `/api/agents/run` 또는 `run_agent()`를 통해 담당 도메인 매니저들이 실제 실행될 수 있게 하기 위해 필요했다. |

### 구현 상태
- 담당 18개 서브에이전트는 모두 `supported_agent_ids`에 등록했다.
- 아직 실제 세부 로직은 구현 전이므로 `implemented_agent_ids`는 비워두었다.
- 따라서 registry 기준 구현 상태는 `stub`이다.
- 새 에이전트 ID는 만들지 않았고, `backend/app/agents/registry.py`의 공식 ID만 사용했다.

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 16 passed

bash scripts/check.sh
# 모든 검사 통과
```

### 남은 작업
- 담당 18개 서브에이전트별 실제 로직 구현
- 서브에이전트별 입력 필드와 응답 품질 기준 구체화
- 필요한 경우 담당 도메인 관련 플레이북 반영
- 실제 구현한 서브에이전트는 `implemented_agent_ids`에 추가

## 2026-04-30: 인력·조직·노무 서브에이전트 구현 위치 정리와 4개 구현

### 작업 요약
서브에이전트는 `backend/app/agents/subagents/` 아래에 구현하는 방향으로 정했다.
기존 `people_labor` 도메인 매니저 파일은 조율/라우팅 역할만 맡도록 바꾸고, 실제 4개 서브에이전트 로직은 `backend/app/agents/subagents/people_labor/` 아래 파일로 분리했다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/people_labor/__init__.py` | 인력·조직·노무 서브에이전트 runner export. 도메인 매니저가 각 서브에이전트 실행 함수를 import할 수 있게 한다. |
| `backend/app/agents/subagents/people_labor/org_jd.py` | `people_labor_org_jd` 구현. 초기 역할 분리, JD 초안 방향, 다음 채용 검토 액션을 반환한다. |
| `backend/app/agents/subagents/people_labor/recruiting_sourcing.py` | `people_labor_recruiting_sourcing` 구현. 채용 포지션, 역량 기준, 채용 조건 검토 액션을 반환한다. |
| `backend/app/agents/subagents/people_labor/contract_insurance.py` | `people_labor_contract_insurance` 구현. 근로계약, 임금, 근무시간, 4대보험 확인 항목과 전문가 검토 필요 상태를 반환한다. |
| `backend/app/agents/subagents/people_labor/hr_compliance_classification.py` | `people_labor_hr_compliance_classification` 구현. 근로자성 리스크 신호를 계산해 `low`, `medium`, `high`로 분류하고 필요 시 전문가 검토 상태를 반환한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/domain_managers/people_labor.py` | 직접 응답 생성 로직을 제거하고 `agent_id`별 subagent runner로 라우팅하도록 변경했다. `implemented_agent_ids`에 4개 서브에이전트를 등록했다. | 도메인 매니저는 조율/라우팅, 서브에이전트는 실제 기능 수행이라는 구조를 맞추기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | `people_labor` 4개 서브에이전트 계약 응답 테스트와 구현 상태 `implemented` 테스트를 추가했다. 기존 담당 도메인 stub 테스트에서는 `people_labor`를 제외했다. | 3.7 도메인의 실제 구현 상태를 테스트로 고정하기 위해서다. |

### 구현 상태
- `people_labor_org_jd`: 구현 완료
- `people_labor_recruiting_sourcing`: 구현 완료
- `people_labor_contract_insurance`: 구현 완료, 노무 전문가 검토 필요 상태 반환
- `people_labor_hr_compliance_classification`: 구현 완료, 입력된 근무 통제 신호에 따라 리스크 수준 분류
- 나머지 담당 도메인 4개(`marketing_gtm`, `operations_it`, `growth_risk`, `document_report`)는 아직 도메인 매니저 stub 상태다.

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 22 passed

bash scripts/check.sh
# 모든 검사 통과
```

### 남은 작업
- 마케팅·브랜드·GTM 서브에이전트 5개를 `backend/app/agents/subagents/marketing_gtm/` 아래에 구현
- 운영·SOP·IT 서브에이전트 3개를 `backend/app/agents/subagents/operations_it/` 아래에 구현
- 성장·스케일업·위기관리 서브에이전트 3개를 `backend/app/agents/subagents/growth_risk/` 아래에 구현
- 문서·리포트 생성 서브에이전트 3개를 `backend/app/agents/subagents/document_report/` 아래에 구현

## 2026-04-30: 마케팅·브랜드·GTM 서브에이전트 5개 구현

### 작업 요약
마케팅·브랜드·GTM 매니저 소속 5개 서브에이전트를 `backend/app/agents/subagents/marketing_gtm/` 아래에 구현했다.
도메인 매니저는 직접 응답을 만들지 않고 `agent_id`별 subagent runner로 라우팅하도록 변경했다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/marketing_gtm/__init__.py` | 마케팅·브랜드·GTM 서브에이전트 runner export. 도메인 매니저가 각 서브에이전트 실행 함수를 import할 수 있게 한다. |
| `backend/app/agents/subagents/marketing_gtm/strategy.py` | `marketing_gtm_strategy` 구현. 초기 고객, 핵심 제안, 채널 기준으로 GTM 가설과 실행 순서를 반환한다. |
| `backend/app/agents/subagents/marketing_gtm/brand_identity.py` | `marketing_gtm_brand_identity` 구현. 브랜드명, 타깃 고객, 톤앤매너, 차별점 기준으로 브랜드 포지션과 다음 액션을 반환한다. |
| `backend/app/agents/subagents/marketing_gtm/performance_marketing.py` | `marketing_gtm_performance_marketing` 구현. 광고 예산, 채널, 전환 목표 기준으로 캠페인 가설과 측정 준비 항목을 반환한다. |
| `backend/app/agents/subagents/marketing_gtm/content_seo.py` | `marketing_gtm_content_seo` 구현. 콘텐츠 주제, 키워드, 발행 주기 기준으로 콘텐츠 축과 SEO 실행 방향을 반환한다. |
| `backend/app/agents/subagents/marketing_gtm/growth_crm.py` | `marketing_gtm_growth_crm` 구현. 퍼널 단계, 고객 세그먼트, CRM 채널 기준으로 재방문·전환 관리 방향을 반환한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/domain_managers/marketing_gtm.py` | 직접 응답 생성 로직을 제거하고 `agent_id`별 subagent runner로 라우팅하도록 변경했다. `implemented_agent_ids`에 5개 서브에이전트를 등록했다. | 도메인 매니저는 조율/라우팅, 서브에이전트는 실제 기능 수행이라는 구조를 맞추기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | `marketing_gtm` 5개 서브에이전트 계약 응답 테스트와 구현 상태 `implemented` 테스트를 추가했다. 기존 담당 도메인 stub 테스트에서는 `marketing_gtm`을 제외했다. | 3.8 도메인의 실제 구현 상태를 테스트로 고정하기 위해서다. |

### 구현 상태
- `marketing_gtm_strategy`: 구현 완료
- `marketing_gtm_brand_identity`: 구현 완료
- `marketing_gtm_performance_marketing`: 구현 완료
- `marketing_gtm_content_seo`: 구현 완료
- `marketing_gtm_growth_crm`: 구현 완료
- 나머지 담당 도메인 3개(`operations_it`, `growth_risk`, `document_report`)는 아직 도메인 매니저 stub 상태다.

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 30 passed

bash scripts/check.sh
# 모든 검사 통과
```

### 남은 작업
- 운영·SOP·IT 서브에이전트 3개를 `backend/app/agents/subagents/operations_it/` 아래에 구현
- 성장·스케일업·위기관리 서브에이전트 3개를 `backend/app/agents/subagents/growth_risk/` 아래에 구현
- 문서·리포트 생성 서브에이전트 3개를 `backend/app/agents/subagents/document_report/` 아래에 구현

## 2026-04-30: 운영·SOP·IT 서브에이전트 3개 구현

### 작업 요약
운영·SOP·IT 매니저 소속 3개 서브에이전트를 `backend/app/agents/subagents/operations_it/` 아래에 구현했다.
도메인 매니저는 직접 응답을 만들지 않고 `agent_id`별 subagent runner로 라우팅하도록 변경했다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/operations_it/__init__.py` | 운영·SOP·IT 서브에이전트 runner export. 도메인 매니저가 각 서브에이전트 실행 함수를 import할 수 있게 한다. |
| `backend/app/agents/subagents/operations_it/sop_process.py` | `operations_it_sop_process` 구현. 오픈·마감 업무, 품질 체크 기준, SOP 작성 액션을 반환한다. |
| `backend/app/agents/subagents/operations_it/inventory_supplier.py` | `operations_it_inventory_supplier` 구현. 관리 품목, 발주 주기, 공급처 비교, 폐기·손실 관리 기준을 반환한다. |
| `backend/app/agents/subagents/operations_it/pos_kiosk_cs.py` | `operations_it_pos_kiosk_cs` 구현. POS, 키오스크, 예약·주문 도구, CS 흐름과 개인정보 리스크를 반환한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/domain_managers/operations_it.py` | 직접 응답 생성 로직을 제거하고 `agent_id`별 subagent runner로 라우팅하도록 변경했다. `implemented_agent_ids`에 3개 서브에이전트를 등록했다. | 도메인 매니저는 조율/라우팅, 서브에이전트는 실제 기능 수행이라는 구조를 맞추기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | `operations_it` 3개 서브에이전트 계약 응답 테스트와 구현 상태 `implemented` 테스트를 추가했다. 기존 담당 도메인 stub 테스트에서는 `operations_it`을 제외했다. | 3.9 도메인의 실제 구현 상태를 테스트로 고정하기 위해서다. |

### 구현 상태
- `operations_it_sop_process`: 구현 완료
- `operations_it_inventory_supplier`: 구현 완료
- `operations_it_pos_kiosk_cs`: 구현 완료
- 나머지 담당 도메인 2개(`growth_risk`, `document_report`)는 아직 도메인 매니저 stub 상태다.

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 34 passed

bash scripts/check.sh
# 모든 검사 통과
```

### 남은 작업
- 성장·스케일업·위기관리 서브에이전트 3개를 `backend/app/agents/subagents/growth_risk/` 아래에 구현
- 문서·리포트 생성 서브에이전트 3개를 `backend/app/agents/subagents/document_report/` 아래에 구현

## 2026-04-30: 성장·스케일업·위기관리 서브에이전트 3개 구현

### 작업 요약
성장·스케일업·위기관리 매니저 소속 3개 서브에이전트를 `backend/app/agents/subagents/growth_risk/` 아래에 구현했다.
도메인 매니저는 직접 응답을 만들지 않고 `agent_id`별 subagent runner로 라우팅하도록 변경했다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/growth_risk/__init__.py` | 성장·스케일업·위기관리 서브에이전트 runner export. 도메인 매니저가 각 서브에이전트 실행 함수를 import할 수 있게 한다. |
| `backend/app/agents/subagents/growth_risk/kpi_performance.py` | `growth_risk_kpi_performance` 구현. 성장 목표, 핵심 KPI, 현재값/목표값, 점검 주기 기준으로 KPI 운영 방향을 반환한다. |
| `backend/app/agents/subagents/growth_risk/data_dashboard.py` | `growth_risk_data_dashboard` 구현. 데이터 출처, 지표 목록, 담당자, 업데이트 주기 기준으로 대시보드 구성 방향을 반환한다. |
| `backend/app/agents/subagents/growth_risk/scale_crisis.py` | `growth_risk_scale_crisis` 구현. 확장 목표, 병목, 위기 신호, 의사결정 기준을 바탕으로 확장·위기관리 리스크와 액션을 반환한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/domain_managers/growth_risk.py` | 직접 응답 생성 로직을 제거하고 `agent_id`별 subagent runner로 라우팅하도록 변경했다. `implemented_agent_ids`에 3개 서브에이전트를 등록했다. | 도메인 매니저는 조율/라우팅, 서브에이전트는 실제 기능 수행이라는 구조를 맞추기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | `growth_risk` 3개 서브에이전트 계약 응답 테스트와 구현 상태 `implemented` 테스트를 추가했다. 기존 담당 도메인 stub 테스트에서는 `growth_risk`를 제외했다. | 3.10 도메인의 실제 구현 상태를 테스트로 고정하기 위해서다. |

### 구현 상태
- `growth_risk_kpi_performance`: 구현 완료
- `growth_risk_data_dashboard`: 구현 완료
- `growth_risk_scale_crisis`: 구현 완료
- 나머지 담당 도메인 1개(`document_report`)는 아직 도메인 매니저 stub 상태다.

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 38 passed

bash scripts/check.sh
# 모든 검사 통과
```

### 남은 작업
- 문서·리포트 생성 서브에이전트 3개를 `backend/app/agents/subagents/document_report/` 아래에 구현

## 2026-04-30: 문서·리포트 생성 서브에이전트 3개 구현

### 작업 요약
문서·리포트 생성 매니저 소속 3개 서브에이전트를 `backend/app/agents/subagents/document_report/` 아래에 구현했다.
도메인 매니저는 직접 응답을 만들지 않고 `agent_id`별 subagent runner로 라우팅하도록 변경했다.
이 작업으로 현재 담당 5개 도메인, 18개 서브에이전트의 기본 구현이 모두 완료되었다.

### 새로 생성한 파일과 역할

| 파일 | 역할 |
|---|---|
| `backend/app/agents/subagents/document_report/__init__.py` | 문서·리포트 생성 서브에이전트 runner export. 도메인 매니저가 각 서브에이전트 실행 함수를 import할 수 있게 한다. |
| `backend/app/agents/subagents/document_report/business_plan_application.py` | `document_report_business_plan_application` 구현. 사업계획서·지원사업 신청서의 목적, 독자, 핵심 근거 기준으로 문서 구조와 작성 액션을 반환한다. |
| `backend/app/agents/subagents/document_report/ir_pitch_deck.py` | `document_report_ir_pitch_deck` 구현. 투자자, 창업 단계, 성과, 자금 사용 목적 기준으로 IR Deck 스토리라인과 피치 준비 액션을 반환한다. |
| `backend/app/agents/subagents/document_report/final_onepager_qa.py` | `document_report_final_onepager_qa` 구현. 최종 요약 리포트, 원페이지, 예상 Q&A 구성을 반환한다. |

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/domain_managers/document_report.py` | 직접 응답 생성 로직을 제거하고 `agent_id`별 subagent runner로 라우팅하도록 변경했다. `implemented_agent_ids`에 3개 서브에이전트를 등록했다. | 도메인 매니저는 조율/라우팅, 서브에이전트는 실제 기능 수행이라는 구조를 맞추기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | `document_report` 3개 서브에이전트 계약 응답 테스트와 구현 상태 `implemented` 테스트를 추가했다. 모든 담당 도메인이 구현 완료되어 기존 stub 테스트를 제거했다. | 3.11 도메인의 실제 구현 상태와 담당 범위 전체 완료 상태를 테스트로 고정하기 위해서다. |

### 구현 상태
- `document_report_business_plan_application`: 구현 완료
- `document_report_ir_pitch_deck`: 구현 완료
- `document_report_final_onepager_qa`: 구현 완료
- 담당 5개 도메인 전체 구현 완료
- 담당 18개 서브에이전트 전체 `implemented_agent_ids` 등록 완료

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 42 passed

bash scripts/check.sh
# 모든 검사 통과
```

### 남은 작업
- 실제 프론트엔드/오케스트레이터 연결 시 사용자 메시지에서 담당 agent_id를 선택하는 라우팅 보강
- LLM 분석 메모가 필요한 서브에이전트에 `inputs.use_llm` 기반 선택 호출 추가 여부 검토
- 각 도메인별 응답 품질을 실제 샘플 입력으로 다듬기

## 2026-04-30: 조직설계·JD 에이전트 고도화

### 작업 요약
`people_labor_org_jd`를 단순 역할 분리 응답에서 운영 모델 기반 조직설계 응답으로 고도화했다.
업종별 모든 경우를 하드코딩하는 대신, 창업 아이템을 운영 모델로 분류하고 최소/권장/확장 인력 구성 시나리오, JD 초안, 추가 확인 질문을 함께 반환하도록 바꿨다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/people_labor/org_jd.py` | 운영 모델 분류, 업무 덩어리 구성, 인력 시나리오 생성, JD 초안 생성, 부족한 정보 질문 생성, 인력 리스크 생성 로직을 추가했다. | 빵집, SaaS, 오프라인 매장, 예약 서비스 등 다양한 창업 질문에 대해 단일 하드코딩 답변이 아니라 구조화된 조직설계 답변을 만들기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 빵집 창업 입력에서 `제조·판매 결합형`, `최소 구성`, `권장 구성`, `확장 구성`, `판매·포장`이 응답에 포함되는지 검증하는 테스트를 추가했다. | 실제 사용자 질문에 가까운 케이스에서 고도화된 조직설계 응답이 나오는지 테스트로 고정하기 위해서다. |

### 구현 내용
- `production_retail`, `offline_store`, `reservation_service`, `education`, `commerce`, `saas`, `professional_service` 운영 모델을 정의했다.
- 업종/운영방식/판매채널 키워드로 운영 모델을 1차 분류한다.
- 운영 모델별 업무 덩어리와 최소/권장/확장 인력 구성을 생성한다.
- 대표 역할과 현재 검토 중인 역할이 있으면 시나리오에 반영한다.
- 역할별 JD 초안 방향을 생성한다.
- 인건비 예산, 팀원 수, 영업시간, 생산 방식 등 부족한 정보를 질문으로 반환한다.
- 정보 부족 정도에 따라 confidence reason을 다르게 반환한다.

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 43 passed

bash scripts/check.sh
# 모든 검사 통과
```

### 남은 작업
- 실제 채팅 오케스트레이터가 “초기 조직도/필요 인력/JD” 질문을 `people_labor_org_jd`로 라우팅하도록 보강
- 운영 모델별 시나리오 문구를 실제 사용자 피드백으로 계속 다듬기
- 필요 시 `inputs.use_llm` 기반으로 사용자 업종/상황에 맞춘 JD 문장 생성 보조 추가

## 2026-04-30: 채용전략·소싱 에이전트 고도화

### 작업 요약
`people_labor_recruiting_sourcing`을 단순 채용 기준 안내에서 채용 유형 기반 소싱 전략 응답으로 고도화했다.
역할, 근무 형태, 지역, 필요 역량, 근무 시간, 보상 범위, 채용 시점 등을 바탕으로 채용 유형을 분류하고 채널, 공고 메시지, 평가 기준, 면접 질문, 실무 검증 방식을 함께 반환하도록 변경했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/people_labor/recruiting_sourcing.py` | `파트타임·현장 응대형`, `숙련 생산·기술형`, `전문직·스페셜리스트형`, `영업·GTM형`, `운영관리·매니저형`, `초기 멀티롤·제너럴리스트형` 채용 프로필을 정의했다. 입력값으로 채용 유형을 분류하고 소싱 채널, 공고 초안, 서류/면접 평가 기준, 실무 검증 방식, 추가 확인 질문, 리스크를 생성하도록 변경했다. | 창업자가 “어디서 어떤 사람을 어떻게 뽑아야 하는지”를 물었을 때 오케스트레이터가 사용자용 답변으로 풀어낼 수 있는 충분한 구조화 재료를 제공하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 빵집 판매·포장 파트타이머 채용 입력에서 채용 유형, 채용 채널, 공고 제목, 면접 질문, 근로계약·4대보험 후속 액션이 포함되는지 검증하는 테스트를 추가했다. | 실제 사용자 질문에 가까운 채용 케이스에서 고도화된 응답 품질이 유지되도록 테스트로 고정하기 위해서다. |

### 구현 내용
- 입력 정보를 `business_type`, `role`, `employment_type`, `region`, `required_skills`, `schedule`, `compensation_range`, `urgency` 등으로 정규화한다.
- 근무 형태와 역할 키워드로 채용 유형을 분류한다.
- 채용 유형별 우선 채널, 평가 기준, 면접 질문, 실무 검증 방식을 반환한다.
- 지역과 채용 시점 정보가 있으면 채널 우선순위에 반영한다.
- 공고 제목, 핵심 메시지, 주요 업무, 필수 역량, 근무 조건, 지원 요청 자료를 한 번에 구성한다.
- 부족한 조건이 있으면 추가 질문과 리스크를 함께 반환한다.
- 최종 후보자 확정 전 `people_labor_contract_insurance`로 이어지는 handoff를 유지한다.

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 44 passed

bash scripts/check.sh
# 모든 검사 통과
```

### 남은 작업
- 실제 채팅 오케스트레이터가 “채용 방법/공고/면접/소싱 채널” 질문을 `people_labor_recruiting_sourcing`으로 라우팅하도록 보강
- 업종별 채널과 면접 질문을 실제 사용자 피드백으로 계속 다듬기
- 필요 시 `inputs.use_llm` 기반으로 공고 문구와 면접 질문을 자연어로 재작성하는 보조 단계 추가

## 2026-04-30: 채용전략·소싱 에이전트 오분류 수정

### 작업 요약
`people_labor_recruiting_sourcing`에서 `employment_type=part_time`이라는 이유만으로 영상편집 역할이 매장 파트타임으로 분류되는 문제를 수정했다.
근무 형태보다 역할/역량 키워드를 우선 확인하도록 분류 순서를 바꾸고, 콘텐츠·영상 제작 채용에 재사용할 수 있는 `콘텐츠·크리에이티브형` 프로필을 추가했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/people_labor/recruiting_sourcing.py` | `콘텐츠·크리에이티브형` 채용 프로필을 추가하고, 역할/역량 키워드 분류를 `part_time` fallback보다 먼저 실행하도록 변경했다. 프로필별 `work_scope`를 추가해 공고 주요 업무 문구도 채용 유형에 맞게 생성하도록 바꿨다. | 유튜버의 동영상편집 채용처럼 파트타임이지만 매장 응대가 아닌 역할을 올바르게 분류하고, 공고 초안이 역할 맥락에 맞게 나오도록 하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 동영상편집 파트타임 채용 입력이 `콘텐츠·크리에이티브형`으로 분류되고, 포트폴리오/샘플 편집이 포함되며 POS/매장 안내문이 나오지 않는지 검증하는 테스트를 추가했다. | 실제 수동 테스트에서 발견한 오분류가 재발하지 않도록 고정하기 위해서다. |

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 45 passed

bash scripts/check.sh
# 모든 검사 통과
```

### 설계 메모
모든 업종과 역할을 끝없이 하드코딩하는 방식은 유지보수성이 낮다.
현재 단계에서는 “대표 채용 패턴 프로필 + 키워드 분류 + 부족 정보 질문”으로 품질을 올리고, 이후에는 플레이북/RAG/LLM 라우팅을 붙여 프로필 선택과 문장 생성을 더 유연하게 만드는 방향이 적합하다.

## 2026-04-30: 작업 종료 메모

### 오늘 마무리 상태
오늘은 `people_labor` 도메인 중 `조직설계·JD 에이전트`와 `채용전략·소싱 에이전트`를 집중적으로 고도화했다.
두 에이전트 모두 아직 LLM 연결은 없지만, 사용자 입력을 구조화하고 대표 패턴에 따라 응답 재료를 만드는 규칙 기반 에이전트로 개선했다.

### 오늘 확인한 핵심 내용
- 현재 서브에이전트는 사용자에게 직접 말하는 최종 챗봇이라기보다, 오케스트레이터가 사용자 답변을 만들기 위한 구조화된 JSON 재료를 반환한다.
- `required_skills` 같은 입력은 사용자가 반드시 직접 입력해야 하는 필드가 아니라, 오케스트레이터/LLM이 자연어에서 추출하거나 없으면 추가 질문으로 보완할 수 있는 선택 정보다.
- `part_time` 같은 근무 형태만으로 채용 유형을 먼저 결정하면 오분류가 생긴다. 역할/업종/역량 키워드를 우선 보고, 근무 형태는 fallback 또는 보조 정보로 써야 한다.
- 플레이북은 LLM이 붙었을 때 “무엇을 조사하고 어떤 기준으로 판단할지”를 알려주는 업무 매뉴얼 역할을 한다.
- LLM이 아직 없어도 플레이북은 사람용 기준 문서 또는 코드가 읽는 룰/템플릿 데이터로 사용할 수 있지만, 지금 단계에서는 핵심 판단 구조를 코드로 먼저 잡는 것이 자연스럽다.

### 다음 작업 후보
- `people_labor_contract_insurance` 고도화: 근로계약, 임금, 주휴수당, 4대보험, 전문가 검토 필요 조건을 더 정교하게 분기한다.
- `people_labor_hr_compliance_classification` 고도화: 프리랜서/근로자성 판단 질문과 리스크 신호를 더 촘촘하게 만든다.
- `recruiting_sourcing` 후속 개선: 채용 프로필을 코드에서 플레이북/설정 파일로 분리할지 검토한다.
- 오케스트레이터 연결 시 사용자 자연어를 `manager_id`, `agent_id`, `inputs`로 변환하는 흐름을 설계한다.

### 마지막 검증 상태
```text
bash scripts/check.sh
# 모든 검사 통과
# 45 passed
```

## 2026-05-04: 근로계약·4대보험 에이전트 고도화

### 작업 요약
`people_labor_contract_insurance`를 단순 확인 항목 반환에서 근로계약, 임금, 최저임금, 주휴수당, 근로시간, 휴게시간, 4대보험 사전 분류를 함께 점검하는 규칙 기반 에이전트로 고도화했다.
노무 영역은 최신 기준과 개별 사정 확인이 필요하므로 `status=needs_expert_review`는 유지하고, 확정 판정이 아니라 전문가 검토 전 사전 점검 결과를 반환하도록 했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/people_labor/contract_insurance.py` | 입력 정규화, 근로계약서 필수 항목 생성, 2026년 최저임금 비교, 주휴수당 검토, 휴게시간 검토, 4대보험 사전 분류, 누락 질문, 리스크 생성, 공식 출처 evidence를 추가했다. | 채용 확정 전 창업자가 빠뜨리기 쉬운 노무 조건을 구조화하고, 공단/노무 전문가에게 확인할 항목을 구체화하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 주 20시간 파트타이머 계약 조건 점검 테스트와 최저임금 미만 시급 경고 테스트를 추가했다. | 주휴수당, 4대보험, 휴게시간, 최저임금 검토가 응답에 포함되는지 고정하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | `people_labor_contract_insurance` 상세 설명을 현재 구현 기준으로 갱신했다. | 팀원이 입력 필드, 판단 흐름, 반환 결과, 현재 한계를 이해할 수 있게 하기 위해서다. |

### 구현 내용
- `employment_type`, `weekly_hours`, `daily_hours`, `hourly_wage`, `monthly_wage`, `break_minutes`, `contract_period`, `work_schedule`, `business_employee_count`, `expected_months`, `is_day_worker` 등을 입력으로 읽는다.
- 근로계약서에 들어갈 근무 형태, 계약기간, 근무장소, 업무내용, 근무일·시간, 주휴일, 수습기간을 정리한다.
- 2026년 최저임금 시간급 10,320원과 입력 시급을 비교한다.
- 주 15시간 이상이면 주휴수당 검토 필요성을 표시한다.
- 1일 4시간 이상이면 30분, 8시간 이상이면 1시간 휴게시간 검토 필요성을 표시한다.
- 주 소정근로시간과 예상 계속근로 기간을 바탕으로 4대보험 적용 가능성을 사전 분류한다.
- 공식 출처로 고용노동부, 정책브리핑/고용노동부, 찾기쉬운 생활법령정보, 4대사회보험 정보연계센터를 evidence에 포함한다.

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 47 passed

bash scripts/check.sh
# 모든 검사 통과
```

### 남은 작업
- 최저임금, 주휴수당, 4대보험 기준을 코드 상수로 둘지 플레이북/설정 파일로 분리할지 검토
- 미성년자, 외국인, 일용근로자, 초단시간 근로자, 프리랜서 위장계약 케이스 보강
- 실제 LLM 연결 후 사용자 자연어에서 계약 조건을 추출하고 누락 조건을 대화로 보완하는 흐름 추가

## 2026-05-04: 근로계약·4대보험 에이전트 AI 공식 출처 검토 모드 추가

### 작업 요약
`people_labor_contract_insurance`에 `inputs.use_llm=true`일 때 동작하는 AI 공식 출처 검토 모드를 추가했다.
LLM이 단독으로 웹을 보는 것이 아니라, 에이전트가 고용노동부/정책브리핑/찾기쉬운 생활법령정보/4대사회보험 정보연계센터 URL을 fetch하고, 그 발췌문과 규칙 기반 1차 점검 결과를 LLM에 전달해 검토 메모를 생성하는 구조다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/people_labor/contract_insurance.py` | 공식 출처 URL 목록, HTML fetch/정리 함수, LLM 프롬프트 생성, `AI 공식 출처 검토 메모` finding 추가, LLM 실패 fallback을 구현했다. | 최저임금, 주휴수당, 휴게시간, 4대보험처럼 변경 가능성이 있는 기준을 공식 출처 기반으로 검토하는 AI 에이전트 흐름을 만들기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | `use_llm=true`일 때 공식 출처 발췌와 LLM 결과가 응답에 포함되는지 monkeypatch 기반 테스트를 추가했다. | 실제 네트워크/LLM에 의존하지 않고 AI 모드 계약을 고정하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | `contract_insurance` 판단 흐름과 반환 결과에 AI 공식 출처 검토 모드를 반영했다. | 팀원이 AI 모드가 어떻게 동작하는지 이해할 수 있게 하기 위해서다. |

### 구현 내용
- `inputs.use_llm=true`일 때만 공식 출처 fetch와 LLM 호출을 실행한다.
- 공식 출처 fetch 실패 또는 LLM 호출 실패 시 실패 이유를 검토 메모에 남기고 규칙 기반 점검을 유지한다.
- LLM 프롬프트는 제공된 공식 출처 발췌와 사용자 입력만 근거로 쓰도록 제한한다.
- LLM은 확정 법률 자문을 하지 않고, 최신 기준 확인 결과와 전문가/공단 확인 질문을 요약한다.

### 검증 결과
```text
bash scripts/check.sh
# 모든 검사 통과
# 48 passed
```

### 실사용 테스트 메모
- 최초 테스트에서 샌드박스 내부 실행은 LLM 서버 DNS 연결 실패로 fallback했다.
- 네트워크 권한으로 재실행하자 LLM 검토 메모가 정상 생성되었다.
- 공식 출처 발췌 확인 중 기존 정책브리핑 URL이 삭제/조회 불가 페이지를 반환하는 것을 확인했다.
- 최저임금 출처를 `최저임금위원회`의 2026년 적용 최저임금 고시 페이지로 변경했다.
- 공식 출처 발췌 로직을 페이지 앞부분 고정 추출에서 핵심 키워드 주변 추출로 개선했다.
- 개선 후 발췌 묶음에 `10,320원`, `휴게시간`, `주휴일`, `4대 사회보험` 문구가 실제 포함되는 것을 확인했다.

## 2026-05-04: HR Compliance·근로자성 에이전트 고도화

### 작업 요약
`people_labor_hr_compliance_classification`을 단순 위험 신호 카운트에서 근로자성 강화 신호와 독립사업자성 신호를 함께 점수화하는 예비 분류 에이전트로 고도화했다.
계약 명칭으로 근로자/프리랜서 여부를 확정하지 않고 실제 업무 수행 방식의 종속성, 지휘·감독, 시간·장소 통제, 보수 방식, 대체 가능성, 복수 고객 여부 등을 종합해 리스크를 분류한다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/people_labor/hr_compliance_classification.py` | 근로자성 강화 신호, 독립사업자성 신호, 리스크 점수, 리스크 레벨, 누락 질문, 정비 방향, 공식 출처 evidence, `use_llm=true` 기반 AI 공식 출처 검토 메모를 구현했다. | 프리랜서/외주 계약이 실제로 직원처럼 운영되는 위험을 더 정교하게 잡기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 고위험 프리랜서 케이스, 독립사업자성 강한 저위험 케이스, AI 공식 출처 검토 모드 테스트를 추가했다. | 근로자성 리스크 분류와 AI 모드 동작을 테스트로 고정하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | `people_labor_hr_compliance_classification` 상세 설명을 현재 구현 기준으로 갱신했다. | 팀원이 입력 필드, 판단 흐름, 반환 결과, 한계를 이해할 수 있게 하기 위해서다. |

### 구현 내용
- `fixed_schedule`, `work_location_controlled`, `uses_company_tools`, `can_substitute`, `exclusive_relationship`, `payment_type`, `supervision_level`, `company_rules_apply`, `regular_reporting` 등을 근로자성 강화 신호로 본다.
- `work_result_based`, `can_substitute`, `has_multiple_clients`, `uses_own_tools`, `uses_own_business_name`, `sets_own_price`, `bears_profit_loss` 등을 독립사업자성 신호로 본다.
- 근로자성 강화 점수에서 독립사업자성 점수를 차감해 예비 리스크 점수를 만들고 `low`, `medium`, `high`로 분류한다.
- `high`는 `needs_expert_review`, 그 외는 `completed`로 반환한다.
- `inputs.use_llm=true`일 때 국가법령정보센터와 찾기쉬운 생활법령정보 발췌를 LLM에 전달해 AI 검토 메모를 생성한다.
- LLM 실패 시 실패 이유를 남기고 규칙 기반 점검으로 fallback한다.

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 51 passed

bash scripts/check.sh
# 모든 검사 통과
```

### 남은 작업
- 실제 판례/행정해석 출처를 더 안정적으로 fetch할 수 있는 공식 API 또는 정적 플레이북 연동 검토
- 업종별 근로자성 위험 사례를 플레이북으로 분리할지 검토
- `contract_insurance`와 연계해 고위험 케이스에서 근로계약/4대보험 검토를 자동 후속 호출하는 오케스트레이션 설계

## 2026-05-04: People Labor 서브에이전트 Manifest Discovery 추가

### 작업 요약
`people_labor` 도메인에 MCP tool discovery와 유사한 서브에이전트 자기 설명 구조를 추가했다.
각 서브에이전트가 `AGENT_MANIFEST`를 제공하고, `PeopleLaborManager`가 이를 수집할 수 있게 했다.
이제 도메인 매니저가 LLM 기반 라우팅을 할 때 서브에이전트 설명을 별도 하드코딩하지 않고 manifest 목록을 prompt에 전달할 수 있다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/people_labor/org_jd.py` | `AGENT_MANIFEST` 추가. | 조직설계·JD 에이전트가 자신의 호출 조건, 입력, 출력, handoff를 스스로 설명하게 하기 위해서다. |
| `backend/app/agents/subagents/people_labor/recruiting_sourcing.py` | `AGENT_MANIFEST` 추가. | 채용전략·소싱 에이전트의 capability를 도메인 매니저가 discovery할 수 있게 하기 위해서다. |
| `backend/app/agents/subagents/people_labor/contract_insurance.py` | `AGENT_MANIFEST` 추가. | 근로계약·4대보험 에이전트의 공식 출처/LLM 검토 capability를 라우팅 정보로 제공하기 위해서다. |
| `backend/app/agents/subagents/people_labor/hr_compliance_classification.py` | `AGENT_MANIFEST` 추가. | HR Compliance·근로자성 에이전트의 호출 조건과 입력 정보를 자기 설명으로 제공하기 위해서다. |
| `backend/app/agents/subagents/people_labor/__init__.py` | 4개 manifest export 추가. | 도메인 매니저가 서브에이전트 manifest를 패키지 단에서 import할 수 있게 하기 위해서다. |
| `backend/app/agents/domain_managers/people_labor.py` | `_subagent_manifests`, `list_subagent_manifests()`, `get_subagent_manifest()` 추가. | 도메인 매니저가 공식 supported agent 목록과 manifest를 매칭해 수집할 수 있게 하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | manifest discovery 테스트 추가. | supported_agent_ids와 manifest agent_id가 일치하고 필수 필드가 존재하는지 고정하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | Manifest Discovery 설명 추가. | 팀원이 MCP-like discovery 구조와 향후 LLM 라우팅 연결 방식을 이해할 수 있게 하기 위해서다. |

### 구현 내용
- 각 서브에이전트 manifest는 `agent_id`, `name`, `description`, `use_when`, `input_schema`, `outputs`, `handoff`를 가진다.
- 도메인 매니저는 `list_subagent_manifests()`로 자기 밑의 4개 서브에이전트 manifest를 반환한다.
- manifest는 공식 `supported_agent_ids`와 일치해야 한다.
- 아직 자동 LLM 라우팅은 구현하지 않았고, 다음 단계에서 manifest 목록을 prompt에 넣어 선택하게 만들 수 있다.

### 검증 결과
```text
.venv/bin/python -m compileall -q backend/app backend/tests
.venv/bin/python -m pytest -q backend/tests
# 52 passed
```

### 남은 작업
- `PeopleLaborManager`에 manifest 기반 규칙/LLM 라우팅 함수 추가
- LLM이 선택한 `agent_id`가 manifest 목록과 공식 registry 안에 있는지 검증하는 방어 로직 추가
- 여러 서브에이전트를 순서대로 실행하고 결과를 취합하는 manager-level aggregate response 설계

## 2026-05-04: People Labor manifest 기반 라우팅 계획 추가

### 작업 요약
`PeopleLaborManager`에 manifest 기반 서브에이전트 선택 계획 함수 `plan_subagents()`를 추가했다.
이제 도메인 매니저는 사용자 질문과 입력값을 보고 규칙 기반으로 호출할 서브에이전트를 고를 수 있고, `use_llm=True`일 때는 manifest 목록을 LLM에 전달해 선택을 보조받을 수 있다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/people_labor/org_jd.py` | `AGENT_MANIFEST.routing_keywords` 추가. | 조직/역할/필요 인력/JD 질문을 규칙 기반으로 라우팅하기 위해서다. |
| `backend/app/agents/subagents/people_labor/recruiting_sourcing.py` | `AGENT_MANIFEST.routing_keywords` 추가. | 채용/공고/면접/소싱 질문을 라우팅하기 위해서다. |
| `backend/app/agents/subagents/people_labor/contract_insurance.py` | `AGENT_MANIFEST.routing_keywords` 추가. | 계약/시급/주휴/휴게/4대보험 질문을 라우팅하기 위해서다. |
| `backend/app/agents/subagents/people_labor/hr_compliance_classification.py` | `AGENT_MANIFEST.routing_keywords` 추가. | 프리랜서/외주/근로자성 질문을 라우팅하기 위해서다. |
| `backend/app/agents/domain_managers/people_labor.py` | `plan_subagents()`, 규칙 기반 라우팅, LLM 기반 라우팅, LLM JSON 파싱, supported ID 필터링, fallback 로직을 추가했다. | 도메인 매니저가 서브에이전트 manifest를 실제 라우팅 계획에 사용할 수 있게 하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 규칙 기반 라우팅, LLM 라우팅, LLM 실패 fallback 테스트를 추가했다. | routing plan이 안정적으로 동작하고 허용되지 않은 agent_id를 버리는지 검증하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | `routing_keywords`와 `plan_subagents()` 설명을 추가했다. | 팀원이 manifest discovery 이후 라우팅 계획 단계까지 이해할 수 있게 하기 위해서다. |

### 구현 내용
- 규칙 기반 라우팅은 manifest의 `routing_keywords`와 입력 필드 매칭을 사용한다.
- 선택된 서브에이전트는 도메인 업무 흐름 순서에 맞춰 정렬한다.
- 프리랜서/근로자성 질문처럼 특화 에이전트가 명확한 경우, 단순 `계약` 키워드만으로 `contract_insurance`가 과잉 선택되지 않도록 조정했다.
- LLM 라우팅은 manifest 목록을 prompt에 넣고 JSON 응답을 요구한다.
- LLM이 공식 `supported_agent_ids` 밖의 ID를 반환하면 필터링한다.
- LLM 실패, JSON 파싱 실패, 빈 선택 결과는 규칙 기반 fallback으로 처리한다.

### 검증 결과
```text
bash scripts/check.sh
# 모든 검사 통과
# 55 passed
```

## 2026-05-06: 담당 5개 도메인 매니저 runner 등록 복구

### 작업 요약
파일 덮어쓰기 이후 `backend/app/agents/runner.py`의 `_MANAGERS` 등록이 샘플 `market_validation`만 남은 상태가 되어, 담당 5개 도메인 매니저를 공통 실행 경로에 다시 등록했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/runner.py` | `PeopleLaborManager`, `MarketingGtmManager`, `OperationsItManager`, `GrowthRiskManager`, `DocumentReportManager` import와 `_MANAGERS` 등록을 복구했다. | `/api/agents/run`, `run_agent()`, 구현 상태 조회에서 담당 18개 서브에이전트가 다시 실행 가능하도록 하기 위해서다. |
| `.agents/context/assigned-work-log.md` | 공통 파일 수정 내역을 기록했다. | 공동 작업 기준상 공통 파일 변경 사유와 영향을 별도 기록하기 위해서다. |

### 영향 범위
- 담당 5개 도메인 매니저가 공통 runner 실행 경로에 다시 포함된다.
- 담당 18개 서브에이전트의 `get_agent_implementation_status()` 결과가 `implemented`로 복구된다.
- 새 서브에이전트 ID나 레지스트리 변경은 없다.

### 검증 예정
```text
.venv/bin/python -m pytest -q backend/tests/test_assigned_domain_managers.py
bash scripts/check.sh
```

## 2026-05-06: 담당 5개 도메인 manager routing profile 보강

### 작업 요약
`backend/app/agents/manager_routing_profiles.py`의 담당 5개 도메인 매니저에 대해 LLM/룰 기반 매니저 선택에 쓰이는 `description`과 `keywords`를 보강했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/manager_routing_profiles.py` | `people_labor`, `marketing_gtm`, `operations_it`, `growth_risk`, `document_report`의 `description`을 더 구체화하고 자연어 라우팅 키워드를 추가했다. | 사용자가 “사람 몇 명”, “이름”, “인스타”, “오픈/마감”, “2호점”, “요약본”처럼 말해도 담당 매니저가 후보 또는 자동 선택될 수 있게 하기 위해서다. |
| `.agents/context/assigned-work-log.md` | 공통 파일 수정 내역을 기록했다. | 공동 작업 기준상 공통 파일 변경 사유와 영향을 남기기 위해서다. |

### 영향 범위
- 오케스트레이터의 매니저 선택 점수 계산과 LLM manager selection prompt에 반영된다.
- 새 매니저나 서브에이전트 ID 추가는 없다.
- 담당 5개 도메인 외 매니저 profile은 수정하지 않았다.

### 검증 예정
```text
.venv/bin/python -m pytest -q backend/tests/test_agent_runtime.py backend/tests/test_assigned_domain_managers.py
bash scripts/check.sh
```

## 2026-05-06: manager-to-subagent JSON 계약과 routing profile 기준 반영

### 작업 요약
`docs/operations/json-contracts/05-manager-to-subagent.jsonc` 기준에 맞춰 오케스트레이션 실행 시 매니저가 서브에이전트에게 보내는 `AgentRunRequest`에 `task`와 `constraints`를 명시적으로 채우도록 변경했다.
또한 담당 5개 도메인의 `subagent_routing_profiles/*.py`에 LLM 판단용 `description`, 실행 목표, 선택 이유, 매칭 조건을 보강하고, `people_labor`와 `marketing_gtm`의 LLM 서브에이전트 선택 기준을 기존 manifest 목록에서 routing profile 목록으로 전환했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/orchestration_engine.py` | 서브에이전트 실행 요청에 `task`와 `constraints`를 추가했다. | `05-manager-to-subagent.jsonc`의 manager-to-subagent 실행 요청 형식과 맞추기 위해서다. |
| `backend/app/agents/subagent_routing_profiles/types.py` | `SubagentRoutingProfile`에 `description` 필드를 추가했다. | LLM이 각 서브에이전트의 사용 목적을 읽고 판단할 수 있게 하기 위해서다. |
| `backend/app/agents/subagent_routing_profiles/__init__.py` | 기본 profile에 `description` fallback을 추가했다. | 개별 override가 누락되어도 profile JSON이 LLM 판단 설명을 포함하도록 하기 위해서다. |
| `backend/app/agents/subagent_routing_profiles/people_labor.py` | 4개 서브에이전트의 `description`, `objective`, `reason`, 매칭 조건을 보강했다. | manifest가 아니라 routing profile을 기준으로 서브에이전트 선택을 하도록 하기 위해서다. |
| `backend/app/agents/subagent_routing_profiles/marketing_gtm.py` | 5개 서브에이전트의 `description`, `objective`, `reason`, 매칭 조건을 보강했다. | LLM과 룰 기반 선택 모두 같은 profile 기준을 보게 하기 위해서다. |
| `backend/app/agents/subagent_routing_profiles/operations_it.py` | 3개 서브에이전트의 `description`, `objective`, `reason`, 매칭 조건을 보강했다. | 담당 도메인 profile 기준을 최신 계약에 맞추기 위해서다. |
| `backend/app/agents/subagent_routing_profiles/growth_risk.py` | 3개 서브에이전트의 `description`, `objective`, `reason`, 매칭 조건을 보강했다. | 담당 도메인 profile 기준을 최신 계약에 맞추기 위해서다. |
| `backend/app/agents/subagent_routing_profiles/document_report.py` | 3개 서브에이전트의 `description`, `objective`, `reason`, 매칭 조건을 보강했다. | 담당 도메인 profile 기준을 최신 계약에 맞추기 위해서다. |
| `backend/app/agents/domain_managers/people_labor.py` | LLM 라우팅 prompt가 manifest 대신 routing profile을 읽도록 변경했다. | 서브에이전트 선택 기준을 `subagent_routing_profiles`로 일원화하기 위해서다. |
| `backend/app/agents/domain_managers/marketing_gtm.py` | LLM 라우팅 prompt가 manifest 대신 routing profile을 읽도록 변경했다. | 서브에이전트 선택 기준을 `subagent_routing_profiles`로 일원화하기 위해서다. |
| `backend/app/agents/domain_managers/operations_it.py` | `plan_subagents()`를 추가해 공통 `select_subagents()`를 사용하도록 했다. | 오케스트레이터가 profile 기준으로 운영·SOP·IT 서브에이전트를 선택할 수 있게 하기 위해서다. |
| `backend/app/agents/domain_managers/growth_risk.py` | `plan_subagents()`를 추가해 공통 `select_subagents()`를 사용하도록 했다. | 오케스트레이터가 profile 기준으로 성장·위기관리 서브에이전트를 선택할 수 있게 하기 위해서다. |
| `backend/app/agents/domain_managers/document_report.py` | `plan_subagents()`를 추가해 공통 `select_subagents()`를 사용하도록 했다. | 오케스트레이터가 profile 기준으로 문서·리포트 서브에이전트를 선택할 수 있게 하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | LLM 라우팅 테스트의 prompt 기대값을 manifest에서 routing profile 기준으로 수정했다. | 변경된 라우팅 기준을 테스트에 반영하기 위해서다. |

### 영향 범위
- 매니저가 서브에이전트를 실행할 때 `AgentRunRequest`는 `05-manager-to-subagent.jsonc`와 같은 구조를 갖는다.
- 담당 5개 도메인의 서브에이전트 선택 기준은 `subagent_routing_profiles/{manager_id}.py`로 모인다.
- 기존 서브에이전트 manifest는 discovery/설명 용도로 남아 있지만, LLM 라우팅 판단 입력은 routing profile로 전환된다.
- 새 서브에이전트 ID나 레지스트리 변경은 없다.

### 검증 예정
```text
.venv/bin/python -m pytest -q backend/tests/test_assigned_domain_managers.py
bash scripts/check.sh
```

## 2026-05-04: Marketing GTM 도메인 매니저 구조 정렬

### 작업 요약
`marketing_gtm` 도메인 매니저를 `people_labor`와 같은 방식으로 동작하도록 구조를 맞췄다.
5개 서브에이전트에 `AGENT_MANIFEST`를 추가하고, 도메인 매니저에서 manifest discovery, 규칙 기반 라우팅, LLM 기반 라우팅, fallback을 지원하도록 했다.
또한 프론트/오케스트레이터 없이 직접 질문을 넣어 흐름을 확인할 수 있는 수동 테스트 스크립트를 추가했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/strategy.py` | `AGENT_MANIFEST` 추가. | GTM Strategy 에이전트의 호출 조건, 입력, 출력, handoff를 자기 설명으로 제공하기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/brand_identity.py` | `AGENT_MANIFEST` 추가. | 브랜드 정체성 에이전트의 capability를 discovery할 수 있게 하기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/performance_marketing.py` | `AGENT_MANIFEST` 추가. | 광고/예산/전환 목표 질문을 라우팅할 수 있게 하기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/content_seo.py` | `AGENT_MANIFEST` 추가. | 콘텐츠/SEO/검색/랜딩 질문을 라우팅할 수 있게 하기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/growth_crm.py` | `AGENT_MANIFEST` 추가. | CRM/재방문/리텐션/쿠폰 질문을 라우팅할 수 있게 하기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/__init__.py` | 5개 manifest export 추가. | 도메인 매니저가 서브에이전트 manifest를 패키지 단에서 import할 수 있게 하기 위해서다. |
| `backend/app/agents/domain_managers/marketing_gtm.py` | manifest discovery, `plan_subagents()`, 규칙 기반 라우팅, LLM 라우팅, supported ID 필터링, fallback 로직 추가. | `people_labor`와 동일한 manager-level routing 구조를 제공하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | manifest discovery, 규칙 라우팅, LLM 라우팅, LLM 실패 fallback 테스트 추가. | 구조가 공식 agent_id와 일치하고 안정적으로 fallback하는지 검증하기 위해서다. |
| `scripts/manual_marketing_gtm_flow.py` | 수동 플로우 테스트 스크립트 추가. | 질문 → 라우팅 계획 → 서브에이전트 실행 → 취합 요약을 직접 확인할 수 있게 하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | `marketing_gtm` Manifest Discovery와 라우팅 설명 추가. | 팀원이 `marketing_gtm` 구조를 이해할 수 있게 하기 위해서다. |

### 구현 내용
- 5개 서브에이전트 manifest는 `agent_id`, `name`, `description`, `use_when`, `routing_keywords`, `input_schema`, `outputs`, `handoff`를 가진다.
- 도메인 매니저는 `list_subagent_manifests()`와 `get_subagent_manifest()`를 제공한다.
- `plan_subagents()`는 사용자 질문과 입력값을 보고 호출 후보를 선택한다.
- 규칙 기반 라우팅은 `routing_keywords`와 입력 필드 매칭을 사용한다.
- LLM 라우팅은 manifest 목록을 prompt에 넣고 JSON 응답을 요구한다.
- LLM이 공식 supported agent 밖의 ID를 반환하면 필터링한다.
- LLM 실패, JSON 파싱 실패, 빈 선택 결과는 규칙 기반 fallback으로 처리한다.

### 수동 테스트 예시
```text
PYTHONPATH=backend .venv/bin/python scripts/manual_marketing_gtm_flow.py "카페 오픈 전에 브랜드 메시지랑 인스타 콘텐츠, 광고, 재방문 쿠폰까지 계획하고 싶어"
```

### 검증 결과
```text
bash scripts/check.sh
# 모든 검사 통과
# 59 passed
```

### 남은 작업
- `marketing_gtm_strategy` 고도화
- 선택된 여러 서브에이전트를 정식 도메인 매니저 응답으로 취합하는 구조 설계
- `people_labor`와 `marketing_gtm`에 중복된 manifest routing 로직 공통화 여부 검토

### 남은 작업
- `plan_subagents()` 결과를 이용해 여러 서브에이전트를 실제로 실행하는 manager-level aggregate response 설계
- 선택된 에이전트별 입력값 추출/보완 로직 설계
- 오케스트레이터가 도메인 매니저의 `plan_subagents()`를 호출하는 연결 방식 협의

## 2026-05-04: Marketing GTM Strategy 에이전트 고도화

### 작업 요약
`marketing_gtm_strategy`를 단순 GTM 가설 반환에서 GTM 유형 분류, ICP, 핵심 제안, 채널, 출시 순서, 첫 실험 설계까지 제공하는 전략 에이전트로 고도화했다.
B2B SaaS, 오프라인 로컬 매장, 커머스/D2C, B2C 앱/커뮤니티, 전문 서비스/에이전시 유형을 구분하고, 유형별 profile 기반으로 일관된 결과를 반환한다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/strategy.py` | GTM profile, 유형 분류, ICP/offer/channel/launch/experiment 생성 로직, 선택적 LLM 보조 메모를 추가했다. | 사용자가 업종과 초기 목표를 입력했을 때 실무적인 시장진입 전략을 받을 수 있게 하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 오프라인 카페, B2B SaaS, `use_llm=True` 보조 메모 테스트를 추가했다. | GTM 유형 분류와 후속 에이전트 추천이 깨지지 않도록 검증하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | `marketing_gtm_strategy`의 역할, 판단 흐름, 반환 결과, AI 필요 여부를 상세화했다. | 팀원이 에이전트의 범위와 AI 사용 지점을 이해할 수 있게 하기 위해서다. |

### 구현 내용
- 명시 입력 `sales_model` 또는 업종/문제/채널 키워드로 GTM 유형을 분류한다.
- 유형별 profile은 ICP 관점, 핵심 제안 프레임, 우선 채널, 출시 순서, 첫 실험, 리스크, handoff 대상 에이전트를 가진다.
- 입력이 부족하면 추가 질문을 반환해 다음 대화에서 보완할 수 있게 했다.
- `use_llm=True`이면 LLM이 3문장 이내 GTM 보조 메모를 생성한다.
- 최신 시장 데이터나 경쟁사 조사는 아직 연결하지 않았고, 향후 검색/RAG/데이터 도구가 붙을 때 확장하는 방향이다.

### 검증 결과
```text
.venv/bin/python -m pytest backend/tests/test_assigned_domain_managers.py -q
# 56 passed
```

## 2026-05-04: Marketing GTM Brand Identity 에이전트 고도화

### 작업 요약
`marketing_gtm_brand_identity`를 단순 브랜드 포지션 반환에서 포지셔닝, 톤앤매너, 한 문장 소개, 메시지 계층, 상표/IP handoff를 제공하는 브랜드 정체성 에이전트로 고도화했다.
상표/IP 검토는 마케팅 도메인에서 확정하지 않고 법무 도메인의 `legal_compliance_ip_check`로 넘기도록 했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/brand_identity.py` | 브랜드 profile 분류, 포지셔닝, 한 문장 소개, 톤앤매너, 메시지 계층, 상표/IP handoff 로직을 추가했다. | 브랜드 전략 결과가 콘텐츠/광고/상세페이지로 이어질 수 있는 기준 문장을 만들기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 로컬 카페형 브랜드와 B2B SaaS 브랜드 테스트를 추가했다. | 브랜드 profile 분류, 메시지 계층, 법무 handoff가 안정적으로 동작하는지 검증하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | `marketing_gtm_brand_identity`의 역할, 판단 흐름, 반환 결과, AI 필요 여부를 상세화했다. | 팀원이 브랜드 에이전트의 범위와 법무 handoff 기준을 이해할 수 있게 하기 위해서다. |

### 구현 내용
- 업종/입력 키워드로 브랜드 profile을 분류한다.
- 현재 profile은 B2B 신뢰·성과형, 로컬 경험·재방문형, 커머스 구매설득형, B2C 사용습관형, 전문 서비스 신뢰형이다.
- 메시지 계층은 고객 문제 → 핵심 약속 → 차별 근거 → 신뢰 증거 → 행동 요청 순서로 만든다.
- 브랜드명, 슬로건, 로고 후보는 상표/IP 선행조사가 필요하므로 `legal_compliance_ip_check` handoff로 연결한다.
- AI는 현재 필수는 아니며, 향후 슬로건/카피 후보 생성과 톤 변형에 붙이는 방향이 적합하다.

### 검증 결과
```text
.venv/bin/python -m pytest backend/tests/test_assigned_domain_managers.py -q
# 58 passed
```

## 2026-05-04: Marketing GTM Content & SEO 에이전트 고도화

### 작업 요약
`marketing_gtm_content_seo`를 검색 의도, 콘텐츠 축, 4주 콘텐츠 캘린더, 랜딩 메시지를 설계하는 에이전트로 고도화했다.
업종별 플레이북을 읽어 분석 기준, 리스크, 산출물 힌트를 콘텐츠 전략에 반영하도록 했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/content_seo.py` | 콘텐츠 profile, 플레이북 선택/읽기, 검색 의도 맵, 콘텐츠 축, 캘린더, 랜딩 메시지 생성 로직을 추가했다. | 업종별 차이를 에이전트 복제가 아니라 플레이북과 profile로 흡수하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 카페와 학원 콘텐츠·SEO 테스트를 추가했다. | 플레이북 적용, 검색 의도, 랜딩 메시지, CRM handoff가 동작하는지 검증하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | `marketing_gtm_content_seo`의 역할, 플레이북 연동, 판단 흐름, AI 필요 여부를 상세화했다. | 팀원이 플레이북 기반 콘텐츠 전략 구조를 이해할 수 있게 하기 위해서다. |

### 구현 내용
- `request.active_playbooks`와 `inputs.active_playbooks`를 우선 적용하고, 없으면 `business_type`으로 플레이북을 추정한다.
- 현재 지원 profile은 SaaS, 카페/로컬, 커머스, 학원/교육, 뷰티다.
- 플레이북의 `에이전트별 분석 기준`, `주요 리스크`, `기본 산출물`을 읽어 결과에 반영한다.
- 콘텐츠 캘린더는 1주차 문제 인식, 2주차 비교/선택, 3주차 신뢰 증거, 4주차 전환 콘텐츠 흐름으로 만든다.
- 콘텐츠 유입 이후 후속 관리는 `marketing_gtm_growth_crm`으로 handoff한다.

### 검증 결과
```text
.venv/bin/python -m pytest backend/tests/test_assigned_domain_managers.py -q
# 60 passed
```

## 2026-05-04: Marketing GTM Performance Marketing 에이전트 고도화

### 작업 요약
`marketing_gtm_performance_marketing`을 광고 채널과 예산만 정리하는 수준에서 예산, CAC, 전환 이벤트, 랜딩페이지, 첫 실험 설계를 제공하는 퍼포먼스 마케팅 에이전트로 고도화했다.
최신 광고 플랫폼 정책과 단가는 아직 연결하지 않고, 재현 가능한 실험 구조와 측정 기준 중심으로 구현했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/performance_marketing.py` | 채널 profile, 예산 분배, 목표 CAC, 허용 CAC, 전환 이벤트, 랜딩 점검, 첫 실험 설계 로직을 추가했다. | 광고비를 쓰기 전 실험 단위와 측정 기준을 명확히 만들기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 로컬 방문형 광고와 B2B 리드 획득형 광고 테스트를 추가했다. | 예산/CAC 계산, 채널 분류, 전환 이벤트, 랜딩 점검 출력이 안정적으로 동작하는지 검증하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | `marketing_gtm_performance_marketing`의 역할, 판단 흐름, 반환 결과, AI/외부 출처 필요 여부를 상세화했다. | 팀원이 현재 구현 범위와 향후 광고 플랫폼 데이터 연동 지점을 이해할 수 있게 하기 위해서다. |

### 구현 내용
- 채널 profile은 검색 의도 포착형, 수요 창출·크리에이티브형, 로컬 방문 전환형, B2B 리드 획득형이다.
- 월 예산은 학습비 50%, 성과 확장비 35%, 예비비 15% 기준으로 나눈다.
- 목표 CAC와 월 예산이 있으면 필요한 전환 수를 계산한다.
- 객단가/계약금액과 이익률이 있으면 단순 허용 CAC를 계산한다.
- 전환 이벤트는 랜딩 방문, CTA 클릭, 전환 목표, 후속 품질 이벤트 흐름으로 정리한다.
- 첫 실험은 타깃 1개, 채널 1개, 메시지 2안, 랜딩 CTA 1~2개로 제한한다.
- 최신 광고 플랫폼 정보는 향후 공식 문서/외부 데이터/API 연동이 필요하다.

### 검증 결과
```text
.venv/bin/python -m pytest backend/tests/test_assigned_domain_managers.py -q
# 62 passed
```

## 2026-05-04: Marketing GTM Growth & CRM 에이전트 고도화

### 작업 요약
`marketing_gtm_growth_crm`을 퍼널, 재방문, 리뷰, 쿠폰, 알림톡/이메일 메시지 흐름을 설계하는 CRM 에이전트로 고도화했다.
개인정보/PIPA 리스크는 마케팅 도메인에서 확정하지 않고 법무 도메인의 `legal_compliance_privacy_pipa`로 handoff하도록 했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/growth_crm.py` | CRM profile, 퍼널 진단, 재방문·리뷰 루프, 쿠폰/혜택, 메시지 흐름, 개인정보/PIPA handoff 로직을 추가했다. | 콘텐츠/광고 이후 고객을 재방문·활성화·전환으로 이어가기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 로컬 카페 재방문/리뷰 케이스와 SaaS 활성화/이메일 케이스를 추가했다. | CRM profile 분류, 메시지 흐름, 개인정보/PIPA handoff가 안정적으로 동작하는지 검증하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | `marketing_gtm_growth_crm`의 역할, 판단 흐름, 개인정보/PIPA handoff 기준, AI 필요 여부를 상세화했다. | 팀원이 CRM 실행 범위와 법무 검토 경계를 이해할 수 있게 하기 위해서다. |

### 구현 내용
- CRM profile은 로컬 재방문·리뷰형, 커머스 구매·재구매형, SaaS 활성화·리텐션형, 교육 상담·재등록형, 전문 서비스 리드·추천형이다.
- 퍼널 단계, 핵심 지표, 재방문 루프, 리뷰 전략, 쿠폰/혜택, 알림톡/이메일/문자/인앱 메시지 흐름을 반환한다.
- CRM 실행 전 개인정보 수집·이용 목적, 마케팅 수신 동의, 보관 기간, 위탁 발송, 수신 거부 방법 검토가 필요함을 표시한다.
- 주 handoff는 `legal_compliance_privacy_pipa`이고, KPI 연결은 next action으로 `growth_risk_kpi_performance`를 안내한다.

### 검증 결과
```text
.venv/bin/python -m pytest backend/tests/test_assigned_domain_managers.py -q
# 64 passed
```

## 2026-05-04: Marketing GTM 수동 테스트 입력 불일치 수정

### 작업 요약
`scripts/manual_marketing_gtm_flow.py`가 모든 수동 테스트에 카페 샘플 입력을 기본으로 섞고 있어, "당구장" 질문에도 카페 브랜드/메시지가 출력되는 문제를 수정했다.
이제 기본 실행은 사용자 질문에서 최소 입력을 추정하고, 카페 샘플 입력은 `--sample-cafe` 옵션을 명시했을 때만 사용한다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `scripts/manual_marketing_gtm_flow.py` | 기본 카페 입력 자동 병합을 제거하고 질문 기반 `business_type` 추정과 `--sample-cafe` 옵션을 추가했다. | 수동 테스트 질문과 다른 샘플 입력이 섞여 결과가 왜곡되는 문제를 막기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/strategy.py` | 당구장, 포켓볼, 볼링장, 게임장을 로컬 오프라인 유형 키워드에 추가했다. | 당구장 창업을 SaaS/전문서비스가 아니라 오프라인 로컬 매장형으로 분류하기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/brand_identity.py` | 브랜드명 미입력 시 업종 기반 후보명을 생성하고, 당구장 후보명을 추가했다. | "이름 만들어줘" 요청에서 입력된 브랜드명만 정리하던 한계를 보완하기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/content_seo.py` | 당구장 등 일반 로컬 매장을 카페 플레이북이 아닌 로컬 profile로 처리하도록 분리했다. | 당구장 콘텐츠 전략에 카페 플레이북 문구가 섞이는 문제를 막기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 당구장 브랜드명 후보 생성 테스트를 추가했다. | 브랜드명 미입력 상황에서도 업종에 맞는 후보와 법무 handoff가 나오는지 검증하기 위해서다. |

### 검증 결과
```text
bash scripts/check.sh
# 71 passed
```

## 2026-05-04: Marketing GTM 로컬 시설형 업종 일반화

### 작업 요약
당구장, 독서실, 게임방처럼 구체 업종명을 계속 코드에 추가하는 방식이 부적절하다는 점을 확인하고, 로컬 시설형 업종을 접미사 기반 휴리스틱으로 일반화했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `scripts/manual_marketing_gtm_flow.py` | `BUSINESS_TYPE_KEYWORDS`를 제거하고 `X 창업`, `X 오픈`, `X 열...` 패턴에서 `business_type`을 추출하도록 변경했다. | 특정 업종명을 계속 하드코딩하지 않기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/strategy.py` | `장/방/점/샵/관/실/원/센터/클럽/라운지`로 끝나는 업종을 로컬 오프라인 사업으로 보는 휴리스틱을 추가했다. | 독서실, 게임방, 미용실, 학원 같은 공간형 업종을 일반적으로 처리하기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/brand_identity.py` | 같은 로컬 시설형 휴리스틱과 접미사 제거 기반 브랜드명 후보 생성을 적용했다. | 업종별 브랜드명 후보를 개별 하드코딩하지 않기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/content_seo.py` | 같은 로컬 시설형 휴리스틱을 콘텐츠 profile 선택에도 적용했다. | 카페 플레이북으로 억지 매핑하지 않고 일반 로컬 profile을 쓰기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 독서실이 로컬 오프라인 전략과 로컬 브랜드 profile로 분류되는 테스트를 추가했다. | 일반화된 휴리스틱이 당구장 외 업종에도 작동하는지 검증하기 위해서다. |

### 검증 결과
```text
.venv/bin/python -m pytest backend/tests/test_assigned_domain_managers.py -q
# 67 passed
```

## 2026-05-04: Brand Identity placeholder 제거와 LLM 생성 보강

### 작업 요약
브랜드명 생성 요청에서 접미사 템플릿만 반복되고, 입력이 부족할 때 `타깃 고객 미정`, `차별점 미정` 같은 내부 placeholder가 사용자 응답에 그대로 노출되는 문제를 수정했다.
`use_llm=True`일 때 Brand Identity 에이전트가 브랜드명 후보, 추천 이름, 포지셔닝, 한 문장 소개, 메시지 계층을 LLM으로 생성하도록 보강했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/subagents/marketing_gtm/brand_identity.py` | LLM 기반 브랜드 생성, JSON 파싱, fallback 문장 정리, placeholder 제거, `숍` 로컬 시설형 처리 추가. | 네이밍/브랜드 메시지 요청은 규칙 템플릿만으로 제품 수준의 답변을 만들기 어렵기 때문이다. |
| `scripts/manual_marketing_gtm_flow.py` | `--llm-route` 사용 시 서브에이전트 입력에도 `use_llm=True`를 전달한다. | 사용자가 LLM 기반 테스트를 실행했을 때 라우팅뿐 아니라 생성 품질도 LLM을 쓰도록 하기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/strategy.py` | `숍` 접미사를 로컬 오프라인 휴리스틱에 추가했다. | 가챠숍 같은 로컬 리테일형 업종을 전문 서비스로 오분류하지 않기 위해서다. |
| `backend/app/agents/subagents/marketing_gtm/content_seo.py` | `숍` 접미사를 로컬 콘텐츠 profile 휴리스틱에 추가했다. | 로컬 리테일형 콘텐츠 전략을 일반 로컬 profile로 처리하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 가챠숍 placeholder 제거 테스트와 LLM 생성 테스트를 추가했다. | 브랜드명 미입력 상황에서도 사용자에게 말이 되는 결과가 나오는지 검증하기 위해서다. |
| `docs/assigned-agent-detail-spec.md` | Brand Identity의 AI 필요 여부 설명을 갱신했다. | 네이밍/브랜드 메시지 생성은 LLM 활용이 실질적으로 필요하다는 점을 문서화하기 위해서다. |

### 검증 결과
```text
.venv/bin/python -m pytest backend/tests/test_assigned_domain_managers.py -q
# 69 passed
```

## 2026-05-04: Brand Identity 업종 추출 표현 확장

### 작업 요약
`코인노래방을 하고 싶은데 이름이 뭐가 좋을까?`처럼 `창업`, `오픈`이 없는 질문에서 업종을 추출하지 못해 LLM이 전문서비스/컨설팅 브랜드를 생성하는 문제를 수정했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `scripts/manual_marketing_gtm_flow.py` | `하고 싶`, `하려`, `할 건` 패턴에서도 `business_type`을 추출하고, `user_message`를 서브에이전트 입력에 전달하도록 했다. | 자연어 창업 문의가 항상 `창업`이라는 단어를 쓰지 않기 때문이다. |
| `backend/app/agents/subagents/marketing_gtm/brand_identity.py` | `user_message`에서 business_type을 fallback 추출하고, LLM prompt에 사용자 원문과 업종 불일치 금지 조건을 추가했다. | LLM이 업종과 무관한 컨설팅/SaaS식 이름을 생성하지 않도록 하기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 코인노래방 문장에서 업종을 추출해 LLM prompt에 반영하는 테스트를 추가했다. | 같은 유형의 오분류가 재발하지 않도록 하기 위해서다. |

### 검증 결과
```text
bash scripts/check.sh
# 76 passed
```

## 2026-05-04: Marketing GTM 도메인 밖 질문 라우팅 방지

### 작업 요약
`오늘 저녁 메뉴 추천해줘`처럼 마케팅·브랜드·GTM 도메인과 무관한 질문이 들어왔을 때, 수동 스크립트의 `stage`, `user_message`, `use_llm` 같은 공통 입력 때문에 `marketing_gtm_strategy`, `marketing_gtm_brand_identity`가 잘못 선택되는 문제를 수정했다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/domain_managers/marketing_gtm.py` | 라우팅 점수 계산에서 `stage`, `user_message`, `use_llm`, `project_id`, `request_id` 같은 메타 입력을 제외했다. 매칭이 없으면 빈 `selected_agents`를 반환하도록 했다. | 도메인 밖 질문에 억지로 기본 GTM Strategy를 호출하지 않기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 도메인 밖 질문의 규칙 라우팅과 LLM 라우팅 빈 선택 테스트를 추가했다. | 관련 없는 질문이 서브에이전트로 잘못 전달되지 않도록 회귀 방지하기 위해서다. |

### 검증 결과
```text
bash scripts/check.sh
# 78 passed
```

## 2026-05-04: People Labor 도메인 밖 질문 라우팅 방지

### 작업 요약
`people_labor` 도메인 매니저에도 `marketing_gtm`과 같은 도메인 밖 질문 방지 정책을 적용했다.
매칭되는 키워드나 의미 있는 입력 필드가 없으면 기본 `people_labor_org_jd`를 호출하지 않고 빈 `selected_agents`를 반환한다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `backend/app/agents/domain_managers/people_labor.py` | 라우팅 점수 계산에서 `stage`, `user_message`, `use_llm`, `project_id`, `request_id` 같은 메타 입력을 제외했다. 매칭이 없으면 빈 `selected_agents`를 반환하고, LLM이 빈 배열을 반환해도 정상 계획으로 처리한다. | 도메인 밖 질문에 조직설계 에이전트를 억지로 호출하지 않기 위해서다. |
| `backend/tests/test_assigned_domain_managers.py` | 인력·조직·노무 도메인 밖 질문의 규칙 라우팅과 LLM 라우팅 빈 선택 테스트를 추가했다. | 관련 없는 질문이 서브에이전트로 잘못 전달되지 않도록 회귀 방지하기 위해서다. |

### 검증 결과
```text
bash scripts/check.sh
# 80 passed
```

## 2026-05-04: People Labor 수동 플로우 테스트 스크립트 추가

### 작업 요약
사용자가 직접 질문을 바꿔가며 `people_labor` 도메인 매니저의 라우팅 계획, 선택된 서브에이전트 실행, 수동 취합 요약을 확인할 수 있는 스크립트를 추가했다.
이 스크립트는 정식 API나 오케스트레이터 연결 전, 도메인 매니저와 서브에이전트가 어떤 흐름으로 동작하는지 확인하기 위한 개발자용 수동 테스트 도구다.

### 수정한 파일과 사유

| 파일 | 수정 내용 | 사유 |
|---|---|---|
| `scripts/manual_people_labor_flow.py` | 사용자 질문을 인자로 받아 `PeopleLaborManager.plan_subagents()` 실행, 선택된 서브에이전트 순차 실행, 핵심 findings/risks/next_actions와 수동 취합 요약을 출력하는 스크립트를 추가했다. | 프론트/오케스트레이터 없이도 사람이 직접 도메인 매니저 흐름을 테스트할 수 있게 하기 위해서다. |
| `backend/app/agents/domain_managers/people_labor.py` | HR Compliance는 명시적 근로자성/프리랜서/외주 키워드가 없으면 입력 필드 매칭만으로 과잉 선택되지 않도록 라우팅 점수를 조정했다. | 수동 테스트 기본 입력에 근로자성 필드가 포함되어 있어 일반 알바 질문에도 HR Compliance가 불필요하게 호출되는 문제를 줄이기 위해서다. |

### 사용 예시
```text
PYTHONPATH=backend .venv/bin/python scripts/manual_people_labor_flow.py "빵집 창업하려는데 사람은 몇 명 필요하고 알바 계약이랑 4대보험은 어떻게 해야 해?"
```

LLM 라우팅과 서브에이전트 LLM 모드를 함께 확인하려면:
```text
PYTHONPATH=backend .venv/bin/python scripts/manual_people_labor_flow.py --llm-route --agent-llm "유튜버인데 영상 편집자를 프리랜서로 써도 되는지 궁금해"
```

### 검증 결과
```text
bash scripts/check.sh
# 모든 검사 통과
# 55 passed
```
