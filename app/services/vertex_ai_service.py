# ==============================================================================
# app/services/vertex_ai_service.py
#
# Vertex AI (Gemini Pro) — AI Analysis Service
#
# Responsibility: Takes raw OCR text and returns a structured AIAnalysisResult
# by prompting Gemini Pro to extract category, urgency, location, summary,
# and required skills.
#
# Pipeline Position:
#   [Document AI] --> [THIS SERVICE] --> [Maps Service] --> [Firestore]
# ==============================================================================

import json
import logging
import re

from app.core.config import get_settings
from app.models.report import AIAnalysisResult

logger = logging.getLogger(__name__)
settings = get_settings()


# ==============================================================================
# System Prompt — the instruction sent to Gemini Pro
# ==============================================================================

_ANALYSIS_SYSTEM_PROMPT = """
You are an expert field report analyst for an NGO operating in rural India.
You will receive raw text extracted from a handwritten paper field survey report.

Your task is to analyze the text and return a SINGLE valid JSON object with EXACTLY these keys:
{
  "category":        "<string> — the primary type of community need. Examples: Food Security, Medical Aid, Shelter, Education, Water & Sanitation, Livelihood Support, Disaster Relief, Child Welfare",
  "urgency":         <integer 1-5> — 1=Low, 2=Moderate, 3=Elevated, 4=High, 5=Critical/Life-threatening,
  "location_text":   "<string> — the most specific location mentioned in the report (village, block, district)",
  "summary":         "<string> — a concise 2-3 sentence summary of the community need and current situation",
  "required_skills": ["<skill1>", "<skill2>", ...] — list of volunteer skills needed to address this need
}

Rules:
- Return ONLY the JSON object. No markdown, no explanation, no code fences.
- If a field cannot be determined, use an empty string "" or empty list [].
- The urgency score MUST be an integer between 1 and 5.
- required_skills should be practical skills like: First Aid, Nursing, Teaching, Civil Engineering, Carpentry, Farming, Legal Aid, Counselling, Disaster Management.
"""


# ==============================================================================
# MOCK FUNCTION — Replace with real implementation when ready
# ==============================================================================

async def _mock_gemini_analyze_text(ocr_text: str) -> dict:
    """
    [MOCK] Simulates Gemini Pro analysis by returning a hardcoded JSON response.

    TO REPLACE WITH REAL IMPLEMENTATION:
        1. Uncomment `_real_gemini_analyze_text` below.
        2. In `analyze_ocr_text`, call `_real_gemini_analyze_text` instead.
        3. Set GCP_PROJECT_ID and VERTEX_AI_MODEL in your .env file.
    """
    logger.warning("[MOCK] vertex_ai_service: returning fake AI analysis result.")
    return {
        "category": "Medical Aid",
        "urgency": 4,
        "location_text": "Village Rampur, Block Sadar, District Jhansi, Uttar Pradesh",
        "summary": (
            "The primary health centre in Rampur village is critically short on medicines "
            "and first-aid supplies. Approximately 200 residents including 40 young children "
            "have been without basic healthcare for three weeks."
        ),
        "required_skills": ["First Aid", "Nursing", "Paediatrics"],
    }


# ==============================================================================
# REAL IMPLEMENTATION — Uncomment and wire up when GCP credentials are ready
# ==============================================================================

async def _real_gemini_analyze_text(ocr_text: str) -> dict:
    """
    Calls Gemini Pro on Vertex AI to analyze OCR text and return structured JSON.

    Args:
        ocr_text: The raw text string extracted by Document AI.

    Returns:
        A dict that matches the AIAnalysisResult schema.

    GCP Setup:
        1. Enable "Vertex AI API" in GCP Console.
        2. Set GCP_PROJECT_ID and GCP_LOCATION in your .env file.
        3. Set VERTEX_AI_MODEL (default: "gemini-1.5-pro-002").
        4. Ensure your service account has the "Vertex AI User" IAM role.
    """
    import vertexai
    from vertexai.generative_models import GenerativeModel, GenerationConfig

    # Initialize Vertex AI SDK (idempotent — safe to call multiple times)
    vertexai.init(project=settings.GCP_PROJECT_ID, location=settings.GCP_LOCATION)

    model = GenerativeModel(
        model_name=settings.VERTEX_AI_MODEL,
        system_instruction=_ANALYSIS_SYSTEM_PROMPT,
    )

    generation_config = GenerationConfig(
        temperature=0.1,        # Low temperature for deterministic, structured output
        max_output_tokens=1024,
        response_mime_type="application/json",  # Force JSON output (Gemini 1.5+)
    )

    user_prompt = f"Analyze this field report and return the JSON object:\n\n{ocr_text}"

    response = await model.generate_content_async(
        user_prompt,
        generation_config=generation_config,
    )

    raw_json_string = response.text.strip()

    # Safety: strip any accidental markdown code fences
    raw_json_string = re.sub(r"^```(?:json)?\s*", "", raw_json_string)
    raw_json_string = re.sub(r"\s*```$", "", raw_json_string)

    return json.loads(raw_json_string)


# ==============================================================================
# Public API — called by the report service
# ==============================================================================

async def analyze_ocr_text(ocr_text: str) -> AIAnalysisResult:
    """
    Public entry point for the AI analysis pipeline step.

    Args:
        ocr_text: Raw text extracted by Document AI from the field report image.

    Returns:
        A validated AIAnalysisResult Pydantic model.

    Raises:
        ValueError:  If Gemini's response cannot be parsed into AIAnalysisResult.
        RuntimeError: If the Vertex AI API call fails.
    """
    logger.info("vertex_ai_service: Starting AI analysis of OCR text (%d chars).", len(ocr_text))

    # Using mock Gemini analysis — switch to _real_gemini_analyze_text when
    # Vertex AI API is enabled and GCP_PROJECT_ID is correctly set in Cloud Run.
    raw_result: dict = await _mock_gemini_analyze_text(ocr_text)
    # raw_result: dict = await _real_gemini_analyze_text(ocr_text)

    try:
        analysis = AIAnalysisResult(**raw_result)
    except Exception as e:
        logger.error("vertex_ai_service: Failed to parse Gemini response into AIAnalysisResult: %s", raw_result)
        raise ValueError(f"Gemini returned an unexpected structure: {e}") from e

    logger.info(
        "vertex_ai_service: Analysis complete. Category=%s, Urgency=%d",
        analysis.category,
        analysis.urgency,
    )
    return analysis
