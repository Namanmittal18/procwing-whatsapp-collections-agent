"""End-to-end regression checks for the main ProcWing workflows."""

import asyncio
import json
from pathlib import Path
from urllib.parse import urlencode
import unittest

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Invoice


ROOT_DIR = Path(__file__).resolve().parents[1]
DEMO_WORKBOOK = ROOT_DIR / "outputs" / "final_milestone" / "ProcWing_Demo_AR.xlsx"


class ASGIResponse:
    """Minimal response object returned by the local ASGI test harness."""

    def __init__(self, status_code: int, headers: dict[str, str], body: bytes):
        self.status_code = status_code
        self.headers = headers
        self.body = body
        self.text = body.decode("utf-8", errors="replace")

    def json(self):
        """Decode a JSON response body."""

        return json.loads(self.text)


def request(
    method: str,
    path: str,
    *,
    query: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    body: bytes = b"",
) -> ASGIResponse:
    """Call the FastAPI app without requiring external test dependencies."""

    return asyncio.run(
        _request_async(method, path, query=query, headers=headers, body=body)
    )


async def _request_async(
    method: str,
    path: str,
    *,
    query: dict[str, str] | None,
    headers: dict[str, str] | None,
    body: bytes,
) -> ASGIResponse:
    sent_body = False
    events: list[dict] = []
    encoded_query = urlencode(query or {}).encode()
    encoded_headers = [
        (key.lower().encode(), value.encode()) for key, value in (headers or {}).items()
    ]
    encoded_headers.append((b"host", b"testserver"))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": encoded_query,
        "headers": encoded_headers,
        "server": ("testserver", 80),
        "client": ("testclient", 123),
    }

    async def receive() -> dict:
        nonlocal sent_body
        if not sent_body:
            sent_body = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message: dict) -> None:
        events.append(message)

    await app(scope, receive, send)

    status_code = 500
    response_headers: dict[str, str] = {}
    response_body = bytearray()
    for event in events:
        if event["type"] == "http.response.start":
            status_code = event["status"]
            response_headers = {
                key.decode(): value.decode() for key, value in event.get("headers", [])
            }
        elif event["type"] == "http.response.body":
            response_body.extend(event.get("body", b""))

    return ASGIResponse(status_code, response_headers, bytes(response_body))


def json_request(path: str, payload: dict | bytes) -> ASGIResponse:
    """Send JSON or raw bytes to an API endpoint."""

    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return request(
        "POST",
        path,
        headers={"content-type": "application/json"},
        body=body,
    )


def form_request(path: str, payload: dict[str, str]) -> ASGIResponse:
    """Send a form-encoded request."""

    return request(
        "POST",
        path,
        headers={"content-type": "application/x-www-form-urlencoded"},
        body=urlencode(payload).encode(),
    )


def multipart_upload(path: str, filename: str, content: bytes) -> ASGIResponse:
    """Send a multipart file upload."""

    boundary = "----ProcWingRegressionBoundary"
    body = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; '
        f'filename="{filename}"\r\n'
        "Content-Type: application/vnd.openxmlformats-officedocument."
        "spreadsheetml.sheet\r\n\r\n"
    ).encode() + content + f"\r\n--{boundary}--\r\n".encode()
    return request(
        "POST",
        path,
        headers={"content-type": f"multipart/form-data; boundary={boundary}"},
        body=body,
    )


class CoreWorkflowTests(unittest.TestCase):
    """Regression coverage for upload, reports, APIs, docs, and WhatsApp."""

    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.SessionTesting = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
        )
        Base.metadata.create_all(bind=self.engine)

        def override_db():
            database = self.SessionTesting()
            try:
                yield database
            finally:
                database.close()

        app.dependency_overrides[get_db] = override_db

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def test_demo_upload_dashboard_reports_apis_and_whatsapp(self) -> None:
        """Verify the final demo workflow from upload through Twilio reply."""

        self.assertTrue(DEMO_WORKBOOK.exists(), "Demo workbook is missing")
        upload = multipart_upload(
            "/upload",
            "ProcWing_Demo_AR.xlsx",
            DEMO_WORKBOOK.read_bytes(),
        )
        self.assertEqual(upload.status_code, 303)
        self.assertIn("/invoices", upload.headers.get("location", ""))

        with self.SessionTesting() as database:
            invoice_count = len(database.scalars(select(Invoice)).all())
        self.assertEqual(invoice_count, 10)

        dashboard = request("GET", "/invoices", query={"q": "Alpha"})
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn("Alpha Industries", dashboard.text)

        profile = request("GET", "/invoices/customer/Alpha Industries")
        self.assertEqual(profile.status_code, 200)
        self.assertIn("Customer Profile", profile.text)
        self.assertIn("Alpha Industries", profile.text)

        payment_page = request(
            "GET",
            "/payment-schedule",
            query={"customer": "Alpha"},
        )
        self.assertEqual(payment_page.status_code, 200)
        self.assertIn("Weekly Payment Schedule", payment_page.text)

        collection_page = request(
            "GET",
            "/collection-followup",
            query={"customer": "Zeta"},
        )
        self.assertEqual(collection_page.status_code, 200)
        self.assertIn("Weekly Collection Follow-up", collection_page.text)

        payment_api = json_request(
            "/api/payment-schedule",
            {"customer_name": "Alpha"},
        )
        self.assertEqual(payment_api.status_code, 200)
        self.assertEqual(payment_api.json()["customer_name"], "Alpha Industries")

        collection_api = json_request(
            "/api/collection-followup",
            {"customer_name": "Zeta Manufacturing"},
        )
        self.assertEqual(collection_api.status_code, 200)
        self.assertEqual(
            collection_api.json()["customer_name"],
            "Zeta Manufacturing",
        )

        malformed_json = json_request("/api/payment-schedule", b"{")
        self.assertEqual(malformed_json.status_code, 400)

        validation_error = json_request("/api/payment-schedule", {"customer_name": ""})
        self.assertEqual(validation_error.status_code, 422)

        not_found = json_request(
            "/api/payment-schedule",
            {"customer_name": "Unknown Customer"},
        )
        self.assertEqual(not_found.status_code, 404)

        openapi = request("GET", "/openapi.json")
        self.assertEqual(openapi.status_code, 200)
        paths = openapi.json()["paths"]
        self.assertIn("/api/payment-schedule", paths)
        self.assertIn("/api/collection-followup", paths)
        self.assertIn("/webhook/whatsapp", paths)

        whatsapp = form_request(
            "/webhook/whatsapp",
            {
                "Body": "Payment schedule Alpha",
                "From": "whatsapp:+919999999999",
            },
        )
        self.assertEqual(whatsapp.status_code, 200)
        self.assertIn("Weekly Payment Schedule", whatsapp.text)
        self.assertIn("Alpha Industries", whatsapp.text)

    def test_upload_validation_rejects_non_excel_files(self) -> None:
        """Confirm upload validation fails gracefully for non-Excel files."""

        response = multipart_upload("/upload", "invalid.pdf", b"%PDF-1.4")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Please select an .xlsx file.", response.text)

    def test_whatsapp_usage_errors_are_helpful(self) -> None:
        """Confirm WhatsApp empty and unknown messages return usage guidance."""

        empty = form_request(
            "/webhook/whatsapp",
            {"Body": "", "From": "whatsapp:+919999999999"},
        )
        self.assertEqual(empty.status_code, 200)
        self.assertIn("Please send a report command.", empty.text)

        unknown = form_request(
            "/webhook/whatsapp",
            {"Body": "hello", "From": "whatsapp:+919999999999"},
        )
        self.assertEqual(unknown.status_code, 200)
        self.assertIn("Unknown command.", unknown.text)


if __name__ == "__main__":
    unittest.main()
