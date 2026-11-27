import asyncio
import logging
import sqlite3
from collections.abc import Callable
from typing import Any
from .config import MAX_RETRIES
from .database import IdentityCollision, LeadDatabase
from .schemas import normalize_lead
from .scoring import Qualification, llm_score

logger = logging.getLogger(__name__)


class CRMWriteFailed(Exception):
    def __init__(self, message: str, attempts: int):
        super().__init__(message)
        self.attempts = attempts


class LeadService:
    def __init__(self, database: LeadDatabase, scorer: Callable = llm_score,
                 retry_delay: Callable = asyncio.sleep, retries: int = MAX_RETRIES):
        self.database, self.scorer = database, scorer
        self.retry_delay, self.retries = retry_delay, retries

    async def process(self, payload: Any, retries: int | None = None, alert_failure: bool = True) -> dict[str, Any]:
        lead, issues = normalize_lead(payload)
        if not lead:
            return {"status": "review", "review": self.database.add_to_review(payload, issues)}
        qualification: Qualification = self.scorer(lead)
        retry_limit = self.retries if retries is None else max(0, retries)
        for attempt in range(retry_limit + 1):
            try:
                record, is_new = self.database.upsert(lead, qualification)
                return {"status": "created" if is_new else "updated", "lead": record,
                        "qualification": qualification.as_dict()}
            except IdentityCollision as error:
                return {"status": "review", "review": self.database.add_to_review(payload, [str(error)])}
            except sqlite3.IntegrityError as error:
                return {"status": "review", "review": self.database.add_to_review(payload, [f"CRM identity conflict: {error}"])}
            except Exception as error:
                if attempt >= retry_limit:
                    message = f"CRM write failed after {attempt + 1} attempts: {error}"
                    if alert_failure:
                        try:
                            self.database.log_alert("AI Lead Qualifier & CRM Sync", payload, message)
                        except Exception:
                            logger.exception("Could not persist CRM error alert")
                    raise CRMWriteFailed(message, attempt + 1) from error
                await self.retry_delay(0.05 * (2 ** attempt))
        raise AssertionError("unreachable")
