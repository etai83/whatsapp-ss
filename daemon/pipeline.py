"""Embedding pipeline: chunk, transcribe, embed, store."""
from __future__ import annotations
import asyncio
import hashlib
from datetime import datetime
from pathlib import Path
from loguru import logger
import sys
sys.path.insert(0, '.')

from app.lib import chroma
from app.lib import gemini as gemini_client
from app.lib.config import get_settings


def _doc_id(chat: str, ts: str, text: str, chunk_idx: int = 0) -> str:
    """Deterministic document ID."""
    raw = f"{chat}|{ts}|{text[:50]}|{chunk_idx}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


async def process_text_chunk(
    messages: list[dict],
    chat_name: str,
    chat_type: str = "group",
) -> bool:
    """Embed a time-windowed group of messages and store in ChromaDB."""
    if not messages:
        return False
    combined = "\n".join(
        f"{m.get('sender','?')}: {m.get('body','')}" for m in messages
    )
    ts = messages[0].get("timestamp", datetime.now().isoformat())
    doc_id = _doc_id(chat_name, str(ts), combined)
    
    # Check if already processed
    if chroma.document_exists(doc_id):
        logger.debug(f"Chunk {doc_id} already exists in ChromaDB. Skipping.")
        return True
    try:
        embedding = await gemini_client.embed_text(combined)
        metadata = {
            "chat_name": chat_name,
            "chat_type": chat_type,
            "sender": messages[0].get("sender", "?"),
            "timestamp": str(ts),
            "message_type": "text",
            "language": "mixed",
            "chunk_index": 0,
            "chunk_total": 1,
        }
        chroma.add_document(doc_id, combined, embedding, metadata)
        return True
    except Exception as e:
        logger.error(f"Failed to embed text chunk: {e}")
        return False


async def process_voice_note(
    audio_path: Path,
    sender: str,
    chat_name: str,
    chat_type: str,
    timestamp: str,
) -> bool:
    """Transcribe voice note via Gemini, then embed transcript."""
    doc_id = _doc_id(chat_name, timestamp, audio_path.name)
    if chroma.document_exists(doc_id):
        logger.debug(f"Voice note {audio_path.name} already exists in ChromaDB. Skipping.")
        return True
    try:
        audio_bytes = audio_path.read_bytes()
        mime = "audio/ogg" if audio_path.suffix in (".ogg", ".opus") else "audio/mpeg"
        transcript = await gemini_client.transcribe_audio(audio_bytes, mime)
        if not transcript:
            logger.warning(f"Empty transcript for {audio_path.name}")
            return False
        embedding = await gemini_client.embed_text(transcript)
        metadata = {
            "chat_name": chat_name,
            "chat_type": chat_type,
            "sender": sender,
            "timestamp": timestamp,
            "message_type": "voice_note",
            "original_text": transcript,
            "media_drive_path": str(audio_path),
            "size_bytes": audio_path.stat().st_size,
            "language": "mixed",
            "chunk_index": 0,
            "chunk_total": 1,
        }
        chroma.add_document(doc_id, f"[Voice note] {transcript}", embedding, metadata)
        logger.info(f"Embedded voice note: {audio_path.name}")
        return True
    except Exception as e:
        logger.error(f"Failed to process voice note {audio_path.name}: {e}")
        return False


async def process_image(
    image_path: Path,
    sender: str,
    chat_name: str,
    chat_type: str,
    timestamp: str,
    caption: str = "",
) -> bool:
    """Embed an image via Gemini multimodal embedding."""
    doc_id = _doc_id(chat_name, timestamp, image_path.name)
    if chroma.document_exists(doc_id):
        logger.debug(f"Image {image_path.name} already exists in ChromaDB. Skipping.")
        return True
    try:
        image_bytes = image_path.read_bytes()
        ext_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
        mime = ext_map.get(image_path.suffix.lower(), "image/jpeg")
        embedding = await gemini_client.embed_image(image_bytes, mime)
        text = caption or f"[Image: {image_path.name}]"
        metadata = {
            "chat_name": chat_name,
            "chat_type": chat_type,
            "sender": sender,
            "timestamp": timestamp,
            "message_type": "image",
            "original_text": text,
            "media_drive_path": str(image_path),
            "size_bytes": image_path.stat().st_size,
            "language": "mixed",
            "chunk_index": 0,
            "chunk_total": 1,
        }
        chroma.add_document(doc_id, text, embedding, metadata)
        logger.info(f"Embedded image: {image_path.name}")
        return True
    except Exception as e:
        logger.error(f"Failed to process image {image_path.name}: {e}")
        return False


async def process_document(
    doc_path: Path,
    sender: str,
    chat_name: str,
    chat_type: str,
    timestamp: str,
) -> bool:
    """Extract text from a document and embed it in chunks."""
    first_doc_id = _doc_id(chat_name, timestamp, doc_path.name, 0)
    if chroma.document_exists(first_doc_id):
        logger.debug(f"Document {doc_path.name} already exists in ChromaDB. Skipping.")
        return True
    try:
        text = _extract_document_text(doc_path)
        if not text:
            logger.warning(f"No text extracted from {doc_path.name}")
            return False
        # Chunk into ~500-word pieces with 50-word overlap
        words = text.split()
        chunk_size = 500
        overlap = 50
        chunks = []
        i = 0
        while i < len(words):
            chunk = " ".join(words[i:i + chunk_size])
            chunks.append(chunk)
            i += chunk_size - overlap
        total = len(chunks)
        for idx, chunk in enumerate(chunks):
            doc_id = _doc_id(chat_name, timestamp, doc_path.name, idx)
            embedding = await gemini_client.embed_text(chunk)
            metadata = {
                "chat_name": chat_name,
                "chat_type": chat_type,
                "sender": sender,
                "timestamp": timestamp,
                "message_type": "document",
                "original_text": chunk,
                "media_drive_path": str(doc_path),
                "size_bytes": doc_path.stat().st_size,
                "language": "mixed",
                "chunk_index": idx,
                "chunk_total": total,
            }
            chroma.add_document(doc_id, f"{doc_path.name} — {chunk}", embedding, metadata)
        logger.info(f"Embedded document: {doc_path.name} ({total} chunks)")
        return True
    except Exception as e:
        logger.error(f"Failed to process document {doc_path.name}: {e}")
        return False


def _extract_document_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            import fitz  # pymupdf
            doc = fitz.open(str(path))
            return "\n".join(page.get_text() for page in doc)
        except ImportError:
            logger.error("pymupdf not installed")
            return ""
    elif suffix in (".docx",):
        try:
            import docx
            document = docx.Document(str(path))
            return "\n".join(p.text for p in document.paragraphs)
        except ImportError:
            logger.error("python-docx not installed")
            return ""
    elif suffix in (".xlsx", ".xls"):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
            rows = []
            for sheet in wb.worksheets:
                for row in sheet.iter_rows(values_only=True):
                    rows.append(" | ".join(str(c) for c in row if c is not None))
            return "\n".join(rows)
        except ImportError:
            logger.error("openpyxl not installed")
            return ""
    logger.warning(f"Unsupported document type: {suffix}")
    return ""
