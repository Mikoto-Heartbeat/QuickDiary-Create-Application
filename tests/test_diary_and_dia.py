"""3つの質問の保存と、ダイアちゃんの反応のテスト。"""

import sqlite3
from datetime import date

import pytest

from models import database
from services.dia import completion_reaction, reaction_for


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("QUICK_DIARIES_DATA_DIR", str(tmp_path))
    return tmp_path


def test_one_answer_counts_as_a_diary_day():
    database.save_diary("2026-12-15", "散歩した", "", "")
    assert database.load_diary("2026-12-15")["good"] == "散歩した"
    assert database.list_diary_dates() == ["2026-12-15"]


def test_clearing_all_answers_removes_the_day():
    database.save_diary("2026-12-15", "散歩した", "", "")
    database.save_diary("2026-12-15", "  ", "", "")
    assert database.list_diary_dates() == []


def test_saving_answers_keeps_old_oneline():
    # ひとことモード時代に書いたひとことは、3つの質問を保存しても消さない。
    database.save_diary("2026-12-03", "", "", "", oneline="前のひとこと")
    database.save_diary("2026-12-03", "よかった", "", "")
    assert database.load_diary("2026-12-03") == {
        "oneline": "前のひとこと", "good": "よかった", "improve": "", "tomorrow": "",
    }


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


def test_dia_waits_then_is_happy():
    assert reaction_for(wrote_today=False).state == "waiting"
    assert reaction_for(wrote_today=True).state == "happy"


def test_completion_praises_without_streak():
    # まだ育っていないダイアは、決まった部品からほめる。継続日数には触れない。
    for day in range(1, 29):
        message = completion_reaction(today=date(2026, 12, day)).message
        assert any(word in message for word in ("書けたね", "おつかれさま", "受け取った"))
        assert "連続" not in message
