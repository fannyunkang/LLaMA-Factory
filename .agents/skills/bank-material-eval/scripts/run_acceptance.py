"""Run independently labelled submission sequences against the interview intake API."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from urllib.request import ProxyHandler, Request, build_opener

SKILL = Path(__file__).resolve().parents[1]
EXAMPLES = SKILL.parents[2] / "LLaMA-Factory/examples"
LABELS = SKILL / "references/cases.json"
OPEN = '<script type="application/json" id="bank-report">'
CASE_OPEN = '<script type="application/json" id="bank-cases">'
REASON_TEXT = {"主体": "主体", "签章": "签章", "编号": "材料编号", "字段": "格式或取值"}


def client(endpoint):
    if not endpoint:
        sys.path.insert(0, str(EXAMPLES))
        from material_desk import assess
        return assess
    http = build_opener(ProxyHandler({}))

    def submit(company, documents):
        body = json.dumps({"company": company, "submissions": documents}).encode()
        req = Request(endpoint.rstrip("/") + "/api/bank/assess", data=body,
                      headers={"Content-Type": "application/json"})
        with http.open(req, timeout=12) as response:
            return json.load(response)
    return submit


def evaluate(labels, assess):
    rows = []
    for case in labels["cases"]:
        company = case["company"]
        profile = labels["companies"][company]
        expected = {pid: set(items) for pid, items in profile["initial"].items()}
        documents = []
        for index, step in enumerate(case["steps"], 1):
            doc = dict(type=case["type"], owner=step.get("owner", profile["name"]),
                       number=step.get("number", case["number"]), value=step["value"], signed=step["signed"])
            documents.append(doc)
            result = assess(company, documents)
            receipt = result["receipts"][-1]
            if result["customer"]["id"] != company or result["count"] != index or any(
                    receipt.get(k) != v for k, v in doc.items()) or not isinstance(receipt.get("issues"), list):
                raise ValueError(f"{case['id']}/{index}: missing or mismatched submission receipt")
            issues = receipt["issues"]
            accepted = not issues
            products = {p["id"]: p for p in result["products"]}
            checks = {"材料判定": accepted == step["valid"], "双产品身份": set(products) == set(expected) and len(result["products"]) == 2}
            reasons = {key for key, fragment in REASON_TEXT.items() if any(fragment in s for s in issues)}
            checks["退回原因"] = set(step["reasons"]) == reasons and all(
                any(frag in issue for frag in REASON_TEXT.values()) for issue in issues)
            cards = []
            for pid, before in expected.items():
                after = before | ({case["type"]} if pid in step["gain"] else set())
                card = products.get(pid, {})
                source, quote = labels["productEvidence"][pid]
                status_ok = (sorted(before) == sorted(card.get("before", []))
                             and sorted(after) == sorted(card.get("after", [])))
                evidence_ok = card.get("source") == source and quote in card.get("clause", "")
                checks[pid + " 状态"] = status_ok
                checks[pid + " 条款"] = evidence_ok
                cards.append(dict(id=pid, title=card.get("title"), before=card.get("before"), after=card.get("after"),
                                  expectedBefore=sorted(before), expectedAfter=sorted(after), source=card.get("source"),
                                  clause=card.get("clause"), expectedQuote=quote))
                expected[pid] = after
            rows.append(dict(case=case["id"], step=index, company=company, companyName=profile["name"],
                             scenario=step["scenario"], receipt=receipt, document=doc, docName=result["documents"][case["type"]]["name"],
                             valid=step["valid"], accepted=accepted, expectedReasons=step["reasons"], issues=issues,
                             checks=checks, passed=all(checks.values()), products=cards))
    return rows


def summarize(rows):
    cells = Counter((row["valid"], row["accepted"]) for row in rows)
    fp, tn = cells[False, True], cells[False, False]
    fn, tp = cells[True, False], cells[True, True]
    return dict(TP=tp, TN=tn, FP=fp, FN=fn, invalid=fp+tn, valid=fn+tp,
                FAR=fp/(tn+fp) if tn+fp else None, FRR=fn/(tp+fn) if tp+fn else None,
                passed=sum(r["passed"] for r in rows), total=len(rows))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--portal", help="Interview portal URL; omit to call the same local assess function")
    ap.add_argument("--out", required=True, type=Path, help="New JSON output file")
    ap.add_argument("--embed", action="store_true", help="Refresh the report inside the bank workbench")
    args = ap.parse_args()
    raw = LABELS.read_bytes().replace(b"\r\n", b"\n")  # Stable across Git checkout line endings.
    data = json.loads(raw)
    rows = evaluate(data, client(args.portal))
    report = dict(utc=datetime.now(timezone.utc).isoformat(), version=data["version"],
                  labelHash=hashlib.sha256(raw).hexdigest(), mode="HTTP" if args.portal else "Python",
                  cases=len(data["cases"]), summary=summarize(rows), rows=rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf8") as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
    if args.embed:
        file = EXAMPLES / "interview/live/bank.html"
        content = file.read_text(encoding="utf8")
        for marker, payload in ((OPEN, report), (CASE_OPEN, dict(data, reasonText=REASON_TEXT))):
            start = content.index(marker) + len(marker)
            end = content.index("</script>", start)
            encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
            content = content[:start]+encoded+content[end:]
        file.write_text(content, encoding="utf8")
    print(json.dumps(report["summary"], ensure_ascii=False))
    return int(report["summary"]["passed"] != len(rows))


if __name__ == "__main__":
    sys.exit(main())
