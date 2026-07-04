"""Routes for accounts-receivable reports."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.ageing import get_customer_names
from app.services.reports import (
    generate_collection_followup,
    generate_payment_schedule,
)


router = APIRouter(tags=["reports"])


@router.get(
    "/payment-schedule",
    response_class=HTMLResponse,
    name="payment_schedule",
    summary="Show weekly payment schedule report",
    description=(
        "Renders the customer search page and, when a customer is supplied, "
        "displays overdue, current-week, total outstanding, ageing breakdown, "
        "and invoice rows from the report service."
    ),
    responses={
        200: {"description": "Payment schedule page rendered successfully"},
        500: {"description": "Unexpected server error"},
    },
)
def payment_schedule(request: Request, database: Session = Depends(get_db)):
    """Render the payment schedule search page and generated report."""

    customer = request.query_params.get("customer")
    report = (
        generate_payment_schedule(customer, database=database)
        if customer is not None
        else None
    )
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="payment_schedule.html",
        context={
            "customer": customer or "",
            "report": report,
            "customer_names": get_customer_names(database),
        },
    )


@router.get(
    "/collection-followup",
    response_class=HTMLResponse,
    name="collection_followup",
    summary="Show weekly collection follow-up report",
    description=(
        "Renders the customer search page and, when a customer is supplied, "
        "displays SPOC, overdue amount, due-this-week amount, collection target, "
        "daily breakdown, and invoice rows from the report service."
    ),
    responses={
        200: {"description": "Collection follow-up page rendered successfully"},
        500: {"description": "Unexpected server error"},
    },
)
def collection_followup(request: Request, database: Session = Depends(get_db)):
    """Render the collection follow-up search page and generated report."""

    customer = request.query_params.get("customer")
    report = (
        generate_collection_followup(customer, database=database)
        if customer is not None
        else None
    )
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="collection_followup.html",
        context={
            "customer": customer or "",
            "report": report,
            "customer_names": get_customer_names(database),
        },
    )
