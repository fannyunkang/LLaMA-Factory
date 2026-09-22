from __future__ import annotations

from typing import Dict

from ..graph.state_graph import create_default_graph
from ..schemas.state import BankAgentState


class BankWorkflowRunner:
    def __init__(self, trace_dir: str = "agent_bank_traces") -> None:
        self.graph = create_default_graph(trace_dir=trace_dir)

    def run(self, user_input: str, workflow: str = "auto") -> BankAgentState:
        return self.graph.invoke(BankAgentState(user_input=user_input, workflow=workflow))

    def run_named_workflow(self, name: str, customer_query: str) -> BankAgentState:
        workflow_map: Dict[str, str] = {
            "customer-profile": "customer_profile",
            "visit-note": "visit_note",
            "credit-report": "credit_report",
            "post-loan-report": "post_loan_report",
            "compliance-review": "compliance_review",
            "product-solution": "credit_report",
            "risk-review": "post_loan_report",
        }
        workflow = workflow_map.get(name, name)
        return self.run(customer_query, workflow=workflow)
