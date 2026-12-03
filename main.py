"""Quick Diaries desktop prototype (macOS first)."""

import sys


def _register_night_reminder() -> None:
    """配布用アプリ（PyInstaller で固めた .app）のときだけ、夜のリマインドを自動登録する。

    開発中（python main.py）は scripts/install_night_reminder.py で登録する。
    """
    if sys.platform != "darwin" or not getattr(sys, "frozen", False):
        return
    try:
        from services.night_reminder import ensure_registered_for_app

        ensure_registered_for_app(sys.executable)
    except Exception as error:  # noqa: BLE001 - リマインド登録の失敗で日記を止めない
        print(f"夜のリマインドを登録できませんでした: {error}", file=sys.stderr)


def main(argv: list[str]) -> int:
    if "--night-reminder" in argv:
        # launchd から毎晩呼ばれる。画面は出さずに、未記入なら通知だけ出す。
        from services.night_reminder import main as night_reminder_main

        return night_reminder_main([arg for arg in argv[1:] if arg != "--night-reminder"])

    from PySide6.QtWidgets import QApplication

    from models.database import initialize_database
    from pages.main_window import MainWindow

    app = QApplication(argv)
    app.setApplicationName("Quick Diaries")
    app.setOrganizationName("QuickDiaries")
    initialize_database()
    window = MainWindow()
    window.show()
    _register_night_reminder()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
