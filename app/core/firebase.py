# ==============================================================================
# app/core/firebase.py
#
# Firebase Admin SDK initialization.
# Handles token verification for protecting API endpoints.
#
# Credential loading strategy:
#   1. LOCAL DEV  → reads the JSON key file at FIREBASE_CREDENTIALS_PATH
#   2. CLOUD RUN  → reads FIREBASE_CREDENTIALS_JSON env var (JSON string
#                   stored in Google Secret Manager, injected at runtime)
# ==============================================================================

import json
import os

import firebase_admin
from firebase_admin import credentials, auth as firebase_auth
from fastapi import HTTPException, Security, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.core.config import get_settings

settings = get_settings()


# --------------------------------------------------------------------------
# Initialize Firebase App (runs once at module import)
# --------------------------------------------------------------------------

def _build_firebase_credential() -> credentials.Base:
    """
    Returns a Firebase credential object, preferring:
      1. FIREBASE_CREDENTIALS_JSON env var  (Cloud Run / production)
      2. FIREBASE_CREDENTIALS_PATH file     (local development)
    """
    json_str = os.environ.get("FIREBASE_CREDENTIALS_JSON", "").strip()
    if json_str:
        # Cloud Run: credential JSON is stored as a Secret Manager secret
        # and injected as an env var at runtime.
        service_account_info = json.loads(json_str)
        return credentials.Certificate(service_account_info)

    # Local development: load from the file on disk.
    return credentials.Certificate(settings.FIREBASE_CREDENTIALS_PATH)


_cred = _build_firebase_credential()
firebase_admin.initialize_app(_cred)

# HTTP Bearer scheme — expects "Authorization: Bearer <firebase_id_token>"
_bearer_scheme = HTTPBearer()


async def get_current_user(
    token: HTTPAuthorizationCredentials = Security(_bearer_scheme),
) -> dict:
    """
    FastAPI dependency that validates a Firebase ID token from the Authorization header.

    Usage:
        @router.get("/protected")
        async def protected_route(user: dict = Depends(get_current_user)):
            return {"uid": user["uid"]}

    Returns:
        The decoded Firebase token payload (contains uid, email, custom claims, etc.)

    Raises:
        HTTPException 401 if the token is missing, expired, or invalid.
    """
    try:
        decoded_token = firebase_auth.verify_id_token(token.credentials)
        return decoded_token
    except firebase_auth.ExpiredIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase token has expired. Please re-authenticate.",
        )
    except firebase_auth.InvalidIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Firebase token.",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate credentials: {str(e)}",
        )
