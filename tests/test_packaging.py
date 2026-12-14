"""配布用アプリまわり（ダイア画像の選び方）のテスト。"""

from pages.dia_widget import find_image


def test_state_image_wins_over_normal(tmp_path):
    (tmp_path / "normal.gif").write_bytes(b"x")
    (tmp_path / "happy.png").write_bytes(b"x")
    assert find_image("happy", tmp_path) == tmp_path / "happy.png"


def test_falls_back_to_normal_gif(tmp_path):
    (tmp_path / "normal.gif").write_bytes(b"x")
    assert find_image("waiting", tmp_path) == tmp_path / "normal.gif"


def test_no_images_means_face_text(tmp_path):
    assert find_image("waiting", tmp_path) is None


def test_bundled_normal_gif_exists():
    assert find_image("waiting").name == "normal.gif"
