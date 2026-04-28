# ==============================================================================
# app/core/database.py
#
# Google Cloud Firestore client initialization.
# Provides a single shared Firestore client to all services via dependency injection.
# ==============================================================================

from functools import lru_cache
from google.cloud import firestore

from app.core.config import get_settings

settings = get_settings()


@lru_cache
def get_firestore_client() -> firestore.Client:
    """
    Returns a cached Firestore client singleton.

    Authentication:
        - Locally: Uses GOOGLE_APPLICATION_CREDENTIALS env var pointing to a
          service account JSON key file.
        - On GCP (Cloud Run/GKE): Uses the attached service account automatically
          via Application Default Credentials (ADC). No key file needed.

    Collections used by this application:
        - "reports"    → Field reports submitted by NGO workers
        - "volunteers" → Registered volunteers with skills and location
    """
    return firestore.Client(project=settings.GCP_PROJECT_ID)


# --------------------------------------------------------------------------
# Firestore Collection Name Constants
# Centralizing collection names prevents typos across services.
# --------------------------------------------------------------------------
class Collections:
    REPORTS = "reports"
    VOLUNTEERS = "volunteers"
