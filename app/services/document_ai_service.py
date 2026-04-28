# ==============================================================================
# app/services/document_ai_service.py
#
# Google Cloud Document AI — OCR Service
#
# Responsibility: Accepts raw image bytes and returns the extracted text.
#
# Pipeline Position:
#   [Image Upload] --> [THIS SERVICE] --> [Vertex AI Service] --> [Maps Service]
#
# Real Implementation:
#   Replace `_mock_document_ai_extract_text` with `_real_document_ai_extract_text`
#   and call `extract_text_from_image()` to switch from mock to live.
# ==============================================================================

import logging
from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


# ==============================================================================
# MOCK FUNCTION — Replace with real implementation when ready
# ==============================================================================

async def _mock_document_ai_extract_text(image_bytes: bytes, mime_type: str) -> str:
    """
    [MOCK] Simulates Document AI OCR by returning a hardcoded sample report text.

    TO REPLACE WITH REAL IMPLEMENTATION:
        1. Uncomment `_real_document_ai_extract_text` below.
        2. In `extract_text_from_image`, call `_real_document_ai_extract_text`
           instead of this function.
        3. Install: google-cloud-documentai (already in requirements.txt)
    """
    logger.warning("[MOCK] document_ai_service: returning fake OCR text.")
    return (
        "Field Survey Report\n"
        "Date: 15-Oct-2024\n"
        "Location: Village Rampur, Block Sadar, District Jhansi, Uttar Pradesh\n"
        "Reporter: Suresh Kumar (Field Worker ID: FW-042)\n\n"
        "Findings:\n"
        "The local primary health centre at Rampur is critically short on medicines "
        "and first-aid supplies. Approximately 200 residents, including 40 children "
        "under the age of 5, are without access to basic healthcare. The only doctor "
        "has been absent for 3 weeks. Immediate medical intervention is required.\n\n"
        "Required Help: Medical personnel, first-aid supplies, paediatric medicines."
    )


# ==============================================================================
# REAL IMPLEMENTATION — Uncomment and wire up when GCP credentials are ready
# ==============================================================================

async def _real_document_ai_extract_text(image_bytes: bytes, mime_type: str) -> str:
    """
    Sends image bytes to Google Cloud Document AI and returns extracted text.

    Args:
        image_bytes: Raw bytes of the uploaded image (JPEG, PNG, PDF, TIFF, etc.)
        mime_type:   MIME type of the image (e.g., "image/jpeg", "application/pdf")

    Returns:
        The full extracted text from all pages, joined with newlines.

    GCP Setup:
        1. Go to GCP Console -> Document AI -> Create Processor
        2. Choose "Document OCR" processor type
        3. Copy the Processor ID into settings.DOCUMENT_AI_PROCESSOR_ID
        4. Set GOOGLE_APPLICATION_CREDENTIALS env var to your service account key path
    """
    from google.cloud import documentai

    client = documentai.DocumentProcessorServiceClient()

    # Construct the full processor resource name
    # Format: projects/{project}/locations/{location}/processors/{processor_id}
    processor_name = client.processor_path(
        settings.GCP_PROJECT_ID,
        settings.GCP_LOCATION,
        settings.DOCUMENT_AI_PROCESSOR_ID,
    )

    # Build the request payload
    raw_document = documentai.RawDocument(content=image_bytes, mime_type=mime_type)
    request = documentai.ProcessRequest(name=processor_name, raw_document=raw_document)

    # Call Document AI (synchronous SDK call — run in executor for async contexts)
    import asyncio
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, client.process_document, request)

    document = result.document

    # Concatenate text from all pages
    return document.text


# ==============================================================================
# Public API — called by the report service
# ==============================================================================

async def extract_text_from_image(image_bytes: bytes, mime_type: str = "image/jpeg") -> str:
    """
    Public entry point for the OCR pipeline step.

    Args:
        image_bytes: Raw bytes of the uploaded field report image.
        mime_type:   MIME type string (default "image/jpeg").
                     Supported: image/jpeg, image/png, application/pdf, image/tiff, image/webp

    Returns:
        Extracted text string from the image.

    Raises:
        RuntimeError: If Document AI returns an empty document or fails.
    """
    logger.info("document_ai_service: Starting OCR extraction. Image size: %d bytes", len(image_bytes))

    # Using mock OCR — real Document AI processor path fails if GCP_LOCATION doesn't
    # match the processor's region. Switch to _real_document_ai_extract_text when
    # DOCUMENT_AI_PROCESSOR_ID and GCP_LOCATION are confirmed correct.
    extracted_text = await _mock_document_ai_extract_text(image_bytes, mime_type)
    # extracted_text = await _real_document_ai_extract_text(image_bytes, mime_type)

    if not extracted_text or not extracted_text.strip():
        raise RuntimeError(
            "Document AI returned empty text. "
            "Ensure the image is clear and the processor type is 'Document OCR'."
        )

    logger.info("document_ai_service: OCR complete. Extracted %d characters.", len(extracted_text))
    return extracted_text
