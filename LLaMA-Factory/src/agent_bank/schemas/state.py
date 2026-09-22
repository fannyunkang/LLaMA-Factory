from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Evidence:
    id: str
    title: str
    source: str
    content: str


@dataclass
class ToolCall:
    tool_name: str
    arguments: Dict[str, Any]
    output_summary: str
    evidence_ids: List[str] = field(default_factory=list)
    confidence: float = 0.0


@dataclass
class HumanReview:
    required: bool = False
    reason: str = ""
    status: str = "not_required"
    reviewer_note: str = ""


@dataclass
class BankAgentState:
    user_input: str
    workflow: str = "auto"
    customer_id: Optional[str] = None
    intent: str = "unknown"
    task_plan: List[str] = field(default_factory=list)
    customer_profile: Dict[str, Any] = field(default_factory=dict)
    deterministic_metrics: Dict[str, Any] = field(default_factory=dict)
    evidence: List[Evidence] = field(default_factory=list)
    tool_calls: List[ToolCall] = field(default_factory=list)
    agent_outputs: Dict[str, str] = field(default_factory=dict)
    debate: Dict[str, str] = field(default_factory=dict)
    decision: Dict[str, Any] = field(default_factory=dict)
    final_report: str = ""
    human_review: HumanReview = field(default_factory=HumanReview)
    trace_id: str = ""
    errors: List[str] = field(default_factory=list)

    def add_evidence(self, items: List[Evidence]) -> None:
        existing = {item.id for item in self.evidence}
        for item in items:
            if item.id not in existing:
                self.evidence.append(item)
                existing.add(item.id)

    def add_tool_call(self, call: ToolCall) -> None:
        self.tool_calls.append(call)
