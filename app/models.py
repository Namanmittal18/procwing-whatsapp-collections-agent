"""SQLAlchemy database models."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import Date, DateTime, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Invoice(Base):
    """An invoice imported from the AR Excel sheet."""

    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer: Mapped[str] = mapped_column(String(255), index=True)
    spoc: Mapped[str] = mapped_column(String(255))
    invoice_no: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    invoice_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    inv_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    received: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    outstanding: Mapped[Decimal] = mapped_column(Numeric(14, 2), index=True)


class UploadHistory(Base):
    """Metadata for a successfully imported workbook."""

    __tablename__ = "upload_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
