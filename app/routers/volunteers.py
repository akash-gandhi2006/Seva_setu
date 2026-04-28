# ==============================================================================
# app/routers/volunteers.py
#
# Volunteers Router — /api/volunteers
#
# Endpoints:
#   POST  /api/volunteers/register          → Register or update a volunteer profile
#   GET   /api/volunteers/me                → Get the current user's own profile
#   GET   /api/volunteers/{volunteer_id}    → Get any volunteer's public profile
#   PATCH /api/volunteers/me/availability   → Toggle availability on/off
# ==============================================================================

import logging
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, status
from google.cloud import firestore

from app.core.database import get_firestore_client
from app.core.firebase import get_current_user
from app.models.volunteer import VolunteerRegisterRequest, VolunteerRegisterResponse
from app.services import volunteer_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/volunteers",
    tags=["Volunteers"],
)


# ==============================================================================
# POST /api/volunteers/register
# ==============================================================================

@router.post(
    "/register",
    response_model=VolunteerRegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register or update a volunteer profile",
    description=(
        "Creates a new volunteer profile or updates an existing one. "
        "The volunteer's Firebase UID is used as the Firestore document ID. "
        "Re-submitting this endpoint acts as a full profile update (upsert)."
    ),
)
async def register_volunteer(
    request: VolunteerRegisterRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[firestore.Client, Depends(get_firestore_client)],
) -> VolunteerRegisterResponse:
    """
    Registers the authenticated user as a volunteer.
    The UID comes from the validated Firebase token — clients cannot spoof it.
    """
    uid: str = current_user["uid"]
    logger.info("volunteers.register: Registration request from UID=%s.", uid)

    return await volunteer_service.register_volunteer(
        request=request,
        uid=uid,
        db=db,
    )


# ==============================================================================
# GET /api/volunteers/me
# ==============================================================================

@router.get(
    "/me",
    summary="Get current volunteer's own profile",
    description="Returns the full profile of the currently authenticated volunteer.",
)
async def get_my_profile(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[firestore.Client, Depends(get_firestore_client)],
) -> dict:
    """Returns the authenticated user's own volunteer document from Firestore."""
    uid: str = current_user["uid"]
    profile = await volunteer_service.get_volunteer_by_id(uid=uid, db=db)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Volunteer profile not found. Please register first via POST /api/volunteers/register.",
        )
    return profile


# ==============================================================================
# GET /api/volunteers/{volunteer_id}
# ==============================================================================

@router.get(
    "/{volunteer_id}",
    summary="Get a volunteer's public profile",
    description="Returns the public profile of any registered volunteer by their Firebase UID.",
)
async def get_volunteer_profile(
    volunteer_id: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[firestore.Client, Depends(get_firestore_client)],
) -> dict:
    """Fetches a volunteer's profile by their Firebase UID (Firestore document ID)."""
    profile = await volunteer_service.get_volunteer_by_id(uid=volunteer_id, db=db)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Volunteer '{volunteer_id}' not found.",
        )
    return profile


# ==============================================================================
# PATCH /api/volunteers/me/availability
# ==============================================================================

@router.patch(
    "/me/availability",
    summary="Update volunteer availability",
    description=(
        "Toggles the is_available flag for the authenticated volunteer. "
        "Unavailable volunteers are excluded from the matching algorithm."
    ),
)
async def update_availability(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[firestore.Client, Depends(get_firestore_client)],
    is_available: bool = Body(..., embed=True, description="Set to true to mark as available, false to go offline."),
) -> dict:
    """Updates the availability status for the currently authenticated volunteer."""
    uid: str = current_user["uid"]
    success = await volunteer_service.set_volunteer_availability(
        uid=uid,
        is_available=is_available,
        db=db,
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Volunteer profile not found. Please register first.",
        )
    return {
        "volunteer_id": uid,
        "is_available": is_available,
        "message": f"Availability set to {'available' if is_available else 'unavailable'}.",
    }
