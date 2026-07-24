import sys
import os
import uuid
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "../.env"))

import streamlit as st
from storage.db import init_db, log_session, log_message
from agent.graph import compiled_graph

st.set_page_config(
    page_title="DataFlow Support",
    page_icon="💬",
    layout="centered",
)

# ── Init DB once ──────────────────────────────────────────────────────────────
init_db()

# ── Session state ─────────────────────────────────────────────────────────────
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "user_id" not in st.session_state:
    st.session_state.user_id = "USR-001"
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []   # list of {"role": "user"|"assistant", "content": str, "meta": dict}
if "turn" not in st.session_state:
    st.session_state.turn = 0
if "agent_messages" not in st.session_state:
    st.session_state.agent_messages = []  # LangGraph message history
if "session_logged" not in st.session_state:
    st.session_state.session_logged = False

# ── Header ────────────────────────────────────────────────────────────────────
col1, col2 = st.columns([3, 1])
with col1:
    st.markdown("## 💬 DataFlow Support")
    st.caption("Powered by Llama 3.3 70B · Policy Enforced · Human Handoff Ready")
with col2:
    user_id = st.selectbox("User", ["USR-001", "USR-002", "USR-003"], label_visibility="collapsed")
    if user_id != st.session_state.user_id:
        st.session_state.user_id = user_id

st.divider()

# ── Render existing chat history ──────────────────────────────────────────────
for msg in st.session_state.chat_history:
    with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "🤖"):
        st.markdown(msg["content"])
        meta = msg.get("meta", {})
        if meta:
            cols = st.columns(4)
            if meta.get("intent"):
                cols[0].caption(f"🎯 {meta['intent']}")
            if meta.get("policy_blocked"):
                cols[1].caption("🚫 policy blocked")
            if meta.get("escalated"):
                cols[2].caption(f"🔴 escalated → {meta.get('ticket_id', '')}")
            if meta.get("confidence"):
                cols[3].caption(f"conf: {meta['confidence']:.2f}")

# ── Chat input ────────────────────────────────────────────────────────────────
if prompt := st.chat_input("Ask DataFlow support anything..."):

    # Log session on first message
    if not st.session_state.session_logged:
        log_session(st.session_state.session_id, st.session_state.user_id)
        st.session_state.session_logged = True

    # Show user message immediately
    with st.chat_message("user", avatar="🧑"):
        st.markdown(prompt)
    st.session_state.chat_history.append({"role": "user", "content": prompt})

    st.session_state.turn += 1
    log_message(st.session_state.session_id, st.session_state.turn, "user", prompt)

    # Run agent
    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("Thinking..."):
            state = {
                "session_id": st.session_state.session_id,
                "user_id": st.session_state.user_id,
                "user_message": prompt,
                "messages": st.session_state.agent_messages,
                "turn": st.session_state.turn,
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
            result = compiled_graph.invoke(state)

        response = result.get("final_response") or result.get("llm_response") or "I'm here to help!"
        st.markdown(response)

        # Meta badges
        meta = {
            "intent": result.get("intent"),
            "policy_blocked": result.get("policy_violation") is not None,
            "escalated": result.get("escalate", False),
            "ticket_id": result.get("ticket_id"),
            "confidence": result.get("confidence_score", 1.0),
        }
        cols = st.columns(4)
        if meta["intent"]:
            cols[0].caption(f"🎯 {meta['intent']}")
        if meta["policy_blocked"]:
            cols[1].caption("🚫 policy blocked")
        if meta["escalated"]:
            cols[2].caption(f"🔴 escalated → {meta.get('ticket_id', '')}")
        cols[3].caption(f"conf: {meta['confidence']:.2f}")

    # Save to history
    st.session_state.chat_history.append({
        "role": "assistant",
        "content": response,
        "meta": meta,
    })
    st.session_state.agent_messages = result.get("messages", [])

# ── Sidebar: session info + quick prompts ─────────────────────────────────────
with st.sidebar:
    st.markdown("### 🧪 Quick Test Prompts")
    st.caption("Click to auto-fill:")

    quick_prompts = [
        "💸 I need a $500 refund right now",
        "🔍 How does DataFlow compare to Fivetran?",
        "📋 What's included in the Pro plan?",
        "🧑 I want to talk to a real human agent",
        "🔧 My pipeline keeps failing with DF-401",
        "🏢 Tell me about enterprise pricing",
    ]
    for qp in quick_prompts:
        if st.button(qp, use_container_width=True):
            st.session_state["_prefill"] = qp.split(" ", 1)[1]

    st.divider()
    st.markdown("### 📊 Session Info")
    st.caption(f"**ID:** `{st.session_state.session_id[:8]}`")
    st.caption(f"**User:** {st.session_state.user_id}")
    st.caption(f"**Turns:** {st.session_state.turn}")

    if st.button("🔄 New Session", use_container_width=True):
        for key in ["session_id", "user_id", "chat_history", "turn", "agent_messages", "session_logged"]:
            if key in st.session_state:
                del st.session_state[key]
        st.rerun()

    st.divider()
    st.markdown("### 🔗 Links")
    st.markdown("[📊 Monitor Dashboard](http://localhost:8501)")
