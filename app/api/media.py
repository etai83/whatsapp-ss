"""Media listing and file serving endpoints."""
from pathlib import Path
from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import FileResponse
from ..lib.auth import require_auth
from ..lib.config import get_settings
from ..lib.demo_data import DEMO_MEDIA

router = APIRouter(prefix="/api/media", tags=["media"])


@router.get("")
async def list_media(
    media_type: str = Query(default="all", description="all|image|voice_note|document"),
    limit: int = Query(default=50, le=200),
    _: None = Depends(require_auth),
):
    settings = get_settings()
    if settings.demo_mode:
        items = DEMO_MEDIA
        if media_type != "all":
            items = [m for m in items if m["type"] == media_type]
        # Map demo media items to have thumbnail_url if type is image
        for item in items:
            if item["type"] == "image" and not item.get("thumbnail_url"):
                # Use a placeholder from standard online service in demo mode
                item["thumbnail_url"] = "https://picsum.photos/400/300?random=" + item["id"]
        return {"media": items[:limit], "total": len(items)}

    # Real implementation: query ChromaDB with type filter
    from ..lib import chroma
    
    collection = chroma.get_collection()
    kwargs = {"limit": limit, "include": ["metadatas", "documents"]}
    
    if media_type != "all":
        kwargs["where"] = {"message_type": media_type}
    else:
        # Fetch only items that are actually media files
        kwargs["where"] = {"message_type": {"$in": ["image", "voice_note", "document"]}}
        
    try:
        results = collection.get(**kwargs)
        ids = results.get("ids", [])
        metadatas = results.get("metadatas", [])
        
        items = []
        for i, doc_id in enumerate(ids):
            meta = metadatas[i] if i < len(metadatas) else {}
            m_type = meta.get("message_type", "text")
            
            drive_path = meta.get("media_drive_path", "")
            filename = Path(drive_path).name if drive_path else "file"
            
            # Map path to local api server route to display the image/media
            thumbnail_url = None
            if m_type == "image" and drive_path:
                thumbnail_url = f"/api/media/file?path={drive_path}"
                
            items.append({
                "id": doc_id,
                "type": m_type,
                "chat_name": meta.get("chat_name", ""),
                "sender": meta.get("sender", ""),
                "timestamp": meta.get("timestamp", ""),
                "filename": filename,
                "size_bytes": meta.get("size_bytes", 1024 * 100),  # fallback if missing
                "thumbnail_url": thumbnail_url,
            })
            
        # Sort items by timestamp descending
        items.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return {"media": items, "total": len(items)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ChromaDB error: {str(e)}")


@router.get("/file")
async def get_media_file(
    path: str,
    _: None = Depends(require_auth),
):
    """Serve a local media file to authenticated users."""
    import os

    file_path = Path(path)
    base_dir = Path("media").resolve()
    resolved_path = file_path.resolve()

    try:
        common = os.path.commonpath([str(base_dir), str(resolved_path)])
        if common != str(base_dir):
            raise HTTPException(status_code=403, detail="Access denied")
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")

    if not resolved_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
        
    if not resolved_path.is_file():
        raise HTTPException(status_code=400, detail="Invalid path")
        
    # Allow serving only if path is a file (and not a system path like /etc/passwd)
    # Since this is a personal app, check if suffix is a typical media/document type for safety
    allowed_suffixes = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".opus", ".ogg", ".mp3", ".wav", ".pdf", ".docx", ".xlsx", ".xls", ".txt"}
    if resolved_path.suffix.lower() not in allowed_suffixes:
        raise HTTPException(status_code=403, detail="File type not allowed")
        
    return FileResponse(resolved_path)
