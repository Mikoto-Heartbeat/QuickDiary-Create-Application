"""Diary persistence API."""

from datetime import date, timedelta

from models.database import (
    carry_over_tomorrow, list_diary_dates, load_daily_tasks, load_diary, save_daily_tasks, save_diary,
)


def current_streak(as_of: date) -> int:
    """Count consecutive diary dates ending today or, before today's entry, yesterday."""
    recorded = set(list_diary_dates())
    today = as_of.isoformat()
    yesterday = (as_of - timedelta(days=1)).isoformat()
    anchor = today if today in recorded else yesterday if yesterday in recorded else None
    if anchor is None:
        return 0

    total = 0
    current = date.fromisoformat(anchor)
    while current.isoformat() in recorded:
        total += 1
        current -= timedelta(days=1)
    return total


__all__ = [
    "carry_over_tomorrow", "current_streak", "list_diary_dates", "load_daily_tasks", "load_diary",
    "save_daily_tasks", "save_diary",
]
