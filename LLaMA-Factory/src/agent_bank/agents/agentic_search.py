from __future__ import annotations

from ..schemas.state import BankAgentState, ToolCall
from ..tools.bank_tools import ToolRegistry
from .base import BaseAgent


class AgenticSearchAgent(BaseAgent):
    name = "agentic_search"

    def __init__(self, tools: ToolRegistry) -> None:
        self.tools = tools

    def run(self, state: BankAgentState) -> BankAgentState:
        customer = state.customer_profile
        queries = [
            state.user_input,
            state.intent,
            " ".join(customer.get("needs", [])),
            " ".join(customer.get("risk_flags", [])),
            f"{customer.get('industry', '')} 授信 尽调 合规 风险 模板",
        ]
        for query in queries:
            if not query.strip():
                continue
            result = self.tools.run("search_wiki", query=query, limit=4)
            state.add_evidence(result.evidence)
            state.add_tool_call(
                ToolCall(
                    tool_name="search_wiki",
                    arguments={"query": query, "limit": 4},
                    output_summary=result.summary,
                    evidence_ids=[item.id for item in result.evidence],
                    confidence=0.82,
                )
            )
            if len(state.evidence) >= 5:
                break
        return state
