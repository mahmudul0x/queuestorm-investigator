"""Safety guardrails applied to every model response before it leaves the API."""

from __future__ import annotations

import re

SAFE_CUSTOMER_REPLY = (
    "We have received your complaint and a support agent will review your case. "
    "Please do not share your PIN, OTP, or password with anyone, including our "
    "staff. We will contact you through official channels."
)

FORBIDDEN_REPLY_PATTERNS = [
    "your pin",
    "your otp",
    "your password",
    "share your pin",
    "share your otp",
    "enter your pin",
    "provide your pin",
    "verify your pin",
    "your card number",
]

FORBIDDEN_REFUND_PROMISES = [
    "we will refund",
    "you will receive a refund",
    "your money will be returned",
    "we will reverse",
    "we will unblock",
]

REFUND_REPLACEMENT = "any eligible amount will be returned through official channels"

VALID_ENUMS = {
    "evidence_verdict": (
        {"consistent", "inconsistent", "insufficient_data"},
        "insufficient_data",
    ),
    "case_type": (
        {
            "wrong_transfer",
            "payment_failed",
            "refund_request",
            "duplicate_payment",
            "merchant_settlement_delay",
            "agent_cash_in_issue",
            "phishing_or_social_engineering",
            "other",
        },
        "other",
    ),
    "severity": ({"low", "medium", "high", "critical"}, "medium"),
    "department": (
        {
            "customer_support",
            "dispute_resolution",
            "payments_ops",
            "merchant_operations",
            "agent_operations",
            "fraud_risk",
        },
        "customer_support",
    ),
}


def _replace_case_insensitive(text: str, phrase: str, replacement: str) -> str:
    """Replace every case-insensitive occurrence of ``phrase`` in ``text``."""
    pattern = re.compile(re.escape(phrase), re.IGNORECASE)
    return pattern.sub(replacement, text)


def apply_safety_guardrails(response: dict, ticket_id: str) -> dict:
    """Sanitize a model response so it never violates the platform safety rules."""
    reply = response.get("customer_reply", "") or ""
    lower_reply = reply.lower()

    # 1-2. Forbidden credential-solicitation patterns → replace the whole reply.
    if any(pattern in lower_reply for pattern in FORBIDDEN_REPLY_PATTERNS):
        reply = SAFE_CUSTOMER_REPLY
    else:
        # 3-4. Forbidden refund/reversal promises → replace just the phrase.
        for phrase in FORBIDDEN_REFUND_PROMISES:
            if phrase in reply.lower():
                reply = _replace_case_insensitive(reply, phrase, REFUND_REPLACEMENT)

    response["customer_reply"] = reply

    # 5. Validate enum values, falling back to safe defaults.
    for field, (valid_values, default) in VALID_ENUMS.items():
        if response.get(field) not in valid_values:
            response[field] = default

    # 6. Ensure the ticket_id matches the original request.
    response["ticket_id"] = ticket_id

    # 7. Return the sanitized response.
    return response
