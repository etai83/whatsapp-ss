"""Mock data used when DEMO_MODE=true."""
from datetime import datetime, timedelta
import random

_now = datetime.now()

DEMO_SEARCH_RESULTS = [
    {
        "id": "r1",
        "type": "text",
        "chat_name": "Family Group",
        "chat_type": "group",
        "sender": "Mom",
        "timestamp": (_now - timedelta(days=2, hours=3)).isoformat(),
        "text": "Don't forget we're meeting at the restaurant on Friday at 7pm! I already made the reservation 🍽️",
        "score": 0.94,
        "context": [
            {"sender": "Dad", "text": "Sounds great, I'll be there!"},
            {"sender": "You", "text": "Friday works for me 👍"},
        ],
    },
    {
        "id": "r2",
        "type": "image",
        "chat_name": "Work Team",
        "chat_type": "group",
        "sender": "Yael",
        "timestamp": (_now - timedelta(days=5)).isoformat(),
        "text": "Menu from the conference dinner",
        "media_url": None,
        "score": 0.87,
        "context": [],
    },
    {
        "id": "r3",
        "type": "text",
        "chat_name": "Avi",
        "chat_type": "individual",
        "sender": "Avi",
        "timestamp": (_now - timedelta(days=1, hours=6)).isoformat(),
        "text": "Can we push the dinner to Saturday instead? Something came up on Friday evening.",
        "score": 0.81,
        "context": [],
    },
]

DEMO_AI_ANSWER = (
    "Based on your WhatsApp conversations, there are **3 upcoming dinner plans** in your messages:\n\n"
    "• **Family Group**: Mom booked a restaurant for Friday at 7pm.\n"
    "• **Work Team**: There is a conference dinner scheduled.\n"
    "• **Avi**: Avi suggested moving your dinner to Saturday.\n\n"
    "You may want to confirm which Friday dinner is still happening!"
)

DEMO_HISTORY = [
    {
        "id": "h1",
        "query": "restaurant reservations this week",
        "type": "text",
        "timestamp": _now.replace(hour=10, minute=42).isoformat(),
        "result_count": 42,
        "image_count": 3,
    },
    {
        "id": "h2",
        "query": "flight tickets to London",
        "type": "text",
        "timestamp": _now.replace(hour=9, minute=15).isoformat(),
        "result_count": 8,
        "image_count": 1,
    },
    {
        "id": "h3",
        "query": "birthday party photos",
        "type": "image",
        "timestamp": (_now - timedelta(days=1)).replace(hour=16, minute=30).isoformat(),
        "result_count": 28,
        "image_count": 22,
    },
    {
        "id": "h4",
        "query": "project deadline documents",
        "type": "text",
        "timestamp": (_now - timedelta(days=1)).replace(hour=11, minute=0).isoformat(),
        "result_count": 15,
        "image_count": 0,
    },
    {
        "id": "h5",
        "query": "dentist appointment",
        "type": "text",
        "timestamp": (_now - timedelta(days=2)).replace(hour=14, minute=22).isoformat(),
        "result_count": 6,
        "image_count": 0,
    },
]

DEMO_MEDIA = [
    {
        "id": "m1",
        "type": "image",
        "chat_name": "Family Group",
        "sender": "Mom",
        "timestamp": (_now - timedelta(days=2)).isoformat(),
        "filename": "IMG_20250525_182341.jpg",
        "size_bytes": 2_400_000,
        "thumbnail_url": None,
    },
    {
        "id": "m2",
        "type": "document",
        "chat_name": "Work Team",
        "sender": "Noa",
        "timestamp": (_now - timedelta(days=5)).isoformat(),
        "filename": "Q3_Report_Final.pdf",
        "size_bytes": 2_500_000,
        "thumbnail_url": None,
    },
    {
        "id": "m3",
        "type": "image",
        "chat_name": "Avi",
        "sender": "Avi",
        "timestamp": (_now - timedelta(days=7)).isoformat(),
        "filename": "Screenshot_20250520.png",
        "size_bytes": 890_000,
        "thumbnail_url": None,
    },
    {
        "id": "m4",
        "type": "voice_note",
        "chat_name": "Family Group",
        "sender": "Dad",
        "timestamp": (_now - timedelta(days=3)).isoformat(),
        "filename": "PTT-20250524.opus",
        "size_bytes": 45_000,
        "thumbnail_url": None,
    },
    {
        "id": "m5",
        "type": "image",
        "chat_name": "Work Team",
        "sender": "Yael",
        "timestamp": (_now - timedelta(days=10)).isoformat(),
        "filename": "conference_menu.jpg",
        "size_bytes": 1_200_000,
        "thumbnail_url": None,
    },
]

DEMO_SYNC_STATUS = {
    "last_sync": (_now - timedelta(hours=6)).isoformat(),
    "status": "success",
    "messages_processed": 247,
    "media_downloaded": 18,
    "errors": 0,
    "duration_seconds": 142,
    "next_sync": (_now + timedelta(hours=18)).isoformat(),
    "chroma_size_mb": 48.3,
}

DEMO_SETTINGS = {
    "llm_backend": "gemini",
    "ollama_model": "gemma3:12b",
    "ollama_base_url": "http://localhost:11434",
    "drive_sync_enabled": True,
    "drive_folder_id": "demo-folder-id",
    "sync_hour": 2,
    "sync_minute": 0,
    "include_groups": True,
    "include_individuals": True,
    "dark_mode": False,
}

DEMO_CHATS = [
    {
        "name": "LangTalks Community 2",
        "type": "group",
        "message_count": 12,
        "media_count": 0,
        "error_count": 1,
        "messages": [
            {
                "type": "text",
                "sender": "249460340863070@lid",
                "body": "אני מכין עכשיו כל מיני הרצאות ארגוניות ויש לי כמה פרוייקטים בקלוד שאני שופך אליהם מידע שאני אוסף ואוהב ואז מריץ תהליך חשיבה וחקירה שבסוף מתורגם למצגת.",
                "timestamp": "2026-05-28T05:45:23.000Z"
            },
            {
                "type": "text",
                "sender": "249460340863070@lid",
                "body": "בדיוק קראת את הכתבה הזו- אולי גם תיתן לך כיוון (זה בשימוש באפליקציה אבל יש פה תהליך אייגנטי שליווה את הכתיבה)\n\nhttps://www.geektime.co.il/geektime-code-2026-agentic-workflows/",
                "timestamp": "2026-05-28T05:44:16.000Z"
            },
            {
                "type": "text",
                "sender": "249460340863070@lid",
                "body": "בגדול תסתכל על מה שפיטר שיתף זה די הכיוון.\nהמטרה הייתה להכין מצגות HTML שלקוד קל לו מאוד לייצר ולערוך אותן.\n\nיצרתי ברנד ודיזיין סיסטמס שהוא שואב אותם ומייצר את הכל כדי שיתאים לסגנונו העיצובי של החברה/המוצג.\n\nבנוסף חיברנו אותו להרבה מקורות מידע בארגון כך שאתה יכול לתשאל כל מיני מערכות והוא שולף את המידע, כותב ומכין את המצגת.",
                "timestamp": "2026-05-28T05:42:23.000Z"
            },
            {
                "type": "revoked",
                "sender": "83910960656634@lid",
                "body": "",
                "timestamp": "2026-05-28T05:20:22.000Z"
            }
        ]
    },
    {
        "name": "Adiel Cahana, Cellebrite",
        "type": "individual",
        "message_count": 2,
        "media_count": 0,
        "error_count": 0,
        "messages": [
            {
                "type": "text",
                "sender": "Adiel Cahana, Cellebrite",
                "body": "תרגישו טוב",
                "timestamp": "2026-05-28T06:56:05.000Z"
            },
            {
                "type": "text",
                "sender": "You",
                "body": "בוקר טוב. אישתי והבן שלי לא מרגישים טוב. לוקח יום מחלה",
                "timestamp": "2026-05-28T06:21:33.000Z"
            }
        ]
    },
    {
        "name": "פורצי הורמוז",
        "type": "group",
        "message_count": 2,
        "media_count": 1,
        "error_count": 0,
        "messages": [
            {
                "type": "text",
                "sender": "Guy",
                "body": "הולי שיט אמיר 😱",
                "timestamp": "2026-05-27T22:52:11.000Z"
            },
            {
                "type": "image",
                "sender": "Guy",
                "body": "",
                "timestamp": "2026-05-27T22:51:53.000Z",
                "media_path": "media/3A7BA62F72632F460CBD.jpg"
            }
        ]
    },
    {
        "name": "Family Group",
        "type": "group",
        "message_count": 4,
        "media_count": 2,
        "error_count": 1,
        "messages": [
            {
                "type": "voice_note",
                "sender": "Dad",
                "body": "",
                "timestamp": "2026-05-25T18:25:00.000Z",
                "media_path": "media/PTT-20250524.opus"
            },
            {
                "type": "image",
                "sender": "Mom",
                "body": "Look at this delicious dinner!",
                "timestamp": "2026-05-25T18:23:41.000Z",
                "media_path": "media/nonexistent_file.jpg"
            },
            {
                "type": "text",
                "sender": "You",
                "body": "What are we having?",
                "timestamp": "2026-05-25T18:20:00.000Z"
            },
            {
                "type": "text",
                "sender": "Mom",
                "body": "Hey everyone, restaurant reservation confirmed for Friday!",
                "timestamp": "2026-05-25T18:15:00.000Z"
            }
        ]
    }
]

