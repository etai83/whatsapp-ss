# Archive Lens Sync & Storage Architecture

This document describes how the synchronization process works in Archive Lens, detailing the flow of data, what is stored locally, and what is synchronized to Google Drive.

---

## Sync Process Flow

The synchronization of your WhatsApp history is divided into two distinct parts: **Data Capture** (Node.js) and **Indexing** (Python).

```mermaid
graph TD
    A[WhatsApp Web / Phone] -->|Scan QR / API| B(Node.js Capture Client)
    B -->|Save Raw Messages| C[./whatsapp_export.json]
    B -->|Download Media Files| D[./media/ folder]
    
    C --> E(Python Sync Daemon)
    E -->|Read and Chunk Messages| F{Gemini AI API}
    F -->|Generate Embeddings| G[(Local ChromaDB)]
    
    G -->|Zip database| H[chroma_db.zip]
    H -->|Upload backup| I[Google Drive Folder]
    
    E -->|Archive| J[./exports/whatsapp_export_<timestamp>.json]
```

### 1. Data Capture (Node.js)
The capture client (`daemon/capture.js`) runs securely on your machine to extract recent chats, messages, and media from WhatsApp Web.
* **Connection:** Uses `whatsapp-web.js` to control a Puppeteer browser instance.
* **Output 1 (Messages):** Writes recent messages into a temporary local JSON file: `./whatsapp_export.json`.
* **Output 2 (Media):** Downloads voice notes, images, and documents into the local `./media/` directory.

### 2. Indexing & Embedding (Python)
The sync daemon (`daemon/main.py`) processes the local export file, generates semantic embeddings, updates the vector database, and handles the Google Drive backup.
* **Incremental Filter:** Filters out already-processed messages using a local high-water mark timestamp.
* **Text Chunking:** Groups consecutive messages into 5-minute windows and uses the Gemini API to generate embeddings.
* **Voice Notes:** Uses Gemini to transcribe audio files, then embeds and indexes the transcript.
* **Images:** Uses Gemini multimodal models to analyze and describe images, then embeds and indexes the visual content.
* **Documents:** Extracts text from PDFs/Word files, chunks the text, and indexes the content.
* **ChromaDB:** Stores all vectors, embeddings, and metadata in the local `./chroma_db` SQLite-based vector store.
* **Archive:** Moves `./whatsapp_export.json` to the `./exports/` directory with a timestamp to preserve a versioned history.

---

## Storage Directory Layout

Below is a map of where all components reside during and after the sync process:

```
whatsapp_ss/
├── .env                              # Configuration (API keys, Drive ID, Service Account path)
├── whatsapp_export.json              # [Temporary] Created by capture client; raw JSON data
├── exports/                          # [Archive] Versioned delta exports preserved after sync
│   ├── whatsapp_export_2026-05-27T12-00.json
│   └── whatsapp_export_2026-05-28T12-00.json
│
├── media/                            # [Local Only] Raw WhatsApp media files
│   ├── images/                       # JPEG/PNG images
│   ├── voice_notes/                  # Audio voice recordings (.ogg/opus/mp3)
│   └── documents/                    # PDF, DOCX, XLSX files
│
├── chroma_db/                        # [Local & Synced] Chroma SQLite vector store directory
│   └── (sqlite & index files)
│
└── docs/
    └── sync_architecture.md          # This documentation file
```

---

## Local Storage vs. Google Drive

The application is designed to be self-contained and run locally, using Google Drive primarily as a remote backup and sync medium. Below is a comparison of what resides locally vs. what is synced to the Google Drive folder:

| Data Type / File | Stored Locally? | Synced to Google Drive? | Details |
| :--- | :--- | :--- | :--- |
| **`chroma_db` (Vector Database)** | **Yes** (`./chroma_db`) | **Yes** (as `chroma_db.zip`) | Zipped and uploaded at the end of each sync cycle. On application startup, the database is restored (downloaded and unzipped) from Drive. |
| **Raw Media Files** (Photos, Voice Notes, PDFs) | **Yes** (`./media/`) | **No** | Stored locally. Embedding vectors and transcriptions/captions of these media files are indexable via ChromaDB, but the raw binary files are not uploaded to Drive. |
| **`whatsapp_export.json`** | **Yes** (moved to `./exports/`) | **No** | Stored locally as a versioned delta archive. Not uploaded to Drive. |
| **Authentication Session** (`.wwebjs_auth`) | **Yes** | **No** | Local cache containing Puppeteer's browser profile / session cookies to stay logged into WhatsApp Web. |

---

## Google Drive Setup Requirements

For Google Drive backup and restore to function correctly, your environment must be configured with:

1. **`GOOGLE_DRIVE_FOLDER_ID`**: The ID of the target folder in Google Drive where `chroma_db.zip` will be saved.
2. **`GOOGLE_SERVICE_ACCOUNT_PATH`**: Path to a Google Service Account JSON file. The service account email must be granted **Editor** permissions on the shared Google Drive folder.
