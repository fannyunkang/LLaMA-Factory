from __future__ import annotations

from ..schemas.state import BankAgentState
from .base import BaseAgent


class SupervisorAgent(BaseAgent):
    name = "supervisor"

    def run(self, state: BankAgentState) -> BankAgentState:
        text = state.user_input
        if state.workflow != "auto":
            state.intent = state.workflow
        elif any(keyword in text for keyword in ["贷后", "预警", "风险处置", "检查"]):
            state.intent = "post_loan_report"
            state.workflow = "post_loan_report"
        elif any(keyword in text for keyword in ["拜访", "纪要", "面谈"]):
            state.intent = "visit_note"
            state.workflow = "visit_note"
        elif any(keyword in text for keyword in ["合规", "反洗钱", "KYC", "贸易真实性"]):
            state.intent = "compliance_review"
            state.workflow = "compliance_review"
        elif any(keyword in text for keyword in ["授信", "额度", "调查", "贷款", "保函", "票据"]):
            state.intent = "credit_report"
            state.workflow = "credit_report"
        else:
            state.intent = "customer_profile"
            state.workflow = "customer_profile"

        state.task_plan = [
            "识别客户经理当前业务意图与目标工作流",
            "通过客户360只读视图读取客户画像、授信敞口、既有产品和风险标签",
            "建立资料室，读取账户流水摘要、客户经理备注和押品信息，形成经营真实性判断",
            "Agentic Search检索产品、制度、风险规则和报告模板",
            "通过确定性工具完成额度测算、资料完整性评分和压力风险评分",
            "多Agent生成产品适配、尽调分析、合规核验、贷后预警和风险缓释",
            "生成支持观点与审慎观点，再由裁决Agent形成准入/复核建议",
            "对高风险、资料缺失或合规不确定事项进入Human-in-the-loop复核",
            "合成带证据引用、数字溯源、资料清单和裁决条件的标准化业务输出",
        ]
        return state
