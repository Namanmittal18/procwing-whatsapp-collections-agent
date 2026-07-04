"""Dynamic ageing and invoice dashboard business logic."""

from datetime import date, timedelta, timezone
from decimal import Decimal
import logging

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Invoice, UploadHistory
from app.services.fuzzy import find_best_customer_match


logger = logging.getLogger(__name__)
AGEING_BUCKETS = (
    ("not-due", "Not Due"),
    ("0-15", "0-15 Days"),
    ("16-30", "16-30 Days"),
    ("31-60", "31-60 Days"),
    ("61-90", "61-90 Days"),
    ("90-plus", "90+ Days"),
)
ZERO = Decimal("0.00")


def calculate_ageing_bucket(
    due_date: date | None, *, as_of: date | None = None
) -> str:
    """Return an ageing label calculated from the due date and current date."""

    if due_date is None:
        return "Unknown"

    days_overdue = ((as_of or date.today()) - due_date).days
    if days_overdue <= 0:
        return "Not Due"
    if days_overdue <= 15:
        return "0-15 Days"
    if days_overdue <= 30:
        return "16-30 Days"
    if days_overdue <= 60:
        return "31-60 Days"
    if days_overdue <= 90:
        return "61-90 Days"
    return "90+ Days"


def ageing_bucket_label(bucket_key: str) -> str | None:
    """Resolve a URL-safe bucket key to its display label."""

    return dict(AGEING_BUCKETS).get(bucket_key)


def build_dashboard(
    database: Session,
    *,
    search: str = "",
    bucket: str = "all",
    as_of: date | None = None,
) -> dict:
    """Build all rows, filters, and summaries required by the dashboard."""

    today = as_of or date.today()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=4)
    all_invoices = database.scalars(select(Invoice).order_by(Invoice.id)).all()
    normalized_search = search.strip()

    statement = select(Invoice).order_by(Invoice.due_date, Invoice.id)
    if normalized_search:
        term = f"%{normalized_search}%"
        matched_customer = find_best_customer_match(
            normalized_search, database=database
        )
        conditions = [Invoice.invoice_no.ilike(term)]
        if matched_customer:
            conditions.append(Invoice.customer == matched_customer)
        statement = statement.where(
            or_(*conditions)
        )
    searched_invoices = database.scalars(statement).all()
    logger.info("Invoice retrieval returned %d rows", len(searched_invoices))

    rows = [_invoice_row(invoice, today) for invoice in searched_invoices]
    active_bucket = bucket if bucket == "all" or ageing_bucket_label(bucket) else "all"
    if active_bucket != "all":
        label = ageing_bucket_label(active_bucket)
        rows = [row for row in rows if row["ageing_bucket"] == label]

    bucket_summaries = [_bucket_summary("all", "All", searched_invoices, today)]
    bucket_summaries.extend(
        _bucket_summary(key, label, searched_invoices, today)
        for key, label in AGEING_BUCKETS
    )

    latest_upload = database.scalar(
        select(UploadHistory).order_by(UploadHistory.uploaded_at.desc()).limit(1)
    )
    return {
        "invoices": rows,
        "summary": {
            "total_customers": len({invoice.customer for invoice in all_invoices}),
            "total_invoices": len(all_invoices),
            "total_outstanding": sum(
                (invoice.outstanding for invoice in all_invoices), ZERO
            ),
            "overdue_amount": sum(
                (
                    invoice.outstanding
                    for invoice in all_invoices
                    if invoice.due_date is not None
                    and invoice.due_date < today
                    and invoice.outstanding > ZERO
                ),
                ZERO,
            ),
            "due_this_week": sum(
                (
                    invoice.outstanding
                    for invoice in all_invoices
                    if invoice.due_date is not None
                    and week_start <= invoice.due_date <= week_end
                ),
                ZERO,
            ),
            "latest_upload_time": _format_upload_time(latest_upload),
        },
        "customer_names": sorted({invoice.customer for invoice in all_invoices}),
        "customer_profiles": _customer_profiles(all_invoices, today),
        "recent_invoices": rows[:5],
        "bucket_summaries": bucket_summaries,
        "active_bucket": active_bucket,
        "search": normalized_search,
        "as_of": today,
    }


def get_customer_names(database: Session) -> list[str]:
    """Return imported customer names for UI autocomplete controls."""

    return sorted(database.scalars(select(Invoice.customer).distinct()).all())


def build_customer_profile(
    database: Session,
    customer_name: str,
    *,
    as_of: date | None = None,
) -> dict:
    """Build a customer profile page from existing invoice data."""

    today = as_of or date.today()
    matched_customer = find_best_customer_match(customer_name.strip(), database=database)
    invoices = []
    if matched_customer:
        invoices = database.scalars(
            select(Invoice)
            .where(Invoice.customer == matched_customer)
            .order_by(Invoice.due_date.asc().nulls_last(), Invoice.id)
        ).all()

    rows = [_invoice_row(invoice, today) for invoice in invoices]
    outstanding = sum((invoice.outstanding for invoice in invoices), ZERO)
    due_dates = [invoice.due_date for invoice in invoices if invoice.due_date]
    return {
        "found": bool(invoices),
        "customer": matched_customer or customer_name,
        "spoc": invoices[0].spoc if invoices else "",
        "outstanding": outstanding,
        "invoice_count": len(invoices),
        "last_due_date": max(due_dates) if due_dates else None,
        "risk_level": _risk_level(invoices, today),
        "invoices": rows,
        "customer_names": get_customer_names(database),
    }


def _invoice_row(invoice: Invoice, as_of: date) -> dict:
    """Create a presentation-safe row with dynamically calculated ageing."""

    return {
        "customer": invoice.customer,
        "spoc": invoice.spoc,
        "invoice_no": invoice.invoice_no,
        "invoice_date": invoice.invoice_date,
        "due_date": invoice.due_date,
        "inv_amount": invoice.inv_amount,
        "received": invoice.received,
        "outstanding": invoice.outstanding,
        "ageing_bucket": calculate_ageing_bucket(invoice.due_date, as_of=as_of),
        "risk_level": _risk_level([invoice], as_of),
    }


def _customer_profiles(invoices: list[Invoice], as_of: date) -> list[dict]:
    """Return compact customer cards for the dashboard."""

    grouped: dict[str, list[Invoice]] = {}
    for invoice in invoices:
        grouped.setdefault(invoice.customer, []).append(invoice)

    profiles = []
    for customer, customer_invoices in grouped.items():
        due_dates = [invoice.due_date for invoice in customer_invoices if invoice.due_date]
        profiles.append(
            {
                "customer": customer,
                "spoc": customer_invoices[0].spoc,
                "outstanding": sum(
                    (invoice.outstanding for invoice in customer_invoices), ZERO
                ),
                "invoice_count": len(customer_invoices),
                "last_due_date": max(due_dates) if due_dates else None,
                "risk_level": _risk_level(customer_invoices, as_of),
            }
        )
    return sorted(profiles, key=lambda item: item["outstanding"], reverse=True)[:6]


def _risk_level(invoices: list[Invoice], as_of: date) -> str:
    """Classify UI risk from overdue outstanding invoices."""

    overdue_count = sum(
        1
        for invoice in invoices
        if invoice.due_date is not None
        and invoice.due_date < as_of
        and invoice.outstanding > ZERO
    )
    has_older_overdue = any(
        invoice.due_date is not None
        and (as_of - invoice.due_date).days > 30
        and invoice.outstanding > ZERO
        for invoice in invoices
    )
    if has_older_overdue or overdue_count >= 3:
        return "HIGH"
    if overdue_count:
        return "MEDIUM"
    return "LOW"


def _bucket_summary(
    key: str, label: str, invoices: list[Invoice], as_of: date
) -> dict:
    """Calculate count and outstanding total for one dashboard tab."""

    matching = invoices
    if key != "all":
        matching = [
            invoice
            for invoice in invoices
            if calculate_ageing_bucket(invoice.due_date, as_of=as_of) == label
        ]
    return {
        "key": key,
        "label": label,
        "count": len(matching),
        "outstanding": sum((invoice.outstanding for invoice in matching), ZERO),
    }


def _format_upload_time(upload: UploadHistory | None) -> str:
    """Format the latest successful upload timestamp consistently in UTC."""

    if upload is None:
        return "No uploads yet"
    uploaded_at = upload.uploaded_at
    if uploaded_at.tzinfo is None:
        uploaded_at = uploaded_at.replace(tzinfo=timezone.utc)
    return uploaded_at.astimezone(timezone.utc).strftime("%d %b %Y, %I:%M %p UTC")
