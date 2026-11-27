import json
import logging
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .chat import format_chat_result
from .config import DB_PATH, FAQ_PATH, OPENAI_API_KEY
from .database import SupportDatabase

logging.basicConfig(level=logging.INFO)
database = SupportDatabase(DB_PATH)
app = FastAPI(
    title="Pageclerk — Landing + AI Support Chat",
    description="Fictional portfolio demo: FAQ-grounded support chat with local hand-off logging.",
    version="1.0.0",
)
BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


@app.on_event("startup")
def startup() -> None:
    database.initialize()


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "chat_mode": "openai-compatible" if OPENAI_API_KEY else "mock"}


def read_faqs() -> list[dict[str, Any]]:
    try:
        contents = json.loads(FAQ_PATH.read_text(encoding="utf-8"))
        faqs = contents["faqs"]
        if not isinstance(faqs, list):
            raise ValueError("faqs must be a list")
        return faqs
    except (OSError, json.JSONDecodeError, KeyError, ValueError) as error:
        logging.exception("The Pageclerk FAQ file could not be read")
        raise HTTPException(status_code=500, detail="The local FAQ knowledge base is unavailable.") from error


@app.post("/api/chat")
async def chat(request: Request) -> dict[str, Any]:
    try:
        payload = await request.json()
    except Exception as error:
        raise HTTPException(status_code=400, detail="Send a JSON body with a question.") from error
    question = str(payload.get("question", "")).strip() if isinstance(payload, dict) else ""
    if not question:
        raise HTTPException(status_code=400, detail="Type a question to get started.")
    if len(question) > 2000:
        raise HTTPException(status_code=413, detail="Questions are limited to 2,000 characters.")

    result = format_chat_result(question, read_faqs())
    if result["unanswered_logged"]:
        database.log_unanswered(question, result["confidence"])
    return result


@app.get("/api/unanswered")
def unanswered() -> dict[str, Any]:
    items = database.list_unanswered()
    return {"count": len(items), "items": items}
