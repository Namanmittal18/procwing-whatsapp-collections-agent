"""WhatsApp command parsing and report reply formatting."""

import re
from dataclasses import dataclass
from decimal import Decimal
import logging

from sqlalchemy.orm import Session

from app.services.reports import (
    CollectionFollowup,
    PaymentSchedule,
    generate_collection_followup,
    generate_payment_schedule,
)


logger = logging.getLogger(__name__)
AVAILABLE_COMMANDS = (
    "Available commands:\n\n"
    "Payment schedule <Customer>\n\n"
    "Collection follow-up <Customer>"
)
PAYMENT_COMMAND = re.compile(
    r"^(?:weekly\s+)?payment\s+schedule(?:\s+for)?(?:\s+(.*))?$",
    re.IGNORECASE,
)
COLLECTION_COMMAND = re.compile(
    r"^(?:weekly\s+)?collection\s+follow[\s-]*up(?:\s+for)?(?:\s+(.*))?$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class WhatsAppCommand:
    """Parsed WhatsApp report command."""

    report_type: str
    customer_name: str


def generate_whatsapp_reply(message: str | None, database: Session) -> str:
    """Parse an inbound message, generate its report, and return plain reply text."""

    parsed = parse_whatsapp_command(message)
    if isinstance(parsed, str):
        logger.info("WhatsApp reply generated: validation response")
        return parsed

    if parsed.report_type == "payment_schedule":
        report = generate_payment_schedule(parsed.customer_name, database=database)
        reply = _format_payment_schedule(report)
        logger.info("WhatsApp reply generated: payment schedule")
        return reply

    report = generate_collection_followup(parsed.customer_name, database=database)
    reply = _format_collection_followup(report)
    logger.info("WhatsApp reply generated: collection follow-up")
    return reply


def parse_whatsapp_command(message: str | None) -> WhatsAppCommand | str:
    """Return a parsed supported command or a user-facing validation error."""

    normalized_message = (message or "").strip()
    if not normalized_message:
        return "Please send a report command.\n\n" + AVAILABLE_COMMANDS

    for report_type, pattern in (
        ("payment_schedule", PAYMENT_COMMAND),
        ("collection_followup", COLLECTION_COMMAND),
    ):
        match = pattern.fullmatch(normalized_message)
        if match:
            customer_name = (match.group(1) or "").strip()
            if not customer_name:
                return "Missing customer name.\n\n" + AVAILABLE_COMMANDS
            return WhatsAppCommand(report_type, customer_name)

    return "Unknown command.\n\n" + AVAILABLE_COMMANDS


def _format_payment_schedule(report: PaymentSchedule) -> str:
    if not report.found:
        return report.message or "Customer not found."

    ageing = {row.label: row.amount for row in report.ageing_breakdown}
    lines = [
        "📊 Weekly Payment Schedule",
        "",
        "Customer:",
        report.customer_name,
        "",
        "💰 Overdue",
        _currency(report.overdue_amount),
        "",
        "📅 Due This Week",
        _currency(report.due_this_week),
        "",
        "📦 Total Outstanding",
        _currency(report.total_outstanding),
        "",
        "⏳ Ageing",
    ]
    for label in ("0-15 Days", "16-30 Days", "31-60 Days", "61-90 Days", "90+ Days"):
        lines.extend((label, _currency(ageing[label])))
    lines.extend(("", "🧾 Top Due Invoices"))
    lines.extend(_top_invoice_lines(report.invoices))
    return "\n".join(lines)


def _format_collection_followup(report: CollectionFollowup) -> str:
    if not report.found:
        return report.message or "Customer not found."

    lines = [
        "📋 Weekly Collection Follow-up",
        "",
        "Customer:",
        report.customer_name,
        "",
        "👤 SPOC:",
        report.spoc,
        "",
        "💰 Overdue",
        _currency(report.overdue_amount),
        "",
        "📅 Due This Week",
        _currency(report.due_this_week),
        "",
        "🎯 Total Collection Target",
        _currency(report.total_collection_target),
        "",
        "📆 Daily Breakdown",
    ]
    for row in report.daily_breakdown:
        lines.extend((row.label, _currency(row.amount)))
    lines.extend(("Total Due By Friday", _currency(report.total_due_by_friday)))
    lines.extend(("", "🧾 Top Due Invoices"))
    lines.extend(_top_invoice_lines(report.invoices))
    return "\n".join(lines)


def _top_invoice_lines(invoices) -> list[str]:
    top_invoices = [invoice for invoice in invoices if invoice.outstanding > 0][:2]
    if not top_invoices:
        return ["None"]
    return [
        value
        for invoice in top_invoices
        for value in (invoice.invoice_number, _currency(invoice.outstanding))
    ]


def _currency(amount: Decimal) -> str:
    return f"₹{amount:,.2f}"
