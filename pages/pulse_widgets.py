"""日記の滴だまり（画面の下）と、「これで完了」のときの ドクン、ドクン → ぽちゃん の演出。

計算は services/pulse.py（iPhone 版 web/logic/pulse.js と同じ）。ここは描くだけ。
"""

import math

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from services import pulse

FRAME_MS = 16


class DiaryPage(QWidget):
    """「今夜の日記」のページ。うしろに、日記の数だけたまった滴だまりをうっすら描く。"""

    def __init__(self) -> None:
        super().__init__()
        self.pool_colors: list[str] = []
        self.pool_level = 0.0          # 画面の高さに対する割合
        self.splash: float | None = None
        self.ripple_x = 0.0

    def set_pool(self, colors: list[str], level: float | None = None) -> None:
        self.pool_colors = colors
        self.pool_level = pulse.pool_ratio(len(colors)) if level is None else level
        self.update()

    def surface_y(self) -> float:
        return self.height() * (1 - self.pool_level)

    def paintEvent(self, _event) -> None:
        if not self.pool_colors or self.pool_level <= 0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        top = self.surface_y()
        gradient = QLinearGradient(0, top, 0, h)
        for offset, color in pulse.pool_stops(self.pool_colors):
            gradient.setColorAt(offset, QColor(color))
        path = QPainterPath(QPointF(0, h))
        x = 0
        while x <= w:
            path.lineTo(x, top + pulse.pool_wave(x / w, self.splash))
            x += 4
        path.lineTo(w, top + pulse.pool_wave(1, self.splash))
        path.lineTo(w, h)
        path.closeSubpath()
        painter.setOpacity(pulse.POOL_ALPHA)
        painter.fillPath(path, gradient)
        if self.splash is not None:
            radius, alpha = pulse.ripple(self.splash)
            painter.setOpacity(alpha)
            painter.setPen(QPen(QColor(self.pool_colors[-1]), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(self.ripple_x, top), radius, radius / 4)
        painter.end()


def drop_path(x: float, y: float) -> QPainterPath:
    """しずく形。x, y は丸い部分の中心。"""
    r = pulse.DROP_RADIUS
    path = QPainterPath(QPointF(x, y - r * 2.3))
    path.cubicTo(x + r * 0.4, y - r * 1.4, x + r, y - r * 0.6, x + r, y)
    path.arcTo(QRectF(x - r, y - r, 2 * r, 2 * r), 0, -180)
    path.cubicTo(x - r, y - r * 0.6, x - r * 0.4, y - r * 1.4, x, y - r * 2.3)
    return path


class PulseOverlay(QWidget):
    """ウィンドウ全体にかぶせる透明な板。鼓動の色の広がりと、落ちていく滴を描く。"""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.setInterval(FRAME_MS)
        self.timer.timeout.connect(self._tick)
        self.page: DiaryPage | None = None
        self.color = "#9aaabb"
        self.level_before = self.level_after = 0.0
        self.frame: dict | None = None
        self.center = QPointF()
        self.drop_x = 0.0
        self.hide()

    @property
    def running(self) -> bool:
        return self.timer.isActive()

    def play(self, page: DiaryPage, color: str, colors_after: list[str], center: QPointF,
             drop_x: float, drop_from: float) -> None:
        """center：鼓動の中心、drop_x / drop_from：滴が落ち始める場所（どちらもこの板の座標）。"""
        self.page, self.color = page, color
        self.level_before = page.pool_level
        self.level_after = pulse.pool_ratio(len(colors_after))
        page.pool_colors = colors_after
        self.center, self.drop_x, self.drop_from = center, drop_x, drop_from
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.clock.start()
        self.timer.start()
        self._tick()

    def _tick(self) -> None:
        page = self.page
        page.pool_level = self.level_before
        window = self.parentWidget()  # この板はウィンドウと同じ大きさ・同じ座標
        surface = page.mapTo(window, QPointF(0, page.surface_y())).y()
        self.frame = pulse.completion_frame(self.clock.elapsed(), self.drop_from, surface)
        page.splash = self.frame["splash"]
        page.ripple_x = page.mapFrom(window, QPointF(self.drop_x, 0)).x()
        page.pool_level = self.level_before + (self.level_after - self.level_before) * self.frame["fill"]
        page.update()
        self.update()
        if self.frame["done"]:
            self.timer.stop()
            page.splash = None
            page.pool_level = self.level_after
            page.update()
            self.hide()

    def paintEvent(self, _event) -> None:
        if self.frame is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        beat = self.frame["beat"]
        if beat > 0:
            radius = pulse.beat_radius(beat) * math.hypot(self.width(), self.height())
            gradient = QRadialGradient(self.center, radius)
            gradient.setColorAt(0, QColor(self.color))
            clear = QColor(self.color)
            clear.setAlpha(0)
            gradient.setColorAt(1, clear)
            painter.setOpacity(pulse.BEAT_ALPHA * beat)
            painter.fillRect(self.rect(), gradient)
            painter.setOpacity(1)
        if self.frame["drop"] is not None:
            path = drop_path(self.drop_x, self.frame["drop"])
            painter.setPen(QPen(QColor(43, 35, 70, 140), 1.5))
            painter.setBrush(QColor(self.color))
            painter.drawPath(path)
            r = pulse.DROP_RADIUS
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, 178))
            painter.drawEllipse(QPointF(self.drop_x - r * 0.35, self.frame["drop"] - r * 0.2), r * 0.25, r * 0.25)
        painter.end()
