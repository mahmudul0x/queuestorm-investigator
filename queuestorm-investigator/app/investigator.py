"""Groq-backed ticket investigation with multi-key fallback chain."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Optional

from groq import AuthenticationError, BadRequestError, Groq, RateLimitError

from app.config import settings
from app.models import TicketRequest
from app.prompt import build_system_prompt
from app.safety import apply_safety_guardrails  # noqa: F401 - re-exported for callers

logger = logging.getLogger(__name__)


def _fallback_response(ticket: TicketRequest) -> dict:
    """Safe default returned when all providers fail."""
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


def _build_user_message(ticket: TicketRequest) -> str:
    """Build the user-turn message from ticket data."""
    history = (
        json.dumps(
            [t.model_dump() for t in ticket.transaction_history], indent=2
        )
        if ticket.transaction_history
        else "No transaction history provided."
    )
    return (
        f"TICKET ID: {ticket.ticket_id}\n"
        f"COMPLAINT: {ticket.complaint}\n"
        f"LANGUAGE: {ticket.language or 'en'}\n"
        f"CHANNEL: {ticket.channel or 'unknown'}\n"
        f"USER TYPE: {ticket.user_type or 'unknown'}\n"
        f"CAMPAIGN: {ticket.campaign_context or 'none'}\n"
        f"\nTRANSACTION HISTORY:\n{history}"
    )


def _call_groq(
    api_key: str,
    user_message: str,
    system_prompt: str,
    ticket_id: str,
    key_index: int,
) -> Optional[dict]:
    """Attempt a single Groq API call with one key.

    Returns parsed dict on success, None when the key is rate-limited or
    the response cannot be parsed.  Raises on hard errors (auth, bad request)
    so the caller can skip to the next key appropriately.
    """
    start = time.time()
    logger.info(
        f"Groq call started | ticket_id={ticket_id} | key_index={key_index}"
    )

    client = Groq(api_key=api_key)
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
        f"Groq call completed | ticket_id={ticket_id} "
        f"| key_index={key_index} | duration={duration:.2f}s"
    )

    raw = (completion.choices[0].message.content or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw).strip()

    return json.loads(raw)


def analyze_with_groq(ticket: TicketRequest) -> dict:
    """Investigate a ticket using a rotating Groq key fallback chain.

    Tries each configured key in order.  On RateLimitError the next key is
    attempted immediately.  On AuthenticationError or BadRequestError the key
    is skipped with a warning.  Any other exception is treated as transient and
    also moves to the next key.  When all keys are exhausted a safe fallback
    dict is returned so the API never crashes.
    """
    keys = settings.GROQ_API_KEYS
    if not keys:
        logger.error("No Groq API keys configured — returning fallback.")
        return _fallback_response(ticket)

    system_prompt = build_system_prompt()
    user_message = _build_user_message(ticket)

    for index, api_key in enumerate(keys, start=1):
        try:
            result = _call_groq(
                api_key=api_key,
                user_message=user_message,
                system_prompt=system_prompt,
                ticket_id=ticket.ticket_id,
                key_index=index,
            )
            return result  # type: ignore[return-value]

        except RateLimitError:
            logger.warning(
                f"Rate limit hit | ticket_id={ticket.ticket_id} "
                f"| key_index={index} | trying next key"
            )
            continue

        except AuthenticationError:
            logger.warning(
                f"Invalid API key | ticket_id={ticket.ticket_id} "
                f"| key_index={index} | skipping"
            )
            continue

        except BadRequestError as exc:
            logger.warning(
                f"Bad request | ticket_id={ticket.ticket_id} "
                f"| key_index={index} | error={exc} | skipping"
            )
            continue

        except json.JSONDecodeError as exc:
            logger.warning(
                f"JSON parse error | ticket_id={ticket.ticket_id} "
                f"| key_index={index} | error={exc} | skipping"
            )
            continue

        except Exception as exc:
            logger.warning(
                f"Unexpected error | ticket_id={ticket.ticket_id} "
                f"| key_index={index} | error={type(exc).__name__}: {exc} "
                f"| trying next key"
            )
            continue

    # All keys exhausted
    logger.error(
        f"All {len(keys)} Groq keys failed | ticket_id={ticket.ticket_id} "
        f"| returning safe fallback"
    )
    return _fallback_response(ticket)
