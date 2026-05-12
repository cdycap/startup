from abc import ABC, abstractmethod
from typing import Any

from app.schemas.agent_contract import (
    AgentRunRequest,
    AgentRunResponse,
    OrchestrateRequest,
)


class DomainAgent(ABC):
    """도메인 매니저와 서브에이전트 공통 실행 인터페이스.

    각 도메인 매니저는 다음을 반드시 정의한다.
    - ``manager_id``: ``backend/app/agents/registry.py``의 공식 ID
    - ``supported_agent_ids``: 매니저가 책임지는 서브에이전트 ID 집합
    - ``implemented_agent_ids``: 실제 로직이 구현된 서브에이전트 ID 집합 (보통 supported의 부분집합)
    - ``plan_subagents``: 매니저 내부 서브에이전트 실행 계획. 보통 ``subagent_selector.select_subagents``를 호출한다.
    - ``run``: 단일 서브에이전트 실행 디스패처

    ``plan_subagents``의 기본 구현은 빈 리스트를 반환한다. 빈 리스트면 매니저는
    선택돼도 step이 만들어지지 않으므로, 도메인 매니저는 항상 자기 ``plan_subagents``를
    명시적으로 작성해야 한다. 이는 도메인 책임을 베이스가 가리지 않게 하기 위한 약속이다.
    """

    manager_id: str
    supported_agent_ids: set[str]
    implemented_agent_ids: set[str] = set()

    def plan_subagents(
        self, request: OrchestrateRequest, context: dict[str, Any]
    ) -> list[dict[str, Any]]:
        return []

    @abstractmethod
    def run(self, request: AgentRunRequest) -> AgentRunResponse:
        raise NotImplementedError
