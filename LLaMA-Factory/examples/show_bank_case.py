"""Run one synthetic banking case, write the workflow trace and render an offline report."""
import argparse
from dataclasses import asdict
from datetime import datetime
from html import escape
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser()
    local = Path(__file__).resolve().parents[1] / "src"
    parser.add_argument("--src", type=Path, default=local)
    parser.add_argument("--out", type=Path, default=Path("bank-interview"))
    args = parser.parse_args()
    sys.path.insert(0, str(args.src))
    from agent_bank.workflows.bank_workflows import BankWorkflowRunner
    from agent_bank.evals.evaluator import BankAgentEvaluator

    out = args.out / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    out.mkdir(parents=True)
    state = BankWorkflowRunner(trace_dir=str(out)).run("为杭州星河精密制造有限公司生成授信调查报告")
    scores = BankAgentEvaluator().evaluate(state)
    data = asdict(state)
    (out/"result.json").write_text(json.dumps({"state": data, "scores": scores}, ensure_ascii=False, indent=2), encoding="utf8")
    cards = "".join(f'<details><summary>{escape(tool["tool_name"])}</summary><p>{escape(tool["output_summary"])}</p><small>关联证据　{escape("、".join(tool["evidence_ids"]) or "无")}</small></details>' for tool in data["tool_calls"])
    evidence = "".join(f'<li><b>{escape(e["title"])}</b> · {escape(e["id"])}<br>{escape(e["content"])}</li>' for e in data["evidence"])
    limit = data["deterministic_metrics"]["credit_limit"]
    review = data["human_review"]
    report = escape(state.final_report)
    (out/"index.html").write_text(f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>授信调查 · 案例工作台</title>
<style>*{{box-sizing:border-box}}body{{font:16px/1.75 "Microsoft YaHei",sans-serif;color:#1a3240;background:#f3f5f6;margin:0}}main,header>div{{max-width:1020px;margin:auto;padding:24px}}header{{background:#193949;color:white}}h1{{font-size:clamp(24px,4vw,38px);margin:.2em 0}}section{{background:white;padding:20px;margin:12px 0;border:1px solid #cfdadf;border-radius:8px}}h2{{font-size:21px}}details,li{{border-top:1px solid #dce4e8;padding:9px 0}}summary{{cursor:pointer}}pre{{white-space:pre-wrap;font:inherit}}code{{overflow-wrap:anywhere}}a{{color:#155471}}</style>
<header><div>对公业务 / 仓库演示客户<h1>授信调查案例</h1>{escape(state.user_input)}</div></header><main>
<section><h2>测算与复核</h2><p>建议额度　<b>{escape(limit["suggested_limit"])}</b>　·　复核状态　<b>{escape(review["status"])}</b></p>
<p>依据　{escape("、".join(limit["basis"]))}</p><p>{escape(review["reason"])}</p>工作流结论　{escape(data["decision"]["decision"])}<br>附加条件　{escape("、".join(data["decision"]["conditions"]))}</section>
<section><h2>{len(data["evidence"])} 条业务证据</h2><ul>{evidence}</ul></section><section><h2>{len(data["tool_calls"])} 次工具调用</h2>{cards}</section>
<section><details><summary>展开完整报告</summary><pre>{report}</pre></details><p>Trace ID　<code>{escape(state.trace_id)}</code></p><a href="result.json">运行数据</a>　<a href="{escape(state.trace_id)}.jsonl">逐事件 Trace</a></section></main></html>""", encoding="utf8")
    print(out/"index.html")

if __name__ == "__main__":
    main()
