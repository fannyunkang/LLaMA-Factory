from __future__ import annotations

from ..schemas.state import BankAgentState, ToolCall
from ..tools.bank_tools import ToolRegistry
from .base import BaseAgent


class AgenticSearchAgent(BaseAgent):
    name = "agentic_search"

    def __init__(self, tools: ToolRegistry) -> None:
        self.tools = tools

    def run(self, state: BankAgentState) -> BankAgentState:
        queries = [state.user_input, state.intent, "授信 合规 风险 产品 报告"]
        for query in queries:
            result = self.tools.run("search_wiki", query=query, limit=3)
            state.add_evidence(result.evidence)
            state.add_tool_call(
                ToolCall(
                    tool_name="search_wiki",
                    arguments={"query": query, "limit": 3},
                    output_summary=result.summary,
                    evidence_ids=[item.id for item in result.evidence],
                    confidence=0.78,
                )
            )
            if len(state.evidence) >= 3:
                break
        return state

