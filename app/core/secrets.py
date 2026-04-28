import os
from google.cloud import secretmanager
from google.api_core import exceptions
import logging

logger = logging.getLogger(__name__)

def get_secret(secret_id: str, project_id: str = None, version_id: str = "latest") -> str:
    """
    Fetch a secret from Google Secret Manager.
    
    Args:
        secret_id: The ID of the secret to fetch.
        project_id: The GCP project ID. If None, it attempts to get it from environment.
        version_id: The version of the secret to fetch. Defaults to "latest".
        
    Returns:
        The secret value as a string, or None if not found/error.
    """
    project_id = project_id or os.getenv("GCP_PROJECT_ID")
    if not project_id:
        logger.warning("GCP_PROJECT_ID not set. Cannot fetch secret from Secret Manager.")
        return None

    try:
        client = secretmanager.SecretManagerServiceClient()
        name = f"projects/{project_id}/secrets/{secret_id}/versions/{version_id}"
        response = client.access_secret_version(request={"name": name})
        return response.payload.data.decode("UTF-8")
    except exceptions.NotFound:
        logger.error(f"Secret {secret_id} not found in project {project_id}.")
        return None
    except Exception as e:
        logger.error(f"Error fetching secret {secret_id}: {str(e)}")
        return None
