from app.agents.base import DomainAgent
from app.agents.subagents.finance_tax.deduction_strategy import (
    run as run_deduction_strategy,
)
from app.agents.subagents.finance_tax.accounting_calendar import (
    run as run_accounting_calendar,
)
from app.agents.subagents.finance_tax.bep_analysis import run as run_bep_analysis
from app.agents.subagents.finance_tax.cashflow_runway import run as run_cashflow_runway
from app.agents.subagents.finance_tax.initial_cost import run as run_initial_cost
from app.schemas.agent_contract import AgentRunRequest
from app.schemas.agent_contract import OrchestrateRequest
from app.schemas.agent_contract import (
    AgentConfidence,
    AgentFinding,
    AgentNextAction,
    AgentRunResponse,
)


class FinanceTaxManager(DomainAgent):
    manager_id = "finance_tax"
    supported_agent_ids = {
        "finance_tax_initial_cost",
        "finance_tax_bep_analysis",
        "finance_tax_cashflow_runway",
        "finance_tax_accounting_calendar",
        "finance_tax_deduction_strategy",
    }
    implemented_agent_ids = supported_agent_ids

    def plan_subagents(
        self, request: OrchestrateRequest, context: dict[str, object]
    ) -> list[dict[str, str]]:
        business_type = str(context.get("business_type") or "general")
        plans = [
            {
                "agent_id": "finance_tax_initial_cost",
                "objective": f"{business_type} 창업의 초기비용과 예산 적합도 산정",
                "reason": "개업 초기 자금 배분을 먼저 확인해야 합니다.",
            },
            {
                "agent_id": "finance_tax_bep_analysis",
                "objective": f"{business_type} 창업의 손익분기점과 월 매출 기준 확인",
                "reason": "초기비용 이후 손익 구조를 붙여야 합니다.",
            },
            {
                "agent_id": "finance_tax_cashflow_runway",
                "objective": f"{business_type} 창업의 현금흐름과 런웨이 계산",
                "reason": "운영 기간과 월 소진액을 확인해야 합니다.",
            },
            {
                "agent_id": "finance_tax_accounting_calendar",
                "objective": f"{business_type} 창업의 세무·회계·인증 일정 정리",
                "reason": "신고·납부·인증 일정이 운영 리스크에 직접 연결됩니다.",
            },
            {
                "agent_id": "finance_tax_deduction_strategy",
                "objective": f"{business_type} 창업의 세무·노무·보험 공제 분류",
                "reason": "공제와 전문가 검토가 필요한 항목을 먼저 분리해야 합니다.",
            },
        ]
        if context.get("selected_subagents"):
            return plans
        return plans

    def run(self, request: AgentRunRequest) -> AgentRunResponse:
        if request.agent_id == "finance_tax_initial_cost":
            return run_initial_cost(request)
        if request.agent_id == "finance_tax_bep_analysis":
            return run_bep_analysis(request)
        if request.agent_id == "finance_tax_cashflow_runway":
            return run_cashflow_runway(request)
        if request.agent_id == "finance_tax_accounting_calendar":
            return run_accounting_calendar(request)
        if request.agent_id == "finance_tax_deduction_strategy":
            return run_deduction_strategy(request)
        return self._needs_more_input(request)

    def _needs_more_input(self, request: AgentRunRequest) -> AgentRunResponse:
        return AgentRunResponse(
            request_id=request.request_id,
            agent=request.agent_id,
            status="needs_more_input",
            summary="지원하는 재무/세무 서브에이전트 중 선택이 필요합니다.",
            findings=[
                AgentFinding(
                    title="추가 입력 필요",
                    detail="초기비용, BEP, 현금흐름, 세무 일정 중 어떤 항목을 보고 싶은지 지정해야 합니다.",
                    impact="medium",
                )
            ],
            risks=[],
            next_actions=[
                AgentNextAction(
                    title="대상 서브에이전트 선택",
                    owner="user",
                    due_hint="다음 입력",
                    priority="P1",
                )
            ],
            evidence=[],
            confidence=AgentConfidence(
                score=0.5,
                reason="지원 항목은 등록되어 있으나 구체 요청이 없으면 상세 분석을 할 수 없습니다.",
            ),
        )
