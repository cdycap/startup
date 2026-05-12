# 팀 공통 브리프

## 목적
이 문서는 창업지원 AI 에이전트 앱을 여러 명이 나누어 개발할 때 공유해야 할 기준을 한곳에 모은다. 신규 참여자는 이 문서를 먼저 읽고, 세부 계약이나 목록이 필요할 때 연결 문서로 이동한다.

## 먼저 읽을 문서
1. `AGENTS.md`
2. `docs/document-index.md`
3. `docs/team-common-brief.md`
4. `docs/agent-contract.md`
5. `docs/agent-registry.md`
6. `docs/api-contract.md`
7. `docs/env-guide.md`
8. `docs/playbook-guide.md`
9. `docs/operations/domain-developer-file-map.md`
10. 담당 도메인과 관련된 `playbooks/*.md`

## 프로젝트 핵심 방향
- 사용자가 업종이나 창업 아이템을 입력하면 창업 준비, 계획, 실행에 필요한 안내를 제공한다.
- 기본 구조는 사용자 인터페이스, 오케스트레이터, 도메인 매니저, 서브에이전트의 4단 구조다.
- 기본 구현 범위는 12개 도메인 매니저와 58개 서브에이전트다.
- 110개/133개 후보 아이디어는 별도 에이전트로 늘리지 않고 세부능력, 업종별 플레이북, 옵션 모듈로 흡수한다.
- 법무, 세무, 금융, 인허가, 정책자금 영역은 출처와 전문가 검토 필요 여부를 반드시 표시한다.

## 역할 분리 원칙
```text
에이전트 = 판단, 해석, 설명, 우선순위, 리스크 정리
플레이북 = 업종별 질문, 체크 기준, 분석 관점
도구/API = 조회, 계산, 저장, 알림, 파일 생성
DB = 사용자 상태, 프로젝트, 문서, 실행 로그 저장
```

## 기본 스택과 환경
- 백엔드: Python 3.11 + FastAPI
- 프론트엔드: React + Vite
- AI 모델: 원격 Ollama 또는 OpenAI 호환 API
- 기본 LLM 예시: `http://ai.softline.co.kr:10909/v1`, 모델 `gemma4:26b`
- 테스트: pytest, vitest
- 린트/포맷: ruff, mypy, ESLint, Prettier

환경 규칙:
- 백엔드 개발은 반드시 루트의 `.venv` 가상환경에서 진행한다.
- Linux에서는 최초 1회 `python3.11 -m venv .venv`로 가상환경을 만든다.
- Linux bash에서는 `source .venv/bin/activate`로 활성화한다.
- 활성화 후 `python -m pip install -r backend/requirements.txt`로 백엔드 의존성을 설치한다.
- 패키지 설치는 항상 `python -m pip install ...` 형태를 사용한다. `pip install ...` 단독 실행은 피한다.
- 활성화 여부는 `python -c "import sys; print(sys.prefix)"` 결과가 프로젝트의 `.venv`를 가리키는지 확인한다.
- 실제 비밀값은 문서나 `.env.example`에 넣지 않는다.
- 개인 로컬 값은 `.env.local` 또는 `.env`에 둔다.
- 환경변수 설명은 `docs/env-guide.md`를 따른다.

## 현재 구현 상태
- FastAPI 백엔드 골격이 있다.
- 12개 도메인 매니저와 58개 서브에이전트 레지스트리가 코드화되어 있다.
- 58개 서브에이전트는 모두 공식 영문 ID를 가진다. 기준 소스는 `backend/app/agents/registry.py`이고, 문서 목록은 `docs/agent-registry.md`다.
- 번호형 ID 예시였던 `market_validation_01`은 더 이상 사용하지 않는다. 현재 공식 ID는 `market_validation_problem_discovery`다.
- `/api/health`, `/api/agents/registry`, `/api/agents/orchestrate`, `/api/agents/orchestration/run`, `/api/agents/run`, `/api/playbooks`가 있다.
- 규칙 기반 오케스트레이터 MVP가 있다. 오케스트레이터는 도메인 매니저를 선택하고, 서브에이전트 선택은 각 도메인 매니저의 `plan_subagents()`가 담당한다.
- `input_analyzer`가 사용자 자연어 입력을 `business_type`, `stage`, `region`, `budget`, `operation_type`, `goal` 등 구조화된 context로 변환한다. 기본은 LLM 우선 분석이고, LLM 실패 시 규칙 fallback을 사용한다. `context.use_llm_input_analysis=false`이면 규칙만 사용한다.
- `manager_routing_profiles.py`에 12개 도메인 매니저 선택 기준이 있고, `manager_selector`가 `규칙 점수 + routing profile 점수 + LLM 점수 + 위험 보정`으로 자동 선택/후보/제외를 나눈다. LLM 실패 시 기존 규칙 fallback을 사용하고, `context.use_llm_manager_selection=false`이면 규칙만 사용한다.
- `subagent_routing_profiles/` 아래에 도메인 매니저별 서브에이전트 선택 기준이 있고, `subagent_selector.py`가 도메인 매니저 내부의 서브에이전트 점수 계산 공통 유틸을 제공한다.
- `/api/agents/orchestration/run`은 입력 분석, 매니저 선택, 매니저별 서브에이전트 계획, 구현된 서브에이전트 실행, 미구현 step skip, 로그 반환을 한 번에 수행한다.
- 샘플 도메인 매니저는 `market_validation`이다.
- 실제 구현된 샘플 서브에이전트는 `market_validation_problem_discovery` 문제 발굴 에이전트다.
- `market_validation_problem_discovery`는 `inputs.use_llm=true`일 때 `.env`의 LLM 설정으로 분석 메모를 요청한다.
- 브라우저 테스트 화면은 `frontend/src/App.tsx`에 있다.
- 샘플 요청은 `docs/operations/sample-agent-run-request.json`에 있다.
- 최근 검증 기준: `.venv` 기준 `bash scripts/check.sh` 통과, 백엔드 테스트 11개 통과, `frontend`의 `npm run build` 통과.

## 후속 오케스트레이션 개선 방향
도메인 매니저 선택은 LLM 단독 결정이나 완전 수동 선택에 의존하지 않는다. 현재 목표 구조는 `점수 기반 추천 + 후보 분리 + 사용자 확인`이다.

상세 표준 문서는 `docs/orchestration-routing-standard.html`을 따른다.

개선 방향:
- `input_analyzer`가 구조화한 입력을 바탕으로 규칙 점수를 계산한다.
- LLM은 12개 공식 도메인 매니저별 필요도를 점수화하고 이유를 제시한다.
- 각 매니저는 담당 키워드, 관련 업종, 창업 단계, 목표, 고위험 여부를 담은 `manager_routing_profiles.py`의 routing profile을 가진다.
- 각 서브에이전트는 담당 키워드, 업종, 단계, 목표, 실행 우선순위를 담은 `subagent_routing_profiles/{manager_id}.py`의 routing profile을 가진다.
- `manager_selector`는 규칙 점수, LLM 점수, routing profile 점수, 위험 보정을 합산해 자동 선택 매니저와 후보 매니저를 나눈다.
- `subagent_selector`는 선택된 도메인 매니저 내부에서 같은 방식으로 서브에이전트 자동 선택/후보/제외를 계산한다.
- UI는 자동 선택 매니저를 기본 체크하고, 후보 매니저는 사용자가 추가하거나 제외할 수 있게 한다.
- 법무, 세무, 금융, 인허가, 정책자금, 노무처럼 위험도가 높은 도메인은 점수가 낮아도 후보 이상으로 올리는 정책을 둔다.

권장 threshold 초안:
```text
0.75 이상: 자동 선택
0.45~0.74: 후보로 표시
0.45 미만: 제외
```

이 구조에서도 오케스트레이터는 도메인 매니저까지만 선택한다. 서브에이전트 선택과 실행 순서는 계속 각 도메인 매니저의 `plan_subagents()`가 담당한다.

## 12개 도메인 매니저
1. 공통 운영 매니저
2. 사업아이템·시장검증 매니저
3. 상권·부동산·입지 매니저
4. 법무·인허가·컴플라이언스 매니저
5. 금융·정책자금·투자 매니저
6. 재무·세무·손익 매니저
7. 인력·조직·노무 매니저
8. 마케팅·브랜드·GTM 매니저
9. 운영·SOP·IT 매니저
10. 성장·스케일업·위기관리 매니저
11. 문서·리포트 생성 매니저
12. 검증·출처·품질관리 매니저

전체 서브에이전트 58개 목록은 `docs/agent-registry.md`와 `backend/app/agents/registry.py`를 따른다.

## 총괄 1명 + 도메인 개발자 7명 분담
| 담당 | 주요 범위 |
|---|---|
| 총괄 | 오케스트레이터, 공통 계약, 레지스트리, runner, 공통 테스트, 서버 반영 확인 |
| 도메인 1 | 공통 운영, 검증·출처·품질관리 |
| 도메인 2 | 사업아이템·시장검증 |
| 도메인 3 | 상권·부동산·입지 |
| 도메인 4 | 법무·인허가·컴플라이언스 |
| 도메인 5 | 금융·정책자금·투자, 재무·세무·손익 |
| 도메인 6 | 인력·조직·노무, 운영·SOP·IT |
| 도메인 7 | 마케팅·브랜드·GTM, 성장·스케일업·위기관리, 문서·리포트 생성 |

## 작업 방식
각 개발자는 자기 로컬 환경에서 담당 도메인을 개발한 뒤 서버 프로젝트에 업데이트한다. 서버는 여러 명이 동시에 직접 편집하는 장소가 아니라, 업데이트된 결과를 모아 실행하고 검증하는 장소로 사용한다.

기본 흐름:
1. 서버 또는 공유 폴더의 최신 프로젝트 디렉토리를 로컬로 가져온다.
2. 로컬에서 담당 도메인 매니저와 테스트를 작성한다.
3. 로컬에서 테스트를 실행한다.
4. 변경 내용을 서버 프로젝트에 업데이트한다.
5. 서버에서 공통 테스트를 실행한다.
6. 총괄자가 충돌 여부와 공통 계약 위반 여부를 확인한다.

## 공통 파일 주의
아래 파일은 전체 도메인에 영향을 주므로 총괄 확인 후 수정한다.

- `AGENTS.md`
- `docs/team-common-brief.md`
- `docs/agent-contract.md`
- `docs/agent-registry.md`
- `docs/api-contract.md`
- `backend/app/schemas/agent_contract.py`
- `backend/app/agents/registry.py`
- `backend/app/agents/manager_routing_profiles.py`
- `backend/app/agents/subagent_routing_profiles/__init__.py`
- `backend/app/agents/subagent_routing_profiles/types.py`
- `backend/app/agents/runner.py`
- `backend/app/agents/input_analyzer.py`
- `backend/app/agents/manager_selector.py`
- `backend/app/agents/subagent_selector.py`
- `backend/app/agents/orchestrator.py`
- `backend/app/agents/orchestration_engine.py`
- `backend/tests/agent_contract_assertions.py`

도메인 개발자는 기본적으로 아래 파일을 중심으로 작업한다.

- `backend/app/agents/domain_managers/{manager_id}.py`
- `backend/app/agents/subagent_routing_profiles/{manager_id}.py`
- `backend/tests/test_{manager_id}.py`
- 담당 도메인과 관련된 `playbooks/*.md`

## 도메인 구현 규칙
- 모든 도메인 매니저는 `DomainAgent`를 상속한다.
- `manager_id`는 `docs/agent-registry.md`와 `backend/app/agents/registry.py`의 값을 그대로 사용한다.
- `supported_agent_ids`에는 담당 서브에이전트 ID만 넣는다.
- 서브에이전트 ID는 `backend/app/agents/registry.py`에 정의된 공식 영문 ID를 사용하며, 각자 임의로 새 ID를 만들지 않는다.
- 오케스트레이터가 58개 서브에이전트를 직접 고르지 않는다. 도메인 매니저가 `plan_subagents()`에서 자기 도메인의 서브에이전트 실행 순서를 정한다.
- 실제 로직이 구현된 서브에이전트는 `implemented_agent_ids`에 넣는다.
- `run()`은 반드시 `AgentRunResponse`를 반환한다.
- `/api/agents/run`으로 실행 가능한 형태여야 한다.
- 계산, 조회, 저장, 알림, 파일 생성은 에이전트 내부가 아니라 도구/API/DB 계층으로 분리한다.
- 법무, 세무, 금융, 인허가, 정책자금 결과는 `evidence`와 전문가 검토 필요 여부를 포함한다.

기본 코드 형태:
```python
from app.agents.base import DomainAgent
from app.schemas.agent_contract import AgentRunRequest, AgentRunResponse


class ExampleManager(DomainAgent):
    manager_id = "registry_manager_id"
    supported_agent_ids = {"registry_manager_id_example_task"}
    implemented_agent_ids = {"registry_manager_id_example_task"}

    def run(self, request: AgentRunRequest) -> AgentRunResponse:
        if request.agent_id == "registry_manager_id_example_task":
            return self._run_first_agent(request)
        return self._needs_more_input(request)
```

구현한 매니저는 `backend/app/agents/runner.py`의 `_MANAGERS`에 등록한다.

## 테스트와 실행
가상환경 활성화:
```bash
cd /data/startup/project/startup
source .venv/bin/activate
```

백엔드 테스트:
```bash
python -m pytest -q backend/tests
```

공통 테스트에는 실제 LLM 호출이 포함된다. `.env` 또는 `.env.local`의 `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` 설정이 올바르지 않으면 오케스트레이션 관련 테스트가 실패할 수 있다.

문법 확인:
```bash
python -m compileall -q backend/app backend/tests
```

프로젝트 공통 검사:
```bash
bash scripts/check.sh
```

프론트엔드 빌드:
```bash
cd frontend
npm install
npm run build
```

로컬 실행:
```bash
python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8009 --reload
cd frontend
npm run dev
```

브라우저 확인:
```text
http://localhost:8010
```

## 서버 업데이트 전 체크리스트
- 담당 도메인 파일만 수정했는지 확인
- 공통 파일을 수정했다면 총괄에게 변경 이유 공유
- `.venv`가 활성화된 상태에서 백엔드 검사를 실행
- `python -m pytest -q backend/tests` 통과
- `AgentRunResponse` 필수 필드 포함
- 새 에이전트 ID를 만들지 않았음
- 필요한 플레이북 변경을 함께 반영
- 외부 API 키가 없을 때 `blocked` 또는 `needs_more_input`으로 처리

## 서버 업데이트 후 확인
1. 백엔드 앱이 실행되는지 확인
2. `GET /api/health`가 `ok`를 반환하는지 확인
3. `GET /api/agents/registry`가 12개 매니저와 58개 서브에이전트를 반환하는지 확인
4. 담당 에이전트가 `/api/agents/run`으로 실행되는지 확인
5. 브라우저에서 `http://localhost:8010`에 접속해 샘플 에이전트 실행 결과를 확인
6. 전체 테스트가 통과하는지 확인

## 파일·이름 규칙
- 문서 파일명은 소문자 영문과 하이픈을 사용한다.
- Python 파일명은 소문자 영문과 언더스코어를 사용한다.
- 도메인 매니저 ID는 `snake_case`를 사용한다.
- API 경로는 복수형 리소스와 하이픈을 사용한다.
- 업종 플레이북 ID는 `cafe`, `ecommerce`, `saas`, `academy`, `beauty`처럼 짧고 명확하게 쓴다.

## 작업 결과 제출 기준
각 담당자는 결과물을 제출할 때 다음을 포함한다.

```text
수정한 파일:
추가한 내용:
변경 이유:
기존 58개 에이전트와의 관계:
새 도구/API 필요 여부:
플레이북 반영 여부:
출처 확인 필요 항목:
남은 질문:
```

## 문서 역할
| 파일 | 역할 |
|---|---|
| `AGENTS.md` | Codex 최초 진입 문서 |
| `docs/document-index.md` | 전체 문서 지도 |
| `docs/team-common-brief.md` | 팀 공통 작업 기준 |
| `docs/agent-architecture.md` | 4단 에이전트 구조 원본 |
| `docs/agent-contract.md` | 에이전트 간 JSON 입출력 계약 |
| `docs/agent-registry.md` | 12개 도메인 매니저와 58개 서브에이전트 |
| `docs/api-contract.md` | 백엔드 API 계약 |
| `docs/env-guide.md` | 환경변수 가이드 |
| `docs/playbook-guide.md` | 업종별 플레이북 작성 규칙 |
| `playbooks/*.md` | 업종별 플레이북 원본 |
| `.agents/*` | Codex 작업 규칙, 요약 컨텍스트, 워크플로우 |
