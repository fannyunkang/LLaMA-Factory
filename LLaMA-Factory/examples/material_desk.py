"""Structured, fictional document intake for the local banking interview demo."""
from pathlib import Path
import re
import sys
from decimal import Decimal, InvalidOperation

REPO_SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(REPO_SRC))
from agent_bank.tools.bank_tools import GenerateChecklistTool
from agent_bank.wiki.store import WikiStore

STORE = WikiStore()
# These explicit demo checklists turn selected handbook clauses into inspectable fields.
PRODUCTS = {
    "PROD-WC-001": ["order", "contract", "aging", "collection"],
    "PROD-SCF-001": ["aging", "confirmation", "collection", "pledge"],
    "PROD-BILL-001": ["contract", "invoice", "delivery", "deposit"],
    "PROD-LG-001": ["contract", "schedule", "guarantee", "deposit"],
}
CASES = {
    "CUST-1001": (["PROD-WC-001", "PROD-SCF-001"], ["contract", "aging"]),
    "CUST-1002": (["PROD-BILL-001", "PROD-WC-001"], ["contract", "invoice"]),
    "CUST-1003": (["PROD-WC-001", "PROD-BILL-001"], ["order", "delivery"]),
    "CUST-1004": (["PROD-LG-001", "PROD-WC-001"], ["contract", "schedule"]),
}
# Name, business field, example value, validation mode
DOCS = {
    "order": ("采购订单", "订单金额（万元）", "80", "positive"),
    "contract": ("销售／采购合同", "合同金额（万元）", "120", "positive"),
    "aging": ("应收账款账龄明细", "最长账龄（天）", "90", "days"),
    "collection": ("回款流水", "本期回款金额（万元）", "48", "positive"),
    "confirmation": ("应收账款确权函", "买方确认金额（万元）", "62", "positive"),
    "pledge": ("质押登记查询回执", "查询登记编号", "REG-2026-014", "code"),
    "invoice": ("交易发票", "开票金额（万元）", "68", "positive"),
    "delivery": ("物流／验收单据", "签收批次数", "3", "count"),
    "deposit": ("保证金来源说明", "保证金比例（%）", "30", "percent"),
    "schedule": ("项目进度说明", "已完成进度（%）", "45", "percent"),
    "guarantee": ("保证责任条款", "保证期限（天）", "180", "days"),
}


def catalog():
    return [{"id":c["id"], "name":c["name"]} for c in STORE.customers if c["id"] in CASES]


def problems(doc, company):
    name, label, _, mode = DOCS[doc["type"]]
    issues = []
    if doc["owner"] != company["name"]:
        issues.append("材料主体与当前企业不一致")
    if not re.fullmatch(r"[\w./-]{3,64}", doc["number"]):
        issues.append("材料编号需为 3 至 64 个字母、数字、汉字或编号分隔符")
    if not doc["signed"]:
        issues.append("缺少签章或确认记录")
    value = doc["value"]
    if mode == "code":
        valid = re.fullmatch(r"[\w-]{3,64}", value)
    else:
        try:
            number = Decimal(value)
            valid = number.is_finite() and number > 0
            if mode == "percent": valid = valid and number <= 100
            if mode in ("days","count"): valid = valid and number == number.to_integral_value()
        except InvalidOperation:
            valid = False
    if not valid:
        issues.append(f"请核对{label}的格式或取值")
    return issues


def assess(customer_id, submissions):
    if customer_id not in CASES or not isinstance(submissions, list) or len(submissions) > 60:
        raise ValueError("请选择有效企业，每轮最多可提交 60 份演示材料")
    company = next(c for c in STORE.customers if c["id"] == customer_id)
    product_ids, seeded = CASES[customer_id]
    types = list(dict.fromkeys(t for p in product_ids for t in PRODUCTS[p]))
    records = []
    accepted = {}

    def snapshot():
        return {p: [t for t in PRODUCTS[p] if t in accepted] for p in product_ids}

    def register(doc, source):
        issues = problems(doc, company)
        entry = {**doc, "source":source, "issues":issues}
        records.append(entry)
        if not issues:
            accepted[doc["type"]] = entry

    for t in seeded:
        register({"type":t,"owner":company["name"],"number":f"{customer_id}-{t.upper()}-01",
                  "signed":True,"value":DOCS[t][2]}, "初始档案")
    before = snapshot()
    for i, raw in enumerate(submissions):
        if not isinstance(raw, dict) or raw.get("type") not in types or type(raw.get("signed")) is not bool:
            raise ValueError("材料类型或签章状态无效")
        doc = {"type":raw["type"],"signed":raw["signed"]}
        for key in ("owner","number","value"):
            if not isinstance(raw.get(key),str) or len(raw[key]) > 100:
                raise ValueError("材料字段格式错误")
            doc[key] = raw[key].strip()
        if i == len(submissions)-1: before = snapshot()
        register(doc, "现场补交")
    cards = []
    for pid in product_ids:
        page = STORE.read_page(pid)
        cards.append({"title":page.title,"source":page.source,"clause":page.content,
                      "id":pid,"before":before[pid],"items":PRODUCTS[pid],
                      "after":[t for t in PRODUCTS[pid] if t in accepted]})
    return {"customer":{k:company[k] for k in ("id","name","industry","risk_flags")},
            "products":cards,"receipts":records,"count":len(submissions),
            "documents":{t:dict(zip(("name","label","example"),DOCS[t][:3])) for t in types},
            "workflowList":GenerateChecklistTool().run("credit_report",company).data}
