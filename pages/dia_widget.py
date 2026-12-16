"""ダイアちゃんの表示パネル。

ふだんは assets/dia/sprite.json のドット絵（48×48）を3倍に拡大して動かす
（計算は services/dia_motion.py。iPhone 版と同じ絵・同じ動き）。
ダイアは記入欄の上の縁から、顔と手だけ出して「のぞき込んで」いる（体は記入欄のうしろ）。
腕を使う動きのときだけ体を持ち上げる。せりふは吹き出しに1文字ずつ出る（音なし）。
- 今夜まだ書いていない（waiting）：のんびりしながら、ときどき手招きとあくび
- 書いた（happy）：のんびりして、ときどきあくび
- 「これで完了」を押した直後：ばんざいジャンプで喜んでから happy にもどる
- クリック：びっくりして跳ねる。すばやく5回クリックすると目を回す
- ドラッグして放す：ウィンドウの下へ落ちて消え、はしごで元の場所まで登ってくる
動きの速さやしぐさは、育った性格（元気さ・おだやかさ・寄り添い度）で変わる。

sprite.json が読めないときだけ、以前の方式で assets/dia/ の画像を表示する。
  1. <state>.gif / <state>.png   （状態ごとの画像。state は waiting / happy）
  2. normal.gif / normal.png     （通常時の画像）
どれもなければ仮の顔文字を表示する。
"""

import time
from pathlib import Path

from PySide6.QtCore import (
    QElapsedTimer,
    QEvent,
    QPoint,
    QRectF,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtGui import (
    QColor,
    QImage,
    QImageReader,
    QMovie,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QWidget

from services import dia_motion
from services.dia import DiaReaction

ASSET_DIR = Path(__file__).resolve().parent.parent / "assets" / "dia"
# ドット絵の拡大率（整数倍にすると、ドットがにじまずくっきり見える）
PIXEL_SCALE = 3
# 画像を収める枠（幅×高さ）。のぞき込みの絵（48×37 ドット）を3倍にした大きさ。
FRAME_WIDTH = 48 * PIXEL_SCALE
FRAME_HEIGHT = dia_motion.PEEK_HEIGHT * PIXEL_SCALE
# 記入欄の上の縁が、ダイアの絵の上から何 px 目に来るか
EDGE_PX = dia_motion.PEEK_EDGE * PIXEL_SCALE
# アニメの見た目を確かめる間隔（ミリ秒）。落ちる・登る間はなめらかにするため短くする
TICK_MS = 40
ACT_TICK_MS = 16
# これ以上マウスを動かしたらドラッグとみなす（px）
DRAG_START_PX = 10


def find_image(state: str, asset_dir: Path = ASSET_DIR) -> Path | None:
    for name in (state, "normal"):
        for suffix in (".gif", ".png"):
            candidate = asset_dir / f"{name}{suffix}"
            if candidate.exists():
                return candidate
    return None


def fit_size(original: QSize) -> QSize:
    if original.isEmpty():
        return QSize(FRAME_WIDTH, FRAME_HEIGHT)
    return original.scaled(FRAME_WIDTH, FRAME_HEIGHT, Qt.AspectRatioMode.KeepAspectRatio)


class DiaStage(QWidget):
    """ドラッグ・落下・はしごの間だけ、ウィンドウ全体にかぶせてダイアを描く透明な舞台。"""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.pixmap: QPixmap | None = None
        self.where = QPoint()
        self.ladder: tuple[int, int] | None = None  # (左端, 上端)
        self._ladder_cache: dict[int, QPixmap] = {}
        self.palette_colors: dict[str, str] = {}
        self.hide()

    def show_frame(self, pixmap: QPixmap, x: int, y: int, ladder: tuple[int, int] | None = None) -> None:
        self.setGeometry(self.parentWidget().rect())
        self.pixmap, self.where, self.ladder = pixmap, QPoint(x, y), ladder
        if self.isHidden():
            self.show()
        self.raise_()
        self.update()

    def _ladder_pixmap(self, height: int) -> QPixmap:
        pixmap = self._ladder_cache.get(height)
        if pixmap is None:
            image = QImage(48, height, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
            for y, row in enumerate(dia_motion.ladder_rows(height)):
                for x, c in enumerate(row):
                    if c != ".":
                        image.setPixel(x, y, int("ff" + self.palette_colors[c][1:], 16))
            pixmap = QPixmap.fromImage(image).scaled(
                48 * PIXEL_SCALE, height * PIXEL_SCALE,
                Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation,
            )
            self._ladder_cache = {height: pixmap}  # はしごの長さはほぼ同じなので、1つだけ覚えておく
        return pixmap

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        if self.ladder is not None:  # はしごはダイアの後ろ
            left, top = self.ladder
            height = max(1, -(-(self.height() - top) // PIXEL_SCALE))
            painter.drawPixmap(left, top, self._ladder_pixmap(height))
        if self.pixmap is not None:
            painter.drawPixmap(self.where, self.pixmap)
        painter.end()


class SpeechBubble(QLabel):
    """ダイアの吹き出し。せりふをゲームのように1文字ずつ出す（音なし）。クリックで全部出る。"""

    TAIL = 12  # しっぽの長さ（px）

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("diaMessage")
        self.setWordWrap(True)
        self.setContentsMargins(self.TAIL + 12, 8, 12, 8)
        self.setMinimumHeight(52)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("クリックで全部表示")
        self.full_text = ""
        self.shown = 0
        self.delays: list[int] = []
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._next)
        self.fill = QColor("#f8f9fb")
        self.line = QColor("#9aaabb")

    def set_colors(self, fill: str, line: str) -> None:
        self.fill, self.line = QColor(fill), QColor(line)
        self.update()

    def say(self, message: str) -> None:
        if message == self.full_text:
            return
        self.full_text = message
        self.delays = dia_motion.typing_delays(message)
        self.shown = 0
        self.setText("")
        self.setAccessibleName(f"ダイア：「{message}」")
        self.timer.start(120)

    def finish(self) -> None:
        self.timer.stop()
        self.shown = len(self.full_text)
        self.setText(self.full_text)

    def _next(self) -> None:
        self.shown += 1
        self.setText(self.full_text[:self.shown])
        if self.shown < len(self.full_text):
            self.timer.start(self.delays[self.shown - 1])

    def mousePressEvent(self, event) -> None:
        self.finish()
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        body = QRectF(self.TAIL + 1, 1, self.width() - self.TAIL - 2, self.height() - 2)
        path = QPainterPath()
        path.addRoundedRect(body, 14, 14)
        tail = QPainterPath()  # しっぽはダイアのほう（左下）へ
        bottom = self.height() - 12 - 7
        tail.moveTo(body.left() + 2, bottom - 7)
        tail.lineTo(1, bottom)
        tail.lineTo(body.left() + 2, bottom + 7)
        tail.closeSubpath()
        path = path.united(tail)
        painter.setPen(QPen(self.line, 2))
        painter.setBrush(self.fill)
        painter.drawPath(path)
        painter.end()
        super().paintEvent(event)


class DiaPanel(QWidget):
    """ダイアの段：左にのぞき込むダイア（絵は記入欄の縁にかかるよう、ページの上に置く）、右に吹き出し。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("diaPanel")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        layout = QHBoxLayout(self)
        # 吹き出しは記入欄の縁より少し上に。ダイアの絵の分だけ左をあける
        layout.setContentsMargins(FRAME_WIDTH + 18, 4, 0, 20)
        self.setMinimumHeight(EDGE_PX)
        # ダイアの絵は、この段からはみ出して記入欄の縁に重なるので、ページ（親）の上に置く
        self.picture = QLabel(parent)
        self.picture.setFixedSize(FRAME_WIDTH, FRAME_HEIGHT)
        self.picture.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom)
        self.picture.setAccessibleName("ダイアちゃん")
        font = self.picture.font()
        font.setPointSize(font.pointSize() + 6)
        self.picture.setFont(font)
        self.bubble = SpeechBubble()
        layout.addWidget(self.bubble, 1, Qt.AlignmentFlag.AlignBottom)
        self.state = ""
        self.image_path: Path | None = None
        self.movie: QMovie | None = None
        # ドット絵アニメ
        self.sprite = dia_motion.load_sprite()
        self.personality = None
        self.accent: str | None = None
        self.timeline: list[dict] = []
        self.after_timeline: str | None = None  # 1回だけの動きのあとにもどる mode
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self._tick)
        self._shown_key = None
        self._pixmaps: dict[str, QPixmap] = {}
        # さわったときの反応
        self.loop = True
        self.tap_times: list[float] = []
        self.press: QPoint | None = None   # マウスを押した場所（ウィンドウの座標）
        self.act: dict | None = None       # ドラッグ・落下・はしごの最中の情報
        self.stage: DiaStage | None = None
        self.picture.installEventFilter(self)
        if self.sprite is not None:
            self.picture.setCursor(Qt.CursorShape.OpenHandCursor)
            self.picture.setToolTip("クリックやドラッグで、ダイアにさわれます")

    # ---------------------------------------------------------------- ドット絵アニメ

    def place_picture(self, card_left: int, card_top: int) -> None:
        """記入欄の左上（ページの座標）に合わせて、ダイアを縁からのぞかせる。"""
        self.picture.move(card_left + 8, card_top - EDGE_PX)
        self.picture.raise_()

    def set_growth(self, personality, accent: str | None) -> None:
        """育った性格と色を受け取る。変わったら、今の動きを新しい性格で作り直す。"""
        if personality == self.personality and accent == self.accent:
            return
        self.personality = personality
        self.accent = accent
        self._pixmaps.clear()
        self._shown_key = None
        if self.sprite is not None and self.state and self.after_timeline is None and self.act is None:
            self._play(dia_motion.routine(self.state, self._traits()), loop=True)

    def celebrate(self) -> None:
        """「これで完了」の喜び。1回ジャンプしたら、書いたあとの様子にもどる。"""
        if self.sprite is None:
            return
        self.state = "happy"
        self._play(dia_motion.joy_timeline(self._traits()), loop=False)
        self.after_timeline = "happy"

    def _traits(self) -> dict:
        if self.personality is None:
            return {"energy": 0.0, "warmth": 0.0, "support": 0.0, "seed": 0}
        return dia_motion._p(self.personality)

    def _play(self, timeline: list[dict], loop: bool) -> None:
        # ふだんは記入欄の上からのぞき込む。ドラッグ・落下・はしごの間（act あり）は全身
        self.timeline = dia_motion.peek_timeline(timeline) if self.act is None else timeline
        self.loop = loop
        self.after_timeline = None
        self.clock.start()
        self._tick()
        if not self.timer.isActive():
            self.timer.start()

    def _tick(self) -> None:
        if self.act is not None and self.act["phase"] == "drop":
            self._tick_drop()
            return
        if not self.timeline:
            return
        elapsed = self.clock.elapsed()
        total = dia_motion.total_ms(self.timeline)
        if elapsed >= total:
            if self.after_timeline is not None:
                mode, self.after_timeline = self.after_timeline, None
                self._play(dia_motion.routine(mode, self._traits()), loop=True)
                return
            if self.loop:
                self.clock.start()
                elapsed = 0
        self._draw(dia_motion.state_at(self.timeline, elapsed))

    def _draw(self, state: dict) -> None:
        if self.act is not None:  # ドラッグ中は、舞台の上に描く
            self.stage.show_frame(self._pixmap(state), self.act["x"], self.act["y"])
            return
        key = repr(sorted(state.items()))
        if key == self._shown_key:
            return
        self.picture.setPixmap(self._pixmap(state, peek=True))
        self._shown_key = key

    def _pixmap(self, state: dict, peek: bool = False) -> QPixmap:
        key = repr(sorted(state.items())) + ("peek" if peek else "")
        pixmap = self._pixmaps.get(key)
        if pixmap is None:
            size = self.sprite["size"]
            grid = dia_motion.peek_grid(self.sprite, state) if peek else dia_motion.compose_grid(self.sprite, state)
            data = dia_motion.paint(self.sprite, grid, self.accent)
            height = len(grid)
            image = QImage(data, size, height, size * 4, QImage.Format.Format_RGBA8888).copy()
            pixmap = QPixmap.fromImage(image).scaled(
                size * PIXEL_SCALE, height * PIXEL_SCALE,
                Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation,
            )
            self._pixmaps[key] = pixmap
        return pixmap

    # ---------------------------------------------------------------- さわる

    def eventFilter(self, watched, event) -> bool:
        if watched is not self.picture or self.sprite is None or not self.state:
            return super().eventFilter(watched, event)
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            if self.act is None:
                self.press = self._window_point(event)
            return True
        if kind == QEvent.Type.MouseMove and self.press is not None:
            point = self._window_point(event)
            if self.act is None and (point - self.press).manhattanLength() > DRAG_START_PX:
                self._start_drag()
            if self.act is not None and self.act["phase"] == "drag":
                self.act["x"] = point.x() - self.act["grab"].x()
                self.act["y"] = point.y() - self.act["grab"].y()
                self._tick()
            return True
        if kind == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            if self.press is not None:
                self.press = None
                if self.act is not None and self.act["phase"] == "drag":
                    self._drop()
                elif self.act is None:
                    self.tap()
            return True
        return super().eventFilter(watched, event)

    def _window_point(self, event) -> QPoint:
        return self.picture.mapTo(self.window(), event.position().toPoint())

    def _home(self) -> QPoint:
        """全身の絵の左上（ウィンドウの座標）。のぞき込んでいる体の位置＝記入欄のうしろ。"""
        return self.picture.mapTo(self.window(), QPoint(0, dia_motion.peek_home_offset() * PIXEL_SCALE))

    def _play_once(self, timeline: list[dict]) -> None:
        """1回だけの反応。終わったら今の様子（waiting / happy）のくり返しにもどる。"""
        self._play(timeline, loop=False)
        self.after_timeline = self.state

    def tap(self, now_ms: float | None = None) -> str:
        """クリックされた。すばやく連打されると目を回す。どちらの反応かを返す。"""
        now = time.monotonic() * 1000 if now_ms is None else now_ms
        self.tap_times = [t for t in self.tap_times if now - t < 3000] + [now]
        kind = dia_motion.tap_kind(self.tap_times)
        if kind == "dizzy":
            self.tap_times = []
            self._play_once(dia_motion.dizzy_timeline(self._traits()))
        else:
            self._play_once(dia_motion.poke_timeline(self._traits()))
        return kind

    def _start_drag(self) -> None:
        if self.stage is None:
            self.stage = DiaStage(self.window())
            self.stage.palette_colors = self.sprite["palette"]
        home = self._home()
        self.act = {"phase": "drag", "grab": self.press - home, "x": home.x(), "y": home.y()}
        self.picture.setPixmap(QPixmap())  # ダイアは舞台へ移る
        self._shown_key = None
        self.picture.setCursor(Qt.CursorShape.ClosedHandCursor)
        self._play(dia_motion.dangle_timeline(self._traits()), loop=True)

    def _drop(self) -> None:
        """放したら、ウィンドウの下へ落ちて消え、はしごで元の場所まで登ってくる。"""
        self.act.update(phase="drop", start=self.act["y"], began=QElapsedTimer())
        self.act["began"].start()
        self.timer.setInterval(ACT_TICK_MS)
        self._tick()

    def _tick_drop(self) -> None:
        home = self._home()
        frame = dia_motion.drop_frame(
            self._traits(), self.act["began"].elapsed(), self.act["start"], self.stage.height(), home.y(),
        )
        x = home.x() if frame["atHome"] else self.act["x"]
        ladder = (home.x(), frame["ladder"]) if frame["ladder"] is not None else None
        self.stage.show_frame(self._pixmap(frame["state"]), x, frame["y"], ladder)
        if frame["phase"] != "done":
            return
        self.act = None
        self.stage.hide()
        self.timer.setInterval(TICK_MS)
        self.picture.setCursor(Qt.CursorShape.OpenHandCursor)
        self._play_once(dia_motion.back_timeline(self._traits()))

    # ---------------------------------------------------------------- 表示

    def show_reaction(self, reaction: DiaReaction) -> None:
        self.bubble.say(reaction.message)
        if self.sprite is not None:
            changed = reaction.state != self.state
            self.state = reaction.state
            # 反応やドラッグの最中なら、終わってから新しい様子にする
            if changed and self.after_timeline is None and self.act is None:
                self._play(dia_motion.routine(reaction.state, self._traits()), loop=True)
            return
        self.state = reaction.state
        image = find_image(reaction.state)
        if image == self.image_path and image is not None:
            return  # 同じ画像なら、アニメーションを最初からやり直さない
        self._clear_picture()
        self.image_path = image
        if image is None:
            self.picture.setText(reaction.face)
        elif image.suffix == ".gif":
            self._show_movie(image, reaction.face)
        else:
            self._show_still(image, reaction.face)

    def _clear_picture(self) -> None:
        if self.movie is not None:
            self.movie.stop()
            self.picture.setMovie(None)
            self.movie.deleteLater()
            self.movie = None
        self.picture.setPixmap(QPixmap())
        self.picture.setText("")

    def _show_movie(self, image: Path, fallback: str) -> None:
        movie = QMovie(str(image), parent=self)
        if not movie.isValid():
            movie.deleteLater()
            self.picture.setText(fallback)
            return
        movie.setScaledSize(fit_size(QImageReader(str(image)).size()))
        self.movie = movie
        self.picture.setMovie(movie)
        movie.start()

    def _show_still(self, image: Path, fallback: str) -> None:
        pixmap = QPixmap(str(image))
        if pixmap.isNull():
            self.picture.setText(fallback)
            return
        self.picture.setPixmap(pixmap.scaled(
            fit_size(pixmap.size()),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        ))
