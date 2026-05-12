from app.agents.base import DomainAgent
from app.agents.subagents.funding_investment.common import (
    generic_funding_response,
)
from app.agents.subagents.funding_investment.grant_matching import run_grant_matching
from app.agents.subagents.funding_investment.local_grant import run_local_grant
from app.agents.subagents.funding_investment.notice_monitoring import (
    run_notice_monitoring,
)
from app.agents.subagents.funding_investment.investor_pitch import (
    run_investor_pitch,
)
from app.agents.subagents.funding_investment.policy_loan_guarantee import (
    run_policy_loan_guarantee,
)
from app.agents.subagents.funding_investment.rd_grant_navigation import (
    run_rd_grant_navigation,
)
from app.agents.subagents.funding_investment.valuation_termsheet import (
    run_valuation_termsheet,
)
from app.schemas.agent_contract import AgentRunRequest, AgentRunResponse


class FundingInvestmentManager(DomainAgent):
    manager_id = "funding_investment"
    supported_agent_ids = {
        "funding_investment_grant_matching",
        "funding_investment_notice_monitoring",
        "funding_investment_policy_loan_guarantee",
        "funding_investment_rd_grant_navigation",
        "funding_investment_local_grant",
        "funding_investment_investor_pitch",
        "funding_investment_valuation_termsheet",
    }
    implemented_agent_ids = {
        "funding_investment_grant_matching",
        "funding_investment_notice_monitoring",
        "funding_investment_policy_loan_guarantee",
        "funding_investment_local_grant",
        "funding_investment_rd_grant_navigation",
        "funding_investment_investor_pitch",
        "funding_investment_valuation_termsheet",
    }

    def run(self, request: AgentRunRequest) -> AgentRunResponse:
        if request.agent_id == "funding_investment_grant_matching":
            return run_grant_matching(request)
        if request.agent_id == "funding_investment_notice_monitoring":
            return run_notice_monitoring(request)
        if request.agent_id == "funding_investment_policy_loan_guarantee":
            return run_policy_loan_guarantee(request)
        if request.agent_id == "funding_investment_local_grant":
            return run_local_grant(request)
        if request.agent_id == "funding_investment_rd_grant_navigation":
            return run_rd_grant_navigation(request)
        if request.agent_id == "funding_investment_investor_pitch":
            return run_investor_pitch(request)
        if request.agent_id == "funding_investment_valuation_termsheet":
            return run_valuation_termsheet(request)
        return generic_funding_response(request)
