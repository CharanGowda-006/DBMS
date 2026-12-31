"""Gemini Developer API extraction for Smart Paper Import."""
from .ai_extractor import (
    EXTRACTION_INSTRUCTIONS,
    GEMINI_PARSER_VERSION,
    ExtractedPaper,
    ai_settings,
    normalize_paper,
)
from .pdf_parser import validate_pdf


def extract_paper_with_gemini(filename, content, *, client=None):
    """Read a PDF with Gemini and return the existing review-data format."""
    validate_pdf(filename, content)
    settings = ai_settings()
    owns_client = client is None
    if owns_client:
        if not settings["gemini_api_key"]:
            raise ValueError("Set GEMINI_API_KEY in the project .env file to use Gemini extraction.")
        from google import genai
        client = genai.Client(api_key=settings["gemini_api_key"], vertexai=False)

    try:
        from google.genai import types

        response = client.models.generate_content(
            model=settings["gemini_model"],
            contents=[
                types.Part.from_bytes(data=content, mime_type="application/pdf"),
                "Extract the paper metadata and references.",
            ],
            config=types.GenerateContentConfig(
                system_instruction=EXTRACTION_INSTRUCTIONS,
                response_mime_type="application/json",
                response_schema=ExtractedPaper,
                max_output_tokens=32768,
            ),
        )
        parsed = response.parsed
        if parsed is None:
            raise ValueError("Incomplete Gemini response")
        parsed = ExtractedPaper.model_validate(parsed)
    except Exception as exc:
        status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if status in (401, 403):
            message = "Gemini access was denied. Check GEMINI_API_KEY and project eligibility."
        elif status == 429:
            message = "Gemini quota or rate limit reached. Try again later or use the local parser."
        else:
            message = "Gemini extraction failed or was incomplete. Check the model and connection, or use the local parser."
        raise ValueError(message) from None
    finally:
        if owns_client:
            client.close()
    return normalize_paper(parsed, "gemini", GEMINI_PARSER_VERSION)
