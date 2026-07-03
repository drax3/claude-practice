import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path("/data/memory.db")


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            role      TEXT NOT NULL,
            content   TEXT NOT NULL,
            timestamp TEXT NOT NULL
        )
    """)

    # NEW — every anomaly the agent detects and acts on
    conn.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            severity    TEXT NOT NULL,   -- info, warning, critical
            description TEXT NOT NULL,   -- what was detected
            action_taken TEXT,           -- what the agent did
            log_lines   TEXT,            -- the raw log lines that triggered it
            timestamp   TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def save_message(role: str, content: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO chat_history (role, content, timestamp) VALUES (?, ?, ?)",
        (role, content, datetime.utcnow().isoformat())
    )
    conn.commit()
    conn.close()


def load_history(limit: int = 10) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT role, content FROM chat_history ORDER BY id DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [{"role": r[0], "content": r[1]} for r in reversed(rows)]


def save_incident(severity: str, description: str,
                  action_taken: str, log_lines: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """INSERT INTO incidents
           (severity, description, action_taken, log_lines, timestamp)
           VALUES (?, ?, ?, ?, ?)""",
        (severity, description, action_taken,
         log_lines, datetime.utcnow().isoformat())
    )
    conn.commit()
    conn.close()


def get_incidents(limit: int = 20) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        """SELECT severity, description, action_taken, timestamp
           FROM incidents ORDER BY id DESC LIMIT ?""",
        (limit,)
    ).fetchall()
    conn.close()
    return [
        {"severity": r[0], "description": r[1],
         "action_taken": r[2], "timestamp": r[3]}
        for r in rows
    ]