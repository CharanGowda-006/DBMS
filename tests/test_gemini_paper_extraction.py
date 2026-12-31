import base64
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import httpx
from google import genai
from google.genai import types

from app.paper_ingestion import ai_extractor as ai
from app.paper_ingestion.gemini_extractor import extract_paper_with_gemini
from tests.test_ai_paper_extraction import sample_metadata, sample_pdf


class GeminiPaperExtractionTests(unittest.TestCase):
    def test_sdk_sends_pdf_and_parses_structured_response(self):
        content = sample_pdf()
        requests = []

        def respond(request):
            requests.append(json.loads(request.content))
            return httpx.Response(200, json={
                "candidates": [{"content": {"role": "model", "parts": [
                    {"text": json.dumps(sample_metadata())}
                ]}, "finishReason": "STOP", "index": 0}],
                "modelVersion": "gemini-3.5-flash-lite",
            })

        with genai.Client(
            api_key="test-key", vertexai=False,
            http_options=types.HttpOptions(client_args={"transport": httpx.MockTransport(respond)}),
        ) as client:
            result = extract_paper_with_gemini("paper.pdf", content, client=client)

        self.assertEqual(result["extraction_method"], "gemini")
        self.assertEqual(result["parser_version"], ai.GEMINI_PARSER_VERSION)
        self.assertEqual(result["doi"], "10.1234/paper")
        self.assertEqual(result["keywords"], ["networks"])
        pdf = requests[0]["contents"][0]["parts"][0]["inlineData"]
        self.assertEqual(pdf["mimeType"], "application/pdf")
        self.assertEqual(base64.urlsafe_b64decode(pdf["data"]), content)
        self.assertEqual(requests[0]["generationConfig"]["responseMimeType"], "application/json")

    def test_gemini_settings_and_missing_key(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("GEMINI_API_KEY=file-key\nGEMINI_PAPER_MODEL=file-model\n",
                            encoding="utf-8")
            with patch.object(ai, "_ENV_PATH", path), patch.dict(
                os.environ, {"GEMINI_API_KEY": "env-key"}, clear=True
            ):
                self.assertEqual(ai.ai_settings()["gemini_api_key"], "env-key")
                self.assertEqual(ai.ai_settings()["gemini_model"], "file-model")
            with patch.object(ai, "_ENV_PATH", path.with_name("missing")), patch.dict(
                os.environ, {}, clear=True
            ):
                with self.assertRaisesRegex(ValueError, "GEMINI_API_KEY"):
                    extract_paper_with_gemini("paper.pdf", sample_pdf())

    def test_quota_failure_is_actionable(self):
        client = Mock()
        error = RuntimeError("private response")
        error.code = 429
        client.models.generate_content.side_effect = error
        with self.assertRaisesRegex(ValueError, "quota or rate limit") as raised:
            extract_paper_with_gemini("paper.pdf", sample_pdf(), client=client)
        self.assertNotIn("private response", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
