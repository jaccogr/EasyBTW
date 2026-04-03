"""Yuki SOAP API client for uploading documents to Yuki's postbus.

Uses the Archive webservice to:
1. Authenticate with API key
2. Upload PDF documents (base64-encoded)

Yuki's 'scan & herken' then automatically processes the uploaded documents:
- OCR reads supplier, amount, BTW, date
- Matches to existing suppliers
- Creates booking proposals

Reference: https://api.yukiworks.nl/ws/Archive.asmx
"""

import base64
import logging
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path

logger = logging.getLogger(__name__)

YUKI_ARCHIVE_URL = "https://api.yukiworks.nl/ws/Archive.asmx"
YUKI_NS = "http://www.theyukicompany.com/"


class YukiClient:
    """SOAP client for Yuki Archive webservice."""

    def __init__(self, api_key: str, administration_id: str):
        self.api_key = api_key
        self.administration_id = administration_id
        self._session_id: str | None = None

    def _soap_request(self, action: str, body_xml: str) -> ET.Element:
        """Send a SOAP request and return the parsed response body."""
        envelope = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" '
            f'xmlns:yuki="{YUKI_NS}">'
            f"<soap:Body>{body_xml}</soap:Body>"
            "</soap:Envelope>"
        )

        req = urllib.request.Request(
            YUKI_ARCHIVE_URL,
            data=envelope.encode("utf-8"),
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "SOAPAction": f"{YUKI_NS}{action}",
            },
        )

        try:
            resp = urllib.request.urlopen(req, timeout=30)
            result = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8", errors="replace") if e.fp else ""
            logger.error("Yuki SOAP error %d for %s: %s", e.code, action, error_body[:500])
            raise RuntimeError(
                f"Yuki API fout (HTTP {e.code}). Controleer je API-sleutel en rechten."
            ) from e
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            raise RuntimeError(
                f"Kan geen verbinding maken met Yuki: {e}"
            ) from e

        root = ET.fromstring(result)
        body = root.find(".//{http://schemas.xmlsoap.org/soap/envelope/}Body")
        if body is None:
            raise RuntimeError("Ongeldig SOAP antwoord van Yuki.")
        return body

    def authenticate(self) -> str:
        """Authenticate and return a session ID."""
        body_xml = (
            "<yuki:Authenticate>"
            f"<yuki:accessKey>{self.api_key}</yuki:accessKey>"
            "</yuki:Authenticate>"
        )
        resp_body = self._soap_request("Authenticate", body_xml)

        el = resp_body.find(f".//{{{YUKI_NS}}}AuthenticateResult")
        if el is None or not el.text:
            raise RuntimeError(
                "Yuki authenticatie mislukt. Controleer je API-sleutel."
            )

        self._session_id = el.text
        logger.info("Yuki authenticated, session: %s...", self._session_id[:12])
        return self._session_id

    def upload_document(self, pdf_path: Path, filename: str | None = None) -> str:
        """Upload a PDF document to Yuki's postbus.

        Args:
            pdf_path: Path to the PDF file
            filename: Optional display filename (defaults to pdf_path.name)

        Returns:
            Document ID assigned by Yuki
        """
        if not self._session_id:
            self.authenticate()

        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF niet gevonden: {pdf_path}")

        # Read and base64-encode the PDF
        pdf_bytes = pdf_path.read_bytes()
        pdf_b64 = base64.b64encode(pdf_bytes).decode("ascii")

        display_name = filename or pdf_path.name

        body_xml = (
            "<yuki:UploadDocument>"
            f"<yuki:sessionID>{self._session_id}</yuki:sessionID>"
            f"<yuki:administrationID>{self.administration_id}</yuki:administrationID>"
            f"<yuki:fileName>{display_name}</yuki:fileName>"
            f"<yuki:data>{pdf_b64}</yuki:data>"
            "</yuki:UploadDocument>"
        )

        resp_body = self._soap_request("UploadDocument", body_xml)
        el = resp_body.find(f".//{{{YUKI_NS}}}UploadDocumentResult")

        if el is None or not el.text:
            raise RuntimeError(
                f"Yuki upload mislukt voor '{display_name}'. "
                "Controleer je Archief-rechten."
            )

        doc_id = el.text
        logger.info("Uploaded to Yuki: %s -> doc_id=%s", display_name, doc_id)
        return doc_id

    def test_connection(self) -> tuple[bool, str]:
        """Test the Yuki connection. Returns (success, message)."""
        try:
            session_id = self.authenticate()
            if session_id:
                return True, "Verbinding met Yuki succesvol."
            return False, "Authenticatie mislukt."
        except RuntimeError as e:
            return False, str(e)
        except Exception as e:
            return False, f"Onverwachte fout: {e}"
