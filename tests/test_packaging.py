"""配布用アプリまわり（ダイア画像の選び方・夜のリマインド登録）のテスト。"""

import plistlib

import pytest

from pages.dia_widget import find_image
from services import night_reminder


def test_state_image_wins_over_normal(tmp_path):
    (tmp_path / "normal.gif").write_bytes(b"x")
    (tmp_path / "happy.png").write_bytes(b"x")
    assert find_image("happy", tmp_path) == tmp_path / "happy.png"


def test_falls_back_to_normal_gif(tmp_path):
    (tmp_path / "normal.gif").write_bytes(b"x")
    assert find_image("celebrate", tmp_path) == tmp_path / "normal.gif"


def test_no_images_means_face_text(tmp_path):
    assert find_image("waiting", tmp_path) is None


def test_bundled_normal_gif_exists():
    assert find_image("waiting").name == "normal.gif"


@pytest.fixture
def fake_launchd(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(night_reminder, "PLIST", tmp_path / "agent.plist")
    monkeypatch.setattr(night_reminder, "LOG", tmp_path / "reminder.log")
    monkeypatch.setattr(night_reminder, "_launchctl", lambda *args: calls.append(args))
    return calls


def test_app_registers_reminder_once(fake_launchd):
    app = "/Applications/Quick Diaries.app/Contents/MacOS/Quick Diaries"
    assert night_reminder.ensure_registered_for_app(app) is True
    with night_reminder.PLIST.open("rb") as file:
        plist = plistlib.load(file)
    assert plist["ProgramArguments"] == [app, "--night-reminder"]
    assert plist["StartCalendarInterval"] == {"Hour": 22, "Minute": 0}
    # 同じ場所のアプリなら登録し直さない
    assert night_reminder.ensure_registered_for_app(app) is False


def test_moved_app_is_registered_again(fake_launchd):
    night_reminder.ensure_registered_for_app("/old/Quick Diaries")
    assert night_reminder.ensure_registered_for_app("/new/Quick Diaries") is True
    assert night_reminder.installed_program_args()[0] == "/new/Quick Diaries"
