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
    # ひとことモード用の列。ひとことモードは一旦削除したが、以前に書いたひとことを
    # 消さず「過去の日記」で読めるように、列と読み出しは残している。
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(diary_entries)")}
    if "oneline" not in columns:
        connection.execute(
            "ALTER TABLE diary_entries ADD COLUMN oneline TEXT NOT NULL DEFAULT ''"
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
    entry_date: str, good: str, improve: str, tomorrow: str, oneline: str | None = None
) -> None:
    """3つの質問の答えを保存する。

    oneline を省略すると、その日に以前書いたひとこと（ひとことモード時代のデータ）を
    そのまま残す。全部が空欄になった日は行ごと消す。
    """
    with connect() as connection:
        if oneline is None:
            row = connection.execute(
                "SELECT oneline FROM diary_entries WHERE entry_date = ?", (entry_date,)
            ).fetchone()
            oneline = row["oneline"] if row else ""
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



def load_all_diaries() -> dict[str, dict[str, str]]:
    """育つ日記の計算用に、空欄でない日記をすべて読む（端末内だけで使う）。"""
    with connect() as connection:
        rows = connection.execute(
            """SELECT entry_date, oneline, good, improve, tomorrow FROM diary_entries
               WHERE TRIM(oneline) != '' OR TRIM(good) != '' OR TRIM(improve) != ''
                  OR TRIM(tomorrow) != ''"""
        ).fetchall()
    return {
        row["entry_date"]: {key: row[key] for key in ("oneline", "good", "improve", "tomorrow")}
        for row in rows
    }
