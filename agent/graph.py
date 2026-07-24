from langgraph.graph import StateGraph, END
from agent.state import AgentState
from agent.nodes import (
    identity_verification_node,
    intent_classification_node,
    policy_check_node,
    response_generation_node,
    guardrail_node,
    escalation_check_node,
    human_handoff_node,
    session_eval_node,
)


def _route_policy(state: AgentState) -> str:
    if state.get("policy_violation") and state.get("escalate"):
        return "human_handoff"
    if state.get("policy_violation"):
        return "human_handoff"
    return "response_generation"


def _route_guardrail(state: AgentState) -> str:
    if state.get("guardrail_passed"):
        return "escalation_check"
    if state.get("escalate"):
        return "human_handoff"
    return "response_generation"  # retry


def _route_escalation(state: AgentState) -> str:
    if state.get("escalate"):
        return "human_handoff"
    return "session_eval"


def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("identity_verification", identity_verification_node)
    graph.add_node("intent_classification", intent_classification_node)
    graph.add_node("policy_check", policy_check_node)
    graph.add_node("response_generation", response_generation_node)
    graph.add_node("guardrail", guardrail_node)
    graph.add_node("escalation_check", escalation_check_node)
    graph.add_node("human_handoff", human_handoff_node)
    graph.add_node("session_eval", session_eval_node)

    graph.set_entry_point("identity_verification")
    graph.add_edge("identity_verification", "intent_classification")
    graph.add_edge("intent_classification", "policy_check")

    graph.add_conditional_edges(
        "policy_check",
        _route_policy,
        {"human_handoff": "human_handoff", "response_generation": "response_generation"},
    )

    graph.add_edge("response_generation", "guardrail")

    graph.add_conditional_edges(
        "guardrail",
        _route_guardrail,
        {"escalation_check": "escalation_check", "human_handoff": "human_handoff", "response_generation": "response_generation"},
    )

    graph.add_conditional_edges(
        "escalation_check",
        _route_escalation,
        {"human_handoff": "human_handoff", "session_eval": "session_eval"},
    )

    graph.add_edge("human_handoff", "session_eval")
    graph.add_edge("session_eval", END)

    return graph.compile()


compiled_graph = build_graph()
