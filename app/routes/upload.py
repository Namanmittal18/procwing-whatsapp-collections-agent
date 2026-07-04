"""Routes for uploading the accounts receivable workbook."""

import logging

from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Invoice, UploadHistory
from app.services.parser import WorkbookValidationError, parse_invoice_workbook


router = APIRouter(prefix="/upload", tags=["upload"])
logger = logging.getLogger(__name__)


@router.get(
    "",
    response_class=HTMLResponse,
    name="upload_page",
    summary="Show workbook upload form",
    description=(
        "Displays the Bootstrap form used to upload the accounts-receivable "
        "Excel workbook. The workbook is imported by the POST endpoint."
    ),
    responses={
        200: {"description": "Upload form rendered successfully"},
        500: {"description": "Unexpected server error"},
    },
)
def upload_page(request: Request):
    """Display the AR workbook upload form."""

    return request.app.state.templates.TemplateResponse(
        request=request,
        name="upload.html",
        context={"error": None},
    )


@router.post(
    "",
    response_class=HTMLResponse,
    name="upload_workbook",
    summary="Upload and import an AR workbook",
    description=(
        "Accepts a multipart .xlsx upload, validates required columns, parses "
        "invoice rows, replaces stored invoices in one database transaction, "
        "and redirects to the invoice dashboard on success."
    ),
    responses={
        303: {"description": "Workbook imported; redirected to dashboard"},
        400: {"description": "Invalid, empty, corrupted, or incomplete workbook"},
        500: {"description": "Unexpected server error"},
    },
)
def upload_workbook(
    request: Request,
    file: UploadFile = File(...),
    database: Session = Depends(get_db),
):
    """Parse an uploaded workbook and replace the stored invoices."""

    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        logger.error("Invalid workbook format: rejected filename %s", file.filename)
        return _upload_error(request, "Please select an .xlsx file.")

    logger.info("Workbook uploaded: %s", file.filename)
    try:
        result = parse_invoice_workbook(file.file)
    except WorkbookValidationError as exc:
        return _upload_error(request, str(exc))
    except Exception:
        logger.exception("Unhandled workbook parsing error")
        return _upload_error(
            request,
            "The workbook could not be processed. Please verify the file and try again.",
        )

    try:
        database.query(Invoice).delete(synchronize_session=False)
        database.add_all(Invoice(**invoice) for invoice in result.invoices)
        database.add(UploadHistory())
        database.commit()
    except SQLAlchemyError:
        database.rollback()
        logger.exception("Invoice import database error")
        return _upload_error(
            request,
            "The invoices could not be saved. Existing records were preserved.",
        )

    logger.info("Rows inserted: %d", len(result.invoices))
    invoice_list_url = request.url_for("invoice_list").include_query_params(
        imported=len(result.invoices),
        customers=result.unique_customers,
        skipped=result.skipped_rows,
    )
    return RedirectResponse(invoice_list_url, status_code=status.HTTP_303_SEE_OTHER)


def _upload_error(request: Request, message: str):
    """Render upload validation errors consistently."""

    return request.app.state.templates.TemplateResponse(
        request=request,
        name="upload.html",
        context={"error": message},
        status_code=status.HTTP_400_BAD_REQUEST,
    )
