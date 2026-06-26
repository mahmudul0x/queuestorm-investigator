"""Ticket-analysis endpoint."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.investigator import _fallback_response, analyze_with_groq
from app.models import TicketRequest, TicketResponse
from app.safety import apply_safety_guardrails

router = APIRouter()


@router.post("/analyze-ticket", response_model=TicketResponse)
def analyze_ticket(ticket: TicketRequest):
    # Reject empty complaints explicitly (FastAPI accepts a non-null "" string).
    if not ticket.complaint or not ticket.complaint.strip():
        return JSONResponse(
            status_code=422,
            content={"error": "Complaint cannot be empty"},
        )

    try:
        result = analyze_with_groq(ticket)
        # Backfill any REQUIRED field the model omitted onto the safe fallback,
        # so a partial model response can never produce a 500 schema error.
        # Optional fields (confidence, reason_codes) are left to the model so a
        # successful response is not mislabeled with fallback values.
        fallback = _fallback_response(ticket)
        fallback.pop("confidence", None)
        fallback.pop("reason_codes", None)
        merged = {**fallback, **result}
        sanitized = apply_safety_guardrails(merged, ticket.ticket_id)
        return TicketResponse(**sanitized)
    except Exception:  # noqa: BLE001 - never leak stack traces or secrets
        return JSONResponse(
            status_code=500,
            content={"error": "Internal server error"},
        )
