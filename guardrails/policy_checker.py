import json
import re
from pathlib import Path
from storage.db import log_policy_violation

POLICIES_PATH = Path(__file__).parent.parent / "config" / "policies.json"


def load_policies() -> dict:
    with open(POLICIES_PATH) as f:
        return json.load(f)


def check_policies(session_id: str, turn: int, user_message: str, intent: str = None) -> tuple[bool, dict | None]:
    """
    Returns (passed, violated_policy).
    passed=True means no violations found.
    """
    config = load_policies()
    user_msg_lower = user_message.lower()

    for policy in config["policies"]:
        if not policy["active"]:
            continue

        matched = any(kw.lower() in user_msg_lower for kw in policy.get("keywords", []))

        if matched:
            log_policy_violation(
                session_id=session_id,
                turn=turn,
                policy_id=policy["id"],
                policy_name=policy["name"],
                user_msg=user_message,
                blocked="[pre-response block]",
            )
            return False, policy

    return True, None


def is_mandatory_escalation(policy: dict) -> bool:
    config = load_policies()
    mandatory_tags = config["escalation_triggers"].get("mandatory_escalation_tags", [])
    return any(tag in policy.get("tags", []) for tag in mandatory_tags)


def get_escalation_config() -> dict:
    config = load_policies()
    return config["escalation_triggers"]
