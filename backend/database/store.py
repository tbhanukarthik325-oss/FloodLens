from __future__ import annotations

import os
import hashlib
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("FLOODLENS_DATA_DIR", ROOT / "data"))
DB_PATH = DATA_DIR / "floodlens.sqlite3"


def _connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db() -> None:
    with closing(_connect()) as connection, connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                zone_id TEXT NOT NULL,
                issue_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                details TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Received',
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS reports_created_at_idx ON reports(created_at DESC)"
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS sessions_user_id_idx ON sessions(user_id)"
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS alert_preferences (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                zone_id TEXT NOT NULL,
                rain_enabled INTEGER NOT NULL DEFAULT 1,
                heat_enabled INTEGER NOT NULL DEFAULT 1,
                rain_threshold_mm_6h REAL NOT NULL DEFAULT 25,
                heat_threshold_c REAL NOT NULL DEFAULT 40
            )
            """
        )


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_user(
    *, email: str, display_name: str, password_hash: str, zone_id: str
) -> dict[str, Any] | None:
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        with closing(_connect()) as connection, connection:
            cursor = connection.execute(
                "INSERT INTO users (email, display_name, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (email, display_name, password_hash, created_at),
            )
            user_id = int(cursor.lastrowid)
            connection.execute(
                "INSERT INTO alert_preferences (user_id, zone_id) VALUES (?, ?)",
                (user_id, zone_id),
            )
            return _profile(connection, user_id)
    except sqlite3.IntegrityError:
        return None


def find_user_by_email(email: str) -> dict[str, Any] | None:
    with closing(_connect()) as connection:
        row = connection.execute(
            "SELECT id, email, display_name, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    return dict(row) if row else None


def _profile(connection: sqlite3.Connection, user_id: int) -> dict[str, Any] | None:
    row = connection.execute(
        """
        SELECT u.id, u.email, u.display_name, u.created_at,
               p.zone_id, p.rain_enabled, p.heat_enabled,
               p.rain_threshold_mm_6h, p.heat_threshold_c
        FROM users u JOIN alert_preferences p ON p.user_id = u.id
        WHERE u.id = ?
        """,
        (user_id,),
    ).fetchone()
    if row is None:
        return None
    result = dict(row)
    result["alerts"] = {
        "zone_id": result.pop("zone_id"),
        "rain_enabled": bool(result.pop("rain_enabled")),
        "heat_enabled": bool(result.pop("heat_enabled")),
        "rain_threshold_mm_6h": result.pop("rain_threshold_mm_6h"),
        "heat_threshold_c": result.pop("heat_threshold_c"),
    }
    return result


def get_user_profile(user_id: int) -> dict[str, Any] | None:
    with closing(_connect()) as connection:
        return _profile(connection, user_id)


def create_session(user_id: int, token: str, days: int = 30) -> None:
    now = datetime.now(timezone.utc)
    with closing(_connect()) as connection, connection:
        connection.execute("DELETE FROM sessions WHERE expires_at < ?", (now.isoformat(),))
        connection.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (
                _token_hash(token),
                user_id,
                (now + timedelta(days=days)).isoformat(timespec="seconds"),
                now.isoformat(timespec="seconds"),
            ),
        )


def get_session_user(token: str) -> dict[str, Any] | None:
    now = datetime.now(timezone.utc).isoformat()
    with closing(_connect()) as connection:
        row = connection.execute(
            "SELECT user_id FROM sessions WHERE token_hash = ? AND expires_at > ?",
            (_token_hash(token), now),
        ).fetchone()
        return _profile(connection, int(row["user_id"])) if row else None


def delete_session(token: str) -> None:
    with closing(_connect()) as connection, connection:
        connection.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))


def update_alert_preferences(
    *, user_id: int, zone_id: str, rain_enabled: bool, heat_enabled: bool,
    rain_threshold_mm_6h: float, heat_threshold_c: float
) -> dict[str, Any] | None:
    with closing(_connect()) as connection, connection:
        connection.execute(
            """
            UPDATE alert_preferences
            SET zone_id = ?, rain_enabled = ?, heat_enabled = ?,
                rain_threshold_mm_6h = ?, heat_threshold_c = ?
            WHERE user_id = ?
            """,
            (zone_id, int(rain_enabled), int(heat_enabled), rain_threshold_mm_6h, heat_threshold_c, user_id),
        )
        return _profile(connection, user_id)


def create_report(
    *, zone_id: str, issue_type: str, severity: str, details: str
) -> dict[str, Any]:
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(_connect()) as connection, connection:
        cursor = connection.execute(
            """
            INSERT INTO reports (zone_id, issue_type, severity, details, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (zone_id, issue_type, severity, details, created_at),
        )
        report_id = cursor.lastrowid
    return {
        "id": report_id,
        "zone_id": zone_id,
        "issue_type": issue_type,
        "severity": severity,
        "details": details,
        "status": "Received",
        "created_at": created_at,
    }


def list_reports(limit: int = 30) -> list[dict[str, Any]]:
    with closing(_connect()) as connection, connection:
        rows = connection.execute(
            """
            SELECT id, zone_id, issue_type, severity, details, status, created_at
            FROM reports ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def update_report_status(report_id: int, status: str) -> dict[str, Any] | None:
    with closing(_connect()) as connection, connection:
        cursor = connection.execute(
            "UPDATE reports SET status = ? WHERE id = ?", (status, report_id)
        )
        if cursor.rowcount == 0:
            return None
        row = connection.execute(
            """
            SELECT id, zone_id, issue_type, severity, details, status, created_at
            FROM reports WHERE id = ?
            """,
            (report_id,),
        ).fetchone()
    return dict(row) if row else None
