import contextlib
import json
import mimetypes
import os
import sys
import types
from pathlib import Path


PROTOCOL_STDOUT = sys.stdout
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash"
MAX_INLINE_IMAGE_BYTES = 15 * 1024 * 1024
OCR_MARKDOWN_PROMPT = """Extract all visible text from this image and return clean Markdown.

Rules:
- Preserve headings, paragraphs, lists, tables, code blocks, and reading order.
- Preserve Korean and English text exactly as shown.
- Do not summarize, translate, or explain the content.
- Do not wrap the answer in a Markdown code fence.
- If text is uncertain, keep the best reading instead of omitting it.
"""


def emit(event):
    PROTOCOL_STDOUT.write(json.dumps(event, ensure_ascii=False) + "\n")
    PROTOCOL_STDOUT.flush()


def parse_env_file(env_file):
    values = {}
    if not env_file.is_file():
        return values
    for line in env_file.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def load_api_key(env_file=None):
    env_path = env_file or Path(__file__).with_name(".env")
    file_values = parse_env_file(env_path)
    api_key = os.environ.get("GEMINI_API_KEY") or file_values.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("Missing GEMINI_API_KEY. Add it to this plugin repo's .env file.")
    return api_key


def load_model(env_file=None):
    env_path = env_file or Path(__file__).with_name(".env")
    file_values = parse_env_file(env_path)
    return os.environ.get("GEMINI_MODEL") or file_values.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL


def create_gemini_client(api_key):
    from google import genai

    return genai.Client(api_key=api_key)


def create_image_part(source):
    image_bytes = source.read_bytes()
    if len(image_bytes) > MAX_INLINE_IMAGE_BYTES:
        raise ValueError("Image is too large for inline Gemini OCR. Use an image under 15 MB.")
    mime_type = mimetypes.guess_type(source.name)[0] or "image/png"
    try:
        from google.genai import types as genai_types

        return genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
    except ImportError:
        return types.SimpleNamespace(data=image_bytes, mime_type=mime_type)


def strip_markdown_fence(text):
    stripped = text.strip()
    if not stripped.startswith("```"):
        return text
    lines = stripped.splitlines()
    if len(lines) >= 2 and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1]) + "\n"
    return text


def extract_markdown_with_gemini(client, source, model):
    response = client.models.generate_content(
        model=model,
        contents=[OCR_MARKDOWN_PROMPT, create_image_part(source)],
    )
    markdown = getattr(response, "text", "") or ""
    markdown = strip_markdown_fence(markdown)
    if not markdown.strip():
        raise RuntimeError("Gemini did not return Markdown text")
    return markdown


def run(request, client=None, api_key=None, model=None):
    if request.get("protocolVersion") != 1:
        raise ValueError("Unsupported protocol version")
    if request.get("actionId") != "extract-markdown":
        raise ValueError("Unknown action")
    if request.get("input", {}).get("kind") != "image":
        raise ValueError("OCR Markdown requires an image input")

    source = Path(request["input"]["path"])
    output = Path(request["outputDirectory"])
    if not source.is_file():
        raise FileNotFoundError(f"Input file not found: {source}")
    output.mkdir(parents=True, exist_ok=True)

    emit({"type": "status", "message": "Loading Gemini OCR"})
    selected_api_key = api_key or load_api_key()
    selected_model = model or load_model()
    if client is None:
        client = create_gemini_client(selected_api_key)

    emit({"type": "progress", "current": 1, "total": 2, "message": "Extracting Markdown with Gemini"})
    with contextlib.redirect_stdout(sys.stderr):
        markdown = extract_markdown_with_gemini(client, source, selected_model)

    document = output / "document.md"
    document.write_text(markdown, encoding="utf-8")

    emit({"type": "progress", "current": 2, "total": 2, "message": "Writing Markdown"})
    emit({
        "type": "result",
        "artifacts": [
            {
                "kind": "file",
                "path": "document.md",
                "title": "Extracted Markdown",
                "mediaType": "text/markdown",
            },
            {
                "kind": "notification",
                "title": "OCR complete",
                "message": "The capture was converted to Markdown.",
            },
        ],
    })


def main():
    try:
        request = json.loads(sys.stdin.readline())
        run(request)
    except Exception as error:
        emit({"type": "error", "message": str(error), "code": "ocr_markdown_failed"})


if __name__ == "__main__":
    main()
