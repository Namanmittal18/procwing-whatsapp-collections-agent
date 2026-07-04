"""Twilio WhatsApp webhook route."""

import logging

from fastapi import APIRouter, Depends, Form
from fastapi.responses import Response
from sqlalchemy.orm import Session
from twilio.twiml.messaging_response import MessagingResponse

from app.database import get_db
from app.services.whatsapp import generate_whatsapp_reply


router = APIRouter(tags=["WhatsApp"])
logger = logging.getLogger(__name__)


@router.post(
    "/webhook/whatsapp",
    response_class=Response,
    name="whatsapp_webhook",
    summary="Receive Twilio WhatsApp Sandbox messages",
    description=(
        "Receives Twilio form posts containing inbound WhatsApp messages, "
        "parses supported report commands, generates the requested report via "
        "services, and replies with TwiML XML."
    ),
    responses={
        200: {"description": "TwiML WhatsApp reply generated successfully"},
        422: {"description": "Invalid form payload"},
        500: {"description": "Unexpected server error"},
    },
)
def whatsapp_webhook(
    body: str = Form("", alias="Body"),
    from_number: str = Form("unknown", alias="From"),
    database: Session = Depends(get_db),
) -> Response:
    """Return a TwiML reply for an incoming Twilio WhatsApp message."""

    logger.info("WhatsApp incoming request from %s", from_number)
    response = MessagingResponse()
    response.message(generate_whatsapp_reply(body, database))
    logger.info("WhatsApp reply sent successfully")
    return Response(content=str(response), media_type="application/xml")
