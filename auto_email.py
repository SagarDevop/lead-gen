import os
import re
import sys
import time
import random
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv
import gspread
from google.oauth2.service_account import Credentials
import db_manager

# Ensure UTF-8 output on Windows terminal
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

load_dotenv()

GMAIL_SENDER_EMAIL = os.getenv("GMAIL_SENDER_EMAIL", "")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "")
SENDER_NAME = os.getenv("SENDER_NAME", "Xwaked Web Agency")
SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "1h0Yc_j7U3OgNGlRliMfLj5dWEmxwcjq-wOM8FjX2_cc")
WORKSHEET_NAME = None


def get_sheet():
    """Authenticates and loads the target Google Sheet."""
    service_account_file = "service_account.json"
    if not os.path.exists(service_account_file):
        raise FileNotFoundError(
            f"Missing '{service_account_file}' in {os.path.abspath('.')}.\n"
            "Please place your Google Cloud Service Account credentials JSON file named 'service_account.json' in this folder."
        )

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_file(service_account_file, scopes=scopes)
    client = gspread.authorize(creds)

    if WORKSHEET_NAME:
        return client.open_by_key(SHEET_ID).worksheet(WORKSHEET_NAME)
    return client.open_by_key(SHEET_ID).sheet1


def clean_email(raw_email):
    """Validates and sanitizes email address."""
    if not raw_email or str(raw_email).strip().lower() in ["none", "n/a", "null", ""]:
        return ""
    email_str = str(raw_email).strip().lower()
    match = re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', email_str)
    if match:
        return match.group(0)
    return ""


def generate_email_content(category, name, address, custom_subject=None, custom_body=None):
    """Generates subject, plain text, and HTML cold outreach email from saved template or default."""
    import db_manager
    sender_name = db_manager.get_setting("sender_name", SENDER_NAME)

    name_clean = name.strip() if name else "Business Owner"
    category_clean = category.strip() if category else "your industry"
    location_clean = address.strip() if address else "your area"

    raw_subject = custom_subject or db_manager.get_template("template_email_subject")
    raw_body = custom_body or db_manager.get_template("template_email_body")

    subject = (
        raw_subject
        .replace("{name}", name_clean)
        .replace("{category}", category_clean)
        .replace("{location}", location_clean)
        .replace("{sender_name}", sender_name)
    )

    plain_text = (
        raw_body
        .replace("{name}", name_clean)
        .replace("{category}", category_clean)
        .replace("{location}", location_clean)
        .replace("{sender_name}", sender_name)
    )

    # Clean HTML envelope
    body_paragraphs = "\n".join([f"<p>{p.strip()}</p>" for p in plain_text.split("\n\n") if p.strip()])
    html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; color: #222; line-height: 1.6; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .highlight {{ color: #0b66c2; font-weight: bold; }}
    </style>
</head>
<body>
    <div class="container">
        {body_paragraphs}
    </div>
</body>
</html>
"""
    return subject, plain_text, html_content


def send_gmail_smtp(sender_email, app_password, recipient_email, subject, plain_text, html_content):
    """Sends a cold email securely via Gmail SMTP (port 587 TLS)."""
    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = f"{SENDER_NAME} <{sender_email}>"
        msg["To"] = recipient_email
        msg["Subject"] = subject

        # Attach plain text and HTML versions
        part1 = MIMEText(plain_text, "plain")
        part2 = MIMEText(html_content, "html")
        msg.attach(part1)
        msg.attach(part2)

        # Connect to Gmail SMTP
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as server:
            server.starttls()
            server.login(sender_email, app_password)
            server.sendmail(sender_email, recipient_email, msg.as_string())

        return True, "Email sent successfully"

    except smtplib.SMTPAuthenticationError:
        return False, "Authentication Error: Please check your Gmail Address & 16-character App Password."
    except Exception as e:
        return False, str(e)


def get_val(row, *possible_keys):
    """Case-insensitive and whitespace-tolerant value lookup for row dictionaries."""
    normalized = {re.sub(r"[\s_]+", "", str(k).lower()): v for k, v in row.items()}
    for key in possible_keys:
        norm_k = re.sub(r"[\s_]+", "", key.lower())
        if norm_k in normalized and normalized[norm_k] is not None:
            return str(normalized[norm_k]).strip()
    return ""


def main():
    print("=" * 65)
    print("        📧 XWAKED COLD EMAIL OUTREACH ENGINE (GMAIL SMTP)")
    print("=" * 65)

    sender_email = GMAIL_SENDER_EMAIL.strip()
    app_password = GMAIL_APP_PASSWORD.strip().replace(" ", "")

    if not sender_email or not app_password:
        print("\n⚠️ [CONFIG NEEDED] Gmail Credentials Missing in .env")
        print("-" * 65)
        print("To send 100% free emails via Gmail, please set in your .env file:")
        print("  GMAIL_SENDER_EMAIL=yourname@gmail.com")
        print("  GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx  (16-char Google App Password)")
        print("\n👉 How to get a Google App Password (takes 1 minute):")
        print("   1. Open Google Account Security -> Enable 2-Step Verification.")
        print("   2. Search 'App passwords' -> Create new named 'ColdEmail'.")
        print("   3. Copy the 16-character code into .env!")
        print("-" * 65)
        
        # Interactive prompt fallback
        choice = input("\nDo you want to enter Gmail credentials now? (y/n): ").strip().lower()
        if choice in ["y", "yes"]:
            sender_email = input("👉 Enter your Gmail address: ").strip()
            app_password = input("👉 Enter your 16-character App Password: ").strip().replace(" ", "")
        else:
            print("\n[CANCELLED] Please configure your .env file and run again.")
            return

    print("\n[INFO] Connecting to Google Sheet...")
    sheet = get_sheet()
    rows = sheet.get_all_records()
    headers = sheet.row_values(1)
    print(f"[INFO] Loaded {len(rows)} leads from sheet.")

    # Locate dynamic 'Email Status' column
    email_status_col_idx = None
    for col_i, h in enumerate(headers, start=1):
        if "email status" in str(h).lower() or h.lower() == "email status":
            email_status_col_idx = col_i
            break

    # If column doesn't exist yet, append header
    if not email_status_col_idx:
        email_status_col_idx = len(headers) + 1
        sheet.update_cell(1, email_status_col_idx, "Email Status")

    sent_count = 0
    skip_count = 0
    fail_count = 0

    print("\n[INFO] Starting email outreach campaign...\n")

    for idx, row in enumerate(rows, start=2):
        name = get_val(row, "Name", "Business Name", "Company", "Title")
        category = get_val(row, "Category", "Business Category", "Type")
        address = get_val(row, "Address", "Location", "City")
        raw_email = get_val(row, "Email", "Email Address", "Mail", "Contact Email")
        email = clean_email(raw_email)

        email_status = get_val(row, "Email Status", "EmailStatus")
        if email_status.lower() == "sent":
            print(f"[SKIP] Row {idx} ({name}) already marked as 'Email Sent'.")
            skip_count += 1
            continue

        if not email:
            print(f"[NO EMAIL] Row {idx} ({name}) has no valid email address. Skipping.")
            sheet.update_cell(idx, email_status_col_idx, "No Email Found")
            skip_count += 1
            continue

        subject, plain_text, html_content = generate_email_content(category, name, address)

        print(f"[SENDING EMAIL] Row {idx}: {name} -> {email}")
        success, info = send_gmail_smtp(sender_email, app_password, email, subject, plain_text, html_content)

        if success:
            sheet.update_cell(idx, email_status_col_idx, "Sent")
            print(f"  [SUCCESS ✓] Email delivered to {email}!")
            sent_count += 1

            # Safe human delay (8 to 14 seconds) to protect sender reputation
            delay = random.randint(8, 14)
            print(f"  [DELAY] Waiting {delay}s before next email (protecting inbox deliverability)...")
            time.sleep(delay)
        else:
            sheet.update_cell(idx, email_status_col_idx, f"Failed: {info[:45]}")
            print(f"  [FAILED ✗] Row {idx}: {info}")
            fail_count += 1
            time.sleep(2)

    print("\n" + "=" * 65)
    print(f"🎉 [EMAIL CAMPAIGN FINISHED] Delivered: {sent_count} | Skipped/No Email: {skip_count} | Failed: {fail_count}")
    print("=" * 65)


def run_email_db_campaign():
    """Sends cold email outreach directly to pending leads in the local SQLite database."""
    print("=" * 65)
    print("     📧 XWAKED COLD EMAIL BOT: LOCAL DATABASE CAMPAIGN")
    print("=" * 65)

    sender_email = db_manager.get_setting("gmail_email", os.getenv("GMAIL_SENDER_EMAIL", ""))
    app_password = db_manager.get_setting("gmail_app_password", os.getenv("GMAIL_APP_PASSWORD", "")).replace(" ", "")

    if not sender_email or not app_password:
        print("\n⚠️ [GMAIL CONFIG NEEDED]")
        print("Please configure your Gmail sender address and 16-character App Password.")
        sender_email = input(f"Enter Gmail address [{sender_email}]: ").strip() or sender_email
        app_password = input("Enter Gmail 16-character App Password: ").strip().replace(" ", "") or app_password
        if not sender_email or not app_password:
            print("❌ Cannot proceed without Gmail credentials.")
            return 0
        db_manager.set_setting("gmail_email", sender_email)
        db_manager.set_setting("gmail_app_password", app_password)

    leads = db_manager.get_all_leads()
    pending_email_leads = [
        l for l in leads
        if clean_email(l.get("email")) and l.get("email_status") != "Sent"
    ]

    if not pending_email_leads:
        print("\n🎉 [NO PENDING EMAILS] No leads found with valid email addresses waiting for outreach.")
        print("👉 Tip: Run Email Enricher first to discover emails for businesses in your database.")
        return 0

    print(f"\n[TARGET] Found {len(pending_email_leads)} leads with valid emails ready for outreach.")
    confirm = input("👉 Start sending cold emails now? (y/n): ").strip().lower()
    if confirm != "y":
        print("Cancelled.")
        return 0

    sent_count = 0
    fail_count = 0

    for lead in pending_email_leads:
        lead_id = lead["id"]
        name = lead["name"]
        cat = lead["category"]
        addr = lead["address"]
        email = clean_email(lead["email"])

        subject, plain, html = generate_email_content(cat, name, addr)
        print(f"\n[SENDING EMAIL] {name} -> {email}...")

        success, info = send_gmail_smtp(sender_email, app_password, email, subject, plain, html)
        if success:
            db_manager.update_email_status(lead_id, "Sent")
            print(f"  [SUCCESS ✓] Email delivered to {email}!")
            sent_count += 1
            delay = random.randint(8, 14)
            print(f"  [DELAY] Waiting {delay}s before next email...")
            time.sleep(delay)
        else:
            db_manager.update_email_status(lead_id, f"Failed: {info[:35]}")
            print(f"  [FAILED ✗] {info}")
            fail_count += 1
            time.sleep(2)

    print("\n" + "=" * 65)
    print(f"🎉 [EMAIL CAMPAIGN FINISHED] Delivered: {sent_count} | Failed: {fail_count}")
    print("=" * 65)
    return sent_count


def interactive_email_menu():
    """Interactive CLI menu for Cold Email Campaign on Google Sheet."""
    main()


if __name__ == "__main__":
    interactive_email_menu()


