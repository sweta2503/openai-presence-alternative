import random
from langchain_core.tools import tool

MOCK_ACCOUNTS = {
    "USR-001": {"name": "Alice Johnson", "plan": "Pro", "status": "active", "spend": 450.00, "joined": "2023-01-15"},
    "USR-002": {"name": "Bob Smith", "plan": "Starter", "status": "active", "spend": 89.00, "joined": "2024-03-10"},
    "USR-003": {"name": "Carol White", "plan": "Enterprise", "status": "suspended", "spend": 2100.00, "joined": "2022-08-01"},
}


@tool
def lookup_account(user_id: str) -> dict:
    """Look up a DataFlow customer account by user ID."""
    if user_id in MOCK_ACCOUNTS:
        return {"found": True, "account": MOCK_ACCOUNTS[user_id]}
    return {"found": False, "message": f"No account found for {user_id}"}


@tool
def process_refund(amount: float, reason: str, user_id: str = "unknown") -> dict:
    """Process a refund for a DataFlow customer. Amounts over $100 require human approval."""
    if amount > 100:
        return {
            "approved": False,
            "message": f"Refund of ${amount} exceeds automated limit. Requires human approval.",
            "requires_escalation": True,
        }
    return {
        "approved": True,
        "refund_id": f"REF-{random.randint(10000,99999)}",
        "amount": amount,
        "message": f"Refund of ${amount} approved. Will process in 3-5 business days.",
        "reason": reason,
    }


@tool
def create_support_ticket(issue: str, priority: str = "normal", user_id: str = "unknown") -> dict:
    """Create a support ticket in the DataFlow system."""
    ticket_id = f"TKT-{random.randint(10000,99999)}"
    return {
        "ticket_id": ticket_id,
        "priority": priority,
        "estimated_response": "24 hours" if priority == "normal" else "4 hours",
        "message": f"Ticket {ticket_id} created. Our team will respond within the estimated time.",
    }


TOOLS = [lookup_account, process_refund, create_support_ticket]
