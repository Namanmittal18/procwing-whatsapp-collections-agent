"""Pydantic schemas used at the application boundary."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class InvoiceBase(BaseModel):
    """Fields shared by invoice input and output schemas."""

    customer: str
    spoc: str
    invoice_no: str
    invoice_date: date
    due_date: date | None = None
    inv_amount: Decimal
    received: Decimal
    outstanding: Decimal


class InvoiceRead(InvoiceBase):
    """Invoice representation returned by future API endpoints."""

    id: int

    model_config = ConfigDict(from_attributes=True)


class ReportRequest(BaseModel):
    """Customer input shared by report-generation APIs."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"customer_name": "Alpha Industries"},
                {"customer_name": "Zeta Manufacturing"},
            ]
        }
    )

    customer_name: str = Field(
        min_length=1,
        max_length=255,
        examples=["Alpha Industries Pvt Ltd"],
    )

    @field_validator("customer_name")
    @classmethod
    def normalize_customer_name(cls, value: str) -> str:
        """Reject whitespace-only names and normalize surrounding whitespace."""

        normalized = value.strip()
        if not normalized:
            raise ValueError("customer_name must not be blank")
        return normalized


class ReportInvoice(BaseModel):
    """Invoice row returned by report APIs."""

    invoice_number: str
    due_date: date | None
    outstanding: float


class AgeingBreakdownItem(BaseModel):
    """Ageing total returned by the payment-schedule API."""

    label: str
    amount: float


class PaymentScheduleResponse(BaseModel):
    """Public API representation of a weekly payment schedule."""

    customer_name: str
    overdue_amount: float
    due_this_week: float
    total_outstanding: float
    ageing_breakdown: list[AgeingBreakdownItem]
    invoice_list: list[ReportInvoice]

    @classmethod
    def from_report(cls, report) -> "PaymentScheduleResponse":
        """Serialize a payment-schedule service result without recalculation."""

        return cls(
            customer_name=report.customer_name,
            overdue_amount=report.overdue_amount,
            due_this_week=report.due_this_week,
            total_outstanding=report.total_outstanding,
            ageing_breakdown=[
                AgeingBreakdownItem(label=row.label, amount=row.amount)
                for row in report.ageing_breakdown
            ],
            invoice_list=[
                ReportInvoice(
                    invoice_number=invoice.invoice_number,
                    due_date=invoice.due_date,
                    outstanding=invoice.outstanding,
                )
                for invoice in report.invoices
            ],
        )


class DailyBreakdownItem(BaseModel):
    """Daily collection amount returned by the follow-up API."""

    label: str
    business_date: date | None
    amount: float


class CollectionFollowupResponse(BaseModel):
    """Public API representation of a weekly collection follow-up."""

    customer_name: str
    spoc: str
    overdue_amount: float
    due_this_week: float
    total_collection_target: float
    daily_breakdown: list[DailyBreakdownItem]
    total_due_by_friday: float
    invoice_list: list[ReportInvoice]

    @classmethod
    def from_report(cls, report) -> "CollectionFollowupResponse":
        """Serialize a collection-follow-up result without recalculation."""

        return cls(
            customer_name=report.customer_name,
            spoc=report.spoc,
            overdue_amount=report.overdue_amount,
            due_this_week=report.due_this_week,
            total_collection_target=report.total_collection_target,
            daily_breakdown=[
                DailyBreakdownItem(
                    label=row.label,
                    business_date=row.business_date,
                    amount=row.amount,
                )
                for row in report.daily_breakdown
            ],
            total_due_by_friday=report.total_due_by_friday,
            invoice_list=[
                ReportInvoice(
                    invoice_number=invoice.invoice_number,
                    due_date=invoice.due_date,
                    outstanding=invoice.outstanding,
                )
                for invoice in report.invoices
            ],
        )
