from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..schemas.state import Evidence
from ..wiki.store import WikiStore


class ToolResult:
    def __init__(self, summary: str, data: Any, evidence: Optional[List[Evidence]] = None) -> None:
        self.summary = summary
        self.data = data
        self.evidence = evidence or []


class BaseTool:
    name = "base_tool"
    description = ""
    read_only = True

    def run(self, **kwargs: Any) -> ToolResult:
        raise NotImplementedError


class SearchWikiTool(BaseTool):
    name = "search_wiki"
    description = "Search product, policy, risk rule and report-template wiki pages."

    def __init__(self, store: WikiStore) -> None:
        self.store = store

    def run(self, query: str, limit: int = 5) -> ToolResult:
        evidence = self.store.search(query, limit=limit)
        return ToolResult(
            summary=f"Found {len(evidence)} wiki pages for query: {query}",
            data=[item.__dict__ for item in evidence],
            evidence=evidence,
        )


class ReadWikiPageTool(BaseTool):
    name = "read_wiki_page"
    description = "Read one wiki page by unique ID."

    def __init__(self, store: WikiStore) -> None:
        self.store = store

    def run(self, page_id: str) -> ToolResult:
        page = self.store.read_page(page_id)
        if page is None:
            return ToolResult(summary=f"Wiki page not found: {page_id}", data=None)
        return ToolResult(summary=f"Read wiki page {page_id}: {page.title}", data=page.__dict__, evidence=[page])


class QueryCustomerTool(BaseTool):
    name = "query_customer"
    description = "Read customer profile, exposure, product holdings, notes and risk flags."

    def __init__(self, store: WikiStore) -> None:
        self.store = store

    def run(self, query: str) -> ToolResult:
        customer = self.store.find_customer(query)
        if customer is None:
            return ToolResult(summary="Customer not found", data=None)
        evidence = [
            Evidence(
                id=customer["id"],
                title=customer["name"],
                source="客户360只读视图",
                content=customer["recent_notes"],
            )
        ]
        return ToolResult(summary=f"Loaded customer {customer['name']}", data=customer, evidence=evidence)


class QueryTransactionsTool(BaseTool):
    name = "query_transactions"
    description = "Read summarized settlement-account transactions and cash-flow observations."

    def __init__(self, store: WikiStore) -> None:
        self.store = store

    def run(self, customer_id: str) -> ToolResult:
        customer = self.store.find_customer(customer_id)
        if customer is None:
            return ToolResult(summary=f"Customer not found: {customer_id}", data=None)
        transactions = customer.get("transactions", [])
        evidence = [
            Evidence(
                id=f"{customer['id']}-TXN",
                title=f"{customer['name']}账户流水摘要",
                source="交易流水分析只读视图",
                content="；".join(transactions),
            )
        ]
        return ToolResult(summary=f"Loaded {len(transactions)} transaction observations", data=transactions, evidence=evidence)


class GenerateChecklistTool(BaseTool):
    name = "generate_checklist"
    description = "Generate required document checklist for a banking workflow."

    BASE_ITEMS = ["营业执照", "公司章程", "征信授权", "近两年财务报表", "近12个月主要结算账户流水"]
    WORKFLOW_ITEMS = {
        "credit_report": ["授信用途说明", "销售合同/采购合同", "应收账款明细", "担保或押品资料", "还款来源说明"],
        "visit_note": ["拜访纪要", "客户需求记录", "产品适配说明", "后续跟进事项"],
        "post_loan_report": ["贷款资金用途凭证", "库存或项目进度材料", "回款流水", "风险事项整改说明"],
        "customer_profile": ["客户组织架构", "实际控制人信息", "既有产品清单", "客户经理维护记录"],
        "compliance_review": ["受益所有人识别", "反洗钱名单筛查", "交易背景证明", "资金用途合规说明"],
    }

    def run(self, workflow: str, customer: Dict[str, Any]) -> ToolResult:
        items = list(self.BASE_ITEMS)
        items.extend(self.WORKFLOW_ITEMS.get(workflow, self.WORKFLOW_ITEMS["credit_report"]))
        if any("票据" in need for need in customer.get("needs", [])):
            items.extend(["发票", "物流/验收单据", "保证金来源说明"])
        if any("应收账款" in need for need in customer.get("needs", [])):
            items.extend(["应收账款确权材料", "核心买方回款记录", "质押登记材料"])
        items = list(dict.fromkeys(items))
        return ToolResult(summary=f"Generated checklist with {len(items)} items", data=items)


class AssessCreditLimitTool(BaseTool):
    name = "assess_credit_limit"
    description = "Produce a rule-based indicative credit limit suggestion."

    RATING_BASE = {"A": 5200, "A-": 3800, "BBB+": 2400, "BBB": 1200}

    def run(self, customer: Dict[str, Any]) -> ToolResult:
        rating = customer.get("rating", "BBB")
        base_limit = self.RATING_BASE.get(rating, 1000)
        risk_flags = customer.get("risk_flags", [])
        limit = max(500, base_limit - len(risk_flags) * 250)
        if "近12个月净流出" in str(customer.get("financials", {}).get("operating_cashflow", "")):
            limit = max(500, limit - 300)
        suggestion = {
            "suggested_limit": f"{limit}万元",
            "structure": "短期流动资金贷款+票据/保函组合" if limit >= 2000 else "存量额度重检或低风险敞口",
            "risk_buffer": "设置保证金、押品或核心回款账户监管" if risk_flags else "常规贷后跟踪",
            "basis": ["客户评级", "经营现金流", "当前授信敞口", "风险标签数量", "担保及押品情况"],
        }
        return ToolResult(summary=f"Suggested indicative credit limit: {suggestion['suggested_limit']}", data=suggestion)


class ScoreDataCompletenessTool(BaseTool):
    name = "score_data_completeness"
    description = "Calculate data completeness and missing document signals for credit workflow."

    REQUIRED_FIELDS = ["rating", "annual_revenue", "credit_exposure", "financials", "transactions", "collateral"]

    def run(self, customer: Dict[str, Any], checklist: List[str]) -> ToolResult:
        present_fields = [field for field in self.REQUIRED_FIELDS if customer.get(field)]
        profile_score = round(len(present_fields) / len(self.REQUIRED_FIELDS), 2)
        high_priority_missing = [
            item
            for item in checklist
            if any(keyword in item for keyword in ["确权", "物流", "发票", "押品", "反洗钱", "征信"])
        ]
        score = max(0.0, round(profile_score - min(len(high_priority_missing), 4) * 0.06, 2))
        result = {
            "score": score,
            "present_fields": present_fields,
            "missing_or_pending_documents": high_priority_missing,
            "interpretation": "资料较完整" if score >= 0.75 else "关键资料仍需补充",
        }
        return ToolResult(summary=f"Data completeness score: {score}", data=result)


class StressRiskScoreTool(BaseTool):
    name = "stress_risk_score"
    description = "Calculate deterministic risk score under simple banking stress assumptions."

    def run(self, customer: Dict[str, Any]) -> ToolResult:
        flags = customer.get("risk_flags", [])
        financials = customer.get("financials", {})
        score = 35 + len(flags) * 12
        if "净流出" in str(financials.get("operating_cashflow", "")):
            score += 18
        if any("下降" in flag or "放缓" in flag for flag in flags):
            score += 10
        if any("集中度" in flag or "单一" in flag for flag in flags):
            score += 8
        score = min(score, 95)
        level = "low"
        if score >= 70:
            level = "high"
        elif score >= 50:
            level = "medium"
        result = {
            "score": score,
            "level": level,
            "drivers": flags or ["未识别明显风险标签"],
            "stress_assumptions": ["回款延迟30天", "新增融资不可续作", "核心客户付款集中度上升"],
        }
        return ToolResult(summary=f"Stress risk score: {score} ({level})", data=result)


class BuildReportOutlineTool(BaseTool):
    name = "build_report_outline"
    description = "Build workflow-specific report outline with mandatory sections."

    OUTLINES = {
        "credit_report": [
            "客户概况",
            "经营与行业分析",
            "财务与现金流分析",
            "授信用途与额度测算",
            "还款来源与押品安排",
            "风险点与缓释措施",
            "合规核验",
            "裁决意见与审批建议",
            "证据引用",
        ],
        "post_loan_report": [
            "贷后检查结论",
            "资金用途复核",
            "经营与流水变化",
            "预警信号",
            "风险处置计划",
            "人工复核事项",
        ],
        "visit_note": ["拜访背景", "客户诉求", "产品适配", "资料缺口", "后续跟进计划"],
        "compliance_review": ["核验对象", "KYC与受益所有人", "贸易真实性", "资金用途", "人工复核结论"],
    }

    def run(self, workflow: str) -> ToolResult:
        outline = self.OUTLINES.get(workflow, self.OUTLINES["credit_report"])
        return ToolResult(summary=f"Built report outline with {len(outline)} sections", data=outline)


class CheckComplianceTool(BaseTool):
    name = "check_compliance"
    description = "Run rule-based compliance checks for generated banking reports."

    def run(self, customer: Dict[str, Any], proposed_product: str = "") -> ToolResult:
        issues = []
        needs = "".join(customer.get("needs", []))
        flags = "".join(customer.get("risk_flags", []))
        if "票据" in proposed_product and "票据" not in needs:
            issues.append("拟推荐票据产品与客户已登记需求不完全一致，需补充贸易背景和客户确认材料。")
        if any(keyword in flags for keyword in ["集中度", "关联交易", "贸易背景"]):
            issues.append("存在集中度、关联交易或贸易真实性风险，需触发客户经理人工复核。")
        if "反洗钱" in proposed_product or "外汇" in proposed_product:
            issues.append("涉及反洗钱或外汇适当性要求，需留存名单筛查、风险揭示和适当性评估记录。")
        status = "pass" if not issues else "review_required"
        return ToolResult(summary=f"Compliance status: {status}", data={"status": status, "issues": issues})


class ToolRegistry:
    def __init__(self, tools: List[BaseTool]) -> None:
        self.tools = {tool.name: tool for tool in tools}

    @classmethod
    def default(cls) -> "ToolRegistry":
        store = WikiStore()
        return cls(
            [
                SearchWikiTool(store),
                ReadWikiPageTool(store),
                QueryCustomerTool(store),
                QueryTransactionsTool(store),
                GenerateChecklistTool(),
                AssessCreditLimitTool(),
                ScoreDataCompletenessTool(),
                StressRiskScoreTool(),
                BuildReportOutlineTool(),
                CheckComplianceTool(),
            ]
        )

    def run(self, tool_name: str, **kwargs: Any) -> ToolResult:
        if tool_name not in self.tools:
            raise KeyError(f"Unknown tool: {tool_name}")
        return self.tools[tool_name].run(**kwargs)

    def names(self) -> List[str]:
        return sorted(self.tools)
