"""Exercise the shared interview homepage, real bank API and independently labelled UI."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import expect, sync_playwright


def verify(portal, reference, screenshot=None, check_rate_directions=False):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1400, "height": 960})
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(portal)
        company = page.locator("#bank-company")
        for cid in sorted({row["company"] for row in reference["rows"]}):
            company.select_option(cid)
            case_ids = {r["case"] for r in reference["rows"] if r["company"] == cid}
            assert set(page.locator("#bank-case option").evaluate_all("opts=>opts.map(o=>o.value)")) == case_ids
        company.select_option("CUST-1001")
        page.locator("#bank-case").select_option("A01")
        page.get_by_role("button", name="进入材料验收测试工作台").click()
        expect(page.locator("#testExpected")).to_contain_text("主体")
        expect(page.locator("#testProducts article")).to_have_count(2)
        submit = page.get_by_role("button", name="提交并核对", exact=True)
        for i, ref in enumerate(row for row in reference["rows"] if row["case"] == "A01"):
            if i:
                page.locator("#testNext").click()
            expect(page.locator("#testMatch")).to_contain_text(f"原序列第 {i+1} 步")
            submit.click()
            expect(page.locator("#testReceipt")).to_contain_text(f"原用例第 {i+1} 步 · 全项通过")
            for reason in ref["issues"]:
                expect(page.locator("#testReceipt")).to_contain_text(reason)
            for card, expected in zip(page.locator("#testProducts article").all(), ref["products"]):
                expect(card).to_contain_text(expected["expectedQuote"])
                if i == 2:
                    expect(card.locator("dt").filter(has_text="本次新增").locator("+ dd")).to_have_text("回款流水")
            if i == 2 and screenshot:
                page.screenshot(path=str(screenshot), full_page=True)

        # A manually edited value should keep the real receipt, but carry no frozen label.
        page.locator("#testCompany").select_option("CUST-1003")
        page.locator("#testCase").select_option("C02")
        expect(page.locator("#testField")).to_contain_text("开票金额")
        page.locator("#testValue").fill("-0.02")
        submit.click()
        expect(page.locator("#testReceipt")).to_contain_text("自定义提交")
        expect(page.locator("#testReceipt")).to_contain_text("退回原因")
        page.locator("#testValue").fill("12.34")
        submit.click()
        expect(page.locator("#testReceipt")).to_contain_text("第 2 份 · 交易发票 · 接收")
        expect(page.locator("#testReceipt")).to_contain_text("无独立标注")
        page.locator("#testRun").click()
        expect(page.locator("#testBatch")).to_contain_text("本次现场实测完成", timeout=90000)
        expected_summary = reference["summary"]
        expect(page.locator("#testTotals")).to_contain_text(f"全项通过 {expected_summary['passed']}/{expected_summary['total']}")
        rows = [json.loads(text) for text in page.locator("#testRows pre").all_text_contents()]
        assert len(rows) == len(reference["rows"])
        for actual, ref in zip(rows, reference["rows"]):
            for key in ("case", "step", "scenario", "accepted", "valid", "passed", "checks"):
                assert actual[key] == ref[key], (ref["case"], ref["step"], key)
            assert actual["receipt"]["issues"] == ref["issues"]
            for product in ref["products"]:
                card = next(p for p in actual["products"] if p["id"] == product["id"])
                for key in ("before", "after", "clause", "source"):
                    assert card[key] == product[key]
        for index, (errors_key, count_key) in enumerate([("FP", "invalid"), ("FN", "valid")]):
            expect(page.locator("#testMetrics .rate").nth(index)).to_contain_text(
                f"{expected_summary[errors_key]} / {expected_summary[count_key]}")
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        print(f"Browser verified {len(rows)} labelled submissions, two-product evidence, corrected custom inputs, and responsive layout.")
        if check_rate_directions:
            # Change only the browser test's private copy of three HTTP responses.
            def vary_receipt(route):
                response = route.fetch()
                data = response.json()
                docs = route.request.post_data_json["submissions"]
                if docs and docs[-1]["number"] == "TEST-A01" and len(docs) <= 3:
                    data["receipts"][-1]["issues"] = [] if len(docs) <= 2 else ["缺少签章或确认记录"]
                route.fulfill(response=response, json=data)

            page.route("**/api/bank/assess", vary_receipt)
            with page.expect_response(lambda r: r.url.endswith("/api/bank/assess")):
                page.locator("#testRun").click()
            expect(page.locator("#testBatch")).to_contain_text("本次现场实测完成", timeout=90000)
            expect(page.locator("#testMetrics .rate").nth(0)).to_contain_text("2 / 13")
            expect(page.locator("#testMetrics .rate").nth(1)).to_contain_text("1 / 11")
            expect(page.locator("#testTotals")).to_contain_text("全项通过 21/24")
            print("Separate UI-only fault check verified FAR 2/13 and FRR 1/11.")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portal", default="http://127.0.0.1:8766/")
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--check-rate-directions", action="store_true",
                        help="Also exercise nonzero metric cells using browser-only test doubles")
    args = parser.parse_args()
    verify(args.portal, json.loads(args.reference.read_text(encoding="utf8")), args.screenshot, args.check_rate_directions)
