# ==============================================================================
# app/core/config.py
#
# Central configuration management using Pydantic BaseSettings.
# All secrets/config are loaded from environment variables or a .env file.
# In production (Cloud Run / GKE), set these as environment variables directly.
# ==============================================================================

from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
import os


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    Use a .env file for local development (see .env.example).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application ---
    APP_NAME: str = "SevaSetu NGO Platform"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # --- Google Cloud Project ---
    GCP_PROJECT_ID: str = ""
    GCP_LOCATION: str = "us-central1"  # Region for Vertex AI, Document AI, etc.

    # --- Firebase ---
    # Path to the Firebase Admin SDK service account key JSON file.
    # In production, use Workload Identity Federation instead.
    FIREBASE_CREDENTIALS_PATH: str = "firebase-credentials.json"

    # --- Google Cloud Document AI ---
    # Find these in: GCP Console -> Document AI -> Your Processor -> Processor Details
    DOCUMENT_AI_PROCESSOR_ID: str = ""
    DOCUMENT_AI_PROCESSOR_VERSION: str = "rc"  # or a specific version like "pretrained-ocr-v1.0-2020-09-23"

    # --- Vertex AI / Gemini ---
    VERTEX_AI_MODEL: str = "gemini-1.5-pro-002"  # Production Gemini model

    # --- Google Maps ---
    # Create a key in GCP Console -> APIs & Services -> Credentials
    # Enable: Geocoding API, Distance Matrix API
    GOOGLE_MAPS_API_KEY: str = ""

    # --- Matching Algorithm ---
    MATCH_RADIUS_MILES: float = 10.0  # Max distance for volunteer matching


@lru_cache
def get_settings() -> Settings:
    """
    Returns a cached Settings singleton.
    In production (DEBUG=False), it attempts to fetch missing secrets from Google Secret Manager.
    """
    settings = Settings()

    # If not in debug mode, try to fetch production secrets from Google Secret Manager
    if not settings.DEBUG:
        try:
            from app.core.secrets import get_secret
            
            # Map of Setting Attribute -> Secret Manager Secret ID
            secrets_map = {
                "GOOGLE_MAPS_API_KEY": "GOOGLE_MAPS_API_KEY",
                "DOCUMENT_AI_PROCESSOR_ID": "DOCUMENT_AI_PROCESSOR_ID",
                # You can add FIREBASE_CREDENTIALS if you store the JSON string there
            }

            for attr, secret_id in secrets_map.items():
                # Only fetch from GSM if the current value is a placeholder or empty
                current_val = getattr(settings, attr)
                placeholders = ["", "None", "your-google-maps-api-key", "your-document-ai-processor-id"]
                
                if current_val in placeholders:
                    secret_val = get_secret(secret_id, project_id=settings.GCP_PROJECT_ID)
                    if secret_val:
                        setattr(settings, attr, secret_val)
        except ImportError:
            # This might happen during build/CI if dependencies aren't installed
            pass

    return settings
