# Gemini OCR to Markdown for Snapr

A Snapr post-capture plugin that sends a screenshot to Gemini and converts the visible content into Markdown.

## Install

The plugin owns its Python environment; Snapr does not depend on the system Python path.

Create a repo-local environment file before registering the plugin.

```sh
cp .env.example .env
```

Then edit `.env` and set `GEMINI_API_KEY`. `GEMINI_MODEL` is optional and defaults to `gemini-3.5-flash`.

### macOS

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### Windows

```powershell
Copy-Item .env.example .env
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Then add this repository directory from **Snapr Settings → Plugins**.

## Current scope

- Image captures only
- Korean and mixed Korean/English captures are the primary recognition target
- Text, headings, lists, code blocks, and tables are preserved as Markdown where possible
- API credentials stay in the repo-local `.env` file and are not stored in Snapr
- Images are sent to Gemini as inline image data, so captures should be under 15 MB

OCR output will vary with source resolution, document complexity, and the selected Gemini model.
