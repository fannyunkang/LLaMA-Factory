from __future__ import annotations

from typing import List

from ..schemas.state import BankAgentState, HumanReview, ToolCall
from ..tools.bank_tools import ToolRegistry
from .agentic_search import AgenticSearchAgent
from .base import BaseAgent


class CustomerContextAgent(BaseAgent):
    name = "customer_context"

    def __init__(self, tools: ToolRegistry) -> None:
        self.tools = tools

    def run(self, state: BankAgentState) -> BankAgentState:
        result = self.tools.run("query_customer", query=state.user_input)
        if result.data:
            state.customer_id = result.data["id"]
            state.customer_profile = result.data
        state.add_evidence(result.evidence)
        state.add_tool_call(
            ToolCall(
                tool_name="query_customer",
                arguments={"query": state.user_input},
                output_summary=result.summary,
                evidence_ids=[item.id for item in result.evidence],
                confidence=0.9,
            )
        )
        return state


class ProductAgent(BaseAgent):
    name = "product_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        needs = "、".join(state.customer_profile.get("needs", []))
        state.agent_outputs[self.name] = (
            f"产品方案：客户需求为{needs or '综合授信支持'}，建议优先匹配流动资金贷款和票据结算产品，"
            "并结合真实贸易背景、回款周期和保证金安排确定组合方案。"
        )
        return state


class InvestigationAgent(BaseAgent):
    name = "investigation_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        customer = state.customer_profile
        state.agent_outputs[self.name] = (
            f"尽调分析：{customer.get('name', '客户')}所属{customer.get('industry', '未知行业')}，"
            f"年营收{customer.get('annual_revenue', '未知')}，当前授信敞口{customer.get('credit_exposure', '未知')}。"
            f"近期情况：{customer.get('recent_notes', '暂无')}。"
        )
        return state


class CreditReportAgent(BaseAgent):
    name = "credit_report_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        state.agent_outputs[self.name] = (
            "授信报告要点：围绕客户概况、经营分析、财务表现、授信用途、还款来源、担保措施、"
            "风险点和审批建议组织材料；所有结论需引用客户信息和制度证据。"
        )
        return state


class ComplianceAgent(BaseAgent):
    name = "compliance_agent"

    def __init__(self, tools: ToolRegistry) -> None:
        self.tools = tools

    def run(self, state: BankAgentState) -> BankAgentState:
        product_text = state.agent_outputs.get("product_agent", "")
        result = self.tools.run("check_compliance", customer=state.customer_profile, proposed_product=product_text)
        issues = result.data.get("issues", []) if result.data else []
        state.add_tool_call(
            ToolCall(
                tool_name="check_compliance",
                arguments={"customer_id": state.customer_id, "proposed_product": product_text[:80]},
                output_summary=result.summary,
                evidence_ids=[],
                confidence=0.82,
            )
        )
        state.agent_outputs[self.name] = "合规核验：" + ("；".join(issues) if issues else "未发现硬性阻断项。")
        if issues:
            state.human_review = HumanReview(required=True, reason="合规或集中度风险需要客户经理复核", status="pending")
        return state


class PostLoanAgent(BaseAgent):
    name = "post_loan_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        flags = "、".join(state.customer_profile.get("risk_flags", []))
        state.agent_outputs[self.name] = f"贷后预警：关注{flags or '账户流水、还款表现和负面舆情'}，建议设置月度跟踪。"
        return state


class RiskAgent(BaseAgent):
    name = "risk_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        flags = state.customer_profile.get("risk_flags", [])
        mitigations: List[str] = []
        if flags:
            mitigations.extend(["追加核心订单或回款流水佐证", "控制单户敞口", "落实保证金或担保缓释"])
        else:
            mitigations.append("维持常规贷后检查频率")
        state.agent_outputs[self.name] = "风险处置：" + "；".join(mitigations) + "。"
        if flags and not state.human_review.required:
            state.human_review = HumanReview(required=True, reason="存在风险标识，建议人工确认授信建议", status="pending")
        return state


class ReportComposerAgent(BaseAgent):
    name = "report_composer"

    def run(self, state: BankAgentState) -> BankAgentState:
        evidence_text = "、".join(f"{item.id}({item.title})" for item in state.evidence)
        sections = [
            f"# {self._title(state)}",
            f"客户：{state.customer_profile.get('name', '未识别客户')}",
            f"意图：{state.intent}",
            state.agent_outputs.get("product_agent", ""),
            state.agent_outputs.get("investigation_agent", ""),
            state.agent_outputs.get("credit_report_agent", ""),
            state.agent_outputs.get("compliance_agent", ""),
            state.agent_outputs.get("post_loan_agent", ""),
            state.agent_outputs.get("risk_agent", ""),
            f"证据引用：{evidence_text}",
            f"人工复核：{state.human_review.status}；{state.human_review.reason}",
        ]
        state.final_report = "\n\n".join(section for section in sections if section)
        return state

    def _title(self, state: BankAgentState) -> str:
        titles = {
            "customer_profile": "客户画像报告",
            "visit_note": "拜访纪要",
            "credit_report": "授信调查报告",
            "post_loan_report": "贷后检查报告",
        }
        return titles.get(state.workflow, "银行客户经理 Agent 分析报告")


def build_default_agents(tools: ToolRegistry) -> List[BaseAgent]:
    return [
        CustomerContextAgent(tools),
        AgenticSearchAgent(tools),
        ProductAgent(),
        InvestigationAgent(),
        CreditReportAgent(),
        ComplianceAgent(tools),
        PostLoanAgent(),
        RiskAgent(),
        ReportComposerAgent(),
    ]

