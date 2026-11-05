"""時刻に関する便利処理。どの画面・どの機能からでも使える。"""
from datetime import datetime

from config.settings import JST, NIGHT_START_HOUR


def now_jst() -> datetime:
    """日本時間の現在時刻を返す。"""
    return datetime.now(JST)


def today_jst() -> str:
    """日本時間の今日の日付を 'YYYY-MM-DD' の文字列で返す。DBの日付キーに使う。"""
    return now_jst().strftime("%Y-%m-%d")


def in_night_window() -> bool:
    """日本時間で 22:00 以上 24:00 未満か。

    hour は 0〜23 なので、22以上なら自動的に「24:00未満」も満たす。
    """
    return now_jst().hour >= NIGHT_START_HOUR