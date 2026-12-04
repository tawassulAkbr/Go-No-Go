"""Append-only JSONL traces plus a small SQLite run index on the AgenticOps PVC."""

import json
import os
import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import TraceRecord


class TraceStore:
    def __init__(self, root: str | Path | None = None):
        # Kubernetes supplies AGENTOPS_DATA_DIR for the persistent volume. Keep
        # imports and local/CI runs writable when no deployment path is set.
        self.root = Path(root or os.getenv("AGENTOPS_DATA_DIR", "/tmp/agentops"))
        self.trace_dir = self.root / "traces"
        self.drift_dir = self.root / "drift"
        self.db_path = self.root / "agentops.sqlite3"
        self.lock = threading.RLock()
        self.initialize()

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def initialize(self) -> None:
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        self.drift_dir.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS trace_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                step_id INTEGER NOT NULL,
                record TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""")
            db.execute(
                "CREATE INDEX IF NOT EXISTS trace_events_run ON trace_events(run_id, id)"
            )
            db.execute("""CREATE TABLE IF NOT EXISTS traces_index (
                run_id TEXT PRIMARY KEY,
                cost REAL NOT NULL DEFAULT 0,
                latency REAL NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'running',
                steps INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS drift_reports (
                report_date TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS drift_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_date TEXT NOT NULL,
                run_id TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""")
            # Carry forward the last daily report from installations created
            # before per-ingestion history was introduced.
            db.execute("""INSERT INTO drift_runs(report_date,run_id,body,created_at)
                SELECT report_date,run_id,body,created_at FROM drift_reports old
                WHERE NOT EXISTS (SELECT 1 FROM drift_runs history
                    WHERE history.report_date=old.report_date AND history.run_id=old.run_id)
            """)

    @staticmethod
    def safe_run_id(run_id: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", run_id):
            raise ValueError("invalid run_id")
        return run_id

    def append(self, records: list[TraceRecord]) -> int:
        if not records:
            return 0
        normalized = [record.model_dump(mode="json") for record in records]
        now = datetime.now(timezone.utc).isoformat()
        with self.lock, self.connect() as db:
            for record, body in zip(records, normalized, strict=True):
                run_id = self.safe_run_id(record.run_id)
                line = json.dumps(body, sort_keys=True, separators=(",", ":"))
                with (self.trace_dir / f"{run_id}.jsonl").open(
                    "a", encoding="utf-8"
                ) as output:
                    output.write(line + "\n")
                db.execute(
                    "INSERT INTO trace_events(run_id, step_id, record, created_at) VALUES(?,?,?,?)",
                    (run_id, record.step_id, line, now),
                )
                status = "failed" if record.error else "running"
                if record.step in {"done", "verdict", "card"}:
                    status = "complete"
                db.execute(
                    """INSERT INTO traces_index(run_id,cost,latency,status,steps,updated_at)
                    VALUES(?,?,?,?,1,?) ON CONFLICT(run_id) DO UPDATE SET
                    cost=cost+excluded.cost, latency=latency+excluded.latency,
                    status=CASE WHEN traces_index.status='failed' OR excluded.status='failed' THEN 'failed'
                        WHEN excluded.status='complete' THEN 'complete' ELSE traces_index.status END,
                    steps=steps+1, updated_at=excluded.updated_at""",
                    (run_id, record.cost_usd, record.latency_ms, status, now),
                )
        return len(records)

    def trace(self, run_id: str) -> list[dict[str, Any]]:
        run_id = self.safe_run_id(run_id)
        with self.connect() as db:
            rows = db.execute(
                "SELECT record FROM trace_events WHERE run_id=? ORDER BY id", (run_id,)
            ).fetchall()
        return [json.loads(row["record"]) for row in rows]

    def traces_since(self, timestamp: str | None) -> list[dict[str, Any]]:
        with self.connect() as db:
            if timestamp is None:
                rows = db.execute(
                    "SELECT record FROM trace_events ORDER BY id"
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT record FROM trace_events WHERE created_at>? ORDER BY id",
                    (timestamp,),
                ).fetchall()
        return [json.loads(row["record"]) for row in rows]

    def runs(self, limit: int = 100) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT * FROM traces_index ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

    def index(self, run_id: str) -> dict[str, Any] | None:
        run_id = self.safe_run_id(run_id)
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM traces_index WHERE run_id=?", (run_id,)
            ).fetchone()
        return dict(row) if row else None

    def write_drift(self, report: dict[str, Any]) -> dict[str, Any]:
        report_date = report["date"]
        run_id = self.safe_run_id(report["run_id"])
        body = json.dumps(report, sort_keys=True, separators=(",", ":"))
        now = datetime.now(timezone.utc).isoformat()
        with self.lock, self.connect() as db:
            db.execute(
                "INSERT INTO drift_runs(report_date,run_id,body,created_at) VALUES(?,?,?,?)",
                (report_date, run_id, body, now),
            )
            db.execute(
                "INSERT INTO drift_reports(report_date,run_id,body,created_at) VALUES(?,?,?,?) "
                "ON CONFLICT(report_date) DO UPDATE SET run_id=excluded.run_id,body=excluded.body,created_at=excluded.created_at",
                (report_date, run_id, body, now),
            )
            for path in (
                self.drift_dir / f"{report_date}-{run_id}.json",
                self.drift_dir / f"{report_date}.json",
            ):
                temporary = path.with_suffix(".json.tmp")
                temporary.write_text(
                    json.dumps(report, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                temporary.replace(path)
        return report

    def latest_drift(self) -> dict[str, Any] | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT body FROM drift_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return json.loads(row["body"]) if row else None

    def previous_drift(self, report_date: str) -> dict[str, Any] | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT body FROM drift_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return json.loads(row["body"]) if row else None
