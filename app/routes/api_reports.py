"""REST API routes for generating accounts-receivable reports."""

from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session
from starlette.requests import Request
from starlette.responses import Response

from app.database import get_db
from app.schemas import (
    CollectionFollowupResponse,
    PaymentScheduleResponse,
    ReportRequest,
)
from app.services.reports import (
    generate_collection_followup,
    generate_payment_schedule,
)


class BadRequestValidationRoute(APIRoute):
    """Return 400 for malformed JSON and retain 422 for schema validation."""

    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        original_handler = super().get_route_handler()

        async def validation_handler(request: Request) -> Response:
            try:
                return await original_handler(request)
            except RequestValidationError as exc:
                errors = exc.errors()
                if any(error.get("type") == "json_invalid" for error in errors):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=jsonable_encoder(
                            [
                                {
                                    key: value
                                    for key, value in error.items()
                                    if key != "ctx"
                                }
                                for error in errors
                            ]
                        ),
                    ) from exc
                raise

        return validation_handler


router = APIRouter(
    prefix="/api",
    tags=["Report APIs"],
    route_class=BadRequestValidationRoute,
)


@router.post(
    "/payment-schedule",
    response_model=PaymentScheduleResponse,
    summary="Generate a weekly payment schedule",
    description=(
        "Generates a JSON weekly payment schedule for the best fuzzy customer "
        "match. The route delegates all report calculations to services and "
        "returns 404 when the customer is unknown or has no outstanding invoices."
    ),
    responses={
        200: {
            "description": "Payment schedule generated successfully",
            "model": PaymentScheduleResponse,
        },
        400: {"description": "Malformed JSON request"},
        404: {"description": "Customer not found or no outstanding invoices"},
        422: {"description": "Request validation failed"},
        500: {"description": "Internal server error"},
    },
)
def payment_schedule_api(
    payload: ReportRequest,
    database: Session = Depends(get_db),
) -> PaymentScheduleResponse:
    """Return the existing payment-schedule report as JSON."""

    report = generate_payment_schedule(payload.customer_name, database=database)
    if not report.found:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=report.message or "Customer not found.",
        )
    return PaymentScheduleResponse.from_report(report)


@router.post(
    "/collection-followup",
    response_model=CollectionFollowupResponse,
    summary="Generate a weekly collection follow-up",
    description=(
        "Generates a JSON weekly collection follow-up for the best fuzzy "
        "customer match. The route delegates all calculations to services and "
        "returns 404 when the customer is unknown or has no outstanding invoices."
    ),
    responses={
        200: {
            "description": "Collection follow-up generated successfully",
            "model": CollectionFollowupResponse,
        },
        400: {"description": "Malformed JSON request"},
        404: {"description": "Customer not found or no outstanding invoices"},
        422: {"description": "Request validation failed"},
        500: {"description": "Internal server error"},
    },
)
def collection_followup_api(
    payload: ReportRequest,
    database: Session = Depends(get_db),
) -> CollectionFollowupResponse:
    """Return the existing collection-follow-up report as JSON."""

    report = generate_collection_followup(payload.customer_name, database=database)
    if not report.found:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=report.message or "Customer not found.",
        )
    return CollectionFollowupResponse.from_report(report)
