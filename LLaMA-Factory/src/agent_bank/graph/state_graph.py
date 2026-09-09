from __future__ import annotations

from typing import Any, Callable, List, Tuple

from ..agents.base import BaseAgent
from ..agents.business_agents import build_default_agents
from ..agents.supervisor import SupervisorAgent
from ..schemas.state import BankAgentState
from ..tools.bank_tools import ToolRegistry
from ..trace.recorder import TraceRecorder

try:
    from langgraph.graph import END, StateGraph as LangGraphStateGraph
except Exception:
    END = None
    LangGraphStateGraph = None


class SimpleStateGraph:
    def __init__(self) -> None:
        self.nodes: List[Tuple[str, Callable[[BankAgentState], BankAgentState]]] = []

    def add_node(self, name: str, fn: Callable[[BankAgentState], BankAgentState]) -> None:
        self.nodes.append((name, fn))

    def invoke(self, state: BankAgentState, recorder: TraceRecorder) -> BankAgentState:
        for name, fn in self.nodes:
            recorder.record(state.trace_id, "node_start", {"node": name})
            state = fn(state)
            recorder.record(
                state.trace_id,
                "node_end",
                {"node": name, "intent": state.intent, "evidence_count": len(state.evidence)},
            )
        return state


class LangGraphAdapter:
    def __init__(self, compiled_graph: Any) -> None:
        self.compiled_graph = compiled_graph

    def invoke(self, state: BankAgentState, recorder: TraceRecorder) -> BankAgentState:
        recorder.record(state.trace_id, "graph_backend", {"backend": "langgraph"})
        return self.compiled_graph.invoke(state)


class BankAgentGraph:
    def __init__(self, tools: ToolRegistry, recorder: TraceRecorder) -> None:
        self.tools = tools
        self.recorder = recorder
        self.supervisor = SupervisorAgent()
        self.agents: List[BaseAgent] = build_default_agents(tools)
        self.graph = self._build_graph()

    def _build_graph(self) -> Any:
        if LangGraphStateGraph is not None and END is not None:
            builder = LangGraphStateGraph(BankAgentState)
            nodes: List[BaseAgent] = [self.supervisor] + self.agents
            for agent in nodes:
                builder.add_node(agent.name, self._recorded_node(agent))
            builder.set_entry_point(self.supervisor.name)
            for current, next_agent in zip(nodes, nodes[1:]):
                builder.add_edge(current.name, next_agent.name)
            builder.add_edge(nodes[-1].name, END)
            return LangGraphAdapter(builder.compile())

        graph = SimpleStateGraph()
        graph.add_node(self.supervisor.name, self.supervisor.run)
        for agent in self.agents:
            graph.add_node(agent.name, agent.run)
        return graph

    def _recorded_node(self, agent: BaseAgent) -> Callable[[BankAgentState], BankAgentState]:
        def run(state: BankAgentState) -> BankAgentState:
            self.recorder.record(state.trace_id, "node_start", {"node": agent.name})
            next_state = agent.run(state)
            self.recorder.record(
                next_state.trace_id,
                "node_end",
                {"node": agent.name, "intent": next_state.intent, "evidence_count": len(next_state.evidence)},
            )
            return next_state

        return run

    def invoke(self, state: BankAgentState) -> BankAgentState:
        if not state.trace_id:
            state.trace_id = self.recorder.new_trace_id()
        self.recorder.record(state.trace_id, "request", {"user_input": state.user_input, "workflow": state.workflow})
        state = self.graph.invoke(state, self.recorder)
        self.recorder.record(state.trace_id, "response", {"final_report": state.final_report})
        return state


def create_default_graph(trace_dir: str = "agent_bank_traces") -> BankAgentGraph:
    return BankAgentGraph(ToolRegistry.default(), TraceRecorder(trace_dir=trace_dir))
