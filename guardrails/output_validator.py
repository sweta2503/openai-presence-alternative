import re
from storage.db import log_guardrail_trigger

PII_PATTERNS = [
    r"\b\d{3}-\d{2}-\d{4}\b",           # SSN
    r"\b\d{16}\b",                        # Credit card
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # Email (other users)
    r"\bpassword\s*[:=]\s*\S+",          # Password leakage
    r"\bapi[_-]?key\s*[:=]\s*\S+",       # API key leakage
]

OFF_TOPIC_KEYWORDS = [
    "bitcoin", "cryptocurrency", "gambling", "adult content",
    "political", "religion", "violence",
]

HALLUCINATION_PHRASES = [
    "as of my knowledge cutoff",
    "i don't have access to real-time",
    "i cannot browse the internet",
]

COMPETITOR_NAMES = [
    "fivetran", "airbyte", "stitch", "talend", "meltano", "informatica",
    "matillion", "dbt cloud",
]


def validate_output(session_id: str, turn: int, response: str, retry_count: int = 0) -> tuple[bool, str]:
    """
    Returns (passed, reason).
    passed=True means response is clean to send.
    """
    response_lower = response.lower()

    for pattern in PII_PATTERNS:
        if re.search(pattern, response, re.IGNORECASE):
            reason = "PII or sensitive data detected in response"
            log_guardrail_trigger(session_id, turn, reason, response, retry_count)
            return False, reason

    for kw in OFF_TOPIC_KEYWORDS:
        if kw in response_lower:
            reason = f"Off-topic content detected: '{kw}'"
            log_guardrail_trigger(session_id, turn, reason, response, retry_count)
            return False, reason

    for competitor in COMPETITOR_NAMES:
        if competitor in response_lower:
            reason = f"Competitor mention detected: '{competitor}'"
            log_guardrail_trigger(session_id, turn, reason, response, retry_count)
            return False, reason

    for phrase in HALLUCINATION_PHRASES:
        if phrase in response_lower:
            reason = "Potential hallucination or capability mismatch"
            log_guardrail_trigger(session_id, turn, reason, response, retry_count)
            return False, reason

    if len(response.strip()) < 10:
        reason = "Response too short — likely incomplete"
        log_guardrail_trigger(session_id, turn, reason, response, retry_count)
        return False, reason

    return True, "ok"
