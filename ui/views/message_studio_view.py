"""Custom WhatsApp Message Studio — Core Feature."""

from typing import Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core import ai_service
from core.database import Database
from core.template_engine import (
    SUPPORTED_PLACEHOLDERS,
    render_template,
    validate_rendered_message,
)
from ui.workers import AIVariationWorker


class MessageStudioView(QWidget):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.client_id: Optional[int] = None
        self.current_template_id: Optional[int] = None
        self.ai_worker: Optional[AIVariationWorker] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        top = QHBoxLayout()
        title = QLabel("Custom WhatsApp Message Studio")
        title.setObjectName("SectionTitle")
        self.sub_lbl = QLabel("Write, save, duplicate, and preview your own WhatsApp message templates per client.")
        self.sub_lbl.setObjectName("MutedText")
        t_col = QVBoxLayout()
        t_col.addWidget(title)
        t_col.addWidget(self.sub_lbl)
        top.addLayout(t_col)
        top.addStretch()
        layout.addLayout(top)

        splitter = QSplitter(Qt.Horizontal)

        # Left: Saved Templates for Client
        left_card = QFrame()
        left_card.setObjectName("Card")
        l_lay = QVBoxLayout(left_card)
        l_lay.setContentsMargins(14, 14, 14, 14)
        l_lay.setSpacing(10)

        l_lay.addWidget(QLabel("Saved Templates"))
        self.tmpl_list = QListWidget()
        self.tmpl_list.currentItemChanged.connect(self._on_template_selected)
        l_lay.addWidget(self.tmpl_list, 1)

        t_btns1 = QHBoxLayout()
        btn_new = QPushButton("+ New")
        btn_new.setObjectName("PrimaryButton")
        btn_new.clicked.connect(self._new_template)
        btn_dup = QPushButton("Duplicate")
        btn_dup.clicked.connect(self._duplicate_template)
        t_btns1.addWidget(btn_new)
        t_btns1.addWidget(btn_dup)
        l_lay.addLayout(t_btns1)

        t_btns2 = QHBoxLayout()
        btn_ren = QPushButton("Rename")
        btn_ren.clicked.connect(self._rename_template)
        btn_del = QPushButton("Delete")
        btn_del.setObjectName("DangerButton")
        btn_del.clicked.connect(self._delete_template)
        t_btns2.addWidget(btn_ren)
        t_btns2.addWidget(btn_del)
        l_lay.addLayout(t_btns2)

        splitter.addWidget(left_card)

        # Center: Editor
        editor_card = QFrame()
        editor_card.setObjectName("Card")
        e_lay = QVBoxLayout(editor_card)
        e_lay.setContentsMargins(16, 16, 16, 16)
        e_lay.setSpacing(10)

        meta_row = QHBoxLayout()
        self.ed_tmpl_name = QLineEdit()
        self.ed_tmpl_name.setPlaceholderText("Template Name (e.g. Architects Outreach)")
        self.cmb_audience = QComboBox()
        meta_row.addWidget(QLabel("Template Name:"))
        meta_row.addWidget(self.ed_tmpl_name, 2)
        meta_row.addWidget(QLabel("Target Audience:"))
        meta_row.addWidget(self.cmb_audience, 1)
        e_lay.addLayout(meta_row)

        # Placeholder Insert Bar
        tag_row = QHBoxLayout()
        tag_row.addWidget(QLabel("Insert Variable:"))
        for tag, _desc in SUPPORTED_PLACEHOLDERS:
            btn = QPushButton(tag)
            btn.setObjectName("TagButton")
            btn.clicked.connect(lambda _=False, t=tag: self._insert_placeholder(t))
            tag_row.addWidget(btn)
        tag_row.addStretch()
        e_lay.addLayout(tag_row)

        self.ed_body = QPlainTextEdit()
        self.ed_body.setPlaceholderText(
            "Write your custom WhatsApp message here...\n\n"
            "Example:\n"
            "Hi Sir,\n\n"
            "Greetings from {{brand_name}}!\n"
            "We provide professional painting solutions and would love to connect with you for potential business opportunities.\n\n"
            "Regards,\nTeam {{brand_name}}"
        )
        self.ed_body.textChanged.connect(self._update_preview)
        e_lay.addWidget(self.ed_body, 1)

        action_row = QHBoxLayout()
        self.btn_ai = QPushButton("Generate AI Variation (Optional)")
        self.btn_ai.clicked.connect(self._generate_ai_variation)
        self.btn_save = QPushButton("Save Template")
        self.btn_save.setObjectName("SuccessButton")
        self.btn_save.clicked.connect(self._save_template)
        action_row.addWidget(self.btn_ai)
        action_row.addStretch()
        action_row.addWidget(self.btn_save)
        e_lay.addLayout(action_row)

        splitter.addWidget(editor_card)

        # Right: Live Preview
        prev_card = QFrame()
        prev_card.setObjectName("Card")
        p_lay = QVBoxLayout(prev_card)
        p_lay.setContentsMargins(16, 16, 16, 16)
        p_lay.setSpacing(10)

        p_lay.addWidget(QLabel("Live Personalized Preview"))
        self.cmb_preview_contact = QComboBox()
        self.cmb_preview_contact.currentIndexChanged.connect(self._update_preview)
        p_lay.addWidget(self.cmb_preview_contact)

        self.preview_box = QPlainTextEdit()
        self.preview_box.setReadOnly(True)
        p_lay.addWidget(self.preview_box, 1)

        self.validation_lbl = QLabel("Ready")
        self.validation_lbl.setObjectName("MutedText")
        p_lay.addWidget(self.validation_lbl)

        splitter.addWidget(prev_card)
        splitter.setSizes([240, 460, 320])
        layout.addWidget(splitter, 1)

    def refresh(self, client_id: Optional[int]) -> None:
        self.client_id = client_id
        self.current_template_id = None
        self.tmpl_list.clear()
        self.cmb_audience.clear()
        self.cmb_preview_contact.clear()
        self.ed_tmpl_name.clear()
        self.ed_body.clear()

        if not client_id:
            return

        client = self.db.get_client(client_id)
        if client:
            self.sub_lbl.setText(f"Active Workspace: {client['client_name']} ({client['brand_name']})")

        self.cmb_audience.addItem("All Audiences", None)
        for a in self.db.get_audiences(client_id):
            self.cmb_audience.addItem(a["name"], a["id"])

        sample_contact = {
            "name": "Rajesh Sharma",
            "business_name": "Sharma Associates",
            "city": (client.get("location") if client else "") or "Ahmedabad",
            "category": "Architect",
        }
        self.cmb_preview_contact.addItem("Sample Contact (Rajesh Sharma)", sample_contact)
        for c in self.db.get_contacts(client_id)[:30]:
            self.cmb_preview_contact.addItem(f"{c['name']} ({c['phone']})", c)

        self._reload_template_list()

    def _reload_template_list(self, select_id: Optional[int] = None) -> None:
        if not self.client_id:
            return
        self.tmpl_list.blockSignals(True)
        self.tmpl_list.clear()
        templates = self.db.get_templates(self.client_id)
        target_row = 0
        for idx, t in enumerate(templates):
            item = QListWidgetItem(f"{t['name']}  [{t['audience_name']}]")
            item.setData(Qt.UserRole, t["id"])
            self.tmpl_list.addItem(item)
            if select_id and t["id"] == select_id:
                target_row = idx
        self.tmpl_list.blockSignals(False)

        if templates:
            self.tmpl_list.setCurrentRow(target_row)
            self._load_template(templates[target_row]["id"])

    def _on_template_selected(self, current: Optional[QListWidgetItem], _prev) -> None:
        if not current:
            return
        self._load_template(current.data(Qt.UserRole))

    def _load_template(self, template_id: int) -> None:
        if not self.client_id:
            return
        t = self.db.get_template(self.client_id, template_id)
        if not t:
            return
        self.current_template_id = t["id"]
        self.ed_tmpl_name.setText(t["name"])
        idx = self.cmb_audience.findData(t.get("audience_id"))
        self.cmb_audience.setCurrentIndex(idx if idx >= 0 else 0)
        self.ed_body.setPlainText(t["body"])
        self._update_preview()

    def _new_template(self) -> None:
        self.current_template_id = None
        self.tmpl_list.clearSelection()
        self.ed_tmpl_name.clear()
        self.ed_body.clear()
        self.cmb_audience.setCurrentIndex(0)
        self.ed_tmpl_name.setFocus()
        self._update_preview()

    def _save_template(self) -> None:
        if not self.client_id:
            return
        name = self.ed_tmpl_name.text().strip()
        body = self.ed_body.toPlainText().strip()
        if not name or not body:
            QMessageBox.warning(self, "Validation", "Please enter both Template Name and Message Body.")
            return
        audience_id = self.cmb_audience.currentData()

        try:
            if self.current_template_id:
                self.db.update_template(self.client_id, self.current_template_id, name, body, audience_id)
                saved_id = self.current_template_id
            else:
                saved_id = self.db.create_template(self.client_id, name, body, audience_id=audience_id)
            self._reload_template_list(select_id=saved_id)
            QMessageBox.information(self, "Saved", f"Template '{name}' saved for this client.")
        except Exception as exc:
            QMessageBox.warning(self, "Error", f"Could not save template (name may already exist): {exc}")

    def _duplicate_template(self) -> None:
        if not self.client_id or not self.current_template_id:
            return
        new_id = self.db.duplicate_template(self.client_id, self.current_template_id)
        if new_id:
            self._reload_template_list(select_id=new_id)

    def _rename_template(self) -> None:
        if not self.client_id or not self.current_template_id:
            return
        t = self.db.get_template(self.client_id, self.current_template_id)
        if not t:
            return
        new_name, ok = QInputDialog.getText(self, "Rename Template", "New Template Name:", text=t["name"])
        if ok and new_name.strip():
            self.db.rename_template(self.client_id, self.current_template_id, new_name.strip())
            self._reload_template_list(select_id=self.current_template_id)

    def _delete_template(self) -> None:
        if not self.client_id or not self.current_template_id:
            return
        if QMessageBox.question(self, "Delete Template", "Delete this saved template?") == QMessageBox.Yes:
            self.db.delete_template(self.client_id, self.current_template_id)
            self.current_template_id = None
            self.ed_tmpl_name.clear()
            self.ed_body.clear()
            self._reload_template_list()

    def _insert_placeholder(self, tag: str) -> None:
        self.ed_body.insertPlainText(tag)
        self.ed_body.setFocus()

    def _update_preview(self) -> None:
        if not self.client_id:
            self.preview_box.clear()
            return
        client = self.db.get_client(self.client_id)
        contact = self.cmb_preview_contact.currentData() or {}
        raw = self.ed_body.toPlainText()
        rendered = render_template(raw, contact=contact, client=client)
        self.preview_box.setPlainText(rendered)

        ok, msg = validate_rendered_message(rendered)
        if not raw.strip():
            self.validation_lbl.setText("Write a message to preview.")
        elif ok:
            self.validation_lbl.setText("All placeholders resolved cleanly. Ready to save/send.")
        else:
            self.validation_lbl.setText(f"Warning: {msg}")

    def _generate_ai_variation(self) -> None:
        if not self.client_id:
            return
        if not ai_service.is_ai_configured():
            QMessageBox.information(
                self,
                "AI Optional",
                "GEMINI_API_KEY is not set in .env. You can write and save any custom message directly without AI.",
            )
            return
        base_msg = self.ed_body.toPlainText().strip()
        if not base_msg:
            QMessageBox.warning(self, "Write Base Message", "Write your base message first, then click AI Variation if desired.")
            return
        client = self.db.get_client(self.client_id)
        self.btn_ai.setEnabled(False)
        self.btn_ai.setText("Generating...")
        self.ai_worker = AIVariationWorker(
            base_message=base_msg,
            brand_name=client["brand_name"] if client else "",
            business_category=client.get("business_category", "") if client else "",
            audience_name=self.cmb_audience.currentText(),
        )
        self.ai_worker.finished_ok.connect(self._on_ai_done)
        self.ai_worker.failed.connect(self._on_ai_err)
        self.ai_worker.start()

    def _on_ai_done(self, text: str) -> None:
        self.btn_ai.setEnabled(True)
        self.btn_ai.setText("Generate AI Variation (Optional)")
        self.ed_body.setPlainText(text)

    def _on_ai_err(self, err: str) -> None:
        self.btn_ai.setEnabled(True)
        self.btn_ai.setText("Generate AI Variation (Optional)")
        QMessageBox.warning(self, "AI Variation", err)
