"""ダイアちゃんの表示パネル。

assets/dia/ から、次の順で最初に見つかった画像を表示する。
  1. <state>.gif / <state>.png   （状態ごとの画像。state は waiting / happy / excited / celebrate）
  2. normal.gif / normal.png     （通常時の画像。状態別の画像がまだない間の仮表示）
どれもなければ仮の顔文字を表示する。GIF はアニメーションとして再生する。
"""

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImageReader, QMovie, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy

from services.dia import DiaReaction

ASSET_DIR = Path(__file__).resolve().parent.parent / "assets" / "dia"
# 画像を収める枠（幅×高さ）。縦長の立ち絵も、正方形の画像も縦横比を保って収める。
FRAME_WIDTH = 108
FRAME_HEIGHT = 150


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

    def show_reaction(self, reaction: DiaReaction) -> None:
        self.state = reaction.state
        self.bubble.setText(f"ダイア：「{reaction.message}」")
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
