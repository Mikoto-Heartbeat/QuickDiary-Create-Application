"""Quick Diaries desktop prototype (macOS first)."""

import sys


def main(argv: list[str]) -> int:
    from PySide6.QtWidgets import QApplication

    from models.database import initialize_database
    from pages.main_window import MainWindow

    app = QApplication(argv)
    app.setApplicationName("Quick Diaries")
    app.setOrganizationName("QuickDiaries")
    initialize_database()
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
