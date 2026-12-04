"""Automated verification for multi-client isolation, template safety, and PySide6 UI."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.database import Database
from core.template_engine import (
    find_unresolved_placeholders,
    render_template,
    validate_rendered_message,
)


class TestMultiClientOutreach(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_outreach.db")
        self.db = Database(db_path=self.db_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_initial_clients_seeded(self) -> None:
        clients = self.db.get_clients()
        names = {c["client_name"] for c in clients}
        self.assertIn("ZENVORO Wellness", names)
        self.assertIn("Siddhi Paint Service", names)

    def test_unlimited_clients_and_strict_isolation(self) -> None:
        abc_id = self.db.create_client(
            client_name="ABC Interior",
            brand_name="ABC Interior Studio",
            business_category="Interior Design",
            location="Ahmedabad",
        )
        xyz_id = self.db.create_client(
            client_name="XYZ Solar",
            brand_name="XYZ Solar",
            business_category="Solar Energy",
            location="Surat",
        )

        # Same phone number can exist independently in two different client workspaces
        ok1, _ = self.db.add_contact(abc_id, {"name": "Rohan", "phone": "919876543210", "city": "Ahmedabad"})
        ok2, _ = self.db.add_contact(xyz_id, {"name": "Rohan", "phone": "919876543210", "city": "Surat"})
        self.assertTrue(ok1)
        self.assertTrue(ok2)

        # Duplicate within same client is blocked
        ok_dup, _ = self.db.add_contact(abc_id, {"name": "Rohan Dup", "phone": "919876543210"})
        self.assertFalse(ok_dup)

        self.assertEqual(len(self.db.get_contacts(abc_id)), 1)
        self.assertEqual(len(self.db.get_contacts(xyz_id)), 1)
        self.assertEqual(self.db.get_contacts(abc_id)[0]["city"], "Ahmedabad")
        self.assertEqual(self.db.get_contacts(xyz_id)[0]["city"], "Surat")

        # Templates are isolated
        self.db.create_template(abc_id, "Architects Outreach", "Hello {{name}} from {{brand_name}}")
        self.assertEqual(len(self.db.get_templates(abc_id)), 1)
        self.assertEqual(len(self.db.get_templates(xyz_id)), 0)

    def test_template_crud_and_non_destructive_campaign_edit(self) -> None:
        cid = self.db.create_client("Siddhi Test", "Siddhi Paint Service")
        tid = self.db.create_template(
            cid,
            "Architects Outreach",
            "Hi {{name}},\nGreetings from {{brand_name}} in {{city}}!",
        )
        dup_id = self.db.duplicate_template(cid, tid)
        self.assertIsNotNone(dup_id)
        self.db.rename_template(cid, dup_id, "Builders Outreach")
        names = {t["name"] for t in self.db.get_templates(cid)}
        self.assertEqual(names, {"Architects Outreach", "Builders Outreach"})

        # Create campaign using template
        _, contact_id = self.db.add_contact(cid, {"name": "Karan", "phone": "919811112222", "city": "Rajkot"})
        contact = self.db.get_contact(cid, contact_id)
        client = self.db.get_client(cid)
        tmpl = self.db.get_template(cid, tid)

        rendered = render_template(tmpl["body"], contact=contact, client=client)
        camp_id = self.db.create_campaign(cid, "Rajkot Architects", tmpl["body"], template_id=tid)
        self.db.set_campaign_recipients(camp_id, [{"contact_id": contact_id, "rendered_message": rendered}])

        # Edit individual recipient message
        recs = self.db.get_campaign_recipients(camp_id)
        self.db.update_recipient_message(recs[0]["id"], "Custom one-off message for Karan")

        # Original saved template must remain untouched
        tmpl_after = self.db.get_template(cid, tid)
        self.assertEqual(tmpl_after["body"], "Hi {{name}},\nGreetings from {{brand_name}} in {{city}}!")

    def test_placeholder_safety_with_missing_data(self) -> None:
        client = {"brand_name": "Siddhi Paint Service"}
        contact = {"name": "", "business_name": "", "city": "", "category": ""}
        body = "Hi {{name}} at {{business_name}} in {{city}} ({{category}}) - {{brand_name}} {{unknown_tag}}"
        rendered = render_template(body, contact=contact, client=client)
        self.assertEqual(find_unresolved_placeholders(rendered), [])
        ok, _ = validate_rendered_message(rendered)
        self.assertTrue(ok)
        self.assertIn("Siddhi Paint Service", rendered)

    def test_pyside6_ui_smoke(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from ui.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        win = MainWindow(self.db)
        for key in (
            "dashboard", "clients", "add_client", "scraper", "contacts",
            "message_studio", "campaigns", "meetings", "analytics", "settings",
        ):
            win.navigate(key)
        win.close()
        app.processEvents()


if __name__ == "__main__":
    unittest.main(verbosity=2)
