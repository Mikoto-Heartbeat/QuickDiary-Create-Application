"""Mac 版の画面が組み立てられ、「これで完了」で鼓動と滴の演出が動くかの確認（画面は出さない）。"""

import os

import pytest

if not os.environ.get("QT_QPA_PLATFORM"):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from services import dia_motion, pulse


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setenv("QUICK_DIARIES_DATA_DIR", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    from pages.main_window import MainWindow
    w = MainWindow()
    w.show()
    app.processEvents()
    yield w
    w.close()


def wait(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def test_card_is_half_the_window_and_dia_peeks_over_its_edge(window):
    wait(50)
    assert window.card.height() >= window.height() * 0.5 - 1
    picture = window.dia.picture.geometry()
    card = window.card.geometry()
    assert picture.top() + dia_motion.PEEK_EDGE * 3 == card.top()


def test_complete_plays_heartbeat_and_adds_a_drop(window):
    assert window.diary_page.pool_level == 0
    window.answers["good"].setPlainText("宿題が終わってうれしかった")
    window._complete_today()
    assert window.pulse.running
    wait(300)
    assert window.pulse.frame["beat"] > 0
    for _ in range(80):
        if not window.pulse.running:
            break
        wait(50)
    assert not window.pulse.running
    assert window.diary_page.pool_level == pytest.approx(pulse.pool_ratio(1))
    # せりふは1文字ずつ。クリックすると全部出る
    window.dia.bubble.finish()
    assert window.dia.bubble.text() == window._celebration.message
