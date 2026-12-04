"""Contact Database view with search, audience/status filters, add/edit/delete, history, and export."""

from typing import Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core import export_service
from core.database import Database
from core.template_engine import extract_city
import lead_scraper


class ContactDialog(QDialog):
    def __init__(self, db: Database, client_id: int, contact: Optional[dict] = None, parent=None):
        super().__init__(parent)
        self.db = db
        self.client_id = client_id
        self.contact = contact
        self.setWindowTitle("Edit Contact" if contact else "Add Contact")
        self.setMinimumWidth(460)

        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.cmb_audience = QComboBox()
        self.cmb_audience.addItem("None", None)
        for a in self.db.get_audiences(client_id):
            self.cmb_audience.addItem(a["name"], a["id"])

        self.ed_name = QLineEdit(contact.get("name", "") if contact else "")
        self.ed_biz = QLineEdit(contact.get("business_name", "") if contact else "")
        self.ed_cat = QLineEdit(contact.get("category", "") if contact else "")
        self.ed_city = QLineEdit(contact.get("city", "") if contact else "")
        self.ed_addr = QLineEdit(contact.get("address", "") if contact else "")
        self.ed_phone = QLineEdit(contact.get("phone", "") if contact else "")
        self.ed_email = QLineEdit(contact.get("email", "") if contact else "")
        self.ed_web = QLineEdit(contact.get("website", "") if contact else "")
        self.ed_notes = QTextEdit(contact.get("notes", "") if contact else "")
        self.ed_notes.setMaximumHeight(70)

        if contact and contact.get("audience_id"):
            idx = self.cmb_audience.findData(contact["audience_id"])
            if idx >= 0:
                self.cmb_audience.setCurrentIndex(idx)

        form.addRow("Target Audience:", self.cmb_audience)
        form.addRow("Contact Name *:", self.ed_name)
        form.addRow("Business Name:", self.ed_biz)
        form.addRow("Category:", self.ed_cat)
        form.addRow("City:", self.ed_city)
        form.addRow("Address:", self.ed_addr)
        form.addRow("Phone / WhatsApp *:", self.ed_phone)
        form.addRow("Email:", self.ed_email)
        form.addRow("Website:", self.ed_web)
        form.addRow("Notes:", self.ed_notes)
        lay.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("Save Contact")
        btn_save.setObjectName("PrimaryButton")
        btn_save.clicked.connect(self._save)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_save)
        lay.addLayout(btns)

    def _save(self) -> None:
        name = self.ed_name.text().strip()
        raw_phone = self.ed_phone.text().strip()
        if not name or not raw_phone:
            QMessageBox.warning(self, "Validation", "Name and Phone are required.")
            return
        phone = lead_scraper.clean_phone_number(raw_phone) or raw_phone

        fields = {
            "audience_id": self.cmb_audience.currentData(),
            "name": name,
            "business_name": self.ed_biz.text().strip() or name,
            "category": self.ed_cat.text().strip(),
            "city": self.ed_city.text().strip() or extract_city(self.ed_addr.text().strip()),
            "address": self.ed_addr.text().strip(),
            "phone": phone,
            "email": self.ed_email.text().strip(),
            "website": self.ed_web.text().strip(),
            "notes": self.ed_notes.toPlainText().strip(),
        }
        if self.contact:
            self.db.update_contact(self.client_id, self.contact["id"], fields)
        else:
            fields["source"] = "Manual"
            inserted, _ = self.db.add_contact(self.client_id, fields)
            if not inserted:
                QMessageBox.warning(self, "Duplicate", "A contact with this phone number already exists for this client.")
                return
        self.accept()


class ContactsView(QWidget):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.client_id: Optional[int] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        top = QHBoxLayout()
        title = QLabel("Client Contact Database")
        title.setObjectName("SectionTitle")
        top.addWidget(title)
        top.addStretch()

        btn_add = QPushButton("+ Add Contact")
        btn_add.setObjectName("PrimaryButton")
        btn_add.clicked.connect(self._add_contact)
        btn_xlsx = QPushButton("Export Excel")
        btn_xlsx.clicked.connect(lambda: self._export("xlsx"))
        btn_csv = QPushButton("Export CSV")
        btn_csv.clicked.connect(lambda: self._export("csv"))
        top.addWidget(btn_add)
        top.addWidget(btn_xlsx)
        top.addWidget(btn_csv)
        layout.addLayout(top)

        # Filters
        filter_card = QFrame()
        filter_card.setObjectName("Card")
        f_lay = QHBoxLayout(filter_card)
        f_lay.setContentsMargins(12, 10, 12, 10)

        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Search name, business, city, phone, category...")
        self.ed_search.textChanged.connect(self._load_table)

        self.cmb_audience = QComboBox()
        self.cmb_audience.currentIndexChanged.connect(self._load_table)

        self.cmb_status = QComboBox()
        self.cmb_status.addItems(["All", "Pending", "Sent", "Replied", "Failed"])
        self.cmb_status.currentIndexChanged.connect(self._load_table)

        f_lay.addWidget(self.ed_search, 2)
        f_lay.addWidget(QLabel("Audience:"))
        f_lay.addWidget(self.cmb_audience, 1)
        f_lay.addWidget(QLabel("Status:"))
        f_lay.addWidget(self.cmb_status, 1)
        layout.addWidget(filter_card)

        # Table
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Name", "Business", "Audience", "Category", "City", "Phone", "WA Status"]
        )
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

        # Actions
        act_row = QHBoxLayout()
        btn_edit = QPushButton("Edit Selected")
        btn_edit.clicked.connect(self._edit_selected)
        btn_hist = QPushButton("View Message History")
        btn_hist.clicked.connect(self._view_history)
        btn_del = QPushButton("Delete Selected")
        btn_del.setObjectName("DangerButton")
        btn_del.clicked.connect(self._delete_selected)
        act_row.addWidget(btn_edit)
        act_row.addWidget(btn_hist)
        act_row.addStretch()
        act_row.addWidget(btn_del)
        layout.addLayout(act_row)

    def refresh(self, client_id: Optional[int]) -> None:
        self.client_id = client_id
        self.cmb_audience.blockSignals(True)
        self.cmb_audience.clear()
        self.cmb_audience.addItem("All Audiences", None)
        if client_id:
            for a in self.db.get_audiences(client_id):
                self.cmb_audience.addItem(a["name"], a["id"])
        self.cmb_audience.blockSignals(False)
        self._load_table()

    def _load_table(self) -> None:
        if not self.client_id:
            self.table.setRowCount(0)
            return
        contacts = self.db.get_contacts(
            client_id=self.client_id,
            audience_id=self.cmb_audience.currentData(),
            search=self.ed_search.text(),
            status_filter=self.cmb_status.currentText(),
        )
        self.table.setRowCount(len(contacts))
        for idx, c in enumerate(contacts):
            self.table.setItem(idx, 0, QTableWidgetItem(str(c["id"])))
            self.table.setItem(idx, 1, QTableWidgetItem(c["name"]))
            self.table.setItem(idx, 2, QTableWidgetItem(c.get("business_name", "")))
            self.table.setItem(idx, 3, QTableWidgetItem(c.get("audience_name", "")))
            self.table.setItem(idx, 4, QTableWidgetItem(c.get("category", "")))
            self.table.setItem(idx, 5, QTableWidgetItem(c.get("city", "")))
            self.table.setItem(idx, 6, QTableWidgetItem(c["phone"]))
            self.table.setItem(idx, 7, QTableWidgetItem(c.get("whatsapp_status", "Pending")))

    def _selected_contact_id(self) -> Optional[int]:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return int(item.text()) if item else None

    def _add_contact(self) -> None:
        if not self.client_id:
            return
        dlg = ContactDialog(self.db, self.client_id, parent=self)
        if dlg.exec() == QDialog.Accepted:
            self._load_table()

    def _edit_selected(self) -> None:
        cid = self._selected_contact_id()
        if not self.client_id or cid is None:
            return
        contact = self.db.get_contact(self.client_id, cid)
        if not contact:
            return
        dlg = ContactDialog(self.db, self.client_id, contact=contact, parent=self)
        if dlg.exec() == QDialog.Accepted:
            self._load_table()

    def _delete_selected(self) -> None:
        cid = self._selected_contact_id()
        if not self.client_id or cid is None:
            return
        if QMessageBox.question(self, "Delete Contact", "Delete this contact from the client database?") == QMessageBox.Yes:
            self.db.delete_contact(self.client_id, cid)
            self._load_table()

    def _view_history(self) -> None:
        cid = self._selected_contact_id()
        if not self.client_id or cid is None:
            return
        hist = self.db.get_message_history(self.client_id, contact_id=cid)
        if not hist:
            QMessageBox.information(self, "Message History", "No messages recorded for this contact yet.")
            return
        lines = [
            f"[{h['created_at']}] ({h['status']})\n{h['message_body']}\n{'-'*40}"
            for h in hist[:15]
        ]
        QMessageBox.information(self, "Contact Message History", "\n".join(lines))

    def _export(self, fmt: str) -> None:
        if not self.client_id:
            return
        ok, msg = export_service.export_client_contacts(self.db, self.client_id, fmt=fmt)
        if ok:
            QMessageBox.information(self, "Export Complete", f"Saved to:\n{msg}")
        else:
            QMessageBox.warning(self, "Export", msg)
