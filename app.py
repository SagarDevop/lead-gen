"""Desktop application entry point for the Personal Multi-Client Outreach Manager."""

import sys
from PySide6.QtWidgets import QApplication

from core.database import Database
from ui.main_window import MainWindow
from ui.styles import DARK_STYLESHEET


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Outreach Manager")
    app.setStyleSheet(DARK_STYLESHEET)

    db = Database()
    window = MainWindow(db)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
