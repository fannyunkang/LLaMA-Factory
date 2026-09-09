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
    description = "Read customer profile and recent account-manager notes."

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
                source="客户信息只读视图",
                content=customer["recent_notes"],
            )
        ]
        return ToolResult(summary=f"Loaded customer {customer['name']}", data=customer, evidence=evidence)


class CheckComplianceTool(BaseTool):
    name = "check_compliance"
    description = "Run rule-based compliance checks for generated banking reports."

    def run(self, customer: Dict[str, Any], proposed_product: str = "") -> ToolResult:
        issues = []
        if "票据" in proposed_product and "票据结算" not in "".join(customer.get("needs", [])):
            issues.append("产品需求与客户已登记需求不完全一致，建议补充贸易背景材料。")
        if any("集中度" in flag or "单一" in flag for flag in customer.get("risk_flags", [])):
            issues.append("存在集中度风险，需在授信报告中披露并提出缓释措施。")
        status = "pass" if not issues else "review_required"
        return ToolResult(summary=f"Compliance status: {status}", data={"status": status, "issues": issues})


class ToolRegistry:
    def __init__(self, tools: List[BaseTool]) -> None:
        self.tools = {tool.name: tool for tool in tools}

    @classmethod
    def default(cls) -> "ToolRegistry":
        store = WikiStore()
        return cls([SearchWikiTool(store), ReadWikiPageTool(store), QueryCustomerTool(store), CheckComplianceTool()])

    def run(self, tool_name: str, **kwargs: Any) -> ToolResult:
        if tool_name not in self.tools:
            raise KeyError(f"Unknown tool: {tool_name}")
        return self.tools[tool_name].run(**kwargs)

    def names(self) -> List[str]:
        return sorted(self.tools)

