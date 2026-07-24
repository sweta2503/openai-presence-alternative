# DataFlow AI Support Agent
### A production-grade OpenAI Presence alternative — 100% free stack

---

## Architecture

```
User Request
     │
     ▼
┌─────────────────────────────────────────────────────────┐
│                    LangGraph Agent                       │
│                                                         │
│  [identity_verification]                                │
│         │                                               │
│  [intent_classification]  ◄── Groq Llama 3.3 70B        │
│         │                                               │
│  [policy_check_node]  ──► BLOCKED ──► [human_handoff]   │
│         │                                               │
│  [response_generation]  ◄── KB + Tools                  │
│         │                                               │
│  [guardrail_node]  ──► RETRY / BLOCKED                  │
│         │                                               │
│  [escalation_check]  ──► [human_handoff]                │
│         │                                               │
│  [session_eval_node]  ◄── Claude Haiku                  │
│         │                                               │
│        END                                              │
└─────────────────────────────────────────────────────────┘
     │                    │                    │
     ▼                    ▼                    ▼
  DuckDB              SQLite              Streamlit
(violations,        (handoff             Dashboard
 evals, logs)        tickets)
```

---

## Setup

```bash
git clone <repo>
cd presence-free

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env — add GROQ_API_KEY and ANTHROPIC_API_KEY
```

**Get free API keys:**
- Groq: https://console.groq.com (free, fast)
- Anthropic: https://console.anthropic.com (Claude Haiku is cheap — eval only)

---

## Run

### Demo (YouTube-ready, colored output)
```bash
python demo.py
```

### Interactive CLI
```bash
python cli.py
```

### FastAPI server
```bash
uvicorn main:app --reload
```

### Streamlit dashboard
```bash
streamlit run dashboard/app.py
```

### Scheduler (weekly improvement engine)
```bash
python scheduler.py
```

---

## Example curl commands

```bash
# Chat with the agent
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"user_id": "USR-001", "message": "I need a refund for $50"}'

# Get session stats
curl http://localhost:8000/sessions/stats

# Health check
curl http://localhost:8000/health
```

---

## Adding / Editing Policies

Edit `config/policies.json` — no Python code changes needed:

```json
{
  "id": "POL-006",
  "name": "no_legal_advice",
  "description": "Never provide legal advice",
  "rule": "Redirect legal questions to a lawyer",
  "tags": ["legal"],
  "active": true,
  "keywords": ["sue", "lawsuit", "legal action", "attorney"]
}
```

The agent picks up policy changes on the next request automatically.

---

## Tech Stack

| Component | Technology | Cost |
|-----------|-----------|------|
| Agent orchestration | LangGraph | Free |
| Primary LLM | Groq Llama 3.3 70B | Free tier |
| Eval LLM | Claude Haiku | ~$0.001/session |
| Session storage | DuckDB | Free |
| Handoff queue | SQLite | Free |
| API layer | FastAPI | Free |
| Dashboard | Streamlit | Free |
| Scheduler | APScheduler | Free |
