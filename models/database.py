"""Local SQLite storage for one user's diary entries."""

import os
import sqlite3
from pathlib import Path

from PySide6.QtCore import QStandardPaths


def database_path() -> Path:
    override = os.environ.get("QUICK_DIARIES_DATA_DIR")
    base = Path(override) if override else Path(
        QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    )
    base.mkdir(parents=True, exist_ok=True)
    return base / "quick_diaries.sqlite3"


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(database_path())
    connection.row_factory = sqlite3.Row
    connection.execute(
        """CREATE TABLE IF NOT EXISTS diary_entries (
            entry_date TEXT PRIMARY KEY,
            good TEXT NOT NULL DEFAULT '',
            improve TEXT NOT NULL DEFAULT '',
            tomorrow TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    connection.execute(
        """CREATE TABLE IF NOT EXISTS daily_tasks (
            task_date TEXT PRIMARY KEY,
            content TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    return connection


def initialize_database() -> None:
    with connect():
        pass


def load_diary(entry_date: str) -> dict[str, str]:
    with connect() as connection:
        row = connection.execute(
            "SELECT good, improve, tomorrow FROM diary_entries WHERE entry_date = ?",
            (entry_date,),
        ).fetchone()
    return dict(row) if row else {"good": "", "improve": "", "tomorrow": ""}


def save_diary(entry_date: str, good: str, improve: str, tomorrow: str) -> None:
    with connect() as connection:
        if not any(value.strip() for value in (good, improve, tomorrow)):
            connection.execute("DELETE FROM diary_entries WHERE entry_date = ?", (entry_date,))
            return
        connection.execute(
            """INSERT INTO diary_entries (entry_date, good, improve, tomorrow, updated_at)
               VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(entry_date) DO UPDATE SET
                 good=excluded.good, improve=excluded.improve,
                 tomorrow=excluded.tomorrow, updated_at=CURRENT_TIMESTAMP""",
            (entry_date, good, improve, tomorrow),
        )


def list_diary_dates() -> list[str]:
    with connect() as connection:
        rows = connection.execute(
            """SELECT entry_date FROM diary_entries
               WHERE TRIM(good) != '' OR TRIM(improve) != '' OR TRIM(tomorrow) != ''
               ORDER BY entry_date DESC"""
        ).fetchall()
    return [row["entry_date"] for row in rows]


def load_daily_tasks(task_date: str) -> str:
    with connect() as connection:
        row = connection.execute(
            "SELECT content FROM daily_tasks WHERE task_date = ?", (task_date,)
        ).fetchone()
    return row["content"] if row else ""


def save_daily_tasks(task_date: str, content: str) -> None:
    with connect() as connection:
        if not content.strip():
            connection.execute("DELETE FROM daily_tasks WHERE task_date = ?", (task_date,))
            return
        connection.execute(
            """INSERT INTO daily_tasks (task_date, content, updated_at)
               VALUES (?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(task_date) DO UPDATE SET
                 content=excluded.content, updated_at=CURRENT_TIMESTAMP""",
            (task_date, content),
        )
