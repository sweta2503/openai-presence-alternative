from typing import TypedDict, Optional, Annotated
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    session_id: str
    user_id: str
    user_message: str
    messages: Annotated[list, add_messages]
    turn: int
    intent: Optional[str]
    identity_verified: bool
    policy_violation: Optional[dict]
    llm_response: Optional[str]
    guardrail_passed: bool
    guardrail_retry_count: int
    confidence_score: float
    human_request_count: int
    escalate: bool
    escalation_reason: Optional[str]
    ticket_id: Optional[str]
    final_response: Optional[str]
    session_resolved: bool
