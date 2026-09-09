from __future__ import annotations

from ..schemas.state import BankAgentState


class BaseAgent:
    name = "base_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        raise NotImplementedError

