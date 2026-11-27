import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from .schemas import NormalizedLead
from .scoring import Qualification


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class IdentityCollision(Exception):
    """Email and phone match different CRM records."""


class LeadDatabase:
    def __init__(self, path: Path | str):
        self.path = Path(path)

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.path, timeout=5)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        return con

    @contextmanager
    def session(self) -> Iterator[sqlite3.Connection]:
        con = self.connect()
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def initialize(self) -> None:
        with self.session() as con:
            con.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS leads(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
                    email TEXT UNIQUE, phone TEXT UNIQUE, message TEXT NOT NULL, source TEXT NOT NULL,
                    score INTEGER NOT NULL CHECK(score BETWEEN 0 AND 100),
                    classification TEXT NOT NULL CHECK(classification IN ('hot','warm','cold')),
                    reason TEXT NOT NULL, scoring_mode TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS review_queue(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL, issues TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS error_alerts(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, workflow TEXT NOT NULL, payload TEXT NOT NULL,
                    error TEXT NOT NULL, created_at TEXT NOT NULL
                );
            """)

    def upsert(self, lead: NormalizedLead, score: Qualification) -> tuple[dict[str, Any], bool]:
        con = self.connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            found: dict[int, sqlite3.Row] = {}
            if lead.email:
                row = con.execute("SELECT * FROM leads WHERE email=?", (lead.email,)).fetchone()
                if row:
                    found[row["id"]] = row
            if lead.phone:
                row = con.execute("SELECT * FROM leads WHERE phone=?", (lead.phone,)).fetchone()
                if row:
                    found[row["id"]] = row
            if len(found) > 1:
                raise IdentityCollision("Email and phone match different CRM records.")
            now = utc_now()
            is_new = not found
            if is_new:
                cur = con.execute(
                    """INSERT INTO leads(name,email,phone,message,source,score,classification,reason,scoring_mode,created_at,updated_at)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                    (lead.name, lead.email, lead.phone, lead.message, lead.source, score.score,
                     score.classification, score.reason, score.mode, now, now),
                )
                lead_id = cur.lastrowid
            else:
                old = next(iter(found.values()))
                lead_id = old["id"]
                con.execute(
                    """UPDATE leads SET name=?,email=?,phone=?,message=?,source=?,score=?,classification=?,
                    reason=?,scoring_mode=?,updated_at=? WHERE id=?""",
                    (lead.name or old["name"], lead.email or old["email"], lead.phone or old["phone"],
                     lead.message, lead.source, score.score, score.classification, score.reason, score.mode, now, lead_id),
                )
            saved = dict(con.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone())
            con.commit()
            return saved, is_new
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def add_to_review(self, payload: Any, issues: list[str]) -> dict[str, Any]:
        now = utc_now()
        with self.session() as con:
            cur = con.execute("INSERT INTO review_queue(payload,issues,created_at) VALUES(?,?,?)",
                              (json.dumps(payload, ensure_ascii=False, default=str), json.dumps(issues), now))
            return {"id": cur.lastrowid, "issues": issues, "created_at": now}

    def list_leads(self, limit: int = 100) -> list[dict[str, Any]]:
        with self.session() as con:
            rows = con.execute("SELECT * FROM leads ORDER BY updated_at DESC,id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(row) for row in rows]

    def list_review(self, limit: int = 100) -> list[dict[str, Any]]:
        with self.session() as con:
            rows = con.execute("SELECT * FROM review_queue ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{**dict(row), "payload": json.loads(row["payload"]), "issues": json.loads(row["issues"])} for row in rows]

    def log_alert(self, workflow: str, payload: Any, error: str) -> dict[str, Any]:
        now = utc_now()
        with self.session() as con:
            cur = con.execute("INSERT INTO error_alerts(workflow,payload,error,created_at) VALUES(?,?,?,?)",
                              (workflow[:160], json.dumps(payload, ensure_ascii=False, default=str), error[:1000], now))
            return {"id": cur.lastrowid, "created_at": now}

    def list_alerts(self) -> list[dict[str, Any]]:
        with self.session() as con:
            rows = con.execute("SELECT * FROM error_alerts ORDER BY id DESC LIMIT 100").fetchall()
        return [{**dict(row), "payload": json.loads(row["payload"])} for row in rows]

    def count(self, table: str) -> int:
        if table not in {"leads", "review_queue"}:
            raise ValueError("Unsupported table")
        with self.session() as con:
            return int(con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])

    def classification_counts(self) -> dict[str, int]:
        with self.session() as con:
            rows = con.execute("SELECT classification,COUNT(*) AS total FROM leads GROUP BY classification").fetchall()
        result = {"hot": 0, "warm": 0, "cold": 0}
        result.update({row["classification"]: row["total"] for row in rows})
        return result
