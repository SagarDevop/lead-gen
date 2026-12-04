"""Dashboard view for the active client workspace."""

from typing import Callable, Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
)

from core.database import Database


class DashboardView(QWidget):
    def __init__(self, db: Database, navigate_callback: Callable[[str], None]):
        super().__init__()
        self.db = db
        self.navigate = navigate_callback
        self.client_id: Optional[int] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(18)

        # Header
        header_row = QHBoxLayout()
        self.title_lbl = QLabel("Workspace Dashboard")
        self.title_lbl.setObjectName("SectionTitle")
        self.subtitle_lbl = QLabel("Select a client workspace to view metrics and quick actions.")
        self.subtitle_lbl.setObjectName("MutedText")

        title_col = QVBoxLayout()
        title_col.addWidget(self.title_lbl)
        title_col.addWidget(self.subtitle_lbl)
        header_row.addLayout(title_col)
        header_row.addStretch()

        btn_new_client = QPushButton("+ Add New Client")
        btn_new_client.setObjectName("PrimaryButton")
        btn_new_client.clicked.connect(lambda: self.navigate("add_client"))
        header_row.addWidget(btn_new_client)
        layout.addLayout(header_row)

        # KPI Grid
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(14)
        self.kpi_labels = {}
        kpis = [
            ("total_contacts", "Total Contacts"),
            ("sent_contacts", "Messages Sent"),
            ("replied_contacts", "Replies Detected"),
            ("reply_rate", "Reply Rate"),
            ("total_templates", "Saved Templates"),
            ("total_campaigns", "Campaigns"),
            ("pending_contacts", "Pending Contacts"),
            ("upcoming_meetings", "Scheduled Meetings"),
        ]
        for idx, (key, title) in enumerate(kpis):
            card = QFrame()
            card.setObjectName("Card")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(16, 14, 16, 14)
            lbl_t = QLabel(title)
            lbl_t.setObjectName("MutedText")
            lbl_v = QLabel("0")
            lbl_v.setObjectName("KpiValue")
            c_lay.addWidget(lbl_t)
            c_lay.addWidget(lbl_v)
            self.kpi_labels[key] = lbl_v
            kpi_grid.addWidget(card, idx // 4, idx % 4)
        layout.addLayout(kpi_grid)

        # Quick Actions
        actions_card = QFrame()
        actions_card.setObjectName("Card")
        act_lay = QHBoxLayout(actions_card)
        act_lay.setContentsMargins(16, 14, 16, 14)
        act_lay.setSpacing(12)

        act_lbl = QLabel("Quick Actions:")
        act_lbl.setObjectName("CardTitle")
        act_lay.addWidget(act_lbl)

        for label, route, style in [
            ("Write Message Template", "message_studio", "PrimaryButton"),
            ("Scrape New Contacts", "scraper", ""),
            ("Launch Campaign", "campaigns", "SuccessButton"),
            ("View Contacts", "contacts", ""),
            ("Schedule Meeting", "meetings", ""),
        ]:
            btn = QPushButton(label)
            if style:
                btn.setObjectName(style)
            btn.clicked.connect(lambda _=False, r=route: self.navigate(r))
            act_lay.addWidget(btn)
        act_lay.addStretch()
        layout.addWidget(actions_card)

        # Recent Activity Table
        hist_lbl = QLabel("Recent Client Message Activity")
        hist_lbl.setObjectName("CardTitle")
        layout.addWidget(hist_lbl)

        self.activity_table = QTableWidget(0, 5)
        self.activity_table.setHorizontalHeaderLabels(["Contact", "Phone", "Status", "Direction", "Timestamp"])
        self.activity_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.activity_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.activity_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.activity_table.setAlternatingRowColors(True)
        layout.addWidget(self.activity_table, 1)

    def refresh(self, client_id: Optional[int]) -> None:
        self.client_id = client_id
        if not client_id:
            self.title_lbl.setText("No Client Selected")
            self.subtitle_lbl.setText("Click '+ Add New Client' to create your first workspace.")
            for lbl in self.kpi_labels.values():
                lbl.setText("0")
            self.activity_table.setRowCount(0)
            return

        client = self.db.get_client(client_id)
        if not client:
            return

        self.title_lbl.setText(f"{client['client_name']} — Workspace Dashboard")
        self.subtitle_lbl.setText(
            f"Brand: {client['brand_name']}  |  Category: {client['business_category'] or 'General'}  |  Location: {client['location'] or 'N/A'}"
        )

        stats = self.db.get_client_analytics(client_id)
        for k, lbl in self.kpi_labels.items():
            val = stats.get(k, 0)
            lbl.setText(f"{val}%" if k == "reply_rate" else str(val))

        history = self.db.get_message_history(client_id)[:25]
        self.activity_table.setRowCount(len(history))
        for r_idx, row in enumerate(history):
            self.activity_table.setItem(r_idx, 0, QTableWidgetItem(str(row.get("contact_name", ""))))
            self.activity_table.setItem(r_idx, 1, QTableWidgetItem(str(row.get("phone", ""))))
            self.activity_table.setItem(r_idx, 2, QTableWidgetItem(str(row.get("status", ""))))
            self.activity_table.setItem(r_idx, 3, QTableWidgetItem(str(row.get("direction", ""))))
            self.activity_table.setItem(r_idx, 4, QTableWidgetItem(str(row.get("created_at", ""))))
