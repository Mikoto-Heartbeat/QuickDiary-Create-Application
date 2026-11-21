"""Quick Diaries desktop prototype (macOS first)."""

import sys

from PySide6.QtWidgets import QApplication

from models.database import initialize_database
from pages.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Quick Diaries")
    app.setOrganizationName("QuickDiaries")
    initialize_database()
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
