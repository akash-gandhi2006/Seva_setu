# ==============================================================================
# app/services/matching_service.py
#
# Volunteer Matching Service
#
# Algorithm:
#   1. Fetch the target report from Firestore (needs geocoded location + required_skills).
#   2. Fetch all available volunteers from Firestore.
#   3. Use Google Maps Distance Matrix API to filter volunteers within radius_miles.
#   4. From proximity-filtered volunteers, keep those whose skills overlap
#      with the report's required_skills (case-insensitive intersection).
#   5. Return ranked results (nearest first).
#
# Matching is intentionally "inclusive" on skills — a volunteer matches if they
# have AT LEAST ONE of the required skills, not necessarily all of them.
# ==============================================================================

import logging
from typing import Optional

from google.cloud import firestore

from app.core.config import get_settings
from app.models.report import GeoPoint
from app.models.volunteer import VolunteerDocument, VolunteerPublicProfile
from app.services import maps_service, volunteer_service

logger = logging.getLogger(__name__)
settings = get_settings()


async def find_matching_volunteers(
    report_id: str,
    db: firestore.Client,
    radius_miles: Optional[float] = None,
) -> list[VolunteerPublicProfile]:
    """
    Main matching function: finds volunteers for a given report.

    Args:
        report_id:    Firestore document ID of the report to match against.
        db:           Injected Firestore client.
        radius_miles: Distance radius override (default: settings.MATCH_RADIUS_MILES = 10 miles).

    Returns:
        Sorted list of VolunteerPublicProfile objects (nearest first).
        Returns an empty list if the report has no geocoded location.

    Raises:
        ValueError: If the report_id does not exist in Firestore.
    """
    max_radius = radius_miles or settings.MATCH_RADIUS_MILES

    # ------------------------------------------------------------------
    # STEP 1: Load the report
    # ------------------------------------------------------------------
    report_snapshot = db.collection("reports").document(report_id).get()
    if not report_snapshot.exists:
        raise ValueError(f"Report '{report_id}' not found in Firestore.")

    report_data: dict = report_snapshot.to_dict()

    # Extract geocoded location (may be None if geocoding failed at upload time)
    location_data: dict | None = report_data.get("location")
    if not location_data:
        logger.warning(
            "matching_service: Report '%s' has no geocoded location. Cannot match by proximity.",
            report_id,
        )
        return []

    report_location = GeoPoint(**location_data)

    # Extract required skills from Gemini's analysis
    required_skills_raw: list[str] = report_data.get("analysis", {}).get("required_skills", [])
    required_skills_normalized: set[str] = {s.strip().lower() for s in required_skills_raw}

    logger.info(
        "matching_service: Matching for report '%s'. Location=(%.4f, %.4f). "
        "Required skills=%s. Radius=%.1f miles.",
        report_id,
        report_location.latitude,
        report_location.longitude,
        required_skills_raw,
        max_radius,
    )

    # ------------------------------------------------------------------
    # STEP 2: Load all available volunteers
    # ------------------------------------------------------------------
    all_volunteers: list[VolunteerDocument] = await volunteer_service.get_all_available_volunteers(db)

    if not all_volunteers:
        logger.info("matching_service: No available volunteers in Firestore.")
        return []

    # ------------------------------------------------------------------
    # STEP 3: Filter by distance using Maps Distance Matrix API
    # ------------------------------------------------------------------
    nearby_volunteers: list[tuple[VolunteerDocument, float]] = (
        await maps_service.filter_volunteers_by_distance(
            report_location=report_location,
            volunteers=all_volunteers,
            radius_miles=max_radius,
        )
    )

    logger.info(
        "matching_service: %d volunteers within %.1f miles.",
        len(nearby_volunteers),
        max_radius,
    )

    # ------------------------------------------------------------------
    # STEP 4: Filter by skill match (at least one overlapping skill)
    # ------------------------------------------------------------------
    if required_skills_normalized:
        skill_matched: list[tuple[VolunteerDocument, float]] = [
            (vol, dist)
            for vol, dist in nearby_volunteers
            if _has_skill_overlap(vol.skills, required_skills_normalized)
        ]
    else:
        # If Gemini found no required skills, return all nearby volunteers
        logger.info("matching_service: No required skills specified — returning all nearby volunteers.")
        skill_matched = nearby_volunteers

    logger.info(
        "matching_service: %d volunteers match both location and skills.",
        len(skill_matched),
    )

    # ------------------------------------------------------------------
    # STEP 5: Build public profiles (nearest first, already sorted)
    # ------------------------------------------------------------------
    return [
        VolunteerPublicProfile(
            volunteer_id=vol.uid,
            name=vol.name,
            skills=vol.skills,
            location_label=vol.location_label,
            is_available=vol.is_available,
            distance_miles=round(dist, 2),
        )
        for vol, dist in skill_matched
    ]


def _has_skill_overlap(
    volunteer_skills: list[str],
    required_skills_normalized: set[str],
) -> bool:
    """
    Returns True if the volunteer has at least one skill in the required set.
    Comparison is case-insensitive.

    Args:
        volunteer_skills:         List of skill strings from the VolunteerDocument.
        required_skills_normalized: Lowercased set of required skills from the report.
    """
    volunteer_skills_normalized = {s.strip().lower() for s in volunteer_skills}
    return bool(volunteer_skills_normalized & required_skills_normalized)
