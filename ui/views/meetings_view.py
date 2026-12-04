"""Per-client Meeting Scheduler view."""

from typing import Optional
from PySide6.QtCore import QDateTime
from PySide6.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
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

from core.database import Database


class MeetingsView(QWidget):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.client_id: Optional[int] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        title = QLabel("Meeting Scheduler")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(16, 16, 16, 16)
        form.setSpacing(10)

        self.ed_title = QLineEdit()
        self.ed_title.setPlaceholderText("e.g. Intro Call / Site Visit")
        self.cmb_contact = QComboBox()
        self.dt_picker = QDateTimeEdit(QDateTime.currentDateTime().addDays(1))
        self.dt_picker.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.dt_picker.setCalendarPopup(True)
        self.ed_link = QLineEdit()
        self.ed_link.setPlaceholderText("Google Meet / Phone / Office Address")
        self.ed_notes = QTextEdit()
        self.ed_notes.setMaximumHeight(60)

        form.addRow("Meeting Title *:", self.ed_title)
        form.addRow("Contact (Optional):", self.cmb_contact)
        form.addRow("Date & Time:", self.dt_picker)
        form.addRow("Location / Link:", self.ed_link)
        form.addRow("Notes:", self.ed_notes)

        btn_add = QPushButton("Schedule Meeting")
        btn_add.setObjectName("PrimaryButton")
        btn_add.clicked.connect(self._add_meeting)
        form.addRow("", btn_add)
        layout.addWidget(card)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["ID", "Title", "Contact", "Date/Time", "Location/Link", "Status"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table, 1)

        btn_row = QHBoxLayout()
        btn_done = QPushButton("Mark Completed")
        btn_done.setObjectName("SuccessButton")
        btn_done.clicked.connect(lambda: self._set_status("Completed"))
        btn_cancel = QPushButton("Mark Cancelled")
        btn_cancel.clicked.connect(lambda: self._set_status("Cancelled"))
        btn_del = QPushButton("Delete")
        btn_del.setObjectName("DangerButton")
        btn_del.clicked.connect(self._delete_meeting)
        btn_row.addWidget(btn_done)
        btn_row.addWidget(btn_cancel)
        btn_row.addStretch()
        btn_row.addWidget(btn_del)
        layout.addLayout(btn_row)

    def refresh(self, client_id: Optional[int]) -> None:
        self.client_id = client_id
        self.cmb_contact.clear()
        self.cmb_contact.addItem("None", None)
        if not client_id:
            self.table.setRowCount(0)
            return
        for c in self.db.get_contacts(client_id):
            self.cmb_contact.addItem(f"{c['name']} ({c['phone']})", c["id"])
        self._load_table()

    def _load_table(self) -> None:
        if not self.client_id:
            return
        meetings = self.db.get_meetings(self.client_id)
        self.table.setRowCount(len(meetings))
        for idx, m in enumerate(meetings):
            self.table.setItem(idx, 0, QTableWidgetItem(str(m["id"])))
            self.table.setItem(idx, 1, QTableWidgetItem(m["title"]))
            self.table.setItem(idx, 2, QTableWidgetItem(m.get("contact_name", "")))
            self.table.setItem(idx, 3, QTableWidgetItem(m["scheduled_at"]))
            self.table.setItem(idx, 4, QTableWidgetItem(m.get("location_or_link", "")))
            self.table.setItem(idx, 5, QTableWidgetItem(m["status"]))

    def _add_meeting(self) -> None:
        if not self.client_id:
            return
        title = self.ed_title.text().strip()
        if not title:
            QMessageBox.warning(self, "Validation", "Please enter a Meeting Title.")
            return
        self.db.create_meeting(
            client_id=self.client_id,
            title=title,
            scheduled_at=self.dt_picker.dateTime().toString("yyyy-MM-dd HH:mm"),
            contact_id=self.cmb_contact.currentData(),
            location_or_link=self.ed_link.text().strip(),
            notes=self.ed_notes.toPlainText().strip(),
        )
        self.ed_title.clear()
        self.ed_link.clear()
        self.ed_notes.clear()
        self._load_table()

    def _selected_id(self) -> Optional[int]:
        row = self.table.currentRow()
        if row < 0:
            return None
        return int(self.table.item(row, 0).text())

    def _set_status(self, status: str) -> None:
        mid = self._selected_id()
        if self.client_id and mid is not None:
            self.db.update_meeting_status(self.client_id, mid, status)
            self._load_table()

    def _delete_meeting(self) -> None:
        mid = self._selected_id()
        if self.client_id and mid is not None:
            self.db.delete_meeting(self.client_id, mid)
            self._load_table()
