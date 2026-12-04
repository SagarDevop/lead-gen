"""Per-client Campaign Analytics view."""

from typing import Optional
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.database import Database


class AnalyticsView(QWidget):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.client_id: Optional[int] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Client Outreach Analytics")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        grid = QGridLayout()
        self.cards = {}
        for idx, (k, label) in enumerate([
            ("total_contacts", "Total Contacts"),
            ("sent_contacts", "Total Sent"),
            ("replied_contacts", "Total Replied"),
            ("reply_rate", "Reply Rate"),
        ]):
            card = QFrame()
            card.setObjectName("Card")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(16, 14, 16, 14)
            c_lay.addWidget(QLabel(label))
            val = QLabel("0")
            val.setObjectName("KpiValue")
            c_lay.addWidget(val)
            self.cards[k] = val
            grid.addWidget(card, 0, idx)
        layout.addLayout(grid)

        layout.addWidget(QLabel("Campaign Performance History"))
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Campaign", "Audience", "Status", "Total", "Sent", "Replied", "Failed"]
        )
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table, 1)

    def refresh(self, client_id: Optional[int]) -> None:
        self.client_id = client_id
        if not client_id:
            for v in self.cards.values():
                v.setText("0")
            self.table.setRowCount(0)
            return
        stats = self.db.get_client_analytics(client_id)
        for k, lbl in self.cards.items():
            lbl.setText(f"{stats[k]}%" if k == "reply_rate" else str(stats[k]))

        camps = self.db.get_campaigns(client_id)
        self.table.setRowCount(len(camps))
        for idx, c in enumerate(camps):
            self.table.setItem(idx, 0, QTableWidgetItem(c["name"]))
            self.table.setItem(idx, 1, QTableWidgetItem(c.get("audience_name", "")))
            self.table.setItem(idx, 2, QTableWidgetItem(c["status"]))
            self.table.setItem(idx, 3, QTableWidgetItem(str(c["total_contacts"])))
            self.table.setItem(idx, 4, QTableWidgetItem(str(c["sent_count"])))
            self.table.setItem(idx, 5, QTableWidgetItem(str(c["replied_count"])))
            self.table.setItem(idx, 6, QTableWidgetItem(str(c["failed_count"])))
