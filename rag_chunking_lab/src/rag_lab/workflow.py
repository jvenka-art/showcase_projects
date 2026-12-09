"""An explicit LangGraph workflow; deterministic nodes are not autonomous agents."""

from typing import TypedDict
from .experiment import benchmark


class State(TypedDict, total=False):
    documents: list
    questions: list
    config: object
    embedder: object
    report: dict
    trace: list[str]


def build_workflow(experiment=benchmark):
    """Inject a new experiment implementation without changing UI or graph state."""
    from langgraph.graph import END, START, StateGraph

    def validate(state):
        if not state["documents"]:
            raise ValueError("Add a document before running")
        return {"trace": ["Validate: document set and benchmark configuration received"]}

    def compare(state):
        report = experiment(state["documents"], state["questions"], state["config"], state["embedder"])
        return {"report": report, "trace": state["trace"] + ["Compare: all three chunkers evaluated"]}

    def summarize(state):
        return {"trace": state["trace"] + ["Report: exact evidence coverage and context exported"]}

    graph = StateGraph(State)
    graph.add_node("validate", validate)
    graph.add_node("compare", compare)
    graph.add_node("report", summarize)
    graph.add_edge(START, "validate")
    graph.add_edge("validate", "compare")
    graph.add_edge("compare", "report")
    graph.add_edge("report", END)
    return graph.compile()
