"""Main window: tonight's diary (3 questions) and past diaries."""

from datetime import datetime
import sqlite3

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow, QPushButton,
    QTabWidget, QTextEdit, QVBoxLayout, QWidget,
)

from config.settings import AUTOSAVE_MS, JST
from models.diary import list_diary_dates, load_all_diaries, load_diary, save_diary
from pages.dia_widget import DiaPanel
from services.dia import completion_reaction, reaction_for
from services.emotions import BY_KEY, analyze_entry
from services.growth import build_map, make_personality, make_theme, stylesheet

# 夜に答える3つの質問（DB の列名, 画面に出す質問）。2026-12-15 みことさん決定。
# 列名は以前の3項目のものを使い回している（good=達成、improve=惜しかった、tomorrow=明日）。
QUESTIONS = (
    ("good", "達成したことは？"),
    ("improve", "惜しかったことは？"),
    ("tomorrow", "明日やりたいことは？"),
)
EMPTY_DIARY_MESSAGE = "今夜はまだ日記がありません。3つの質問に、ひとことずつで大丈夫です。"
LOADED_DIARY_MESSAGE = "保存済みの日記を読み込みました。編集内容は自動保存します。"


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("クイックダイアリーズ")
        self.resize(820, 720)
        self.entry_date = datetime.now(JST).date().isoformat()
        self._building = True
        # 「これで完了」直後のダイアの反応。次に入力を始めるまで表示し続ける。
        self._celebration = None
        self._personality = None
        self._style = ""

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self._build_diary()
        self._build_history()

        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(AUTOSAVE_MS)
        self.save_timer.timeout.connect(self._save)
        for editor in self.answers.values():
            editor.textChanged.connect(self._schedule_save)

        self.date_check_timer = QTimer(self)
        self.date_check_timer.setInterval(30_000)
        self.date_check_timer.timeout.connect(self._check_date_rollover)
        self.date_check_timer.start()
        self._building = False
        self._refresh_growth()
        self._refresh_history()

    def _build_diary(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.diary_date = QLabel(f"今夜のダイアリー　{self.entry_date}")
        layout.addWidget(self.diary_date)
        self.dia = DiaPanel()
        layout.addWidget(self.dia)
        # 育つ日記：よく出てくる気持ちと、ダイアの今の性格
        self.growth_summary = QLabel()
        self.growth_summary.setObjectName("growthSummary")
        self.growth_summary.setWordWrap(True)
        layout.addWidget(self.growth_summary)

        self.answers: dict[str, QTextEdit] = {}
        for key, question in QUESTIONS:
            layout.addWidget(QLabel(question))
            editor = QTextEdit()
            editor.setPlaceholderText("ひとことでOK")
            editor.setAccessibleName(question)
            self.answers[key] = editor
            layout.addWidget(editor, 1)

        actions = QHBoxLayout()
        self.complete_button = QPushButton("これで完了")
        self.complete_button.setObjectName("completeButton")
        self.complete_button.clicked.connect(self._complete_today)
        actions.addWidget(self.complete_button)
        actions.addStretch(1)
        layout.addLayout(actions)

        self.save_status = QLabel("このMacに自動保存します")
        layout.addWidget(self.save_status)
        self.save_retry = QPushButton("日記の保存を再試行")
        self.save_retry.clicked.connect(self._save)
        self.save_retry.hide()
        layout.addWidget(self.save_retry)

        view_history = QPushButton("過去の日記を見る")
        view_history.clicked.connect(lambda: self.tabs.setCurrentIndex(1))
        layout.addWidget(view_history)
        self.tabs.addTab(page, "今夜の日記")

        values = load_diary(self.entry_date)
        self._fill_diary(values)
        self.save_status.setText(
            LOADED_DIARY_MESSAGE if self._has_answers(values) else EMPTY_DIARY_MESSAGE
        )

    def _fill_diary(self, values: dict[str, str]) -> None:
        for key, editor in self.answers.items():
            editor.setPlainText(values[key])

    @staticmethod
    def _has_answers(values: dict[str, str]) -> bool:
        return any(values[key].strip() for key, _ in QUESTIONS)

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

        to_diary = QPushButton("今夜の日記を書く")
        to_diary.clicked.connect(lambda: self.tabs.setCurrentIndex(0))
        layout.addWidget(to_diary)
        self.tabs.addTab(page, "過去の日記")

    def _refresh_growth(self) -> None:
        """日記から気持ちの地図を作り直し、色・デザイン・ダイアの性格に反映する。"""
        today = datetime.now(JST).date()
        emotion_map = build_map(load_all_diaries(), today)
        self._personality = make_personality(emotion_map)
        theme = make_theme(emotion_map)
        self.dia.set_growth(self._personality, theme.accent)
        style = stylesheet(theme)
        if style != self._style:  # 変わったときだけ塗り直す（入力中のちらつき防止）
            self._style = style
            self.setStyleSheet(style)
        ranked = emotion_map.ranked()[:3]
        if not ranked:
            self.growth_summary.setText(
                "日記が増えるほど、きみの気持ちでこの画面とダイアが育っていきます。"
            )
        else:
            feelings = "、".join(
                f"{BY_KEY[key].label} {share:.0%}" for key, share in ranked
            )
            self.growth_summary.setText(
                f"よく出てくる気持ち：{feelings}（育ち具合 {emotion_map.growth:.0%}）"
                f"　ダイアの性格：{self._personality.describe()}"
            )
        self._refresh_dia()

    def _refresh_dia(self) -> None:
        if self._celebration is not None:
            self.dia.show_reaction(self._celebration)
            return
        self.dia.show_reaction(reaction_for(
            wrote_today=self.entry_date in list_diary_dates(), personality=self._personality,
        ))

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
        sections = [entry_date]
        # ひとことモード時代に書いたひとことは、消さずに読み返せるようにする。
        if values.get("oneline", "").strip():
            sections.append(f"ひとこと（以前のモード）\n{values['oneline']}")
        for key, question in QUESTIONS:
            sections.append(f"{question}\n{values[key] or '（空欄）'}")
        self.history_detail.setPlainText("\n\n".join(sections))

    def _schedule_save(self) -> None:
        if not self._building:
            self._celebration = None
            self.save_status.setText("入力中です。1秒後に自動保存します。")
            self.save_timer.start()

    def _check_date_rollover(self) -> None:
        today = datetime.now(JST).date().isoformat()
        if today == self.entry_date:
            return

        # Flush the old day's answers before changing the date key.
        self.save_timer.stop()
        if not self._save():
            # Keep the old date and visible answers so a later timer tick can retry.
            return
        self.entry_date = today
        self.diary_date.setText(f"今夜のダイアリー　{today}")

        self._building = True
        values = load_diary(today)
        self._fill_diary(values)
        self._celebration = None
        self._building = False
        self.save_status.setText(
            LOADED_DIARY_MESSAGE if self._has_answers(values) else EMPTY_DIARY_MESSAGE
        )
        self._refresh_growth()
        self._refresh_history()

    def _current_answers(self) -> dict[str, str]:
        return {key: editor.toPlainText() for key, editor in self.answers.items()}

    def _save(self) -> bool:
        answers = self._current_answers()
        try:
            save_diary(self.entry_date, answers["good"], answers["improve"], answers["tomorrow"])
            self.save_status.setText(
                "日記を保存しました。" if self._has_answers(answers)
                else "日記は空欄です。入力すると自動保存します。"
            )
            self.save_retry.hide()
            self._refresh_growth()
            self._refresh_history()
            return True
        except (OSError, sqlite3.Error) as error:
            self.save_status.setText(
                f"日記を保存できませんでした。入力内容は画面に残っています。詳細: {error}"
            )
            self.save_retry.show()
            return False

    def _complete_today(self) -> None:
        """すぐ保存して、ダイアに喜んでもらう。空欄なら書くよう促すだけにする。"""
        if not self._has_answers(self._current_answers()):
            self.save_status.setText("どれか1つの質問に、ひとことだけ答えてみましょう。")
            self.answers[QUESTIONS[0][0]].setFocus()
            return
        self.save_timer.stop()
        if not self._save():
            return
        self._celebration = completion_reaction(
            self._personality,
            datetime.now(JST).date(),
            analyze_entry(self._current_answers()),
        )
        self.dia.show_reaction(self._celebration)
        self.dia.celebrate()
        self.save_status.setText("今夜の日記が完了しました。また明日ね。")

    def closeEvent(self, event) -> None:
        if self.save_timer.isActive():
            self.save_timer.stop()
        self.date_check_timer.stop()
        # 最後の入力も必ず保存してから閉じる。
        self._save()
        super().closeEvent(event)
