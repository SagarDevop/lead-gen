"""Client-scoped Excel and CSV export service reusing export_leads.py."""

import os
from datetime import datetime
from typing import Tuple

import export_leads
from core.database import Database


def export_client_contacts(
    db: Database,
    client_id: int,
    fmt: str = "xlsx",
) -> Tuple[bool, str]:
    """Exports a single client's contacts to Excel (.xlsx) or CSV (.csv)."""
    client = db.get_client(client_id)
    if not client:
        return False, "Client not found."

    contacts = db.get_contacts(client_id)
    if not contacts:
        return False, "No contacts found for this client."

    headers = [
        "ID", "Audience", "Name", "Business Name", "Category",
        "City", "Address", "WhatsApp Number", "Email", "Website",
        "Rating", "Reviews", "Lead Tag", "WhatsApp Status", "Date Added",
    ]
    rows = [
        [
            c["id"], c.get("audience_name", ""), c["name"], c.get("business_name", ""),
            c.get("category", ""), c.get("city", ""), c.get("address", ""),
            c["phone"], c.get("email", ""), c.get("website", ""),
            c.get("rating", "N/A"), c.get("reviews", "0"), c.get("lead_tag", ""),
            c.get("whatsapp_status", "Pending"), c.get("created_at", ""),
        ]
        for c in contacts
    ]

    safe_brand = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in client["brand_name"]).strip("_") or "Client"
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"{safe_brand}_Contacts_{ts}"

    if fmt.lower() == "csv":
        path = export_leads.export_leads_to_csv(rows, headers, f"{base}.csv")
    else:
        path = export_leads.export_leads_to_excel(rows, headers, f"{base}.xlsx")

    return True, os.path.abspath(path)
