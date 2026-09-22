from __future__ import annotations

from typing import Dict

from ..schemas.state import BankAgentState


class BankAgentEvaluator:
    def evaluate(self, state: BankAgentState) -> Dict[str, float]:
        evidence_coverage = 1.0 if state.evidence and "证据引用" in state.final_report else 0.0
        report_completeness = sum(
            1
            for key in [
                "data_room_agent",
                "product_agent",
                "investigation_agent",
                "credit_modeling_agent",
                "credit_report_agent",
                "compliance_agent",
                "risk_agent",
                "credit_judge_agent",
            ]
            if state.agent_outputs.get(key)
        ) / 8.0
        tool_success = 1.0 if state.tool_calls else 0.0
        review_gate = 1.0 if state.human_review.required or not state.customer_profile.get("risk_flags") else 0.0
        deterministic_compute = (
            1.0
            if {"credit_limit", "stress_risk", "data_completeness"} <= set(state.deterministic_metrics)
            else 0.0
        )
        debate_coverage = 1.0 if {"bull_case", "bear_case"} <= set(state.debate) and state.decision else 0.0
        return {
            "evidence_coverage": evidence_coverage,
            "report_completeness": report_completeness,
            "tool_success": tool_success,
            "human_review_gate": review_gate,
            "deterministic_compute": deterministic_compute,
            "debate_coverage": debate_coverage,
        }
