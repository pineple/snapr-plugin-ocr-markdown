import tempfile
import unittest
import types
import sys
from pathlib import Path
from unittest.mock import patch

import plugin


class FakeResponse:
    text = "```markdown\n# Gemini title\n\nBody text.\n```"


class FakeModels:
    def __init__(self):
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        return FakeResponse()


class FakeClient:
    def __init__(self):
        self.models = FakeModels()


class GeminiMarkdownPluginTest(unittest.TestCase):
    def test_creates_gemini_client_with_configured_api_key(self):
        calls = []
        fake_module = types.SimpleNamespace(Client=lambda **kwargs: calls.append(kwargs) or FakeClient())
        with patch.dict(sys.modules, {"google.genai": fake_module}):
            client = plugin.create_gemini_client(api_key="secret-key")

        self.assertIsInstance(client, FakeClient)
        self.assertEqual(calls[0].get("api_key"), "secret-key")

    def test_writes_gemini_markdown_without_code_fence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "capture.png"
            source.write_bytes(b"fake")
            output = root / "output"
            output.mkdir()
            request = {
                "protocolVersion": 1,
                "runId": "run-1",
                "pluginId": "dev.snapr.ocr-markdown",
                "actionId": "extract-markdown",
                "input": {"kind": "image", "path": str(source)},
                "outputDirectory": str(output),
                "config": {},
            }
            client = FakeClient()
            events = []
            with patch.object(plugin, "emit", events.append):
                plugin.run(request, client=client, api_key="secret-key")

            markdown = output / "document.md"
            self.assertEqual(markdown.read_text(), "# Gemini title\n\nBody text.\n")
            call = client.models.calls[0]
            self.assertEqual(call["model"], "gemini-3.5-flash")
            self.assertEqual(call["contents"][0], plugin.OCR_MARKDOWN_PROMPT)
            self.assertEqual(call["contents"][1].mime_type, "image/png")
            self.assertEqual(events[-1]["type"], "result")
            self.assertEqual(events[-1]["artifacts"][0]["path"], "document.md")

    def test_reads_api_key_from_repo_local_dotenv(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env_file = root / ".env"
            env_file.write_text("GEMINI_API_KEY=from-env-file\n", encoding="utf-8")

            with patch.dict("os.environ", {}, clear=True):
                self.assertEqual(plugin.load_api_key(env_file=env_file), "from-env-file")

    def test_requires_api_key(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            with patch.dict("os.environ", {}, clear=True):
                with self.assertRaisesRegex(ValueError, "GEMINI_API_KEY"):
                    plugin.load_api_key(env_file=env_file)

    def test_rejects_non_image_input(self):
        request = {"protocolVersion": 1, "actionId": "extract-markdown", "input": {"kind": "video", "path": "x"}, "outputDirectory": "x"}
        with self.assertRaisesRegex(ValueError, "image"):
            plugin.run(request, client=FakeClient(), api_key="secret-key")


if __name__ == "__main__":
    unittest.main()
