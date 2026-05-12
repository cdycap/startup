# 현재 유효한 결정

## 결정 목록

- 날짜: 2026-04-29
  주제: 문서 역할 분리
  결정: `docs/agent-*`와 `playbooks/*`는 앱 설계 문서로 유지하고, `.agents/*`는 Codex 작업 규칙과 요약 컨텍스트로 사용한다.
  이유: 제품 설계와 AI 코딩 작업 규칙을 분리해야 문서가 비대해지지 않고 유지보수가 쉽다.
  영향: Codex는 `.agents/context/*`를 먼저 읽고 세부 설계가 필요할 때 `docs/agent-*`를 참조한다.
  재검토 조건: 앱이 실제 런타임에서 MD를 직접 읽는 구조로 바뀔 때.

- 날짜: 2026-04-29
  주제: 기본 에이전트 구현 범위
  결정: 12개 도메인 매니저와 58개 서브에이전트를 기본 구현 범위로 둔다.
  이유: 39개는 제품 핵심안으로 적절하지만, 기존 58개 로드맵을 처음부터 구현 목표로 삼기로 했다.
  영향: 새 에이전트 추가 전 `docs/agent-registry.md`의 58개 안에 흡수 가능한지 먼저 판단한다.
  재검토 조건: MVP 구현 후 실제 사용자 흐름에서 과분해 또는 누락이 확인될 때.

- 날짜: 2026-04-30
  주제: 공동 개발 기본 체계
  결정: 총괄 1명과 도메인 개발자 7명이 같은 백엔드 실행 골격 위에서 개발한다. 총괄은 오케스트레이터, 공통 계약, 레지스트리, runner, 공통 테스트를 관리하고 도메인 개발자는 담당 매니저와 서브에이전트를 구현한다.
  이유: 여러 명이 SSH로 같은 서버에 접속해 작업할 때 공통 계약과 실행 경로가 없으면 도메인별 구현이 서로 호환되지 않을 수 있다.
  영향: 도메인 개발자는 `docs/team-common-brief.md`와 `backend/tests/agent_contract_assertions.py`를 기준으로 구현과 테스트를 작성한다.
  재검토 조건: 실제 분담 후 충돌이 잦거나 도메인별 runner 등록 방식이 병목이 될 때.

- 날짜: 2026-04-30
  주제: 첫 백엔드 실행 골격
  결정: FastAPI 기반 API 골격, 12개/58개 레지스트리, 규칙 기반 오케스트레이터 MVP, `/api/agents/run` 실행 디스패처, `market_validation_problem_discovery` 샘플 도메인을 우선 구현했다.
  이유: 도메인 개발자가 독립적으로 구현하면서도 오케스트레이터와 계약 응답을 함께 테스트할 수 있는 기준점이 필요하다.
  영향: 새 도메인 매니저는 `DomainAgent`를 상속하고 `runner.py`에 등록한 뒤 `/api/agents/run`과 pytest로 검증한다.
  재검토 조건: LLM 호출, DB 저장, 비동기 실행 큐가 붙으면서 현재 동기 실행 방식이 부족해질 때.

- 날짜: 2026-04-30
  주제: 서브에이전트 공식 영문 ID
  결정: 번호형 ID(`market_validation_01`) 대신 의미형 공식 영문 ID(`market_validation_problem_discovery`)를 사용한다.
  이유: 여러 도메인 개발자가 동시에 작업할 때 번호형 ID는 의미 파악이 어렵고 임의 이름 생성으로 이어질 수 있다.
  영향: 서브에이전트 ID는 `backend/app/agents/registry.py`와 `docs/agent-registry.md`에 정의된 값만 사용한다.
  재검토 조건: 외부 API 공개 전 URL/JSON ID 네이밍 정책을 다시 확정할 때.

- 날짜: 2026-04-30
  주제: 공식 서브에이전트 ID 반영 완료
  결정: 12개 도메인 매니저와 58개 서브에이전트 전체에 공식 영문 ID를 부여하고, 코드와 문서의 샘플 ID를 새 체계로 맞췄다.
  이유: 도메인 개발자 7명과 총괄자가 같은 레지스트리를 기준으로 개발해야 하며, 서브에이전트 ID를 각자 만들면 테스트, 오케스트레이션, API 계약이 흔들린다.
  영향: `backend/app/agents/registry.py`가 코드 기준 소스이고, `docs/agent-registry.md`가 문서 기준 목록이다. 도메인 매니저 구현의 `supported_agent_ids`, `implemented_agent_ids`, 샘플 요청, 프론트 기본 선택값, 테스트는 이 공식 ID를 따른다.
  검증: `.venv` 기준 `bash scripts/check.sh` 통과, 백엔드 테스트 6개 통과, `frontend`의 `npm run build` 통과.
  재검토 조건: 58개 범위 밖의 신규 서브에이전트가 필요해지면 먼저 `docs/agent-registry.md`와 `backend/app/agents/registry.py`에 공식 ID를 추가하고 총괄 검토 후 구현한다.

- 날짜: 2026-04-30
  주제: 오케스트레이터와 도메인 매니저 책임 분리
  결정: 오케스트레이터는 사용자 입력을 분석해 도메인 매니저만 선택하고, 서브에이전트 선택과 순서는 각 도메인 매니저의 `plan_subagents()`가 결정한다.
  이유: 7명의 도메인 개발자가 각자 매니저 내부 정책을 구현해야 하므로, 총괄 오케스트레이터가 58개 서브에이전트를 직접 고르면 책임 경계가 흐려진다.
  영향: `/api/agents/orchestrate` 응답은 `selected_manager_ids`, `manager_plans`, `tasks`를 반환한다. 미구현 매니저는 선택될 수 있지만 `selected_subagents`는 비어 있고, 매니저 파일이 구현되면 그때 실제 서브에이전트 계획을 반환한다.
  검증: `.venv` 기준 `bash scripts/check.sh` 통과, `frontend`의 `npm run build` 통과.
  재검토 조건: 여러 도메인 매니저 결과를 순차 실행하고 다음 매니저 입력으로 넘기는 실행 엔진을 붙일 때.

- 날짜: 2026-04-30
  주제: 입력 분석기 분리 필요
  결정: 현재 `backend/app/agents/orchestrator.py` 안의 `detect_business_type`, `detect_stage`, `detect_region` 하드코딩은 장기 구조가 아니라 임시 fallback으로 본다. 실제 구현 단계에서는 자연어 입력을 구조화하는 `input_analyzer` 계층을 분리해야 한다.
  이유: 업종, 창업 단계, 지역을 오케스트레이터 내부 키워드 목록으로 판별하면 지원 범위가 고정되고, 목록 밖의 업종/지역/표현을 놓치기 쉽다. 오케스트레이터는 구조화된 창업 컨텍스트를 바탕으로 매니저를 선택하는 역할에 집중해야 한다.
  영향: 향후 흐름은 `사용자 입력 -> input_analyzer(LLM + 규칙 fallback) -> 구조화 context -> orchestrator -> domain manager plan_subagents()`로 간다.
  권장 산출물: `backend/app/agents/input_analyzer.py`, 입력 분석 스키마, LLM JSON 추출 프롬프트, 규칙 기반 fallback, 관련 테스트.
  재검토 조건: 오케스트레이션을 목업이 아니라 실제 서비스 흐름으로 확장할 때 최우선으로 검토한다.

- 날짜: 2026-04-30
  주제: 입력 분석기와 오케스트레이션 실행 엔진 v1
  결정: `backend/app/agents/input_analyzer.py`와 `backend/app/agents/orchestration_engine.py`를 추가했다. 채팅 콘솔은 `/api/agents/orchestration/run`을 호출해 입력 분석, 매니저 선택, 매니저별 `plan_subagents()`, 구현된 서브에이전트 실행, 미구현 step skip, 로그 반환을 수행한다.
  이유: 총괄자는 도메인 개발자 파일이 들어오기 전에도 전체 실행 경로를 검증해야 하며, 구현된 에이전트와 미구현 에이전트를 같은 실행 결과에서 구분해야 한다.
  영향: `/api/agents/orchestrate`는 계획 확인용으로 유지하고, 실제 콘솔 실행은 `/api/agents/orchestration/run`을 사용한다. 입력 분석기는 기본적으로 LLM JSON 추출을 시도하고 실패하면 fallback을 사용한다.
  검증: `.venv` 기준 `bash scripts/check.sh` 통과, 백엔드 테스트 7개 통과, `frontend`의 `npm run build` 통과.
  재검토 조건: 도메인 매니저 결과를 다음 매니저 입력으로 넘기는 순차 실행/결과 합성 정책을 붙일 때.

- 날짜: 2026-04-30
  주제: LLM 우선 입력 분석과 도메인 매니저 선택
  결정: `input_analyzer`는 기본적으로 LLM 분석을 먼저 시도하고 실패하면 규칙 fallback을 사용한다. `backend/app/agents/manager_selector.py`를 추가해 오케스트레이터가 12개 공식 도메인 매니저 중 필요한 매니저를 LLM 우선으로 선택하고, 실패하면 기존 규칙 선택으로 돌아간다.
  이유: 고정 규칙만 사용하면 카페 검증처럼 비슷한 질문에서 같은 매니저만 반복 선택되고, 금융·정책자금·채용·마케팅처럼 사용자의 의도에 따라 달라져야 하는 매니저 선택이 제한된다.
  영향: 콘솔의 `/api/agents/orchestration/run` 요청은 `context.use_llm_input_analysis=true`, `context.use_llm_manager_selection=true`를 보낸다. 공통 테스트도 실제 LLM 호출을 포함해 입력 분석과 매니저 선택이 동작하는지 확인한다. 오케스트레이터는 여전히 서브에이전트를 직접 고르지 않고, 선택된 도메인 매니저의 `plan_subagents()`가 서브에이전트 순서를 정한다.
  검증: `.venv` 기준 `bash scripts/check.sh` 통과, 백엔드 테스트 10개 통과, `frontend`의 `npm run build` 통과.
  재검토 조건: 매니저 선택 결과를 사용자에게 확인받는 승인 단계, 또는 매니저별 선행/후행 의존성 정책이 필요해질 때.

- 날짜: 2026-04-30
  주제: 도메인 매니저 라우팅 후속 방향
  결정: 장기적으로 매니저 선택은 LLM 단독 결정이나 완전 수동 선택이 아니라 `점수 기반 추천 + 후보 분리 + 사용자 확인` 구조로 개선한다.
  이유: LLM은 질문 의도를 넓게 이해할 수 있지만 항상 정확하지 않고, 사용자가 12개 도메인 매니저를 매번 수동으로 고르는 방식도 운영 부담이 크다. 규칙 점수, LLM 점수, 매니저별 routing profile을 합산하면 추천 품질과 설명 가능성을 동시에 높일 수 있다.
  영향: 후속 구현에서는 12개 매니저마다 `routing_profile`을 두고, `manager_selector`가 `auto_selected`, `candidate`, `excluded`를 나누어 반환하도록 확장한다. UI는 자동 선택 매니저를 기본 체크하고 후보 매니저는 사용자가 켜거나 끌 수 있게 한다. 법무·세무·금융·인허가·노무 같은 고위험 도메인은 점수가 낮아도 후보 이상으로 올리는 정책을 둔다.
  권장 산출물: 매니저별 routing profile, 점수 산식, threshold 정책, 후보 확인 UI, `manager_scores`/`candidate_manager_ids` API 응답 확장, 관련 테스트.
  재검토 조건: 실제 사용자 질문에서 매니저 과선택/누락 사례가 쌓이거나, 도메인 매니저 구현이 늘어나 오케스트레이션 비용과 실행 시간이 문제될 때.

- 날짜: 2026-04-30
  주제: 라우팅 프로파일 파일 분리와 점수 기반 선택 v1
  결정: 매니저 선택 기준은 `backend/app/agents/manager_routing_profiles.py`, 서브에이전트 선택 기준은 `backend/app/agents/subagent_routing_profiles/{manager_id}.py`로 분리한다. `manager_selector.py`는 규칙 점수, routing profile 점수, LLM 점수, 위험 보정을 합산해 자동 선택/후보/제외를 반환하고, `subagent_selector.py`는 도메인 매니저 내부 서브에이전트 선택 공통 유틸로 사용한다.
  이유: 도메인 매니저 실행 파일과 서브에이전트 실행 파일은 각각 `domain_managers/`, `subagents/`에 두고, 선택 기준 데이터도 도메인별 파일로 분리해야 7개 도메인 개발자가 서로의 파일을 덜 건드리며 작업할 수 있다.
  영향: `/api/agents/orchestrate` 응답에 `candidate_manager_ids`, `excluded_manager_ids`, `manager_scores`, `manager_routing`이 추가된다. 샘플 `market_validation` 매니저의 `plan_subagents()`는 하드코딩 대신 `subagent_selector`를 사용한다.
  재검토 조건: 후보 매니저를 사용자가 켜고 끄는 UI와 매니저 간 의존성/순서 정책을 실제 실행 엔진에 연결할 때.

- 날짜: 2026-05-07
  주제: 매니저 간 핸드오프와 wave 기반 실행 정책 v1
  결정: `backend/app/agents/manager_dependency_graph.py`를 추가하고, `orchestration_engine`이 선택된 매니저들을 토폴로지 정렬 wave 단위로 실행하도록 변경했다. wave 안은 병렬, wave 간은 순차다. 다음 wave의 서브에이전트 입력에는 `previous_manager_results`(직접 의존하는 upstream 매니저들의 step 결과 요약)와 `upstream_handoffs`(upstream의 `AgentHandoff` 모음)가 자동 주입된다. `MANAGER_DEPENDENCIES`는 비어 있는 상태로 도입했기 때문에 기존 동작과 100% 동일하다.
  이유: 도메인 매니저들이 같은 사용자 입력만 보고 독립적으로 실행하면 매니저 간 결과를 누적해 만드는 컨설팅이 불가능하다. 핸드오프 스키마(`AgentHandoff`)와 JSON 계약(`06-subagent-to-manager.jsonc`, `07-manager-to-orchestrator.jsonc`)은 이미 마련되어 있었으나 실행 엔진이 이를 사용하지 않고 있었다. 도메인 개발자 7명의 파일을 강제로 수정하지 않기 위해 의존성 선언과 결과 전달은 모두 총괄 영역에만 추가하고, 도메인 매니저는 `inputs.get("previous_manager_results", {})`로 자발적으로 활용하도록 했다.
  영향: 신규 파일 `manager_dependency_graph.py`, 신규 테스트 `backend/tests/test_manager_handoff.py`, 신규 가이드 `docs/operations/manager-handoff-guide.md`. `orchestration_engine.py`는 wave 실행과 핸드오프 컨텍스트 주입을 담당하는 형태로 확장됐다. 도메인 매니저, 서브에이전트, 서브에이전트 라우팅 프로파일은 수정하지 않았다. `AgentRunRequest`/`AgentRunResponse` 계약은 변경 없음.
  검증: 단위 테스트 `test_manager_handoff.py` 작성 완료(LLM 호출 없음). 사용자 승인 후 `python -m compileall -q backend/app backend/tests`와 `python -m pytest -q backend/tests`를 실행한다.
  재검토 조건: 실제 의존성을 등록해 실행 시간이나 결과 품질에 영향을 측정할 수 있게 되었을 때, 또는 앞 wave 실패 시 downstream 차단/대체 정책이 필요해질 때.

- 날짜: 2026-05-07
  주제: 9개 매니저 등록 + 의존성 stub 보강
  결정: `runner.py`의 `_MANAGERS`에 `market_validation`, `trade_area_location`, `legal_compliance`, `finance_tax`, `people_labor`, `marketing_gtm`, `operations_it`, `growth_risk`, `document_report` 9개 매니저를 등록했다. 팀원이 만든 매니저 파일 일부는 누락된 의존성을 import 시도해 부팅을 막아서, `backend/app/playbooks/runtime.py`(`summarize_playbook_context`, `format_playbook_context_detail` stub)와 `backend/app/tools/trade_area_tool.py`(`enrich_trade_area_inputs` stub)를 임시로 만들었다.
  이유: 도메인 매니저들이 점차 들어오는 시점에 한 매니저 의존성 누락이 백엔드 전체 부팅을 막는 사고가 반복됐다. 정식 구현이 들어오기 전까지 stub으로 부팅·테스트 흐름을 끊지 않게 한다.
  영향: 9개 매니저 + 36~37개 서브에이전트가 implementation_status="implemented"로 노출된다. 팀원이 정식 헬퍼를 보내면 stub 파일을 그대로 교체하면 된다.
  재검토 조건: stub이 실제 동작에 영향을 주거나, 외부 API 키(KAKAO_MAP, 공공데이터 등)가 들어와 실데이터로 전환할 때.

- 날짜: 2026-05-07
  주제: 오케스트레이션 결과 자동 보관
  결정: `run_orchestration` 응답 직전에 `services/orchestration_archive.archive_run`이 호출되어 `storage/reports/<UTC_TIMESTAMP>_<run_id>.json` 형태로 1회 실행 = 1파일을 영구 저장한다. 실행 보류(`requires_input`) 응답은 저장하지 않는다. 저장 실패는 응답에 영향을 주지 않도록 모든 예외를 흡수한다.
  이유: 메모리 ring buffer만으로는 백엔드 재시작 시 로그가 사라지고, 종합 분석/리포트의 입력 자료로 재사용하기도 어렵다. 한 실행 = 한 파일이면 grep, jq, 통계 분석에 친화적이다.
  영향: 신규 파일 `backend/app/services/orchestration_archive.py`. `backend/app/core/config.py`에 `report_storage_path` 설정 추가. `orchestration_engine`이 응답 직전 archive_run 호출 + 저장 경로를 push_run_log로 기록한다. `.env`의 `REPORT_STORAGE_PATH`를 따른다(기본 `./storage/reports`).
  검증: 실제 호출 후 `storage/reports/`에 35KB 안팎의 JSON 파일 생성 확인. plan/steps/logs 모두 포함.
  재검토 조건: 디스크 사용량이 폭주할 때. 보존 기간 정책이 필요해지면 별도 청소 작업 추가.

- 날짜: 2026-05-07
  주제: 실행 로그 인프라 v1 (P1+P2+P3+P4)
  결정: `OrchestrationRunLog`에 `category`, `payload`, `duration_ms`, `timestamp` 옵션 필드를 추가했다. `backend/app/core/runtime_logs.py`에서 ContextVar 기반 collector + 시스템 ring buffer + Python logging handler를 통합 관리한다. `backend/app/log/runtime-YYYY-MM-DD.{log,jsonl}` 일자별 자동 로테이션으로 모든 로그를 영구 보존한다. `GET /api/logs/system?since=` 엔드포인트로 프론트 폴링이 가능하다. 프론트 LogViewer는 카테고리 필터 chips, 검색, 자동 스크롤 토글, 페이로드 펼치기, 복사·접기 sticky 툴바, JSON 내보내기를 갖춘다.
  이유: LLM 요청/응답 페이로드, 매니저 입출력 JSON을 한 화면에서 추적·검색·다운로드할 수 있어야 디버깅과 회고가 가능하다. 특히 LLM 호출 prompt를 보지 못하면 결과 품질을 검증할 수 없다.
  영향: `llm_client.py`가 LLM 호출 시작/종료 시 페이로드와 duration을 push_run_log한다. `orchestration_engine.py`는 ContextVar 기반으로 매니저 입출력을 모두 push_run_log로 통일했다. `routes_logs.py` 신규. 프론트 `App.tsx`에 LogEntry 타입 확장, 자동 폴링 useEffect, LogRow 컴포넌트가 추가됐다. SSE/WebSocket 실시간 스트리밍은 P5로 미뤘다.
  검증: 컴파일·테스트 통과, runtime-2026-05-07.log/jsonl 자동 생성 확인.
  재검토 조건: 페이로드가 너무 커서 디스크/메모리 부담이 될 때. 또는 사용자가 실시간성을 강하게 요구할 때 P5(SSE/WebSocket)로 확장.

- 날짜: 2026-05-07
  주제: 결과 탭 분리 + 종합 보고서 UI v1
  결정: 중앙 패널을 `[흐름] [결과(N)]` 두 탭으로 분할했다. 결과 탭은 좌측 매니저 리스트 + 우측 상세의 2단 레이아웃이며, 매니저 결과는 기존 `AgentResult` 컴포넌트를 재사용한다. 매니저 안 여러 서브에이전트는 칩으로 전환한다. 흐름 탭의 매니저/서브에이전트 노드를 클릭하면 결과 탭으로 자동 점프 + 그 항목 자동 선택된다.
  이유: 매니저 응답을 실행 로그에 묻어두지 않고 단독 패널로 분리해야 사용자가 결과를 빠르게 비교·소비할 수 있다. 흐름과 결과 사이의 점프가 없으면 작업 흐름이 끊긴다.
  영향: 프론트 `App.tsx`에 `CenterPane`, `ResultsPanel`, `SynthesisPanel`, `ResultDetail` 컴포넌트 신규. `FlowNode`에 `onClick` 인자 추가. P4(전체 다운로드 버튼)는 별도 단계로 미뤘다.
  재검토 조건: 매니저 수가 많아져 좌측 리스트 가독성이 떨어질 때(가상 스크롤/그룹화 도입), 또는 결과 비교 기능(매니저 간 diff 등) 요구가 들어올 때.

- 날짜: 2026-05-07
  주제: common_ops 종합 매니저 도입(B 단계) + Scorecard 4축 정리
  결정: `common_ops_final_synthesis` 서브에이전트를 신규 등록(58→59 서브에이전트)해서 다른 매니저 결과를 종합 진단·점수표·체크리스트로 가공한다. `MANAGER_DEPENDENCIES`에 common_ops가 11개 매니저에 의존하도록 등록해 토폴로지 정렬이 자동으로 마지막 wave에 배치한다. `AgentRunResponse`에 `synthesis: dict | None = None` 옵션 필드를 추가했다. Scorecard는 임의 휴리스틱 5축(자금조달·실행난이도 포함)을 정리해 표준 필드 기반 4축(타당성/안전성/데이터신뢰도/분석완성도)으로 단순화했다. 모든 축은 0~1 정규화 + "높을수록 좋음" 방향이다. 도메인 점수가 매니저별 응답에 들어오면 그때 산식을 재계산한다(B+C 단계).
  이유: 오케스트레이터의 책임을 "스케줄링 + 데이터 전달"로 가볍게 두고, 종합 분석은 도메인 매니저(common_ops)에 위임해야 단일 책임 원칙에 맞고 향후 확장이 자연스럽다. trade_area_location 가이드의 `market_report` 패턴(8 탭 + Coverage + Diagnosis 등)을 매니저 단위로 스케일업해서 차용했다.
  영향: 신규 파일 `backend/app/agents/subagents/common_ops/__init__.py`, `final_synthesis.py`, `domain_managers/common_ops.py`. `registry.py`, `subagent_routing_profiles/common_ops.py`, `runner.py`, `manager_dependency_graph.py`, `agent_contract.py` 갱신. 프론트 `App.tsx`에 `SynthesisPanel` + 9개 섹션 + 커스텀 instant tooltip. CSS 280줄 추가. 테스트 일부에 `dependencies={}` 명시 필요해서 갱신.
  검증: 컴파일·테스트 21개 통과, 실제 호출 시 4축 scorecard·manager_tabs·data_coverage·checklist 모두 채워지는 것 확인.
  재검토 조건: 매니저들이 자기 응답에 `domain_score` 같은 도메인 특화 필드를 채우기 시작하면 Scorecard 산식을 그 필드로 교체(C 단계).

- 날짜: 2026-05-07
  주제: LLM provider 토글(OpenAI/Ollama)과 .env 자동 로드
  결정: 기본 LLM provider는 OpenAI(`gpt-4o-mini`)로 변경하고, 사용자가 UI 헤더에서 OpenAI/Ollama를 토글할 수 있게 했다. 환경변수는 provider별로 분리해 관리한다(`OPENAI_BASE_URL/MODEL/API_KEY`, `OLLAMA_BASE_URL/MODEL/API_KEY`). `LLM_PROVIDER` 환경변수가 시스템 디폴트, 클라이언트가 보내는 `context.llm_provider`가 런타임 override다. `backend/app/core/config.py`에 `python-dotenv`로 프로젝트 루트의 `.env`를 자동 로드하도록 했다(uvicorn 실행 시점에 환경변수가 자동 주입된다).
  이유: Ollama만 단일 사용 시 응답 안정성·품질 편차가 컸고, 클라우드 API와 사내 모델을 상황에 따라 골라 쓰는 운영 패턴이 자연스럽다. 또한 .env를 명시적으로 source하지 않은 채 uvicorn이 실행되는 경우 환경변수가 비어 있어 LLM 호출이 실패하던 문제를 동시에 해결한다.
  영향: `backend/app/core/config.py`에 `LLMProfile`/`get_llm_profile()` 추가, `backend/app/services/llm_client.py`가 `complete(provider=...)` 인자 지원. `backend/app/agents/input_analyzer.py`, `manager_selector.py`, `domain_managers/market_validation.py`가 `context.llm_provider` 또는 `inputs.llm_provider`를 LLM 클라이언트에 전달. 프론트엔드 `App.tsx`에 `LLMProviderToggle` 컴포넌트 추가, `runOrchestration`/`executeOrchestration`이 `context.llm_provider`를 전달. 도메인 매니저/서브에이전트 파일은 수정하지 않았다.
  검증: OpenAI 호출(`gpt-4o-mini`) 200 OK, Ollama 호출(`gemma4:26b`) 200 OK, 프론트 헤더 토글 OpenAI 기본 활성 확인. 백엔드 `pytest -q backend/tests/test_manager_handoff.py` 21개 통과.
  재검토 조건: 모델 비용/지연이 문제될 때, 또는 Anthropic·Google 등 추가 provider가 필요해질 때.

- 날짜: 2026-05-07
  주제: Transitive upstream 자동 포함과 사용자 토글 UI v1
  결정: 매니저 선택 시 의존성 그래프를 따라 upstream을 자동으로 추가하는 `expand_with_upstream_dependencies()`를 도입하고, 사용자가 UI에서 매니저를 토글해 최종 실행 매니저를 결정할 수 있게 했다. `OrchestrateRequest`/`OrchestrationRunRequest`에 `manager_id_overrides: list[str] | None`을 추가했고, `ManagerSelectionResult`에 `auto_included_manager_ids`, `inclusion_reasons`, `user_selected_manager_ids` 필드를 더했다. 사용자가 override를 보내면 자동 확장을 건너뛰고 그대로 존중하되, 누락된 upstream은 `routing.unmet_upstream_managers`와 notes에 경고로 표시한다. 프론트엔드는 2페이즈 흐름(분석 → 검토 → 실행)으로 동작하며, 중앙 패널에 4그룹(자동 선택 / 의존성 자동 추가 / 후보 / 제외) 토글 UI를 노출한다.
  이유: 의존성 그래프 도입 후 downstream만 선택되고 upstream이 빠지는 케이스가 발생하면 `previous_manager_results`가 비어 있어 컨설팅이 흐트러진다. 동시에 사용자가 모든 결정에 개입할 권리도 보장해야 한다. "자동 안전 + 사용자 통제 둘 다"를 만족하는 구조로 정착했다.
  영향: 신규 함수와 필드는 모두 총괄 영역(`manager_dependency_graph.py`, `manager_selector.py`, `orchestrator.py`, 두 스키마 파일, 프론트엔드 `App.tsx`/`styles.css`)에만 추가됐다. 도메인 매니저·서브에이전트·서브에이전트 라우팅 프로파일은 수정하지 않았다. 기존 단일 페이즈 호출(`execute=true`, `manager_id_overrides=null`) 호환성도 유지된다.
  검증: 백엔드 `pytest -q backend/tests` 35개 통과, 프론트엔드 `npm run build` 성공, 브라우저 E2E에서 분석→7개 매니저 자동 선택 패널 표시→실행 버튼 활성화까지 확인.
  재검토 조건: 사용자가 upstream을 끄고 downstream만 실행하는 패턴이 자주 나타날 때 정책(경고만/차단/자동 재포함) 재결정. 또는 candidate 매니저 추천을 자동 추가까지 확장할지 결정할 때.

- 날짜: 2026-05-08
  주제: AgentRunResponse.artifacts 정식 도입과 trade_area_report 풀스택 파이프라인 완성
  결정: 공통 응답 계약 `AgentRunResponse`에 선택 확장 필드 `artifacts: dict[str, Any] = Field(default_factory=dict)`를 정식 추가했다. 도메인별 구조화 산출물(예: `artifacts.trade_area_report`, 매니저 aggregate의 `artifacts.subagent_artifacts`)을 표준 계약으로 보존한다. 프런트엔드에는 `TradeAreaReport` 타입과 `TradeAreaReportPanel` 컴포넌트를 추가해 분석영역·확보 metrics·미확보 metrics·해석·경고를 표/칩 UI로 렌더링한다. JSON 계약 문서(`docs/agent-contract.md`, `docs/operations/json-contracts/06-subagent-to-manager.jsonc`, `07-manager-to-orchestrator.jsonc`)도 동기화했다.
  이유: 도메인 개발자(상권)는 `trade_area_analysis.py:305`에서 `artifacts={"trade_area_report": ...}`로 풍부한 페이로드(분석영역 4단계, metrics 26개, tables, interpretations, warnings)를 채워 보내고 있었으나, 공통 스키마에 필드가 없어 Pydantic이 silent drop했다. `guide.md:3233`에 "추가했다"고 적혀 있었지만 실제 스키마는 비어 있어 도메인 측 풍부한 데이터가 매니저 → common_ops → UI 어디에도 도달하지 못했다. 이번 결정으로 봉투(스키마)에 칸을 뚫어 데이터가 보존되도록 했다.
  영향: 신규 변경은 모두 총괄 영역(`backend/app/schemas/agent_contract.py`, `frontend/src/types/agent.ts`, `frontend/src/App.tsx`, `frontend/src/styles.css`, `docs/agent-contract.md`, `docs/operations/json-contracts/*.jsonc`)에만 추가했다. 도메인 매니저·서브에이전트·서브에이전트 라우팅 프로파일·도메인 도구는 수정하지 않았다. 도메인 측에서는 별도로 매니저 자동 깃발 채우기(`_should_default_trade_area_enrichment`)와 `tools/trade_area_location/trade_area_tool.py` 정식 구현(SEMAS/SEOUL/SGIS 5종 provider)이 들어왔으며, 두 영역이 결합해 풀스택 파이프라인이 동작한다.
  검증: `region="서울 마포구 연남동", business_type="카페", inputs={auto_select_subagents: true}` 호출 시 매니저가 자동으로 `auto_enrich_trade_area_data=true`/`provider="full"`을 채우고, region_normalizer가 `seoul_trdar_cd=3120104`(연남동 홍대)·`admin_dong_code=11440710`까지 매핑하며, SGIS provider가 주거인구 277,683명/직장인구 198,800명을 실측 반환한다. `artifacts.subagent_artifacts."상권분석 에이전트".trade_area_report`가 `schema_version: "trade_area_report.v1"`로 응답에 보존되는 것을 fetch 검증으로 확인했다.
  남은 한계: SEMAS_API_KEY 미발급(사용 안 함)·SEOUL provider는 호출되지만 `_filter_seoul_rows`의 `STDR_YYQU_CD` 자동 매칭 누락으로 `no_data` 반환 케이스가 있다. SEOUL query 파라미터(분기 자동 fallback, max_pages 기본값) 튜닝은 도메인 측 후속 작업으로 분류한다.
  재검토 조건: 다른 도메인(legal/finance/document_report 등)에서 artifacts 활용이 시작될 때, 또는 `artifacts` 페이로드 크기가 커져 응답/저장 비용이 문제될 때.

- 날짜: 2026-05-08
  주제: 인프라 보강 — vite 프록시 정상화와 trade_area_tool 모듈 누락 임시 alias
  결정: 프런트엔드 `vite.config.ts`의 `server`에 `proxy: { "/api": { target: "http://localhost:8009", changeOrigin: true } }`를 추가해 dev 환경에서 프런트의 상대 경로 `/api/*` 요청이 백엔드로 전달되도록 했다. 별도로 `backend/app/main.py`에 도메인 모듈(`app.tools.trade_area_location.trade_area_tool`) 누락 시 옛 위치(`app.tools.trade_area_tool`)를 `sys.modules`에 alias로 등록하는 임시 보강 블록을 추가했다. alias는 `try: import ... except ModuleNotFoundError`로 보호되어 정식 모듈이 들어오는 즉시 자동 무효화된다.
  이유: `.env`의 `VITE_API_BASE_URL=/api`(상대 경로)와 vite proxy 미설정이 결합해 프런트 fetch가 백엔드(8009) 대신 자기 자신(8010)으로 가서 index.html을 받고 "Unexpected token '<'" 에러가 발생했다. 또한 도메인 매니저가 새 import 경로(`app.tools.trade_area_location.trade_area_tool`)로 변경됐으나 모듈 파일이 함께 들어오지 않아 `ModuleNotFoundError`로 백엔드 부팅이 실패한 시점이 있었다.
  영향: `vite.config.ts`(총괄 영역)와 `backend/app/main.py`(총괄 영역)만 수정. 도메인 영역(매니저·서브에이전트·도메인 도구)은 일절 건드리지 않았다. 정식 도메인 모듈이 들어온 뒤로는 main.py의 alias가 자동으로 노op 상태이며, 코드 자체는 그대로 두어도 무해하지만 다음 정리 시 제거 가능하다.
  검증: `/api/health` 상대 경로 호출이 200 OK + JSON 응답 확인. 백엔드 부팅 성공. `/api/agents/run`을 통한 trade_area_location 호출에서 SGIS 실데이터(주거 277,683 / 직장 198,800) 정상 수신.
  재검토 조건: 정식 운영 환경에 nginx/리버스 프록시가 들어오면 vite proxy는 dev 전용으로 유지되어야 한다. main.py alias는 도메인 측 모듈 정합성이 안정화된 뒤 제거.

- 날짜: 2026-05-08
  주제: 영역 책임 위반 사고 — 도메인 도구 파일 임시 생성 후 정정
  결정: 부팅 살리기 목적으로 `backend/app/tools/trade_area_location/trade_area_tool.py` stub 파일을 직접 생성한 사고가 있었으며, 이는 `team-common-brief.md:115` 분담표에 따라 도메인 영역 침범이다. 즉시 해당 파일을 삭제하고, 동일 효과를 총괄 영역(`backend/app/main.py`)에서 `sys.modules` alias로 처리하도록 패턴을 변경했다. 이번 사고로 영역 경계를 더 강하게 의식할 것을 결정한다.
  이유: "부팅이 안 되는데 도메인 모듈이 누락됐다"는 즉시 압박 상황에서 도구 파일을 직접 만드는 것이 가장 빠른 해결로 보였으나, 이는 도메인 개발자의 작업 범위를 침해하고 향후 정식 모듈과 충돌·오버라이트 위험을 만든다. 같은 효과는 총괄 영역에서 import alias로 충분히 달성 가능하며, 정식 모듈이 들어오면 자동 무효화되는 안전성도 확보된다.
  영향: 향후 부팅 실패·모듈 누락 등 비슷한 사고에서 "도메인 영역 파일을 직접 생성/수정"하는 옵션은 차순위로 두고, 먼저 (1) 임포트 시스템 alias, (2) 환경변수/설정 우회, (3) 진입점(main.py) 수준의 보강을 시도한다. 도메인 영역 직접 수정은 도메인 개발자 작업으로 명확히 분류한다.
  교훈: "긴급도가 영역 경계를 무너뜨려도 되는 명분이 되지 않는다." 영역 침범은 즉시 정정하고, 동일 결과를 자기 영역에서 얻을 수 있는 우회 경로를 먼저 탐색한다.
  재검토 조건: 도메인 영역 파일을 임시로라도 만들어야만 풀리는 사고가 반복적으로 발생할 때, 또는 도메인↔총괄 경계가 모호한 새 구조가 들어올 때.

- 날짜: 2026-05-08
  주제: 오케스트레이터-매니저 책임 분리 리팩토링 (P1~P4 진행 중)
  결정: 명문화된 원칙(오케스트레이터는 매니저만 선택·실행, 매니저가 자기 도메인의 서브에이전트를 통제·실행·종합)이 실제 코드에서 깨져 있던 상태를 회복한다. 오케스트레이션 엔진(`backend/app/agents/orchestration_engine.py`)이 서브에이전트별 step을 만들어 `run_agent`를 직접 호출하던 구조를 폐기하고, 매니저 단위 step만 만들어 `inputs.auto_select_subagents=True`로 매니저 통합 모드(`_run_auto_selected`)를 호출한다. 서브에이전트 진행 상황은 매니저 응답(plan + artifacts.subagent_artifacts + findings prefix)에서 합성한 `subagent_monitors` 메타필드로 노출해 흐름창/결과 탭 모니터링을 유지한다.
  이유: 직전 세션에서 코드 검증 결과 오케스트레이터가 서브에이전트를 100% 직접 컨트롤하고 있었고(증거 3건: OrchestrationRunStep.agent_id 필드, _execute_implemented_step의 run_agent 호출, _build_steps의 서브에이전트 단위 step 생성), 매니저는 plan만 제공하는 dispatcher로 강등돼 있었다. 매니저의 통제·종합·진단 책임이 사라져 결과 화면에 서브에이전트 결과가 통합되지 않은 상태로 펼쳐졌고, 도메인 종합 진단도 누락되었다. 이는 명시적으로 결정된 책임 분리(2026-04-30)를 위반한다.
  결정 1 (스키마): `OrchestrationRunStep.agent_id` 필드 완전 제거. 매니저 단위 step만 유지.
  결정 2 (모니터): step.result는 매니저 통합 응답(`AgentRunResponse`) 그대로. step에 별도 `subagent_monitors: list[SubagentMonitor]` 필드 추가해 서브에이전트별 모니터 데이터(plan에 있었나, 실행됐나, 결과 보유 여부) 보존.
  결정 3 (보관 호환): 옛 형식 `storage/reports/*.json`은 마이그레이션 스크립트로 새 형식에 맞게 변환. 기존 파일 보존.
  영역 분담: 변경은 모두 총괄 영역(`backend/app/schemas/orchestration.py`, `backend/app/agents/orchestration_engine.py`, `backend/app/services/orchestration_archive.py` 또는 신규 마이그레이션 스크립트, `backend/tests/*`, `frontend/src/types/agent.ts`, `frontend/src/App.tsx`, `frontend/src/styles.css`). 도메인 매니저·서브에이전트·도메인 도구·서브에이전트 라우팅 프로파일은 일절 수정하지 않는다.
  매니저 영역 미수정으로 생기는 한계: 서브에이전트별 시작/완료 시각·duration·실패 사유 분리는 매니저가 push_run_log로 보고해야 가능하나 이번 작업에서는 매니저 코드를 안 건드리므로 모니터 정보는 "결과 보유 여부" 수준으로 제한된다. 정밀 모니터링은 별도 후속 작업으로 도메인 개발자에게 위임.
  진행 상태: P1(스키마+엔진 코어) → P2(테스트 갱신) → P3(프런트) → P4(시각 검증) → 마이그레이션 스크립트 → 본 결정문 검증 결과 채움 순으로 진행. 작업 완료 후 본 결정문에 검증 결과(테스트 통과 수, 실데이터 호출 결과, UI 캡처 등)를 추가한다.
  재검토 조건: 매니저 영역에 서브에이전트별 진행 메타(push_run_log) 보고 패턴이 도입될 때 — 그 시점에 모니터 정보를 정밀 메타로 업그레이드.
