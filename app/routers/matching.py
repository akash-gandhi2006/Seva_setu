# ==============================================================================
# app/routers/matching.py
#
# Matching Router — /api/match
#
# Endpoints:
#   GET /api/match/{report_id}   → Find matching volunteers for a report
# ==============================================================================

import logging
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from google.cloud import firestore

from app.core.database import get_firestore_client
from app.core.firebase import get_current_user
from app.models.volunteer import VolunteerPublicProfile
from app.services import matching_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/match",
    tags=["Volunteer Matching"],
)


# ==============================================================================
# GET /api/match/{report_id}
# ==============================================================================

@router.get(
    "/{report_id}",
    response_model=list[VolunteerPublicProfile],
    summary="Find matching volunteers for a report",
    description=(
        "Runs the full matching algorithm for a given field report:\n\n"
        "1. **Proximity Filter**: Queries available volunteers in Firestore and uses the "
        "Google Maps Distance Matrix API to identify those within the configured radius "
        "(default: 10 miles).\n\n"
        "2. **Skill Filter**: From the proximity-filtered pool, keeps volunteers who "
        "have at least one skill matching the report's `required_skills` list.\n\n"
        "Results are returned sorted by distance (nearest first)."
    ),
)
async def match_volunteers_for_report(
    report_id: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[firestore.Client, Depends(get_firestore_client)],
    radius_miles: Optional[float] = Query(
        default=None,
        ge=0.1,
        le=100.0,
        description=(
            "Override the default matching radius in miles. "
            "Default is set by MATCH_RADIUS_MILES in config (10 miles). "
            "Useful for rural reports where volunteers may be further away."
        ),
        examples=[10.0],
    ),
) -> list[VolunteerPublicProfile]:
    """
    Matches available volunteers to a specific field report.

    The caller must provide a valid Firebase ID token. Results are ordered
    nearest-first so the NGO coordinator can contact the closest volunteer first.

    Args:
        report_id:    Firestore document ID of the target field report.
        radius_miles: Optional override for the matching radius.

    Returns:
        Sorted list of VolunteerPublicProfile objects with distance_miles populated.
        Returns an empty list [] if no matches are found (not a 404).
    """
    logger.info(
        "matching.match: Match request for report_id='%s', radius_override=%s miles.",
        report_id,
        radius_miles,
    )

    try:
        matched_volunteers = await matching_service.find_matching_volunteers(
            report_id=report_id,
            db=db,
            radius_miles=radius_miles,
        )
    except ValueError as e:
        # Raised when report_id doesn't exist in Firestore
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )

    logger.info(
        "matching.match: Found %d matching volunteers for report '%s'.",
        len(matched_volunteers),
        report_id,
    )
    return matched_volunteers
