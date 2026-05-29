# Archive Lens

> Personal, secure multimodal search engine for your WhatsApp history.

## Key Features

* 🔍 **Multimodal Search**: Retrieve messages, voice notes, images, and documents using natural language queries.
* 🕒 **Temporal Query Parser**: Automatically detects and extracts time references (e.g., "tonight", "yesterday", "אתמול", "הבוקר") using Gemini 2.5 Flash. It constructs precise ISO 8601 filters for ChromaDB and cleans the query for semantic vector search.
* 🚀 **Smart Sync Pipeline**:
  - **Duplicate Prevention**: Skips Gemini API transcription/embedding calls for chunks and media that are already cached/indexed in ChromaDB.
  - **Historical Backfilling**: Easily run manual synchronization cycles with custom message count limits that bypass high-water marks.
* 📋 **Copyable Search Context**: Quickly bundle and copy your search query along with the highest-ranking retrieved source documents as a formatted context block.
* 💾 **Backup & Sync Management**: View sync statuses, download your local index files, or manually trigger Drive sync directly via the Settings dashboard.

## Quick Start

```bash
# 1. Copy environment config
cp .env.example .env

# 2. Install dependencies with uv
uv sync

# 3. Run in demo mode (no API keys needed)
uv run uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000 in your browser.

## Demo Mode

By default, `DEMO_MODE=true` in `.env`. The app runs with mock data — no Gemini API key, Google Drive, or WhatsApp setup required. This lets you explore the full UI immediately.

## Production Setup

Edit `.env` and set:
- `DEMO_MODE=false`
- `GEMINI_API_KEY=` your Gemini API key
- `GOOGLE_DRIVE_FOLDER_ID=` your Drive folder for ChromaDB storage
- `GOOGLE_SERVICE_ACCOUNT_PATH=` path to service account JSON

### First Run (Set PIN)

```bash
curl -X POST http://localhost:8000/api/auth/set-pin -H "Content-Type: application/json" -d '{"pin":"1234"}'
```

## How to Sync with Your WhatsApp Account

Syncing your personal WhatsApp history is a two-step process:

### Step 1: Capture WhatsApp Data (Node.js Utility)
We use a Node.js helper powered by `whatsapp-web.js` to securely connect to WhatsApp Web and export recent chats, messages, and media.

1. Install the Node.js dependencies:
   ```bash
   npm install
   ```

2. Run the capture tool:
   ```bash
   npm run capture
   ```

3. Scan the generated QR code in your terminal using your mobile phone's WhatsApp application (**Linked Devices** -> **Link a Device**).
4. The tool will download recent messages and copy media files (images, audio transcripts, documents) to the local `./media/` folder, producing a `./whatsapp_export.json` file.

### Step 2: Index the Captured Data (Python Daemon)
Once the export file is generated, the Python daemon processes, chunks, transcribes, embeds, and indexes the messages into ChromaDB.

1. Ensure you have configured your environment variables in `.env` (including `GEMINI_API_KEY` for embeddings).
2. Run the Python daemon:
   ```bash
   uv run python daemon/main.py
   ```
3. The daemon will process the export file, update the vector index, upload a backup to Google Drive (if configured), and rename the export file to `whatsapp_export.processed.json`. You can also trigger this sync cycle directly from the web app's **Settings** page.

## Architecture

```
app/
  main.py          # FastAPI server
  api/             # Route handlers
  lib/             # Core utilities (auth, chroma, gemini, llm, rag)
  static/          # Frontend HTML/JS pages

daemon/            # WhatsApp sync daemon (Python)
pyproject.toml     # uv project config
```

## Tech Stack

| Layer | Tech |
|---|---|
| Package manager | uv |
| Backend | FastAPI + uvicorn |
| Vector DB | ChromaDB (local SQLite) |
| Embeddings | Google gemini-embedding-2 |
| LLM | Gemini 2.5 Flash or Ollama (configurable) |
| Cloud storage | Google Drive |
| Frontend | Vanilla HTML + JS (Archive Lens design system) |
