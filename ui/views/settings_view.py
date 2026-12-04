"""Application Settings view."""

from PySide6.QtWidgets import (
    QFormLayout,
    QFrame,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core import ai_service
from core.database import Database


class SettingsView(QWidget):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Application Settings")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(12)

        self.spn_min_delay = QSpinBox()
        self.spn_min_delay.setRange(2, 60)
        self.spn_max_delay = QSpinBox()
        self.spn_max_delay.setRange(3, 120)

        self.lbl_db = QLabel(self.db.db_path)
        self.lbl_db.setObjectName("MutedText")

        self.lbl_ai = QLabel("Configured (.env GEMINI_API_KEY)" if ai_service.is_ai_configured() else "Not configured (Optional)")
        self.lbl_ai.setObjectName("MutedText")

        form.addRow("Anti-Ban Min Delay (seconds):", self.spn_min_delay)
        form.addRow("Anti-Ban Max Delay (seconds):", self.spn_max_delay)
        form.addRow("Local SQLite Database:", self.lbl_db)
        form.addRow("Gemini AI (Optional):", self.lbl_ai)

        btn_save = QPushButton("Save Settings")
        btn_save.setObjectName("PrimaryButton")
        btn_save.clicked.connect(self._save)
        form.addRow("", btn_save)

        layout.addWidget(card)
        layout.addStretch()

    def refresh(self, _client_id=None) -> None:
        self.spn_min_delay.setValue(int(self.db.get_setting("anti_ban_min_delay", "6") or 6))
        self.spn_max_delay.setValue(int(self.db.get_setting("anti_ban_max_delay", "10") or 10))

    def _save(self) -> None:
        min_d = self.spn_min_delay.value()
        max_d = max(min_d, self.spn_max_delay.value())
        self.db.set_setting("anti_ban_min_delay", str(min_d))
        self.db.set_setting("anti_ban_max_delay", str(max_d))
        QMessageBox.information(self, "Saved", "Settings saved locally.")
