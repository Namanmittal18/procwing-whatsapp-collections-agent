# ProcWing WhatsApp Collections Agent

ProcWing WhatsApp Collections Agent is a FastAPI-based accounts-receivable portal
for importing invoice workbooks, calculating dynamic ageing, generating weekly
collection reports, exposing those reports through REST APIs, and replying to
Twilio WhatsApp Sandbox messages.

The application is designed as a hiring-assignment style project with clean
separation between routes, services, templates, and database models. Business
logic lives in service modules; routes only validate input, call services, and
render HTML or JSON responses.

## Project Overview

The portal helps a collections team answer common AR questions quickly:

- Which invoices are outstanding?
- Which customers are overdue?
- What is due this week?
- What should be followed up by Friday?
- Can a collections agent ask the same questions from WhatsApp?

The workflow is:

```text
Excel Workbook
    ↓
Upload + Validation
    ↓
SQLite Invoice Store
    ↓
Dashboard / Reports / REST APIs / WhatsApp Replies
```

## Architecture

```text
Browser / Swagger / Twilio
        ↓
FastAPI Routes
        ↓
Services
        ↓
SQLAlchemy ORM
        ↓
SQLite
```

Key rules followed by the application:

- Routes stay thin and do not calculate report values.
- Ageing is calculated dynamically from due dates and is never stored in SQLite.
- Report generation is reusable across HTML pages, JSON APIs, and WhatsApp.
- Customer lookup uses RapidFuzz matching with a confidence threshold.
- Secrets are loaded from environment variables or `.env`.

## Features

- Bootstrap homepage and navigation
- Excel `.xlsx` upload with validation
- SQLite import using SQLAlchemy ORM
- Invoice dashboard with:
  - Total customers
  - Total invoices
  - Total outstanding amount
  - Latest upload time
  - Search by customer or invoice number
  - Dynamic ageing filter tabs
- Weekly Payment Schedule report
- Weekly Collection Follow-up report
- REST APIs for both reports
- Swagger/OpenAPI documentation at `/docs`
- RapidFuzz customer matching
- Twilio WhatsApp Sandbox webhook
- Production-readiness improvements:
  - User-friendly validation errors
  - Application logging
  - Environment-based configuration
  - `.env.example`
  - Demo workbook
  - Regression test coverage

## Technology Stack

- Python 3.10+
- FastAPI
- Uvicorn
- SQLAlchemy 2.x
- SQLite
- Jinja2
- Bootstrap 5
- Pandas
- OpenPyXL
- Pydantic
- RapidFuzz
- Twilio Python SDK
- python-dotenv

## Folder Structure

```text
.
├── app/
│   ├── main.py                 # FastAPI app, router registration, startup logging
│   ├── config.py               # Environment variable settings
│   ├── database.py             # SQLAlchemy engine/session setup
│   ├── logging_config.py       # Python logging configuration
│   ├── models.py               # SQLAlchemy models
│   ├── schemas.py              # Pydantic request/response schemas
│   ├── routes/
│   │   ├── upload.py           # Workbook upload routes
│   │   ├── invoices.py         # Invoice dashboard route
│   │   ├── reports.py          # HTML report routes
│   │   ├── api_reports.py      # JSON report API routes
│   │   └── whatsapp.py         # Twilio webhook route
│   ├── services/
│   │   ├── parser.py           # Excel parsing and validation
│   │   ├── ageing.py           # Dynamic ageing and dashboard services
│   │   ├── fuzzy.py            # RapidFuzz customer matching
│   │   ├── reports.py          # Payment and collection report logic
│   │   └── whatsapp.py         # WhatsApp command parsing and reply formatting
│   ├── templates/              # Jinja2 Bootstrap pages
│   └── static/
│       └── css/app.css         # Small UI polish layer
├── outputs/
│   └── final_milestone/
│       ├── ProcWing_Demo_AR.xlsx
│       └── demo_preview.png
├── tests/
│   └── test_core_workflows.py
├── uploads/
│   └── .gitkeep
├── .env.example
├── requirements.txt
└── README.md
```

Note: `database.py` and `models.py` are intentionally flat modules under `app/`
to preserve the existing assignment architecture and avoid unnecessary import
churn.

## Installation

Clone or open the project directory:

```bash
cd "/Users/namanmittal/Documents/Whatsapp AI agent"
```

## Virtual Environment

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

## Requirements

Install dependencies:

```bash
pip install -r requirements.txt
```

The dependency list is maintained in [requirements.txt](requirements.txt).

## Environment Variables

Copy the example file and update values for your environment:

```bash
cp .env.example .env
```

Required settings:

| Variable | Purpose | Example |
| --- | --- | --- |
| `DATABASE_URL` | SQLAlchemy database URL | `sqlite:///./procwing.db` |
| `SECRET_KEY` | Application secret value for deployment | `replace-with-a-long-random-value` |
| `TWILIO_ACCOUNT_SID` | Twilio account SID | `ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx` |
| `TWILIO_AUTH_TOKEN` | Twilio auth token | `replace-with-your-twilio-auth-token` |
| `TWILIO_PHONE_NUMBER` | Twilio WhatsApp sender | `whatsapp:+14155238886` |

Never commit `.env`.

## Database Setup

The application uses SQLite by default.

```bash
DATABASE_URL=sqlite:///./procwing.db
```

Tables are created automatically when the FastAPI application starts:

```bash
uvicorn app.main:app --reload
```

If you want a fresh local database, stop the server, remove `procwing.db`, and
start the app again. The next successful workbook upload will repopulate
invoices.

## Demo Data

A ready-to-upload workbook is included:

[outputs/final_milestone/ProcWing_Demo_AR.xlsx](outputs/final_milestone/ProcWing_Demo_AR.xlsx)

It includes the assignment demo customers:

- Alpha Industries
- Beta Engineering
- Zeta Manufacturing
- Omega Traders
- Acme Corporation

The workbook contains overdue invoices, invoices due in the current business
week, a future due date, and one missing due date so dashboard/report edge cases
can be demonstrated immediately.

## Running Locally

Start the app:

```bash
uvicorn app.main:app --reload
```

Open:

- Portal: <http://127.0.0.1:8000>
- Upload: <http://127.0.0.1:8000/upload>
- Invoice Dashboard: <http://127.0.0.1:8000/invoices>
- Payment Schedule: <http://127.0.0.1:8000/payment-schedule>
- Collection Follow-up: <http://127.0.0.1:8000/collection-followup>
- Swagger UI: <http://127.0.0.1:8000/docs>

## API Documentation

Swagger UI is available at:

```text
GET /docs
```

OpenAPI JSON is available at:

```text
GET /openapi.json
```

### Payment Schedule API

```http
POST /api/payment-schedule
Content-Type: application/json
```

Request:

```json
{
  "customer_name": "Alpha Industries"
}
```

Successful response fields:

```json
{
  "customer_name": "Alpha Industries",
  "overdue_amount": 250000.0,
  "due_this_week": 125000.0,
  "total_outstanding": 425000.0,
  "ageing_breakdown": [],
  "invoice_list": []
}
```

### Collection Follow-up API

```http
POST /api/collection-followup
Content-Type: application/json
```

Request:

```json
{
  "customer_name": "Zeta Manufacturing"
}
```

Successful response fields:

```json
{
  "customer_name": "Zeta Manufacturing",
  "spoc": "Zoya Khan",
  "overdue_amount": 175000.0,
  "due_this_week": 75000.0,
  "total_collection_target": 250000.0,
  "daily_breakdown": [],
  "total_due_by_friday": 175000.0,
  "invoice_list": []
}
```

### API Status Codes

| Status | Meaning |
| --- | --- |
| `200` | Report generated successfully |
| `400` | Malformed JSON request |
| `404` | Customer not found or no outstanding invoices |
| `422` | Schema validation failed |
| `500` | Unexpected server error |

## WhatsApp Integration

The WhatsApp webhook is:

```text
POST /webhook/whatsapp
```

Supported commands:

```text
Payment schedule <Customer>
Payment schedule for <Customer>
Weekly payment schedule <Customer>
Collection follow-up <Customer>
Collection followup <Customer>
Weekly collection follow-up <Customer>
```

Examples:

```text
Payment schedule Alpha
Collection follow-up Zeta
Weekly payment schedule Infosys
```

The webhook uses fuzzy customer matching, so short names such as `Alpha` can
match full customer names imported from the workbook.

## Twilio Setup

1. Log in to the Twilio Console.
2. Open **Messaging → Try it out → Send a WhatsApp message**.
3. Activate the WhatsApp Sandbox.
4. Send the Twilio Sandbox `join` code from your phone to the Sandbox number.
5. Set these environment variables in `.env`:

```env
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=replace-with-your-twilio-auth-token
TWILIO_PHONE_NUMBER=whatsapp:+14155238886
```

## ngrok Setup

Install ngrok, then expose the local FastAPI server:

```bash
ngrok http 8000
```

Copy the HTTPS forwarding URL and configure Twilio:

```text
https://YOUR-NGROK-DOMAIN/webhook/whatsapp
```

Twilio Sandbox setting:

- **When a message comes in:** `https://YOUR-NGROK-DOMAIN/webhook/whatsapp`
- **Method:** `POST`

Send a test WhatsApp message:

```text
Payment schedule Alpha
```

Expected result: Twilio receives HTTP 200 and returns a formatted WhatsApp
report.

## Testing

Run the automated regression tests:

```bash
python -m unittest discover -v
```

Recommended manual demo checklist:

1. Start the app with `uvicorn app.main:app --reload`.
2. Open `/upload`.
3. Upload `outputs/final_milestone/ProcWing_Demo_AR.xlsx`.
4. Confirm redirect to `/invoices`.
5. Confirm invoice summary cards and ageing tabs are populated.
6. Search for `Alpha` on the dashboard.
7. Generate `/payment-schedule?customer=Alpha`.
8. Generate `/collection-followup?customer=Zeta`.
9. Open `/docs` and test both report APIs.
10. Send `Payment schedule Alpha` to the Twilio Sandbox.
11. Confirm the WhatsApp reply contains overdue, due-this-week, ageing, and top
    invoice details.

## Logging

The application uses Python logging and writes to standard output. Important
events include:

- Application startup
- Workbook upload
- Workbook parsing
- Rows inserted
- Invoice retrieval
- Payment schedule generation
- Collection follow-up generation
- WhatsApp incoming request
- WhatsApp reply generation
- Unhandled errors

## Troubleshooting

| Problem | Resolution |
| --- | --- |
| Upload says the file is invalid | Confirm the file is `.xlsx`, not `.xls`, `.pdf`, or `.docx`. |
| Upload says columns are missing | Verify the workbook has `Customer`, `SPOC`, `Invoice No`, `Invoice Date`, `Due Date`, `Inv Amount`, `Received`, and `Outstanding`. |
| Dashboard has no invoices | Upload a valid workbook first. |
| API returns 404 | Check the customer name or upload invoices with outstanding balances. |
| WhatsApp returns unknown command | Use `Payment schedule <Customer>` or `Collection follow-up <Customer>`. |
| Twilio does not receive replies | Confirm ngrok is running, the webhook URL uses HTTPS, and Twilio Sandbox is configured for POST. |
| Swagger does not show endpoints | Restart the FastAPI server and open `/docs`. |

## Deployment Notes

- Use a production ASGI server configuration appropriate to the hosting
  platform.
- Set environment variables in the deployment platform rather than committing
  `.env`.
- Use a persistent database for production deployments.
- Forward logs to the platform log collector.
- Configure a stable HTTPS webhook URL for Twilio instead of a temporary ngrok
  URL.
- Rotate Twilio credentials if they are ever exposed.

## Production Checklist

- [x] No hardcoded secrets
- [x] `.env.example` provided
- [x] Upload validation for invalid/corrupted/empty workbooks
- [x] Dynamic ageing calculation in services
- [x] Report business logic in services
- [x] REST APIs reuse report services
- [x] Twilio webhook reuses report services
- [x] Logging added for major workflows
- [x] Swagger endpoint metadata added
- [x] Demo workbook included
- [x] Regression tests included
- [x] Responsive Bootstrap pages retained

## Future Improvements

- Add user authentication and role-based access.
- Move from SQLite to PostgreSQL for production workloads.
- Add export options for PDF/Excel report downloads.
- Add background jobs for scheduled WhatsApp follow-ups.
- Add Twilio request signature validation for public deployments.
- Add CI to run tests and linting automatically.
- Add pagination for very large invoice imports.
