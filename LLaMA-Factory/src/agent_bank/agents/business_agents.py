from __future__ import annotations

from typing import Any, List

from ..schemas.state import BankAgentState, HumanReview, ToolCall
from ..tools.bank_tools import ToolRegistry
from .agentic_search import AgenticSearchAgent
from .base import BaseAgent


def _join(items: List[Any], default: str = "暂无") -> str:
    return "、".join(str(item) for item in items) if items else default


def _sentences(items: List[Any], default: str = "暂无") -> str:
    cleaned = [str(item).rstrip("。；; ") for item in items]
    return "；".join(cleaned) if cleaned else default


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
                confidence=0.92,
            )
        )

        if state.customer_id:
            txn_result = self.tools.run("query_transactions", customer_id=state.customer_id)
            state.add_evidence(txn_result.evidence)
            state.add_tool_call(
                ToolCall(
                    tool_name="query_transactions",
                    arguments={"customer_id": state.customer_id},
                    output_summary=txn_result.summary,
                    evidence_ids=[item.id for item in txn_result.evidence],
                    confidence=0.86,
                )
            )
        return state


class DataRoomAgent(BaseAgent):
    name = "data_room_agent"

    def __init__(self, tools: ToolRegistry) -> None:
        self.tools = tools

    def run(self, state: BankAgentState) -> BankAgentState:
        outline_result = self.tools.run("build_report_outline", workflow=state.workflow)
        checklist_result = self.tools.run("generate_checklist", workflow=state.workflow, customer=state.customer_profile)
        completeness_result = self.tools.run(
            "score_data_completeness",
            customer=state.customer_profile,
            checklist=checklist_result.data or [],
        )
        state.deterministic_metrics["report_outline"] = outline_result.data
        state.deterministic_metrics["checklist"] = checklist_result.data
        state.deterministic_metrics["data_completeness"] = completeness_result.data
        for tool_name, result in [
            ("build_report_outline", outline_result),
            ("generate_checklist", checklist_result),
            ("score_data_completeness", completeness_result),
        ]:
            state.add_tool_call(
                ToolCall(
                    tool_name=tool_name,
                    arguments={"workflow": state.workflow, "customer_id": state.customer_id},
                    output_summary=result.summary,
                    confidence=0.88,
                )
            )

        score = completeness_result.data.get("score", 0.0)
        missing = completeness_result.data.get("missing_or_pending_documents", [])
        state.agent_outputs[self.name] = (
            f"资料室核验：资料完整性评分{score}，状态为{completeness_result.data.get('interpretation')}。"
            f"报告必备章节包括{_join(outline_result.data)}。"
            f"重点待补资料：{_join(missing)}。"
        )
        return state


class ProductAgent(BaseAgent):
    name = "product_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        customer = state.customer_profile
        needs = customer.get("needs", [])
        products: List[str] = []
        if any("票据" in item for item in needs):
            products.append("银行承兑汇票")
        if any("应收账款" in item for item in needs):
            products.append("应收账款质押/保理融资")
        if any("保函" in item for item in needs):
            products.append("非融资性保函")
        if any("流动资金" in item or "授信" in item for item in needs):
            products.append("流动资金贷款")
        products = products or ["综合授信方案"]

        state.agent_outputs[self.name] = (
            f"产品适配：客户需求为{_join(needs)}，建议组合为{_join(products)}。"
            f"既有产品包括{_join(customer.get('existing_products', []))}，应结合授信敞口"
            f"{customer.get('credit_exposure', '未知')}、经营现金流和押品安排进行额度结构设计。"
        )
        return state


class InvestigationAgent(BaseAgent):
    name = "investigation_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        customer = state.customer_profile
        financials = customer.get("financials", {})
        transactions = customer.get("transactions", [])
        state.agent_outputs[self.name] = (
            f"尽调分析：{customer.get('name', '客户')}所属{customer.get('industry', '未知行业')}，"
            f"年营收{customer.get('annual_revenue', '未知')}，评级{customer.get('rating', '未知')}，"
            f"当前授信敞口{customer.get('credit_exposure', '未知')}。财务观察包括收入增速"
            f"{financials.get('revenue_growth', '未知')}、资产负债率{financials.get('debt_ratio', '未知')}、"
            f"经营现金流{financials.get('operating_cashflow', '未知')}。账户流水观察：{_sentences(transactions)}。"
        )
        return state


class CreditModelingAgent(BaseAgent):
    name = "credit_modeling_agent"

    def __init__(self, tools: ToolRegistry) -> None:
        self.tools = tools

    def run(self, state: BankAgentState) -> BankAgentState:
        limit_result = self.tools.run("assess_credit_limit", customer=state.customer_profile)
        stress_result = self.tools.run("stress_risk_score", customer=state.customer_profile)
        state.deterministic_metrics["credit_limit"] = limit_result.data
        state.deterministic_metrics["stress_risk"] = stress_result.data
        state.add_tool_call(
            ToolCall(
                tool_name="assess_credit_limit",
                arguments={"customer_id": state.customer_id},
                output_summary=limit_result.summary,
                confidence=0.74,
            )
        )
        state.add_tool_call(
            ToolCall(
                tool_name="stress_risk_score",
                arguments={"customer_id": state.customer_id},
                output_summary=stress_result.summary,
                confidence=0.8,
            )
        )
        limit = limit_result.data or {}
        stress = stress_result.data or {}
        state.agent_outputs[self.name] = (
            f"确定性测算：建议参考额度{limit.get('suggested_limit', '待测算')}，"
            f"额度结构为{limit.get('structure', '待确定')}；压力风险分{stress.get('score')}，"
            f"风险等级{stress.get('level')}，压力假设为{_join(stress.get('stress_assumptions', []))}。"
        )
        return state


class CreditReportAgent(BaseAgent):
    name = "credit_report_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        limit = state.deterministic_metrics.get("credit_limit", {})
        checklist = state.deterministic_metrics.get("checklist", [])
        state.agent_outputs[self.name] = (
            f"授信报告要点：建议参考额度{limit.get('suggested_limit', '待测算')}，"
            f"额度结构为{limit.get('structure', '待确定')}，风险缓释为{limit.get('risk_buffer', '待补充')}。"
            f"报告需覆盖客户概况、经营与财务、授信用途、还款来源、担保措施、风险点、合规核验和审批建议。"
            f"资料清单：{_join(checklist)}。"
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
        state.deterministic_metrics["compliance"] = result.data
        state.add_tool_call(
            ToolCall(
                tool_name="check_compliance",
                arguments={"customer_id": state.customer_id, "proposed_product": product_text[:120]},
                output_summary=result.summary,
                evidence_ids=[],
                confidence=0.84,
            )
        )
        state.agent_outputs[self.name] = "合规核验：" + ("；".join(issues) if issues else "未发现硬性阻断项。")
        if issues:
            state.human_review = HumanReview(required=True, reason="存在合规、贸易真实性或集中度风险，需客户经理复核。", status="pending")
        return state


class PostLoanAgent(BaseAgent):
    name = "post_loan_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        customer = state.customer_profile
        flags = customer.get("risk_flags", [])
        notes = customer.get("relationship_manager_notes", [])
        state.agent_outputs[self.name] = (
            f"贷后预警：关注{_join(flags, '账户流水、还款表现和负面舆情')}。"
            f"建议动作：{_join(notes, '维持月度跟踪并复核贷款资金用途')}。"
        )
        return state


class RiskAgent(BaseAgent):
    name = "risk_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        customer = state.customer_profile
        flags = customer.get("risk_flags", [])
        mitigations: List[str] = []
        if any("应收账款" in flag for flag in flags):
            mitigations.append("追加应收账款账龄明细、核心买方确权和回款账户监管")
        if any("集中度" in flag or "单一" in flag for flag in flags):
            mitigations.append("控制单户敞口并设置保证金或阶段性压降安排")
        if any("贸易背景" in flag or "关联交易" in flag for flag in flags):
            mitigations.append("穿透核验合同、发票、物流单据和关联方资金流")
        if any("存货" in flag or "毛利率" in flag for flag in flags):
            mitigations.append("补充库存盘点、存货跌价测试和销售回款计划")
        if not mitigations:
            mitigations.append("维持常规贷后检查频率，跟踪流水、征信和舆情变化")

        state.agent_outputs[self.name] = "风险处置：" + "；".join(mitigations) + "。"
        if flags and not state.human_review.required:
            state.human_review = HumanReview(required=True, reason="存在风险标签，建议人工确认授信建议和缓释措施。", status="pending")
        return state


class BullCaseAgent(BaseAgent):
    name = "bull_case_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        customer = state.customer_profile
        limit = state.deterministic_metrics.get("credit_limit", {})
        state.debate["bull_case"] = (
            f"支持意见：客户评级{customer.get('rating', '未知')}，年营收{customer.get('annual_revenue', '未知')}，"
            f"经营现金流表现为{customer.get('financials', {}).get('operating_cashflow', '未知')}。"
            f"若落实资料清单和回款监管，可按{limit.get('suggested_limit', '测算额度')}推进授信或产品组合。"
        )
        return state


class BearCaseAgent(BaseAgent):
    name = "bear_case_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        stress = state.deterministic_metrics.get("stress_risk", {})
        completeness = state.deterministic_metrics.get("data_completeness", {})
        state.debate["bear_case"] = (
            f"审慎意见：压力风险等级为{stress.get('level')}，风险驱动包括"
            f"{_join(stress.get('drivers', []))}。资料完整性评分{completeness.get('score')}，"
            f"待补资料包括{_join(completeness.get('missing_or_pending_documents', []))}。"
            "在资料未闭环前，应限制提款条件或进入人工复核。"
        )
        return state


class CreditJudgeAgent(BaseAgent):
    name = "credit_judge_agent"

    def run(self, state: BankAgentState) -> BankAgentState:
        stress = state.deterministic_metrics.get("stress_risk", {})
        completeness = state.deterministic_metrics.get("data_completeness", {})
        compliance = state.deterministic_metrics.get("compliance", {})
        decision = "conditional_approve"
        conditions = ["落实资料清单", "执行回款账户监管", "客户经理人工复核风险缓释措施"]
        if stress.get("level") == "high" or completeness.get("score", 0) < 0.6:
            decision = "manual_review"
            conditions.append("暂缓新增提款直至关键资料补齐")
        if compliance.get("status") == "review_required":
            decision = "manual_review"
            conditions.append("完成合规与贸易真实性人工复核")
        state.decision = {
            "decision": decision,
            "conditions": conditions,
            "basis": ["确定性额度测算", "压力风险评分", "资料完整性评分", "合规规则结果", "正反观点审查"],
        }
        state.agent_outputs[self.name] = (
            f"裁决意见：{decision}。前置条件：{_join(conditions)}。"
            f"裁决依据：{_join(state.decision['basis'])}。"
        )
        if decision == "manual_review" and not state.human_review.required:
            state.human_review = HumanReview(required=True, reason="裁决层要求人工复核后再进入审批。", status="pending")
        return state


class ReportComposerAgent(BaseAgent):
    name = "report_composer"

    def run(self, state: BankAgentState) -> BankAgentState:
        evidence_text = "、".join(f"{item.id}({item.title})" for item in state.evidence)
        metrics = state.deterministic_metrics
        sections = [
            f"# {self._title(state)}",
            f"客户：{state.customer_profile.get('name', '未识别客户')}",
            f"工作流：{state.workflow}",
            f"执行计划：{_join(state.task_plan)}",
            state.agent_outputs.get("data_room_agent", ""),
            state.agent_outputs.get("product_agent", ""),
            state.agent_outputs.get("investigation_agent", ""),
            state.agent_outputs.get("credit_modeling_agent", ""),
            state.agent_outputs.get("credit_report_agent", ""),
            state.agent_outputs.get("compliance_agent", ""),
            state.agent_outputs.get("post_loan_agent", ""),
            state.agent_outputs.get("risk_agent", ""),
            f"支持观点：{state.debate.get('bull_case', '')}",
            f"审慎观点：{state.debate.get('bear_case', '')}",
            state.agent_outputs.get("credit_judge_agent", ""),
            f"数字溯源：额度测算={metrics.get('credit_limit', {})}；压力风险={metrics.get('stress_risk', {})}；资料完整性={metrics.get('data_completeness', {})}",
            f"证据引用：{evidence_text}",
            f"人工复核：{state.human_review.status}；{state.human_review.reason}",
        ]
        state.final_report = "\n\n".join(section for section in sections if section)
        return state

    def _title(self, state: BankAgentState) -> str:
        titles = {
            "customer_profile": "客户画像报告",
            "visit_note": "客户拜访纪要",
            "credit_report": "授信调查报告",
            "post_loan_report": "贷后检查报告",
            "compliance_review": "合规核验报告",
        }
        return titles.get(state.workflow, "银行客户经理Agent分析报告")


def build_default_agents(tools: ToolRegistry) -> List[BaseAgent]:
    return [
        CustomerContextAgent(tools),
        DataRoomAgent(tools),
        AgenticSearchAgent(tools),
        ProductAgent(),
        InvestigationAgent(),
        CreditModelingAgent(tools),
        CreditReportAgent(),
        ComplianceAgent(tools),
        PostLoanAgent(),
        RiskAgent(),
        BullCaseAgent(),
        BearCaseAgent(),
        CreditJudgeAgent(),
        ReportComposerAgent(),
    ]
