"""Parse and validate accounts receivable Excel workbooks."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import logging
from typing import BinaryIO

import pandas as pd


logger = logging.getLogger(__name__)
MAX_WORKBOOK_SIZE = 10 * 1024 * 1024


REQUIRED_COLUMNS = (
    "Customer",
    "SPOC",
    "Invoice No",
    "Invoice Date",
    "Due Date",
    "Inv Amount",
    "Received",
    "Outstanding",
)


class WorkbookValidationError(ValueError):
    """Raised when an uploaded workbook cannot be imported safely."""


@dataclass(frozen=True)
class ParseResult:
    """Clean invoice records and summary information from a workbook."""

    invoices: list[dict]
    skipped_rows: int

    @property
    def unique_customers(self) -> int:
        return len({invoice["customer"] for invoice in self.invoices})


def parse_invoice_workbook(file: BinaryIO) -> ParseResult:
    """Read an Excel workbook and return rows ready for the Invoice model."""

    try:
        file.seek(0, 2)
        file_size = file.tell()
        file.seek(0)
    except (AttributeError, OSError):
        file_size = None

    if file_size == 0:
        logger.error("Invalid workbook format: empty file")
        raise WorkbookValidationError("The uploaded workbook is empty.")
    if file_size is not None and file_size > MAX_WORKBOOK_SIZE:
        logger.error("Invalid workbook format: workbook exceeds size limit")
        raise WorkbookValidationError("The workbook is too large. Maximum size is 10 MB.")

    logger.info("Workbook parsing started")
    try:
        dataframe = pd.read_excel(file, engine="openpyxl")
    except Exception as exc:
        logger.error("Invalid workbook format: workbook could not be read")
        raise WorkbookValidationError(
            "The workbook could not be read. Please upload a valid .xlsx file."
        ) from exc

    dataframe.columns = [str(column).strip() for column in dataframe.columns]
    if dataframe.empty:
        logger.error("Invalid workbook format: empty workbook")
        raise WorkbookValidationError("The workbook contains no data rows.")

    missing_columns = [
        column for column in REQUIRED_COLUMNS if column not in dataframe.columns
    ]
    if missing_columns:
        logger.error("Invalid workbook format: missing required columns")
        raise WorkbookValidationError(
            f"Missing required columns: {', '.join(missing_columns)}"
        )

    invoices: list[dict] = []
    skipped_rows = 0

    for _, row in dataframe.iterrows():
        invoice = _parse_row(row)
        if invoice is None:
            skipped_rows += 1
            continue
        invoices.append(invoice)

    if not invoices:
        logger.error("Invalid workbook format: no valid invoice rows")
        raise WorkbookValidationError("The workbook contains no valid invoice rows.")

    logger.info("Parsed %d invoices", len(invoices))
    return ParseResult(invoices=invoices, skipped_rows=skipped_rows)


def _parse_row(row: pd.Series) -> dict | None:
    """Convert one spreadsheet row, or return None when it is invalid."""

    customer = _text_value(row["Customer"])
    spoc = _text_value(row["SPOC"])
    invoice_no = _text_value(row["Invoice No"])
    invoice_date = _date_value(row["Invoice Date"])

    amounts = [
        _decimal_value(row["Inv Amount"]),
        _decimal_value(row["Received"]),
        _decimal_value(row["Outstanding"]),
    ]

    if not all((customer, spoc, invoice_no, invoice_date)) or any(
        amount is None for amount in amounts
    ):
        return None

    return {
        "customer": customer,
        "spoc": spoc,
        "invoice_no": invoice_no,
        "invoice_date": invoice_date,
        "due_date": _date_value(row["Due Date"]),
        "inv_amount": amounts[0],
        "received": amounts[1],
        "outstanding": amounts[2],
    }


def _text_value(value: object) -> str | None:
    if pd.isna(value):
        return None
    text = str(value).strip()
    return text or None


def _date_value(value: object) -> date | None:
    if pd.isna(value):
        return None
    parsed = pd.to_datetime(value, errors="coerce")
    return None if pd.isna(parsed) else parsed.date()


def _decimal_value(value: object) -> Decimal | None:
    if pd.isna(value):
        return None
    try:
        return Decimal(str(value))
    except (ValueError, ArithmeticError):
        return None
