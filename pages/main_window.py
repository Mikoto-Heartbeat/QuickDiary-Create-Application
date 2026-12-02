"""Main window with morning and diary screens."""

from datetime import datetime
import sqlite3

from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow, QPushButton,
    QTabWidget, QTextEdit, QVBoxLayout, QWidget,
)

from config.settings import AUTOSAVE_MS, JST
from models.diary import (
    carry_over_tomorrow, current_streak, list_diary_dates, load_daily_tasks, load_diary,
    save_daily_tasks, save_diary,
)
from services.calendar_client import fetch_events


_ACTIVE_CALENDAR_WORKERS = set()
CARRIED_OVER_MESSAGE = "前日の日記の「明日やること」を今日やることに引き継ぎました。自由に編集できます。"


class CalendarFetchWorker(QThread):
    result_ready = Signal(str, dict)

    def __init__(self, entry_date: str) -> None:
        super().__init__()
        self.entry_date = entry_date

    def run(self) -> None:
        try:
            self.result_ready.emit(self.entry_date, fetch_events(self.entry_date))
        except Exception as error:
            self.result_ready.emit(
                self.entry_date,
                {"status": "error", "events": [], "message": str(error)},
            )


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("クイックダイアリーズ")
        self.resize(820, 650)
        self.entry_date = datetime.now(JST).date().isoformat()
        self._building = True
        self.calendar_worker = None
        self.streak_labels = []

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self._build_morning()
        self._build_diary()
        self._build_history()

        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(AUTOSAVE_MS)
        self.save_timer.timeout.connect(self._save)
        for editor in (self.good, self.improve, self.tomorrow):
            editor.textChanged.connect(self._schedule_save)

        self.task_save_timer = QTimer(self)
        self.task_save_timer.setSingleShot(True)
        self.task_save_timer.setInterval(AUTOSAVE_MS)
        self.task_save_timer.timeout.connect(self._save_tasks)
        self.tasks.textChanged.connect(self._schedule_task_save)
        self.date_check_timer = QTimer(self)
        self.date_check_timer.setInterval(30_000)
        self.date_check_timer.timeout.connect(self._check_date_rollover)
        self.date_check_timer.start()
        self._building = False
        self._refresh_streak()
        self._refresh_history()

    def _build_morning(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.morning_date = QLabel(f"おはようございます　{self.entry_date}")
        layout.addWidget(self.morning_date)
        self._add_streak_label(layout)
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
        self.tasks.setPlaceholderText("今日やることを入力してください（1行に1件がおすすめです）")
        layout.addWidget(self.tasks)
        self.task_save_status = QLabel("今日のタスクを入力すると自動保存します")
        layout.addWidget(self.task_save_status)
        self.task_save_retry = QPushButton("タスクの保存を再試行")
        self.task_save_retry.clicked.connect(self._save_tasks)
        self.task_save_retry.hide()
        layout.addWidget(self.task_save_retry)

        carried = self._carry_over_tasks(self.entry_date)
        self.tasks.setPlainText(load_daily_tasks(self.entry_date))
        if carried:
            self.task_save_status.setText(CARRIED_OVER_MESSAGE)
        elif self.tasks.toPlainText().strip():
            self.task_save_status.setText("保存済みの今日のタスクを読み込みました。")
        nav = QHBoxLayout()
        self.write_diary_button = QPushButton("日記を書く")
        self.write_diary_button.clicked.connect(lambda: self.tabs.setCurrentIndex(1))
        self.history_button = QPushButton("過去の日記を見る")
        self.history_button.clicked.connect(lambda: self.tabs.setCurrentIndex(2))
        nav.addWidget(self.write_diary_button)
        nav.addWidget(self.history_button)
        layout.addLayout(nav)
        layout.addStretch(1)
        self.tabs.addTab(page, "朝")

    def _build_diary(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.diary_date = QLabel(f"今日のダイアリー　{self.entry_date}")
        layout.addWidget(self.diary_date)
        self._add_streak_label(layout)
        self.good = self._editor("よかったこと")
        self.improve = self._editor("改善したいこと")
        self.tomorrow = self._editor("明日やること")
        for title, editor in zip(("よかったこと", "改善したいこと", "明日やること"),
                                 (self.good, self.improve, self.tomorrow)):
            layout.addWidget(QLabel(title))
            layout.addWidget(editor, 1)
        self.save_status = QLabel("このMacに自動保存します")
        layout.addWidget(self.save_status)
        self.save_retry = QPushButton("日記の保存を再試行")
        self.save_retry.clicked.connect(self._save)
        self.save_retry.hide()
        layout.addWidget(self.save_retry)

        nav = QHBoxLayout()
        back_to_morning = QPushButton("朝画面へ戻る")
        back_to_morning.clicked.connect(lambda: self.tabs.setCurrentIndex(0))
        view_history = QPushButton("過去の日記を見る")
        view_history.clicked.connect(lambda: self.tabs.setCurrentIndex(2))
        nav.addWidget(back_to_morning)
        nav.addWidget(view_history)
        layout.addLayout(nav)
        self.tabs.addTab(page, "日記")

        values = load_diary(self.entry_date)
        self.good.setPlainText(values["good"])
        self.improve.setPlainText(values["improve"])
        self.tomorrow.setPlainText(values["tomorrow"])
        if any(value.strip() for value in values.values()):
            self.save_status.setText("保存済みの日記を読み込みました。編集内容は自動保存します。")
        else:
            self.save_status.setText("今日はまだ日記がありません。入力すると自動保存します。")

    def _build_history(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("過去の日記"))
        self.history_status = QLabel("保存した日記がここに表示されます。")
        self.history_status.setWordWrap(True)
        layout.addWidget(self.history_status)

        columns = QHBoxLayout()
        self.history_dates = QListWidget()
        self.history_dates.setAccessibleName("日記の日付一覧")
        self.history_dates.currentItemChanged.connect(self._show_history_entry)
        columns.addWidget(self.history_dates, 1)
        self.history_detail = QTextEdit()
        self.history_detail.setReadOnly(True)
        self.history_detail.setPlaceholderText("日付を選ぶと日記を確認できます")
        columns.addWidget(self.history_detail, 2)
        layout.addLayout(columns, 1)

        nav = QHBoxLayout()
        to_morning = QPushButton("朝画面へ戻る")
        to_morning.clicked.connect(lambda: self.tabs.setCurrentIndex(0))
        to_diary = QPushButton("日記を書く")
        to_diary.clicked.connect(lambda: self.tabs.setCurrentIndex(1))
        nav.addWidget(to_morning)
        nav.addWidget(to_diary)
        layout.addLayout(nav)
        self.tabs.addTab(page, "過去の日記")

    def _add_streak_label(self, layout: QVBoxLayout) -> None:
        label = QLabel()
        label.setObjectName("streakSummary")
        self.streak_labels.append(label)
        layout.addWidget(label)

    def _refresh_streak(self) -> None:
        count = current_streak(datetime.now(JST).date())
        text = (
            f"日記の継続：{count}日連続" if count
            else "日記の継続：0日（今日の日記から記録が始まります）"
        )
        for label in self.streak_labels:
            label.setText(text)

    def _refresh_history(self) -> None:
        previous = self.history_dates.currentItem()
        previous_date = previous.data(Qt.ItemDataRole.UserRole) if previous else None
        self.history_dates.blockSignals(True)
        self.history_dates.clear()
        dates = list_diary_dates()
        selected_item = None
        for entry_date in dates:
            item = QListWidgetItem(entry_date)
            item.setData(Qt.ItemDataRole.UserRole, entry_date)
            self.history_dates.addItem(item)
            if entry_date == previous_date:
                selected_item = item
        self.history_dates.blockSignals(False)

        if not dates:
            self.history_status.setText("まだ保存された日記はありません。日記を書くとここに記録されます。")
            self.history_detail.clear()
            return
        self.history_status.setText(f"保存した日記：{len(dates)}日分")
        item = selected_item or self.history_dates.item(0)
        self.history_dates.setCurrentItem(item)
        self._show_history_entry(item, None)

    def _show_history_entry(self, item: QListWidgetItem | None, _previous) -> None:
        if item is None:
            return
        entry_date = item.data(Qt.ItemDataRole.UserRole)
        values = load_diary(entry_date)
        self.history_detail.setPlainText(
            f"{entry_date}\n\n"
            f"よかったこと\n{values['good'] or '（空欄）'}\n\n"
            f"改善したいこと\n{values['improve'] or '（空欄）'}\n\n"
            f"明日やること\n{values['tomorrow'] or '（空欄）'}"
        )

    @staticmethod
    def _editor(placeholder: str) -> QTextEdit:
        editor = QTextEdit()
        editor.setPlaceholderText(placeholder)
        return editor

    def _schedule_save(self) -> None:
        if not self._building:
            self.save_status.setText("入力中です。1秒後に自動保存します。")
            self.save_timer.start()

    def _schedule_task_save(self) -> None:
        if not self._building:
            self.task_save_status.setText("タスクを入力中です。1秒後に自動保存します。")
            self.task_save_timer.start()

    def _check_date_rollover(self) -> None:
        today = datetime.now(JST).date().isoformat()
        if today == self.entry_date:
            return

        # Flush the old day's drafts before changing the date key.
        self.save_timer.stop()
        self.task_save_timer.stop()
        diary_saved = self._save()
        tasks_saved = self._save_tasks()
        if not diary_saved or not tasks_saved:
            # Keep the old date and visible drafts so a later timer tick can retry.
            return
        self.entry_date = today
        self.morning_date.setText(f"おはようございます　{today}")
        self.diary_date.setText(f"今日のダイアリー　{today}")

        self._building = True
        carried = self._carry_over_tasks(today)
        tasks = load_daily_tasks(today)
        values = load_diary(today)
        self.tasks.setPlainText(tasks)
        self.good.setPlainText(values["good"])
        self.improve.setPlainText(values["improve"])
        self.tomorrow.setPlainText(values["tomorrow"])
        self._building = False
        self.task_save_status.setText(
            CARRIED_OVER_MESSAGE if carried
            else "保存済みの今日のタスクを読み込みました。" if tasks.strip()
            else "今日のタスクを入力すると自動保存します"
        )
        self.save_status.setText(
            "保存済みの日記を読み込みました。編集内容は自動保存します。"
            if any(value.strip() for value in values.values())
            else "今日はまだ日記がありません。入力すると自動保存します。"
        )
        self._refresh_streak()
        self._refresh_history()
        self.events.clear()
        self.calendar_status.setText("日付が変わりました。今日の予定を再読み込みできます。")
        self.calendar_button.setEnabled(True)
        self.calendar_worker = None

    @staticmethod
    def _carry_over_tasks(task_date: str) -> str:
        """前夜の「明日やること」を引き継ぐ。失敗しても朝画面はそのまま使えるようにする。"""
        try:
            return carry_over_tomorrow(task_date)
        except (OSError, sqlite3.Error, ValueError):
            return ""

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

    def _show_calendar_result(self, requested_date: str, result: dict) -> None:
        if requested_date != self.entry_date:
            return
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
            has_content = any(
                editor.toPlainText().strip()
                for editor in (self.good, self.improve, self.tomorrow)
            )
            self.save_status.setText(
                "日記を保存しました。" if has_content
                else "日記は空欄です。入力すると自動保存します。"
            )
            self.save_retry.hide()
            self._refresh_streak()
            self._refresh_history()
            return True
        except (OSError, sqlite3.Error) as error:
            self.save_status.setText(
                f"日記を保存できませんでした。入力内容は画面に残っています。詳細: {error}"
            )
            self.save_retry.show()
            return False

    def _save_tasks(self) -> None:
        try:
            content = self.tasks.toPlainText()
            save_daily_tasks(self.entry_date, content)
            self.task_save_status.setText(
                "今日のタスクを保存しました。" if content.strip()
                else "今日のタスクは空欄です。入力すると自動保存します。"
            )
            self.task_save_retry.hide()
            return True
        except (OSError, sqlite3.Error) as error:
            self.task_save_status.setText(
                f"今日のタスクを保存できませんでした。入力内容は画面に残っています。詳細: {error}"
            )
            self.task_save_retry.show()
            return False

    def closeEvent(self, event) -> None:
        for worker in tuple(_ACTIVE_CALENDAR_WORKERS):
            if worker.isRunning() and worker.parent() is self:
                worker.setParent(None)
        self.calendar_worker = None
        if self.save_timer.isActive():
            self.save_timer.stop()
        if self.task_save_timer.isActive():
            self.task_save_timer.stop()
        self.date_check_timer.stop()
        # 最後の入力も必ず保存してから閉じる。
        self._save()
        self._save_tasks()
        super().closeEvent(event)
