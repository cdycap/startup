from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from app.schemas.agent_contract import AgentRunResponse, MissingInput
from app.schemas.conversation import NextTurn, UserIntent


AnalysisSource = Literal["context", "fallback", "llm", "llm_fallback"]
OrchestrationStatus = Literal["ok", "llm_unavailable"]

# Phase 6 LLM 필수 정책 (2026-05-09): LLM 영구 장애 시 사용자에게 노출하는
# 정중·전문 존댓말 한 문장. 페르소나(20년차 창업지원센터 부장) 톤 유지.
# 오빠 호칭·이모지·애교 어미 사용 금지(unit test로 검증).
LLM_UNAVAILABLE_USER_MESSAGE: str = (
    "현재 LLM 서버에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요."
)
StepExecutionStatus = Literal[
    "planned", "running", "completed", "skipped", "failed", "not_implemented"
]
LogLevel = Literal["info", "success", "warning", "error"]


class StartupInputAnalysis(BaseModel):
    """사용자 자연어 입력에서 LLM/규칙으로 추출하는 구조화 데이터.

    핵심 6개 필드(business_type, stage, region, budget, operation_type, goal)에
    더해 도메인 매니저들이 자주 묻는 25+ 필드를 확장 추출한다. 추출 실패 시 None을
    유지하면 매니저들이 missing_inputs로 부족분을 보고하고, 오케스트레이터가
    사용자와 대화로 보강한다.
    """

    # 핵심 — 라우팅·매니저 선택에 사용
    business_type: str = "general"
    stage: str = "idea"
    region: str | None = None
    budget: int | None = None
    operation_type: str | None = None
    goal: str | None = None
    constraints: list[str] = Field(default_factory=list)

    # 사업자/창업자 — 법무·재무 매니저
    brand_name: str | None = None
    founder_count: int | None = None
    equity_split: str | None = None
    has_investors: bool | None = None
    needs_limited_liability: bool | None = None
    legal_form: str | None = None
    opening_date: str | None = None
    closing_month: str | None = None

    # 점포/계약 — 법무·상권·재무 매니저
    has_store: bool | None = None
    contract_types: list[str] = Field(default_factory=list)
    deposit_or_fee: str | None = None

    # 상품·서비스 — 시장검증·마케팅·법무 매니저
    sells: list[str] = Field(default_factory=list)
    sells_alcohol: bool | None = None
    operation_channels: list[str] = Field(default_factory=list)
    target_customer: str | None = None

    # 마케팅·고객 데이터 — 마케팅·법무 매니저
    brand_assets: list[str] = Field(default_factory=list)
    uses_membership: bool | None = None
    uses_coupons: bool | None = None
    uses_marketing_messages: bool | None = None
    collects_personal_data: bool | None = None
    data_items: list[str] = Field(default_factory=list)
    uses_third_party_processors: bool | None = None
    marketing_goal: str | None = None
    target_channel: list[str] = Field(default_factory=list)

    # 운영·인력 — 인력·운영 매니저
    hiring_plan: str | None = None
    pos_system: str | None = None

    # 문서·리포트 — document_report 매니저
    doc_type: list[str] = Field(default_factory=list)

    # 메타 — 추출 신뢰도·출처
    confidence: dict[str, float] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    source: AnalysisSource = "fallback"
    notes: list[str] = Field(default_factory=list)


class OrchestrationRunRequest(BaseModel):
    project_id: str | None = None
    message: str
    context: dict[str, Any] = Field(default_factory=dict)
    execute: bool = True
    manager_id_overrides: list[str] | None = None
    # Phase 3 Conversational Adaptive Input — 멀티턴 follow-up 라운드 메타.
    # 첫 호출은 0(또는 미전송), 사용자 답변 후 재호출 시 round+1을 보낸다.
    # last_user_intent는 직전 답변의 분류 결과로, "skip_all"이면 엔진이 next_turn=None
    # 강제 종료 + final_summary 정보 충실도 안내를 추가한다(Phase 3.4에서 사용).
    conversation_round: int = 0
    last_user_intent: UserIntent | None = None


LogCategory = Literal[
    "system",
    "input_analyzer",
    "manager_selection",
    "manager_input",
    "manager_output",
    "subagent_input",
    "subagent_output",
    "llm_request",
    "llm_response",
    "engine",
]


class OrchestrationRunLog(BaseModel):
    source: str
    message: str
    level: LogLevel = "info"
    category: LogCategory | None = None
    payload: dict[str, Any] | None = None
    duration_ms: int | None = None
    timestamp: str | None = None


class SubagentMonitor(BaseModel):
    """매니저 통합 호출 시 서브에이전트별 관찰 메타.

    오케스트레이터는 서브에이전트를 직접 컨트롤하지 않고, 매니저 응답
    (artifacts.subagent_artifacts + findings prefix)에서 서브에이전트별
    실행 흔적을 합성해 모니터링 정보로 노출한다.
    """

    agent_id: str
    objective: str = ""
    reason: str = ""
    implementation_status: str
    in_plan: bool = True
    executed: bool = False
    has_artifact: bool = False
    finding_count: int = 0
    note: str = ""


class OrchestrationRunStep(BaseModel):
    """오케스트레이션 실행 단위 = 매니저 1개.

    엔진은 매니저별로만 1번 호출하며, 자기 안 서브에이전트는 매니저가
    `_run_auto_selected`로 통제·실행·종합한다. 서브에이전트별 진행은
    `subagent_monitors`로 관찰만 노출한다.
    """

    order: int
    manager_id: str
    objective: str = ""
    reason: str = ""
    implementation_status: str
    execution_status: StepExecutionStatus
    result: AgentRunResponse | None = None
    error: str | None = None
    subagent_monitors: list[SubagentMonitor] = Field(default_factory=list)


class MissingInputGroup(BaseModel):
    """Conversational Adaptive Input — 사용자 follow-up용 그룹.

    같은 카테고리·우선순위의 missing_inputs를 묶는다. UI는 카드 섹션 또는
    채팅 라운드 단위로 이 그룹을 사용한다.
    """

    category: str
    priority: Literal["required", "recommended", "optional"]
    fields: list[MissingInput]


class ManagerInputGroup(BaseModel):
    """매니저별 missing_inputs 그룹 — 2026-05-11 입력 메인 탭용.

    프런트 입력 탭의 매니저별 sub-tab에서 사용. 사용자가 어느 매니저를 위한
    입력인지 직관적으로 보고 답하도록 분류한다.

    한 매니저가 같은 필드를 카테고리·우선순위 그룹과 별개로 본 그룹에도
    등장할 수 있다(데이터 중복 X — 같은 MissingInput 객체 공유).
    """

    manager_id: str
    manager_name: str
    fields: list[MissingInput]
    required_count: int = 0
    recommended_count: int = 0
    optional_count: int = 0


class AggregatedMissingInputs(BaseModel):
    """common Aggregator 결과.

    매니저 응답의 missing_inputs(도메인이 채운 것)와 총괄 카탈로그
    (`agents/missing_inputs_catalog.py`)를 합쳐 중복 제거·그룹핑·우선순위
    정렬한 페이로드. 오케스트레이터는 이 정보를 사용자에게 follow-up으로 노출한다.

    캐스케이드: 매니저 응답 우선 > 총괄 카탈로그 fallback.
    """

    groups: list[MissingInputGroup] = Field(default_factory=list)
    # 2026-05-11: 매니저별 분류 추가. 프런트 입력 탭의 sub-tab 분류 기준.
    manager_groups: list[ManagerInputGroup] = Field(default_factory=list)
    total_count: int = 0
    required_count: int = 0
    recommended_count: int = 0
    optional_count: int = 0
    completion_estimate: float = 0.0


class OrchestrationRunResponse(BaseModel):
    run_id: str = Field(default_factory=lambda: f"run_{uuid4().hex[:12]}")
    project_id: str | None = None
    input_analysis: StartupInputAnalysis
    plan: dict[str, Any]
    steps: list[OrchestrationRunStep] = Field(default_factory=list)
    logs: list[OrchestrationRunLog] = Field(default_factory=list)
    final_summary: str = ""
    missing_inputs_aggregate: AggregatedMissingInputs | None = None
    # Phase 3 Conversational Adaptive Input — 모드 A(채팅) 자연어 질문 페이로드.
    # `conversation_engine.build_next_turn`이 채우며, None은 "더 물을 필요 없음"
    # 또는 "사용자 종료"를 의미한다. 모드 B(카드)는 missing_inputs_aggregate를 사용.
    next_turn: NextTurn | None = None
    # Phase 6 LLM 필수 정책 (2026-05-09): LLM 영구 장애 시 "llm_unavailable",
    # 그 외 정상 흐름에서는 "ok". 프런트는 이 값을 보고 배너·재시도 UI를 표시한다.
    status: OrchestrationStatus = "ok"
