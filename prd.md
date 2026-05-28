# Product Requirements Document (PRD): Multimodal WhatsApp Semantic Search

## 1. Product Overview

**Objective:** Build a personal, secure search engine that enables semantic and multimodal (text, image, voice, document) querying of your entire WhatsApp history — with AI-generated answers grounded in your conversations.

**Data Backend:** Google Drive (hosting the vector database files and media).

**Release Strategy:** Phase the frontend delivery by launching a responsive Web Application (V1) first, followed by native Mobile Applications (V2).

**Target Users:** Single user (the account owner). This is a personal tool, not multi-tenant.

**Languages:** Hebrew and English. The system must handle mixed-language chats, including messages that contain both languages.

---

## 2. Core Features

### 2.1 Multimodal Search Input
Users can query using:
- **Natural language text** — in Hebrew or English.
- **Image upload** — find conceptually related conversations and media.

### 2.2 AI-Generated Answers (RAG)
Before displaying ranked results, the system generates a **natural-language summary answer** synthesized from the top-matching messages and media. This is a Retrieval-Augmented Generation (RAG) pattern:

1. Retrieve top-K semantically similar chunks from ChromaDB.
2. Pass them as context to an LLM.
3. Return a generated answer followed by the source results.

**LLM Backend (configurable):**
| Option | Description |
|---|---|
| **Gemini API** | Cloud-hosted, uses the same Google account as embeddings. |
| **Ollama (local)** | Self-hosted models (e.g., Gemma, Llama). No API costs but requires local GPU/CPU resources. |

The user selects which backend to use via settings. The system must abstract the LLM call behind a unified interface to support swapping.

### 2.3 Unified Semantic Results
Returns interleaved text messages, images, documents, and transcribed voice notes — ranked by semantic relevance. Each result preserves:
- Sender name
- Chat/group name
- Timestamp
- Surrounding conversational context (neighboring messages for continuity)

### 2.4 Automated Daily Sync
A background daemon that automatically captures new WhatsApp messages/media, processes them, and updates the vector index without manual exports. Runs on a configurable daily schedule.

### 2.5 Local-First Cloud Storage
All database files and media reside in your personal Google Drive storage, eliminating third-party database hosting costs.

---

## 3. Indexed Content Types

| Content Type | Indexing Strategy |
|---|---|
| **Text messages** | Chunk and embed directly. |
| **Images** | Embed via Gemini multimodal embedding. Store original in Drive. |
| **Voice notes** | Transcribe via Gemini multimodal (audio → text), then embed the transcript. Store original audio in Drive. |
| **Documents (PDF, Office)** | Extract text content, embed the extracted text. Store original file in Drive. |
| **Links** | Store URL and any preview text WhatsApp provides. Embed the preview text. |
| **Stickers / GIFs / Video** | Out of scope for V1. Store metadata only (sender, timestamp, type). |

### Chat Scope
- **All chats** — both individual and group conversations are indexed.
- No chat filtering in V1. A future enhancement could add allow/block lists.

---

## 4. Release Roadmap & Client Architecture

```
[V1: Responsive Web App]  ──(Desktop & Mobile Browsers)──► Immediate Access
           │
           ▼
[V2: Native Mobile Apps] ──(React Native / Expo App) ────► App Store / Google Play
```

### Version 1: Responsive Web Application (Priority)

| Aspect | Decision |
|---|---|
| **Framework** | Next.js |
| **Deployment** | Vercel or equivalent lightweight cloud tier |
| **Layout** | Mobile-first responsive design. Adapts seamlessly from desktop to phone vertical screen. |
| **Search UX** | Single search box → AI-generated answer → ranked source results |
| **Image upload** | Drag-and-drop or file picker for image-based search |

### Version 2: Native Mobile Applications (Subsequent Release)

| Aspect | Decision |
|---|---|
| **Framework** | React Native with Expo |
| **Platforms** | iOS and Android from a single TypeScript codebase |
| **Native Features** | Biometric login, OS-level share-sheet integration, persistent device auth |

---

## 5. Backend Technical Architecture

### 5.1 Embedding & Search Engine

| Component | Choice | Rationale |
|---|---|---|
| **Embedding Model** | Google `gemini-embedding-2` | Native multimodal mapping — text, images, and audio transcripts all map into the same vector space. |
| **Vector Database** | ChromaDB | Runs as SQLite files; simple to pull, query, and push back to Google Drive. No server to manage. |

### 5.2 Query Path (Web App → ChromaDB)

Since ChromaDB is file-based (SQLite), the web app backend **downloads and caches the ChromaDB files from Google Drive at startup**. The query flow:

```
[User Query] → [Next.js API Route] → [In-Memory ChromaDB (cached from Drive)] → [Top-K Results] → [LLM (Gemini/Ollama)] → [Generated Answer + Sources]
```

**Caching strategy:**
- On cold start: download the latest ChromaDB files from Drive.
- Keep a local cache with a TTL aligned to the sync schedule (e.g., refresh once daily after the sync daemon completes).
- The sync daemon can signal the web app (webhook or timestamp file) when new data is available.

> [!WARNING]
> As the index grows, cold-start download times will increase. Monitor the ChromaDB file size and consider a migration to a hosted vector DB (e.g., Pinecone, Weaviate) if it exceeds ~500MB.

### 5.3 Automated Daily Sync Architecture

```
[WhatsApp Web Client via Puppeteer]
        │
        ▼
[Daily Sync Daemon (Node.js)]
        │
        ├──► Text chunking
        ├──► Media download (images, voice notes, documents)
        ├──► Voice note transcription (Gemini multimodal)
        ├──► Document text extraction (PDF/Office parsers)
        ├──► Embedding generation (gemini-embedding-2)
        │
        ▼
[ChromaDB Update] ──► [Google Drive Upload]
```

#### Sync Daemon Details

| Component | Description |
|---|---|
| **Runtime** | Node.js script running on a local machine or VPS. |
| **WhatsApp Gateway** | `whatsapp-web.js` — headless Chromium via Puppeteer interacting with the WhatsApp Web DOM. |
| **Session Persistence** | `LocalAuth` caching for session persistence across restarts. |
| **Schedule** | Configurable daily interval (default: once per day). |

#### Voice Note Transcription
- Send audio files to **Gemini multimodal API** for transcription.
- Store both the original audio and the transcript text.
- Embed the transcript for search.

#### Document Text Extraction
- **PDF:** Use a library like `pdf-parse` (Node.js) or `PyMuPDF` (Python).
- **Office docs (docx, xlsx, pptx):** Use `mammoth` (docx) or `xlsx` (Node.js).
- Extract raw text → embed for search.

### 5.4 Chunking Strategy

| Content | Chunking Approach |
|---|---|
| **Text messages** | Group consecutive messages from the same chat within a time window (e.g., 5–10 minutes) into a single chunk. Preserve sender and timestamp metadata per message. |
| **Images** | One embedding per image. Metadata includes sender, chat, timestamp, and caption (if any). |
| **Voice notes** | Transcribe → chunk the transcript like text. Link back to the original audio. |
| **Documents** | Split extracted text into ~500-token chunks with overlap. Metadata links to the original file. |

### 5.5 Metadata Schema

Every indexed item stores the following metadata in ChromaDB:

```json
{
  "chat_name": "Family Group",
  "chat_type": "group | individual",
  "sender": "Mom",
  "timestamp": "2025-06-15T14:32:00Z",
  "message_type": "text | image | voice_note | document",
  "original_text": "...",
  "media_drive_path": "whatsapp_ss/media/IMG_20250615.jpg",
  "language": "he | en | mixed",
  "chunk_index": 0,
  "chunk_total": 1
}
```

---

## 6. Authentication & Security

### Web App Authentication
- **Method:** Simple password/PIN protection (single-user, no registration flow).
- The PIN is set during initial setup and stored as a hashed value.
- Session-based auth with a configurable TTL (default: 24 hours).

### Data Security
| Concern | Mitigation |
|---|---|
| **Data at rest** | All data lives in your personal Google Drive (encrypted by Google). |
| **Data in transit** | HTTPS enforced for all web app traffic. |
| **API keys** | Stored as environment variables, never in source code. Gemini API key is server-side only. |
| **WhatsApp session** | `LocalAuth` credentials stored locally on the daemon machine, never uploaded to Drive. |
| **Access control** | PIN-protected single-user app. No public endpoints. |

> [!IMPORTANT]
> This tool accesses personal WhatsApp data. It should never be deployed on shared infrastructure without additional access controls.

---

## 7. Error Handling & Resilience

### WhatsApp Session Expiry
- **Auto-retry** with cached session credentials.
- If re-authentication fails after 3 retries, send a **notification** (email or push) prompting the user to re-scan the QR code.
- Log all session events for debugging.

### Sync Failures
| Failure Type | Handling |
|---|---|
| **Network error during media download** | Retry with exponential backoff (3 attempts). Skip and log if all fail. |
| **Gemini API rate limit / error** | Queue failed items and retry in the next sync cycle. |
| **Drive upload failure** | Retry 3 times. Alert user if persistent. |
| **Partial sync** | The daemon tracks a high-water mark (last successfully synced message timestamp) to enable resumable syncing. |

### Web App Failures
| Failure Type | Handling |
|---|---|
| **ChromaDB cache stale/missing** | Re-download from Drive on next query. Show a "refreshing index" indicator. |
| **LLM unavailable** | Fall back to returning ranked results without a generated answer. Display a notice. |

---

## 8. Performance Requirements

| Metric | Target |
|---|---|
| **Search latency (query → results)** | < 3 seconds for text queries, < 5 seconds for image queries |
| **Answer generation** | < 10 seconds (including LLM call) |
| **Daily sync duration** | < 30 minutes for a typical day's messages (~500 messages) |
| **Cold start (ChromaDB download)** | < 30 seconds for < 200MB index |
| **Concurrent users** | 1 (single-user product) |

---

## 9. Monitoring & Observability

| Area | Approach |
|---|---|
| **Sync health** | Log each sync run: start time, messages processed, media downloaded, errors, duration. |
| **Search quality** | Log queries and result counts. Optionally allow user to flag bad results. |
| **Session status** | Log WhatsApp Web connection state. Alert on disconnection. |
| **Storage usage** | Track ChromaDB file size and Drive quota. Warn when approaching limits. |
| **Notification channel** | Email (via a simple SMTP integration) for critical alerts. |

---

## 10. Limitations & Known Risks

| Risk | Severity | Mitigation |
|---|---|---|
| **WhatsApp ToS** | High | `whatsapp-web.js` interacts with the web DOM, not the encrypted protocol. However, automated access may still violate WhatsApp ToS. This is a personal-use tool — minimize bot-like behavior. |
| **`whatsapp-web.js` stability** | Medium | The library depends on WhatsApp Web's DOM structure, which can change without notice. Pin to stable versions and monitor for breaking updates. |
| **Gemini API costs** | Medium | Embedding and transcription calls cost money. Batch efficiently; track usage. Estimate ~$0.01–0.05 per 1K messages. |
| **Drive storage limits** | Low | Free tier = 15GB shared across Gmail/Drive/Photos. Monitor usage; media files (images, voice notes) will be the largest cost. |
| **Hebrew NLP quality** | Medium | Gemini handles Hebrew well but may have lower quality for slang, abbreviations, and transliterated Hebrew (Heblish). Monitor search quality. |
| **Cold start latency** | Medium | As the index grows, downloading ChromaDB from Drive on cold start will slow down. Plan migration path to hosted DB if needed. |

---

## 11. Phased Implementation Plan

| Phase | Target | Component | Key Deliverables |
|---|---|---|---|
| **Phase 1** | Backend Core | Sync Automation | Deploy the Node.js daemon using `whatsapp-web.js`. Handle QR session caching with `LocalAuth`, auto-retry on session expiry, and capture chat logs + media streams (images, voice notes, documents). |
| **Phase 2** | Backend Core | Embedding Pipeline | Chunk text messages (time-window grouping). Transcribe voice notes via Gemini. Extract text from documents. Embed all content via `gemini-embedding-2`. Update ChromaDB. Sync files to Drive. Implement high-water-mark resumable syncing. |
| **Phase 3** | V1 (Web App) | Responsive Web UI | Build the Next.js search portal with: PIN auth, mobile-first responsive layout, image upload, AI-generated answers (RAG with configurable Gemini/Ollama backend), ranked source results with conversational context. Cache ChromaDB from Drive. |
| **Phase 4** | V2 (Mobile) | Native Client | Port the search interface into a React Native/Expo wrapper. Add biometric login, share-sheet integration. Prepare for App Store / Google Play deployment. |

---

## 12. Future Enhancements (Out of Scope for V1)

- **Chat allow/block list** — selectively index only certain chats.
- **Video indexing** — extract keyframes and transcribe audio tracks.
- **Sticker/GIF search** — visual similarity search for stickers.
- **Conversation thread view** — click a result to see the full conversation thread around it.
- **Export results** — export search results as PDF or text.
- **Saved searches** — bookmark frequent queries.
- **Search history** — track past searches for quick re-access.
- **Hosted vector DB migration** — move from ChromaDB/Drive to Pinecone/Weaviate when index size warrants it.
- **Real-time sync** — continuous sync instead of daily batches.
- **Multi-device support** — sync from multiple WhatsApp accounts.
