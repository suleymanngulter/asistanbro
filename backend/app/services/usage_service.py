"""SQLite-backed usage / cost tracking (ADR-006)."""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from app.paths import DATA_DIR
from app.providers.types import TokenUsage

DEFAULT_DB_PATH = DATA_DIR / "usage.sqlite"


class UsageService:
    """Thread-safe usage event store with WAL mode."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(
            str(self.db_path),
            check_same_thread=False,
        )
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS usage_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    provider TEXT,
                    model TEXT,
                    prompt_tokens INTEGER NOT NULL,
                    completion_tokens INTEGER NOT NULL,
                    cost_usd REAL NOT NULL,
                    cached INTEGER NOT NULL,
                    saved_cost_usd REAL NOT NULL DEFAULT 0,
                    estimated INTEGER NOT NULL DEFAULT 0,
                    latency_ms REAL,
                    request_id TEXT
                )
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_usage_ts ON usage_events(ts)"
            )
            self._conn.commit()

    def record(
        self,
        *,
        provider: Optional[str],
        model: Optional[str],
        usage: TokenUsage,
        cost_usd: float,
        cached: bool,
        saved_cost_usd: float = 0.0,
        estimated: bool = False,
        latency_ms: Optional[float] = None,
        request_id: Optional[str] = None,
    ) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO usage_events (
                    ts, provider, model, prompt_tokens, completion_tokens,
                    cost_usd, cached, saved_cost_usd, estimated,
                    latency_ms, request_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ts,
                    provider,
                    model,
                    usage.prompt_tokens,
                    usage.completion_tokens,
                    float(cost_usd),
                    1 if cached else 0,
                    float(saved_cost_usd),
                    1 if estimated else 0,
                    latency_ms,
                    request_id,
                ),
            )
            self._conn.commit()

    def summarize(self, since_iso: Optional[str] = None) -> Dict[str, Any]:
        sql = """
            SELECT
                COUNT(*) AS calls,
                COALESCE(SUM(cost_usd), 0) AS total_cost_usd,
                COALESCE(SUM(saved_cost_usd), 0) AS total_saved_usd,
                COALESCE(SUM(cached), 0) AS cache_hits,
                COALESCE(SUM(estimated), 0) AS estimated_calls
            FROM usage_events
        """
        params: tuple = ()
        if since_iso:
            sql += " WHERE ts >= ?"
            params = (since_iso,)

        with self._lock:
            row = self._conn.execute(sql, params).fetchone()

        return {
            "total_cost_usd": float(row["total_cost_usd"] or 0),
            "total_saved_usd": float(row["total_saved_usd"] or 0),
            "calls": int(row["calls"] or 0),
            "cache_hits": int(row["cache_hits"] or 0),
            "estimated_calls": int(row["estimated_calls"] or 0),
        }

    def close(self) -> None:
        with self._lock:
            self._conn.close()
