from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


AgentStatus = Literal[
    "completed", "needs_more_input", "blocked", "needs_expert_review", "failed"
]
ImpactLevel = Literal["low", "medium", "high"]
RiskType = Literal["market", "legal", "finance", "tax", "operation", "people", "data"]
ActionOwner = Literal["user", "agent", "expert"]
ActionPriority = Literal["P0", "P1", "P2"]
MissingInputType = Literal["str", "int", "bool", "float", "list", "choice"]
MissingInputImportance = Literal["required", "recommended", "optional"]


class AgentTask(BaseModel):
    domain: str
    manager: str
    agent: str
    objective: str


class AgentConstraints(BaseModel):
    must_cite_sources: bool = False
    needs_expert_review: bool = False
    language: str = "ko"


class OrchestrateRequest(BaseModel):
    project_id: str | None = None
    message: str
    context: dict[str, Any] = Field(default_factory=dict)
    manager_id_overrides: list[str] | None = None


class AgentRunRequest(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str | None = None
    project_id: str | None = None
    business_type: str | None = None
    stage: str | None = None
    region: str | None = None
    budget: int | None = None
    active_playbooks: list[str] = Field(default_factory=list)
    manager_id: str
    agent_id: str
    task: AgentTask | None = None
    inputs: dict[str, Any] = Field(default_factory=dict)
    constraints: AgentConstraints = Field(default_factory=AgentConstraints)


class AgentFinding(BaseModel):
    title: str
    detail: str
    impact: ImpactLevel
    evidence_ids: list[str] = Field(default_factory=list)


class AgentRisk(BaseModel):
    type: RiskType
    level: ImpactLevel
    description: str
    recommended_action: str


class AgentNextAction(BaseModel):
    title: str
    owner: ActionOwner
    due_hint: str
    priority: ActionPriority


class AgentEvidence(BaseModel):
    id: str
    source_name: str
    source_url: str
    checked_at: str
    note: str


class AgentConfidence(BaseModel):
    score: float
    reason: str


class AgentHandoff(BaseModel):
    suggested_next_manager: str = ""
    suggested_next_agent: str = ""
    reason: str = ""


class MissingInput(BaseModel):
    """매니저가 더 정확한 분석을 위해 필요한 입력 정보 1건.

    매니저는 자기 도메인 분석 중 부족 입력을 발견하면 응답의 `missing_inputs`에
    이 객체를 담아 보고한다. common_ops(Aggregator 모드)가 여러 매니저 응답에서
    중복 제거·그룹핑·우선순위 정리해 사용자에게 노출할 페이로드를 만든다.

    오케스트레이터가 사용자와의 유일한 대화 채널이며, common·매니저는 사용자에
    직접 접근하지 않는다.

    원칙(2026-05-09): 사용자 대답 외의 임의 보강 금지.
    - 매니저는 사용자가 명시 안 한 값을 시스템이 임의 default로 채우지 않는다.
    - 사용자가 응답하지 않거나 "그만 묻기"를 선택하면 매니저는 자체 fallback
      가설로 진행하되 결과에 `assumption_used=true` 표기를 명시한다.
    - 본 스키마의 `fallback_value` 필드는 시스템 자동 보강용이 아니라
      "사용자에게 안내할 예시 값" 정도로만 의미를 제한한다.
    """

    field: str
    question: str
    category: str = ""
    type: MissingInputType = "str"
    options: list[str] | None = None
    importance: MissingInputImportance = "recommended"
    # 사용자에게 보여줄 예시 값(안내 전용). 시스템이 이 값으로 inputs를 자동
    # 채우는 용도로 사용해서는 안 된다. 자동 보강 금지 원칙(2026-05-09) 참조.
    fallback_value: Any | None = None
    example: str | None = None
    why_needed: str | None = None
    confidence_drop_without: float = 0.0
    # 어느 매니저가 본 항목을 요구했는지(누가 부족분을 보고했는지). Aggregator가
    # 채워준다. 프런트의 매니저별 입력 sub-tab(2026-05-11)에서 분류 기준으로 사용.
    manager_id: str | None = None


class AgentRunResponse(BaseModel):
    request_id: str
    agent: str
    status: AgentStatus
    summary: str
    findings: list[AgentFinding] = Field(default_factory=list)
    risks: list[AgentRisk] = Field(default_factory=list)
    next_actions: list[AgentNextAction] = Field(default_factory=list)
    evidence: list[AgentEvidence] = Field(default_factory=list)
    confidence: AgentConfidence
    handoff: AgentHandoff = Field(default_factory=AgentHandoff)
    # 종합 분석 서브에이전트(common_ops_final_synthesis)가 채우는 확장 페이로드.
    # 일반 매니저 응답에서는 None. UI는 존재 여부에 따라 종합 보고서 영역을 렌더링한다.
    synthesis: dict[str, Any] | None = None
    # 도메인별 구조화 산출물(예: trade_area_report.v1, subagent_artifacts).
    # 기본은 빈 dict이며, 알 수 없는 키는 UI가 무시한다.
    artifacts: dict[str, Any] = Field(default_factory=dict)
    # 매니저가 더 정확한 분석을 위해 사용자에게 받고 싶은 입력 목록.
    # common_ops(Aggregator 모드)가 여러 매니저 응답을 통합·중복 제거·그룹핑한 뒤
    # 오케스트레이터가 사용자에게 대화로 묻는다. 빈 리스트는 "충분히 분석함"을 의미.
    missing_inputs: list[MissingInput] = Field(default_factory=list)
