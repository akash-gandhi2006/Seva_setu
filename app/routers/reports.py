# ==============================================================================
# app/routers/reports.py
#
# Reports Router — /api/reports
#
# Endpoints:
#   POST /api/reports/upload        → Upload image, run full pipeline, save report
#   GET  /api/reports/{report_id}   → Fetch a single report by ID
#   GET  /api/reports               → List reports (optional ?status= filter)
# ==============================================================================

import logging
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from google.cloud import firestore

from app.core.database import get_firestore_client
from app.core.firebase import get_current_user
from app.models.report import ReportUploadResponse
from app.services import report_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/reports",
    tags=["Field Reports"],
)

# --------------------------------------------------------------------------
# Supported MIME types for uploaded report images
# --------------------------------------------------------------------------
_ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/tiff",
    "image/webp",
    "application/pdf",
}
_MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB


# ==============================================================================
# POST /api/reports/upload
# ==============================================================================

@router.post(
    "/upload",
    response_model=ReportUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a field report image",
    description=(
        "Accepts an image of a handwritten/printed field report. "
        "Runs the full pipeline: OCR (Document AI) → AI Analysis (Gemini Pro) "
        "→ Geocoding (Maps API) → Save to Firestore. "
        "Requires a valid Firebase ID token in the Authorization header."
    ),
)
async def upload_report(
    file: Annotated[UploadFile, File(description="Image of the paper field report (JPEG, PNG, PDF, TIFF, WebP). Max 10MB.")],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[firestore.Client, Depends(get_firestore_client)],
) -> ReportUploadResponse:
    """
    Full pipeline endpoint for processing a paper field report image.

    Data Flow:
        1. Validate file type and size
        2. Read image bytes from the upload
        3. Call report_service.process_and_save_report() which orchestrates:
              a. Document AI  → extract text from image
              b. Vertex AI    → analyze text, extract structured JSON
              c. Maps API     → geocode the location text
              d. Firestore    → save the complete ReportDocument
        4. Return ReportUploadResponse (report_id + analysis summary)
    """
    # --- Validate MIME type ---
    content_type = file.content_type or "application/octet-stream"
    if content_type not in _ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                f"Unsupported file type: '{content_type}'. "
                f"Allowed types: {', '.join(sorted(_ALLOWED_MIME_TYPES))}"
            ),
        )

    # --- Read and validate file size ---
    image_bytes = await file.read()
    if len(image_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(image_bytes) > _MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum allowed size is {_MAX_FILE_SIZE_BYTES // (1024*1024)} MB.",
        )

    # --- Extract the submitting user's Firebase UID from the validated token ---
    submitted_by_uid: str = current_user["uid"]
    logger.info(
        "reports.upload: Received %d bytes from UID=%s. MIME=%s.",
        len(image_bytes),
        submitted_by_uid,
        content_type,
    )

    # --- Run the full pipeline ---
    try:
        result = await report_service.process_and_save_report(
            image_bytes=image_bytes,
            mime_type=content_type,
            submitted_by_uid=submitted_by_uid,
            db=db,
        )
    except RuntimeError as e:
        logger.error("reports.upload: Pipeline error for UID=%s: %s", submitted_by_uid, e)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Pipeline error: {str(e)}",
        )
    except ValueError as e:
        logger.error("reports.upload: Validation error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )

    return result


# ==============================================================================
# GET /api/reports/{report_id}
# ==============================================================================

@router.get(
    "/{report_id}",
    summary="Get a single report by ID",
    description="Fetches a single field report document from Firestore by its document ID.",
)
async def get_report(
    report_id: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[firestore.Client, Depends(get_firestore_client)],
) -> dict:
    """Returns the full report document including OCR text, analysis, and location."""
    report = await report_service.get_report_by_id(report_id=report_id, db=db)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report '{report_id}' not found.",
        )
    return report


# ==============================================================================
# GET /api/reports
# ==============================================================================

@router.get(
    "",
    summary="List all reports",
    description="Returns a paginated list of field reports, optionally filtered by status.",
)
async def list_reports(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[firestore.Client, Depends(get_firestore_client)],
    status_filter: Optional[str] = Query(
        default=None,
        alias="status",
        description="Filter by report status. One of: 'open', 'assigned', 'resolved'.",
        examples=["open"],
    ),
    limit: int = Query(default=50, ge=1, le=200, description="Maximum number of results to return."),
) -> list[dict]:
    """Lists reports ordered by creation date (newest first)."""
    return await report_service.list_reports(db=db, status_filter=status_filter, limit=limit)
