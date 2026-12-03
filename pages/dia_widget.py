"""ダイアちゃんの表示パネル。

assets/dia/<state>.png があればその画像を、なければ仮の顔文字を表示する。
state は services/dia.py の DiaReaction.state（waiting / happy / excited / celebrate）。
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy

from services.dia import DiaReaction

ASSET_DIR = Path(__file__).resolve().parent.parent / "assets" / "dia"
IMAGE_SIZE = 96


class DiaPanel(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("diaPanel")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        layout = QHBoxLayout(self)
        self.picture = QLabel()
        self.picture.setFixedSize(IMAGE_SIZE, IMAGE_SIZE)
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

    def show_reaction(self, reaction: DiaReaction) -> None:
        self.state = reaction.state
        self.bubble.setText(f"ダイア：「{reaction.message}」")
        image = ASSET_DIR / f"{reaction.state}.png"
        pixmap = QPixmap(str(image)) if image.exists() else QPixmap()
        if pixmap.isNull():
            self.picture.setPixmap(QPixmap())
            self.picture.setText(reaction.face)
        else:
            self.picture.setText("")
            self.picture.setPixmap(pixmap.scaled(
                IMAGE_SIZE, IMAGE_SIZE,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ))
