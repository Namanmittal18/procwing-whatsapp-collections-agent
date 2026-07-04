"""FastAPI application entry point."""

import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.database import Base, engine
from app.logging_config import configure_logging
from app import models  # noqa: F401 - registers models before table creation
from app.routes import api_reports, invoices, reports, upload, whatsapp


BASE_DIR = Path(__file__).resolve().parent

configure_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title="ProcWing WhatsApp Collections Agent",
    description=(
        "Upload accounts-receivable workbooks, review dynamic invoice ageing, "
        "generate weekly collection reports, and serve the same report engine "
        "through JSON APIs and the Twilio WhatsApp Sandbox."
    ),
    version="1.0.0",
    openapi_tags=[
        {
            "name": "home",
            "description": "Landing page for the ProcWing portal.",
        },
        {
            "name": "upload",
            "description": "Workbook upload and import workflow.",
        },
        {
            "name": "invoices",
            "description": "Invoice dashboard with search and ageing filters.",
        },
        {
            "name": "reports",
            "description": "Browser pages for weekly AR reports.",
        },
        {
            "name": "Report APIs",
            "description": "JSON endpoints for report generation.",
        },
        {
            "name": "WhatsApp",
            "description": "Twilio WhatsApp Sandbox webhook.",
        },
    ],
)

app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static",
)
templates = Jinja2Templates(directory=BASE_DIR / "templates")
app.state.templates = templates

app.include_router(upload.router)
app.include_router(invoices.router)
app.include_router(reports.router)
app.include_router(api_reports.router)
app.include_router(whatsapp.router)

# Creating the table at startup keeps this small assignment easy to run.
Base.metadata.create_all(bind=engine)


@app.on_event("startup")
def log_application_startup() -> None:
    """Record successful application startup."""

    logger.info("Application started")


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log unexpected failures and return a safe HTTP 500 response."""

    logger.error(
        "Unhandled error on %s",
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected error occurred. Please try again later."},
    )


@app.get(
    "/",
    tags=["home"],
    summary="Show the portal homepage",
    description=(
        "Renders the Bootstrap landing page with navigation to workbook upload, "
        "invoice dashboard, reports, APIs, and WhatsApp setup guidance."
    ),
    responses={
        200: {"description": "Homepage rendered successfully"},
        500: {"description": "Unexpected server error"},
    },
)
def homepage(request: Request):
    """Render the application homepage."""

    return templates.TemplateResponse(
        request=request,
        name="index.html",
    )
