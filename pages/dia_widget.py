"""ダイアちゃんの表示パネル。

ふだんは assets/dia/sprite.json のドット絵（48×48）を3倍に拡大して動かす
（計算は services/dia_motion.py。iPhone 版と同じ絵・同じ動き）。
- 今夜まだ書いていない（waiting）：のんびりしながら、ときどき手招きとあくび
- 書いた（happy）：のんびりして、ときどきあくび
- 「これで完了」を押した直後：ばんざいジャンプで喜んでから happy にもどる
動きの速さやしぐさは、育った性格（元気さ・おだやかさ・寄り添い度）で変わる。

sprite.json が読めないときだけ、以前の方式で assets/dia/ の画像を表示する。
  1. <state>.gif / <state>.png   （状態ごとの画像。state は waiting / happy）
  2. normal.gif / normal.png     （通常時の画像）
どれもなければ仮の顔文字を表示する。
"""

from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QSize, Qt, QTimer
from PySide6.QtGui import QImage, QImageReader, QMovie, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy

from services import dia_motion
from services.dia import DiaReaction

ASSET_DIR = Path(__file__).resolve().parent.parent / "assets" / "dia"
# ドット絵の拡大率（整数倍にすると、ドットがにじまずくっきり見える）
PIXEL_SCALE = 3
# 画像を収める枠（幅×高さ）。48×48 ドットを3倍にした大きさ。
FRAME_WIDTH = 144
FRAME_HEIGHT = 144
# アニメの見た目を確かめる間隔（ミリ秒）
TICK_MS = 40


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


class DiaPanel(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("diaPanel")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        layout = QHBoxLayout(self)
        self.picture = QLabel()
        self.picture.setFixedSize(FRAME_WIDTH, FRAME_HEIGHT)
        self.picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.picture.setAccessibleName("ダイアちゃん")
        font = self.picture.font()
        font.setPointSize(font.pointSize() + 6)
        self.picture.setFont(font)
        self.bubble = QLabel()
        self.bubble.setObjectName("diaMessage")
        self.bubble.setWordWrap(True)
        layout.addWidget(self.picture)
        layout.addWidget(self.bubble, 1)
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

    # ---------------------------------------------------------------- ドット絵アニメ

    def set_growth(self, personality, accent: str | None) -> None:
        """育った性格と色を受け取る。変わったら、今の動きを新しい性格で作り直す。"""
        if personality == self.personality and accent == self.accent:
            return
        self.personality = personality
        self.accent = accent
        self._pixmaps.clear()
        self._shown_key = None
        if self.sprite is not None and self.state and self.after_timeline is None:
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
        self.timeline = timeline
        self.loop = loop
        self.after_timeline = None
        self.clock.start()
        self._tick()
        if not self.timer.isActive():
            self.timer.start()

    def _tick(self) -> None:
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
        key = repr(sorted(state.items()))
        if key == self._shown_key:
            return
        pixmap = self._pixmaps.get(key)
        if pixmap is None:
            size = self.sprite["size"]
            data = dia_motion.paint(self.sprite, dia_motion.compose_grid(self.sprite, state), self.accent)
            image = QImage(data, size, size, size * 4, QImage.Format.Format_RGBA8888).copy()
            pixmap = QPixmap.fromImage(image).scaled(
                size * PIXEL_SCALE, size * PIXEL_SCALE,
                Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation,
            )
            self._pixmaps[key] = pixmap
        self.picture.setPixmap(pixmap)
        self._shown_key = key

    # ---------------------------------------------------------------- 表示

    def show_reaction(self, reaction: DiaReaction) -> None:
        self.bubble.setText(f"ダイア：「{reaction.message}」")
        if self.sprite is not None:
            changed = reaction.state != self.state
            self.state = reaction.state
            if changed and self.after_timeline is None:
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
