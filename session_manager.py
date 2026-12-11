"""Unified session persistence backed by SQLite with automatic CSV migration."""

import os
import sqlite3
import time
from typing import Any

import pandas as pd

SESSIONS_FILE = "sessions.csv"
DB_PATH = os.environ.get("GYM_DB_PATH", os.path.join("data", "gym_analyse.db"))
COLUMNS = [
    "time",
    "duration",
    "squat",
    "pushup",
    "pullup",
    "form_score",
    "dominant_exercise",
]


def _get_conn(db_path: str = DB_PATH) -> sqlite3.Connection:
    parent = os.path.dirname(db_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            time TEXT NOT NULL,
            duration INTEGER NOT NULL,
            squat INTEGER NOT NULL,
            pushup INTEGER NOT NULL,
            pullup INTEGER NOT NULL,
            form_score REAL NOT NULL DEFAULT 100.0,
            dominant_exercise TEXT NOT NULL DEFAULT 'mixed'
        )
        """
    )
    conn.commit()
    return conn


def _migrate_legacy_csv(conn: sqlite3.Connection, csv_path: str = SESSIONS_FILE) -> None:
    """Import legacy sessions.csv rows once if the SQLite table is empty."""
    count = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    if count > 0 or not os.path.exists(csv_path):
        return

    df = pd.read_csv(csv_path)
    if df.empty:
        return

    for col in COLUMNS:
        if col not in df.columns:
            df[col] = 100.0 if col == "form_score" else ("mixed" if col == "dominant_exercise" else 0)

    rows = [
        (
            str(r["time"]),
            int(pd.to_numeric(r["duration"], errors="coerce") or 0),
            int(pd.to_numeric(r["squat"], errors="coerce") or 0),
            int(pd.to_numeric(r["pushup"], errors="coerce") or 0),
            int(pd.to_numeric(r["pullup"], errors="coerce") or 0),
            round(float(pd.to_numeric(r["form_score"], errors="coerce") or 100.0), 1),
            str(r["dominant_exercise"] or "mixed"),
        )
        for _, r in df.iterrows()
    ]
    conn.executemany(
        """
        INSERT INTO sessions (time, duration, squat, pushup, pullup, form_score, dominant_exercise)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()


def load_sessions(db_path: str = DB_PATH, csv_path: str = SESSIONS_FILE) -> pd.DataFrame:
    """Load saved workout sessions from SQLite (migrating legacy CSV if needed)."""
    conn = _get_conn(db_path)
    try:
        _migrate_legacy_csv(conn, csv_path=csv_path)
        df = pd.read_sql_query(
            "SELECT time, duration, squat, pushup, pullup, form_score, dominant_exercise FROM sessions ORDER BY id ASC",
            conn,
        )
        return df if not df.empty else pd.DataFrame(columns=COLUMNS)
    finally:
        conn.close()


def append_session(
    duration: int,
    reps: dict[str, int],
    form_score: float = 100.0,
    dominant_exercise: str = "mixed",
    db_path: str = DB_PATH,
) -> pd.DataFrame:
    """Persist a completed workout session to SQLite and return the updated DataFrame."""
    conn = _get_conn(db_path)
    try:
        conn.execute(
            """
            INSERT INTO sessions (time, duration, squat, pushup, pullup, form_score, dominant_exercise)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                time.strftime("%Y-%m-%d %H:%M"),
                max(0, int(duration)),
                int(reps.get("squat", 0)),
                int(reps.get("pushup", 0)),
                int(reps.get("pullup", 0)),
                round(float(form_score), 1),
                dominant_exercise or "mixed",
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return load_sessions(db_path=db_path)


def delete_empty_sessions(db_path: str = DB_PATH) -> int:
    """Remove sessions where zero total reps were recorded. Returns count removed."""
    conn = _get_conn(db_path)
    try:
        cur = conn.execute("DELETE FROM sessions WHERE (squat + pushup + pullup) <= 0")
        conn.commit()
        return int(cur.rowcount or 0)
    finally:
        conn.close()


def compute_summary_stats(df: pd.DataFrame) -> dict[str, Any]:
    """Compute aggregate KPIs from a sessions DataFrame."""
    if df.empty:
        return {
            "total_sessions": 0,
            "avg_duration": 0,
            "total_reps": 0,
            "avg_form_score": 0.0,
        }

    total_reps = int((df["squat"] + df["pushup"] + df["pullup"]).sum())
    return {
        "total_sessions": len(df),
        "avg_duration": int(df["duration"].mean()),
        "total_reps": total_reps,
        "avg_form_score": round(float(df["form_score"].mean()), 1),
    }
