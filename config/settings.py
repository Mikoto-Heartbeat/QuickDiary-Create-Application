"""Application defaults."""

from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")
AUTOSAVE_MS = 1000
NIGHT_START_HOUR = 22

# 夜の書き忘れリマインド（services/night_reminder.py）
REMINDER_HOUR = 22
REMINDER_MINUTE = 0
# 使用者名の設定画面ができるまでの仮置き。空なら「ユーザー」と呼ぶ。
USER_NAME = ""
