import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


class SupportDatabase:
    def __init__(self, path: Path | str):
        self.path = Path(path)

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def session(self) -> Iterator[sqlite3.Connection]:
        connection = self.connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.session() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS unanswered_questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    question TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    created_at TEXT NOT NULL
                )"""
            )

    def log_unanswered(self, question: str, confidence: float) -> None:
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.session() as connection:
            connection.execute(
                "INSERT INTO unanswered_questions(question,confidence,created_at) VALUES(?,?,?)",
                (question[:2000], confidence, created_at),
            )

    def list_unanswered(self, limit: int = 100) -> list[dict[str, object]]:
        with self.session() as connection:
            rows = connection.execute(
                "SELECT id,question,confidence,created_at FROM unanswered_questions ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]
