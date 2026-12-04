"""Contact Scraper view reusing lead_scraper.py into client-isolated SQLite."""

from typing import Optional
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.database import Database
from ui.workers import ScraperWorker


class ScraperView(QWidget):
    def __init__(self, db: Database, on_contacts_scraped=None):
        super().__init__()
        self.db = db
        self.on_contacts_scraped = on_contacts_scraped
        self.client_id: Optional[int] = None
        self.worker: Optional[ScraperWorker] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        title = QLabel("Google Maps Contact Scraper")
        title.setObjectName("SectionTitle")
        self.sub_lbl = QLabel("Scraped contacts are saved exclusively to the active client's database.")
        self.sub_lbl.setObjectName("MutedText")
        layout.addWidget(title)
        layout.addWidget(self.sub_lbl)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(18, 18, 18, 18)
        form.setSpacing(10)

        self.cmb_audience = QComboBox()
        self.cmb_keyword = QComboBox()
        self.cmb_keyword.setEditable(True)
        self.cmb_keyword.lineEdit().setPlaceholderText("Select saved keyword or type custom (e.g. Architect)")

        self.ed_location = QLineEdit()
        self.ed_location.setPlaceholderText("e.g. Rajkot, Gujarat")

        self.spn_max = QSpinBox()
        self.spn_max.setRange(1, 200)
        self.spn_max.setValue(15)

        self.cmb_filter = QComboBox()
        self.cmb_filter.addItem("All Businesses (Recommended for general B2B)", "ALL")
        self.cmb_filter.addItem("Target Only (No Website / Poor / Social)", "TARGET_ONLY")
        self.cmb_filter.addItem("Strictly No Website / Social Only", "NO_WEBSITE_ONLY")

        self.spn_rating = QDoubleSpinBox()
        self.spn_rating.setRange(0.0, 5.0)
        self.spn_rating.setSingleStep(0.5)
        self.spn_rating.setValue(0.0)

        self.spn_reviews = QSpinBox()
        self.spn_reviews.setRange(0, 5000)
        self.spn_reviews.setValue(0)

        self.chk_headless = QCheckBox("Run Chrome in headless background mode")
        self.chk_headless.setChecked(True)

        form.addRow("Target Audience:", self.cmb_audience)
        form.addRow("Scraping Keyword *:", self.cmb_keyword)
        form.addRow("Location / City *:", self.ed_location)
        form.addRow("Target Contacts:", self.spn_max)
        form.addRow("Website Filter:", self.cmb_filter)
        form.addRow("Min Star Rating:", self.spn_rating)
        form.addRow("Min Reviews:", self.spn_reviews)
        form.addRow("", self.chk_headless)

        layout.addWidget(card)

        btn_row = QHBoxLayout()
        self.btn_start = QPushButton("Start Scraping")
        self.btn_start.setObjectName("PrimaryButton")
        self.btn_start.clicked.connect(self._start_scrape)
        btn_row.addWidget(self.btn_start)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setPlaceholderText("Scraper logs will appear here...")
        layout.addWidget(self.log_box, 1)

    def refresh(self, client_id: Optional[int]) -> None:
        self.client_id = client_id
        self.cmb_audience.clear()
        self.cmb_keyword.clear()
        if not client_id:
            return
        client = self.db.get_client(client_id)
        if client:
            self.sub_lbl.setText(f"Active Workspace: {client['client_name']} — contacts saved exclusively here.")
            if not self.ed_location.text().strip() and client.get("location"):
                self.ed_location.setText(client["location"])

        self.cmb_audience.addItem("None / Unassigned", None)
        for a in self.db.get_audiences(client_id):
            self.cmb_audience.addItem(a["name"], a["id"])

        for k in self.db.get_keywords(client_id):
            self.cmb_keyword.addItem(k["keyword"])

    def _start_scrape(self) -> None:
        if not self.client_id:
            QMessageBox.warning(self, "No Client", "Please select or create a client workspace first.")
            return
        keyword = self.cmb_keyword.currentText().strip()
        location = self.ed_location.text().strip()
        if not keyword or not location:
            QMessageBox.warning(self, "Missing Input", "Please enter both a Scraping Keyword and Location.")
            return

        audience_id = self.cmb_audience.currentData()
        # Save keyword to client's keyword list for future reuse
        try:
            self.db.add_keyword(self.client_id, keyword, audience_id=audience_id, default_location=location)
        except Exception:
            pass

        self.log_box.clear()
        self.btn_start.setEnabled(False)
        self.btn_start.setText("Scraping in progress...")

        self.worker = ScraperWorker(
            db=self.db,
            client_id=self.client_id,
            keyword=keyword,
            location=location,
            audience_id=audience_id,
            max_leads=self.spn_max.value(),
            filter_mode=self.cmb_filter.currentData(),
            min_rating=self.spn_rating.value(),
            min_reviews=self.spn_reviews.value(),
            headless=self.chk_headless.isChecked(),
        )
        self.worker.log_line.connect(self.log_box.appendPlainText)
        self.worker.finished_ok.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_finished(self, res: dict) -> None:
        self.btn_start.setEnabled(True)
        self.btn_start.setText("Start Scraping")
        self.log_box.appendPlainText(
            f"\n[DONE] Scraped: {res['scraped']} | Qualified: {res['qualified']} | "
            f"Added New: {res['added']} | Duplicates Skipped: {res['duplicates']}"
        )
        if self.on_contacts_scraped:
            self.on_contacts_scraped()
        QMessageBox.information(
            self,
            "Scraping Complete",
            f"Added {res['added']} new contacts to this client's database ({res['duplicates']} duplicates skipped).",
        )

    def _on_failed(self, err: str) -> None:
        self.btn_start.setEnabled(True)
        self.btn_start.setText("Start Scraping")
        self.log_box.appendPlainText(f"\n[ERROR] {err}")
        QMessageBox.critical(self, "Scraper Error", err)
