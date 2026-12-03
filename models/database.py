"""Local SQLite storage for one user's diary entries."""

import os
import sqlite3
from datetime import date, timedelta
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
    # ひとことモード用の列。既存のDBにも後から追加する。
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(diary_entries)")}
    if "oneline" not in columns:
        connection.execute(
            "ALTER TABLE diary_entries ADD COLUMN oneline TEXT NOT NULL DEFAULT ''"
        )
    connection.execute(
        """CREATE TABLE IF NOT EXISTS daily_tasks (
            task_date TEXT PRIMARY KEY,
            content TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    # 「明日やること」を翌日の「今日やること」へ引き継いだ（または確認済みの）日付。
    # 1日1回だけ引き継ぐための記録で、利用者が消したタスクを再び戻さないために使う。
    connection.execute(
        """CREATE TABLE IF NOT EXISTS task_carryovers (
            task_date TEXT PRIMARY KEY,
            carried_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    return connection


def initialize_database() -> None:
    with connect():
        pass


def load_diary(entry_date: str) -> dict[str, str]:
    with connect() as connection:
        row = connection.execute(
            "SELECT oneline, good, improve, tomorrow FROM diary_entries WHERE entry_date = ?",
            (entry_date,),
        ).fetchone()
    return dict(row) if row else {"oneline": "", "good": "", "improve": "", "tomorrow": ""}


def save_diary(
    entry_date: str, good: str, improve: str, tomorrow: str, oneline: str = ""
) -> None:
    with connect() as connection:
        if not any(value.strip() for value in (oneline, good, improve, tomorrow)):
            connection.execute("DELETE FROM diary_entries WHERE entry_date = ?", (entry_date,))
            return
        connection.execute(
            """INSERT INTO diary_entries (entry_date, oneline, good, improve, tomorrow, updated_at)
               VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(entry_date) DO UPDATE SET
                 oneline=excluded.oneline, good=excluded.good, improve=excluded.improve,
                 tomorrow=excluded.tomorrow, updated_at=CURRENT_TIMESTAMP""",
            (entry_date, oneline, good, improve, tomorrow),
        )


def list_diary_dates() -> list[str]:
    with connect() as connection:
        rows = connection.execute(
            """SELECT entry_date FROM diary_entries
               WHERE TRIM(oneline) != '' OR TRIM(good) != '' OR TRIM(improve) != ''
                  OR TRIM(tomorrow) != ''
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


def carry_over_tomorrow(task_date: str) -> str:
    """前日の日記の「明日やること」を task_date の「今日やること」へ引き継ぐ。

    引き継ぎは各日付につき1回だけ行う。引き継いだ内容を返し、
    引き継がなかった場合（確認済み・今日のタスク入力済み・前日が空欄）は "" を返す。
    """
    previous_date = (date.fromisoformat(task_date) - timedelta(days=1)).isoformat()
    with connect() as connection:
        already = connection.execute(
            "SELECT 1 FROM task_carryovers WHERE task_date = ?", (task_date,)
        ).fetchone()
        if already:
            return ""
        existing = connection.execute(
            "SELECT content FROM daily_tasks WHERE task_date = ?", (task_date,)
        ).fetchone()
        row = connection.execute(
            "SELECT tomorrow FROM diary_entries WHERE entry_date = ?", (previous_date,)
        ).fetchone()
        carried = row["tomorrow"].strip() if row else ""
        if existing and existing["content"].strip():
            carried = ""
        connection.execute(
            "INSERT INTO task_carryovers (task_date) VALUES (?)", (task_date,)
        )
        if carried:
            connection.execute(
                """INSERT INTO daily_tasks (task_date, content, updated_at)
                   VALUES (?, ?, CURRENT_TIMESTAMP)
                   ON CONFLICT(task_date) DO UPDATE SET
                     content=excluded.content, updated_at=CURRENT_TIMESTAMP""",
                (task_date, carried),
            )
    return carried
