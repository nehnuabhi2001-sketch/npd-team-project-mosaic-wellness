from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional


class HistoryStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._lock = Lock()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS analyses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    generated_at TEXT NOT NULL,
                    trend_score INTEGER NOT NULL,
                    discussion_volume INTEGER NOT NULL,
                    opportunity_score REAL NOT NULL,
                    classification TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save(self, payload: Dict[str, Any]) -> int:
        with self._lock:
            with self._connect() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO analyses (
                        query,
                        generated_at,
                        trend_score,
                        discussion_volume,
                        opportunity_score,
                        classification,
                        payload_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        payload.get("query", ""),
                        payload.get("generated_at", ""),
                        int(payload.get("trend_score", 0)),
                        int(payload.get("discussion_volume", 0)),
                        float(payload.get("opportunity_score", {}).get("score", 0.0)),
                        str(payload.get("opportunity_score", {}).get("classification", "Weak")),
                        json.dumps(payload),
                    ),
                )
                conn.commit()
                return int(cursor.lastrowid)

    def recent(self, limit: int = 20) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(limit, 100))
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, query, generated_at, trend_score, discussion_volume,
                       opportunity_score, classification
                FROM analyses
                ORDER BY id DESC
                LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()

        items: List[Dict[str, Any]] = []
        for row in rows:
            items.append(
                {
                    "run_id": int(row["id"]),
                    "query": row["query"],
                    "generated_at": row["generated_at"],
                    "trend_score": int(row["trend_score"]),
                    "discussion_volume": int(row["discussion_volume"]),
                    "opportunity_score": float(row["opportunity_score"]),
                    "classification": row["classification"],
                }
            )
        return items

    def get(self, run_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM analyses WHERE id = ?",
                (run_id,),
            ).fetchone()

        if row is None:
            return None

        try:
            return json.loads(row["payload_json"])
        except (TypeError, ValueError):
            return None
