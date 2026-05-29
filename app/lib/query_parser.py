"""Temporal query parser — extracts date filters and cleans queries before vector search."""
from __future__ import annotations
import asyncio
import json
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from loguru import logger
from .config import get_settings
from . import gemini as gemini_client


_SYSTEM_PROMPT = """\
You are a query parser for a WhatsApp message search engine.
Your job is to extract temporal intent from a user's search query and return a JSON object.

Rules:
1. Identify any time references in the query (e.g. "tonight", "yesterday", "last week",
   "this morning", "2 days ago", "הערב", "אתמול", "השבוע", "הבוקר").
2. Convert them to an absolute ISO 8601 date-time range (start_ts, end_ts).
3. Return a cleaned_query with temporal words removed (keep the semantic content).
4. If no temporal reference exists, return null for both timestamps.

Respond ONLY with a JSON object like:
{
  "has_temporal": true,
  "cleaned_query": "what did we talk about at dinner",
  "start_ts": "2026-05-29T18:00:00",
  "end_ts": "2026-05-29T23:59:59"
}

or if no temporal reference:
{
  "has_temporal": false,
  "cleaned_query": "<original query unchanged>",
  "start_ts": null,
  "end_ts": null
}
"""


def _local_now() -> datetime:
    """Return the current local datetime (system timezone)."""
    return datetime.now().astimezone()


async def parse_query(query: str) -> dict:
    """
    Parse a search query for temporal intent.

    Returns a dict with keys:
      - has_temporal (bool)
      - cleaned_query (str)  — query with temporal words stripped
      - start_ts (str | None) — ISO 8601 lower bound, inclusive
      - end_ts   (str | None) — ISO 8601 upper bound, inclusive
    """
    settings = get_settings()
    now = _local_now()
    now_str = now.strftime("%Y-%m-%dT%H:%M:%S")
    user_prompt = (
        f"Current local date and time: {now_str}\n"
        f"User query: {query}\n\n"
        "Parse the query and return JSON."
    )

    try:
        from google.genai import types
        from google import genai

        client = genai.Client(api_key=settings.gemini_api_key)
        config = types.GenerateContentConfig(
            system_instruction=_SYSTEM_PROMPT,
            # Use a fast / cheap model for parsing
            temperature=0,
        )
        response = await asyncio.to_thread(
            client.models.generate_content,
            model="gemini-2.5-flash",
            contents=user_prompt,
            config=config,
        )
        raw = response.text.strip()

        # Strip markdown code fences if present
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

        parsed = json.loads(raw)
        result = {
            "has_temporal": bool(parsed.get("has_temporal", False)),
            "cleaned_query": parsed.get("cleaned_query") or query,
            "start_ts": parsed.get("start_ts"),
            "end_ts": parsed.get("end_ts"),
        }
        if result["has_temporal"]:
            logger.info(
                f"Temporal filter detected: [{result['start_ts']} → {result['end_ts']}] "
                f"| cleaned: '{result['cleaned_query']}'"
            )
        return result

    except Exception as e:
        logger.warning(f"query_parser failed ({e}), falling back to no temporal filter")
        return {
            "has_temporal": False,
            "cleaned_query": query,
            "start_ts": None,
            "end_ts": None,
        }


def build_chroma_where(
    parsed: dict,
    chat_name: str | None = None,
) -> dict | None:
    """
    Combine a chat_name filter and an optional temporal range into a single
    ChromaDB `where` clause.

    ChromaDB supports `$gte` / `$lte` on string metadata fields using
    lexicographical ordering, which works correctly for ISO 8601 timestamps.
    """
    conditions: list[dict] = []

    if chat_name:
        conditions.append({"chat_name": chat_name})

    if parsed.get("has_temporal") and parsed.get("start_ts") and parsed.get("end_ts"):
        conditions.append({"timestamp": {"$gte": parsed["start_ts"]}})
        conditions.append({"timestamp": {"$lte": parsed["end_ts"]}})

    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}
