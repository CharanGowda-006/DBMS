import base64
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
import pymupdf
from openai import OpenAI

from app.paper_ingestion import ai_extractor as ai
from app.paper_ingestion.pdf_parser import PDFIngestionError


def sample_pdf():
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), "A Study of Research Networks")
        return document.tobytes()


def sample_metadata():
    return {
        "title": "A Study of Research Networks",
        "authors": [{"name": "Alice Smith", "email": "alice@example.org", "institution": ""}],
        "abstract": "We study research networks.",
        "year": 2024,
        "venue": "Example Conference",
        "doi": "https://doi.org/10.1234/paper",
        "keywords": [" networks ", "networks", ""],
        "references": [{"raw": "[1] Earlier work, 2020.", "title": "Earlier work",
                        "year": 2020, "doi": ""}],
    }


class AIPaperExtractionTests(unittest.TestCase):
    def test_sdk_request_and_structured_result(self):
        content = sample_pdf()
        requests = []

        def respond(request):
            requests.append(json.loads(request.content))
            return httpx.Response(200, json={
                "id": "resp_test", "object": "response", "created_at": 1,
                "status": "completed", "model": "gpt-4.1-mini",
                "output": [{"id": "msg_test", "type": "message", "role": "assistant",
                            "status": "completed", "content": [
                                {"type": "output_text", "text": json.dumps(sample_metadata()),
                                 "annotations": []}]}],
            })

        with OpenAI(api_key="test-key", http_client=httpx.Client(
            transport=httpx.MockTransport(respond)
        )) as client:
            result = ai.extract_paper_with_ai("paper.pdf", content, client=client)

        self.assertEqual(result["doi"], "10.1234/paper")
        self.assertEqual(result["keywords"], ["networks"])
        self.assertEqual(result["references"][0]["title"], "Earlier work")
        self.assertIsNone(result["references"][0]["doi"])
        self.assertEqual(result["parser_version"], ai.AI_PARSER_VERSION)
        request = requests[0]
        self.assertFalse(request["store"])
        self.assertTrue(request["text"]["format"]["strict"])
        file_part = request["input"][1]["content"][0]
        self.assertEqual(file_part["type"], "input_file")
        self.assertEqual(file_part["file_data"].split(",", 1)[1],
                         base64.b64encode(content).decode("ascii"))

    def test_settings_use_local_file_and_environment_precedence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("OPENAI_API_KEY=file-key\nOPENAI_PAPER_MODEL=file-model\n",
                            encoding="utf-8")
            with patch.object(ai, "_ENV_PATH", path), patch.dict(
                os.environ, {"OPENAI_API_KEY": "env-key"}, clear=True
            ):
                settings = ai.ai_settings()
                self.assertEqual(settings["api_key"], "env-key")
                self.assertEqual(settings["model"], "file-model")

    def test_missing_key_and_invalid_pdf_do_not_call_api(self):
        with patch.object(ai, "ai_settings", return_value={"api_key": "", "model": "test"}):
            with self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"):
                ai.extract_paper_with_ai("paper.pdf", sample_pdf())
        client = Mock()
        with self.assertRaises(PDFIngestionError):
            ai.extract_paper_with_ai("paper.pdf", b"not a PDF", client=client)
        client.responses.parse.assert_not_called()

    def test_failed_or_incomplete_response_is_displayable(self):
        client = Mock()
        client.responses.parse.side_effect = RuntimeError("internal details")
        with self.assertRaisesRegex(ValueError, "OpenAI extraction failed") as error:
            ai.extract_paper_with_ai("paper.pdf", sample_pdf(), client=client)
        self.assertNotIn("internal details", str(error.exception))
        client.responses.parse.side_effect = None
        client.responses.parse.return_value = SimpleNamespace(status="incomplete", output_parsed=None)
        with self.assertRaisesRegex(ValueError, "did not complete"):
            ai.extract_paper_with_ai("paper.pdf", sample_pdf(), client=client)


if __name__ == "__main__":
    unittest.main()
