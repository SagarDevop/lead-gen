"""Campaign Manager implementing the 12-step user-controlled outreach workflow."""

from typing import Callable, Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.database import Database
from core.template_engine import render_template, validate_rendered_message
from ui.workers import WhatsAppCampaignWorker


class EditRecipientDialog(QDialog):
    def __init__(self, contact_name: str, message_text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Edit Message for {contact_name}")
        self.setMinimumSize(460, 320)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Editing this message only affects this campaign recipient (saved template is untouched):"))
        self.editor = QPlainTextEdit(message_text)
        lay.addWidget(self.editor, 1)

        btns = QHBoxLayout()
        btns.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("Save Message")
        btn_save.setObjectName("PrimaryButton")
        btn_save.clicked.connect(self._save)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_save)
        lay.addLayout(btns)

    def _save(self) -> None:
        ok, err = validate_rendered_message(self.editor.toPlainText())
        if not ok:
            QMessageBox.warning(self, "Invalid Message", err)
            return
        self.accept()


class CampaignsView(QWidget):
    def __init__(self, db: Database, navigate_callback: Callable[[str], None], on_campaign_updated=None):
        super().__init__()
        self.db = db
        self.navigate = navigate_callback
        self.on_campaign_updated = on_campaign_updated
        self.client_id: Optional[int] = None
        self.active_campaign_id: Optional[int] = None
        self.worker: Optional[WhatsAppCampaignWorker] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        top = QHBoxLayout()
        title = QLabel("Campaign Manager")
        title.setObjectName("SectionTitle")
        self.sub_lbl = QLabel("Create, preview, approve, and send WhatsApp campaigns for the active client.")
        self.sub_lbl.setObjectName("MutedText")
        t_col = QVBoxLayout()
        t_col.addWidget(title)
        t_col.addWidget(self.sub_lbl)
        top.addLayout(t_col)
        top.addStretch()

        btn_scrape = QPushButton("Scrape More Contacts")
        btn_scrape.clicked.connect(lambda: self.navigate("scraper"))
        top.addWidget(btn_scrape)
        layout.addLayout(top)

        splitter = QSplitter(Qt.Horizontal)

        # Left: Campaign Builder + History
        left_card = QFrame()
        left_card.setObjectName("Card")
        l_lay = QVBoxLayout(left_card)
        l_lay.setContentsMargins(14, 14, 14, 14)
        l_lay.setSpacing(10)

        l_lay.addWidget(QLabel("1. Campaign Setup"))
        form = QFormLayout()
        self.ed_camp_name = QLineEdit()
        self.ed_camp_name.setPlaceholderText("e.g. Rajkot Architects Outreach")
        self.cmb_audience = QComboBox()
        self.cmb_audience.currentIndexChanged.connect(self._load_contacts_for_selection)
        self.ed_location = QLineEdit()
        self.ed_location.setPlaceholderText("Target City / Location")
        self.cmb_template = QComboBox()

        form.addRow("Campaign Name *:", self.ed_camp_name)
        form.addRow("Target Audience:", self.cmb_audience)
        form.addRow("Location:", self.ed_location)
        form.addRow("Saved Template *:", self.cmb_template)
        l_lay.addLayout(form)

        # Contact selection checklist
        c_top = QHBoxLayout()
        c_top.addWidget(QLabel("2. Select Contacts to Include"))
        c_top.addStretch()
        btn_sel_all = QPushButton("All")
        btn_sel_all.clicked.connect(lambda: self._toggle_all_contacts(True))
        btn_sel_none = QPushButton("None")
        btn_sel_none.clicked.connect(lambda: self._toggle_all_contacts(False))
        c_top.addWidget(btn_sel_all)
        c_top.addWidget(btn_sel_none)
        l_lay.addLayout(c_top)

        self.contact_select_table = QTableWidget(0, 4)
        self.contact_select_table.setHorizontalHeaderLabels(["Use", "Name", "City", "Status"])
        self.contact_select_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.contact_select_table.setEditTriggers(QTableWidget.NoEditTriggers)
        l_lay.addWidget(self.contact_select_table, 1)

        btn_generate = QPushButton("3. Generate & Preview Personalized Messages")
        btn_generate.setObjectName("PrimaryButton")
        btn_generate.clicked.connect(self._create_draft_campaign)
        l_lay.addWidget(btn_generate)

        l_lay.addWidget(QLabel("Saved Campaigns (Click to Load)"))
        self.campaigns_table = QTableWidget(0, 5)
        self.campaigns_table.setHorizontalHeaderLabels(["ID", "Name", "Status", "Sent", "Replied"])
        self.campaigns_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.campaigns_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.campaigns_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.campaigns_table.itemClicked.connect(self._on_campaign_clicked)
        l_lay.addWidget(self.campaigns_table, 1)

        splitter.addWidget(left_card)

        # Right: Preview, Individual Edit, Approve & Send
        right_card = QFrame()
        right_card.setObjectName("Card")
        r_lay = QVBoxLayout(right_card)
        r_lay.setContentsMargins(14, 14, 14, 14)
        r_lay.setSpacing(10)

        self.camp_header_lbl = QLabel("4. Review, Edit Individual Messages, Approve & Send")
        self.camp_header_lbl.setObjectName("CardTitle")
        r_lay.addWidget(self.camp_header_lbl)

        self.recipients_table = QTableWidget(0, 5)
        self.recipients_table.setHorizontalHeaderLabels(["ID", "Contact", "Phone", "Message Preview", "Status"])
        self.recipients_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.recipients_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.recipients_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.recipients_table.doubleClicked.connect(self._edit_selected_recipient)
        r_lay.addWidget(self.recipients_table, 1)

        ctrl_row = QHBoxLayout()
        btn_edit_msg = QPushButton("Edit Selected Message")
        btn_edit_msg.clicked.connect(self._edit_selected_recipient)
        self.btn_approve = QPushButton("Approve Campaign")
        self.btn_approve.setObjectName("PrimaryButton")
        self.btn_approve.clicked.connect(self._approve_campaign)
        self.btn_send = QPushButton("Send via WhatsApp")
        self.btn_send.setObjectName("SuccessButton")
        self.btn_send.clicked.connect(self._send_campaign)
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("DangerButton")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._stop_campaign)
        ctrl_row.addWidget(btn_edit_msg)
        ctrl_row.addStretch()
        ctrl_row.addWidget(self.btn_approve)
        ctrl_row.addWidget(self.btn_send)
        ctrl_row.addWidget(self.btn_stop)
        r_lay.addLayout(ctrl_row)

        self.chk_reply_check = QCheckBox("Check chat for replies before sending (Follow-Up safety)")
        r_lay.addWidget(self.chk_reply_check)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        r_lay.addWidget(self.progress_bar)

        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(130)
        self.log_box.setPlaceholderText("WhatsApp sending logs...")
        r_lay.addWidget(self.log_box)

        splitter.addWidget(right_card)
        splitter.setSizes([450, 560])
        layout.addWidget(splitter, 1)

    def refresh(self, client_id: Optional[int]) -> None:
        self.client_id = client_id
        self.active_campaign_id = None
        self.cmb_audience.clear()
        self.cmb_template.clear()
        self.contact_select_table.setRowCount(0)
        self.campaigns_table.setRowCount(0)
        self.recipients_table.setRowCount(0)

        if not client_id:
            return
        client = self.db.get_client(client_id)
        if client:
            self.sub_lbl.setText(f"Active Workspace: {client['client_name']}")
            if not self.ed_location.text().strip():
                self.ed_location.setText(client.get("location", ""))

        self.cmb_audience.addItem("All Audiences", None)
        for a in self.db.get_audiences(client_id):
            self.cmb_audience.addItem(a["name"], a["id"])

        for t in self.db.get_templates(client_id):
            self.cmb_template.addItem(f"{t['name']} [{t['audience_name']}]", t["id"])

        self._load_contacts_for_selection()
        self._load_campaigns_table()

    def _load_contacts_for_selection(self) -> None:
        if not self.client_id:
            return
        contacts = self.db.get_contacts(self.client_id, audience_id=self.cmb_audience.currentData())
        self.contact_select_table.setRowCount(len(contacts))
        for idx, c in enumerate(contacts):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            is_pending = c.get("whatsapp_status", "Pending") in ("Pending", "")
            chk.setCheckState(Qt.Checked if is_pending else Qt.Unchecked)
            chk.setData(Qt.UserRole, c["id"])
            self.contact_select_table.setItem(idx, 0, chk)
            self.contact_select_table.setItem(idx, 1, QTableWidgetItem(c["name"]))
            self.contact_select_table.setItem(idx, 2, QTableWidgetItem(c.get("city", "")))
            self.contact_select_table.setItem(idx, 3, QTableWidgetItem(c.get("whatsapp_status", "Pending")))

    def _toggle_all_contacts(self, checked: bool) -> None:
        state = Qt.Checked if checked else Qt.Unchecked
        for r in range(self.contact_select_table.rowCount()):
            item = self.contact_select_table.item(r, 0)
            if item:
                item.setCheckState(state)

    def _load_campaigns_table(self) -> None:
        if not self.client_id:
            return
        camps = self.db.get_campaigns(self.client_id)
        self.campaigns_table.setRowCount(len(camps))
        for idx, c in enumerate(camps):
            self.campaigns_table.setItem(idx, 0, QTableWidgetItem(str(c["id"])))
            self.campaigns_table.setItem(idx, 1, QTableWidgetItem(c["name"]))
            self.campaigns_table.setItem(idx, 2, QTableWidgetItem(c["status"]))
            self.campaigns_table.setItem(idx, 3, QTableWidgetItem(str(c["sent_count"])))
            self.campaigns_table.setItem(idx, 4, QTableWidgetItem(str(c["replied_count"])))

    def _create_draft_campaign(self) -> None:
        if not self.client_id:
            return
        camp_name = self.ed_camp_name.text().strip()
        if not camp_name:
            QMessageBox.warning(self, "Campaign Name", "Please enter a Campaign Name.")
            return
        template_id = self.cmb_template.currentData()
        if not template_id:
            QMessageBox.warning(self, "Select Template", "Please create and select a saved message template first.")
            return

        selected_ids = []
        for r in range(self.contact_select_table.rowCount()):
            it = self.contact_select_table.item(r, 0)
            if it and it.checkState() == Qt.Checked:
                selected_ids.append(it.data(Qt.UserRole))
        if not selected_ids:
            QMessageBox.warning(self, "No Contacts", "Please select at least one contact.")
            return

        client = self.db.get_client(self.client_id)
        template = self.db.get_template(self.client_id, template_id)
        if not template:
            return

        camp_id = self.db.create_campaign(
            client_id=self.client_id,
            name=camp_name,
            message_template_snapshot=template["body"],
            audience_id=self.cmb_audience.currentData(),
            template_id=template_id,
            target_location=self.ed_location.text().strip(),
        )

        recipients = []
        for cid in selected_ids:
            contact = self.db.get_contact(self.client_id, cid)
            if not contact:
                continue
            rendered = render_template(
                template["body"],
                contact=contact,
                client=client,
                fallback_location=self.ed_location.text().strip(),
            )
            recipients.append({"contact_id": cid, "rendered_message": rendered})

        self.db.set_campaign_recipients(camp_id, recipients)
        self.active_campaign_id = camp_id
        self._load_campaigns_table()
        self._load_campaign_recipients(camp_id)

    def _on_campaign_clicked(self, item: QTableWidgetItem) -> None:
        row = item.row()
        id_item = self.campaigns_table.item(row, 0)
        if id_item:
            self.active_campaign_id = int(id_item.text())
            self._load_campaign_recipients(self.active_campaign_id)

    def _load_campaign_recipients(self, campaign_id: int) -> None:
        if not self.client_id:
            return
        camp = self.db.get_campaign(self.client_id, campaign_id)
        recs = self.db.get_campaign_recipients(campaign_id)
        if camp:
            self.camp_header_lbl.setText(f"Campaign: {camp['name']} [{camp['status']}] ({len(recs)} recipients)")
        self.recipients_table.setRowCount(len(recs))
        for idx, r in enumerate(recs):
            self.recipients_table.setItem(idx, 0, QTableWidgetItem(str(r["id"])))
            self.recipients_table.setItem(idx, 1, QTableWidgetItem(r["contact_name"]))
            self.recipients_table.setItem(idx, 2, QTableWidgetItem(r["phone"]))
            self.recipients_table.setItem(idx, 3, QTableWidgetItem(r["rendered_message"].replace("\n", " ")))
            self.recipients_table.setItem(idx, 4, QTableWidgetItem(r["status"]))

    def _edit_selected_recipient(self) -> None:
        if not self.active_campaign_id:
            return
        row = self.recipients_table.currentRow()
        if row < 0:
            return
        rec_id = int(self.recipients_table.item(row, 0).text())
        recs = {r["id"]: r for r in self.db.get_campaign_recipients(self.active_campaign_id)}
        rec = recs.get(rec_id)
        if not rec:
            return
        dlg = EditRecipientDialog(rec["contact_name"], rec["rendered_message"], self)
        if dlg.exec() == QDialog.Accepted:
            self.db.update_recipient_message(rec_id, dlg.editor.toPlainText().strip())
            self._load_campaign_recipients(self.active_campaign_id)

    def _approve_campaign(self) -> None:
        if not self.client_id or not self.active_campaign_id:
            return
        recs = self.db.get_campaign_recipients(self.active_campaign_id)
        for r in recs:
            ok, err = validate_rendered_message(r["rendered_message"])
            if not ok:
                QMessageBox.warning(self, "Validation Failed", f"Recipient '{r['contact_name']}': {err}")
                return
        self.db.approve_campaign(self.client_id, self.active_campaign_id)
        self._load_campaigns_table()
        self._load_campaign_recipients(self.active_campaign_id)
        QMessageBox.information(self, "Approved", "Campaign approved and ready to send via WhatsApp.")

    def _send_campaign(self) -> None:
        if not self.client_id or not self.active_campaign_id:
            QMessageBox.warning(self, "No Campaign", "Create or select a campaign first.")
            return
        camp = self.db.get_campaign(self.client_id, self.active_campaign_id)
        if not camp:
            return
        if camp["status"] == "Draft":
            QMessageBox.warning(self, "Approval Required", "Please review the messages and click 'Approve Campaign' before sending.")
            return

        self.log_box.clear()
        self.progress_bar.setValue(0)
        self.btn_send.setEnabled(False)
        self.btn_stop.setEnabled(True)

        self.worker = WhatsAppCampaignWorker(
            db=self.db,
            client_id=self.client_id,
            campaign_id=self.active_campaign_id,
            check_replies=self.chk_reply_check.isChecked(),
        )
        self.worker.log_line.connect(self.log_box.appendPlainText)
        self.worker.progress.connect(self._on_progress)
        self.worker.qr_needed.connect(self._on_qr_needed)
        self.worker.finished_ok.connect(self._on_send_finished)
        self.worker.failed.connect(self._on_send_failed)
        self.worker.start()

    def _stop_campaign(self) -> None:
        if self.worker:
            self.worker.stop()
            self.btn_stop.setEnabled(False)

    def _on_progress(self, current: int, total: int) -> None:
        self.progress_bar.setMaximum(max(total, 1))
        self.progress_bar.setValue(current)
        if self.active_campaign_id:
            self._load_campaign_recipients(self.active_campaign_id)
            self._load_campaigns_table()

    def _on_qr_needed(self, msg: str) -> None:
        ans = QMessageBox.question(
            self,
            "WhatsApp Web Login",
            msg,
            QMessageBox.Ok | QMessageBox.Cancel,
        )
        if self.worker:
            self.worker.respond_qr(ans == QMessageBox.Ok)

    def _on_send_finished(self, res: dict) -> None:
        self.btn_send.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self._load_campaigns_table()
        if self.active_campaign_id:
            self._load_campaign_recipients(self.active_campaign_id)
        if self.on_campaign_updated:
            self.on_campaign_updated()
        QMessageBox.information(
            self,
            "Campaign Finished",
            f"Sent: {res['sent']} | Replied: {res['replied']} | Failed: {res['failed']}",
        )

    def _on_send_failed(self, err: str) -> None:
        self.btn_send.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.log_box.appendPlainText(f"[ERROR] {err}")
        QMessageBox.critical(self, "WhatsApp Error", err)
