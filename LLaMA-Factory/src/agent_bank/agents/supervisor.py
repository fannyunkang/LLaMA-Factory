from __future__ import annotations

from ..schemas.state import BankAgentState
from .base import BaseAgent


class SupervisorAgent(BaseAgent):
    name = "supervisor"

    def run(self, state: BankAgentState) -> BankAgentState:
        text = state.user_input
        if state.workflow != "auto":
            state.intent = state.workflow
        elif "贷后" in text or "预警" in text or "检查" in text:
            state.intent = "post_loan_report"
            state.workflow = "post_loan_report"
        elif "拜访" in text or "纪要" in text:
            state.intent = "visit_note"
            state.workflow = "visit_note"
        elif "授信" in text or "调查" in text or "报告" in text:
            state.intent = "credit_report"
            state.workflow = "credit_report"
        else:
            state.intent = "customer_profile"
            state.workflow = "customer_profile"

        state.task_plan = [
            "识别客户与业务意图",
            "通过只读工具查询客户信息",
            "Agentic Search 检索产品、制度、风险规则和模板",
            "多 Agent 并行生成产品、尽调、授信、合规、贷后和风险结论",
            "对高风险结论进入 Human-in-the-loop 复核",
            "合成带证据引用的标准化业务输出",
        ]
        return state

