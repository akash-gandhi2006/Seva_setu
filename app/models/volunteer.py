# ==============================================================================
# app/models/volunteer.py
#
# Pydantic data models for Volunteers.
# ==============================================================================

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field, EmailStr


# --------------------------------------------------------------------------
# API Request Model — what the client sends to register a volunteer
# --------------------------------------------------------------------------

class VolunteerRegisterRequest(BaseModel):
    """
    Payload sent by the client to POST /api/volunteers/register.
    The Firebase UID is extracted from the auth token, NOT from this body.
    """
    name: str = Field(..., min_length=2, max_length=100, examples=["Priya Sharma"])
    email: EmailStr = Field(..., examples=["priya@example.com"])
    phone: Optional[str] = Field(None, examples=["+91-9876543210"])

    # Skills are free-form strings that must match the required_skills in reports.
    # Examples: "First Aid", "Nursing", "Civil Engineering", "Teaching", "Carpentry"
    skills: list[str] = Field(
        ...,
        min_length=1,
        description="List of skills the volunteer has. Must have at least one.",
        examples=[["First Aid", "Nursing", "Hindi"]],
    )

    # Volunteer's current/home location as GPS coordinates.
    # Collected from the mobile app's device GPS or entered manually.
    latitude: float = Field(..., ge=-90, le=90, examples=[25.4358])
    longitude: float = Field(..., ge=-180, le=180, examples=[78.5712])

    # Human-readable location label (optional — for display purposes)
    location_label: Optional[str] = Field(None, examples=["Jhansi, Uttar Pradesh"])

    is_available: bool = Field(
        default=True,
        description="Whether the volunteer is currently available for assignments.",
    )


# --------------------------------------------------------------------------
# Firestore Document Model — the complete record saved to Firestore
# --------------------------------------------------------------------------

class VolunteerDocument(BaseModel):
    """
    Full schema of a volunteer document stored in Firestore under 'volunteers'.
    The Firestore document ID equals the volunteer's Firebase UID for easy lookup.
    """
    uid: str = Field(..., description="Firebase UID — used as the Firestore document ID.")
    name: str
    email: str
    phone: Optional[str] = None
    skills: list[str]
    latitude: float
    longitude: float
    location_label: Optional[str] = None
    is_available: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# --------------------------------------------------------------------------
# API Response Models
# --------------------------------------------------------------------------

class VolunteerRegisterResponse(BaseModel):
    """Response returned after successful volunteer registration."""
    volunteer_id: str = Field(..., description="The Firebase UID, which is also the Firestore document ID.")
    message: str = "Volunteer registered successfully."


class VolunteerPublicProfile(BaseModel):
    """
    Public-facing volunteer profile returned in listings and match results.
    Does NOT expose exact GPS coordinates for privacy.
    """
    volunteer_id: str
    name: str
    skills: list[str]
    location_label: Optional[str]
    is_available: bool
    distance_miles: Optional[float] = Field(
        None,
        description="Distance from the report location, populated only in match results.",
    )
