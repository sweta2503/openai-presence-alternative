import uuid
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

from storage.db import init_db, log_session, log_message
from agent.graph import compiled_graph


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="DataFlow AI Support Agent", version="1.0.0", lifespan=lifespan)


class ChatRequest(BaseModel):
    user_id: str
    message: str
    session_id: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    response: str
    escalated: bool
    ticket_id: str | None
    intent: str | None
    policy_blocked: bool


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    session_id = req.session_id or str(uuid.uuid4())

    try:
        log_session(session_id, req.user_id)
        log_message(session_id, 0, "user", req.message)

        initial_state = {
            "session_id": session_id,
            "user_id": req.user_id,
            "user_message": req.message,
            "messages": [],
            "turn": 0,
            "intent": None,
            "identity_verified": False,
            "policy_violation": None,
            "llm_response": None,
            "guardrail_passed": False,
            "guardrail_retry_count": 0,
            "confidence_score": 1.0,
            "human_request_count": 0,
            "escalate": False,
            "escalation_reason": None,
            "ticket_id": None,
            "final_response": None,
            "session_resolved": False,
        }

        result = compiled_graph.invoke(initial_state)

        return ChatResponse(
            session_id=session_id,
            response=result.get("final_response") or result.get("llm_response") or "I'm here to help. What can I assist you with?",
            escalated=result.get("escalate", False),
            ticket_id=result.get("ticket_id"),
            intent=result.get("intent"),
            policy_blocked=result.get("policy_violation") is not None,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health():
    return {"status": "ok", "service": "DataFlow AI Support Agent"}


@app.get("/sessions/stats")
async def session_stats():
    from storage.db import get_duck
    with get_duck() as conn:
        total = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        escalated = conn.execute("SELECT COUNT(*) FROM sessions WHERE escalated=true").fetchone()[0]
        violations = conn.execute("SELECT COUNT(*) FROM policy_violations").fetchone()[0]
        guardrails = conn.execute("SELECT COUNT(*) FROM guardrail_triggers").fetchone()[0]
    return {
        "total_sessions": total,
        "escalated": escalated,
        "policy_violations": violations,
        "guardrail_triggers": guardrails,
    }
