"""Main window: tonight's diary (3 questions) and past diaries."""

from datetime import datetime
import sqlite3

from PySide6.QtCore import QEvent, QTimer, Qt
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow, QPushButton,
    QStackedWidget, QTabWidget, QTextEdit, QVBoxLayout, QWidget,
)

from config.settings import AUTOSAVE_MS, JST
from models.diary import list_diary_dates, load_all_diaries, load_diary, save_diary
from pages.dia_widget import DiaPanel
from pages.pulse_widgets import DiaryPage, PulseOverlay
from services.dia import completion_reaction, reaction_for
from services.emotions import BY_KEY, analyze_entry
from services.growth import (
    build_map, drop_color, make_personality, make_theme, pool_colors, see_through_stylesheet, stylesheet,
)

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
        self._theme = None

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self._build_diary()
        self._build_history()
        # 「これで完了」のときの 虹色のしずく → ぽちゃん → ドクン（ドクンはウィンドウ全体にかぶせる）
        self.pulse = PulseOverlay(self)
        self.pulse.see_through = self._see_through
        self.diary_page.set_pool(pool_colors(load_all_diaries()))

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
        # うしろに日記の滴だまりを描くページ
        page = DiaryPage()
        self.diary_page = page
        layout = QVBoxLayout(page)
        self.diary_date = QLabel(f"今夜のダイアリー　{self.entry_date}")
        layout.addWidget(self.diary_date)
        # 育つ日記：よく出てくる気持ちと、ダイアの今の性格
        self.growth_summary = QLabel()
        self.growth_summary.setObjectName("growthSummary")
        self.growth_summary.setWordWrap(True)
        layout.addWidget(self.growth_summary)
        # ダイアの段（吹き出し）。ダイアの絵は記入欄の上の縁からのぞき込む
        self.dia = DiaPanel(page)
        layout.addWidget(self.dia)
        layout.setSpacing(6)

        # 記入欄：ウィンドウのおよそ半分の大きさ。3つの質問は1つずつ表示する。
        # Tab で次へ、Shift+Tab で前へ（ボタンでも移動できる）
        self.card = QFrame()
        self.card.setObjectName("diaryCard")
        self.card.installEventFilter(self)
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(16, 14, 16, 14)
        layout.addWidget(self.card, 1)
        self.step_count = QLabel()
        self.step_count.setObjectName("stepCount")
        card_layout.addWidget(self.step_count)
        self.steps = QStackedWidget()
        self.answers: dict[str, QTextEdit] = {}
        for key, question in QUESTIONS:
            step = QWidget()
            step_layout = QVBoxLayout(step)
            step_layout.setContentsMargins(0, 0, 0, 0)
            title = QLabel(question)
            title.setObjectName("stepQuestion")
            step_layout.addWidget(title)
            editor = QTextEdit()
            editor.setPlaceholderText("ひとことでOK")
            editor.setAccessibleName(question)
            editor.installEventFilter(self)
            self.answers[key] = editor
            step_layout.addWidget(editor, 1)
            self.steps.addWidget(step)
        card_layout.addWidget(self.steps, 1)
        hint = QLabel("Tab キーで次の質問へ、Shift + Tab で前の質問へ")
        hint.setObjectName("stepHint")
        card_layout.addWidget(hint)

        actions = QHBoxLayout()
        self.prev_button = QPushButton("← もどる")
        self.prev_button.clicked.connect(lambda: self._show_step(self.steps.currentIndex() - 1))
        self.next_button = QPushButton("つぎへ →")
        self.next_button.setObjectName("nextButton")
        self.next_button.clicked.connect(lambda: self._show_step(self.steps.currentIndex() + 1))
        self.complete_button = QPushButton("これで完了")
        self.complete_button.setObjectName("completeButton")
        self.complete_button.clicked.connect(self._complete_today)
        actions.addWidget(self.prev_button)
        actions.addStretch(1)
        actions.addWidget(self.next_button)
        actions.addWidget(self.complete_button)
        card_layout.addLayout(actions)
        self._show_step(0, focus=False)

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

    def _show_step(self, index: int, focus: bool = True) -> None:
        """質問を1つだけ表示する。入力した内容は、ほかの質問を見ている間も消えない。"""
        index = max(0, min(len(QUESTIONS) - 1, index))
        self.steps.setCurrentIndex(index)
        self.step_count.setText(f"{index + 1} / {len(QUESTIONS)}　" + "●" * (index + 1) + "○" * (len(QUESTIONS) - index - 1))
        last = index == len(QUESTIONS) - 1
        self.prev_button.setEnabled(index > 0)
        self.next_button.setVisible(not last)
        self.complete_button.setVisible(last)
        if focus:
            self.answers[QUESTIONS[index][0]].setFocus()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not hasattr(self, "pulse"):
            return
        # 記入欄はウィンドウの高さのおよそ半分
        self.card.setMinimumHeight(int(self.height() * 0.5))
        if self.pulse.running:
            self.pulse.setGeometry(self.rect())

    def eventFilter(self, watched, event) -> bool:
        # 記入欄が動いたり大きさが変わったら、ダイアを縁からのぞかせ直す
        if watched is self.card and event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
            self.dia.place_picture(self.card.x(), self.card.y())
        # 質問の入力欄で Tab → 次の質問、Shift+Tab → 前の質問（最後の Tab は「これで完了」ボタンへ）
        if event.type() == QEvent.Type.KeyPress and watched in self.answers.values():
            index = self.steps.currentIndex()
            if event.key() == Qt.Key.Key_Backtab or (
                event.key() == Qt.Key.Key_Tab and event.modifiers() & Qt.KeyboardModifier.ShiftModifier
            ):
                if index > 0:
                    self._show_step(index - 1)
                return True
            if event.key() == Qt.Key.Key_Tab:
                if index < len(QUESTIONS) - 1:
                    self._show_step(index + 1)
                else:
                    self.complete_button.setFocus()
                return True
        return super().eventFilter(watched, event)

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
        self._theme = theme
        self.dia.set_growth(self._personality, theme.accent)
        self.dia.bubble.set_colors(theme.panel, theme.accent)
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
        self._show_step(0, focus=False)
        self._celebration = None
        self._building = False
        self.diary_page.set_pool(pool_colors(load_all_diaries()))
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
            self._show_step(0)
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
        self._play_pulse(drop_color(self._current_answers()))
        self.save_status.setText("今夜の日記が完了しました。また明日ね。")

    def _play_pulse(self, color: str) -> None:
        """画面の真ん中から虹色のしずくがいちばん奥を落ち、滴だまりに着地した瞬間に気持ちの色で「ドクン」と1回。"""
        if self.pulse.running:
            return
        self.pulse.play(self.diary_page, color, pool_colors(load_all_diaries()))

    def _see_through(self, on: bool) -> None:
        """しずくが後ろを落ちている間だけ、記入欄を少し透けさせる。"""
        style = self._style + (see_through_stylesheet(self._theme) if on and self._theme else "")
        if self.styleSheet() != style:
            self.setStyleSheet(style)

    def closeEvent(self, event) -> None:
        if self.save_timer.isActive():
            self.save_timer.stop()
        self.date_check_timer.stop()
        # 最後の入力も必ず保存してから閉じる。
        self._save()
        super().closeEvent(event)
