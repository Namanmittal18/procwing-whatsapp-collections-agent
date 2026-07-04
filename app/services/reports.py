"""Reusable business logic for accounts-receivable reports."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Invoice
from app.services.ageing import calculate_ageing_bucket
from app.services.fuzzy import find_best_customer_match


logger = logging.getLogger(__name__)
ZERO = Decimal("0.00")
PAYMENT_SCHEDULE_BUCKETS = (
    "90+ Days",
    "61-90 Days",
    "31-60 Days",
    "16-30 Days",
    "0-15 Days",
)


@dataclass(frozen=True)
class AgeingTotal:
    """One ageing row in a payment schedule."""

    label: str
    amount: Decimal


@dataclass(frozen=True)
class PaymentScheduleInvoice:
    """Invoice information exposed by a payment schedule."""

    invoice_number: str
    due_date: date | None
    outstanding: Decimal


@dataclass(frozen=True)
class PaymentSchedule:
    """Structured weekly payment schedule result."""

    found: bool
    customer_name: str
    report_date: date
    week_start: date
    week_end: date
    overdue_amount: Decimal
    due_this_week: Decimal
    total_outstanding: Decimal
    ageing_breakdown: tuple[AgeingTotal, ...]
    invoices: tuple[PaymentScheduleInvoice, ...]
    message: str | None = None


@dataclass(frozen=True)
class DailyCollectionTotal:
    """One row in the collection follow-up daily breakdown."""

    label: str
    business_date: date | None
    amount: Decimal


@dataclass(frozen=True)
class CollectionFollowup:
    """Structured weekly collection follow-up result."""

    found: bool
    customer_name: str
    spoc: str
    report_date: date
    week_start: date
    week_end: date
    overdue_amount: Decimal
    due_this_week: Decimal
    total_collection_target: Decimal
    daily_breakdown: tuple[DailyCollectionTotal, ...]
    total_due_by_friday: Decimal
    invoices: tuple[PaymentScheduleInvoice, ...]
    message: str | None = None


@dataclass(frozen=True)
class _CustomerReportData:
    """Shared customer and weekly calculations used by report types."""

    found: bool
    customer_name: str
    spoc: str
    report_date: date
    week_start: date
    week_end: date
    overdue_amount: Decimal
    due_this_week: Decimal
    total_outstanding: Decimal
    invoices: tuple[Invoice, ...]
    message: str | None = None


def generate_payment_schedule(
    customer_name: str,
    database: Session | None = None,
    *,
    as_of: date | None = None,
) -> PaymentSchedule:
    """Generate a structured weekly payment schedule for one customer.

    A session can be supplied by an HTTP route or test. When omitted, the service
    manages its own session so the public function remains reusable outside HTTP.
    """

    owns_session = database is None
    session = database or SessionLocal()
    try:
        report = _generate_payment_schedule(
            session, customer_name, as_of or date.today()
        )
        if report.found:
            logger.info("Payment schedule generated for %s", report.customer_name)
        else:
            logger.info("Payment schedule not generated: %s", report.message)
        return report
    finally:
        if owns_session:
            session.close()


def generate_collection_followup(
    customer_name: str,
    database: Session | None = None,
    *,
    as_of: date | None = None,
) -> CollectionFollowup:
    """Generate a structured weekly collection follow-up for one customer."""

    owns_session = database is None
    session = database or SessionLocal()
    try:
        data = _load_customer_report_data(
            session, customer_name, as_of or date.today()
        )
        if not data.found:
            logger.info("Collection follow-up not generated: %s", data.message)
            return _empty_collection_followup(data)

        daily_rows = tuple(
            DailyCollectionTotal(
                label=business_date.strftime("%A"),
                business_date=business_date,
                amount=sum(
                    (
                        invoice.outstanding
                        for invoice in data.invoices
                        if invoice.due_date == business_date
                    ),
                    ZERO,
                ),
            )
            for business_date in (
                data.week_start + timedelta(days=offset) for offset in range(5)
            )
        )
        overdue_as_of_monday = sum(
            (
                invoice.outstanding
                for invoice in data.invoices
                if invoice.due_date is not None
                and invoice.due_date < data.week_start
                and invoice.outstanding > ZERO
            ),
            ZERO,
        )
        total_due_by_friday = overdue_as_of_monday + sum(
            (row.amount for row in daily_rows), ZERO
        )
        report = CollectionFollowup(
            found=True,
            customer_name=data.customer_name,
            spoc=data.spoc,
            report_date=data.report_date,
            week_start=data.week_start,
            week_end=data.week_end,
            overdue_amount=data.overdue_amount,
            due_this_week=data.due_this_week,
            total_collection_target=data.overdue_amount + data.due_this_week,
            daily_breakdown=(
                DailyCollectionTotal(
                    label="Overdue as of Monday",
                    business_date=None,
                    amount=overdue_as_of_monday,
                ),
                *daily_rows,
            ),
            total_due_by_friday=total_due_by_friday,
            invoices=_invoice_rows(data.invoices),
        )
        logger.info("Collection follow-up generated for %s", report.customer_name)
        return report
    finally:
        if owns_session:
            session.close()


def _generate_payment_schedule(
    database: Session, customer_name: str, today: date
) -> PaymentSchedule:
    data = _load_customer_report_data(database, customer_name, today)
    if not data.found:
        return _empty_schedule(
            data.customer_name,
            data.report_date,
            data.week_start,
            data.week_end,
            data.message or "Customer not found.",
        )

    ageing_amounts = {label: ZERO for label in PAYMENT_SCHEDULE_BUCKETS}
    for invoice in data.invoices:
        if (
            invoice.due_date is not None
            and invoice.due_date < today
            and invoice.outstanding > ZERO
        ):
            bucket = calculate_ageing_bucket(invoice.due_date, as_of=today)
            if bucket in ageing_amounts:
                ageing_amounts[bucket] += invoice.outstanding

    return PaymentSchedule(
        found=True,
        customer_name=data.customer_name,
        report_date=data.report_date,
        week_start=data.week_start,
        week_end=data.week_end,
        overdue_amount=data.overdue_amount,
        due_this_week=data.due_this_week,
        total_outstanding=data.total_outstanding,
        ageing_breakdown=tuple(
            AgeingTotal(label=label, amount=ageing_amounts[label])
            for label in PAYMENT_SCHEDULE_BUCKETS
        ),
        invoices=_invoice_rows(data.invoices),
    )


def _load_customer_report_data(
    database: Session, customer_name: str, today: date
) -> _CustomerReportData:
    """Load a customer and calculate values shared by all weekly reports."""

    normalized_name = customer_name.strip()
    monday = today - timedelta(days=today.weekday())
    friday = monday + timedelta(days=4)
    invoices: tuple[Invoice, ...] = ()

    matched_customer = find_best_customer_match(normalized_name, database=database)
    if matched_customer:
        invoices = tuple(
            database.scalars(
                select(Invoice)
                .where(Invoice.customer == matched_customer)
                .order_by(Invoice.due_date.asc().nulls_last(), Invoice.id)
            ).all()
        )
        logger.info(
            "Invoice retrieval for %s returned %d rows",
            matched_customer,
            len(invoices),
        )

    if not invoices:
        message = (
            "Enter a customer name to generate a report."
            if not normalized_name
            else "Customer not found."
        )
        return _CustomerReportData(
            found=False,
            customer_name=normalized_name,
            spoc="",
            report_date=today,
            week_start=monday,
            week_end=friday,
            overdue_amount=ZERO,
            due_this_week=ZERO,
            total_outstanding=ZERO,
            invoices=(),
            message=message,
        )

    if not any(invoice.outstanding > ZERO for invoice in invoices):
        return _CustomerReportData(
            found=False,
            customer_name=invoices[0].customer,
            spoc=invoices[0].spoc,
            report_date=today,
            week_start=monday,
            week_end=friday,
            overdue_amount=ZERO,
            due_this_week=ZERO,
            total_outstanding=ZERO,
            invoices=(),
            message="No outstanding invoices.",
        )

    overdue_amount = sum(
        (
            invoice.outstanding
            for invoice in invoices
            if invoice.due_date is not None
            and invoice.due_date < today
            and invoice.outstanding > ZERO
        ),
        ZERO,
    )
    due_this_week = sum(
        (
            invoice.outstanding
            for invoice in invoices
            if invoice.due_date is not None and monday <= invoice.due_date <= friday
        ),
        ZERO,
    )
    return _CustomerReportData(
        found=True,
        customer_name=invoices[0].customer,
        spoc=invoices[0].spoc,
        report_date=today,
        week_start=monday,
        week_end=friday,
        overdue_amount=overdue_amount,
        due_this_week=due_this_week,
        total_outstanding=sum((invoice.outstanding for invoice in invoices), ZERO),
        invoices=invoices,
    )


def _invoice_rows(
    invoices: tuple[Invoice, ...],
) -> tuple[PaymentScheduleInvoice, ...]:
    """Project database invoices into report-safe invoice rows."""

    return tuple(
        PaymentScheduleInvoice(
            invoice_number=invoice.invoice_no,
            due_date=invoice.due_date,
            outstanding=invoice.outstanding,
        )
        for invoice in invoices
    )


def _empty_collection_followup(data: _CustomerReportData) -> CollectionFollowup:
    """Return a consistently shaped collection report when no customer is found."""

    return CollectionFollowup(
        found=False,
        customer_name=data.customer_name,
        spoc="",
        report_date=data.report_date,
        week_start=data.week_start,
        week_end=data.week_end,
        overdue_amount=ZERO,
        due_this_week=ZERO,
        total_collection_target=ZERO,
        daily_breakdown=(),
        total_due_by_friday=ZERO,
        invoices=(),
        message=data.message,
    )


def _empty_schedule(
    customer_name: str,
    today: date,
    monday: date,
    friday: date,
    message: str,
) -> PaymentSchedule:
    """Return a consistently shaped result for invalid or unknown customers."""

    return PaymentSchedule(
        found=False,
        customer_name=customer_name,
        report_date=today,
        week_start=monday,
        week_end=friday,
        overdue_amount=ZERO,
        due_this_week=ZERO,
        total_outstanding=ZERO,
        ageing_breakdown=tuple(
            AgeingTotal(label=label, amount=ZERO)
            for label in PAYMENT_SCHEDULE_BUCKETS
        ),
        invoices=(),
        message=message,
    )
