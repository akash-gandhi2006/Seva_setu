# ==============================================================================
# app/services/report_service.py
#
# Field Report Service — Pipeline Orchestrator
#
# This is the CORE PIPELINE that ties all external services together.
# Data flow for POST /api/reports/upload:
#
#   1. Receive image bytes from the API router
#   2. [Document AI]  → extract_text_from_image()  → raw OCR text
#   3. [Vertex AI]    → analyze_ocr_text()          → AIAnalysisResult (structured JSON)
#   4. [Maps API]     → geocode_location()           → GeoPoint (lat/lng)
#   5. [Firestore]    → save ReportDocument          → document ID
#   6. Return         → ReportUploadResponse         → to client
# ==============================================================================

import logging
from datetime import datetime, timezone

from google.cloud import firestore

from app.core.database import Collections
from app.models.report import (
    AIAnalysisResult,
    GeoPoint,
    ReportDocument,
    ReportUploadResponse,
)
from app.services import document_ai_service, maps_service, vertex_ai_service

logger = logging.getLogger(__name__)


async def process_and_save_report(
    image_bytes: bytes,
    mime_type: str,
    submitted_by_uid: str,
    db: firestore.Client,
) -> ReportUploadResponse:
    """
    Executes the full field report processing pipeline and saves to Firestore.

    Args:
        image_bytes:       Raw bytes of the uploaded image file.
        mime_type:         MIME type of the image (e.g., "image/jpeg").
        submitted_by_uid:  Firebase UID of the authenticated field worker.
        db:                Injected Firestore client.

    Returns:
        ReportUploadResponse containing the new report_id and analysis results.

    Raises:
        RuntimeError: If any pipeline step fails critically.
    """

    # ------------------------------------------------------------------
    # STEP 1: OCR — Extract text from image using Document AI
    # ------------------------------------------------------------------
    logger.info("report_service [Step 1/4]: Sending image to Document AI for OCR.")
    raw_ocr_text: str = await document_ai_service.extract_text_from_image(
        image_bytes=image_bytes,
        mime_type=mime_type,
    )

    # ------------------------------------------------------------------
    # STEP 2: AI Analysis — Extract structured data using Gemini Pro
    # ------------------------------------------------------------------
    logger.info("report_service [Step 2/4]: Sending OCR text to Vertex AI (Gemini Pro) for analysis.")
    analysis: AIAnalysisResult = await vertex_ai_service.analyze_ocr_text(
        ocr_text=raw_ocr_text,
    )

    # ------------------------------------------------------------------
    # STEP 3: Geocoding — Convert location text to lat/lng
    # ------------------------------------------------------------------
    logger.info("report_service [Step 3/4]: Geocoding location: '%s'.", analysis.location_text)
    location: GeoPoint | None = await maps_service.geocode_location(
        location_text=analysis.location_text,
    )

    # ------------------------------------------------------------------
    # STEP 4: Persist — Build the Firestore document and save it
    # ------------------------------------------------------------------
    logger.info("report_service [Step 4/4]: Saving report to Firestore.")

    now = datetime.now(timezone.utc)
    report_doc = ReportDocument(
        submitted_by_uid=submitted_by_uid,
        raw_ocr_text=raw_ocr_text,
        image_gcs_uri=None,   # TODO: Upload to Cloud Storage and store GCS URI here
        analysis=analysis,
        location=location,
        status="open",
        created_at=now,
        updated_at=now,
    )

    # Use Pydantic's model_dump to convert to a dict Firestore can store.
    # mode="json" ensures datetime objects are serialized to ISO strings.
    doc_data = report_doc.model_dump(mode="json")

    # Firestore auto-generates the document ID (add() returns a DocumentReference)
    _, doc_ref = db.collection(Collections.REPORTS).add(doc_data)
    report_id: str = doc_ref.id

    logger.info("report_service: Pipeline complete. Report saved with ID: %s", report_id)

    return ReportUploadResponse(
        report_id=report_id,
        message="Report processed and saved successfully.",
        analysis=analysis,
        location=location,
    )


async def get_report_by_id(report_id: str, db: firestore.Client) -> dict | None:
    """
    Fetches a single report document from Firestore by its document ID.

    Args:
        report_id: The Firestore document ID.
        db:        Injected Firestore client.

    Returns:
        The report data as a dict (including the document ID), or None if not found.
    """
    doc_ref = db.collection(Collections.REPORTS).document(report_id)
    snapshot = doc_ref.get()

    if not snapshot.exists:
        return None

    data = snapshot.to_dict()
    data["report_id"] = snapshot.id
    return data


async def list_reports(
    db: firestore.Client,
    status_filter: str | None = None,
    limit: int = 50,
) -> list[dict]:
    """
    Lists reports from Firestore, optionally filtered by status.

    Args:
        db:            Injected Firestore client.
        status_filter: Optional status value ('open', 'assigned', 'resolved').
        limit:         Maximum number of reports to return (default 50).

    Returns:
        List of report dicts ordered by created_at descending.
    """
    query = db.collection(Collections.REPORTS)

    if status_filter:
        query = query.where(filter=firestore.FieldFilter("status", "==", status_filter))

    query = query.order_by("created_at", direction=firestore.Query.DESCENDING).limit(limit)
    docs = query.stream()

    results = []
    for doc in docs:
        data = doc.to_dict()
        data["report_id"] = doc.id
        results.append(data)

    return results
