"""Main PySide6 window with sidebar navigation and active client workspace switching."""

import os
from typing import Dict, Optional
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.database import Database
from ui.views.analytics_view import AnalyticsView
from ui.views.campaigns_view import CampaignsView
from ui.views.clients_view import AddClientView, AllClientsView
from ui.views.contacts_view import ContactsView
from ui.views.dashboard_view import DashboardView
from ui.views.meetings_view import MeetingsView
from ui.views.message_studio_view import MessageStudioView
from ui.views.scraper_view import ScraperView
from ui.views.settings_view import SettingsView


class MainWindow(QMainWindow):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.active_client_id: Optional[int] = None
        self.nav_buttons: Dict[str, QPushButton] = {}
        self.views: Dict[str, QWidget] = {}

        self.setWindowTitle("Outreach Command Center — Personal Multi-Client Manager")
        self.resize(1320, 820)
        icon_path = os.path.abspath("assets/icon.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self._build_ui()
        self._load_clients_dropdown()
        self.navigate("dashboard")

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        root_lay = QHBoxLayout(root)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(230)
        sb_lay = QVBoxLayout(sidebar)
        sb_lay.setContentsMargins(14, 18, 14, 18)
        sb_lay.setSpacing(6)

        app_title = QLabel("Outreach Manager")
        app_title.setObjectName("AppTitle")
        app_sub = QLabel("Local Multi-Client Desktop")
        app_sub.setObjectName("AppSubtitle")
        sb_lay.addWidget(app_title)
        sb_lay.addWidget(app_sub)

        nav_items = [
            ("dashboard", "Dashboard"),
            ("clients", "All Clients"),
            ("add_client", "Add New Client"),
            ("scraper", "Contact Scraper"),
            ("contacts", "Contact Database"),
            ("message_studio", "Message Studio"),
            ("campaigns", "Campaign Manager"),
            ("meetings", "Meeting Scheduler"),
            ("analytics", "Analytics"),
            ("settings", "Settings"),
        ]
        for key, label in nav_items:
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self.navigate(k))
            sb_lay.addWidget(btn)
            self.nav_buttons[key] = btn

        sb_lay.addStretch()
        root_lay.addWidget(sidebar)

        # Right area: Top Bar + Stacked Views
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_bar.setFixedHeight(56)
        tb_lay = QHBoxLayout(top_bar)
        tb_lay.setContentsMargins(20, 8, 20, 8)

        tb_lay.addWidget(QLabel("Active Client Workspace:"))
        self.client_selector = QComboBox()
        self.client_selector.setMinimumWidth(260)
        self.client_selector.currentIndexChanged.connect(self._on_client_combo_changed)
        tb_lay.addWidget(self.client_selector)
        tb_lay.addStretch()

        btn_quick_add = QPushButton("+ New Client")
        btn_quick_add.setObjectName("PrimaryButton")
        btn_quick_add.clicked.connect(lambda: self.navigate("add_client"))
        tb_lay.addWidget(btn_quick_add)

        right_col.addWidget(top_bar)

        self.stack = QStackedWidget()
        self.views = {
            "dashboard": DashboardView(self.db, self.navigate),
            "clients": AllClientsView(self.db, self.set_active_client, self._load_clients_dropdown, self.navigate),
            "add_client": AddClientView(self.db, self._on_client_created, self.navigate),
            "scraper": ScraperView(self.db, on_contacts_scraped=self._refresh_current_view),
            "contacts": ContactsView(self.db),
            "message_studio": MessageStudioView(self.db),
            "campaigns": CampaignsView(self.db, self.navigate, on_campaign_updated=self._refresh_current_view),
            "meetings": MeetingsView(self.db),
            "analytics": AnalyticsView(self.db),
            "settings": SettingsView(self.db),
        }
        for v in self.views.values():
            self.stack.addWidget(v)

        right_col.addWidget(self.stack, 1)
        root_lay.addLayout(right_col, 1)

    def _load_clients_dropdown(self) -> None:
        self.client_selector.blockSignals(True)
        self.client_selector.clear()
        clients = self.db.get_clients()
        for c in clients:
            self.client_selector.addItem(f"{c['client_name']} ({c['brand_name']})", c["id"])

        saved_id = self.db.get_setting("last_active_client_id", "")
        target_id = self.active_client_id or (int(saved_id) if saved_id.isdigit() else None)
        idx = self.client_selector.findData(target_id) if target_id else -1
        if idx >= 0:
            self.client_selector.setCurrentIndex(idx)
            self.active_client_id = target_id
        elif clients:
            self.client_selector.setCurrentIndex(0)
            self.active_client_id = clients[0]["id"]
        else:
            self.active_client_id = None
        self.client_selector.blockSignals(False)

    def _on_client_combo_changed(self) -> None:
        cid = self.client_selector.currentData()
        self.set_active_client(cid)

    def set_active_client(self, client_id: Optional[int]) -> None:
        self.active_client_id = client_id
        if client_id is not None:
            self.db.set_setting("last_active_client_id", str(client_id))
            idx = self.client_selector.findData(client_id)
            if idx >= 0 and self.client_selector.currentIndex() != idx:
                self.client_selector.blockSignals(True)
                self.client_selector.setCurrentIndex(idx)
                self.client_selector.blockSignals(False)
        self._refresh_current_view()

    def _on_client_created(self, client_id: int) -> None:
        self.active_client_id = client_id
        self._load_clients_dropdown()
        self.set_active_client(client_id)

    def navigate(self, key: str) -> None:
        if key not in self.views:
            return
        for k, btn in self.nav_buttons.items():
            btn.setProperty("active", k == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.stack.setCurrentWidget(self.views[key])
        self._refresh_current_view()

    def _refresh_current_view(self) -> None:
        current = self.stack.currentWidget()
        if hasattr(current, "refresh"):
            current.refresh(self.active_client_id)
