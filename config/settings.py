import sqlite3
import tkinter as tk
from contextlib import closing
from datetime import datetime
from tkinter import messagebox
from zoneinfo import ZoneInfo   # Windowsでは `pip install tzdata` も必要

JST = ZoneInfo("Asia/Tokyo")   # PCのタイムゾーン設定に依存せず日本時間で判定する
DB_PATH = "quick_diaries.db"   # 保存先(端末内SQLite)
AUTOSAVE_MS = 3000             # 自動保存の間隔(ミリ秒)
DEBUG = True                   # 開発中はTrue。Trueの間だけ緊急脱出キーが有効