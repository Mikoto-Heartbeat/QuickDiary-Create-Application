"""Main window with morning and diary screens."""

from datetime import datetime
import sqlite3

from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QLabel, QListWidget, QMainWindow, QPushButton, QTabWidget, QTextEdit,
    QVBoxLayout, QWidget,
)

from config.settings import AUTOSAVE_MS, JST
from models.diary import load_diary, save_diary
from services.calendar_client import fetch_events


_ACTIVE_CALENDAR_WORKERS = set()


class CalendarFetchWorker(QThread):
    result_ready = Signal(dict)

    def __init__(self, entry_date: str) -> None:
        super().__init__()
        self.entry_date = entry_date

    def run(self) -> None:
        try:
            self.result_ready.emit(fetch_events(self.entry_date))
        except Exception as error:
            self.result_ready.emit({"status": "error", "events": [], "message": str(error)})


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("クイックダイアリーズ")
        self.resize(820, 650)
        self.entry_date = datetime.now(JST).date().isoformat()
        self._building = True
        self.calendar_worker = None

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self._build_morning()
        self._build_diary()

        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(AUTOSAVE_MS)
        self.save_timer.timeout.connect(self._save)
        for editor in (self.good, self.improve, self.tomorrow):
            editor.textChanged.connect(self._schedule_save)
        self._building = False

    def _build_morning(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.morning_date = QLabel(f"おはようございます　{self.entry_date}")
        layout.addWidget(self.morning_date)
        layout.addWidget(QLabel("今日の予定"))
        self.calendar_status = QLabel(
            "予定はまだ読み込まれていません。日記はいつでも使えます。"
        )
        self.calendar_status.setObjectName("emptyState")
        self.calendar_status.setWordWrap(True)
        layout.addWidget(self.calendar_status)
        self.events = QListWidget()
        self.events.setAccessibleName("今日の予定一覧")
        layout.addWidget(self.events)
        self.calendar_button = QPushButton("カレンダーを許可して予定を読み込む")
        self.calendar_button.clicked.connect(self._load_calendar_events)
        layout.addWidget(self.calendar_button)
        layout.addWidget(QLabel("今日やること"))
        self.tasks = QTextEdit()
        self.tasks.setPlaceholderText("今日のタスク（次の段階で保存機能を追加します）")
        layout.addWidget(self.tasks)
        layout.addStretch(1)
        self.tabs.addTab(page, "朝")

    def _build_diary(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel(f"今日のダイアリー　{self.entry_date}"))
        self.good = self._editor("よかったこと")
        self.improve = self._editor("改善したいこと")
        self.tomorrow = self._editor("明日やること")
        for title, editor in zip(("よかったこと", "改善したいこと", "明日やること"),
                                 (self.good, self.improve, self.tomorrow)):
            layout.addWidget(QLabel(title))
            layout.addWidget(editor, 1)
        self.save_status = QLabel("このMacに自動保存します")
        layout.addWidget(self.save_status)
        self.tabs.addTab(page, "日記")

        values = load_diary(self.entry_date)
        self.good.setPlainText(values["good"])
        self.improve.setPlainText(values["improve"])
        self.tomorrow.setPlainText(values["tomorrow"])

    @staticmethod
    def _editor(placeholder: str) -> QTextEdit:
        editor = QTextEdit()
        editor.setPlaceholderText(placeholder)
        return editor

    def _schedule_save(self) -> None:
        if not self._building:
            self.save_status.setText("入力中…")
            self.save_timer.start()

    def _load_calendar_events(self) -> None:
        self.calendar_button.setEnabled(False)
        self.calendar_status.setText(
            "カレンダーのアクセスを確認しています。確認中も日記は使えます。"
        )
        worker = CalendarFetchWorker(self.entry_date)
        self.calendar_worker = worker
        _ACTIVE_CALENDAR_WORKERS.add(worker)
        worker.result_ready.connect(self._show_calendar_result)
        worker.finished.connect(lambda worker=worker: _ACTIVE_CALENDAR_WORKERS.discard(worker))
        worker.start()

    def _show_calendar_result(self, result: dict) -> None:
        self.calendar_button.setEnabled(True)
        self.events.clear()
        status = result.get("status")
        if status == "authorized":
            events = result.get("events", [])
            self.calendar_status.setText(f"今日の予定：{len(events)}件")
            for event in events:
                if event.get("allDay"):
                    line = f"終日　{event.get('title', '（タイトルなし）')}"
                else:
                    line = (
                        f"{event.get('start', '')}–{event.get('end', '')}　"
                        f"{event.get('title', '（タイトルなし）')}"
                    )
                self.events.addItem(line)
        elif status == "no_events":
            self.calendar_status.setText("今日は予定がありません。日記はそのまま使えます。")
        elif status == "denied":
            self.calendar_status.setText(
                "カレンダーへのアクセスが許可されていません。"
                "システム設定 ＞ プライバシーとセキュリティ ＞ カレンダーで "
                "Quick Diaries Calendar Helper を許可してください。日記は使えます。"
            )
        elif status == "restricted":
            self.calendar_status.setText(
                "このMacではカレンダーへのアクセスが制限されています。日記はそのまま使えます。"
            )
        elif status == "unavailable":
            self.calendar_status.setText(
                f"{result.get('message', 'カレンダー連携を利用できません。')} 日記は使えます。"
            )
        else:
            detail = result.get("message", "原因を確認して、もう一度お試しください。")
            self.calendar_status.setText(
                f"予定を取得できませんでした（{detail}）。日記はそのまま使えます。"
            )
        self.calendar_worker = None

    def _save(self) -> None:
        try:
            save_diary(
                self.entry_date,
                self.good.toPlainText(),
                self.improve.toPlainText(),
                self.tomorrow.toPlainText(),
            )
            self.save_status.setText("保存しました")
        except (OSError, sqlite3.Error) as error:
            self.save_status.setText(f"保存できませんでした: {error}")

    def closeEvent(self, event) -> None:
        if self.calendar_worker is not None and self.calendar_worker.isRunning():
            self.calendar_worker.setParent(None)
            self.calendar_worker = None
        if self.save_timer.isActive():
            self.save_timer.stop()
        # 最後の入力も必ず保存してから閉じる。
        self._save()
        super().closeEvent(event)
