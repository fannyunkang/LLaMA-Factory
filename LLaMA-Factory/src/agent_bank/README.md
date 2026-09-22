# Bank Customer Manager Agent

This module adapts a FinRobot-style financial agent design to a bank customer-manager workflow.
The implementation keeps domain data, deterministic computation, agent reasoning, risk debate, and final reporting as separate layers.

## Design Principles

- Lead orchestration: `SupervisorAgent` identifies the workflow and builds the execution plan.
- Data room first: customer profile, account-flow observations, product holdings, collateral, risk flags, and required documents are gathered before analysis.
- Deterministic compute, narrative second: credit limit, data completeness, and stress risk scores are computed by tools; agents explain and synthesize the result.
- Evidence and numeric provenance: reports include evidence IDs, tool calls, deterministic metrics, and review conditions.
- Risk debate: a supportive view and a conservative view are generated before the `CreditJudgeAgent` gives a decision.
- Human-in-the-loop: compliance uncertainty, high stress risk, or incomplete documents can trigger manual review.

## Workflow

```text
User request
  -> SupervisorAgent
  -> CustomerContextAgent
  -> DataRoomAgent
  -> AgenticSearchAgent
  -> ProductAgent
  -> InvestigationAgent
  -> CreditModelingAgent
  -> CreditReportAgent
  -> ComplianceAgent
  -> PostLoanAgent
  -> RiskAgent
  -> BullCaseAgent
  -> BearCaseAgent
  -> CreditJudgeAgent
  -> ReportComposerAgent
```

## Business Scenarios

- Credit investigation report for corporate lending.
- Customer profile report for relationship managers.
- Visit-note generation and follow-up planning.
- Post-loan inspection and early-warning handling.
- Compliance review for KYC, AML, trade authenticity, and use-of-funds checks.
- Product solution design for working-capital loans, bank acceptance bills, factoring, guarantees, and FX hedging.

## Tool Layer

- `query_customer`: reads the customer 360 profile.
- `query_transactions`: reads summarized settlement-account observations.
- `search_wiki` and `read_wiki_page`: retrieve product, policy, risk-rule, and template evidence.
- `generate_checklist`: builds workflow-specific document requirements.
- `assess_credit_limit`: calculates an indicative credit limit.
- `score_data_completeness`: scores profile and document readiness.
- `stress_risk_score`: computes a simple deterministic risk score.
- `check_compliance`: flags compliance and trade-authenticity review issues.
- `build_report_outline`: creates the report section structure.

## Output Contract

Each run returns a `BankAgentState` containing:

- `customer_profile`: customer data used by the workflow.
- `deterministic_metrics`: computed credit limit, stress risk, data completeness, compliance status, checklist, and outline.
- `evidence`: traceable wiki/customer/transaction evidence.
- `tool_calls`: tool names, arguments, summaries, evidence IDs, and confidence scores.
- `debate`: supportive and conservative review opinions.
- `decision`: final approval/review decision with conditions.
- `final_report`: customer-manager-ready report text.
- `human_review`: whether manual review is required and why.
