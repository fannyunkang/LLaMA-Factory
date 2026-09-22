from __future__ import annotations

from dataclasses import asdict
from typing import Optional

try:
    from fastapi import FastAPI
    from fastapi.responses import StreamingResponse
    from pydantic import BaseModel
except ImportError:
    FastAPI = None
    StreamingResponse = None
    BaseModel = object

from ..llm.llm_client import LlmClient
from ..plugins.registry import PluginRegistry
from ..workflows.bank_workflows import BankWorkflowRunner


class AgentRequest(BaseModel):
    message: str
    workflow: str = "auto"
    stream: bool = False


class HumanReviewRequest(BaseModel):
    trace_id: str
    status: str
    reviewer_note: Optional[str] = ""


def create_app() -> FastAPI:
    if FastAPI is None or StreamingResponse is None:
        raise RuntimeError("FastAPI dependencies are missing. Install project requirements before running agent_bank.api.")

    app = FastAPI(title="Bank Customer Manager Agent", version="0.1.0")
    runner = BankWorkflowRunner()
    llm = LlmClient()

    @app.get("/agent/health")
    def health():
        return {"status": "ok", "llm": llm.health_check()}

    @app.get("/agent/plugins")
    def plugins():
        return PluginRegistry().summary()

    @app.post("/agent/chat")
    def chat(request: AgentRequest):
        state = runner.run(request.message, workflow=request.workflow)
        if request.stream:
            return StreamingResponse(iter([state.final_report]), media_type="text/plain; charset=utf-8")
        return asdict(state)

    @app.post("/agent/workflows/customer-profile")
    def customer_profile(request: AgentRequest):
        return asdict(runner.run_named_workflow("customer-profile", request.message))

    @app.post("/agent/workflows/credit-report")
    def credit_report(request: AgentRequest):
        return asdict(runner.run_named_workflow("credit-report", request.message))

    @app.post("/agent/workflows/visit-note")
    def visit_note(request: AgentRequest):
        return asdict(runner.run_named_workflow("visit-note", request.message))

    @app.post("/agent/workflows/post-loan-report")
    def post_loan_report(request: AgentRequest):
        return asdict(runner.run_named_workflow("post-loan-report", request.message))

    @app.post("/agent/workflows/compliance-review")
    def compliance_review(request: AgentRequest):
        return asdict(runner.run_named_workflow("compliance-review", request.message))

    @app.post("/agent/human-review")
    def human_review(request: HumanReviewRequest):
        return {
            "trace_id": request.trace_id,
            "status": request.status,
            "reviewer_note": request.reviewer_note,
            "message": "Human review decision recorded by upstream workflow controller.",
        }

    return app


app = create_app() if FastAPI is not None and StreamingResponse is not None else None
