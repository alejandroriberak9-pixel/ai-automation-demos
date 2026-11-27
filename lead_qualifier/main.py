import logging
from pathlib import Path
from typing import Any
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from .config import DB_PATH, OPENAI_API_KEY
from .database import LeadDatabase
from .service import CRMWriteFailed, LeadService

logging.basicConfig(level=logging.INFO)
database = LeadDatabase(DB_PATH)
service = LeadService(database)
app = FastAPI(title="AI Lead Qualifier & CRM Sync",
              description="Personal portfolio demo. Local-first lead qualification with atomic SQLite CRM.",
              version="1.0.0")
STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.on_event("startup")
def startup() -> None:
    database.initialize()


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "scoring_mode": "openai-compatible" if OPENAI_API_KEY else "mock", "crm": "sqlite"}


@app.post("/api/leads")
async def create_lead(request: Request) -> JSONResponse:
    try:
        payload: Any = await request.json()
    except Exception:
        payload = {"_raw": (await request.body()).decode("utf-8", errors="replace")}
    n8n = request.headers.get("X-Retry-Managed-By") == "n8n"
    try:
        result = await service.process(payload, retries=0 if n8n else None, alert_failure=not n8n)
    except CRMWriteFailed as error:
        return JSONResponse(status_code=503, content={"status": "error", "detail": str(error), "attempts": error.attempts})
    return JSONResponse(status_code={"created": 201, "updated": 200, "review": 202}[result["status"]], content=result)


@app.get("/api/crm")
def crm() -> dict[str, Any]:
    return {"count": database.count("leads"), "counts": database.classification_counts(), "leads": database.list_leads()}


@app.get("/api/review")
def review() -> dict[str, Any]:
    return {"count": database.count("review_queue"), "items": database.list_review()}


@app.post("/api/alerts")
async def alert(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except Exception:
        body = {"payload": (await request.body()).decode("utf-8", errors="replace")}
    payload = body.get("payload", body) if isinstance(body, dict) else body
    workflow = body.get("workflow", "n8n lead workflow") if isinstance(body, dict) else "n8n lead workflow"
    detail = body.get("error", "CRM sync failed") if isinstance(body, dict) else "CRM sync failed"
    saved = database.log_alert(workflow, payload, str(detail))
    logging.error("CRM sync alert recorded: %s", saved["id"])
    return JSONResponse(status_code=202, content={"status": "alert-recorded", **saved})


@app.get("/api/alerts")
def alerts() -> dict[str, Any]:
    return {"items": database.list_alerts()}
