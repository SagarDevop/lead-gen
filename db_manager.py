import os
import sqlite3
import csv
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# Persistent App Data directory for SaaS builds
APP_DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.abspath(".")), "XwakedLeadGen")
os.makedirs(APP_DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(APP_DATA_DIR, "leads.db")
WHATSAPP_SESSION_DIR = os.path.join(APP_DATA_DIR, "whatsapp_session")
os.makedirs(WHATSAPP_SESSION_DIR, exist_ok=True)


def get_connection():
    """Returns a SQLite connection with dict-like row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initializes the local database schema and default settings."""
    conn = get_connection()
    cursor = conn.cursor()

    # Leads Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT,
            name TEXT,
            address TEXT,
            phone TEXT UNIQUE,
            email TEXT DEFAULT 'None',
            website TEXT DEFAULT 'None',
            rating TEXT DEFAULT 'N/A',
            reviews TEXT DEFAULT '0',
            lead_tag TEXT,
            whatsapp_status TEXT DEFAULT 'Pending',
            email_status TEXT DEFAULT 'Pending',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Settings Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    # Default Settings
    default_settings = {
        "license_key": "XWAKED-PRO-2026-LIFETIME",
        "sender_name": "Xwaked Web Agency",
        "gmail_email": "",
        "gmail_app_password": "",
        "anti_ban_min_delay": "6",
        "anti_ban_max_delay": "10",
        "whatsapp_session_dir": WHATSAPP_SESSION_DIR
    }

    # Add default templates
    default_settings.update(DEFAULT_TEMPLATES)

    for k, v in default_settings.items():
        cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

    conn.commit()
    conn.close()


DEFAULT_TEMPLATES = {
    "template_wa_initial": """{Hi|Hello|Hey} {name}! {Hope you are having a wonderful week|Hope all is well with {name}}.

{Noticed your impressive|Saw your great} {rating}★ rating on Google Maps for {category} in {location}.

I noticed you don't have a modern active website listed for {name}. We are building 3 FREE custom website previews for top {category} businesses in {location} to expand our local portfolio.

Would you be open to seeing a quick, free interactive demo for {name}? No cost or obligation at all! :)""",

    "template_wa_followup_1": """{Hi|Hello|Hey} {name}! {Just following up on my previous message|Just checking in|Quick follow-up} regarding the *FREE custom website* for {name} in {location}.

We are {finalizing|wrapping up} our {free portfolio spots|free website slots} for {category} businesses this week and {would love to show you a quick preview|happy to share a quick interactive demo}.

Let me know if you'd like to {take a look|see the demo} — {absolutely no pressure at all if you're busy|no worries either way}! :)""",

    "template_wa_followup_2": """{Hey|Hi} {name}, {last quick message|final quick check-in} from my side!

We’re {closing|wrapping up} our free website initiative in {location} for {category} businesses.

If you ever want a {modern, high-converting website|clean online presence} to {showcase your work|get more customer enquiries}, feel free to {message back anytime|reach out whenever you're ready}.

Wishing {name} {massive success|all the best}! 👍""",

    "template_email_subject": "Quick question regarding website for {name} ({category} in {location})",

    "template_email_body": """Hi {name} Team,

I came across {name} on Google Maps while looking for reputable {category} businesses in {location} and was really impressed by your {rating}★ rating and customer reviews.

I noticed that {name} doesn't currently have a dedicated modern website to convert all the visitors searching for {category} services in your area.

My agency, {sender_name}, is currently creating 3 free custom website mockups for selected local businesses to showcase our web development work.

Would you be open to receiving a free 100% personalized website preview for {name}? No cost, no sales pitch, and no obligation.

Best regards,
{sender_name}"""
}


def get_template(key):
    """Retrieves saved template or fallback default."""
    default_val = DEFAULT_TEMPLATES.get(key, "")
    val = get_setting(key, default_val)
    return val if val else default_val


def set_template(key, content):
    """Saves a customized user template."""
    set_setting(key, content)


def reset_template(key):
    """Resets a template back to the built-in recommended default."""
    if key in DEFAULT_TEMPLATES:
        set_setting(key, DEFAULT_TEMPLATES[key])
        return DEFAULT_TEMPLATES[key]
    return ""


def get_setting(key, default=""):
    """Fetches a setting value by key."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
    row = cursor.fetchone()
    conn.close()
    return row["value"] if row else default


def set_setting(key, value):
    """Sets or updates a setting value."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
    conn.commit()
    conn.close()


def add_lead(lead_dict):
    """Inserts a single qualified lead, ignoring duplicates based on phone."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT OR IGNORE INTO leads 
            (category, name, address, phone, email, website, rating, reviews, lead_tag, whatsapp_status, email_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            lead_dict.get("category", ""),
            lead_dict.get("name", ""),
            lead_dict.get("address", ""),
            lead_dict.get("phone", ""),
            lead_dict.get("email", "None"),
            lead_dict.get("website", "None"),
            str(lead_dict.get("rating", "N/A")),
            str(lead_dict.get("reviews", "0")),
            lead_dict.get("tag", lead_dict.get("lead_tag", "🔥 No Website")),
            lead_dict.get("whatsapp_status", "Pending"),
            lead_dict.get("email_status", "Pending")
        ))
        conn.commit()
        inserted = cursor.rowcount > 0
    except Exception:
        inserted = False
    finally:
        conn.close()
    return inserted


def add_leads_bulk(leads_list):
    """Inserts a list of leads, returns count of newly added non-duplicate leads."""
    added_count = 0
    for l in leads_list:
        if add_lead(l):
            added_count += 1
    return added_count


def get_all_leads(limit=1000):
    """Retrieves all leads ordered by newest first."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM leads ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def get_pending_whatsapp_leads(campaign_mode="INITIAL"):
    """Returns leads ready for the selected WhatsApp campaign mode, including timeout retries."""
    conn = get_connection()
    cursor = conn.cursor()
    
    if campaign_mode == "INITIAL":
        cursor.execute("""
            SELECT * FROM leads 
            WHERE whatsapp_status IN ('Pending', '', 'No Status') 
               OR whatsapp_status LIKE 'Failed: Chat box%' 
               OR whatsapp_status LIKE 'Failed: Timeout%'
            ORDER BY id ASC
        """)
    elif campaign_mode == "FOLLOWUP_1":
        cursor.execute("""
            SELECT * FROM leads 
            WHERE whatsapp_status = 'Sent' 
               OR whatsapp_status LIKE 'Failed: Chat box%' 
               OR whatsapp_status LIKE 'Failed: Timeout%'
            ORDER BY id ASC
        """)
    elif campaign_mode == "FOLLOWUP_2":
        cursor.execute("SELECT * FROM leads WHERE whatsapp_status = 'Follow-Up 1 Sent' ORDER BY id ASC")
    elif campaign_mode == "RETRY_FAILED":
        cursor.execute("""
            SELECT * FROM leads 
            WHERE (whatsapp_status LIKE 'Failed%' AND whatsapp_status NOT LIKE '%Invalid%')
            ORDER BY id ASC
        """)
    else:
        cursor.execute("SELECT * FROM leads ORDER BY id ASC")

    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def reset_failed_whatsapp_leads():
    """Resets temporary timeout failures back to 'Sent' so they can receive Follow-Up 1."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE leads 
        SET whatsapp_status = 'Sent' 
        WHERE (whatsapp_status LIKE 'Failed: Chat box%' OR whatsapp_status LIKE 'Failed: Timeout%')
    """)
    count = cursor.rowcount
    conn.commit()
    conn.close()
    return count


def update_whatsapp_status(lead_id, new_status):
    """Updates the WhatsApp status for a lead."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE leads SET whatsapp_status = ? WHERE id = ?", (new_status, lead_id))
    conn.commit()
    conn.close()


def update_email_status(lead_id, new_status):
    """Updates the Email status for a lead."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE leads SET email_status = ? WHERE id = ?", (new_status, lead_id))
    conn.commit()
    conn.close()


def get_lead_by_id(lead_id):
    """Retrieves a single lead by ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM leads WHERE id = ?", (lead_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def update_lead_full(lead_id, name, category, address, phone, email, website, whatsapp_status, email_status):
    """Updates all editable fields for a lead."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE leads 
        SET name = ?, category = ?, address = ?, phone = ?, email = ?, website = ?, whatsapp_status = ?, email_status = ?
        WHERE id = ?
    """, (name, category, address, phone, email, website, whatsapp_status, email_status, lead_id))
    conn.commit()
    conn.close()


def delete_lead(lead_id):
    """Deletes a lead by ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM leads WHERE id = ?", (lead_id,))
    conn.commit()
    conn.close()


def clear_all_leads():
    """Clears all leads from local DB."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM leads")
    conn.commit()
    conn.close()


def export_db_to_excel(export_filepath):
    """Exports all local leads into a styled Excel file."""
    leads = get_all_leads(limit=10000)
    if not leads:
        return False, "No leads in database to export."

    headers = ["ID", "Category", "Business Name", "Address", "WhatsApp Number", "Email", "Website", "Rating", "Reviews", "Lead Tag", "WhatsApp Status", "Email Status", "Date Added"]

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Qualified Leads"

    # Styling
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    hot_lead_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    hot_lead_font = Font(name="Calibri", size=10, bold=True, color="991B1B")

    warning_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    warning_font = Font(name="Calibri", size=10, bold=True, color="92400E")

    success_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    success_font = Font(name="Calibri", size=10, bold=True, color="166534")

    replied_fill = PatternFill(start_color="BBF7D0", end_color="BBF7D0", fill_type="solid")
    replied_font = Font(name="Calibri", size=10, bold=True, color="14532D")

    sent_fill = PatternFill(start_color="DBEAFE", end_color="DBEAFE", fill_type="solid")
    sent_font = Font(name="Calibri", size=10, color="1E40AF")

    ws.append(headers)
    ws.row_dimensions[1].height = 26

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    for r_idx, lead in enumerate(leads, start=2):
        row_data = [
            lead["id"], lead["category"], lead["name"], lead["address"],
            lead["phone"], lead["email"], lead["website"], lead["rating"],
            lead["reviews"], lead["lead_tag"], lead["whatsapp_status"],
            lead["email_status"], lead["created_at"]
        ]
        ws.append(row_data)
        ws.row_dimensions[r_idx].height = 20

        for c_idx, val in enumerate(row_data, start=1):
            cell = ws.cell(row=r_idx, column=c_idx)
            cell.border = thin_border
            cell.alignment = Alignment(vertical="center")
            val_str = str(val)

            # Lead Tag Badges
            if c_idx == 10:
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if "no website" in val_str.lower() or "only" in val_str.lower():
                    cell.fill = hot_lead_fill
                    cell.font = hot_lead_font
                elif "free" in val_str.lower() or "broken" in val_str.lower():
                    cell.fill = warning_fill
                    cell.font = warning_font
                elif "has custom" in val_str.lower():
                    cell.fill = success_fill
                    cell.font = success_font

            # WhatsApp Status Badges
            elif c_idx == 11:
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if "replied" in val_str.lower():
                    cell.fill = replied_fill
                    cell.font = replied_font
                elif "sent" in val_str.lower():
                    cell.fill = sent_fill
                    cell.font = sent_font

            elif c_idx in [1, 8, 9, 13]:
                cell.alignment = Alignment(horizontal="center", vertical="center")

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        col_letter = get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

    os.makedirs(os.path.dirname(os.path.abspath(export_filepath)), exist_ok=True)
    wb.save(export_filepath)
    return True, f"Saved {len(leads)} leads to {export_filepath}"


def export_db_to_csv(export_filepath):
    """Exports all local leads into a clean CSV file."""
    leads = get_all_leads(limit=10000)
    if not leads:
        return False, "No leads in database to export."

    headers = ["ID", "Category", "Business Name", "Address", "WhatsApp Number", "Email", "Website", "Rating", "Reviews", "Lead Tag", "WhatsApp Status", "Email Status", "Date Added"]

    os.makedirs(os.path.dirname(os.path.abspath(export_filepath)), exist_ok=True)
    with open(export_filepath, mode="w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        for lead in leads:
            writer.writerow([
                lead["id"], lead["category"], lead["name"], lead["address"],
                lead["phone"], lead["email"], lead["website"], lead["rating"],
                lead["reviews"], lead["lead_tag"], lead["whatsapp_status"],
                lead["email_status"], lead["created_at"]
            ])

    return True, f"Saved {len(leads)} leads to {export_filepath}"


# Initialize database automatically on import
init_db()
