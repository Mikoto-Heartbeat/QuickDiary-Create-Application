"""Mac 版の画面が組み立てられ、「これで完了」で虹色のしずく→ドクンの演出が動くかの確認（画面は出さない）。"""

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
    # 1〜2. しずくはページの真ん中から、いちばん奥（ページ）に描かれて落ちる。記入欄は少し透ける
    page = window.diary_page
    assert page.drop is not None and page.drop["x"] == page.width() / 2
    assert page.drop["y"] >= page.height() / 2 - 1
    assert window.pulse.frame["beat"] == 0
    assert "rgba(" in window.styleSheet()
    beats = []
    for _ in range(80):
        beats.append(window.pulse.frame["beat"])
        if not window.pulse.running:
            break
        wait(50)
    assert not window.pulse.running
    # 3〜4. 着地したらドクン。終わったら記入欄は元どおり
    assert max(beats) > 0.5
    assert page.drop is None and window.styleSheet() == window._style
    assert window.diary_page.pool_level == pytest.approx(pulse.pool_ratio(1))
    # せりふは1文字ずつ。クリックすると全部出る
    window.dia.bubble.finish()
    assert window.dia.bubble.text() == window._celebration.message
