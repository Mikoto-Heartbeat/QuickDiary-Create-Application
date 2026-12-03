"""前夜の「明日やること」→ 翌朝の「今日やること」引き継ぎのテスト。"""

import pytest

from models import database


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("QUICK_DIARIES_DATA_DIR", str(tmp_path))


def test_carries_previous_days_tomorrow():
    database.save_diary("2026-12-01", "", "", "買い物\n企画書を送る\n")
    assert database.carry_over_tomorrow("2026-12-02") == "買い物\n企画書を送る"
    assert database.load_daily_tasks("2026-12-02") == "買い物\n企画書を送る"


def test_crosses_month_and_year_boundary():
    database.save_diary("2026-12-31", "", "", "初詣")
    assert database.carry_over_tomorrow("2027-01-01") == "初詣"


def test_only_once_per_day_even_after_user_clears_tasks():
    database.save_diary("2026-12-01", "", "", "買い物")
    database.carry_over_tomorrow("2026-12-02")
    database.save_daily_tasks("2026-12-02", "")
    assert database.carry_over_tomorrow("2026-12-02") == ""
    assert database.load_daily_tasks("2026-12-02") == ""


def test_does_not_overwrite_existing_tasks():
    database.save_diary("2026-12-01", "", "", "買い物")
    database.save_daily_tasks("2026-12-02", "自分で書いたタスク")
    assert database.carry_over_tomorrow("2026-12-02") == ""
    assert database.load_daily_tasks("2026-12-02") == "自分で書いたタスク"


def test_skipped_day_does_not_carry_older_entries():
    database.save_diary("2026-11-30", "", "", "古いタスク")
    assert database.carry_over_tomorrow("2026-12-02") == ""
    assert database.load_daily_tasks("2026-12-02") == ""


def test_empty_tomorrow_carries_nothing():
    database.save_diary("2026-12-01", "よかった", "", "   ")
    assert database.carry_over_tomorrow("2026-12-02") == ""
