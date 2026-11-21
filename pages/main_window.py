"""Main window with morning and diary screens."""

from datetime import datetime
import sqlite3

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QLabel, QMainWindow, QTabWidget, QTextEdit, QVBoxLayout, QWidget,
)

from config.settings import AUTOSAVE_MS, JST
from models.diary import load_diary, save_diary


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("クイックダイアリーズ")
        self.resize(820, 650)
        self.entry_date = datetime.now(JST).date().isoformat()
        self._building = True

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
        layout.addWidget(QLabel(f"おはようございます　{self.entry_date}"))
        layout.addWidget(QLabel("今日の予定"))
        self.events = QLabel("カレンダー連携の準備中です。予定取得欄はここに表示します。")
        self.events.setObjectName("emptyState")
        self.events.setWordWrap(True)
        layout.addWidget(self.events)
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
        if self.save_timer.isActive():
            self.save_timer.stop()
            self._save()
        super().closeEvent(event)
