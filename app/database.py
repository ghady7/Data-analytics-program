"""SQLite persistence for challenge progress, independence metrics, tests, and settings."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "progress.db"

INDEPENDENCE_RANK = {
    "solo": 4,
    "hint1": 3,
    "hint2": 2,
    "solution": 1,
    "none": 0,
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS challenge_progress (
                challenge_id TEXT PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'not_started',
                best_independence TEXT NOT NULL DEFAULT 'none',
                max_hint_used INTEGER NOT NULL DEFAULT 0,
                attempts INTEGER NOT NULL DEFAULT 0,
                last_code TEXT DEFAULT '',
                completed_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS test_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                test_id TEXT NOT NULL,
                score_pct REAL NOT NULL,
                passed_count INTEGER NOT NULL,
                total_count INTEGER NOT NULL,
                duration_sec INTEGER NOT NULL DEFAULT 0,
                details_json TEXT NOT NULL,
                completed_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        conn.commit()


@contextmanager
def get_conn():
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _hint_to_independence(max_hint: int) -> str:
    if max_hint <= 0:
        return "solo"
    if max_hint == 1:
        return "hint1"
    if max_hint == 2:
        return "hint2"
    return "solution"


def get_challenge_record(challenge_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM challenge_progress WHERE challenge_id = ?",
            (challenge_id,),
        ).fetchone()
        if not row:
            return {
                "challenge_id": challenge_id,
                "status": "not_started",
                "best_independence": "none",
                "max_hint_used": 0,
                "attempts": 0,
                "last_code": "",
                "completed_at": None,
            }
        return dict(row)


def get_all_challenge_records() -> dict[str, dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM challenge_progress").fetchall()
        return {row["challenge_id"]: dict(row) for row in rows}


def record_hint_unlock(challenge_id: str, tier: int) -> dict[str, Any]:
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM challenge_progress WHERE challenge_id = ?",
            (challenge_id,),
        ).fetchone()
        if not existing:
            conn.execute(
                """
                INSERT INTO challenge_progress
                (challenge_id, status, best_independence, max_hint_used, attempts, last_code)
                VALUES (?, 'in_progress', 'none', ?, 0, '')
                """,
                (challenge_id, tier),
            )
        else:
            new_hint = max(existing["max_hint_used"], tier)
            new_status = existing["status"] if existing["status"] == "completed" else "in_progress"
            conn.execute(
                """
                UPDATE challenge_progress
                SET max_hint_used = ?, status = ?
                WHERE challenge_id = ?
                """,
                (new_hint, new_status, challenge_id),
            )
    return get_challenge_record(challenge_id)


def save_draft_code(challenge_id: str, code: str) -> dict[str, Any]:
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM challenge_progress WHERE challenge_id = ?",
            (challenge_id,),
        ).fetchone()
        if not existing:
            conn.execute(
                """
                INSERT INTO challenge_progress
                (challenge_id, status, best_independence, max_hint_used, attempts, last_code)
                VALUES (?, 'in_progress', 'none', 0, 0, ?)
                """,
                (challenge_id, code),
            )
        else:
            new_status = existing["status"] if existing["status"] == "completed" else "in_progress"
            conn.execute(
                """
                UPDATE challenge_progress
                SET last_code = ?, status = ?
                WHERE challenge_id = ?
                """,
                (code, new_status, challenge_id),
            )
    return get_challenge_record(challenge_id)


def record_submission(challenge_id: str, code: str, passed: bool) -> dict[str, Any]:
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM challenge_progress WHERE challenge_id = ?",
            (challenge_id,),
        ).fetchone()
        now = _utc_now()
        if not existing:
            ind = "solo" if passed else "none"
            status = "completed" if passed else "in_progress"
            conn.execute(
                """
                INSERT INTO challenge_progress
                (challenge_id, status, best_independence, max_hint_used, attempts, last_code, completed_at)
                VALUES (?, ?, ?, 0, 1, ?, ?)
                """,
                (challenge_id, status, ind, code, now if passed else None),
            )
        else:
            attempts = existing["attempts"] + 1
            max_hint = existing["max_hint_used"]
            status = existing["status"]
            best_ind = existing["best_independence"]
            completed_at = existing["completed_at"]

            if passed:
                status = "completed"
                current_ind = _hint_to_independence(max_hint)
                if INDEPENDENCE_RANK.get(current_ind, 0) > INDEPENDENCE_RANK.get(best_ind, 0):
                    best_ind = current_ind
                if not completed_at:
                    completed_at = now
            elif status == "not_started":
                status = "in_progress"

            conn.execute(
                """
                UPDATE challenge_progress
                SET status = ?, best_independence = ?, attempts = ?, last_code = ?, completed_at = ?
                WHERE challenge_id = ?
                """,
                (status, best_ind, attempts, code, completed_at, challenge_id),
            )
    return get_challenge_record(challenge_id)


def save_test_attempt(
    test_id: str,
    score_pct: float,
    passed_count: int,
    total_count: int,
    duration_sec: int,
    details: list[dict[str, Any]],
) -> dict[str, Any]:
    now = _utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO test_attempts
            (test_id, score_pct, passed_count, total_count, duration_sec, details_json, completed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (test_id, score_pct, passed_count, total_count, duration_sec, json.dumps(details), now),
        )
        attempt_id = cur.lastrowid
    return {
        "id": attempt_id,
        "test_id": test_id,
        "score_pct": score_pct,
        "passed_count": passed_count,
        "total_count": total_count,
        "duration_sec": duration_sec,
        "details": details,
        "completed_at": now,
    }


def get_test_attempts(test_id: str | None = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if test_id:
            rows = conn.execute(
                "SELECT * FROM test_attempts WHERE test_id = ? ORDER BY id DESC",
                (test_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM test_attempts ORDER BY id DESC").fetchall()
        results = []
        for row in rows:
            item = dict(row)
            item["details"] = json.loads(item.pop("details_json"))
            results.append(item)
        return results


def get_settings() -> dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute("SELECT key, value FROM user_settings").fetchall()
        raw = {row["key"]: row["value"] for row in rows}
    return {
        "strict_no_paste": raw.get("strict_no_paste", "false") == "true",
        "theme": raw.get("theme", "dark"),
    }


def update_settings(strict_no_paste: bool | None = None, theme: str | None = None) -> dict[str, Any]:
    with get_conn() as conn:
        if strict_no_paste is not None:
            conn.execute(
                "INSERT OR REPLACE INTO user_settings (key, value) VALUES ('strict_no_paste', ?)",
                ("true" if strict_no_paste else "false",),
            )
        if theme is not None:
            conn.execute(
                "INSERT OR REPLACE INTO user_settings (key, value) VALUES ('theme', ?)",
                (theme,),
            )
    return get_settings()


def reset_progress(challenge_id: str | None = None) -> None:
    with get_conn() as conn:
        if challenge_id:
            conn.execute("DELETE FROM challenge_progress WHERE challenge_id = ?", (challenge_id,))
        else:
            conn.execute("DELETE FROM challenge_progress")
            conn.execute("DELETE FROM test_attempts")
