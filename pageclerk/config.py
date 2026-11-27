import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("PAGECLERK_DB_PATH", ROOT / "data" / "pageclerk.sqlite3"))
FAQ_PATH = Path(os.getenv("PAGECLERK_FAQ_PATH", ROOT / "pageclerk" / "knowledge_base.json"))
SUPPORT_EMAIL = os.getenv("PAGECLERK_SUPPORT_EMAIL", "hello@example.com")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

