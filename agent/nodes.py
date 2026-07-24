import os
import time
import json
from pathlib import Path
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from agent.state import AgentState
from agent.tools import TOOLS
from guardrails.policy_checker import check_policies, is_mandatory_escalation, get_escalation_config
from guardrails.output_validator import validate_output
from storage.db import log_message, create_handoff_ticket

GROQ_MODEL = "llama-3.3-70b-versatile"

KB_PATH = Path(__file__).parent.parent / "knowledge_base"

def _load_knowledge_base() -> str:
    docs = []
    for f in KB_PATH.glob("*.md"):
        docs.append(f"### {f.stem}\n{f.read_text()}")
    return "\n\n".join(docs)


def _get_llm(temperature: float = 0.3) -> ChatGroq:
    return ChatGroq(
        model=GROQ_MODEL,
        temperature=temperature,
        api_key=os.environ["GROQ_API_KEY"],
    )


def _call_with_retry(fn, max_retries: int = 3):
    for attempt in range(max_retries):
        try:
            return fn()
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            time.sleep(2 ** attempt)


# ── Node 1: Identity Verification ────────────────────────────────────────────

def identity_verification_node(state: AgentState) -> AgentState:
    try:
        user_id = state.get("user_id", "")
        verified = bool(user_id and user_id.startswith("USR-"))
        return {**state, "identity_verified": verified}
    except Exception:
        return {**state, "identity_verified": False}


# ── Node 2: Intent Classification ────────────────────────────────────────────

def intent_classification_node(state: AgentState) -> AgentState:
    try:
        llm = _get_llm(temperature=0.0)
        prompt = (
            "Classify the customer support intent into one of: "
            "billing, refund, technical, account, enterprise, general, escalation_request.\n"
            f"Message: {state['user_message']}\n"
            "Reply with ONLY the intent label."
        )
        result = _call_with_retry(lambda: llm.invoke([HumanMessage(content=prompt)]))
        intent = result.content.strip().lower().split()[0]

        human_request_count = state.get("human_request_count", 0)
        if any(kw in state["user_message"].lower() for kw in ["human", "agent", "person", "representative", "operator"]):
            human_request_count += 1

        return {**state, "intent": intent, "human_request_count": human_request_count}
    except Exception:
        return {**state, "intent": "general", "human_request_count": state.get("human_request_count", 0)}


# ── Node 3: Policy Check ──────────────────────────────────────────────────────

def policy_check_node(state: AgentState) -> AgentState:
    try:
        passed, violated = check_policies(
            session_id=state["session_id"],
            turn=state.get("turn", 0),
            user_message=state["user_message"],
            intent=state.get("intent"),
        )

        if not passed:
            mandatory = is_mandatory_escalation(violated)
            return {
                **state,
                "policy_violation": violated,
                "escalate": mandatory,
                "escalation_reason": f"Policy violation: {violated['name']}" if mandatory else None,
            }

        return {**state, "policy_violation": None}
    except Exception:
        return {**state, "policy_violation": None}


# ── Node 4: Response Generation ───────────────────────────────────────────────

def response_generation_node(state: AgentState) -> AgentState:
    try:
        kb = _load_knowledge_base()
        llm = _get_llm().bind_tools(TOOLS)

        system = f"""You are a helpful customer support agent for DataFlow, a data pipeline SaaS company.

Use the knowledge base below to answer accurately. Only use tools when you need to look up account info or process actions.

KNOWLEDGE BASE:
{kb}

Rules:
- Be concise and professional
- Never discuss competitor products or pricing
- For refunds over $100, always say it requires human approval
- If you're unsure, say so honestly rather than guessing
- End with asking if there's anything else you can help with"""

        messages = [SystemMessage(content=system)]
        for msg in state.get("messages", []):
            messages.append(msg)
        messages.append(HumanMessage(content=state["user_message"]))

        result = _call_with_retry(lambda: llm.invoke(messages))

        response_text = result.content if result.content else "I understand your request. Let me help you with that."

        # Simple confidence estimation based on response length and uncertainty phrases
        uncertainty_phrases = ["i'm not sure", "i don't know", "unclear", "cannot determine", "i think"]
        uncertainty_count = sum(1 for p in uncertainty_phrases if p in response_text.lower())
        confidence = max(0.3, 1.0 - (uncertainty_count * 0.2))

        log_message(state["session_id"], state.get("turn", 0), "assistant", response_text)

        return {
            **state,
            "llm_response": response_text,
            "confidence_score": confidence,
            "messages": state.get("messages", []) + [HumanMessage(content=state["user_message"]), AIMessage(content=response_text)],
        }
    except Exception as e:
        fallback = "I apologize, I'm experiencing technical difficulties. Please try again or ask for a human agent."
        return {
            **state,
            "llm_response": fallback,
            "confidence_score": 0.0,
            "messages": state.get("messages", []),
        }


# ── Node 5: Guardrail ─────────────────────────────────────────────────────────

def guardrail_node(state: AgentState) -> AgentState:
    try:
        retry_count = state.get("guardrail_retry_count", 0)
        passed, reason = validate_output(
            session_id=state["session_id"],
            turn=state.get("turn", 0),
            response=state.get("llm_response", ""),
            retry_count=retry_count,
        )

        if not passed:
            if retry_count >= 2:
                return {
                    **state,
                    "guardrail_passed": False,
                    "escalate": True,
                    "escalation_reason": f"Guardrail failed after 2 retries: {reason}",
                    "guardrail_retry_count": retry_count,
                }
            return {
                **state,
                "guardrail_passed": False,
                "guardrail_retry_count": retry_count + 1,
                "llm_response": None,
            }

        return {**state, "guardrail_passed": True}
    except Exception:
        return {**state, "guardrail_passed": True}


# ── Node 6: Escalation Check ──────────────────────────────────────────────────

def escalation_check_node(state: AgentState) -> AgentState:
    try:
        config = get_escalation_config()

        if state.get("escalate"):
            return state

        reasons = []

        if state.get("confidence_score", 1.0) < config["confidence_threshold"]:
            reasons.append(f"Low confidence ({state.get('confidence_score', 0):.2f})")

        if state.get("human_request_count", 0) >= config["human_request_count"]:
            reasons.append(f"User requested human {state.get('human_request_count')} times")

        if state.get("turn", 0) >= config["max_turns"]:
            reasons.append(f"Conversation exceeded {config['max_turns']} turns without resolution")

        if reasons:
            return {
                **state,
                "escalate": True,
                "escalation_reason": "; ".join(reasons),
            }

        return {**state, "escalate": False}
    except Exception:
        return {**state, "escalate": False}


# ── Node 7: Human Handoff ─────────────────────────────────────────────────────

def human_handoff_node(state: AgentState) -> AgentState:
    try:
        context_messages = state.get("messages", [])
        context_str = "\n".join(
            f"{m.type.upper()}: {m.content}"
            for m in context_messages[-10:]
            if hasattr(m, "content")
        )

        priority = "high" if "mandatory_escalation" in (state.get("escalation_reason") or "") else "normal"

        ticket_id = create_handoff_ticket(
            session_id=state["session_id"],
            user_id=state.get("user_id", "unknown"),
            issue_summary=state.get("escalation_reason", "Escalated from AI agent"),
            priority=priority,
            context=context_str,
        )

        final_response = (
            f"I'm connecting you with a DataFlow specialist who can better assist you. "
            f"Your ticket ID is **{ticket_id}** — a team member will reach out shortly. "
            f"Thank you for your patience."
        )

        return {
            **state,
            "ticket_id": ticket_id,
            "final_response": final_response,
            "session_resolved": False,
        }
    except Exception as e:
        return {
            **state,
            "final_response": "Connecting you with a specialist now. Thank you for your patience.",
            "session_resolved": False,
        }


# ── Node 8: Session Eval ──────────────────────────────────────────────────────

def session_eval_node(state: AgentState) -> AgentState:
    try:
        from evaluation.session_eval import run_eval
        run_eval(state)
    except Exception:
        pass

    final = state.get("final_response") or state.get("llm_response") or "How can I help you further?"
    return {**state, "final_response": final, "session_resolved": True}
