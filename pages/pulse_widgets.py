"""日記の滴だまり（画面の下）と、「これで完了」のときの 虹色のしずく → ぽちゃん → ドクン の演出。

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
    """「今夜の日記」のページ。うしろに、日記の数だけたまった滴だまりをうっすら描く。

    「これで完了」のときの虹色のしずくも、ここに描く。このページの上に記入欄やダイアが重なるので、
    しずくはいちばん奥（記入欄やダイアの後ろ）を落ちていく。
    """

    def __init__(self) -> None:
        super().__init__()
        self.pool_colors: list[str] = []
        self.pool_level = 0.0          # 画面の高さに対する割合
        self.splash: float | None = None
        self.ripple_x = 0.0
        self.drop: dict | None = None  # 落ちている虹色のしずく {x, y, scale, t, glow}

    def set_pool(self, colors: list[str], level: float | None = None) -> None:
        self.pool_colors = colors
        self.pool_level = pulse.pool_ratio(len(colors)) if level is None else level
        self.update()

    def surface_y(self) -> float:
        return self.height() * (1 - self.pool_level)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.drop is not None:
            draw_rainbow_drop(painter, self.drop)
        if not self.pool_colors or self.pool_level <= 0:
            painter.end()
            return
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


def drop_path(x: float, y: float, r: float) -> QPainterPath:
    """しずく形。x, y は丸い部分の中心、r は丸い部分の半径。"""
    path = QPainterPath(QPointF(x, y - r * 2.3))
    path.cubicTo(x + r * 0.4, y - r * 1.4, x + r, y - r * 0.6, x + r, y)
    path.arcTo(QRectF(x - r, y - r, 2 * r, 2 * r), 0, -180)
    path.cubicTo(x - r, y - r * 0.6, x - r * 0.4, y - r * 1.4, x, y - r * 2.3)
    return path


def draw_rainbow_drop(painter: QPainter, drop: dict) -> None:
    """虹色に光りながら落ちていく、大きなしずく。"""
    x, y, t, shine = drop["x"], drop["y"], drop["t"], drop["glow"]
    r = pulse.DROP_RADIUS * drop["scale"]
    if r <= 0.5:
        return
    stops = pulse.rainbow_stops(t)
    painter.save()
    # まわりの光（虹のまん中の色で、きらきら強くなったり弱くなったり）
    halo = QColor(stops[len(stops) // 2][1])
    center = QPointF(x, y - r * 0.6)
    reach = r * (1.6 + 1.6 * shine)
    light = QRadialGradient(center, reach)
    halo.setAlphaF(0.55 * shine)
    light.setColorAt(0, halo)
    halo.setAlphaF(0)
    light.setColorAt(1, halo)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(light)
    painter.drawEllipse(center, reach, reach)
    path = drop_path(x, y, r)
    gradient = QLinearGradient(x - r, y - r * 2.3, x + r, y + r)
    for offset, color in stops:
        gradient.setColorAt(offset, QColor(color))
    painter.setBrush(gradient)
    painter.setPen(QPen(QColor(255, 255, 255, round(255 * (0.5 + 0.4 * shine))), 2))  # 光のふち
    painter.drawPath(path)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 191))  # つやの点
    painter.translate(x - r * 0.4, y - r * 0.3)
    painter.rotate(math.degrees(-0.4))
    painter.drawEllipse(QPointF(0, 0), r * 0.2, r * 0.3)
    painter.restore()


class PulseOverlay(QWidget):
    """ウィンドウ全体にかぶせる透明な板。しずくが着地した瞬間の「ドクン」（気持ちの色の広がり）を描く。

    しずくそのものは DiaryPage（いちばん奥）に描かせる。落ちている間は、記入欄を少し透けさせる。
    """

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
        self.see_through = lambda on: None  # 記入欄を透けさせる／戻す（MainWindow が差しかえる）
        self.hide()

    @property
    def running(self) -> bool:
        return self.timer.isActive()

    def play(self, page: DiaryPage, color: str, colors_after: list[str]) -> None:
        """page の真ん中から虹色のしずくを落とし、着地したら color で「ドクン」。"""
        self.page, self.color = page, color
        self.level_before = page.pool_level
        self.level_after = pulse.pool_ratio(len(colors_after))
        page.pool_colors = colors_after
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.see_through(True)
        self.clock.start()
        self.timer.start()
        self._tick()

    def _tick(self) -> None:
        page = self.page
        t = self.clock.elapsed()
        page.pool_level = self.level_before
        drop_x = page.width() / 2
        surface = page.surface_y()
        self.frame = pulse.completion_frame(t, page.height() / 2, surface)
        window = self.parentWidget()  # この板はウィンドウと同じ大きさ・同じ座標
        self.center = QPointF(page.mapTo(window, QPointF(drop_x, surface)))
        frame = self.frame
        if frame["drop"] is None:
            page.drop = None
            self.see_through(False)
        else:
            page.drop = {"x": drop_x, "y": frame["drop"], "scale": frame["scale"], "t": t, "glow": frame["glow"]}
        page.splash = frame["splash"]
        page.ripple_x = drop_x
        page.pool_level = self.level_before + (self.level_after - self.level_before) * frame["fill"]
        page.update()
        self.update()
        if frame["done"]:
            self.timer.stop()
            page.drop = None
            page.splash = None
            page.pool_level = self.level_after
            page.update()
            self.see_through(False)
            self.hide()

    def paintEvent(self, _event) -> None:
        if self.frame is None or self.frame["beat"] <= 0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        beat = self.frame["beat"]
        radius = pulse.beat_radius(beat) * math.hypot(self.width(), self.height())
        gradient = QRadialGradient(self.center, radius)
        gradient.setColorAt(0, QColor(self.color))
        clear = QColor(self.color)
        clear.setAlpha(0)
        gradient.setColorAt(1, clear)
        painter.setOpacity(pulse.BEAT_ALPHA * beat)
        painter.fillRect(self.rect(), gradient)
        painter.end()
