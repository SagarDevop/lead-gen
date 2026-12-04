"""All Clients and Add New Client views with per-client audiences and scraping keywords."""

from typing import Callable, Optional
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.database import Database


class EditClientDialog(QDialog):
    def __init__(self, db: Database, client: dict, parent=None):
        super().__init__(parent)
        self.db = db
        self.client = client
        self.setWindowTitle(f"Edit Client — {client['client_name']}")
        self.setMinimumWidth(480)

        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.ed_name = QLineEdit(client.get("client_name", ""))
        self.ed_brand = QLineEdit(client.get("brand_name", ""))
        self.ed_cat = QLineEdit(client.get("business_category", ""))
        self.ed_loc = QLineEdit(client.get("location", ""))
        self.ed_contact = QLineEdit(client.get("contact_details", ""))
        self.ed_logo = QLineEdit(client.get("logo_path", ""))
        self.ed_desc = QTextEdit(client.get("description", ""))
        self.ed_desc.setMaximumHeight(90)

        logo_row = QHBoxLayout()
        logo_row.addWidget(self.ed_logo)
        btn_browse = QPushButton("Browse...")
        btn_browse.clicked.connect(self._pick_logo)
        logo_row.addWidget(btn_browse)

        form.addRow("Client Name *:", self.ed_name)
        form.addRow("Brand Name *:", self.ed_brand)
        form.addRow("Business Category:", self.ed_cat)
        form.addRow("Location:", self.ed_loc)
        form.addRow("Contact Details:", self.ed_contact)
        form.addRow("Logo Path (Optional):", logo_row)
        form.addRow("Description:", self.ed_desc)
        lay.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("Save Changes")
        btn_save.setObjectName("PrimaryButton")
        btn_save.clicked.connect(self._save)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_save)
        lay.addLayout(btns)

    def _pick_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Client Logo", "", "Images (*.png *.jpg *.jpeg *.webp *.ico)"
        )
        if path:
            self.ed_logo.setText(path)

    def _save(self) -> None:
        name = self.ed_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Validation", "Client Name is required.")
            return
        self.db.update_client(
            client_id=self.client["id"],
            client_name=name,
            brand_name=self.ed_brand.text().strip() or name,
            business_category=self.ed_cat.text().strip(),
            description=self.ed_desc.toPlainText().strip(),
            location=self.ed_loc.text().strip(),
            contact_details=self.ed_contact.text().strip(),
            logo_path=self.ed_logo.text().strip(),
        )
        self.accept()


class AllClientsView(QWidget):
    def __init__(
        self,
        db: Database,
        on_select_client: Callable[[int], None],
        on_clients_changed: Callable[[], None],
        navigate_callback: Callable[[str], None],
    ):
        super().__init__()
        self.db = db
        self.on_select_client = on_select_client
        self.on_clients_changed = on_clients_changed
        self.navigate = navigate_callback
        self.active_client_id: Optional[int] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        top = QHBoxLayout()
        title = QLabel("All Client Workspaces")
        title.setObjectName("SectionTitle")
        top.addWidget(title)
        top.addStretch()

        btn_add = QPushButton("+ Add New Client")
        btn_add.setObjectName("PrimaryButton")
        btn_add.clicked.connect(lambda: self.navigate("add_client"))
        top.addWidget(btn_add)
        layout.addLayout(top)

        splitter = QSplitter(Qt.Horizontal)

        # Left: Clients Table
        left_card = QFrame()
        left_card.setObjectName("Card")
        left_lay = QVBoxLayout(left_card)
        left_lay.setContentsMargins(14, 14, 14, 14)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["ID", "Client Name", "Brand Name", "Category", "Location"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        left_lay.addWidget(self.table, 1)

        btn_row = QHBoxLayout()
        self.btn_switch = QPushButton("Open Workspace")
        self.btn_switch.setObjectName("SuccessButton")
        self.btn_switch.clicked.connect(self._open_selected_workspace)

        self.btn_edit = QPushButton("Edit Client")
        self.btn_edit.clicked.connect(self._edit_selected_client)

        self.btn_delete = QPushButton("Delete Client")
        self.btn_delete.setObjectName("DangerButton")
        self.btn_delete.clicked.connect(self._delete_selected_client)

        btn_row.addWidget(self.btn_switch)
        btn_row.addWidget(self.btn_edit)
        btn_row.addWidget(self.btn_delete)
        left_lay.addLayout(btn_row)
        splitter.addWidget(left_card)

        # Right: Selected Client Audiences & Scraping Keywords
        right_card = QFrame()
        right_card.setObjectName("Card")
        right_lay = QVBoxLayout(right_card)
        right_lay.setContentsMargins(14, 14, 14, 14)
        right_lay.setSpacing(10)

        self.detail_header = QLabel("Select a client to manage Audiences & Keywords")
        self.detail_header.setObjectName("CardTitle")
        right_lay.addWidget(self.detail_header)

        self.logo_preview = QLabel()
        self.logo_preview.setMaximumHeight(54)
        self.logo_preview.hide()
        right_lay.addWidget(self.logo_preview)

        # Audiences
        aud_top = QHBoxLayout()
        aud_top.addWidget(QLabel("Target Audience Categories"))
        aud_top.addStretch()
        btn_add_aud = QPushButton("+ Add Audience")
        btn_add_aud.clicked.connect(self._add_audience)
        btn_del_aud = QPushButton("Remove")
        btn_del_aud.clicked.connect(self._delete_audience)
        aud_top.addWidget(btn_add_aud)
        aud_top.addWidget(btn_del_aud)
        right_lay.addLayout(aud_top)

        self.aud_list = QListWidget()
        right_lay.addWidget(self.aud_list, 1)

        # Keywords
        kw_top = QHBoxLayout()
        kw_top.addWidget(QLabel("Saved Scraping Keywords"))
        kw_top.addStretch()
        btn_add_kw = QPushButton("+ Add Keyword")
        btn_add_kw.clicked.connect(self._add_keyword)
        btn_del_kw = QPushButton("Remove")
        btn_del_kw.clicked.connect(self._delete_keyword)
        kw_top.addWidget(btn_add_kw)
        kw_top.addWidget(btn_del_kw)
        right_lay.addLayout(kw_top)

        self.kw_list = QListWidget()
        right_lay.addWidget(self.kw_list, 1)

        splitter.addWidget(right_card)
        splitter.setSizes([600, 380])
        layout.addWidget(splitter, 1)

    def _selected_client_id(self) -> Optional[int]:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return int(item.text()) if item else None

    def refresh(self, active_client_id: Optional[int] = None) -> None:
        self.active_client_id = active_client_id
        clients = self.db.get_clients()
        self.table.setRowCount(len(clients))
        selected_row = 0
        for idx, c in enumerate(clients):
            self.table.setItem(idx, 0, QTableWidgetItem(str(c["id"])))
            self.table.setItem(idx, 1, QTableWidgetItem(c["client_name"]))
            self.table.setItem(idx, 2, QTableWidgetItem(c["brand_name"]))
            self.table.setItem(idx, 3, QTableWidgetItem(c.get("business_category", "")))
            self.table.setItem(idx, 4, QTableWidgetItem(c.get("location", "")))
            if active_client_id and c["id"] == active_client_id:
                selected_row = idx
        if clients:
            self.table.selectRow(selected_row)
            self._load_client_details(clients[selected_row]["id"])
        else:
            self.aud_list.clear()
            self.kw_list.clear()

    def _on_row_selected(self) -> None:
        cid = self._selected_client_id()
        if cid is not None:
            self._load_client_details(cid)

    def _load_client_details(self, cid: int) -> None:
        client = self.db.get_client(cid)
        if not client:
            return
        self.detail_header.setText(f"{client['client_name']} ({client['brand_name']})")

        logo_path = client.get("logo_path", "")
        if logo_path:
            pix = QPixmap(logo_path)
            if not pix.isNull():
                self.logo_preview.setPixmap(pix.scaledToHeight(48, Qt.SmoothTransformation))
                self.logo_preview.show()
            else:
                self.logo_preview.hide()
        else:
            self.logo_preview.hide()

        self.aud_list.clear()
        for a in self.db.get_audiences(cid):
            it = QListWidgetItem(a["name"])
            it.setData(Qt.UserRole, a["id"])
            self.aud_list.addItem(it)

        self.kw_list.clear()
        for k in self.db.get_keywords(cid):
            it = QListWidgetItem(k["keyword"])
            it.setData(Qt.UserRole, k["id"])
            self.kw_list.addItem(it)

    def _open_selected_workspace(self) -> None:
        cid = self._selected_client_id()
        if cid is not None:
            self.on_select_client(cid)
            self.navigate("dashboard")

    def _edit_selected_client(self) -> None:
        cid = self._selected_client_id()
        if cid is None:
            return
        client = self.db.get_client(cid)
        if not client:
            return
        dlg = EditClientDialog(self.db, client, self)
        if dlg.exec() == QDialog.Accepted:
            self.on_clients_changed()
            self.refresh(cid)

    def _delete_selected_client(self) -> None:
        cid = self._selected_client_id()
        if cid is None:
            return
        client = self.db.get_client(cid)
        if not client:
            return
        reply = QMessageBox.question(
            self,
            "Delete Client Workspace",
            f"Permanently delete '{client['client_name']}' and ALL its contacts, templates, campaigns, and history?",
        )
        if reply == QMessageBox.Yes:
            self.db.delete_client(cid)
            self.on_clients_changed()
            self.refresh()

    def _add_audience(self) -> None:
        cid = self._selected_client_id()
        if cid is None:
            return
        name, ok = QInputDialog.getText(self, "Add Target Audience", "Audience Category Name:")
        if ok and name.strip():
            self.db.add_audience(cid, name.strip())
            self._load_client_details(cid)

    def _delete_audience(self) -> None:
        cid = self._selected_client_id()
        item = self.aud_list.currentItem()
        if cid is None or not item:
            return
        self.db.delete_audience(cid, item.data(Qt.UserRole))
        self._load_client_details(cid)

    def _add_keyword(self) -> None:
        cid = self._selected_client_id()
        if cid is None:
            return
        kw, ok = QInputDialog.getText(self, "Add Scraping Keyword", "Keyword (e.g. Architects, Ayurvedic Clinic):")
        if ok and kw.strip():
            self.db.add_keyword(cid, kw.strip())
            self._load_client_details(cid)

    def _delete_keyword(self) -> None:
        cid = self._selected_client_id()
        item = self.kw_list.currentItem()
        if cid is None or not item:
            return
        self.db.delete_keyword(cid, item.data(Qt.UserRole))
        self._load_client_details(cid)


class AddClientView(QWidget):
    def __init__(
        self,
        db: Database,
        on_client_created: Callable[[int], None],
        navigate_callback: Callable[[str], None],
    ):
        super().__init__()
        self.db = db
        self.on_client_created = on_client_created
        self.navigate = navigate_callback
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Add New Client Workspace")
        title.setObjectName("SectionTitle")
        subtitle = QLabel("Create an independent workspace with its own audiences, keywords, contacts, templates, and campaigns.")
        subtitle.setObjectName("MutedText")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(12)

        self.ed_client_name = QLineEdit()
        self.ed_client_name.setPlaceholderText("e.g. ABC Interior")

        self.ed_brand_name = QLineEdit()
        self.ed_brand_name.setPlaceholderText("e.g. ABC Interior Studio (defaults to Client Name)")

        self.ed_category = QLineEdit()
        self.ed_category.setPlaceholderText("e.g. Interior Design & Architecture")

        self.ed_location = QLineEdit()
        self.ed_location.setPlaceholderText("e.g. Ahmedabad, Gujarat")

        self.ed_contact = QLineEdit()
        self.ed_contact.setPlaceholderText("Phone / Email / Website")

        self.ed_logo = QLineEdit()
        self.ed_logo.setPlaceholderText("Optional logo image path")
        logo_row = QHBoxLayout()
        logo_row.addWidget(self.ed_logo)
        btn_logo = QPushButton("Browse...")
        btn_logo.clicked.connect(self._browse_logo)
        logo_row.addWidget(btn_logo)

        self.ed_desc = QTextEdit()
        self.ed_desc.setPlaceholderText("Short business description...")
        self.ed_desc.setMaximumHeight(80)

        self.ed_audiences = QLineEdit()
        self.ed_audiences.setPlaceholderText("Comma-separated, e.g. Architects, Interior Designers, Builders")

        self.ed_keywords = QLineEdit()
        self.ed_keywords.setPlaceholderText("Comma-separated, e.g. Architect, Interior Designer, Real Estate Builder")

        form.addRow("Client Name *:", self.ed_client_name)
        form.addRow("Brand Name:", self.ed_brand_name)
        form.addRow("Business Category:", self.ed_category)
        form.addRow("Business Location:", self.ed_location)
        form.addRow("Contact Details:", self.ed_contact)
        form.addRow("Logo (Optional):", logo_row)
        form.addRow("Description:", self.ed_desc)
        form.addRow("Target Audiences:", self.ed_audiences)
        form.addRow("Scraping Keywords:", self.ed_keywords)

        layout.addWidget(card)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(self._clear)
        btn_create = QPushButton("Create Client & Open Message Studio")
        btn_create.setObjectName("PrimaryButton")
        btn_create.clicked.connect(self._create_client)
        btn_row.addWidget(btn_clear)
        btn_row.addWidget(btn_create)
        layout.addLayout(btn_row)
        layout.addStretch()

    def _browse_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Client Logo", "", "Images (*.png *.jpg *.jpeg *.webp *.ico)"
        )
        if path:
            self.ed_logo.setText(path)

    def _clear(self) -> None:
        for w in (
            self.ed_client_name,
            self.ed_brand_name,
            self.ed_category,
            self.ed_location,
            self.ed_contact,
            self.ed_logo,
            self.ed_audiences,
            self.ed_keywords,
        ):
            w.clear()
        self.ed_desc.clear()

    def _create_client(self) -> None:
        name = self.ed_client_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Required Field", "Please enter a Client Name.")
            return

        cid = self.db.create_client(
            client_name=name,
            brand_name=self.ed_brand_name.text().strip() or name,
            business_category=self.ed_category.text().strip(),
            description=self.ed_desc.toPlainText().strip(),
            location=self.ed_location.text().strip(),
            contact_details=self.ed_contact.text().strip(),
            logo_path=self.ed_logo.text().strip(),
        )

        for aud in [a.strip() for a in self.ed_audiences.text().split(",") if a.strip()]:
            self.db.add_audience(cid, aud)

        for kw in [k.strip() for k in self.ed_keywords.text().split(",") if k.strip()]:
            self.db.add_keyword(cid, kw, default_location=self.ed_location.text().strip())

        self._clear()
        self.on_client_created(cid)
        QMessageBox.information(
            self,
            "Client Created",
            f"Workspace '{name}' created! You can now write custom templates in Message Studio.",
        )
        self.navigate("message_studio")
