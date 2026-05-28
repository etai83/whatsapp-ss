"""Chats browsing endpoints."""
import json
from pathlib import Path
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from ..lib.auth import require_auth
from ..lib.config import get_settings
from ..lib.demo_data import DEMO_CHATS

router = APIRouter(prefix="/api/chats", tags=["chats"])


@router.get("")
async def get_chats(_: None = Depends(require_auth)):
    settings = get_settings()
    if settings.demo_mode:
        return {"chats": DEMO_CHATS, "total": len(DEMO_CHATS)}

    # Real implementation: merge all export files to construct complete chat histories
    chats_map = {}

    candidates = []
    
    # Check default export files first
    for name in ["whatsapp_export.processed.json", "whatsapp_export.json"]:
        p = Path(name)
        if p.exists():
            candidates.append(p)
            
    # Then check archived exports
    exports_dir = Path("./exports")
    if exports_dir.exists() and exports_dir.is_dir():
        archived = sorted(exports_dir.glob("whatsapp_export_*.json"))
        # We extend the list; order doesn't strictly matter for merging, but reading 
        # older files first, then newer files ensures newer data replaces older if any overlap
        candidates.extend(archived)

    for p in candidates:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            for chat in data.get("chats", []):
                name = chat.get("name", "Unknown")
                chat_type = chat.get("type", "group")
                if name not in chats_map:
                    chats_map[name] = {
                        "name": name,
                        "type": chat_type,
                        "messages": []
                    }
                chats_map[name]["messages"].extend(chat.get("messages", []))
        except Exception:
            pass

    processed_chats = []
    
    for name, chat in chats_map.items():
        # Deduplicate messages by (timestamp, sender, body)
        seen = set()
        deduped = []
        for msg in chat["messages"]:
            body = msg.get("body") or msg.get("caption") or ""
            key = (msg.get("timestamp", ""), msg.get("sender", ""), body)
            if key not in seen:
                seen.add(key)
                deduped.append(msg)
                
        # Sort messages descending by timestamp
        # Handle cases where timestamp might be empty/null/missing
        def get_ts(m):
            return m.get("timestamp") or ""
        deduped.sort(key=get_ts, reverse=True)
        
        # Calculate statistics
        message_count = len(deduped)
        media_count = 0
        error_count = 0
        formatted_messages = []
        
        for msg in deduped:
            msg_type = msg.get("type", "text")
            body = msg.get("body") or msg.get("caption") or ""
            sender = msg.get("sender") or "Unknown"
            ts = msg.get("timestamp") or ""
            media_path = msg.get("media_path")
            
            is_media = msg_type in ("image", "audio", "ptt", "voice_note", "document")
            has_error = False
            media_url = None
            
            if is_media:
                media_count += 1
                if media_path:
                    local_p = Path(media_path)
                    if local_p.exists():
                        media_url = f"/api/media/file?path={media_path}"
                    else:
                        has_error = True
                else:
                    has_error = True
            elif msg_type == "revoked":
                has_error = True
                
            if has_error:
                error_count += 1
                
            formatted_messages.append({
                "type": msg_type,
                "sender": sender,
                "body": body,
                "timestamp": ts,
                "media_url": media_url,
                "error": has_error
            })
            
        # Only return the last 100 messages for each chat to keep response size manageable
        processed_chats.append({
            "name": name,
            "type": chat["type"],
            "message_count": message_count,
            "media_count": media_count,
            "error_count": error_count,
            "messages": formatted_messages[:100]
        })
        
    # Sort chats by the timestamp of their latest message descending
    def get_latest_chat_ts(c):
        if c["messages"]:
            return c["messages"][0].get("timestamp") or ""
        return ""
    processed_chats.sort(key=get_latest_chat_ts, reverse=True)
    
    return {"chats": processed_chats, "total": len(processed_chats)}
