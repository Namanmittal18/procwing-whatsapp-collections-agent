"""Routes for viewing imported invoices."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.ageing import build_customer_profile, build_dashboard


router = APIRouter(prefix="/invoices", tags=["invoices"])


@router.get(
    "",
    response_class=HTMLResponse,
    name="invoice_list",
    summary="Show invoice dashboard",
    description=(
        "Renders imported invoices with summary cards, customer/invoice search, "
        "dynamic ageing buckets, and responsive Bootstrap tables."
    ),
    responses={
        200: {"description": "Invoice dashboard rendered successfully"},
        500: {"description": "Unexpected server error"},
    },
)
def invoice_list(request: Request, database: Session = Depends(get_db)):
    """Display the invoice dashboard."""

    dashboard = build_dashboard(
        database,
        search=request.query_params.get("q", ""),
        bucket=request.query_params.get("bucket", "all"),
    )
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="invoices.html",
        context={
            **dashboard,
            "imported": request.query_params.get("imported"),
            "customers": request.query_params.get("customers"),
            "skipped": request.query_params.get("skipped"),
        },
    )


@router.get(
    "/customer/{customer_name}",
    response_class=HTMLResponse,
    name="customer_profile",
    summary="Show customer profile",
    description=(
        "Renders a customer-level invoice profile using existing imported data."
    ),
    responses={
        200: {"description": "Customer profile rendered successfully"},
        500: {"description": "Unexpected server error"},
    },
)
def customer_profile(
    customer_name: str,
    request: Request,
    database: Session = Depends(get_db),
):
    """Display a customer-level profile page."""

    profile = build_customer_profile(database, customer_name)
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="customer_profile.html",
        context={"profile": profile},
    )
