"""Groq-backed ticket investigation logic."""

from __future__ import annotations

import json
import logging
import re
import time

from groq import Groq

from app.config import settings
from app.models import TicketRequest
from app.prompt import build_system_prompt
from app.safety import apply_safety_guardrails  # noqa: F401 - re-exported for callers

logger = logging.getLogger(__name__)


def _fallback_response(ticket: TicketRequest) -> dict:
    """Safe default returned when Groq or JSON parsing fails."""
    return {
        "ticket_id": ticket.ticket_id,
        "relevant_transaction_id": None,
        "evidence_verdict": "insufficient_data",
        "case_type": "other",
        "severity": "low",
        "department": "customer_support",
        "agent_summary": "Unable to process ticket at this time.",
        "recommended_next_action": "Please review this ticket manually.",
        "customer_reply": (
            "Thank you for contacting us. A support agent will review your case "
            "shortly. Please do not share your PIN or OTP with anyone."
        ),
        "human_review_required": True,
        "confidence": 0.0,
        "reason_codes": ["processing_error"],
    }


def analyze_with_groq(ticket: TicketRequest) -> dict:
    """Investigate a ticket with Groq, returning the parsed result dict.

    On any Groq error or JSON parsing failure, returns a safe fallback dict.
    """
    system_prompt = build_system_prompt()

    user_message = f"""\
TICKET ID: {ticket.ticket_id}
COMPLAINT: {ticket.complaint}
LANGUAGE: {ticket.language or 'en'}
CHANNEL: {ticket.channel or 'unknown'}
USER TYPE: {ticket.user_type or 'unknown'}
CAMPAIGN: {ticket.campaign_context or 'none'}

TRANSACTION HISTORY:
{json.dumps([t.dict() for t in ticket.transaction_history], indent=2) if ticket.transaction_history else "No transaction history provided."}"""

    try:
        start = time.time()
        logger.info(f"Groq call started | ticket_id={ticket.ticket_id}")

        client = Groq(api_key=settings.GROQ_API_KEY)
        completion = client.chat.completions.create(
            model=settings.GROQ_MODEL,
            temperature=0.1,
            max_tokens=1000,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        )

        duration = time.time() - start
        logger.info(
            f"Groq call completed | ticket_id={ticket.ticket_id} "
            f"| duration={duration:.2f}s"
        )

        raw = (completion.choices[0].message.content or "").strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw).strip()
        return json.loads(raw)

    except Exception:
        logger.warning(
            f"Groq call failed, using fallback | "
            f"ticket_id={ticket.ticket_id}"
        )
        return _fallback_response(ticket)
