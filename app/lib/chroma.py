"""ChromaDB client — persistent local vector store."""
from __future__ import annotations
import chromadb
from chromadb.config import Settings as ChromaSettings
from .config import get_settings

_client: chromadb.ClientAPI | None = None
_collection: chromadb.Collection | None = None
COLLECTION_NAME = "whatsapp_messages"


def get_client() -> chromadb.ClientAPI:
    global _client
    if _client is None:
        settings = get_settings()
        _client = chromadb.PersistentClient(
            path=settings.chroma_db_path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return _client


def get_collection() -> chromadb.Collection:
    global _collection
    if _collection is None:
        client = get_client()
        _collection = client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


async def query(
    embedding: list[float],
    n_results: int = 10,
    where: dict | None = None,
) -> list[dict]:
    """Query the collection and return enriched result dicts."""
    collection = get_collection()
    kwargs: dict = {"query_embeddings": [embedding], "n_results": n_results}
    if where:
        kwargs["where"] = where
    results = collection.query(
        include=["documents", "metadatas", "distances"],
        **kwargs,
    )
    out = []
    ids = results["ids"][0] if results["ids"] else []
    docs = results["documents"][0] if results["documents"] else []
    metas = results["metadatas"][0] if results["metadatas"] else []
    dists = results["distances"][0] if results["distances"] else []
    for i, doc_id in enumerate(ids):
        meta = metas[i] if i < len(metas) else {}
        msg_type = meta.get("message_type", "text")
        drive_path = meta.get("media_drive_path", "")
        
        media_url = None
        if drive_path and msg_type in ("image", "voice_note", "audio", "document"):
            media_url = f"/api/media/file?path={drive_path}"

        out.append({
            "id": doc_id,
            "text": docs[i] if i < len(docs) else "",
            "score": 1 - (dists[i] if i < len(dists) else 1),  # cosine similarity
            "type": msg_type,
            "media_url": media_url,
            **meta,
        })
    return out


def add_document(
    doc_id: str,
    text: str,
    embedding: list[float],
    metadata: dict,
) -> None:
    collection = get_collection()
    collection.upsert(
        ids=[doc_id],
        documents=[text],
        embeddings=[embedding],
        metadatas=[metadata],
    )


def get_stats() -> dict:
    collection = get_collection()
    return {"count": collection.count()}


def document_exists(doc_id: str) -> bool:
    collection = get_collection()
    try:
        res = collection.get(ids=[doc_id])
        return len(res.get("ids", [])) > 0
    except Exception:
        return False
