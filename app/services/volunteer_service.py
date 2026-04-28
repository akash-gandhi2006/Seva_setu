# ==============================================================================
# app/services/volunteer_service.py
#
# Volunteer Service — CRUD operations for volunteer profiles in Firestore.
#
# The Firestore document ID for each volunteer equals their Firebase UID.
# This makes lookups by UID O(1) without needing a secondary index.
# ==============================================================================

import logging
from datetime import datetime, timezone

from google.cloud import firestore

from app.core.database import Collections
from app.models.volunteer import (
    VolunteerDocument,
    VolunteerRegisterRequest,
    VolunteerRegisterResponse,
)

logger = logging.getLogger(__name__)


async def register_volunteer(
    request: VolunteerRegisterRequest,
    uid: str,
    db: firestore.Client,
) -> VolunteerRegisterResponse:
    """
    Creates or overwrites a volunteer profile in Firestore.

    Using set() with merge=False means re-registering replaces the entire document,
    acting as an upsert. This handles the case where a volunteer updates their profile.

    Args:
        request: Validated volunteer registration data from the API body.
        uid:     Firebase UID extracted from the auth token (NOT from request body).
        db:      Injected Firestore client.

    Returns:
        VolunteerRegisterResponse with the volunteer's Firestore document ID.
    """
    now = datetime.now(timezone.utc)

    volunteer_doc = VolunteerDocument(
        uid=uid,
        name=request.name,
        email=request.email,
        phone=request.phone,
        skills=[skill.strip().title() for skill in request.skills],  # Normalize skill casing
        latitude=request.latitude,
        longitude=request.longitude,
        location_label=request.location_label,
        is_available=request.is_available,
        created_at=now,
        updated_at=now,
    )

    doc_data = volunteer_doc.model_dump(mode="json")

    # Use the Firebase UID as the Firestore document ID for fast lookups
    doc_ref = db.collection(Collections.VOLUNTEERS).document(uid)

    # Check if already registered — preserve original created_at if so
    existing = doc_ref.get()
    if existing.exists:
        existing_data = existing.to_dict()
        doc_data["created_at"] = existing_data.get("created_at", now.isoformat())
        logger.info("volunteer_service: Updating existing volunteer UID=%s.", uid)
    else:
        logger.info("volunteer_service: Registering new volunteer UID=%s.", uid)

    doc_ref.set(doc_data)

    return VolunteerRegisterResponse(
        volunteer_id=uid,
        message="Volunteer registered successfully.",
    )


async def get_volunteer_by_id(uid: str, db: firestore.Client) -> dict | None:
    """
    Fetches a single volunteer document by Firebase UID.

    Returns:
        The volunteer data dict (with volunteer_id key), or None if not found.
    """
    doc_ref = db.collection(Collections.VOLUNTEERS).document(uid)
    snapshot = doc_ref.get()

    if not snapshot.exists:
        return None

    data = snapshot.to_dict()
    data["volunteer_id"] = snapshot.id
    return data


async def get_all_available_volunteers(db: firestore.Client) -> list[VolunteerDocument]:
    """
    Fetches all volunteers who have is_available=True from Firestore.

    Used by the matching service as the candidate pool for a given report.

    Note:
        For large platforms (>1000 volunteers), consider adding geographic
        pre-filtering using Geohash or GeoFirestore before calling this function.

    Returns:
        List of VolunteerDocument Pydantic models.
    """
    query = (
        db.collection(Collections.VOLUNTEERS)
        .where(filter=firestore.FieldFilter("is_available", "==", True))
    )
    docs = query.stream()

    volunteers: list[VolunteerDocument] = []
    for doc in docs:
        try:
            data = doc.to_dict()
            data["uid"] = doc.id  # Ensure UID is present
            volunteers.append(VolunteerDocument(**data))
        except Exception as e:
            logger.warning("volunteer_service: Skipping malformed volunteer doc %s: %s", doc.id, e)

    logger.info("volunteer_service: Fetched %d available volunteers.", len(volunteers))
    return volunteers


async def set_volunteer_availability(uid: str, is_available: bool, db: firestore.Client) -> bool:
    """
    Updates the is_available flag for a volunteer.

    Args:
        uid:          Firebase UID of the volunteer.
        is_available: New availability status.
        db:           Injected Firestore client.

    Returns:
        True if the document existed and was updated, False otherwise.
    """
    doc_ref = db.collection(Collections.VOLUNTEERS).document(uid)
    snapshot = doc_ref.get()

    if not snapshot.exists:
        return False

    doc_ref.update({
        "is_available": is_available,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    })
    logger.info("volunteer_service: Set UID=%s is_available=%s.", uid, is_available)
    return True
