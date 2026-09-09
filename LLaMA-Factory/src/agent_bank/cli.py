from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from .evals.evaluator import BankAgentEvaluator
from .workflows.bank_workflows import BankWorkflowRunner


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the bank customer-manager Agent demo.")
    parser.add_argument("message", nargs="?", default="为杭州星河精密制造有限公司生成授信调查报告")
    parser.add_argument("--workflow", default="auto")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    state = BankWorkflowRunner().run(args.message, workflow=args.workflow)
    scores = BankAgentEvaluator().evaluate(state)
    if args.json:
        print(json.dumps({"state": asdict(state), "scores": scores}, ensure_ascii=False, indent=2))
    else:
        print(state.final_report)
        print("\n评测指标：", scores)
        print("Trace ID：", state.trace_id)


if __name__ == "__main__":
    main()
