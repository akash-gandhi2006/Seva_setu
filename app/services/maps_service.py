# ==============================================================================
# app/services/maps_service.py
#
# Google Maps Platform — Geocoding & Distance Matrix Service
#
# Responsibilities:
#   1. geocode_location()  → Converts a location string into lat/lng (GeoPoint).
#   2. filter_volunteers_by_distance() → Uses Distance Matrix API to find volunteers
#      within the configured radius (default 10 miles).
#
# Pipeline Positions:
#   GEOCODING:  [Vertex AI] --> [THIS SERVICE] --> [Firestore Save]
#   MATCHING:   [Report Location] --> [THIS SERVICE] --> [Filtered Volunteer List]
# ==============================================================================

import logging
import math
from typing import Optional

from app.core.config import get_settings
from app.models.report import GeoPoint
from app.models.volunteer import VolunteerDocument

logger = logging.getLogger(__name__)
settings = get_settings()

# Miles per meter (for haversine fallback)
_METERS_PER_MILE = 1609.344


# ==============================================================================
# MOCK FUNCTIONS — Replace with real implementation when ready
# ==============================================================================

async def _mock_geocode(location_text: str) -> Optional[GeoPoint]:
    """
    [MOCK] Returns a hardcoded GeoPoint for Jhansi, UP.

    TO REPLACE WITH REAL IMPLEMENTATION:
        1. Uncomment `_real_geocode` below.
        2. In `geocode_location`, call `_real_geocode` instead.
        3. Set GOOGLE_MAPS_API_KEY in your .env file.
        4. Enable "Geocoding API" in GCP Console -> APIs & Services.
    """
    logger.warning("[MOCK] maps_service: returning fake geocode for '%s'.", location_text)
    return GeoPoint(
        latitude=25.4484,
        longitude=78.5685,
        formatted_address="Rampur, Jhansi, Uttar Pradesh 284001, India",
    )


async def _mock_distance_matrix(
    origin_lat: float,
    origin_lng: float,
    volunteer_ids: list[str],
    volunteer_coords: list[tuple[float, float]],
) -> dict[str, float]:
    """
    [MOCK] Estimates distances using the Haversine formula instead of the real API.
    Returns a dict mapping volunteer_id → distance_in_miles.

    TO REPLACE WITH REAL IMPLEMENTATION:
        1. Uncomment `_real_distance_matrix` below.
        2. In `filter_volunteers_by_distance`, call `_real_distance_matrix` instead.
        3. Enable "Distance Matrix API" in GCP Console -> APIs & Services.

    Note: Haversine gives straight-line ("as the crow flies") distance.
          The real API returns road/travel distance, which is more accurate for matching.
    """
    logger.warning("[MOCK] maps_service: using Haversine formula instead of Distance Matrix API.")
    distances: dict[str, float] = {}
    for vol_id, (lat, lng) in zip(volunteer_ids, volunteer_coords):
        distances[vol_id] = _haversine_miles(origin_lat, origin_lng, lat, lng)
    return distances


# ==============================================================================
# REAL IMPLEMENTATIONS — Uncomment when ready
# ==============================================================================

async def _real_geocode(location_text: str) -> Optional[GeoPoint]:
    """
    Calls Google Maps Geocoding API to convert a location string to lat/lng.

    Args:
        location_text: A human-readable location string from the field report.
                       Example: "Village Rampur, Block Sadar, District Jhansi, UP"

    Returns:
        GeoPoint with latitude, longitude, and formatted_address.
        Returns None if the Geocoding API finds no results.

    GCP Setup:
        1. Enable "Geocoding API" in GCP Console.
        2. Add GOOGLE_MAPS_API_KEY to your .env file.
    """
    import asyncio
    import googlemaps

    gmaps = googlemaps.Client(key=settings.GOOGLE_MAPS_API_KEY)

    # googlemaps SDK is synchronous — run in executor to avoid blocking the event loop
    loop = asyncio.get_event_loop()
    results = await loop.run_in_executor(
        None,
        lambda: gmaps.geocode(location_text, region="IN", language="en")
    )

    if not results:
        logger.warning("maps_service: Geocoding returned no results for '%s'.", location_text)
        return None

    top_result = results[0]
    loc = top_result["geometry"]["location"]
    return GeoPoint(
        latitude=loc["lat"],
        longitude=loc["lng"],
        formatted_address=top_result.get("formatted_address", ""),
    )


async def _real_distance_matrix(
    origin_lat: float,
    origin_lng: float,
    volunteer_ids: list[str],
    volunteer_coords: list[tuple[float, float]],
) -> dict[str, float]:
    """
    Calls Google Maps Distance Matrix API to get driving distances in miles
    from the report location to each volunteer.

    The API supports up to 25 destinations per request.
    For larger volunteer sets, this function chunks requests automatically.

    Args:
        origin_lat, origin_lng:  Geocoded location of the field report.
        volunteer_ids:           List of volunteer Firestore document IDs.
        volunteer_coords:        Parallel list of (lat, lng) tuples for each volunteer.

    Returns:
        Dict mapping volunteer_id → distance in miles.

    GCP Setup:
        1. Enable "Distance Matrix API" in GCP Console.
        2. Same API key as Geocoding (GOOGLE_MAPS_API_KEY).
    """
    import asyncio
    import googlemaps

    CHUNK_SIZE = 25  # Distance Matrix API limit per request
    gmaps = googlemaps.Client(key=settings.GOOGLE_MAPS_API_KEY)
    loop = asyncio.get_event_loop()
    distances: dict[str, float] = {}
    origin = (origin_lat, origin_lng)

    for i in range(0, len(volunteer_ids), CHUNK_SIZE):
        chunk_ids = volunteer_ids[i : i + CHUNK_SIZE]
        chunk_coords = volunteer_coords[i : i + CHUNK_SIZE]
        destinations = [(lat, lng) for lat, lng in chunk_coords]

        result = await loop.run_in_executor(
            None,
            lambda: gmaps.distance_matrix(
                origins=[origin],
                destinations=destinations,
                mode="driving",
                units="imperial",   # Returns miles
                region="IN",
            )
        )

        rows = result.get("rows", [{}])
        elements = rows[0].get("elements", [])

        for vol_id, element in zip(chunk_ids, elements):
            if element.get("status") == "OK":
                # Distance value is in meters; convert to miles
                distance_meters = element["distance"]["value"]
                distances[vol_id] = distance_meters / _METERS_PER_MILE
            else:
                # API couldn't route — fall back to haversine
                coord = next(c for c in chunk_coords if chunk_ids.index(vol_id) == chunk_coords.index(c))
                distances[vol_id] = _haversine_miles(origin_lat, origin_lng, *coord)

    return distances


# ==============================================================================
# Helper — Haversine Formula
# ==============================================================================

def _haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculates the great-circle (straight-line) distance between two GPS points.

    Used as a fallback when the Distance Matrix API is unavailable, and
    also by the mock service to generate realistic distances during development.

    Returns: Distance in miles.
    """
    R = 3958.8  # Earth's radius in miles
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


# ==============================================================================
# Public APIs — called by report_service and matching_service
# ==============================================================================

async def geocode_location(location_text: str) -> Optional[GeoPoint]:
    """
    Converts a raw location string (from Gemini) into a geocoded GeoPoint.

    Args:
        location_text: Location string from AIAnalysisResult.location_text.

    Returns:
        GeoPoint on success, None if geocoding fails or returns no results.
    """
    if not location_text or not location_text.strip():
        logger.warning("maps_service: geocode_location received empty location_text. Skipping.")
        return None

    logger.info("maps_service: Geocoding location: '%s'", location_text)

    # Using mock geocoding — switch to _real_geocode when GOOGLE_MAPS_API_KEY
    # is confirmed in Secret Manager and Geocoding API is enabled.
    result = await _mock_geocode(location_text)
    # result = await _real_geocode(location_text)

    if result:
        logger.info("maps_service: Geocoded to (%.4f, %.4f).", result.latitude, result.longitude)
    return result


async def filter_volunteers_by_distance(
    report_location: GeoPoint,
    volunteers: list[VolunteerDocument],
    radius_miles: Optional[float] = None,
) -> list[tuple[VolunteerDocument, float]]:
    """
    Filters a list of volunteers to those within `radius_miles` of the report location.

    Args:
        report_location: The geocoded GeoPoint of the field report.
        volunteers:      Full list of available volunteers from Firestore.
        radius_miles:    Override the default radius (settings.MATCH_RADIUS_MILES).

    Returns:
        A sorted list of (VolunteerDocument, distance_miles) tuples,
        ordered nearest-first, for all volunteers within the radius.
    """
    if not volunteers:
        return []

    max_radius = radius_miles or settings.MATCH_RADIUS_MILES
    volunteer_ids = [v.uid for v in volunteers]
    volunteer_coords = [(v.latitude, v.longitude) for v in volunteers]

    logger.info(
        "maps_service: Calculating distances from (%.4f, %.4f) to %d volunteers.",
        report_location.latitude,
        report_location.longitude,
        len(volunteers),
    )

    # Using Haversine mock — switch to _real_distance_matrix when GOOGLE_MAPS_API_KEY
    # is confirmed and Distance Matrix API is enabled.
    distance_map: dict[str, float] = await _mock_distance_matrix(
        report_location.latitude,
        report_location.longitude,
        volunteer_ids,
        volunteer_coords,
    )
    # distance_map: dict[str, float] = await _real_distance_matrix(
    #     report_location.latitude,
    #     report_location.longitude,
    #     volunteer_ids,
    #     volunteer_coords,
    # )

    # Filter by radius and sort by distance (nearest first)
    nearby: list[tuple[VolunteerDocument, float]] = [
        (vol, dist)
        for vol in volunteers
        if (dist := distance_map.get(vol.uid, float("inf"))) <= max_radius
    ]
    nearby.sort(key=lambda x: x[1])

    logger.info(
        "maps_service: %d of %d volunteers are within %.1f miles.",
        len(nearby),
        len(volunteers),
        max_radius,
    )
    return nearby
