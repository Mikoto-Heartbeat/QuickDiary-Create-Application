"""ひとことモードの保存と、ダイアちゃんの反応のテスト。"""

import sqlite3
from datetime import date

import pytest

from models import database
from models.diary import current_streak
from services import night_reminder
from services.dia import completion_reaction, reaction_for


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("QUICK_DIARIES_DATA_DIR", str(tmp_path))
    return tmp_path


def test_oneline_alone_counts_as_a_diary_day():
    database.save_diary("2026-12-03", "", "", "", oneline="散歩した")
    assert database.load_diary("2026-12-03")["oneline"] == "散歩した"
    assert database.list_diary_dates() == ["2026-12-03"]
    assert current_streak(date(2026, 12, 3)) == 1


def test_clearing_oneline_removes_the_day():
    database.save_diary("2026-12-03", "", "", "", oneline="散歩した")
    database.save_diary("2026-12-03", "", "", "", oneline="  ")
    assert database.list_diary_dates() == []


def test_oneline_written_day_is_not_reminded():
    database.save_diary("2026-12-03", "", "", "", oneline="散歩した")
    entry = database.load_diary("2026-12-03")
    assert night_reminder.is_written(entry)


def test_existing_database_gets_oneline_column(data_dir):
    # ひとこと列がない、以前のバージョンのDBを用意する。
    with sqlite3.connect(data_dir / "quick_diaries.sqlite3") as old:
        old.execute(
            """CREATE TABLE diary_entries (
                entry_date TEXT PRIMARY KEY,
                good TEXT NOT NULL DEFAULT '',
                improve TEXT NOT NULL DEFAULT '',
                tomorrow TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        old.execute("INSERT INTO diary_entries (entry_date, good) VALUES ('2026-12-01', '前の日記')")
    assert database.load_diary("2026-12-01") == {
        "oneline": "", "good": "前の日記", "improve": "", "tomorrow": "",
    }


@pytest.mark.parametrize(
    ("streak", "wrote_today", "state"),
    [
        (0, False, "waiting"),
        (5, False, "waiting"),
        (1, True, "happy"),
        (3, True, "happy"),
        (4, True, "excited"),
        (7, True, "celebrate"),
        (30, True, "celebrate"),
    ],
)
def test_dia_gets_happier_as_streak_grows(streak, wrote_today, state):
    assert reaction_for(streak, wrote_today).state == state


def test_dia_mentions_yesterdays_streak_before_today_is_written():
    assert "昨日まで5日連続" in reaction_for(5, wrote_today=False).message


def test_completion_celebrates_milestones():
    assert "7日連続達成" in completion_reaction(7).message
    assert "記録スタート" in completion_reaction(1).message
